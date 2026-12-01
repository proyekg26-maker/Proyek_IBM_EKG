"""Streaming, dependency-free filters used by the Pan-Tompkins pipeline.

The QRS band-pass is a cascade of 2nd-order Butterworth high-pass (5 Hz) and
low-pass (15 Hz) biquads, total order four, designed by the bilinear transform.
At the nominal 250 Hz sampling rate this retains the usual QRS band while
rejecting baseline drift and high-frequency noise. These are analysis filters;
the acquisition service continues to retain untouched ADC samples.
"""

import math
from collections import deque


class Biquad:
    """Direct-form-II-transposed second-order IIR section."""

    def __init__(self, b0: float, b1: float, b2: float, a1: float, a2: float):
        self.b0, self.b1, self.b2 = b0, b1, b2
        self.a1, self.a2 = a1, a2
        self.reset()

    def reset(self) -> None:
        self._z1 = 0.0
        self._z2 = 0.0

    def process(self, value: float) -> float:
        output = self.b0 * value + self._z1
        self._z1 = self.b1 * value - self.a1 * output + self._z2
        self._z2 = self.b2 * value - self.a2 * output
        return output


def _butterworth_biquad(sample_rate_hz: float, cutoff_hz: float, mode: str) -> Biquad:
    if sample_rate_hz <= 0 or not 0 < cutoff_hz < sample_rate_hz / 2:
        raise ValueError("La frecuencia de corte debe estar entre 0 y Nyquist.")
    omega = 2 * math.pi * cutoff_hz / sample_rate_hz
    cosine = math.cos(omega)
    alpha = math.sin(omega) / math.sqrt(2)  # Q=1/sqrt(2), Butterworth pole pair
    a0 = 1 + alpha
    if mode == "lowpass":
        b0, b1, b2 = (1 - cosine) / 2, 1 - cosine, (1 - cosine) / 2
    elif mode == "highpass":
        b0, b1, b2 = (1 + cosine) / 2, -(1 + cosine), (1 + cosine) / 2
    else:
        raise ValueError(f"Modo de filtro no válido: {mode}")
    return Biquad(b0 / a0, b1 / a0, b2 / a0,
                  -2 * cosine / a0, (1 - alpha) / a0)


class BandpassFilter:
    """4th-order 5–15 Hz Butterworth-style cascade for streaming ECG."""

    def __init__(self, sample_rate_hz: int = 250, low_hz: float = 5.0, high_hz: float = 15.0):
        if low_hz >= high_hz:
            raise ValueError("El corte bajo debe ser menor que el corte alto.")
        self.sample_rate_hz = sample_rate_hz
        self.low_hz = low_hz
        self.high_hz = high_hz
        self._sections = (
            _butterworth_biquad(sample_rate_hz, low_hz, "highpass"),
            _butterworth_biquad(sample_rate_hz, high_hz, "lowpass"),
        )

    def reset(self) -> None:
        for section in self._sections:
            section.reset()

    def process(self, value: float) -> float:
        output = float(value)
        for section in self._sections:
            output = section.process(output)
        return output


class PanTompkinsFrontEnd:
    """Streaming band-pass, five-point derivative, square, and moving integration."""

    DERIVATIVE_DELAY_SAMPLES = 2

    def __init__(self, sample_rate_hz: int = 250, integration_ms: float = 150.0):
        if sample_rate_hz < 50:
            raise ValueError("La frecuencia de muestreo es demasiado baja para este filtro.")
        self.sample_rate_hz = sample_rate_hz
        self.integration_samples = max(2, round(sample_rate_hz * integration_ms / 1000))
        self.bandpass = BandpassFilter(sample_rate_hz)
        self._derivative_history: deque[float] = deque(maxlen=5)
        self._energy_history: deque[float] = deque(maxlen=self.integration_samples)
        self._energy_sum = 0.0

    def reset(self) -> None:
        self.bandpass.reset()
        self._derivative_history.clear()
        self._energy_history.clear()
        self._energy_sum = 0.0

    def process(self, value: float) -> tuple[float, float | None]:
        filtered = self.bandpass.process(value)
        self._derivative_history.append(filtered)
        if len(self._derivative_history) < 5:
            return filtered, None
        x = self._derivative_history
        # Backward realization of the centered 5-point derivative, labeled at n-2.
        derivative = (2*x[4] + x[3] - x[1] - 2*x[0]) * self.sample_rate_hz / 8
        energy = derivative * derivative
        if len(self._energy_history) == self.integration_samples:
            self._energy_sum -= self._energy_history[0]
        self._energy_history.append(energy)
        self._energy_sum += energy
        integrated = self._energy_sum / len(self._energy_history)
        return filtered, integrated
