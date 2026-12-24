from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "farming": {
        "enabled": False,
        "travel_method": "Mixed",
        "mixed_threshold": 3,
        "auto_sell": False,
        "sell_mode": "Stack Limit",
        "stack_limit_mode": "Automatic",
        "stack_limit": 25,
        "never_sell": [],
        "auto_buy_lucky": False,
        "lucky_target": 9,
        "server_hop": True,
        "item_esp": False,
        "item_esp_size": 14,
        "quest_farm": False,
        "quest": "",
        "npc_farm": False,
        "npc": "",
        "auto_prestige": False,
        "auto_leave_p3_l50": False,
    },
    "stands": {
        "enabled": False,
        "target_stand": "",
        "keep_shinies": True,
        "keep_any_shiny": True,
        "skip_current_shiny": False,
        "auto_requiem": False,
        "stand_evolution": False,
        "evolution_target": "",
        "resource_method": "Shop",
        "server_hop_if_empty": True,
    },
    "player": {
        "walk_speed": 16,
        "fly_enabled": False,
        "fly_speed": 50,
        "money_pickup": False,
        "jump_height": 7.2,
    },
    "settings": {
        "anti_afk": False,
        "auto_rejoin": True,
        "auto_execute": True,
        "remove_map": False,
        "disable_3d": False,
        "fps_limit": True,
        "fps": 30,
        "fps_booster": False,
    },
}


class ConfigStore:
    """Atomic local configuration and per-account profile storage."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.profiles_dir = self.data_dir / "profiles"
        self.config_path = self.data_dir / "settings.json"
        self.session_path = self.data_dir / "session_snapshot.json"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _merge(default: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
        result = copy.deepcopy(default)
        for key, value in incoming.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = ConfigStore._merge(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        return result

    @staticmethod
    def _atomic_write(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def load(self) -> dict[str, Any]:
        try:
            incoming = json.loads(self.config_path.read_text(encoding="utf-8"))
            if not isinstance(incoming, dict):
                incoming = {}
        except (OSError, json.JSONDecodeError):
            incoming = {}
        return self._merge(DEFAULT_CONFIG, incoming)

    def save(self, config: dict[str, Any]) -> None:
        self._atomic_write(self.config_path, self._merge(DEFAULT_CONFIG, config))

    def save_session(self, config: dict[str, Any]) -> None:
        self._atomic_write(self.session_path, self._merge(DEFAULT_CONFIG, config))

    def restore_session(self) -> dict[str, Any] | None:
        try:
            snapshot = json.loads(self.session_path.read_text(encoding="utf-8"))
            return self._merge(DEFAULT_CONFIG, snapshot) if isinstance(snapshot, dict) else None
        except (OSError, json.JSONDecodeError):
            return None

    def clear_session(self) -> None:
        try:
            self.session_path.unlink()
        except FileNotFoundError:
            pass

    def list_profiles(self) -> list[str]:
        return sorted(path.stem for path in self.profiles_dir.glob("*.json"))

    def _profile_path(self, name: str) -> Path:
        safe = "".join(ch for ch in str(name).strip() if ch.isalnum() or ch in "-_ ").strip()
        if not safe or safe != str(name).strip():
            raise ValueError("Некорректное название профиля.")
        path = (self.profiles_dir / f"{safe}.json").resolve()
        if path.parent != self.profiles_dir.resolve():
            raise ValueError("Путь профиля выходит за пределы каталога профилей.")
        return path

    def save_profile(self, name: str, config: dict[str, Any]) -> Path:
        path = self._profile_path(name)
        self._atomic_write(path, self._merge(DEFAULT_CONFIG, config))
        return path

    def load_profile(self, name: str) -> dict[str, Any]:
        path = self._profile_path(name)
        incoming = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(incoming, dict):
            raise ValueError("Некорректный файл профиля.")
        return self._merge(DEFAULT_CONFIG, incoming)

    def delete_profile(self, name: str) -> bool:
        path = self._profile_path(name)
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False
