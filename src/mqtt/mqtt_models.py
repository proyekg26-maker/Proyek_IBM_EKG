"""Versioned JSON message validation for MQTT ECG batches."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Iterable

from mqtt.mqtt_topics import validate_identifier

SCHEMA_VERSION = 1
PROJECT_NAME = "PROYEK_IBM"
ALLOWED_BATCH_SIZES = {25, 50}
ALLOWED_SOURCES = {"DEMO", "AD8232_REAL"}
ALLOWED_ACQUISITION_STATES = {"RUN", "PAUSE", "RESUME", "STOP", "WAITING", "ERROR"}


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_ecg_payload(
    *,
    user_id: str,
    device_id: str,
    sequence: int,
    sampling_rate: int,
    samples: Iterable[int | float],
    signal_source: str,
    acquisition_status: str,
    lead_off: bool,
    timestamp_utc: str | None = None,
) -> dict:
    user = validate_identifier(user_id, "user_id")
    device = validate_identifier(device_id, "device_id")
    if isinstance(sequence, bool) or int(sequence) != sequence or sequence < 1:
        raise ValueError("sequence debe ser un entero positivo.")
    if isinstance(sampling_rate, bool) or int(sampling_rate) != sampling_rate or sampling_rate <= 0:
        raise ValueError("sampling_rate debe ser un entero positivo.")
    if signal_source not in ALLOWED_SOURCES:
        raise ValueError("signal_source debe ser DEMO o AD8232_REAL.")
    if acquisition_status not in ALLOWED_ACQUISITION_STATES:
        raise ValueError("acquisition_status no es un estado permitido.")
    if not isinstance(lead_off, bool):
        raise ValueError("lead_off debe ser booleano.")

    values = []
    for sample in samples:
        if isinstance(sample, bool) or not isinstance(sample, (int, float)):
            raise ValueError("Cada muestra debe ser numérica y no booleana.")
        number = float(sample)
        if not math.isfinite(number):
            raise ValueError("Las muestras NaN e infinitas no son válidas en JSON MQTT.")
        values.append(sample if isinstance(sample, int) else number)
    if len(values) not in ALLOWED_BATCH_SIZES:
        raise ValueError("El lote ECG debe contener exactamente 25 o 50 muestras.")

    payload = {
        "schema_version": SCHEMA_VERSION,
        "project": PROJECT_NAME,
        "user_id": user,
        "device_id": device,
        "sequence": int(sequence),
        "timestamp_utc": timestamp_utc or utc_timestamp(),
        "sampling_rate": int(sampling_rate),
        "samples_count": len(values),
        "samples": values,
        "signal_source": signal_source,
        "acquisition_status": acquisition_status,
        "lead_off": lead_off,
    }
    # Validate JSON encodability and explicitly reject non-finite values.
    json.dumps(payload, allow_nan=False, separators=(",", ":"))
    return payload


def encode_payload(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
