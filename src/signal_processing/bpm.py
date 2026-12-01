"""RR interval validation and rolling heart-rate estimates (not diagnosis)."""

from collections import deque
from dataclasses import dataclass
from statistics import mean, pstdev

from signal_processing.qrs_detector import BeatDetection


@dataclass(frozen=True)
class RRInterval:
    previous_index: int
    current_index: int
    previous_timestamp: float
    current_timestamp: float
    seconds: float
    milliseconds: float
    bpm: float
    elapsed_timestamp_seconds: float


@dataclass(frozen=True)
class BPMResult:
    instant_bpm: float | None
    average_bpm: float | None
    latest_rr_seconds: float | None
    latest_rr_ms: float | None
    average_rr_ms: float | None
    rr_std_ms: float | None
    seconds_since_qrs: float | None
    valid_intervals: int
    rejected_intervals: int
    latest_interval: RRInterval | None


class BPMTracker:
    """Compute RR from sample indices and mean per-interval BPM over recent beats."""

    def __init__(self, sample_rate_hz: int = 250, average_intervals: int = 8):
        if sample_rate_hz <= 0 or average_intervals < 1:
            raise ValueError("Fs y el tamaño del promedio deben ser positivos.")
        self.sample_rate_hz = sample_rate_hz
        self.average_intervals = average_intervals
        self._valid: deque[RRInterval] = deque(maxlen=average_intervals)
        self._previous: BeatDetection | None = None
        self._rejected = 0
        self.total_beats = 0

    def reset(self) -> None:
        self._valid.clear()
        self._previous = None
        self._rejected = 0
        self.total_beats = 0

    @property
    def intervals(self) -> tuple[RRInterval, ...]:
        return tuple(self._valid)

    def add_beat(self, beat: BeatDetection) -> RRInterval | None:
        self.total_beats += 1
        previous = self._previous
        self._previous = beat
        if previous is None:
            return None
        delta_samples = beat.sample_index - previous.sample_index
        rr_seconds = delta_samples / self.sample_rate_hz
        # Physiological plausibility bounds for this experimental display only:
        # 30–240 BPM. Invalid intervals never contribute to BPM statistics.
        if not 0.25 <= rr_seconds <= 2.0:
            self._rejected += 1
            return None
        if len(self._valid) >= 3:
            baseline = sorted(item.seconds for item in self._valid)
            median_rr = baseline[len(baseline) // 2]
            if abs(rr_seconds - median_rr) > max(0.20 * median_rr, 0.12):
                self._rejected += 1
                return None
        timestamp_delta = beat.timestamp - previous.timestamp
        interval = RRInterval(
            previous_index=previous.sample_index,
            current_index=beat.sample_index,
            previous_timestamp=previous.timestamp,
            current_timestamp=beat.timestamp,
            seconds=rr_seconds,
            milliseconds=rr_seconds * 1000,
            bpm=60.0 / rr_seconds,
            elapsed_timestamp_seconds=max(0.0, timestamp_delta),
        )
        self._valid.append(interval)
        return interval

    def result(self, now_timestamp: float | None = None) -> BPMResult:
        values = tuple(self._valid)
        latest = values[-1] if values else None
        average = mean(item.bpm for item in values) if values else None
        rr_mean = mean(item.milliseconds for item in values) if values else None
        rr_std = pstdev(item.milliseconds for item in values) if len(values) >= 2 else None
        since = None
        if self._previous is not None and now_timestamp is not None:
            since = max(0.0, now_timestamp - self._previous.timestamp)
        return BPMResult(
            instant_bpm=latest.bpm if latest else None,
            average_bpm=average,
            latest_rr_seconds=latest.seconds if latest else None,
            latest_rr_ms=latest.milliseconds if latest else None,
            average_rr_ms=rr_mean,
            rr_std_ms=rr_std,
            seconds_since_qrs=since,
            valid_intervals=len(values),
            rejected_intervals=self._rejected,
            latest_interval=latest,
        )
