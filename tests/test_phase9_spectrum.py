"""Reproducible reference checks for Phase 9 ECG DFT, magnitude, and phase."""

import asyncio
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from signal_processing.filters_conv import (
    FIR_KERNEL,
    convolucion,
    dft_ecg,
    filtro_convulcion,
    filtro_mediana,
)
from signal_processing.spectrum import (
    DISPLAY_MAX_HZ,
    FS,
    NFFT,
    calcular_fc,
    espectro_ecg,
    espectro_ecg_async,
    espectro_ecg_con_qrs,
    frecuencia_dominante,
)
from signal_processing.spectral_service import SpectralAnalysisService
from services.spectral_runtime import SpectralRuntime


def sine(frequency_hz, *, duration=1.0, sample_rate=FS, amplitude=1.0, dc=0.0):
    return [dc + amplitude * math.sin(2 * math.pi * frequency_hz * index / sample_rate)
            for index in range(round(duration * sample_rate))]


def synthetic_ecg(duration_s=8, bpm=75, noise=0.0):
    count = round(duration_s * FS)
    rr = round(60 * FS / bpm)
    annotated = list(range(90, count, rr))
    rng = random.Random(9009)
    values = []
    for index in range(count):
        value = 512.0 + 3.0 * math.sin(2 * math.pi * 0.2 * index / FS)
        value += rng.uniform(-noise, noise) if noise else 0.0
        for r_index in annotated:
            delta = (index - r_index) / FS
            value += -35 * math.exp(-0.5 * ((delta + 0.025) / 0.01) ** 2)
            value += 240 * math.exp(-0.5 * (delta / 0.012) ** 2)
            value += -50 * math.exp(-0.5 * ((delta - 0.025) / 0.012) ** 2)
        values.append(value)
    return values, annotated


