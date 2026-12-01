"""Coordinate streaming filters, QRS detection, RR/BPM, and signal quality."""

import time
from collections import deque

from signal_processing.bpm import BPMTracker
from signal_processing.qrs_detector import BeatDetection, PanTompkinsDetector
from signal_processing.quality import assess_quality


class ECGProcessingService:
    """Flet-independent, stateful processing of each newly acquired sample once."""

    def __init__(self, sample_rate_hz: int = 250, window_seconds: int = 10):
        if sample_rate_hz != 250:
            raise ValueError("La configuración nominal del procesador requiere Fs=250 Hz.")
        self.sample_rate_hz = sample_rate_hz
        self.window_seconds = 10
        self.configure_window(window_seconds)
        self.detector = PanTompkinsDetector(sample_rate_hz, window_seconds)
        self.bpm_tracker = BPMTracker(sample_rate_hz)
        self.quality_samples: deque[int] = deque(maxlen=self.window_samples)
        self.processed_samples: deque[float] = deque(maxlen=self.window_samples)
        self.processed_indices: deque[int] = deque(maxlen=self.window_samples)
        self.r_peak_history: deque[BeatDetection] = deque(maxlen=300)
        self.qrs_count = 0
        self.last_detected_at: float | None = None
        self.lead_off_active = False
        self.reset()

    def configure_window(self, seconds: int) -> None:
        if seconds not in (5, 10, 15, 20):
            raise ValueError("La ventana debe ser de 5, 10, 15 o 20 segundos.")
        self.window_seconds = seconds
        self.window_samples = seconds * self.sample_rate_hz
        if hasattr(self, "quality_samples"):
            self.quality_samples = deque(self.quality_samples, maxlen=self.window_samples)
            self.processed_samples = deque(self.processed_samples, maxlen=self.window_samples)
            self.processed_indices = deque(self.processed_indices, maxlen=self.window_samples)
        if hasattr(self, "detector"):
            # Preserve its filter/threshold state: this controls display history only.
            self.detector.window_seconds = seconds
            self.detector.window_samples = self.window_samples

    def reset(self) -> None:
        if hasattr(self, "detector"):
            self.detector.reset()
            self.bpm_tracker.reset()
            self.quality_samples.clear()
            self.processed_samples.clear()
            self.processed_indices.clear()
            self.r_peak_history.clear()
        self.qrs_count = 0
        self.last_detected_at = None
        self.lead_off_active = False

    def process_samples(
        self,
        samples: tuple[int, ...],
        timestamps: tuple[float, ...],
        lead_off_flags: tuple[bool, ...],
        gap_flags: tuple[bool, ...],
        start_index: int,
    ) -> None:
        lengths = {len(samples), len(timestamps), len(lead_off_flags), len(gap_flags)}
        if len(lengths) != 1:
            raise ValueError("Muestras, tiempos y banderas deben tener la misma longitud.")
        run_samples: list[int] = []
        run_times: list[float] = []
        run_offset = 0

        def reset_beat_timing() -> None:
            self.detector.reset()
            self.bpm_tracker.reset()
            self.last_detected_at = None

        def flush_run() -> None:
            if not run_samples:
                return
            block_start = start_index + run_offset
            block = self.detector.process_block(run_samples, block_start, run_times)
            self.processed_samples.extend(block.filtered)
            self.processed_indices.extend(range(block_start, block_start + len(block.filtered)))
            if block.gap_detected:
                self.bpm_tracker.reset()
                self.last_detected_at = None
            for beat in block.beats:
                self.r_peak_history.append(beat)
                self.qrs_count += 1
                self.last_detected_at = beat.timestamp
                self.bpm_tracker.add_beat(beat)
            run_samples.clear()
            run_times.clear()

        for offset, (value, timestamp, lead_off, gap_before) in enumerate(
            zip(samples, timestamps, lead_off_flags, gap_flags)
        ):
            self.quality_samples.append(value)
            if lead_off:
                flush_run()
                if not self.lead_off_active:
                    reset_beat_timing()
                self.lead_off_active = True
                continue
            if self.lead_off_active:
                flush_run()
                reset_beat_timing()
                self.lead_off_active = False
            if gap_before:
                flush_run()
                reset_beat_timing()
            if not run_samples:
                run_offset = offset
            run_samples.append(value)
            run_times.append(timestamp)
        flush_run()

    def snapshot(
        self,
        acquisition_status: str,
        sensor_status: str,
        now_timestamp: float | None = None,
    ) -> dict:
        now = time.monotonic() if now_timestamp is None else now_timestamp
        initialized = self.detector.initialized
        result = self.bpm_tracker.result(now)
        recent = self.last_detected_at is not None and now - self.last_detected_at <= 3.5
        if self.lead_off_active:
            detector_status = "SIN SEÑAL · LEAD-OFF"
        elif acquisition_status in ("running", "paused", "waiting"):
            detector_status = "DETECTANDO" if initialized else "PROCESANDO"
            if initialized and self.last_detected_at is not None and not recent:
                detector_status = "SIN QRS RECIENTE"
        else:
            detector_status = "DETECCIÓN NO DISPONIBLE"
        quality_sensor = "lead_off" if self.lead_off_active else sensor_status
        quality = assess_quality(
            tuple(self.quality_samples), self.sample_rate_hz, acquisition_status,
            quality_sensor, initialized, recent or acquisition_status == "paused",
            min_seconds=min(2.0, self.window_seconds),
        )
        return {
            "raw_analysis_signal": tuple(self.quality_samples),
            "processed_ecg_signal": tuple(self.processed_samples),
            "processed_sample_indices": tuple(self.processed_indices),
            "r_peak_indices": tuple(beat.sample_index for beat in self.r_peak_history),
            "r_peak_timestamps": tuple(beat.timestamp for beat in self.r_peak_history),
            "qrs_count": self.qrs_count,
            "detector_initialized": initialized,
            "detector_status": detector_status,
            "detector_latency_ms": self.detector.latency_samples * 1000 / self.sample_rate_hz,
            "bpm_instant": result.instant_bpm,
            "bpm_average": result.average_bpm,
            "rr_latest_ms": result.latest_rr_ms,
            "rr_average_ms": result.average_rr_ms,
            "rr_std_ms": result.rr_std_ms,
            "seconds_since_qrs": result.seconds_since_qrs,
            "valid_rr_count": result.valid_intervals,
            "rejected_rr_count": result.rejected_intervals,
            "signal_quality": quality.status,
            "quality_warnings": quality.warnings,
            "quality_saturation_percent": quality.saturation_percent,
            "quality_baseline_range": quality.baseline_range_counts,
            "quality_noise_rms": quality.high_frequency_rms_counts,
        }
