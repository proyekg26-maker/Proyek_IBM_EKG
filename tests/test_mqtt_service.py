"""Offline MQTT unit tests using a deterministic callback client (no broker needed)."""

import asyncio
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mqtt.mqtt_config import MQTTConfig, MQTTConfigurationError
from mqtt.mqtt_models import build_ecg_payload, encode_payload
from mqtt.mqtt_service import MQTTService
from mqtt.publish_queue import BoundedDropQueue, QueuedPublish
from mqtt.mqtt_topics import ecg_live_topic, events_topic, status_topic, user_device_root


class FakeMQTTClient:
    """Emulates callback outcomes; never claims to be a real EMQX connection."""

    def __init__(self, config, callbacks, *, will_topic, will_payload):
        self.callbacks = callbacks
        self.will_topic = will_topic
        self.will_payload = will_payload
        self.published = []
        self.mid = 0
        self.stopped = False

    def start(self):
        self.callbacks["connect"](0)

    def publish(self, topic, payload, *, qos, retain):
        self.mid += 1
        self.published.append((topic, payload, qos, retain))
        self.callbacks["publish"](self.mid, 0)
        return 0, self.mid

    def subscribe(self, topic, *, qos=0):
        self.mid += 1
        self.callbacks["subscribe"](self.mid, (0,))
        return 0, self.mid

    def stop(self):
        self.stopped = True
        self.callbacks["disconnect"](0)


class MQTTConfigurationTests(unittest.TestCase):
    def test_config_uses_emqx_defaults_and_unique_client_id(self):
        config = MQTTConfig.from_environment(environ={"MQTT_PASSWORD": "private"})
        self.assertEqual(config.host, "db7b9211.ala.us-east-1.emqxsl.com")
        self.assertEqual(config.port, 8883)
        self.assertEqual(config.username, "proyek_ecg_sabie")
        self.assertTrue(config.tls_enabled)
        self.assertNotEqual(
            MQTTConfig.from_environment(environ={"MQTT_PASSWORD": "private"}).client_id,
            config.client_id,
        )
        self.assertNotIn("private", repr(config))

    def test_missing_password_is_rejected(self):
        config = MQTTConfig.from_environment(environ={})
        with self.assertRaisesRegex(MQTTConfigurationError, "MQTT_PASSWORD"):
            config.validate()

    def test_browser_runtime_is_rejected(self):
        config = MQTTConfig.from_environment(web_runtime=True, environ={"MQTT_PASSWORD": "private"})
        with self.assertRaisesRegex(MQTTConfigurationError, "Pyodide"):
            config.validate()


class TopicAndPayloadTests(unittest.TestCase):
    def test_topics_have_expected_scoped_structure(self):
        root = "proyek_ibm/v1/users/demo01/devices/mega01"
        self.assertEqual(user_device_root("demo01", "mega01"), root)
        self.assertEqual(ecg_live_topic("demo01", "mega01"), root + "/ecg/live")
        self.assertEqual(status_topic("demo01", "mega01"), root + "/status")
        self.assertEqual(events_topic("demo01", "mega01"), root + "/events")
        with self.assertRaises(ValueError):
            ecg_live_topic("../admin", "mega01")

    def test_payload_schema_validation_and_encoding(self):
        message = build_ecg_payload(
            user_id="demo01", device_id="mega01", sequence=1, sampling_rate=250,
            samples=range(25), signal_source="DEMO", acquisition_status="RUN", lead_off=False,
        )
        self.assertEqual(message["samples_count"], 25)
        self.assertEqual(message["signal_source"], "DEMO")
        self.assertEqual(message["schema_version"], 1)
        self.assertIsInstance(encode_payload(message), bytes)
        with self.assertRaises(ValueError):
            build_ecg_payload(
                user_id="demo01", device_id="mega01", sequence=1, sampling_rate=250,
                samples=[float("nan")] * 25, signal_source="DEMO", acquisition_status="RUN", lead_off=False,
            )
        with self.assertRaises(ValueError):
            build_ecg_payload(
                user_id="demo01", device_id="mega01", sequence=1, sampling_rate=250,
                samples=[1] * 24, signal_source="DEMO", acquisition_status="RUN", lead_off=False,
            )


class QueueTests(unittest.TestCase):
    def test_bounded_queue_evicts_oldest_stale_item(self):
        queue = BoundedDropQueue(2)
        loop = asyncio.new_event_loop()
        try:
            first = QueuedPublish("a", b"1", 0, False, loop.create_future())
            second = QueuedPublish("b", b"2", 0, False, loop.create_future())
            third = QueuedPublish("c", b"3", 0, False, loop.create_future())
            self.assertIsNone(queue.put(first))
            self.assertIsNone(queue.put(second))
            self.assertIs(queue.put(third), first)
            self.assertEqual(len(queue), 2)
            self.assertIs(queue.get_nowait(), second)
        finally:
            loop.close()


