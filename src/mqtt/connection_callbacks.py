"""Connection state callbacks shared by MQTTService."""

from mqtt.mqtt_helpers import is_authentication_error, utc_now


class MQTTConnectionCallbacksMixin:
    def _handle_connect(self, reason: int) -> None:
        if reason == 0:
            self._intentional_disconnect = False
            if self._connected_event is not None:
                self._connected_event.set()
            self._set(
                mqtt_status="CONNECTED",
                mqtt_detail="Conectado: CONNACK recibido y TLS verificado.",
                mqtt_last_connection=utc_now(),
            )
            waiter = self._connect_waiter
            if waiter is not None and not waiter.done():
                waiter.set_result(True)
            self._publish_presence("ONLINE")
            if self._client is not None:
                for topic, qos in self._subscriptions.items():
                    rc, mid = self._client.subscribe(topic, qos=qos)
                    if rc == 0:
                        self._subscription_topics_by_mid[mid] = topic
            return

        auth_error = is_authentication_error(reason)
        status = "AUTHENTICATION_ERROR" if auth_error else "CONNECTION_ERROR"
        message = f"EMQX rechazó CONNACK (código {reason})."
        self._set(
            mqtt_status=status,
            mqtt_detail=message,
            mqtt_connection_errors=self._snapshot["mqtt_connection_errors"] + 1,
        )
        waiter = self._connect_waiter
        if waiter is not None and not waiter.done():
            waiter.set_result(False)

    def _handle_connect_fail(self, message: str) -> None:
        self._set(
            mqtt_status="CONNECTION_ERROR",
            mqtt_detail=message,
            mqtt_connection_errors=self._snapshot["mqtt_connection_errors"] + 1,
        )
        waiter = self._connect_waiter
        if waiter is not None and not waiter.done():
            waiter.set_result(False)

    def _handle_disconnect(self, reason: int) -> None:
        if self._intentional_disconnect or self._closing:
            self._set(mqtt_status="DISCONNECTED", mqtt_detail="Cliente MQTT desconectado.")
            return
        failures = self._snapshot["mqtt_connection_errors"] + (1 if reason else 0)
        self._set(
            mqtt_status="RECONNECTING",
            mqtt_detail=f"Conexión interrumpida (código {reason}); Paho reintentará con espera progresiva.",
            mqtt_connection_errors=failures,
        )
        if self._connected_event is not None:
            self._connected_event.clear()
