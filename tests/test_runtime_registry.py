from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from control_center.runtime_registry import RuntimeRegistry, RuntimeRegistryError, validate_runtime_config


class RuntimeRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.registry = RuntimeRegistry(Path(self.temp.name) / "runtime.sqlite3", online_after=30, stale_after=90)

    def tearDown(self):
        self.temp.cleanup()

    def test_create_runtime_and_initial_status(self):
        runtime_id, token = self.registry.create_runtime("Studio server")
        self.assertTrue(runtime_id)
        self.assertTrue(token.startswith("WHR-"))
        item = self.registry.list_runtimes(now=2_000_000_000)[0]
        self.assertEqual(item["status"], "never_connected")
        self.assertEqual(item["config_version"], 1)

    def test_heartbeat_authentication_and_monotonic_sequence(self):
        runtime_id, token = self.registry.create_runtime("Runtime A")
        with self.assertRaises(RuntimeRegistryError):
            self.registry.heartbeat(runtime_id, "wrong-token", 1, now=1000)
        first = self.registry.heartbeat(runtime_id, token, 1, reported_config_version=1, now=1000)
        self.assertTrue(first["accepted"])
        duplicate = self.registry.heartbeat(runtime_id, token, 1, now=1001)
        self.assertTrue(duplicate["duplicate"])
        with self.assertRaises(RuntimeRegistryError):
            self.registry.heartbeat(runtime_id, token, 0, now=1002)
        with self.assertRaises(RuntimeRegistryError):
            self.registry.heartbeat(runtime_id, token, 2, reported_config_version=-1, now=1002)
        with self.assertRaises(RuntimeRegistryError):
            self.registry.heartbeat(runtime_id, token, 0, now=1002)

    def test_heartbeat_returns_new_typed_config(self):
        runtime_id, token = self.registry.create_runtime("Runtime B")
        config = {"farming": {"travel_method": "Teleport", "lucky_target": 7}}
        published = self.registry.publish_config(runtime_id, config)
        response = self.registry.heartbeat(runtime_id, token, 1, reported_config_version=1, now=2000)
        self.assertEqual(response["config_version"], published["version"])
        self.assertEqual(response["config"]["farming"]["travel_method"], "Teleport")
        self.assertEqual(response["config"]["farming"]["lucky_target"], 7)
        self.assertEqual(response["config"]["player"]["walk_speed"], 16)

    def test_runtime_status_transitions(self):
        runtime_id, token = self.registry.create_runtime("Runtime C")
        self.registry.heartbeat(runtime_id, token, 1, now=1000)
        self.assertEqual(self.registry.list_runtimes(now=1030)[0]["status"], "online")
        self.assertEqual(self.registry.list_runtimes(now=1060)[0]["status"], "stale")
        self.assertEqual(self.registry.list_runtimes(now=1100)[0]["status"], "offline")

    def test_disabled_runtime_cannot_heartbeat(self):
        runtime_id, token = self.registry.create_runtime("Runtime D")
        self.assertTrue(self.registry.disable_runtime(runtime_id))
        self.assertFalse(self.registry.disable_runtime(runtime_id))
        with self.assertRaises(RuntimeRegistryError):
            self.registry.heartbeat(runtime_id, token, 1, now=1000)
        self.assertEqual(self.registry.list_runtimes(now=1000)[0]["status"], "disabled")

    def test_validated_partial_config_does_not_mutate_shared_defaults(self):
        config = validate_runtime_config({"farming": {"lucky_target": 8}})
        config["stands"]["enabled"] = True
        config["farming"]["never_sell"].append("test-only")
        from control_center.config_store import DEFAULT_CONFIG
        self.assertFalse(DEFAULT_CONFIG["stands"]["enabled"])
        self.assertNotIn("test-only", DEFAULT_CONFIG["farming"]["never_sell"])

    def test_config_schema_rejects_unknown_fields_and_invalid_values(self):
        with self.assertRaises(RuntimeRegistryError):
            validate_runtime_config({"farming": {"execute_code": "print(1)"}})
        with self.assertRaises(RuntimeRegistryError):
            validate_runtime_config({"farming": {"lucky_target": 100}})
        with self.assertRaises(RuntimeRegistryError):
            validate_runtime_config({"settings": {"auto_rejoin": "yes"}})
        with self.assertRaises(RuntimeRegistryError):
            validate_runtime_config({"farming": {"sell_mode": "execute"}})


if __name__ == "__main__":
    unittest.main()
