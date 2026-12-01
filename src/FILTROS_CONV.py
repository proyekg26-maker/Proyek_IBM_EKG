"""Compatibility exports for the supplied FILTROS_CONV.py API.

Implementations live once in ``signal_processing.filters_conv`` so the
original names remain importable without duplicating the FIR or DFT logic.
"""

from signal_processing.filters_conv import (
    FIR_KERNEL,
    convolucion,
    dft_ecg,
    filtro_convulcion,
    filtro_mediana,
)

__all__ = ["FIR_KERNEL", "convolucion", "filtro_mediana", "filtro_convulcion", "dft_ecg"]
