"""Role-checked read model for the global administrator dashboard."""

from __future__ import annotations

from config.settings import ROLE_ADMIN, ROLE_USER
from services.device_registry_service import DEMO_DEVICES, DeviceRegistryService
from services.multiuser_monitor_service import MultiuserMonitorService


class AdminService:
    """Compose account, device, patient and stream summaries without secrets."""

    def __init__(self, login_manager, patient_service, device_registry: DeviceRegistryService,
                 monitor: MultiuserMonitorService):
        self._login_manager = login_manager
        self._patient_service = patient_service
        self._devices = device_registry
        self._monitor = monitor

    @staticmethod
    def _require_admin(actor: dict | None) -> None:
        if not actor or actor.get("role") != ROLE_ADMIN or not actor.get("id"):
            raise PermissionError("Se requiere una sesión de administrador global.")

    def list_users(self, actor: dict, *, include_demo: bool = True) -> list[dict]:
        self._require_admin(actor)
        streams = self._monitor.list_streams(actor)
        rows = []
        for account in self._login_manager.public_users():
            account_id = account["id"]
            devices = self._devices.list_devices(account_id, actor=actor)
            owned = [item for item in streams if item["user_id"] == account_id]
            rows.append({
                "id": account_id,
                "username": account["username"],
                "name": account["name"],
                "role": account["role"],
                "account_status": "LOCAL",
                "connection_status": self._connection(owned),
                "device_count": len(devices),
                "last_activity": self._last_activity(owned),
                "acquisition_status": self._acquisition(owned),
                "is_demo": False,
            })
        if include_demo:
            for user_id, device_ids in DEMO_DEVICES.items():
                owned = [item for item in streams if item["user_id"] == user_id]
                rows.append({
                    "id": user_id,
                    "username": user_id,
                    "name": "Usuario DEMO 01" if user_id.endswith("01") else "Usuario DEMO 02",
                    "role": ROLE_USER,
                    "account_status": "DEMO",
                    "connection_status": self._connection(owned),
                    "device_count": len(device_ids),
                    "last_activity": self._last_activity(owned),
                    "acquisition_status": self._acquisition(owned),
                    "is_demo": True,
                })
        return sorted(rows, key=lambda row: (row["is_demo"], row["username"].casefold()))

    def dashboard_summary(self, actor: dict) -> dict:
        self._require_admin(actor)
        users = self.list_users(actor)
        devices = self._devices.list_all_for_admin(actor)
        streams = self._monitor.list_streams(actor)
        return {
            "registered_users": sum(not user["is_demo"] for user in users),
            "demo_users": sum(user["is_demo"] for user in users),
            "connected_users": sum(user["connection_status"] == "CONNECTED" for user in users),
            "disconnected_users": sum(user["connection_status"] == "DISCONNECTED" for user in users),
            "demo_connections": sum(user["connection_status"] == "DEMO" for user in users),
            "active_devices": sum(device["status"] == "CONNECTED" for device in devices),
            "demo_devices": sum(device["status"] == "DEMO" for device in devices),
            "disconnected_devices": sum(device["status"] == "DISCONNECTED" for device in devices),
            "running_sessions": sum(stream["acquisition_status"] == "RUN" and not stream["is_demo"] for stream in streams),
            "demo_sessions": sum(stream["acquisition_status"] == "RUN" and stream["is_demo"] for stream in streams),
            "mqtt_status": "UNVALIDATED",
            "streams": len(streams),
        }

    async def user_detail(self, actor: dict, user_id: str) -> dict:
        self._require_admin(actor)
        account = next((item for item in self._login_manager.public_users() if item["id"] == user_id), None)
        demo_account = user_id in DEMO_DEVICES
        if account is None and not demo_account:
            raise KeyError("Cuenta no encontrada.")
        device_list = self._devices.list_devices(user_id, actor=actor)
        patients = await self._patient_service.list_patients_for_admin(actor, owner_id=user_id)
        streams = []
        for device in device_list:
            try:
                streams.append(self._monitor.snapshot(actor, user_id, device["device_id"]))
            except KeyError:
                continue
        if demo_account:
            account = {
                "id": user_id,
                "name": "Usuario DEMO 01" if user_id.endswith("01") else "Usuario DEMO 02",
                "username": user_id,
                "role": ROLE_USER,
                "email": "",
                "created_at": "",
            }
        return {
            "account": dict(account),
            "patients": patients,
            "devices": device_list,
            "streams": streams,
            "connection_status": self._connection(streams),
            "acquisition_status": self._acquisition(streams),
            "is_demo": demo_account,
        }

    def users_visible_to(self, actor: dict) -> list[dict]:
        """Return only the caller's own account unless the caller is an admin."""
        if not actor or not actor.get("id"):
            raise PermissionError("Se requiere una sesión autenticada.")
        if actor.get("role") == ROLE_ADMIN:
            return self.list_users(actor)
        account = next((item for item in self._login_manager.public_users() if item["id"] == actor["id"]), None)
        return [account] if account else []

    @staticmethod
    def _connection(streams: list[dict]) -> str:
        if any(item["connection_status"] == "CONNECTED" for item in streams):
            return "CONNECTED"
        if any(item["connection_status"] == "DEMO" for item in streams):
            return "DEMO"
        return "DISCONNECTED"

    @staticmethod
    def _acquisition(streams: list[dict]) -> str:
        for item in streams:
            if item["acquisition_status"] == "RUN":
                return "RUN"
        return streams[0]["acquisition_status"] if streams else "STOP"

    @staticmethod
    def _last_activity(streams: list[dict]) -> str:
        timestamps = [item["timestamp_utc"] for item in streams if item.get("timestamp_utc")]
        return max(timestamps) if timestamps else "—"
