"""Versioned MQTT topic construction with strict path-segment validation."""

import re


_IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def validate_identifier(value: str, label: str = "identificador") -> str:
    text = str(value)
    if text in {".", ".."} or not _IDENTIFIER.fullmatch(text):
        raise ValueError(f"{label} MQTT no válido.")
    return text


def user_device_root(user_id: str, device_id: str) -> str:
    user = validate_identifier(user_id, "user_id")
    device = validate_identifier(device_id, "device_id")
    return f"proyek_ibm/v1/users/{user}/devices/{device}"


def ecg_live_topic(user_id: str, device_id: str) -> str:
    return f"{user_device_root(user_id, device_id)}/ecg/live"


def status_topic(user_id: str, device_id: str) -> str:
    return f"{user_device_root(user_id, device_id)}/status"


def events_topic(user_id: str, device_id: str) -> str:
    return f"{user_device_root(user_id, device_id)}/events"
