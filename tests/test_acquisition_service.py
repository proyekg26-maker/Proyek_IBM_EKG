"""Simulation and lifecycle tests for ECG acquisition (no physical hardware)."""

import asyncio
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from services.acquisition_service import AcquisitionService, SAMPLE_RATE_HZ, UPDATE_BATCH


class AcquisitionServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.snapshots = []
        self.service = AcquisitionService(web=True, on_change=self.snapshots.append)

    async def asyncTearDown(self):
        await self.service.stop()

    async def test_demo_preserves_raw_samples_and_source_after_stop(self):
        await self.service.start_demo()
        await asyncio.sleep(0.12)
        await self.service.stop()

        samples = self.service.raw_samples
        timestamps = self.service.raw_timestamps
        self.assertGreaterEqual(len(samples), UPDATE_BATCH)
        self.assertEqual(len(samples), len(timestamps))
        self.assertTrue(all(0 <= value <= 1023 for value in samples))
        self.assertTrue(all(a <= b for a, b in zip(timestamps, timestamps[1:])))
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "stopped")
        self.assertEqual(self.snapshots[-1]["source_label"], "MODO DEMOSTRACIÓN")
        self.assertTrue(self.snapshots[-1]["is_demo"])
        self.assertEqual(self.snapshots[-1]["raw_sample_count"], len(samples))
        self.assertEqual(self.snapshots[-1]["sample_rate"], SAMPLE_RATE_HZ)

    async def test_pause_resume_stop_states(self):
        await self.service.start_demo()
        await asyncio.sleep(0.09)
        self.service.pause()
        paused_count = len(self.service.raw_samples)
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "paused")

        await asyncio.sleep(0.09)
        self.assertEqual(len(self.service.raw_samples), paused_count)

        self.service.resume()
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "running")
        await asyncio.sleep(0.09)
        self.assertGreater(len(self.service.raw_samples), paused_count)

        await self.service.stop()
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "stopped")
        self.assertGreater(self.snapshots[-1]["raw_sample_count"], paused_count)

    async def test_new_session_clears_previous_session_explicitly(self):
        await self.service.start_demo()
        await asyncio.sleep(0.06)
        first_count = len(self.service.raw_samples)
        self.assertGreater(first_count, 0)
        await self.service.start_demo()
        self.assertEqual(len(self.service.raw_samples), 0)
        await self.service.stop()

    async def test_raw_samples_are_unmodified_and_sequence_gaps_counted(self):
        self.service._record_sample(123, sequence=20, timestamp=1.0)
        self.service._record_sample(876, sequence=22, timestamp=1.004)
        self.assertEqual(self.service.raw_samples, (123, 876))
        self.assertEqual(self.service.raw_timestamps, (1.0, 1.004))
        self.service._publish()
        self.assertEqual(self.snapshots[-1]["sequence_gaps"], 1)

    async def test_serial_run_pause_resume_queues_and_commits_every_frame(self):
        class FakeSerial:
            def __init__(self):
                self.lines = asyncio.Queue()
                self.active_port = None

            async def connect(inner_self, port):
                inner_self.active_port = port

            async def read_line(inner_self):
                return await inner_self.lines.get()

            async def disconnect(inner_self):
                inner_self.active_port = None

        fake_serial = FakeSerial()
        self.service.serial = fake_serial
        await self.service.start_serial("COM_TEST")
        await fake_serial.lines.put(b"ECG,1,401,0\n")
        await fake_serial.lines.put(b"ECG,2,402,0\n")
        await asyncio.sleep(0.02)
        self.assertEqual(self.service.raw_samples, (401, 402))
        self.assertEqual(self.snapshots[-1]["source_label"], "AD8232 · SERIAL FÍSICO · COM_TEST")

        self.service.pause()
        await fake_serial.lines.put(b"ECG,3,403,0\n")
        await fake_serial.lines.put(b"ECG,4,404,0\n")
        await asyncio.sleep(0.02)
        self.assertEqual(self.service.raw_samples, (401, 402))
        self.service.resume()
        self.assertEqual(self.service.raw_samples, (401, 402, 403, 404))
        await self.service.stop()
        self.assertEqual(self.snapshots[-1]["acquisition_status"], "stopped")
        self.assertEqual(self.service.raw_samples, (401, 402, 403, 404))


if __name__ == "__main__":
    unittest.main()
