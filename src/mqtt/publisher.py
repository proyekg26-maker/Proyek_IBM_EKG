"""MQTT publishing mixin. ECG real publishing remains disabled by default."""

import asyncio
import logging

from mqtt.mqtt_helpers import reason_failed, utc_now
from mqtt.mqtt_models import build_ecg_payload, encode_payload, utc_timestamp
from mqtt.mqtt_topics import ecg_live_topic, status_topic
from mqtt.publish_queue import QueuedPublish

log = logging.getLogger("app.mqtt")


class MQTTPublishingMixin:
    async def publish_demo(self) -> dict:
        if not self.connected:
            return {"ok": False, "message": "Conecta MQTT antes de publicar."}
        self._sequence += 1
        # Deterministic demonstration values, visibly marked DEMO; never read
        # from the physical acquisition service.
        samples = tuple(512 + ((index % 10) - 5) * 7 for index in range(25))
        payload = build_ecg_payload(
            user_id=self.user_id,
            device_id=self.device_id,
            sequence=self._sequence,
            sampling_rate=250,
            samples=samples,
            signal_source="DEMO",
            acquisition_status="RUN",
            lead_off=False,
        )
        return await self._queue_payload(ecg_live_topic(self.user_id, self.device_id), payload, qos=0, retain=False)

    async def publish_real_ecg_batch(
        self,
        samples: tuple[int | float, ...],
        *,
        acquisition_status: str,
        lead_off: bool,
    ) -> dict:
        """Prepared future bridge; disabled in this release and not called by acquisition."""
        if not self.allow_real_ecg:
            return {"ok": False, "message": "Publicación ECG real desactivada; no conectada a AcquisitionService."}
        if not self.connected:
            return {"ok": False, "message": "Conecta MQTT antes de enviar un lote."}
        immutable_samples = tuple(samples)
        self._sequence += 1
        payload = build_ecg_payload(
            user_id=self.user_id,
            device_id=self.device_id,
            sequence=self._sequence,
            sampling_rate=250,
            samples=immutable_samples,
            signal_source="AD8232_REAL",
            acquisition_status=acquisition_status,
            lead_off=lead_off,
        )
        return await self._queue_payload(ecg_live_topic(self.user_id, self.device_id), payload, qos=0, retain=False)

    async def _queue_payload(self, topic: str, payload: dict, *, qos: int, retain: bool) -> dict:
        loop = asyncio.get_running_loop()
        if self._queue_event is None:
            self._queue_event = asyncio.Event()
        if self._connected_event is None:
            self._connected_event = asyncio.Event()
        result_future = loop.create_future()
        item = QueuedPublish(topic, encode_payload(payload), qos, retain, result_future)
        evicted = self._queue.put(item)
        if evicted is not None:
            if not evicted.result.done():
                evicted.result.set_result({"ok": False, "message": "Lote obsoleto descartado por cola limitada."})
            self._set(mqtt_dropped_batches=self._snapshot["mqtt_dropped_batches"] + 1)
        self._queue_event.set()
        if self._worker is None or self._worker.done():
            self._worker = loop.create_task(self._drain_queue())
        try:
            return await asyncio.wait_for(asyncio.shield(result_future), timeout=10.0)
        except asyncio.TimeoutError:
            return {"ok": False, "message": "Tiempo agotado esperando el resultado de publicación MQTT."}

    async def _drain_queue(self) -> None:
        assert self._queue_event is not None
        assert self._connected_event is not None
        while not self._closing:
            item = self._queue.get_nowait()
            if item is None:
                self._queue_event.clear()
                await self._queue_event.wait()
                continue
            if item.result.cancelled() or item.result.done():
                continue
            await self._connected_event.wait()
            if self._closing:
                if not item.result.done():
                    item.result.set_result({"ok": False, "message": "Servicio MQTT cerrado."})
                return
            result = await self._publish_one(item)
            if not item.result.done():
                item.result.set_result(result)

    async def _publish_one(self, item: QueuedPublish) -> dict:
        if not self.connected or self._client is None:
            return {"ok": False, "message": "El broker no está conectado."}
        loop = asyncio.get_running_loop()
        completion = loop.create_future()
        try:
            rc, mid = self._client.publish(item.topic, item.payload, qos=item.qos, retain=item.retain)
        except Exception as error:
            return {"ok": False, "message": f"Error local de publicación: {error}"}
        if rc != 0:
            return {"ok": False, "message": f"Paho rechazó PUBLISH localmente (rc={rc})."}
        # Callbacks are marshalled onto this loop before the completion handler runs.
        self._pending_publishes[mid] = completion
        try:
            # QoS 0 confirms local transmission only, not subscriber receipt.
            return await asyncio.wait_for(asyncio.shield(completion), timeout=8.0)
        except asyncio.TimeoutError:
            self._pending_publishes.pop(mid, None)
            return {"ok": False, "message": "No llegó el callback de resultado de PUBLISH."}

    def _handle_publish(self, mid: int, reason: int) -> None:
        completion = self._pending_publishes.pop(mid, None)
        success = not reason_failed(reason)
        if success:
            self._set(
                mqtt_sent_count=self._snapshot["mqtt_sent_count"] + 1,
                mqtt_last_published=utc_now(),
                mqtt_detail=(
                    "PUBLISH transportado; QoS 0 no ofrece confirmación de recepción del suscriptor."
                    if completion is not None else "Mensaje de estado enviado por el cliente MQTT."
                ),
            )
        if completion is not None and not completion.done():
            completion.set_result({
                "ok": success,
                "message": self._snapshot["mqtt_detail"] if success else f"PUBLISH rechazado (código {reason}).",
            })

    def _publish_presence(self, state: str) -> None:
        if self._client is None:
            return
        payload = encode_payload({"schema_version": 1, "status": state, "timestamp_utc": utc_timestamp()})
        try:
            self._client.publish(
                status_topic(self.user_id, self.device_id), payload, qos=1, retain=True,
            )
        except Exception:
            log.exception("No se pudo publicar el estado de presencia MQTT")