class MQTTServiceOfflineTests(unittest.IsolatedAsyncioTestCase):
    def make_service(self):
        config = MQTTConfig(
            host="broker.invalid", port=8883, username="test", password="secret",
            client_id="test-client", web_runtime=False,
        )
        clients = []

        def factory(*args, **kwargs):
            client = FakeMQTTClient(*args, **kwargs)
            clients.append(client)
            return client

        service = MQTTService(config=config, client_factory=factory)
        service.set_identity("demo01", "mega01")
        return service, clients

    async def test_connect_publish_demo_subscribe_receive_and_disconnect(self):
        service, clients = self.make_service()
        ok, message = await service.connect()
        self.assertTrue(ok, message)
        self.assertEqual(service.snapshot["mqtt_status"], "CONNECTED")

        sub_ok, _ = await service.subscribe_test_topic()
        self.assertTrue(sub_ok)
        sent = await service.publish_demo()
        self.assertTrue(sent["ok"], sent["message"])
        self.assertEqual(service.snapshot["mqtt_sent_count"], 2)  # retained ONLINE + demo QoS 0
        topic, payload, qos, retain = clients[0].published[-1]
        self.assertEqual(topic, ecg_live_topic("demo01", "mega01"))
        self.assertEqual(qos, 0)
        self.assertFalse(retain)
        self.assertEqual(__import__("json").loads(payload)["signal_source"], "DEMO")

        service._callbacks()["message"](topic, payload)
        await asyncio.sleep(0)
        self.assertEqual(service.snapshot["mqtt_received_count"], 1)
        stopped, _ = await service.disconnect()
        self.assertTrue(stopped)
        self.assertTrue(clients[0].stopped)
        self.assertEqual(service.snapshot["mqtt_status"], "DISCONNECTED")

    async def test_reconnect_status_is_reported_by_callbacks(self):
        service, _clients = self.make_service()
        await service.connect()
        service._handle_disconnect(1)
        self.assertEqual(service.snapshot["mqtt_status"], "RECONNECTING")
        service._handle_connect(0)
        self.assertEqual(service.snapshot["mqtt_status"], "CONNECTED")
        service.close()

    async def test_authentication_rejection_is_not_reported_as_connected(self):
        service, _clients = self.make_service()
        service._loop = asyncio.get_running_loop()
        service._connect_waiter = service._loop.create_future()
        service._handle_connect(5)
        self.assertEqual(service.snapshot["mqtt_status"], "AUTHENTICATION_ERROR")
        self.assertFalse(service.connected)
        self.assertFalse(await service._connect_waiter)
        service.close()

    async def test_demo_publish_requires_connection_and_real_ecg_is_disabled(self):
        service, _clients = self.make_service()
        not_sent = await service.publish_demo()
        self.assertFalse(not_sent["ok"])
        connected, _ = await service.connect()
        self.assertTrue(connected)
        real = await service.publish_real_ecg_batch((1,) * 25, acquisition_status="RUN", lead_off=False)
        self.assertFalse(real["ok"])
        self.assertIn("desactivada", real["message"])
        service.close()


@unittest.skipUnless(
    os.environ.get("MQTT_LIVE_TEST") == "1" and os.environ.get("MQTT_PASSWORD"),
    "Define MQTT_LIVE_TEST=1 y MQTT_PASSWORD para probar EMQX real.",
)
class EMQXTwoClientIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_native_clients_publish_and_receive(self):
        # This test requires a real EMQX account/ACL allowing the test topic.
        publisher_config = MQTTConfig.from_environment()
        receiver_config = MQTTConfig(
            host=publisher_config.host, port=publisher_config.port,
            username=publisher_config.username, password=publisher_config.password,
            client_id=publisher_config.client_id + "-rx", ca_cert=publisher_config.ca_cert,
        )
        publisher = MQTTService(config=publisher_config)
        receiver = MQTTService(config=receiver_config)
        publisher.set_identity("mqtttest", "device01")
        receiver.set_identity("mqtttest", "device01")
        try:
            rx_ok, rx_message = await receiver.connect()
            self.assertTrue(rx_ok, rx_message)
            sub_ok, sub_message = await receiver.subscribe_test_topic()
            self.assertTrue(sub_ok, sub_message)
            tx_ok, tx_message = await publisher.connect()
            self.assertTrue(tx_ok, tx_message)
            result = await publisher.publish_demo()
            self.assertTrue(result["ok"], result["message"])
            deadline = asyncio.get_running_loop().time() + 8
            while receiver.snapshot["mqtt_received_count"] == 0 and asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(0.05)
            self.assertGreater(receiver.snapshot["mqtt_received_count"], 0)
        finally:
            await publisher.disconnect()
            await receiver.disconnect()
