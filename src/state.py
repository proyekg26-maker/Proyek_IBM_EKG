"""Observable application state; persistence is delegated to repositories/services."""

import logging

import flet as ft

from authentication.login import LoginManager
from database.json_store import JsonPreferencesStore
from database.patients_db import PatientsDatabase
from database.users_db import UsersDatabase
from services.patient_service import PatientService
from services.patient_state import PatientStateMixin
from services.account_state import AccountStateMixin
from services.acquisition_service import AcquisitionService
from signal_processing.processing_service import ECGProcessingService
from services.spectral_runtime import SpectralRuntime
from services.mqtt_controller import MQTTController
from services.device_registry_service import DeviceRegistryService
from services.multiuser_monitor_service import MultiuserMonitorService
from services.admin_service import AdminService

log = logging.getLogger(f"app.{__name__}")
StateContext = ft.create_context(None)


@ft.observable
class AppState(AccountStateMixin, PatientStateMixin):
    def __init__(self, preferences: ft.SharedPreferences, web: bool = False):
        self._store = JsonPreferencesStore(preferences)
        self._users_db = UsersDatabase(self._store)
        self._patient_service = PatientService(PatientsDatabase(self._store))
        self.login_manager = LoginManager()
        self.device_registry = DeviceRegistryService()
        self.multiuser_monitor = MultiuserMonitorService(self.device_registry)
        self.admin_service = AdminService(
            self.login_manager, self._patient_service,
            self.device_registry, self.multiuser_monitor,
        )
        self.admin_revision = 0
        self.current_user: dict[str, str] | None = None
        self.users: list[dict[str, str]] = []
        self.patients: list[dict[str, str]] = []
        self.dark_mode = False
        self.data_status = "loading"
        self.data_error = ""
        self.available_ports: list[str] = []
        self.selected_port = ""
        self.port_status = "disconnected"
        self.sensor_status = "disconnected"
        self.acquisition_status = "stopped"
        self.sample_rate = 250
        self.samples_received = 0
        self.malformed_frames = 0
        self.sequence_gaps = 0
        self.raw_sample_count = 0
        self.acquisition_seconds = 0.0
        self.ecg_signal = (0.0,) * 250
        self.source_label = "SIN FUENTE"
        self.serial_message = ""
        self.is_demo = False
        self.analysis_window_seconds = 10
        self.analysis_window_samples = 2500
        self.raw_analysis_signal: tuple[int, ...] = ()
        self.processed_ecg_signal: tuple[float, ...] = ()
        self.processed_sample_indices: tuple[int, ...] = ()
        self.r_peak_indices: tuple[int, ...] = ()
        self.r_peak_timestamps: tuple[float, ...] = ()
        self.qrs_count = 0
        self.detector_initialized = False
        self.detector_status = "DETECCIÓN NO DISPONIBLE"
        self.detector_latency_ms = 0.0
        self.bpm_instant: float | None = None
        self.bpm_average: float | None = None
        self.rr_latest_ms: float | None = None
        self.rr_average_ms: float | None = None
        self.rr_std_ms: float | None = None
        self.seconds_since_qrs: float | None = None
        self.valid_rr_count = 0
        self.rejected_rr_count = 0
        self.signal_quality = "SIN SEÑAL"
        self.quality_warnings: tuple[str, ...] = ()
        self.quality_saturation_percent = 0.0
        self.quality_baseline_range: float | None = None
        self.quality_noise_rms: float | None = None
        self.spectrum_frequency: tuple[float, ...] = ()
        self.spectrum_magnitude: tuple[float, ...] = ()
        self.spectrum_phase: tuple[float, ...] = ()
        self.spectrum_raw_window: tuple[int, ...] = ()
        self.spectrum_processed_window: tuple[float, ...] = ()
        self.spectrum_status = "ESPERANDO VENTANA COMPLETA · 250 muestras"
        self.spectrum_alignment = "—"
        self.spectrum_dominant_hz: float | None = None
        self.spectrum_auxiliary_bpm: float | None = None
        self.spectrum_window_start_index: int | None = None
        self.spectrum_window_end_index: int | None = None
        self.spectrum_nyquist_hz = 125.0
        self.spectrum_resolution_hz = 1.0
        self.spectrum_window_seconds = 1.0
        self.spectrum_display_max_hz = 40.0
        self._spectral_runtime = SpectralRuntime(250)
        self._spectrum_next_sample = 250
        self._processor = ECGProcessingService(250, self.analysis_window_seconds)
        self._processed_cursor = 0
        self._processed_session_id: int | None = None
        self._acquisition = AcquisitionService(web=web, on_change=self._apply_acquisition_snapshot)
        self.mqtt = MQTTController(
            web_runtime=web,
            current_user=lambda: self.current_user,
            on_change=self._apply_mqtt_snapshot,
        )
        for name, value in self.mqtt.snapshot.items():
            setattr(self, name, value)

    def _apply_mqtt_snapshot(self, snapshot: dict) -> None:
        for name, value in snapshot.items():
            setattr(self, name, value)

    def close_mqtt(self) -> None:
        self.mqtt.close()

    def _reset_signal_processing(self) -> None:
        self._processor.reset()
        self._processed_cursor = 0
        self._reset_spectral_processing()

    def _reset_spectral_processing(self) -> None:
        self._spectral_runtime.reset()
        self._spectrum_next_sample = 250
        self.spectrum_frequency = ()
        self.spectrum_magnitude = ()
        self.spectrum_phase = ()
        self.spectrum_raw_window = ()
        self.spectrum_processed_window = ()
        self.spectrum_status = "ESPERANDO VENTANA COMPLETA · 250 muestras"
        self.spectrum_alignment = "—"
        self.spectrum_dominant_hz = None
        self.spectrum_auxiliary_bpm = None
        self.spectrum_window_start_index = None
        self.spectrum_window_end_index = None

    def _mark_spectrum_unavailable(self, message: str) -> None:
        self.spectrum_frequency = ()
        self.spectrum_magnitude = ()
        self.spectrum_phase = ()
        self.spectrum_raw_window = ()
        self.spectrum_processed_window = ()
        self.spectrum_dominant_hz = None
        self.spectrum_auxiliary_bpm = None
        self.spectrum_alignment = "—"
        self.spectrum_status = message

    def _queue_spectrum_window(self) -> None:
        sample_count = self.raw_sample_count
        if sample_count < self._spectrum_next_sample:
            return
        # Coalesce delayed spectral work to the newest complete second; raw
        # acquisition remains lossless and all intervening samples stay archived.
        self._spectrum_next_sample = (sample_count // 250 + 1) * 250
        start = sample_count - 250
        samples, _timestamps, lead_off, gaps = self._acquisition.samples_since(start)
        if len(samples) != 250:
            self._mark_spectrum_unavailable("ESPERANDO VENTANA CONTIGUA · 250 muestras")
            return
        if any(lead_off):
            self._mark_spectrum_unavailable("SIN SEÑAL · LEAD-OFF dentro de la ventana")
            return
        if any(gaps):
            self._mark_spectrum_unavailable("VENTANA NO VÁLIDA · pérdida de muestras detectada")
            return
        qrs_indices = tuple(index for index in self.r_peak_indices if start <= index < sample_count)
        self.spectrum_status = "PROCESANDO · DFT manual cooperativa"
        try:
            self._spectral_runtime.submit(
                tuple(samples), window_start_index=start, qrs_indices=qrs_indices,
                session_id=self._processed_session_id,
                is_current=lambda generation, session: (
                    generation == self._spectral_runtime.generation
                    and session == self._processed_session_id
                ),
                on_result=self._apply_spectrum_result,
                on_error=self._handle_spectrum_error,
            )
        except RuntimeError:
            self._mark_spectrum_unavailable("PENDIENTE · el análisis espectral requiere el loop asíncrono")

    def _apply_spectrum_result(self, result: dict) -> None:
        for name, value in result.items():
            setattr(self, name, value)

    def _handle_spectrum_error(self, error: Exception) -> None:
        log.error("Falló la DFT de la ventana ECG; la adquisición continúa", exc_info=error)
        self._mark_spectrum_unavailable(f"ANÁLISIS NO DISPONIBLE · {error}")

    def _apply_acquisition_snapshot(self, snapshot: dict) -> None:
        incoming_session = snapshot.get("session_id", 0)
        if self._processed_session_id != incoming_session:
            self._reset_signal_processing()
            self._processed_session_id = incoming_session
        for name, value in snapshot.items():
            setattr(self, name, value)
        try:
            samples, timestamps, lead_off, gaps = self._acquisition.samples_since(self._processed_cursor)
            if samples:
                self._processor.process_samples(
                    samples, timestamps, lead_off, gaps, self._processed_cursor,
                )
                self._processed_cursor += len(samples)
            for name, value in self._processor.snapshot(
                self.acquisition_status, self.sensor_status,
            ).items():
                setattr(self, name, value)
            self._queue_spectrum_window()
        except Exception as error:
            log.exception("Falló el procesamiento ECG; la captura original se conserva")
            self.detector_status = "DETECCIÓN NO DISPONIBLE"
            self.signal_quality = "DETECCIÓN NO DISPONIBLE"
            self.quality_warnings = (f"Error del procesador: {error}",)

    def configure_analysis_window(self, seconds: int) -> None:
        self._processor.configure_window(seconds)
        self.analysis_window_seconds = seconds
        self.analysis_window_samples = seconds * self.sample_rate
        for name, value in self._processor.snapshot(
            self.acquisition_status, self.sensor_status,
        ).items():
            setattr(self, name, value)

    async def refresh_serial_ports(self) -> None:
        ports, message = await self._acquisition.refresh_ports()
        self.available_ports = ports
        if self.port_status != "connected" and self.selected_port not in ports:
            self.selected_port = ports[0] if ports else ""
        if self.port_status != "connected":
            self.port_status = "unavailable" if self._acquisition.web or not ports else "disconnected"
        self.serial_message = message

    def select_serial_port(self, port: str | None) -> None:
        self.selected_port = port or ""

    async def connect_sensor(self) -> tuple[bool, str]:
        try:
            await self._acquisition.start_serial(self.selected_port)
            return True, "Puerto conectado; adquisición iniciada."
        except Exception as error:
            self.port_status = "disconnected"
            self.sensor_status = "disconnected"
            self.acquisition_status = "error"
            self.serial_message = str(error)
            return False, str(error)

    async def start_demo(self) -> None:
        await self._acquisition.start_demo()

    def pause_acquisition(self) -> None:
        self._acquisition.pause()

    def resume_acquisition(self) -> None:
        self._acquisition.resume()

    async def stop_acquisition(self) -> None:
        await self._acquisition.stop()

    def raw_ecg_samples(self) -> tuple[int, ...]:
        """Return unfiltered samples from the active or most recently stopped session."""
        return self._acquisition.raw_samples

    def raw_ecg_timestamps(self) -> tuple[float, ...]:
        """Return monotonic arrival timestamps paired with the original samples."""
        return self._acquisition.raw_timestamps

    async def load(self) -> None:
        self.data_status = "loading"
        self.data_error = ""
        try:
            await self._store.initialize()
            persisted_users = await self._users_db.list_users()
            if not persisted_users:
                persisted_users = self.login_manager.stored_records()
                await self._users_db.save_users(persisted_users)
            self.login_manager.load_records(persisted_users)
            self.users = self.login_manager.public_users()
            # Patient records are owner-scoped and remain hidden until a user signs in.
            self.patients = []
            self.data_status = "ready"
        except Exception as error:
            log.exception("No se pudieron cargar los datos locales")
            self.data_error = str(error)
            self.data_status = "error"

    def advance_admin_demo(self, owner_id: str, device_id: str, *, batch_size: int = 25) -> dict:
        """Advance an isolated deterministic stream; never touches AcquisitionService."""
        actor = self.current_user
        if not actor or actor.get("role") != "Administrador":
            raise PermissionError("Solo el administrador puede avanzar las señales DEMO globales.")
        snapshot = self.multiuser_monitor.advance_demo(actor, owner_id, device_id, batch_size=batch_size)
        self.admin_revision += 1
        return snapshot

    def set_theme(self, dark_mode: bool) -> None:
        self.dark_mode = dark_mode
