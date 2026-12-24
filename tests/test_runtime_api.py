from __future__ import annotations

import json
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from control_center import key_service
from control_center.runtime_registry import RuntimeRegistry


class RuntimeApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = key_service.DB_PATH
        self.old_registry = key_service.RUNTIME_REGISTRY
        self.old_password = key_service.ADMIN_PASSWORD
        self.old_host = key_service.HOST
        self.old_port = key_service.PORT
        key_service.DB_PATH = Path(self.temp.name) / "licenses.sqlite3"
        key_service.RUNTIME_REGISTRY = RuntimeRegistry(Path(self.temp.name) / "runtimes.sqlite3")
        key_service.ADMIN_PASSWORD = "integration-test-password"
        key_service.HOST = "127.0.0.1"
        key_service.PORT = 0
        self.server = key_service.start_background_server()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        key_service.stop_background_server()
        key_service.DB_PATH = self.old_db
        key_service.RUNTIME_REGISTRY = self.old_registry
        key_service.ADMIN_PASSWORD = self.old_password
        key_service.HOST = self.old_host
        key_service.PORT = self.old_port
        self.temp.cleanup()

    def request(self, path, payload=None, token=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_admin_can_create_runtime_publish_config_and_receive_heartbeat(self):
        status, login = self.request("/admin/login", {"password": "integration-test-password"})
        self.assertEqual(status, 200)
        admin_token = login["token"]

        status, created = self.request(
            "/admin/runtimes", {"label": "Studio integration"}, token=admin_token
        )
        self.assertEqual(status, 201)
        runtime_id, runtime_token = created["runtime_id"], created["token"]

        status, published = self.request(
            f"/admin/runtimes/{runtime_id}/config",
            {"config": {"farming": {"travel_method": "Teleport"}}},
            token=admin_token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(published["version"], 2)

        status, heartbeat = self.request(
            "/runtime/heartbeat",
            {"runtime_id": runtime_id, "token": runtime_token, "sequence": 1, "config_version": 1},
        )
        self.assertEqual(status, 200)
        self.assertEqual(heartbeat["config_version"], 2)
        self.assertEqual(heartbeat["config"]["farming"]["travel_method"], "Teleport")

        status, listing = self.request("/admin/runtimes", token=admin_token)
        self.assertEqual(status, 200)
        self.assertEqual(listing["runtimes"][0]["status"], "online")

    def test_runtime_endpoints_reject_bad_tokens(self):
        status, result = self.request(
            "/runtime/heartbeat",
            {"runtime_id": "missing", "token": "invalid", "sequence": 1, "config_version": 0},
        )
        self.assertEqual(status, 401)
        self.assertIn("error", result)


if __name__ == "__main__":
    unittest.main()