class ManualDFTTests(unittest.TestCase):
    def test_manual_dft_matches_known_complex_equation(self):
        values = [1.0, 2.0, -1.0, 0.5]
        result = dft_ecg(values)
        for k, actual in enumerate(result):
            expected = sum(value * complex(math.cos(-2 * math.pi * k * n / len(values)),
                                           math.sin(-2 * math.pi * k * n / len(values)))
                           for n, value in enumerate(values))
            self.assertAlmostEqual(actual.real, expected.real, places=10)
            self.assertAlmostEqual(actual.imag, expected.imag, places=10)

    def test_manual_dft_comparison_to_numpy_fft_when_available(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy no forma parte del runtime del proyecto")
        values = [math.sin(2 * math.pi * 7 * index / 64) + 0.2 for index in range(64)]
        expected = np.fft.fft(np.asarray(values, dtype=float))
        actual = dft_ecg(values)
        for left, right in zip(actual, expected):
            self.assertAlmostEqual(left.real, float(right.real), places=8)
            self.assertAlmostEqual(left.imag, float(right.imag), places=8)

    def test_sines_have_expected_dominant_integer_bins(self):
        for test_frequency in (5, 10, 20):
            frequencies, magnitude, phase = espectro_ecg(sine(test_frequency))
            self.assertEqual(len(frequencies), 41)
            self.assertAlmostEqual(frequencies[round(test_frequency)], test_frequency)
            self.assertEqual(frecuencia_dominante(frequencies, magnitude), float(test_frequency))
            self.assertAlmostEqual(max(magnitude), 1.0)
            self.assertTrue(any(math.isfinite(value) for value in phase))

    def test_nfft_frequency_resolution_and_nyquist(self):
        self.assertEqual(FS, 250)
        self.assertEqual(NFFT, 250)
        self.assertEqual(FS / NFFT, 1.0)
        self.assertEqual(NFFT / FS, 1.0)
        self.assertEqual(FS / 2, 125)
        self.assertEqual(DISPLAY_MAX_HZ, 40.0)

    def test_dc_offset_is_removed_before_spectrum(self):
        base = sine(10, amplitude=24)
        shifted = [value + 700 for value in base]
        first = espectro_ecg(base)
        second = espectro_ecg(shifted)
        for first_value, second_value in zip(first[1], second[1]):
            self.assertAlmostEqual(first_value, second_value, places=8)

    def test_magnitude_is_relative_and_noise_does_not_change_shape_contract(self):
        rng = random.Random(9010)
        values = [sample + rng.uniform(-0.15, 0.15) for sample in sine(10)]
        frequencies, magnitude, _phase = espectro_ecg(values)
        self.assertEqual((frequencies[0], frequencies[-1]), (0.0, 40.0))
        self.assertAlmostEqual(max(magnitude), 1.0)
        self.assertGreater(magnitude[10], magnitude[2])

    def test_hamming_window_matches_symmetric_250_point_definition(self):
        values = [float(index) for index in range(NFFT)]
        prepared, _alignment = __import__("signal_processing.spectrum", fromlist=["_prepare_window"])._prepare_window(values, FS, 0)
        mean = sum(values) / NFFT
        first_windowed = (values[0] - mean) * 0.08
        # R=0 is rolled to NFFT/2, so the original first element lands at index 125.
        self.assertAlmostEqual(prepared[NFFT // 2], first_windowed, places=10)

    def test_peak_alignment_uses_phase8_index_and_legacy_fallback(self):
        values = [0.0] * NFFT
        values[41] = 10.0
        values[173] = 30.0
        _, _, phase_qrs = espectro_ecg_con_qrs(values, FS, r_peak_index=41)
        _, _, phase_fallback = espectro_ecg(values, FS)
        self.assertEqual(len(phase_qrs), 41)
        self.assertEqual(len(phase_fallback), 41)
        self.assertNotEqual(phase_qrs, phase_fallback)

    def test_short_and_zero_amplitude_windows_do_not_fabricate_values(self):
        self.assertEqual(espectro_ecg([1.0] * 249), (None, None, None))
        frequencies, magnitude, phase = espectro_ecg([512.0] * NFFT)
        self.assertEqual(len(frequencies), 41)
        self.assertTrue(all(value == 0.0 for value in magnitude))
        self.assertTrue(all(math.isnan(value) for value in phase))
        self.assertIsNone(frecuencia_dominante(frequencies, magnitude))

    def test_phase_threshold_matches_unwrapped_manual_dft_bins(self):
        from signal_processing.spectrum import _prepare_window, _unwrap
        prepared, _alignment = _prepare_window(sine(5), FS, None)
        transformed = dft_ecg(prepared)
        raw_magnitude = [2 * abs(value) / NFFT for value in transformed[:NFFT // 2]]
        expected_phase = _unwrap([math.atan2(value.imag, value.real) for value in transformed])[:NFFT // 2]
        threshold = 0.05 * max(raw_magnitude)
        _frequencies, _magnitude, phase = espectro_ecg(sine(5))
        self.assertTrue(any(math.isnan(value) for value in phase))
        self.assertTrue(any(math.isfinite(value) for value in phase))
        for index, value in enumerate(phase):
            if raw_magnitude[index] < threshold:
                self.assertTrue(math.isnan(value))
            else:
                self.assertAlmostEqual(value, expected_phase[index], places=9)

    def test_five_tap_median_and_manual_fir_are_preserved_and_callable(self):
        self.assertEqual(FIR_KERNEL, (0.05, 0.15, 0.60, 0.15, 0.05))
        self.assertEqual(convolucion([1, 2], [1, 1]), [1, 3, 2])
        self.assertEqual(filtro_mediana([10, 10, 100, 10, 10]), [10, 10, 10, 10, 10])
        filtered = filtro_convulcion([0, 0, 100, 0, 0])
        self.assertEqual(len(filtered), 5)
        self.assertAlmostEqual(filtered[2], 60.0)

    def test_auxiliary_calcular_fc_known_rate_and_unavailable(self):
        values, _annotated = synthetic_ecg(duration_s=12, bpm=75)
        bpm = calcular_fc(values, FS)
        self.assertAlmostEqual(bpm, 75.0, delta=2.0)
        self.assertEqual(calcular_fc([0.0] * FS, FS), 0.0)


class StreamingSpectrumTests(unittest.IsolatedAsyncioTestCase):
    async def test_async_dft_matches_sync_manual_dft(self):
        values = [math.sin(2 * math.pi * 5 * index / NFFT) for index in range(NFFT)]
        from signal_processing.filters_conv import dft_ecg_async
        async_result = await dft_ecg_async(values, bins_per_yield=7)
        sync_result = dft_ecg(values)
        for left, right in zip(async_result, sync_result):
            self.assertAlmostEqual(left.real, right.real, places=10)
            self.assertAlmostEqual(left.imag, right.imag, places=10)

    async def test_async_reference_spectrum_matches_sync_contract(self):
        values = sine(10)
        expected = espectro_ecg(values)
        actual = await espectro_ecg_async(values, bins_per_yield=5)
        for expected_list, actual_list in zip(expected, actual):
            for expected_value, actual_value in zip(expected_list, actual_list):
                if math.isnan(expected_value):
                    self.assertTrue(math.isnan(actual_value))
                else:
                    self.assertAlmostEqual(expected_value, actual_value, places=9)

    async def test_full_window_service_processes_isolated_original_samples(self):
        service = SpectralAnalysisService(FS)
        raw = tuple(round(512 + 100 * math.sin(2 * math.pi * 10 * index / FS)) for index in range(NFFT))
        result = await service.analyze_window(raw, window_start_index=500, qrs_indices=(550,))
        self.assertEqual(result["spectrum_raw_window"], raw)
        self.assertEqual(len(result["spectrum_processed_window"]), NFFT)
        self.assertEqual(result["spectrum_resolution_hz"], 1.0)
        self.assertEqual(result["spectrum_window_seconds"], 1.0)
        self.assertEqual(result["spectrum_alignment"], "QRS válido · Fase 8")
        self.assertAlmostEqual(result["spectrum_dominant_hz"], 10.0, delta=1.0)

    async def test_incomplete_spectral_window_is_rejected(self):
        service = SpectralAnalysisService(FS)
        with self.assertRaises(ValueError):
            await service.analyze_window((512,) * 249, window_start_index=0)

    async def test_runtime_coalesces_pending_analysis_to_latest_window(self):
        runtime = SpectralRuntime(FS)
        results = []
        errors = []
        is_current = lambda generation, session: generation == runtime.generation and session == 7
        callbacks = dict(session_id=7, is_current=is_current, on_result=results.append, on_error=errors.append)
        runtime.submit((500,) * NFFT, window_start_index=0, qrs_indices=(), **callbacks)
        task = runtime._task
        runtime.submit((510,) * NFFT, window_start_index=NFFT, qrs_indices=(), **callbacks)
        await task
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["spectrum_window_start_index"], NFFT)
        self.assertEqual(results[0]["spectrum_raw_window"], (510,) * NFFT)

    async def test_runtime_discards_result_after_session_reset(self):
        runtime = SpectralRuntime(FS)
        results = []
        errors = []
        runtime.submit(
            (512,) * NFFT, window_start_index=0, qrs_indices=(), session_id=7,
            is_current=lambda generation, session: generation == runtime.generation and session == 7,
            on_result=results.append, on_error=errors.append,
        )
        task = runtime._task
        runtime.reset()
        await task
        self.assertEqual(errors, [])
        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
