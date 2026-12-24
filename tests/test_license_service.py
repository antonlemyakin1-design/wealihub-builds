from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from control_center import key_service


class LicenseServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db_path = key_service.DB_PATH
        key_service.DB_PATH = Path(self.temp.name) / "licenses.sqlite3"
        self.clock = patch("control_center.key_service.time.time", return_value=1_800_000_000)
        self.clock.start()
        key_service.connect().close()

    def tearDown(self):
        self.clock.stop()
        key_service.DB_PATH = self.old_db_path
        self.temp.cleanup()

    def test_key_term_starts_on_first_activation(self):
        raw, metadata = key_service.issue_key("seven-day test", 7)
        self.assertEqual(metadata["status"], "not_activated")
        self.assertIsNone(metadata["expires_at"])

        first = key_service.verify_key(raw)
        self.assertTrue(first["valid"])
        self.assertEqual(first["expires_at"], 1_800_000_000 + 7 * 86400)

        with patch("control_center.key_service.time.time", return_value=1_800_000_500):
            second = key_service.verify_key(raw)
        self.assertTrue(second["valid"])
        self.assertEqual(second["activated_at"], 1_800_000_000)
        self.assertEqual(second["expires_at"], first["expires_at"])

    def test_expired_key_is_rejected(self):
        raw, _ = key_service.issue_key("one-day test", 1)
        key_service.verify_key(raw)
        with patch("control_center.key_service.time.time", return_value=1_800_000_000 + 86401):
            result = key_service.verify_key(raw)
        self.assertFalse(result["valid"])
        self.assertEqual(result["reason"], "expired")

    def test_revoked_key_is_rejected(self):
        raw, metadata = key_service.issue_key("revoke test", 15)
        key_service.verify_key(raw)
        self.assertTrue(key_service.revoke_key(metadata["id"]))
        result = key_service.verify_key(raw)
        self.assertFalse(result["valid"])
        self.assertEqual(result["reason"], "revoked")

    def test_perpetual_key_has_no_expiry(self):
        raw, _ = key_service.issue_key("forever test", None)
        result = key_service.verify_key(raw)
        self.assertTrue(result["valid"])
        self.assertTrue(result["perpetual"])
        self.assertIsNone(result["expires_at"])

    def test_only_supported_durations_are_allowed(self):
        for invalid_days in (0, 2, 14, 31, 365):
            with self.subTest(days=invalid_days):
                with self.assertRaises(ValueError):
                    key_service.issue_key("invalid", invalid_days)


if __name__ == "__main__":
    unittest.main()
