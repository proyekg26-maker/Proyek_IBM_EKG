"""Deterministic, engineering-level ECG signal quality checks (not clinical grade)."""

from dataclasses import dataclass
from statistics import mean


NO_SIGNAL = "SIN SEÑAL"
UNSTABLE = "SEÑAL INESTABLE"
LOW = "CALIDAD BAJA"
ACCEPTABLE = "CALIDAD ACEPTABLE"
PROCESSING = "PROCESANDO"
UNAVAILABLE = "DETECCIÓN NO DISPONIBLE"


@dataclass(frozen=True)
class QualityReport:
    status: str
    warnings: tuple[str, ...]
    samples_evaluated: int
    saturation_percent: float
    baseline_range_counts: float | None
    high_frequency_rms_counts: float | None


def assess_quality(
    samples: tuple[int, ...] | list[int],
    sample_rate_hz: int,
    acquisition_status: str,
    sensor_status: str,
    detector_initialized: bool,
    detected_recently: bool,
    min_seconds: float = 2.0,
) -> QualityReport:
    """Assess lead state, sample sufficiency, saturation, drift, noise, and QRS presence.

    ADC count limits are heuristics because the application does not yet have a
    calibrated mV scale. They should not be interpreted as medical signal-quality
    thresholds.
    """
    values = tuple(int(value) for value in samples)
    if sensor_status == "lead_off":
        return QualityReport(NO_SIGNAL, ("Electrodos desconectados (lead-off).",), len(values), 0.0, None, None)
    if acquisition_status in ("stopped", "error", "interrupted"):
        return QualityReport(UNAVAILABLE, ("Adquisición interrumpida o detenida.",), len(values), 0.0, None, None)
    if acquisition_status == "waiting" and not values:
        return QualityReport(NO_SIGNAL, ("Esperando muestras de la fuente.",), 0, 0.0, None, None)
    if acquisition_status not in ("running", "paused", "waiting"):
        return QualityReport(UNAVAILABLE, ("Adquisición no disponible.",), len(values), 0.0, None, None)
    if sensor_status in ("disconnected", "simulated") and not values:
        return QualityReport(NO_SIGNAL, ("No hay muestras disponibles.",), 0, 0.0, None, None)
    if not values:
        return QualityReport(NO_SIGNAL, ("No hay muestras disponibles.",), 0, 0.0, None, None)
    if len(values) < max(20, int(sample_rate_hz * min_seconds)):
        return QualityReport(PROCESSING, ("Se necesitan al menos 2 s de señal para evaluar calidad.",), len(values), 0.0, None, None)

    saturated = sum(value <= 2 or value >= 1021 for value in values) / len(values) * 100
    # Compare means of up to ten equal chunks to find large baseline drift.
    chunk_size = max(1, len(values) // 10)
    chunk_means = [mean(values[i:i + chunk_size]) for i in range(0, len(values), chunk_size)]
    baseline_range = max(chunk_means) - min(chunk_means) if chunk_means else 0.0
    differences = [right - left for left, right in zip(values, values[1:])]
    noise_rms = (mean(value * value for value in differences) ** 0.5) if differences else 0.0

    warnings: list[str] = []
    if saturated >= 5.0:
        warnings.append(f"Saturación ADC en {saturated:.1f}% de la ventana.")
    if baseline_range >= 120:
        warnings.append("Línea base inestable (variación de segmentos ≥120 cuentas ADC).")
    if noise_rms >= 90:
        warnings.append("Ruido/variación rápida elevada (RMS de diferencias ≥90 cuentas ADC).")
    if not detector_initialized:
        warnings.append("Detector Pan–Tompkins aún se está inicializando.")
    if detector_initialized and not detected_recently:
        warnings.append("No se detectan complejos QRS recientes.")

    if saturated >= 5.0 or noise_rms >= 90:
        status = LOW
    elif baseline_range >= 120:
        status = UNSTABLE
    elif not detector_initialized:
        status = PROCESSING
    elif not detected_recently:
        status = UNAVAILABLE
    else:
        status = ACCEPTABLE
    return QualityReport(status, tuple(warnings), len(values), saturated, baseline_range, noise_rms)
