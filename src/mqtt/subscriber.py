"""MQTT subscription and inbound-message mixin."""

import asyncio

from mqtt.mqtt_topics import ecg_live_topic


class MQTTSubscriptionMixin:
    async def subscribe_test_topic(self) -> tuple[bool, str]:
        if not self.connected or self._client is None:
            return False, "Conecta MQTT antes de suscribirte."
        topic = ecg_live_topic(self.user_id, self.device_id)
        loop = asyncio.get_running_loop()
        waiter = loop.create_future()
        result, mid = self._client.subscribe(topic, qos=0)
        if result != 0:
            return False, f"El cliente rechazó SUBSCRIBE localmente (rc={result})."
        self._subscriptions[topic] = 0
        self._pending_subscriptions[mid] = waiter
        self._subscription_topics_by_mid[mid] = topic
        try:
            ok = await asyncio.wait_for(asyncio.shield(waiter), timeout=8.0)
            return bool(ok), self._snapshot["mqtt_detail"]
        except asyncio.TimeoutError:
            self._pending_subscriptions.pop(mid, None)
            return False, "Tiempo agotado esperando SUBACK del broker."

    def _handle_subscribe(self, mid: int, reasons: tuple[int, ...]) -> None:
        from mqtt.mqtt_helpers import reason_failed

        topic = self._subscription_topics_by_mid.pop(mid, "—")
        success = bool(reasons) and all(not reason_failed(reason) for reason in reasons)
        waiter = self._pending_subscriptions.pop(mid, None)
        if success:
            self._set(
                mqtt_subscription_state="SUBSCRIBED",
                mqtt_subscription_topic=topic,
                mqtt_detail=f"SUBACK confirmado para {topic}.",
            )
        else:
            self._set(
                mqtt_subscription_state="ERROR",
                mqtt_detail=f"EMQX rechazó SUBSCRIBE para {topic}; revisa ACL del broker.",
            )
        if waiter is not None and not waiter.done():
            waiter.set_result(success)

    def _handle_message(self, topic: str, payload: bytes) -> None:
        # Do not render or persist ECG samples in this settings screen.
        self._set(
            mqtt_received_count=self._snapshot["mqtt_received_count"] + 1,
            mqtt_last_received_topic=topic,
        )
        try:
            payload.decode("utf-8")
        except UnicodeDecodeError:
            self._set(mqtt_detail="Mensaje recibido, pero su payload no es UTF-8 válido.")
