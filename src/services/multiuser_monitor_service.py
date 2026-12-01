"""Per-account/device signal buffers and strict inbound MQTT payload checks.

Real MQTT delivery is intentionally an adapter boundary: callers must pass the
owner/device identity from an authenticated, ACL-authorized subscription context.
A user_id inside untrusted JSON is never treated as authorization.
"""

from __future__ import annotations

import json
import math
from collections import deque
from datetime import datetime, timezone
from threading import RLock

from config.settings import ROLE_ADMIN
from mqtt.mqtt_topics import ecg_live_topic, validate_identifier
from services.device_registry_service import DEMO_DEVICES, DeviceRegistryService

SCHEMA_VERSION = 1
PROJECT = "PROYEK_IBM"
SAMPLE_RATE = 250
_ALLOWED_BATCHES = {25, 50}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _valid_timestamp(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("timestamp_utc debe ser ISO-8601.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("timestamp_utc debe ser ISO-8601.") from error
    if parsed.tzinfo is None:
        raise ValueError("timestamp_utc debe incluir zona horaria.")
    return value


class MultiuserMonitorService:
    """Keep isolated, bounded signal history per user/device pair."""

    def __init__(self, registry: DeviceRegistryService, *, max_samples: int = 2500):
        if max_samples < 50:
            raise ValueError("max_samples debe ser al menos 50.")
        self._registry = registry
        self._max_samples = max_samples
        self._streams: dict[tuple[str, str], dict] = {}
        self._lock = RLock()
        self._seed_demo_streams()

    def _new_stream(self, owner_id: str, device_id: str, *, demo: bool) -> dict:
        return {
            "user_id": owner_id,
            "device_id": device_id,
            "samples": deque(maxlen=self._max_samples),
            "sequence": 0,
            "timestamp_utc": None,
            "sampling_rate": SAMPLE_RATE,
            "signal_source": "DEMO" if demo else "AD8232_REAL",
            "acquisition_status": "RUN" if demo else "STOP",
            "lead_off": False,
            "connection_status": "DEMO" if demo else "DISCONNECTED",
            "message_count": 0,
            "next_sample_index": 0,
            "rejected_count": 0,
            "last_error": "",
            "is_demo": demo,
        }

    def _seed_demo_streams(self) -> None:
        with self._lock:
            for user_id, device_ids in DEMO_DEVICES.items():
                for device_id in device_ids:
                    stream = self._new_stream(user_id, device_id, demo=True)
                    amplitude = 68.0 if user_id == "user_demo_01" else 105.0
                    offset = 0.0 if user_id == "user_demo_01" else math.pi / 5
                    stream["samples"].extend(
                        512.0 + amplitude * math.sin(2 * math.pi * index / 50 + offset)
                        + 13.0 * math.sin(2 * math.pi * index / 17)
                        for index in range(250)
                    )
                    stream["sequence"] = 10
                    stream["next_sample_index"] = 250
                    stream["timestamp_utc"] = _utc_now()
                    stream["message_count"] = 10
                    self._streams[(user_id, device_id)] = stream

    @staticmethod
    def _authorize(actor: dict | None, owner_id: str) -> None:
        if not actor or not actor.get("id"):
            raise PermissionError("Se requiere una sesión autenticada.")
        if actor.get("role") != ROLE_ADMIN and actor.get("id") != owner_id:
            raise PermissionError("No tienes permiso para consultar esta señal.")

    def list_streams(self, actor: dict) -> list[dict]:
        if not actor or not actor.get("id"):
            raise PermissionError("Se requiere una sesión autenticada.")
        is_admin = actor.get("role") == ROLE_ADMIN
        with self._lock:
            result = []
            for (owner_id, device_id), stream in self._streams.items():
                if not is_admin and owner_id != actor.get("id"):
                    continue
                result.append(self._summary(stream))
            return sorted(result, key=lambda item: (item["user_id"], item["device_id"]))

    def snapshot(self, actor: dict, owner_id: str, device_id: str) -> dict:
        owner = validate_identifier(owner_id, "user_id")
        device = validate_identifier(device_id, "device_id")
        self._authorize(actor, owner)
        with self._lock:
            stream = self._streams.get((owner, device))
            if stream is None:
                raise KeyError("No existe un flujo registrado para ese usuario/dispositivo.")
            result = self._summary(stream)
            result["samples"] = tuple(stream["samples"])
            return result

    @staticmethod
    def _summary(stream: dict) -> dict:
        return {
            "user_id": stream["user_id"],
            "device_id": stream["device_id"],
            "sequence": stream["sequence"],
            "timestamp_utc": stream["timestamp_utc"],
            "sampling_rate": stream["sampling_rate"],
            "samples_count": len(stream["samples"]),
            "signal_source": stream["signal_source"],
            "acquisition_status": stream["acquisition_status"],
            "lead_off": stream["lead_off"],
            "connection_status": stream["connection_status"],
            "message_count": stream["message_count"],
            "rejected_count": stream["rejected_count"],
            "last_error": stream["last_error"],
            "is_demo": stream["is_demo"],
            "bpm": None,
            "quality": "NO DISPONIBLE",
        }

    def advance_demo(self, actor: dict, owner_id: str, device_id: str, *, batch_size: int = 25) -> dict:
        """Append deterministic DEMO samples; this never uses the MQTT transport."""
        self._authorize(actor, owner_id)
        if actor.get("role") != ROLE_ADMIN:
            raise PermissionError("Solo administración puede avanzar flujos DEMO globales.")
        if batch_size not in _ALLOWED_BATCHES:
            raise ValueError("El lote DEMO debe contener 25 o 50 muestras.")
        key = (owner_id, device_id)
        with self._lock:
            stream = self._streams.get(key)
            if not stream or not stream["is_demo"]:
                raise PermissionError("El generador sólo acepta flujos DEMO explícitos.")
            start = stream["next_sample_index"]
            amplitude = 68.0 if owner_id == "user_demo_01" else 105.0
            offset = 0.0 if owner_id == "user_demo_01" else math.pi / 5
            stream["samples"].extend(
                512.0 + amplitude * math.sin(2 * math.pi * index / 50 + offset)
                + 13.0 * math.sin(2 * math.pi * index / 17)
                for index in range(start, start + batch_size)
            )
            stream["sequence"] += 1
            stream["next_sample_index"] += batch_size
            stream["message_count"] += 1
            stream["timestamp_utc"] = _utc_now()
            self._registry.set_demo_status(actor, owner_id, device_id, "DEMO", "RUN")
            return self._summary(stream)

    def ingest_authorized_message(
        self,
        topic: str,
        payload: bytes | str,
        *,
        authorized_owner_id: str,
        authorized_device_id: str,
    ) -> dict:
        """Validate and append a broker message under trusted subscription scope.

        ``authorized_*`` must come from the identity/ACL-bound subscription
        manager, not from JSON fields or a client-side selector.
        """
        owner = validate_identifier(authorized_owner_id, "authorized_owner_id")
        device = validate_identifier(authorized_device_id, "authorized_device_id")
        expected_topic = ecg_live_topic(owner, device)
        if topic != expected_topic:
            raise PermissionError("Topic no autorizado para la identidad/dispositivo esperado.")
        raw = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
        if len(raw) > 16_384:
            raise ValueError("Payload excede el límite de 16 KiB.")
        try:
            message = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Payload MQTT debe ser JSON UTF-8 válido.") from error
        if not isinstance(message, dict):
            raise ValueError("El payload debe ser un objeto JSON.")
        if message.get("schema_version") != SCHEMA_VERSION or message.get("project") != PROJECT:
            raise ValueError("Versión de esquema/proyecto no admitida.")
        if message.get("user_id") != owner or message.get("device_id") != device:
            raise PermissionError("La identidad del payload no coincide con la suscripción autorizada.")
        sequence = message.get("sequence")
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise ValueError("sequence debe ser entero positivo.")
        timestamp = _valid_timestamp(message.get("timestamp_utc"))
        if message.get("sampling_rate") != SAMPLE_RATE:
            raise ValueError("sampling_rate debe ser 250 Hz.")
        samples = message.get("samples")
        if not isinstance(samples, list) or len(samples) not in _ALLOWED_BATCHES:
            raise ValueError("samples debe contener exactamente 25 o 50 muestras.")
        if message.get("samples_count") != len(samples):
            raise ValueError("samples_count no coincide con samples.")
        parsed_samples = []
        for sample in samples:
            if isinstance(sample, bool) or not isinstance(sample, (int, float)) or not math.isfinite(sample):
                raise ValueError("samples contiene un valor no numérico o no finito.")
            parsed_samples.append(float(sample))
        if message.get("signal_source") not in {"DEMO", "AD8232_REAL"}:
            raise ValueError("signal_source no permitido.")
        if message.get("acquisition_status") not in {"RUN", "PAUSE", "RESUME", "STOP", "WAITING", "ERROR"}:
            raise ValueError("acquisition_status no permitido.")
        if not isinstance(message.get("lead_off"), bool):
            raise ValueError("lead_off debe ser booleano.")

        key = (owner, device)
        with self._lock:
            registered = self._registry._get_device(owner, device)
            if registered is None or registered.get("source") == "DEMO":
                raise PermissionError("No existe una asociación de dispositivo REAL autorizada.")
            stream = self._streams.setdefault(key, self._new_stream(owner, device, demo=False))
            if sequence <= stream["sequence"]:
                stream["rejected_count"] += 1
                stream["last_error"] = "Secuencia duplicada o atrasada."
                raise ValueError("Secuencia duplicada o atrasada; mensaje rechazado.")
            stream["samples"].extend(parsed_samples)
            stream.update(
                sequence=sequence,
                timestamp_utc=timestamp,
                sampling_rate=SAMPLE_RATE,
                signal_source=message["signal_source"],
                acquisition_status=message["acquisition_status"],
                lead_off=message["lead_off"],
                connection_status="CONNECTED",
                message_count=stream["message_count"] + 1,
                last_error="",
            )
            return self._summary(stream)

    def mark_demo_connection(self, actor: dict, owner_id: str, device_id: str, connected: bool) -> None:
        self._authorize(actor, owner_id)
        if actor.get("role") != ROLE_ADMIN:
            raise PermissionError("Solo administración puede cambiar el estado global DEMO.")
        with self._lock:
            stream = self._streams.get((owner_id, device_id))
            if not stream or not stream["is_demo"]:
                raise PermissionError("Los estados sintéticos sólo aplican a DEMO.")
            stream["connection_status"] = "DEMO" if connected else "DISCONNECTED"
            stream["acquisition_status"] = "RUN" if connected else "STOP"
            self._registry.set_demo_status(
                actor, owner_id, device_id,
                "DEMO" if connected else "DISCONNECTED",
                stream["acquisition_status"],
            )
