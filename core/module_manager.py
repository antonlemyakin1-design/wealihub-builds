from __future__ import annotations

import json
from pathlib import Path


class ModuleManager:
    """Discovers module manifests and persists their enabled/disabled state."""

    def __init__(self, modules_dir: Path, state_path: Path):
        self.modules_dir = Path(modules_dir)
        self.state_path = Path(state_path)
        self.modules = []
        self.enabled = {}

    def _load_state(self):
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.enabled = {str(k): bool(v) for k, v in data.items()}
        except (OSError, json.JSONDecodeError):
            self.enabled = {}

    def _save_state(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps(self.enabled, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    def discover(self):
        self._load_state()
        self.modules = []
        self.modules_dir.mkdir(parents=True, exist_ok=True)

        for manifest in sorted(self.modules_dir.glob("*/module.json")):
            try:
                item = json.loads(manifest.read_text(encoding="utf-8"))
                if not isinstance(item, dict):
                    continue
                module_id = str(item.get("id", "")).strip()
                name = str(item.get("name", "")).strip()
                if not module_id or not name:
                    continue
                item["_manifest"] = str(manifest)
                self.modules.append(item)
                self.enabled.setdefault(module_id, False)
            except (OSError, json.JSONDecodeError):
                continue

        known_ids = {item["id"] for item in self.modules}
        self.enabled = {key: value for key, value in self.enabled.items() if key in known_ids}
        self._save_state()
        return self.get_modules()

    def toggle(self, module_id: str, enabled: bool):
        if module_id not in {item["id"] for item in self.modules}:
            raise KeyError(f"Unknown module: {module_id}")
        self.enabled[module_id] = bool(enabled)
        self._save_state()

    def is_enabled(self, module_id: str) -> bool:
        return bool(self.enabled.get(module_id, False))

    def get_modules(self):
        return sorted(self.modules, key=lambda item: item.get("name", "").lower())
