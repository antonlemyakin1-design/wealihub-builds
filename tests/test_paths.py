from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from control_center.paths import data_dir, resource_dir


class ApplicationPathTests(unittest.TestCase):
    def test_data_dir_honors_explicit_override(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "custom-data"
            with patch.dict(os.environ, {"WEALIHUB_DATA_DIR": str(target)}, clear=False):
                self.assertEqual(data_dir(), target)
                self.assertTrue(target.is_dir())

    def test_resource_dir_points_to_project_resources_in_source_mode(self):
        with patch("control_center.paths.sys.frozen", False, create=True):
            self.assertTrue((resource_dir() / "modules").is_dir())


if __name__ == "__main__":
    unittest.main()
