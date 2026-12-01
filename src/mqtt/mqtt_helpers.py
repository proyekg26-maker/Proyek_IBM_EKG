"""Small shared helpers for MQTT callbacks and status."""

from datetime import datetime, timezone


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def reason_failed(reason: int) -> bool:
    return int(reason) != 0


def is_authentication_error(reason: int) -> bool:
    # MQTT 3.1.1: 4/5; MQTT 5 equivalents: 134/135/136.
    return int(reason) in {4, 5, 134, 135, 136}
