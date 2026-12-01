"""ECG acquisition orchestration with raw, loss-conscious sample capture."""

import asyncio
import logging
import time
from collections.abc import Callable

from hardware.ad8232 import AD8232Adapter
from hardware.demo_signal import generate_demo_sample
from hardware.arduino_protocol import ProtocolError
from hardware.serial_manager import SerialManager
from services.sample_buffer import CircularBuffer

log = logging.getLogger(f"app.{__name__}")
SAMPLE_RATE_HZ = 250
VISIBLE_SAMPLES = SAMPLE_RATE_HZ  # one second on the live graph
UPDATE_BATCH = 10  # publish UI snapshots at 25 Hz; retain every sample


class AcquisitionService:
    """Own serial/demo tasks; publish batched snapshots and preserve raw ADC data.

    Complete raw samples and timestamps remain available after STOP until a new session.
    """

    def __init__(self, web: bool, on_change: Callable[[dict], None]):
        self.web = web
        self.serial = SerialManager(web=web)
        self.ad8232 = AD8232Adapter()
        self.on_change = on_change
        self.raw_buffer = CircularBuffer(VISIBLE_SAMPLES)
        self._raw_samples: list[int] = []
        self._raw_timestamps: list[float] = []
        self._raw_lead_off: list[bool] = []
        self._raw_gap_before: list[bool] = []
        self._paused_samples: list[tuple[int, int | None, float, bool]] = []
        self._session_id = 0
        self._last_sequence: int | None = None
        self._sequence_gaps = 0
        self._task: asyncio.Task | None = None
        self._running = False
        self._paused = False
        self._demo = False
        self._sample_index = 0
        self._samples_received = 0
        self._malformed_frames = 0
        self._started_at: float | None = None
        self._elapsed_before_pause = 0.0
        self._status = self._initial_snapshot()

    @staticmethod
    def _initial_snapshot() -> dict:
        return {
            "available_ports": [], "selected_port": "",
            "port_status": "disconnected", "sensor_status": "disconnected",
            "acquisition_status": "stopped", "sample_rate": SAMPLE_RATE_HZ,
            "samples_received": 0, "malformed_frames": 0, "sequence_gaps": 0,
            "raw_sample_count": 0, "session_id": 0, "acquisition_seconds": 0.0,
            "ecg_signal": (0.0,) * VISIBLE_SAMPLES,
            "source_label": "SIN FUENTE", "serial_message": "", "is_demo": False,
        }

    @property
    def raw_samples(self) -> tuple[int, ...]:
        """All unmodified ADC values received for the current/last session."""
        return tuple(self._raw_samples)

    @property
    def raw_timestamps(self) -> tuple[float, ...]:
        """Monotonic arrival timestamp corresponding to each raw sample."""
        return tuple(self._raw_timestamps)

    def samples_since(
        self, start_index: int,
    ) -> tuple[tuple[int, ...], tuple[float, ...], tuple[bool, ...], tuple[bool, ...]]:
        """Return the unconsumed tail with lead-off and sequence-gap boundaries."""
        start = max(0, min(int(start_index), len(self._raw_samples)))
        return (
            tuple(self._raw_samples[start:]),
            tuple(self._raw_timestamps[start:]),
            tuple(self._raw_lead_off[start:]),
            tuple(self._raw_gap_before[start:]),
        )

    def _publish(self, **updates) -> None:
        self._status.update(updates)
        elapsed = self._elapsed_before_pause
        if self._started_at is not None and self._running and not self._paused:
            elapsed += time.monotonic() - self._started_at
        self._status.update(
            acquisition_seconds=round(elapsed, 1),
            samples_received=self._samples_received,
            malformed_frames=self._malformed_frames,
            sequence_gaps=self._sequence_gaps,
            raw_sample_count=len(self._raw_samples),
            session_id=self._session_id,
            ecg_signal=self.raw_buffer.values(),
            is_demo=self._demo,
        )
        self.on_change(dict(self._status))

    async def refresh_ports(self) -> tuple[list[str], str]:
        if self.web:
            return [], (
                "Flet Studio/Web no puede acceder a puertos COM físicos. "
                "Usa MODO DEMOSTRACIÓN aquí o abre la aplicación de escritorio."
            )
        try:
            ports = await self.serial.list_ports()
            message = "" if ports else "No se detectaron puertos seriales. Conecta el Arduino y actualiza."
            return ports, message
        except Exception as error:
            log.exception("No se pudieron enumerar puertos seriales")
            return [], str(error)

    async def start_serial(self, port: str) -> None:
        await self.stop()
        if not port:
            raise ValueError("Selecciona un puerto serial antes de conectar.")
        await self.serial.connect(port)
        self._reset_session()
        self._demo = False
        self._running = True
        self._paused = False
        self._started_at = time.monotonic()
        self._status["selected_port"] = port
        self._publish(
            port_status="connected", sensor_status="waiting", acquisition_status="waiting",
            source_label=f"AD8232 · SERIAL FÍSICO · {port}",
            serial_message="Puerto abierto; esperando tramas del Arduino. El hardware físico no se ha verificado.",
        )
        self._task = asyncio.create_task(self._acquire_serial())

    async def start_demo(self) -> None:
        await self.stop()
        self._reset_session()
        self._demo = True
        self._running = True
        self._paused = False
        self._started_at = time.monotonic()
        self._publish(
            port_status="disconnected", sensor_status="simulated", acquisition_status="waiting",
            selected_port="", source_label="MODO DEMOSTRACIÓN",
            serial_message="Señal simulada; no procede de un sensor físico.",
        )
        self._task = asyncio.create_task(self._acquire_demo())

    def _reset_session(self) -> None:
        self.raw_buffer.clear()
        self._raw_samples.clear()
        self._raw_timestamps.clear()
        self._raw_lead_off.clear()
        self._raw_gap_before.clear()
        self._paused_samples.clear()
        self._session_id += 1
        self._last_sequence = None
        self._sequence_gaps = 0
        self._sample_index = 0
        self._samples_received = 0
        self._malformed_frames = 0
        self._elapsed_before_pause = 0.0

    def _record_sample(
        self, value: int, sequence: int | None = None, timestamp: float | None = None,
        lead_off: bool = False,
    ) -> None:
        """Record original ADC data, without implicit filters or dropped samples."""
        value = int(value)
        if not 0 <= value <= 1023:
            raise ProtocolError(f"Valor ADC fuera de rango 0–1023: {value}.")
        gap_before = False
        if sequence is not None:
            if self._last_sequence is not None:
                delta = (sequence - self._last_sequence) & 0xFFFFFFFF
                if 1 < delta < 0x80000000:
                    self._sequence_gaps += delta - 1
                    gap_before = True
            self._last_sequence = sequence
        self._raw_samples.append(value)
        self._raw_timestamps.append(timestamp if timestamp is not None else time.monotonic())
        self._raw_lead_off.append(bool(lead_off))
        self._raw_gap_before.append(gap_before)
        self.raw_buffer.append(value)
        self._samples_received += 1

    def _flush_paused_samples(self) -> None:
        """Commit serial samples collected during PAUSE, preserving arrival order."""
        for value, sequence, timestamp, lead_off in self._paused_samples:
            self._record_sample(value, sequence, timestamp, lead_off)
        self._paused_samples.clear()

    async def _acquire_demo(self) -> None:
        deadline = time.monotonic()
        try:
            while self._running:
                if self._paused:
                    await asyncio.sleep(0.04)
                    deadline = time.monotonic()
                    continue
                batch_started = self._samples_received
                for _ in range(UPDATE_BATCH):
                    value = generate_demo_sample(self._sample_index, SAMPLE_RATE_HZ)
                    self._sample_index += 1
                    self._record_sample(value)
                self._publish(sensor_status="simulated", acquisition_status="running")
                deadline += UPDATE_BATCH / SAMPLE_RATE_HZ
                await asyncio.sleep(max(0, deadline - time.monotonic()))
                # Avoid runaway catch-up bursts after a temporarily delayed UI loop.
                if self._samples_received - batch_started > UPDATE_BATCH:
                    deadline = time.monotonic()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Falló la adquisición de demostración")
            self._running = False
            self._publish(acquisition_status="error", serial_message="La demostración se detuvo por un error.")

    async def _acquire_serial(self) -> None:
        malformed_since_publish = 0
        try:
            while self._running:
                line = await self.serial.read_line()
                if not line:
                    continue
                try:
                    sample = self.ad8232.parse(line)
                    if sample is None:
                        continue
                    if self._paused:
                        value = int(sample.value)
                        if not 0 <= value <= 1023:
                            raise ProtocolError(f"Valor ADC fuera de rango 0–1023: {value}.")
                        self._paused_samples.append((value, sample.sequence, time.monotonic(), sample.lead_off))
                        continue
                    self._record_sample(sample.value, sample.sequence, lead_off=sample.lead_off)
                except ProtocolError as error:
                    self._malformed_frames += 1
                    malformed_since_publish += 1
                    self._status["serial_message"] = str(error)
                    if malformed_since_publish >= UPDATE_BATCH:
                        malformed_since_publish = 0
                        self._publish(acquisition_status="waiting", sensor_status="waiting")
                    continue
                malformed_since_publish = 0
                sensor_status = self.ad8232.sensor_status(sample)
                acquisition_status = "running" if not sample.lead_off else "waiting"
                if self._samples_received % UPDATE_BATCH == 0:
                    self._publish(sensor_status=sensor_status, acquisition_status=acquisition_status)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            log.exception("Falló la adquisición serial")
            self._running = False
            await self.serial.disconnect()
            self._publish(
                port_status="disconnected", sensor_status="disconnected",
                acquisition_status="error", serial_message=f"Error serial: {error}",
            )

    def pause(self) -> None:
        if self._running and not self._paused:
            if self._started_at is not None:
                self._elapsed_before_pause += time.monotonic() - self._started_at
                self._started_at = None
            self._paused = True
            self._publish(acquisition_status="paused")

    def resume(self) -> None:
        if self._running and self._paused:
            self._flush_paused_samples()
            self._paused = False
            self._started_at = time.monotonic()
            self._publish(acquisition_status="running")

    async def stop(self) -> None:
        self._running = False
        self._paused = False
        task = self._task
        self._task = None
        if task is not None and not task.done():
            # Let an in-flight serial readline finish within its configured 150 ms
            # timeout so the final complete frame can be committed on STOP.
            done, _ = await asyncio.wait({task}, timeout=0.25)
            if not done:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._flush_paused_samples()
        await self.serial.disconnect()
        if hasattr(self, "_status"):
            self._started_at = None
            self._publish(
                port_status="disconnected", sensor_status="disconnected",
                acquisition_status="stopped",
                serial_message="Adquisición detenida. Las muestras originales y el origen de la última sesión permanecen en memoria.",
            )
