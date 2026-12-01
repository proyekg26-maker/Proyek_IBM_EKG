"""Simulated (not broker-live) role, ownership, payload, and stream isolation tests."""

import json
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from config.settings import ROLE_ADMIN, ROLE_USER
from models import PatientDraft
from mqtt.mqtt_topics import ecg_live_topic
from services.admin_service import AdminService
from services.device_registry_service import DeviceRegistryService
from services.multiuser_monitor_service import MultiuserMonitorService
from services.patient_service import PatientService


ADMIN = {"id": "admin-local-01", "username": "admin", "role": ROLE_ADMIN}
USER_A = {"id": "user_demo_01", "username": "user_demo_01", "role": ROLE_USER}
USER_B = {"id": "user_demo_02", "username": "user_demo_02", "role": ROLE_USER}


class MemoryPatients:
    def __init__(self):
        self.records = []

    async def list_patients(self):
        return [dict(record) for record in self.records]

    async def save_patients(self, records):
        self.records = [dict(record) for record in records]


class PublicAccounts:
    def public_users(self):
        return [
            {"id": USER_A["id"], "username": USER_A["username"], "name": "Demo A", "role": ROLE_USER, "email": "a@example.invalid"},
            {"id": USER_B["id"], "username": USER_B["username"], "name": "Demo B", "role": ROLE_USER, "email": "b@example.invalid"},
        ]


class MultiuserIsolationTests(unittest.TestCase):
    def setUp(self):
        self.registry = DeviceRegistryService()
        self.monitor = MultiuserMonitorService(self.registry)

    def test_demo_buffers_and_sequences_are_independent(self):
        before_a = self.monitor.snapshot(ADMIN, USER_A["id"], "device_demo_01")
        before_b = self.monitor.snapshot(ADMIN, USER_B["id"], "device_demo_02")
        self.monitor.advance_demo(ADMIN, USER_A["id"], "device_demo_01", batch_size=25)
        after_a = self.monitor.snapshot(ADMIN, USER_A["id"], "device_demo_01")
        after_b = self.monitor.snapshot(ADMIN, USER_B["id"], "device_demo_02")
        self.assertEqual(after_a["sequence"], before_a["sequence"] + 1)
        self.assertEqual(after_b["sequence"], before_b["sequence"])
        self.assertEqual(len(after_a["samples"]), len(before_a["samples"]) + 25)
        self.assertEqual(after_b["samples"], before_b["samples"])
        self.assertNotEqual(before_a["samples"], before_b["samples"])

    def test_user_can_only_list_and_read_own_stream(self):
        visible = self.monitor.list_streams(USER_A)
        self.assertEqual({row["user_id"] for row in visible}, {USER_A["id"]})
        with self.assertRaises(PermissionError):
            self.monitor.snapshot(USER_A, USER_B["id"], "device_demo_02")

    def test_admin_only_can_advance_global_demo_stream(self):
        with self.assertRaises(PermissionError):
            self.monitor.advance_demo(USER_A, USER_B["id"], "device_demo_02")

    def test_non_admin_cannot_query_all_devices(self):
        with self.assertRaises(PermissionError):
            self.registry.list_all_for_admin(USER_A)
        with self.assertRaises(PermissionError):
            self.registry.list_devices(USER_B["id"], actor=USER_A)

    def test_rejects_wrong_topic_and_payload_identity(self):
        self.registry.register_device(USER_A, USER_A["id"], "device_real_a")
        topic = ecg_live_topic(USER_A["id"], "device_real_a")
        payload = self._payload(USER_A["id"], "device_real_a", 1)
        with self.assertRaises(PermissionError):
            self.monitor.ingest_authorized_message(
                ecg_live_topic(USER_B["id"], "device_real_a"), payload,
                authorized_owner_id=USER_A["id"], authorized_device_id="device_real_a",
            )
        wrong_user = json.loads(payload)
        wrong_user["user_id"] = USER_B["id"]
        with self.assertRaises(PermissionError):
            self.monitor.ingest_authorized_message(
                topic, json.dumps(wrong_user), authorized_owner_id=USER_A["id"],
                authorized_device_id="device_real_a",
            )

    def test_rejects_invalid_duplicate_and_late_messages(self):
        self.registry.register_device(USER_A, USER_A["id"], "device_real_b")
        topic = ecg_live_topic(USER_A["id"], "device_real_b")
        valid = self._payload(USER_A["id"], "device_real_b", 1)
        first = self.monitor.ingest_authorized_message(
            topic, valid, authorized_owner_id=USER_A["id"], authorized_device_id="device_real_b",
        )
        self.assertEqual(first["message_count"], 1)
        with self.assertRaises(ValueError):
            self.monitor.ingest_authorized_message(
                topic, valid, authorized_owner_id=USER_A["id"], authorized_device_id="device_real_b",
            )
        malformed = json.dumps({"schema_version": 1, "samples": [float("nan")] * 25})
        with self.assertRaises(ValueError):
            self.monitor.ingest_authorized_message(
                topic, malformed, authorized_owner_id=USER_A["id"], authorized_device_id="device_real_b",
            )
        older = self._payload(USER_A["id"], "device_real_b", 0)
        with self.assertRaises(ValueError):
            self.monitor.ingest_authorized_message(
                topic, older, authorized_owner_id=USER_A["id"], authorized_device_id="device_real_b",
            )

    def _payload(self, user_id, device_id, sequence):
        return json.dumps({
            "schema_version": 1,
            "project": "PROYEK_IBM",
            "user_id": user_id,
            "device_id": device_id,
            "sequence": sequence,
            "timestamp_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "sampling_rate": 250,
            "samples_count": 25,
            "samples": [512 + (index % 9) for index in range(25)],
            "signal_source": "AD8232_REAL",
            "acquisition_status": "RUN",
            "lead_off": False,
        }, allow_nan=False)


class ServiceAuthorizationTests(unittest.IsolatedAsyncioTestCase):
    async def test_patient_reads_and_writes_are_owner_scoped(self):
        database = MemoryPatients()
        patients = PatientService(database)
        record_a = await patients.save_patient(
            PatientDraft("A-1", "Ana", "Uno", edad="25", sexo="Femenino"),
            owner_id=USER_A["id"],
        )
        record_b = await patients.save_patient(
            PatientDraft("B-1", "Bea", "Dos", edad="31", sexo="Femenino"),
            owner_id=USER_B["id"],
        )
        self.assertEqual(len(await patients.list_patients(owner_id=USER_A["id"])), 1)
        self.assertEqual((await patients.list_patients(owner_id=USER_A["id"]))[0]["id"], record_a["id"])
        with self.assertRaises(PermissionError):
            await patients.delete_patient(record_b["id"], owner_id=USER_A["id"])
        self.assertEqual(len(await patients.list_patients(owner_id=USER_B["id"])), 1)

    async def test_admin_service_role_check_and_no_secret_fields(self):
        database = MemoryPatients()
        patient_service = PatientService(database)
        registry = DeviceRegistryService()
        monitor = MultiuserMonitorService(registry)
        admin_service = AdminService(PublicAccounts(), patient_service, registry, monitor)
        rows = admin_service.list_users(ADMIN)
        self.assertTrue(rows)
        self.assertTrue(all("password" not in row and "token" not in row for row in rows))
        with self.assertRaises(PermissionError):
            admin_service.list_users(USER_A)
        detail = await admin_service.user_detail(ADMIN, USER_A["id"])
        self.assertEqual(detail["account"]["id"], USER_A["id"])


if __name__ == "__main__":
    unittest.main()
