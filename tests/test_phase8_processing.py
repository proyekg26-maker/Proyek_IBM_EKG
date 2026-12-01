"""Deterministic Fase 8 tests; no NumPy, SciPy, hardware, or external data required."""

import asyncio
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from services.acquisition_service import AcquisitionService
from state import AppState
from signal_processing.bpm import BPMTracker
from signal_processing.qrs_detector import BeatDetection, PanTompkinsDetector
from signal_processing.quality import (
    ACCEPTABLE, LOW, NO_SIGNAL, PROCESSING, UNAVAILABLE, UNSTABLE,
    assess_quality,
)

FS = 250


def make_ecg(duration_s=18, bpm=75, noise_counts=0.0, varying_amplitude=False):
    """Synthetic ECG with annotated R indices; values remain in 10-bit ADC range."""
    count = int(duration_s * FS)
    rr_samples = round(60 * FS / bpm)
    r_indices = list(range(round(0.70 * FS), count - FS // 2, rr_samples))
    rng = random.Random(4208)
    values = []
    for index in range(count):
        t = index / FS
        value = 512 + 2.0 * math.sin(2 * math.pi * 0.25 * t)
        if noise_counts:
            value += rng.uniform(-noise_counts, noise_counts)
        for beat_number, r_index in enumerate(r_indices):
            delta = (index - r_index) / FS
            r_amp = (185.0 if beat_number % 2 else 270.0) if varying_amplitude else 235.0
            value += 20 * math.exp(-0.5 * ((delta + 0.18) / 0.035) ** 2)
            value -= 38 * math.exp(-0.5 * ((delta + 0.025) / 0.010) ** 2)
            value += r_amp * math.exp(-0.5 * (delta / 0.012) ** 2)
            value -= 55 * math.exp(-0.5 * ((delta - 0.026) / 0.014) ** 2)
            value += 48 * math.exp(-0.5 * ((delta - 0.28) / 0.075) ** 2)
        values.append(max(0, min(1023, int(round(value)))))
    return values, r_indices


def run_in_batches(values, batch_size):
    detector = PanTompkinsDetector(FS, 10)
    beats = []
    filtered = []
    for start in range(0, len(values), batch_size):
        block_values = values[start:start + batch_size]
        block_times = [index / FS for index in range(start, start + len(block_values))]
        block = detector.process_block(block_values, start, block_times)
        filtered.extend(block.filtered)
        beats.extend(block.beats)
    return detector, beats, filtered


class PanTompkinsTests(unittest.TestCase):
    def test_synthetic_known_rate_with_noise_and_amplitude_variation(self):
        values, annotated = make_ecg(noise_counts=5.0, varying_amplitude=True)
        detector, beats, filtered = run_in_batches(values, 10)
        self.assertEqual(len(filtered), len(values))
        self.assertTrue(detector.initialized)
        self.assertGreaterEqual(len(beats), 10)
        matched = sum(min(abs(beat.sample_index - expected) for beat in beats) <= 15 for expected in annotated)
        self.assertGreaterEqual(matched, 9)
        tracker = BPMTracker(FS)
        for beat in beats:
            tracker.add_beat(beat)
        result = tracker.result()
        self.assertIsNotNone(result.average_bpm)
        self.assertAlmostEqual(result.average_bpm, 75.0, delta=5.0)

    def test_block_processing_matches_contiguous_processing(self):
        values, _ = make_ecg(duration_s=12, bpm=60, noise_counts=1.0)
        whole_detector, whole_beats, whole_filtered = run_in_batches(values, len(values))
        block_detector, block_beats, block_filtered = run_in_batches(values, 10)
        self.assertEqual(whole_filtered, block_filtered)
        self.assertEqual(whole_beats, block_beats)
        self.assertEqual(whole_detector.initialized, block_detector.initialized)

    def test_detector_initializes_on_flatline_without_inventing_qrs(self):
        detector, beats, _ = run_in_batches([512] * (4 * FS), 10)
        self.assertTrue(detector.initialized)
        self.assertEqual(beats, [])

    def test_discontinuous_sample_indices_reset_stream_and_signal_gap(self):
        detector = PanTompkinsDetector(FS)
        first = [512] * FS
        second = [512] * FS
        detector.process_block(first, 0, [i / FS for i in range(len(first))])
        block = detector.process_block(second, FS + 1, [(FS + 1 + i) / FS for i in range(len(second))])
        self.assertTrue(block.gap_detected)
        self.assertEqual(detector.gap_count, 1)
        self.assertFalse(block.initialized)


class BPMTests(unittest.TestCase):
    def test_rr_and_bpm_use_sample_indices_and_reject_outlier(self):
        tracker = BPMTracker(FS, average_intervals=8)
        for index in (100, 300, 500, 1100):
            tracker.add_beat(BeatDetection(index, index / FS, 100.0))
        result = tracker.result()
        self.assertAlmostEqual(result.latest_rr_seconds, 0.8)
        self.assertAlmostEqual(result.latest_rr_ms, 800.0)
        self.assertAlmostEqual(result.instant_bpm, 75.0)
        self.assertAlmostEqual(result.average_bpm, 75.0)
        self.assertEqual(result.valid_intervals, 2)
        self.assertEqual(result.rejected_intervals, 1)
        self.assertEqual(result.latest_interval.elapsed_timestamp_seconds, 0.8)

    def test_bpm_is_none_until_two_valid_qrs(self):
        tracker = BPMTracker(FS)
        tracker.add_beat(BeatDetection(10, 0.04, 90))
        result = tracker.result()
        self.assertIsNone(result.instant_bpm)
        self.assertIsNone(result.average_bpm)


class QualityTests(unittest.TestCase):
    def test_missing_signal_and_lead_off(self):
        empty = assess_quality((), FS, "waiting", "waiting", False, False)
        lead_off = assess_quality([500] * 600, FS, "waiting", "lead_off", False, False)
        self.assertEqual(empty.status, NO_SIGNAL)
        self.assertEqual(lead_off.status, NO_SIGNAL)

    def test_insufficient_samples_and_interrupted_acquisition(self):
        short = assess_quality([512] * 100, FS, "running", "connected", False, False)
        stopped = assess_quality([512] * 1000, FS, "stopped", "disconnected", True, False)
        self.assertEqual(short.status, PROCESSING)
        self.assertEqual(stopped.status, UNAVAILABLE)

    def test_saturation_and_baseline_instability(self):
        saturated = assess_quality([1023] * 600, FS, "running", "connected", True, True)
        drift = [400] * 300 + [620] * 300
        unstable = assess_quality(drift, FS, "running", "connected", True, True)
        self.assertEqual(saturated.status, LOW)
        self.assertEqual(unstable.status, UNSTABLE)
        self.assertGreaterEqual(saturated.saturation_percent, 99.0)

    def test_real_measurement_inputs_can_be_acceptable(self):
        values, _ = make_ecg(duration_s=4, bpm=75, noise_counts=2)
        report = assess_quality(values, FS, "running", "connected", True, True)
        self.assertEqual(report.status, ACCEPTABLE)


class AcquisitionIntegrationTests(unittest.TestCase):
    def test_service_batches_reach_state_processor_and_originals_are_preserved(self):
        state = AppState(preferences=object(), web=True)
        service = state._acquisition
        service._reset_session()
        samples, annotated = make_ecg(duration_s=16, bpm=75, noise_counts=1.0)
        for index, value in enumerate(samples):
            service._record_sample(value, timestamp=index / FS)
        service._publish(
            acquisition_status="running", sensor_status="connected",
            port_status="connected", source_label="TEST FÍSICO SIMULADO",
        )
        self.assertEqual(state.raw_ecg_samples(), tuple(samples))
        self.assertEqual(state.raw_ecg_timestamps()[0], 0.0)
        self.assertEqual(len(state.raw_analysis_signal), state.analysis_window_samples)
        self.assertEqual(len(state.processed_ecg_signal), state.analysis_window_samples)
        self.assertGreaterEqual(state.qrs_count, 8)
        self.assertIsNotNone(state.bpm_average)
        self.assertAlmostEqual(state.bpm_average, 75.0, delta=5.0)
        self.assertTrue(any(min(abs(index - expected) for index in state.r_peak_indices) <= 15 for expected in annotated))


class AcquisitionLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.snapshots = []
        self.service = AcquisitionService(web=True, on_change=self.snapshots.append)

    async def asyncTearDown(self):
        await self.service.stop()

    async def test_demo_run_pause_resume_stop_keeps_raw_samples(self):
        await self.service.start_demo()
        await asyncio.sleep(0.11)
        self.assertGreater(len(self.service.raw_samples), 0)
        self.service.pause()
        paused_count = len(self.service.raw_samples)
        await asyncio.sleep(0.08)
        self.assertEqual(len(self.service.raw_samples), paused_count)
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "paused")
        self.service.resume()
        await asyncio.sleep(0.08)
        self.assertGreater(len(self.service.raw_samples), paused_count)
        await self.service.stop()
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "stopped")
        self.assertTrue(self.snapshots[-1]["is_demo"])
        self.assertGreaterEqual(len(self.service.raw_samples), paused_count)
        values, timestamps, lead_off, gaps = self.service.samples_since(0)
        self.assertEqual(len(values), len(timestamps))
        self.assertEqual(len(values), len(lead_off))
        self.assertEqual(len(values), len(gaps))
        self.assertFalse(any(lead_off))
        self.assertFalse(any(gaps))


if __name__ == "__main__":
    unittest.main()
