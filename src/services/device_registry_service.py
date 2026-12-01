"""In-memory ownership registry for devices shown by the admin tools.

The DEMO entries are fixtures, not accounts or broker-authorized devices. Real
registry writes are scoped to the authenticated account; the local preferences
store is not a trusted multi-tenant backend.
"""

from __future__ import annotations

from datetime import datetime, timezone

from config.settings import ROLE_ADMIN
from mqtt.mqtt_topics import validate_identifier

DEMO_DEVICES = {
    "user_demo_01": ("device_demo_01",),
    "user_demo_02": ("device_demo_02",),
}


class DeviceRegistryService:
    def __init__(self):
        self._devices: dict[tuple[str, str], dict] = {}
        for owner_id, device_ids in DEMO_DEVICES.items():
            for device_id in device_ids:
                self._devices[(owner_id, device_id)] = {
                    "user_id": owner_id,
                    "device_id": device_id,
                    "source": "DEMO",
                    "status": "DEMO",
                    "acquisition_status": "IDLE",
                    "last_seen_utc": None,
                }

    def register_device(self, actor: dict, owner_id: str, device_id: str) -> dict:
        """Associate a device with self, or let a global admin register it."""
        if not actor or not actor.get("id"):
            raise PermissionError("Se requiere una sesión autenticada.")
        owner = validate_identifier(owner_id, "user_id")
        device = validate_identifier(device_id, "device_id")
        if actor.get("role") != ROLE_ADMIN and actor.get("id") != owner:
            raise PermissionError("No puedes registrar dispositivos para otra cuenta.")
        key = (owner, device)
        existing = self._devices.get(key)
        if existing and existing.get("source") == "DEMO":
            raise ValueError("Un dispositivo DEMO no se puede convertir en dispositivo real.")
        entry = {
            "user_id": owner,
            "device_id": device,
            "source": "UNVERIFIED",
            "status": "DISCONNECTED",
            "acquisition_status": "STOP",
            "last_seen_utc": None,
        }
        self._devices[key] = entry
        return dict(entry)

    @staticmethod
    def _authorize_owner(actor: dict | None, owner_id: str) -> None:
        if not actor or not actor.get("id"):
            raise PermissionError("Se requiere una sesión autenticada.")
        if actor.get("role") != ROLE_ADMIN and actor.get("id") != owner_id:
            raise PermissionError("No puedes consultar dispositivos de otra cuenta.")

    def get_device(self, owner_id: str, device_id: str, *, actor: dict) -> dict | None:
        self._authorize_owner(actor, owner_id)
        return self._get_device(owner_id, device_id)

    def _get_device(self, owner_id: str, device_id: str) -> dict | None:
        item = self._devices.get((owner_id, device_id))
        return dict(item) if item else None

    def list_devices(self, owner_id: str, *, actor: dict) -> list[dict]:
        self._authorize_owner(actor, owner_id)
        return [
            dict(item) for (candidate_owner, _), item in self._devices.items()
            if candidate_owner == owner_id
        ]

    def list_all_for_admin(self, actor: dict) -> list[dict]:
        if not actor or actor.get("role") != ROLE_ADMIN:
            raise PermissionError("Solo el administrador global puede consultar todos los dispositivos.")
        return [dict(item) for item in self._devices.values()]

    def set_demo_status(self, actor: dict, owner_id: str, device_id: str, status: str, acquisition_status: str) -> None:
        if not actor or actor.get("role") != ROLE_ADMIN:
            raise PermissionError("Solo administración puede cambiar el estado DEMO global.")
        key = (owner_id, device_id)
        item = self._devices.get(key)
        if not item or item.get("source") != "DEMO":
            raise PermissionError("Solo se pueden cambiar estados de dispositivos DEMO mediante este método.")
        item["status"] = status
        item["acquisition_status"] = acquisition_status
        item["last_seen_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
