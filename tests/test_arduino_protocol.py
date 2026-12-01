"""Unit tests for supported Arduino serial frame formats."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from hardware.arduino_protocol import ECGSample, ProtocolError, parse_arduino_line


class ArduinoProtocolTests(unittest.TestCase):
    def test_legacy_frame(self):
        self.assertEqual(parse_arduino_line("350,0,0\r\n"), ECGSample(350, False))
        self.assertEqual(parse_arduino_line(b"512,1,0"), ECGSample(512, True))

    def test_future_frame(self):
        self.assertEqual(parse_arduino_line("ECG,1000,512,0"), ECGSample(512, False, 1000))

    def test_blank_line_is_ignored(self):
        self.assertIsNone(parse_arduino_line("  \r\n"))

    def test_invalid_frame_is_reported(self):
        with self.assertRaises(ProtocolError):
            parse_arduino_line("not,a,frame")


if __name__ == "__main__":
    unittest.main()
