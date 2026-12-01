"""Native MQTT orchestration and lifecycle; real ECG bridge stays disabled."""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

from mqtt.connection_callbacks import MQTTConnectionCallbacksMixin
from mqtt.mqtt_client import PahoMQTTClient
from mqtt.mqtt_config import MQTTConfig, MQTTConfigurationError
from mqtt.mqtt_models import encode_payload, utc_timestamp
from mqtt.mqtt_topics import status_topic
from mqtt.publish_queue import BoundedDropQueue
from mqtt.publisher import MQTTPublishingMixin
from mqtt.subscriber import MQTTSubscriptionMixin

log = logging.getLogger("app.mqtt")


class MQTTService(
    MQTTConnectionCallbacksMixin,
    MQTTPublishingMixin,
    MQTTSubscriptionMixin,
):
    """Connection and messaging service intended for native Python runtimes."""

    def __init__(
        self,
        *,
        web_runtime: bool = False,
        on_change: Callable[[dict], None] | None = None,
        config: MQTTConfig | None = None,
        client_factory: Callable = PahoMQTTClient,
        queue_size: int = 16,
        allow_real_ecg: bool = False,
    ):
        self.config = config or MQTTConfig.from_environment(web_runtime=web_runtime)
        self.web_runtime = web_runtime
        self._on_change = on_change or (lambda _snapshot: None)
        self._client_factory = client_factory
        self.allow_real_ecg = bool(allow_real_ecg)
        self.user_id = "demo01"
        self.device_id = self.config.client_id
        self._client = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._connect_waiter: asyncio.Future | None = None
        self._connected_event: asyncio.Event | None = None
        self._queue = BoundedDropQueue(queue_size)
        self._queue_event: asyncio.Event | None = None
        self._worker: asyncio.Task | None = None
        self._pending_publishes: dict[int, asyncio.Future] = {}
        self._pending_subscriptions: dict[int, asyncio.Future] = {}
        self._subscription_topics_by_mid: dict[int, str] = {}
        self._subscriptions: dict[str, int] = {}
        self._sequence = 0
        self._closing = False
        self._intentional_disconnect = False
        self._snapshot = {
            "mqtt_status": "DISCONNECTED",
            "mqtt_detail": "Sin conexión. La contraseña MQTT se configura fuera de la interfaz.",
            "mqtt_host": self.config.host,
            "mqtt_port": self.config.port,
            "mqtt_protocol": self.config.protocol_label,
            "mqtt_username": self.config.username,
            "mqtt_client_id": self.config.client_id,
            "mqtt_tls_state": "TLS obligatorio · verificación de certificado activa",
            "mqtt_last_connection": "—",
            "mqtt_last_published": "—",
            "mqtt_sent_count": 0,
            "mqtt_received_count": 0,
            "mqtt_connection_errors": 0,
            "mqtt_subscription_state": "NO SUSCRITO",
            "mqtt_subscription_topic": "—",
            "mqtt_last_received_topic": "—",
            "mqtt_dropped_batches": 0,
        }

    @property
    def connected(self) -> bool:
        return self._snapshot["mqtt_status"] == "CONNECTED"

    @property
    def snapshot(self) -> dict:
        return dict(self._snapshot)

    def _set(self, **values) -> None:
        self._snapshot.update(values)
        self._on_change(dict(self._snapshot))

    def set_identity(self, user_id: str, device_id: str | None = None) -> None:
        # Topics contain account/device identifiers only, never patient names/email.
        from mqtt.mqtt_topics import validate_identifier

        self.user_id = validate_identifier(user_id, "user_id")
        self.device_id = validate_identifier(device_id or self.config.client_id, "device_id")

    def _schedule(self, callback: Callable, *args) -> None:
        loop = self._loop
        if loop is not None and not loop.is_closed() and not self._closing:
            loop.call_soon_threadsafe(callback, *args)

    def _callbacks(self) -> dict[str, Callable]:
        return {
            "connect": lambda reason: self._schedule(self._handle_connect, int(reason)),
            "connect_fail": lambda message: self._schedule(self._handle_connect_fail, str(message)),
            "disconnect": lambda reason: self._schedule(self._handle_disconnect, int(reason)),
            "publish": lambda mid, reason: self._schedule(self._handle_publish, int(mid), int(reason)),
            "subscribe": lambda mid, reasons: self._schedule(self._handle_subscribe, int(mid), tuple(reasons)),
            "message": lambda topic, payload: self._schedule(self._handle_message, str(topic), bytes(payload)),
        }

    async def connect(self) -> tuple[bool, str]:
        if self.connected:
            return True, "Conexión MQTT ya confirmada por EMQX."
        if self._client is not None:
            return False, "Ya existe un cliente intentando conectar/reconectar; desconéctalo antes de iniciar otro."
        if self.web_runtime:
            message = "Flet Studio/Pyodide no admite este transporte TCP; WSS no se habilita sin puente JavaScript seguro."
            self._set(mqtt_status="ERROR", mqtt_detail=message)
            return False, message
        try:
            self.config.validate()
        except MQTTConfigurationError as error:
            message = str(error)
            self._set(
                mqtt_status="ERROR",
                mqtt_detail=message,
                mqtt_connection_errors=self._snapshot["mqtt_connection_errors"] + 1,
            )
            return False, message

        self._loop = asyncio.get_running_loop()
        self._connected_event = asyncio.Event()
        self._queue_event = asyncio.Event()
        self._connect_waiter = self._loop.create_future()
        self._intentional_disconnect = False
        self._closing = False
        self._set(mqtt_status="RECONNECTING", mqtt_detail="Iniciando MQTT/TLS y esperando CONNACK real de EMQX.")
        will = encode_payload({"schema_version": 1, "status": "OFFLINE", "timestamp_utc": utc_timestamp()})
        try:
            self._client = self._client_factory(
                self.config,
                self._callbacks(),
                will_topic=status_topic(self.user_id, self.device_id),
                will_payload=will,
            )
            self._client.start()
            success = await asyncio.wait_for(asyncio.shield(self._connect_waiter), timeout=12.0)
            if success:
                return True, "CONNACK recibido; certificado TLS validado por el cliente."
            return False, self._snapshot["mqtt_detail"]
        except asyncio.TimeoutError:
            message = "Tiempo agotado esperando confirmación real de conexión del broker."
            self._set(
                mqtt_status="CONNECTION_ERROR",
                mqtt_detail=message,
                mqtt_connection_errors=self._snapshot["mqtt_connection_errors"] + 1,
            )
            await self._stop_client()
            return False, message
        except Exception as error:
            log.warning("No se pudo iniciar MQTT/TLS: %s", error)
            message = f"No se pudo iniciar la conexión MQTT/TLS: {error}"
            self._set(
                mqtt_status="CONNECTION_ERROR",
                mqtt_detail=message,
                mqtt_connection_errors=self._snapshot["mqtt_connection_errors"] + 1,
            )
            await self._stop_client()
            return False, message

    async def test_connection(self) -> tuple[bool, str]:
        if self.connected:
            return True, "Prueba correcta: EMQX ya confirmó una conexión activa."
        connected, detail = await self.connect()
        if connected:
            await self.disconnect()
            return True, "Prueba correcta: se recibió CONNACK real y luego se cerró la sesión."
        return False, detail

    async def disconnect(self) -> tuple[bool, str]:
        self._intentional_disconnect = True
        await self._stop_client()
        if self._connected_event is not None:
            self._connected_event.clear()
        self._set(mqtt_status="DISCONNECTED", mqtt_detail="Desconectado por solicitud.")
        return True, "Cliente MQTT detenido."

    async def _stop_client(self) -> None:
        self._clear_queued_messages()
        client, self._client = self._client, None
        if client is not None:
            try:
                # Paho joins its network thread; do not block the Flet event loop.
                await asyncio.to_thread(client.stop)
            except Exception:
                log.exception("Error al detener el cliente MQTT")
        self._resolve_all_pending({"ok": False, "message": "Cliente MQTT detenido."})
        if self._worker is not None and not self._worker.done():
            self._worker.cancel()
        self._worker = None

    def _clear_queued_messages(self) -> None:
        discarded = 0
        while True:
            item = self._queue.get_nowait()
            if item is None:
                break
            discarded += 1
            if not item.result.done():
                item.result.set_result({"ok": False, "message": "Lote descartado al cerrar la sesión MQTT."})
        if discarded:
            self._set(mqtt_dropped_batches=self._snapshot["mqtt_dropped_batches"] + discarded)

    def _resolve_all_pending(self, result: dict) -> None:
        for futures in (self._pending_publishes, self._pending_subscriptions):
            for future in futures.values():
                if not future.done():
                    future.set_result(result.get("ok", False) if futures is self._pending_subscriptions else result)
            futures.clear()
        self._subscription_topics_by_mid.clear()
        if self._connect_waiter is not None and not self._connect_waiter.done():
            self._connect_waiter.set_result(False)

    def close(self) -> None:
        """Synchronous best-effort cleanup for the declarative root unmount hook."""
        self._closing = True
        self._intentional_disconnect = True
        if self._worker is not None and not self._worker.done():
            self._worker.cancel()
        self._worker = None
        self._clear_queued_messages()
        if self._client is not None:
            try:
                self._client.stop()
            except Exception:
                log.exception("Error al cerrar MQTT al desmontar la aplicación")
            self._client = None
        self._resolve_all_pending({"ok": False, "message": "Aplicación cerrada."})
        self._set(mqtt_status="DISCONNECTED", mqtt_detail="Aplicación cerrada.")
