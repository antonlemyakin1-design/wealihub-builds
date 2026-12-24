from __future__ import annotations

import copy
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from control_center.config_store import DEFAULT_CONFIG


class RuntimeRegistryError(ValueError):
    pass


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def validate_runtime_config(value: dict[str, Any]) -> dict[str, Any]:
    """Accept only known configuration fields and their expected primitive types."""
    if not isinstance(value, dict):
        raise RuntimeRegistryError("Configuration must be an object.")

    def validate(default: dict[str, Any], incoming: dict[str, Any], path: str) -> dict[str, Any]:
        unknown = set(incoming) - set(default)
        if unknown:
            raise RuntimeRegistryError(f"Unknown configuration field: {path}{sorted(unknown)[0]}")
        result: dict[str, Any] = {}
        for key, default_value in default.items():
            field = f"{path}{key}"
            if key not in incoming:
                result[key] = copy.deepcopy(default_value)
                continue
            candidate = incoming[key]
            if isinstance(default_value, dict):
                if not isinstance(candidate, dict):
                    raise RuntimeRegistryError(f"{field} must be an object.")
                result[key] = validate(default_value, candidate, field + ".")
            elif isinstance(default_value, bool):
                if not isinstance(candidate, bool):
                    raise RuntimeRegistryError(f"{field} must be boolean.")
                result[key] = candidate
            elif isinstance(default_value, int):
                if not isinstance(candidate, int) or isinstance(candidate, bool):
                    raise RuntimeRegistryError(f"{field} must be an integer.")
                result[key] = candidate
            elif isinstance(default_value, float):
                if not isinstance(candidate, (int, float)) or isinstance(candidate, bool):
                    raise RuntimeRegistryError(f"{field} must be numeric.")
                result[key] = float(candidate)
            elif isinstance(default_value, str):
                if not isinstance(candidate, str):
                    raise RuntimeRegistryError(f"{field} must be text.")
                result[key] = candidate
            elif isinstance(default_value, list):
                if not isinstance(candidate, list) or not all(isinstance(item, str) for item in candidate):
                    raise RuntimeRegistryError(f"{field} must be a list of strings.")
                result[key] = candidate
            else:
                raise RuntimeRegistryError(f"Unsupported schema type for {field}.")
        return result

    result = validate(DEFAULT_CONFIG, value, "")
    farming = result["farming"]
    if farming["travel_method"] not in {"Teleport", "Mixed", "Tween"}:
        raise RuntimeRegistryError("farming.travel_method is not supported.")
    if farming["sell_mode"] not in {"Stack Limit", "After Pickup"}:
        raise RuntimeRegistryError("farming.sell_mode is not supported.")
    if farming["stack_limit_mode"] not in {"Automatic", "Configured"}:
        raise RuntimeRegistryError("farming.stack_limit_mode is not supported.")
    if not 1 <= farming["stack_limit"] <= 100:
        raise RuntimeRegistryError("farming.stack_limit must be between 1 and 100.")
    if farming["quest"] not in {"", "Story Quest", "Daily Quest", "Other"}:
        raise RuntimeRegistryError("farming.quest is not supported.")
    if farming["npc"] not in {"", "NPC 1", "NPC 2", "NPC 3"}:
        raise RuntimeRegistryError("farming.npc is not supported.")
    if farming["mixed_threshold"] < 1 or farming["mixed_threshold"] > 100:
        raise RuntimeRegistryError("farming.mixed_threshold must be between 1 and 100.")
    if not 1 <= farming["lucky_target"] <= 9:
        raise RuntimeRegistryError("farming.lucky_target must be between 1 and 9.")
    if not 1 <= farming["item_esp_size"] <= 64:
        raise RuntimeRegistryError("farming.item_esp_size must be between 1 and 64.")
    stands = result["stands"]
    if stands["target_stand"] not in {"", "Stand A", "Stand B", "Stand C", "Random"}:
        raise RuntimeRegistryError("stands.target_stand is not supported.")
    if stands["resource_method"] not in {"Shop", "Farm and use"}:
        raise RuntimeRegistryError("stands.resource_method is not supported.")
    if stands["evolution_target"] not in {"", "Requiem", "Other"}:
        raise RuntimeRegistryError("stands.evolution_target is not supported.")
    player = result["player"]
    if not 0 <= player["walk_speed"] <= 500:
        raise RuntimeRegistryError("player.walk_speed must be between 0 and 500.")
    if not 0 <= player["fly_speed"] <= 1000:
        raise RuntimeRegistryError("player.fly_speed must be between 0 and 1000.")
    if not 0 <= player["jump_height"] <= 500:
        raise RuntimeRegistryError("player.jump_height must be between 0 and 500.")
    settings = result["settings"]
    if not 1 <= settings["fps"] <= 360:
        raise RuntimeRegistryError("settings.fps must be between 1 and 360.")
    return result


