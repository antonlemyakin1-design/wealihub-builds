from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from control_center import key_service


class EmbeddedApiLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = key_service.DB_PATH
        self.old_password = key_service.ADMIN_PASSWORD
        self.old_host = key_service.HOST
        self.old_port = key_service.PORT
        key_service.DB_PATH = Path(self.temp.name) / "keys.sqlite3"
        key_service.ADMIN_PASSWORD = "test-only-password"
        key_service.HOST = "127.0.0.1"
        key_service.PORT = 0

    def tearDown(self):
        key_service.stop_background_server()
        key_service.DB_PATH = self.old_db
        key_service.ADMIN_PASSWORD = self.old_password
        key_service.HOST = self.old_host
        key_service.PORT = self.old_port
        self.temp.cleanup()

    def test_start_is_idempotent_and_stop_clears_server(self):
        first = key_service.start_background_server()
        second = key_service.start_background_server()
        self.assertIs(first, second)
        self.assertIsNotNone(key_service._SERVER_THREAD)
        key_service.stop_background_server()
        self.assertIsNone(key_service._SERVER)
        self.assertIsNone(key_service._SERVER_THREAD)

    def test_start_without_password_does_not_bind(self):
        key_service.ADMIN_PASSWORD = ""
        self.assertIsNone(key_service.start_background_server())
        self.assertIsNone(key_service._SERVER)


if __name__ == "__main__":
    unittest.main()
