"""Bridge account identity and UI feedback to the independent MQTT transport."""

from __future__ import annotations

from collections.abc import Callable

from mqtt.mqtt_service import MQTTService


class MQTTController:
    """UI-facing MQTT actions; the acquisition service is deliberately absent."""

    def __init__(self, *, web_runtime: bool, current_user: Callable[[], dict | None], on_change: Callable[[dict], None]):
        self._current_user = current_user
        self._on_change = on_change
        self._feedback = "La transmisión ECG real permanece desactivada."
        self._service = MQTTService(web_runtime=web_runtime, on_change=self._apply_snapshot)

    @property
    def snapshot(self) -> dict:
        values = self._service.snapshot
        values["mqtt_ui_feedback"] = self._feedback
        return values

    def _apply_snapshot(self, snapshot: dict) -> None:
        values = dict(snapshot)
        values["mqtt_ui_feedback"] = self._feedback
        self._on_change(values)

    def _identity(self) -> None:
        user = self._current_user() or {}
        account_id = user.get("id") or user.get("username")
        if not account_id:
            raise ValueError("Inicia sesión antes de configurar la identidad MQTT.")
        self._service.set_identity(account_id, self._service.config.client_id)

    def _feedback_result(self, message: str) -> None:
        self._feedback = message
        self._apply_snapshot(self._service.snapshot)

    async def connect(self) -> tuple[bool, str]:
        try:
            self._identity()
            result = await self._service.connect()
        except Exception as error:
            result = (False, str(error))
        self._feedback_result(result[1])
        return result

    async def test_connection(self) -> tuple[bool, str]:
        try:
            self._identity()
            result = await self._service.test_connection()
        except Exception as error:
            result = (False, str(error))
        self._feedback_result(result[1])
        return result

    async def disconnect(self) -> tuple[bool, str]:
        result = await self._service.disconnect()
        self._feedback_result(result[1])
        return result

    async def publish_demo(self) -> dict:
        try:
            self._identity()
            result = await self._service.publish_demo()
        except Exception as error:
            result = {"ok": False, "message": str(error)}
        self._feedback_result(result["message"])
        return result

    async def subscribe_test_topic(self) -> tuple[bool, str]:
        try:
            self._identity()
            result = await self._service.subscribe_test_topic()
        except Exception as error:
            result = (False, str(error))
        self._feedback_result(result[1])
        return result

    def close(self) -> None:
        self._service.close()
