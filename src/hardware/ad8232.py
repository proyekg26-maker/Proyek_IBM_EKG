"""Small AD8232 framing adapter; signal interpretation is intentionally deferred."""

from hardware.arduino_protocol import ECGSample, parse_arduino_line


class AD8232Adapter:
    """Convert Arduino serial lines to normalized sample records."""

    def parse(self, line: str | bytes) -> ECGSample | None:
        return parse_arduino_line(line)

    @staticmethod
    def sensor_status(sample: ECGSample) -> str:
        """Report lead-off distinctly; otherwise confirm valid frames with leads on."""
        return "lead_off" if sample.lead_off else "connected"
