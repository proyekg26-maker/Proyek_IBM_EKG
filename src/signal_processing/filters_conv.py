"""Reference median/FIR filters and the original manual ECG DFT.

This module preserves the equations and coefficients from FILTROS_CONV.py.
It deliberately uses only the Python standard library so it also imports in
Flet Studio/Pyodide. The FIR path calls the manual full convolution and takes
its central, input-length section (the original ``same`` behavior).
"""

import asyncio
import cmath
import math
from collections.abc import Iterable

FIR_KERNEL = (0.05, 0.15, 0.60, 0.15, 0.05)


def _values(signal: Iterable[float]) -> list[float]:
    return [float(value) for value in signal]


def convolucion(x: Iterable[float], h: Iterable[float]) -> list[float]:
    """Manual full discrete convolution: y[n] = sum_k x[k] h[n-k]."""
    signal = _values(x)
    kernel = _values(h)
    if not signal or not kernel:
        return []
    output = [0.0] * (len(signal) + len(kernel) - 1)
    for n in range(len(output)):
        total = 0.0
        for k, sample in enumerate(signal):
            kernel_index = n - k
            if 0 <= kernel_index < len(kernel):
                total += sample * kernel[kernel_index]
        output[n] = total
    return output


def filtro_mediana(signal: Iterable[float]) -> list[float]:
    """Three-sample median, matching scipy.signal.medfilt zero-edge padding."""
    values = _values(signal)
    padded = [0.0, *values, 0.0]
    return [sorted(padded[index:index + 3])[1] for index in range(len(values))]


def filtro_convulcion(signal: Iterable[float]) -> list[float]:
    """Apply the preserved 5-tap FIR by manual convolution, returning same length."""
    values = _values(signal)
    if not values:
        return []
    # This assignment was commented out in the supplied source, leaving y undefined.
    full = convolucion(values, FIR_KERNEL)
    start = (len(FIR_KERNEL) - 1) // 2
    return full[start:start + len(values)]


def _dft_bin(values: list[float], k: int) -> complex:
    """Compute one DFT bin using the reference complex-exponential equation."""
    count = len(values)
    total = 0j
    for n, sample in enumerate(values):
        exponent = -1j * 2 * math.pi * k * n / count
        total += sample * cmath.exp(exponent)
    return total


def dft_ecg(x: Iterable[float]) -> list[complex]:
    """Manual O(N²) DFT: X[k] = sum_n x[n] exp(-j 2πkn/N)."""
    values = _values(x)
    return [_dft_bin(values, k) for k in range(len(values))]


async def dft_ecg_async(
    x: Iterable[float], *, bins_per_yield: int = 8,
) -> list[complex]:
    """Same manual DFT, yielding between groups of bins for responsive Flet UI."""
    values = _values(x)
    if bins_per_yield < 1:
        raise ValueError("bins_per_yield debe ser un entero positivo.")
    output: list[complex] = []
    for k in range(len(values)):
        output.append(_dft_bin(values, k))
        if (k + 1) % bins_per_yield == 0:
            await asyncio.sleep(0)
    return output
