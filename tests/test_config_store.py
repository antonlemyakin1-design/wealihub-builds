from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from control_center.config_store import ConfigStore, DEFAULT_CONFIG


class ConfigStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = ConfigStore(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_defaults_are_available(self):
        config = self.store.load()
        self.assertEqual(config["farming"]["mixed_threshold"], 3)
        self.assertEqual(config["farming"]["lucky_target"], 9)
        self.assertEqual(config["player"]["walk_speed"], 16)

    def test_loaded_config_does_not_mutate_shared_defaults(self):
        original_speed = DEFAULT_CONFIG["player"]["walk_speed"]
        original_never_sell = list(DEFAULT_CONFIG["farming"]["never_sell"])
        config = self.store.load()
        config["player"]["walk_speed"] = 123
        config["farming"]["never_sell"].append("test-only-item")
        self.assertEqual(DEFAULT_CONFIG["player"]["walk_speed"], original_speed)
        self.assertEqual(DEFAULT_CONFIG["farming"]["never_sell"], original_never_sell)

    def test_save_and_load_round_trip(self):
        config = self.store.load()
        config["player"]["fly_speed"] = 83
        config["farming"]["travel_method"] = "Teleport"
        self.store.save(config)
        loaded = self.store.load()
        self.assertEqual(loaded["player"]["fly_speed"], 83)
        self.assertEqual(loaded["farming"]["travel_method"], "Teleport")

    def test_profile_round_trip(self):
        config = self.store.load()
        config["player"]["jump_height"] = 12.5
        self.store.save_profile("main account", config)
        loaded = self.store.load_profile("main account")
        self.assertEqual(loaded["player"]["jump_height"], 12.5)
        self.assertIn("main account", self.store.list_profiles())

    def test_session_snapshot_can_be_restored_and_cleared(self):
        config = self.store.load()
        config["player"]["walk_speed"] = 27
        self.store.save_session(config)
        restored = self.store.restore_session()
        self.assertEqual(restored["player"]["walk_speed"], 27)
        self.store.clear_session()
        self.assertIsNone(self.store.restore_session())

    def test_unknown_or_unsafe_profile_names_are_rejected(self):
        for name in ("   ", "../outside", "..\\outside", "name/child"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.store.save_profile(name, DEFAULT_CONFIG)
                with self.assertRaises(ValueError):
                    self.store.load_profile(name)
                with self.assertRaises(ValueError):
                    self.store.delete_profile(name)


if __name__ == "__main__":
    unittest.main()
