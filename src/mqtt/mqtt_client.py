"""Native Paho MQTT v2 adapter; imported and started only outside Pyodide."""

from __future__ import annotations

import ssl
from collections.abc import Callable

from mqtt.mqtt_config import MQTTConfig


class PahoMQTTClient:
    """Thin Paho wrapper. Hostname-based TLS validation provides SNI/hostname checks."""

    def __init__(
        self,
        config: MQTTConfig,
        callbacks: dict[str, Callable],
        *,
        will_topic: str,
        will_payload: bytes,
    ):
        # Delayed import is essential: Flet Studio/Pyodide must never initialize
        # Paho's TCP sockets or background thread.
        import paho.mqtt.client as mqtt

        self._mqtt = mqtt
        self._config = config
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=config.client_id,
            protocol=mqtt.MQTTv311,
        )
        self._client.username_pw_set(config.username, config.password)
        self._client.tls_set(
            ca_certs=config.ca_cert,
            cert_reqs=ssl.CERT_REQUIRED,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client.will_set(will_topic, will_payload, qos=1, retain=True)
        self._client.on_connect = self._on_connect(callbacks)
        self._client.on_connect_fail = self._on_connect_fail(callbacks)
        self._client.on_disconnect = self._on_disconnect(callbacks)
        self._client.on_publish = self._on_publish(callbacks)
        self._client.on_subscribe = self._on_subscribe(callbacks)
        self._client.on_message = self._on_message(callbacks)

    @staticmethod
    def _reason_value(reason) -> int:
        try:
            return int(reason)
        except (TypeError, ValueError):
            return 1

    @classmethod
    def _on_connect(cls, callbacks):
        def callback(_client, _userdata, _flags, reason_code, _properties):
            callbacks["connect"](cls._reason_value(reason_code))
        return callback

    @staticmethod
    def _on_connect_fail(callbacks):
        def callback(_client, _userdata):
            callbacks["connect_fail"]("No se pudo establecer el socket TLS con EMQX.")
        return callback

    @classmethod
    def _on_disconnect(cls, callbacks):
        def callback(_client, _userdata, _flags, reason_code, _properties):
            callbacks["disconnect"](cls._reason_value(reason_code))
        return callback

    @classmethod
    def _on_publish(cls, callbacks):
        def callback(_client, _userdata, mid, reason_code, _properties):
            callbacks["publish"](int(mid), cls._reason_value(reason_code))
        return callback

    @classmethod
    def _on_subscribe(cls, callbacks):
        def callback(_client, _userdata, mid, reason_codes, _properties):
            values = [cls._reason_value(value) for value in reason_codes]
            callbacks["subscribe"](int(mid), values)
        return callback

    @staticmethod
    def _on_message(callbacks):
        def callback(_client, _userdata, message):
            callbacks["message"](str(message.topic), bytes(message.payload))
        return callback

    def start(self) -> None:
        # Connecting by DNS hostname (not an IP) is required for TLS SNI and
        # certificate hostname verification. TLS verification stays enabled.
        self._client.connect_async(self._config.host, self._config.port, keepalive=30)
        self._client.loop_start()

    def publish(self, topic: str, payload: bytes, *, qos: int, retain: bool):
        info = self._client.publish(topic, payload, qos=qos, retain=retain)
        return int(info.rc), int(info.mid)

    def subscribe(self, topic: str, *, qos: int = 0):
        result, mid = self._client.subscribe(topic, qos=qos)
        return int(result), int(mid)

    def stop(self) -> None:
        try:
            self._client.disconnect()
        finally:
            self._client.loop_stop()