class RuntimeRegistry:
    """SQLite-backed registry for authenticated Runtime instances and typed config snapshots."""

    def __init__(self, database_path: Path, *, online_after: int = 90, stale_after: int = 180):
        self.database_path = Path(database_path)
        self.online_after = int(online_after)
        self.stale_after = int(stale_after)
        if self.online_after < 1 or self.stale_after <= self.online_after:
            raise ValueError("Invalid runtime heartbeat thresholds.")
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runtime_nodes (
                    runtime_id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    last_seen_at INTEGER,
                    last_sequence INTEGER NOT NULL DEFAULT 0,
                    last_config_version INTEGER NOT NULL DEFAULT 0,
                    disabled_at INTEGER
                );
                CREATE TABLE IF NOT EXISTS runtime_configs (
                    runtime_id TEXT PRIMARY KEY REFERENCES runtime_nodes(runtime_id),
                    version INTEGER NOT NULL,
                    config_json TEXT NOT NULL,
                    updated_at INTEGER NOT NULL
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def _session(self):
        db = self._connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_runtime(self, label: str) -> tuple[str, str]:
        clean_label = str(label).strip()[:80]
        if not clean_label:
            raise RuntimeRegistryError("Runtime label is required.")
        runtime_id = uuid.uuid4().hex
        token = "WHR-" + secrets.token_urlsafe(36)
        now = int(time.time())
        with self._session() as db:
            db.execute(
                "INSERT INTO runtime_nodes(runtime_id,label,token_hash,created_at) VALUES(?,?,?,?)",
                (runtime_id, clean_label, _digest(token), now),
            )
            default_config = validate_runtime_config(DEFAULT_CONFIG)
            db.execute(
                "INSERT INTO runtime_configs(runtime_id,version,config_json,updated_at) VALUES(?,?,?,?)",
                (runtime_id, 1, json.dumps(default_config, ensure_ascii=False), now),
            )
        return runtime_id, token

    def _authenticate(self, db: sqlite3.Connection, runtime_id: str, token: str) -> sqlite3.Row:
        row = db.execute(
            "SELECT * FROM runtime_nodes WHERE runtime_id=?",
            (runtime_id,),
        ).fetchone()
        if row is None or row["disabled_at"] is not None:
            raise RuntimeRegistryError("Runtime is unknown or disabled.")
        if not hmac.compare_digest(row["token_hash"], _digest(str(token))):
            raise RuntimeRegistryError("Runtime authentication failed.")
        return row

    def heartbeat(
        self,
        runtime_id: str,
        token: str,
        sequence: int,
        reported_config_version: int = 0,
        *,
        now: int | None = None,
    ) -> dict[str, Any]:
        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 1:
            raise RuntimeRegistryError("Heartbeat sequence must be a positive integer.")
        if not isinstance(reported_config_version, int) or isinstance(reported_config_version, bool) or reported_config_version < 0:
            raise RuntimeRegistryError("Reported config version must be a non-negative integer.")
        current_time = int(time.time()) if now is None else int(now)
        with self._session() as db:
            row = self._authenticate(db, runtime_id, token)
            if sequence <= row["last_sequence"]:
                if sequence == row["last_sequence"]:
                    return {"accepted": False, "duplicate": True, "config_version": row["last_config_version"]}
                raise RuntimeRegistryError("Heartbeat sequence is out of order.")
            config_row = db.execute(
                "SELECT version FROM runtime_configs WHERE runtime_id=?",
                (runtime_id,),
            ).fetchone()
            version = int(config_row["version"]) if config_row else 0
            db.execute(
                """UPDATE runtime_nodes
                   SET last_seen_at=?,last_sequence=?,last_config_version=?
                   WHERE runtime_id=?""",
                (current_time, sequence, version, runtime_id),
            )
            response: dict[str, Any] = {"accepted": True, "duplicate": False, "config_version": version}
            if reported_config_version < version:
                payload = db.execute(
                    "SELECT config_json FROM runtime_configs WHERE runtime_id=?",
                    (runtime_id,),
                ).fetchone()
                response["config"] = json.loads(payload["config_json"])
            return response

    def publish_config(self, runtime_id: str, config: dict[str, Any]) -> dict[str, Any]:
        validated = validate_runtime_config(config)
        now = int(time.time())
        with self._session() as db:
            row = db.execute(
                "SELECT runtime_id FROM runtime_nodes WHERE runtime_id=? AND disabled_at IS NULL",
                (runtime_id,),
            ).fetchone()
            if row is None:
                raise RuntimeRegistryError("Runtime is unknown or disabled.")
            current = db.execute(
                "SELECT version FROM runtime_configs WHERE runtime_id=?",
                (runtime_id,),
            ).fetchone()
            version = (int(current["version"]) if current else 0) + 1
            db.execute(
                """INSERT INTO runtime_configs(runtime_id,version,config_json,updated_at)
                   VALUES(?,?,?,?)
                   ON CONFLICT(runtime_id) DO UPDATE SET
                   version=excluded.version,config_json=excluded.config_json,updated_at=excluded.updated_at""",
                (runtime_id, version, json.dumps(validated, ensure_ascii=False), now),
            )
            return {"runtime_id": runtime_id, "version": version, "updated_at": now}

    def disable_runtime(self, runtime_id: str) -> bool:
        with self._session() as db:
            cur = db.execute(
                "UPDATE runtime_nodes SET disabled_at=? WHERE runtime_id=? AND disabled_at IS NULL",
                (int(time.time()), runtime_id),
            )
            return cur.rowcount == 1

    def list_runtimes(self, *, now: int | None = None) -> list[dict[str, Any]]:
        current_time = int(time.time()) if now is None else int(now)
        with self._session() as db:
            rows = db.execute(
                """SELECT n.runtime_id,n.label,n.created_at,n.last_seen_at,n.last_sequence,
                          n.last_config_version,n.disabled_at,c.version AS config_version
                   FROM runtime_nodes n LEFT JOIN runtime_configs c ON c.runtime_id=n.runtime_id
                   ORDER BY n.created_at DESC"""
            ).fetchall()
        result = []
        for row in rows:
            if row["disabled_at"] is not None:
                status = "disabled"
            elif row["last_seen_at"] is None:
                status = "never_connected"
            elif current_time - row["last_seen_at"] <= self.online_after:
                status = "online"
            elif current_time - row["last_seen_at"] <= self.stale_after:
                status = "stale"
            else:
                status = "offline"
            result.append({
                "runtime_id": row["runtime_id"],
                "label": row["label"],
                "created_at": row["created_at"],
                "last_seen_at": row["last_seen_at"],
                "last_sequence": row["last_sequence"],
                "config_version": row["config_version"] or 0,
                "status": status,
            })
        return result
