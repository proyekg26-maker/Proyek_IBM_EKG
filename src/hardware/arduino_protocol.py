"""Robust parsers for the two supported Arduino ECG serial formats."""

from dataclasses import dataclass


class ProtocolError(ValueError):
    """Raised when a serial line cannot be interpreted as an ECG sample."""


@dataclass(frozen=True)
class ECGSample:
    value: int
    lead_off: bool
    sequence: int | None = None


def parse_arduino_line(line: str | bytes) -> ECGSample | None:
    """Parse legacy ``value,lead_off,reserved`` and future ``ECG,seq,value,lead`` lines.

    Blank lines are ignored and returned as ``None``. Invalid non-empty data raises
    ``ProtocolError`` so callers can count/report malformed frames without crashing.
    """
    if isinstance(line, bytes):
        try:
            text = line.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError as error:
            raise ProtocolError("La trama serial no contiene texto UTF-8 válido.") from error
    else:
        text = str(line).lstrip("\ufeff")

    text = text.strip()
    if not text:
        return None

    fields = [part.strip() for part in text.split(",")]
    try:
        if len(fields) == 3:
            value = int(fields[0])
            lead_off = int(fields[1]) != 0
            return ECGSample(value=value, lead_off=lead_off)

        if len(fields) == 4 and fields[0].upper() == "ECG":
            sequence = int(fields[1])
            value = int(fields[2])
            lead_off = int(fields[3]) != 0
            return ECGSample(value=value, lead_off=lead_off, sequence=sequence)
    except ValueError as error:
        raise ProtocolError("La trama ECG contiene campos numéricos inválidos.") from error

    raise ProtocolError("Formato no reconocido. Se esperaba valor,lead_off,reservado o ECG,seq,valor,lead_off.")
