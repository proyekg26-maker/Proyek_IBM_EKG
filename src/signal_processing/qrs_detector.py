"""Stateful, dependency-free Pan–Tompkins-style QRS detector at 250 Hz.

The pipeline runs continuously across calls: Butterworth-style 5–15 Hz band-pass,
centered five-point derivative, squaring, 150 ms moving integration, local peak
candidates, adaptive signal/noise thresholds and search-back. Integrated peaks are
only candidates; the R sample is relocated on the filtered ECG within a local window.
The causal implementation reports a nominal algorithm delay of about 230 ms
(integration-window delay plus local-max confirmation); the located R index and
source timestamp refer back to the original sample timeline.
"""

from collections import deque
from dataclasses import dataclass
from typing import Iterable

from signal_processing.filters import PanTompkinsFrontEnd


@dataclass(frozen=True)
class BeatDetection:
    sample_index: int
    timestamp: float
    amplitude: float
    recovered: bool = False


@dataclass(frozen=True)
class ProcessingBlock:
    filtered: tuple[float, ...]
    beats: tuple[BeatDetection, ...]
    initialized: bool
    latency_samples: int
    gap_detected: bool = False


@dataclass(frozen=True)
class _Candidate:
    energy_index: int
    energy: float
    r_index: int
    timestamp: float
    amplitude: float


