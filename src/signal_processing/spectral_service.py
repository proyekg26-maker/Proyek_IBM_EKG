"""Fase 9 windowed spectral analysis; independent from acquisition and Fase 8."""

from signal_processing.filters_conv import filtro_convulcion, filtro_mediana
from signal_processing.spectrum import (
    DISPLAY_MAX_HZ,
    FS,
    NFFT,
    calcular_fc,
    compute_reference_spectrum,
    frecuencia_dominante,
)

ANALYSIS_WINDOW_SAMPLES = NFFT
ANALYSIS_WINDOW_SECONDS = NFFT / FS


class SpectralAnalysisService:
    """Process immutable one-second snapshots without changing acquired samples.

    The original attached workflow applies a median-3 filter and the five-tap
    FIR before spectral analysis. This service reproduces that as a separate
    analysis chain; it never overwrites the original ADC or Fase 8 streams.
    """

    def __init__(self, sample_rate_hz: int = FS):
        if sample_rate_hz != FS:
            raise ValueError("La referencia espectral requiere Fs=250 Hz.")
        self.sample_rate_hz = sample_rate_hz
        self.last_window_end_index = 0

    async def analyze_window(
        self,
        raw_samples: tuple[int, ...],
        *,
        window_start_index: int,
        qrs_indices: tuple[int, ...] = (),
    ) -> dict:
        if len(raw_samples) != ANALYSIS_WINDOW_SAMPLES:
            raise ValueError("El análisis requiere una ventana completa de 250 muestras.")
        original = tuple(int(value) for value in raw_samples)
        median = filtro_mediana(original)
        filtered = filtro_convulcion(median)
        candidates = [index for index in qrs_indices
                      if window_start_index <= index < window_start_index + NFFT]
        local_r = candidates[-1] - window_start_index if candidates else None
        frequency, magnitude, phase = await compute_reference_spectrum(
            filtered, self.sample_rate_hz, local_r,
        )
        if frequency is None:
            raise RuntimeError("La ventana espectral quedó incompleta durante el cálculo.")
        self.last_window_end_index = window_start_index + NFFT
        return {
            "spectrum_raw_window": original,
            "spectrum_processed_window": tuple(filtered),
            "spectrum_frequency": tuple(frequency),
            "spectrum_magnitude": tuple(magnitude),
            "spectrum_phase": tuple(phase),
            "spectrum_dominant_hz": frecuencia_dominante(frequency, magnitude),
            "spectrum_auxiliary_bpm": calcular_fc(filtered, self.sample_rate_hz),
            "spectrum_alignment": "QRS válido · Fase 8" if local_r is not None else "Pico máximo · respaldo original",
            "spectrum_window_start_index": window_start_index,
            "spectrum_window_end_index": window_start_index + NFFT,
            "spectrum_status": "LISTO · ventana 1 s · 250 muestras",
            "spectrum_nyquist_hz": self.sample_rate_hz / 2,
            "spectrum_resolution_hz": self.sample_rate_hz / NFFT,
            "spectrum_window_seconds": ANALYSIS_WINDOW_SECONDS,
            "spectrum_display_max_hz": DISPLAY_MAX_HZ,
        }
