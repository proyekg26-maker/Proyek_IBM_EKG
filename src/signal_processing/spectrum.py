"""Fase 9 reference ECG spectrum and auxiliary peak-based rate estimate.

The reference behavior is intentionally retained: Fs=250 Hz, a 250-sample
Hamming window, mean removal, circular R alignment, the manual DFT, doubled
one-sided magnitude, unwrap + 5% phase mask, 0..40 Hz display, five-bin
smoothing, and relative magnitude normalization. No NumPy/SciPy dependency is
required in the app runtime.
"""

import math
from statistics import fmean, pstdev
from collections.abc import Iterable

from signal_processing.filters_conv import dft_ecg, dft_ecg_async

FS = 250
NFFT = 250
DISPLAY_MAX_HZ = 40.0
PHASE_MAGNITUDE_THRESHOLD = 0.05


def _as_floats(ecg: Iterable[float]) -> list[float]:
    return [float(value) for value in ecg]


def _roll(values: list[float], shift: int) -> list[float]:
    count = len(values)
    if not count:
        return []
    return [values[(index - shift) % count] for index in range(count)]


def _unwrap(phases: list[float]) -> list[float]:
    """Equivalent 1-D phase unwrap for the default π discontinuity threshold."""
    if not phases:
        return []
    output = [phases[0]]
    offset = 0.0
    previous = phases[0]
    for phase in phases[1:]:
        delta = phase - previous
        if delta > math.pi:
            offset -= 2 * math.pi * math.ceil((delta - math.pi) / (2 * math.pi))
        elif delta < -math.pi:
            offset += 2 * math.pi * math.ceil((-math.pi - delta) / (2 * math.pi))
        output.append(phase + offset)
        previous = phase
    return output


def _smooth_same(values: list[float]) -> list[float]:
    kernel = [1.0 / 5.0] * 5
    full = [0.0] * (len(values) + len(kernel) - 1)
    for n in range(len(full)):
        total = 0.0
        for k, value in enumerate(values):
            h_index = n - k
            if 0 <= h_index < len(kernel):
                total += value * kernel[h_index]
        full[n] = total
    start = (len(kernel) - 1) // 2
    return full[start:start + len(values)]


def _prepare_window(ecg: Iterable[float], fs: float, r_peak_index: int | None):
    values = _as_floats(ecg)
    if fs <= 0:
        raise ValueError("fs debe ser positivo.")
    if len(values) < NFFT:
        return None
    values = values[-NFFT:]
    mean_value = sum(values) / len(values)
    values = [value - mean_value for value in values]
    # Standard symmetric Hamming window, matching numpy.hamming(250).
    windowed = [
        value * (0.54 - 0.46 * math.cos(2 * math.pi * index / (NFFT - 1)))
        for index, value in enumerate(values)
    ]

    if r_peak_index is None:
        # Clearly identified legacy fallback. It is not claimed to be a QRS detection.
        selected_r = max(range(NFFT), key=windowed.__getitem__)
        alignment = "Pico máximo · respaldo original"
    else:
        selected_r = int(r_peak_index)
        if not 0 <= selected_r < NFFT:
            raise ValueError("El índice R debe estar dentro de la ventana de 250 muestras.")
        alignment = "QRS válido · Fase 8"
    displacement = NFFT // 2 - selected_r
    return _roll(windowed, displacement), alignment


