"""Clearly synthetic ECG-like waveform for the explicitly labelled demo source."""

import math
import random

def generate_demo_sample(sample_index: int, sample_rate_hz: int) -> int:
    """Return one 10-bit demo ADC value; never used for a physical serial source."""
    phase = (sample_index % sample_rate_hz) / sample_rate_hz

    def gaussian(center: float, width: float) -> float:
        return math.exp(-0.5 * ((phase - center) / width) ** 2)

    waveform = (
        512 + 26 * gaussian(0.18, 0.035) - 35 * gaussian(0.385, 0.012)
        + 260 * gaussian(0.405, 0.008) - 65 * gaussian(0.425, 0.012)
        + 72 * gaussian(0.68, 0.075)
    )
    return max(0, min(1023, int(waveform + random.uniform(-2.0, 2.0))))
