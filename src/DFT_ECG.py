"""Compatibility exports for the supplied DFT_ECG.py API."""

from signal_processing.spectrum import (
    FS,
    calcular_fc,
    espectro_ecg,
    espectro_ecg_async,
    espectro_ecg_con_qrs,
)

__all__ = [
    "FS", "espectro_ecg", "espectro_ecg_con_qrs", "espectro_ecg_async", "calcular_fc",
]