class PanTompkinsDetector:
    """Streaming QRS detector; calls to ``process_block`` retain all filter state."""

    def __init__(self, sample_rate_hz: int = 250, window_seconds: int = 10):
        if sample_rate_hz != 250:
            raise ValueError("Esta configuración validada nominalmente está fijada a Fs=250 Hz.")
        if window_seconds < 2:
            raise ValueError("La ventana de análisis debe ser de al menos 2 segundos.")
        self.sample_rate_hz = sample_rate_hz
        self.window_seconds = window_seconds
        self.window_samples = sample_rate_hz * window_seconds
        self.front_end = PanTompkinsFrontEnd(sample_rate_hz, integration_ms=150)
        self._refractory_samples = round(0.200 * sample_rate_hz)
        self._t_wave_samples = round(0.360 * sample_rate_hz)
        self._warmup_samples = 2 * sample_rate_hz
        self._history: deque[tuple[int, float, float, float]] = deque(maxlen=5 * sample_rate_hz)
        self._energy_points: deque[tuple[int, float]] = deque(maxlen=3)
        self._warmup_peaks: list[float] = []
        self._rejected: deque[_Candidate] = deque(maxlen=16)
        self._rr_samples: deque[int] = deque(maxlen=8)
        self._sample_count = 0
        self._initialized = False
        self._signal_level = 0.0
        self._noise_level = 0.0
        self._threshold = 0.0
        self._last_integrated_peak: int | None = None
        self._last_r_index: int | None = None
        self._last_r_amplitude = 0.0
        self._expected_next_index: int | None = None
        self.gap_count = 0

    @property
    def initialized(self) -> bool:
        return self._initialized

    @property
    def window_capacity(self) -> int:
        return self.window_samples

    @property
    def latency_samples(self) -> int:
        return round((self.front_end.integration_samples - 1) / 2) + 4

    @property
    def latest_rr_seconds(self) -> float | None:
        return self._rr_samples[-1] / self.sample_rate_hz if self._rr_samples else None

    def reset(self) -> None:
        self.front_end.reset()
        self._history.clear()
        self._energy_points.clear()
        self._warmup_peaks.clear()
        self._rejected.clear()
        self._rr_samples.clear()
        self._sample_count = 0
        self._initialized = False
        self._signal_level = self._noise_level = self._threshold = 0.0
        self._last_integrated_peak = self._last_r_index = None
        self._last_r_amplitude = 0.0
        self._expected_next_index = None

    def process_block(
        self,
        samples: Iterable[float],
        start_index: int,
        timestamps: Iterable[float],
    ) -> ProcessingBlock:
        sample_values = tuple(samples)
        sample_times = tuple(timestamps)
        if len(sample_values) != len(sample_times):
            raise ValueError("Cada muestra debe tener exactamente un timestamp.")
        gap_detected = (
            self._expected_next_index is not None
            and start_index != self._expected_next_index
        )
        if gap_detected:
            self.gap_count += 1
            self.reset()
        if sample_values:
            self._expected_next_index = start_index + len(sample_values)
        filtered_values: list[float] = []
        beats: list[BeatDetection] = []
        for offset, (raw, timestamp) in enumerate(zip(sample_values, sample_times)): 
            index = start_index + offset
            filtered, integrated = self.front_end.process(float(raw))
            self._history.append((index, float(raw), filtered, float(timestamp)))
            self._sample_count += 1
            filtered_values.append(filtered)
            if integrated is not None:
                energy_index = index - self.front_end.DERIVATIVE_DELAY_SAMPLES
                self._energy_points.append((energy_index, integrated))
                if len(self._energy_points) == 3:
                    left, peak, right = self._energy_points
                    if peak[1] >= left[1] and peak[1] > right[1]:
                        candidate = self._make_candidate(peak[0], peak[1])
                        if candidate is not None:
                            if self._initialized:
                                beats.extend(self._consider_candidate(candidate))
                            else:
                                self._warmup_peaks.append(peak[1])
            if not self._initialized and self._sample_count >= self._warmup_samples:
                self._initialize_thresholds()
        beats.sort(key=lambda beat: beat.sample_index)
        return ProcessingBlock(
            tuple(filtered_values), tuple(beats), self._initialized,
            self.latency_samples, gap_detected,
        )

    def _initialize_thresholds(self) -> None:
        peaks = [peak for peak in self._warmup_peaks if peak > 0]
        highest = max(peaks, default=0.0)
        self._signal_level = highest * 0.25
        self._noise_level = highest * 0.125
        self._recompute_threshold()
        # A flat/no-QRS recording is initialized too; it must report absence of
        # detections rather than remain in an endless warm-up state.
        self._initialized = True

    def _recompute_threshold(self) -> None:
        self._threshold = self._noise_level + 0.25 * (self._signal_level - self._noise_level)

    def _make_candidate(self, energy_index: int, energy: float) -> _Candidate | None:
        delay = round((self.front_end.integration_samples - 1) / 2) + self.front_end.DERIVATIVE_DELAY_SAMPLES
        estimate = energy_index - delay
        radius = round(0.080 * self.sample_rate_hz)
        nearby = [item for item in self._history if abs(item[0] - estimate) <= radius]
        if not nearby:
            return None
        r_index, _, filtered, timestamp = max(nearby, key=lambda item: abs(item[2]))
        return _Candidate(energy_index, energy, r_index, timestamp, abs(filtered))

    def _rr_reference(self) -> float | None:
        return sum(self._rr_samples) / len(self._rr_samples) if self._rr_samples else None

    def _consider_candidate(self, candidate: _Candidate) -> list[BeatDetection]:
        if self._last_integrated_peak is not None and candidate.energy_index - self._last_integrated_peak < self._refractory_samples:
            self._noise_level = 0.125 * candidate.energy + 0.875 * self._noise_level
            self._recompute_threshold()
            return []

        self._last_integrated_peak = candidate.energy_index
        recovered = self._search_back(candidate)
        if candidate.energy >= self._threshold:
            if self._is_t_wave(candidate):
                self._noise_level = 0.125 * candidate.energy + 0.875 * self._noise_level
                self._recompute_threshold()
                return recovered
            self._accept(candidate, recovered=False)
            return recovered + [BeatDetection(candidate.r_index, candidate.timestamp, candidate.amplitude)]

        self._noise_level = 0.125 * candidate.energy + 0.875 * self._noise_level
        self._rejected.append(candidate)
        self._recompute_threshold()
        if recovered:
            return recovered
        rr_reference = self._rr_reference()
        secondary = self._noise_level + 0.125 * (self._signal_level - self._noise_level)
        overdue = (
            self._last_r_index is not None and rr_reference is not None
            and candidate.r_index - self._last_r_index > 1.66 * rr_reference
        )
        if overdue and candidate.energy >= secondary:
            self._accept(candidate, recovered=True)
            return [BeatDetection(candidate.r_index, candidate.timestamp, candidate.amplitude, True)]
        return []

    def _search_back(self, current: _Candidate) -> list[BeatDetection]:
        rr_reference = self._rr_reference()
        if self._last_r_index is None or rr_reference is None:
            return []
        if current.r_index - self._last_r_index <= 1.66 * rr_reference:
            return []
        secondary = self._noise_level + 0.125 * (self._signal_level - self._noise_level)
        choices = [
            item for item in self._rejected
            if self._last_r_index < item.r_index < current.r_index
            and item.energy >= secondary
            and item.r_index - self._last_r_index >= self._refractory_samples
        ]
        self._rejected.clear()
        if not choices:
            return []
        recovered = max(choices, key=lambda item: item.energy)
        self._accept(recovered, recovered=True)
        return [BeatDetection(recovered.r_index, recovered.timestamp, recovered.amplitude, True)]

    def _is_t_wave(self, candidate: _Candidate) -> bool:
        if self._last_r_index is None:
            return False
        separation = candidate.r_index - self._last_r_index
        return separation < self._t_wave_samples and candidate.amplitude < 0.5 * self._last_r_amplitude

    def _accept(self, candidate: _Candidate, recovered: bool) -> None:
        if self._last_r_index is not None:
            rr = candidate.r_index - self._last_r_index
            if rr >= self._refractory_samples:
                self._rr_samples.append(rr)
        self._last_r_index = candidate.r_index
        self._last_r_amplitude = candidate.amplitude
        self._signal_level = 0.125 * candidate.energy + 0.875 * self._signal_level
        self._recompute_threshold()
        self._rejected = deque(
            (item for item in self._rejected if item.r_index > candidate.r_index), maxlen=16
        )