def _spectrum_from_dft(transformed: list[complex], fs: float):
    raw_magnitude = [(2.0 * abs(value)) / NFFT for value in transformed[:NFFT // 2]]
    phases = _unwrap([math.atan2(value.imag, value.real) for value in transformed])[:NFFT // 2]
    maximum_raw = max(raw_magnitude, default=0.0)
    threshold = PHASE_MAGNITUDE_THRESHOLD * maximum_raw
    if maximum_raw > 0:
        phases = [phase if magnitude >= threshold else math.nan
                  for phase, magnitude in zip(phases, raw_magnitude)]
    else:
        # Zero-amplitude data has no usable phase; do not report artificial zeros.
        phases = [math.nan] * (NFFT // 2)

    frequencies = [index * fs / NFFT for index in range(NFFT // 2)]
    selected = [index for index, frequency in enumerate(frequencies) if frequency <= DISPLAY_MAX_HZ]
    frequencies = [frequencies[index] for index in selected]
    magnitude = [raw_magnitude[index] for index in selected]
    phase = [phases[index] for index in selected]
    magnitude = _smooth_same(magnitude)
    maximum = max(magnitude, default=0.0)
    if maximum > 0:
        magnitude = [value / maximum for value in magnitude]
    return frequencies, magnitude, phase


def espectro_ecg(ecg: Iterable[float], fs: float = FS):
    """Reference API: return ``frecuencia, magnitud_relativa, fase_rad``.

    The legacy maximum-amplitude alignment is used here. Call
    ``espectro_ecg_con_qrs`` when a valid Fase 8 R index is available.
    Incomplete windows retain the original ``(None, None, None)`` behavior.
    """
    prepared = _prepare_window(ecg, fs, None)
    if prepared is None:
        return None, None, None
    windowed, _alignment = prepared
    return tuple(_spectrum_from_dft(dft_ecg(windowed), fs))


def espectro_ecg_con_qrs(
    ecg: Iterable[float], fs: float = FS, r_peak_index: int | None = None,
):
    """Run the same reference spectrum, aligning to a valid local Fase 8 R index."""
    prepared = _prepare_window(ecg, fs, r_peak_index)
    if prepared is None:
        return None, None, None
    windowed, _alignment = prepared
    return tuple(_spectrum_from_dft(dft_ecg(windowed), fs))


async def espectro_ecg_async(
    ecg: Iterable[float], fs: float = FS, r_peak_index: int | None = None,
    *, bins_per_yield: int = 8,
):
    """Cooperative variant for a responsive Flet event loop; math remains manual DFT."""
    prepared = _prepare_window(ecg, fs, r_peak_index)
    if prepared is None:
        return None, None, None
    windowed, _alignment = prepared
    transformed = await dft_ecg_async(windowed, bins_per_yield=bins_per_yield)
    return tuple(_spectrum_from_dft(transformed, fs))


def _local_peaks(values: list[float], distance: int, prominence: float) -> list[int]:
    """Small deterministic find_peaks fallback for environments without SciPy."""
    candidates: list[int] = []
    index = 1
    while index < len(values) - 1:
        plateau_end = index
        while plateau_end + 1 < len(values) and values[plateau_end + 1] == values[index]:
            plateau_end += 1
        if values[index] > values[index - 1] and plateau_end < len(values) - 1 and values[plateau_end] > values[plateau_end + 1]:
            peak_index = (index + plateau_end) // 2
            peak_height = values[peak_index]
            left_min = peak_height
            left = peak_index - 1
            while left >= 0:
                left_min = min(left_min, values[left])
                if values[left] > peak_height:
                    break
                left -= 1
            right_min = peak_height
            right = peak_index + 1
            while right < len(values):
                right_min = min(right_min, values[right])
                if values[right] > peak_height:
                    break
                right += 1
            if peak_height - max(left_min, right_min) >= prominence:
                candidates.append(peak_index)
        index = plateau_end + 1

    # SciPy find_peaks enforces distance by retaining the tallest candidates first.
    selected: list[int] = []
    for candidate in sorted(candidates, key=lambda point: values[point], reverse=True):
        if all(abs(candidate - other) >= distance for other in selected):
            selected.append(candidate)
    return sorted(selected)


def calcular_fc(ecg: Iterable[float], fs: float = FS) -> float:
    """Preserved auxiliary find_peaks rate; zero means no valid estimate.

    Uses scipy.signal.find_peaks when installed, with the original minimum peak
    separation and standard-deviation prominence. A local-maxima equivalent is
    used on Pyodide where SciPy is generally unavailable. Fase 8 remains the
    primary BPM source in the UI.
    """
    values = _as_floats(ecg)
    if fs <= 0:
        raise ValueError("fs debe ser positivo.")
    if not values:
        return 0.0
    mean_value = sum(values) / len(values)
    centered = [value - mean_value for value in values]
    standard_deviation = pstdev(centered) if len(centered) > 1 else 0.0
    min_distance = int(fs * 0.45)
    try:
        from scipy.signal import find_peaks  # optional native-only reference implementation
        peaks, _properties = find_peaks(
            centered, distance=min_distance, prominence=standard_deviation,
        )
        peak_indices = [int(index) for index in peaks]
    except ImportError:
        peak_indices = _local_peaks(centered, min_distance, standard_deviation)
    if len(peak_indices) < 2:
        return 0.0
    rr_samples = [right - left for left, right in zip(peak_indices, peak_indices[1:])]
    rr_average_seconds = fmean(rr_samples) / fs
    return 60.0 / rr_average_seconds if rr_average_seconds > 0 else 0.0


def frecuencia_dominante(frecuencia: Iterable[float], magnitud: Iterable[float]) -> float | None:
    """Return the frequency of the maximum smoothed, normalized reference magnitude."""
    pairs = [(float(f), float(m)) for f, m in zip(frecuencia, magnitud)]
    if not pairs or max(m for _, m in pairs) <= 0:
        return None
    return max(pairs, key=lambda pair: pair[1])[0]


async def compute_reference_spectrum(ecg, fs: float = FS, r_peak_index: int | None = None):
    """Named alias useful to services; kept async to make the UI-safe path explicit."""
    return await espectro_ecg_async(ecg, fs, r_peak_index)
