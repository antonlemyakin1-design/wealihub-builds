import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_GAME_MODULES = {
    "auto_farm",
    "pvp_training",
    "sbr_mode",
    "auto_sell",
}


class GameModuleCatalogTests(unittest.TestCase):
    def test_game_module_manifests_are_valid_and_studio_scoped(self):
        for module_id in EXPECTED_GAME_MODULES:
            with self.subTest(module=module_id):
                manifest_path = ROOT / "modules" / module_id / "module.json"
                self.assertTrue(manifest_path.is_file())
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                self.assertEqual(manifest["id"], module_id)
                self.assertEqual(manifest["integration"], "roblox_studio_only")
                self.assertTrue(manifest["name"])
                self.assertTrue(manifest["description"])

    def test_game_systems_document_explains_configuration_only(self):
        doc = (ROOT / "roblox_studio" / "GAME_SYSTEMS.md").read_text(encoding="utf-8")
        self.assertIn("preferences only", doc)
        self.assertIn("server", doc.lower())
        self.assertIn("Real Executor", doc)


if __name__ == "__main__":
    unittest.main()
