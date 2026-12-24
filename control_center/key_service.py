from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from control_center.paths import data_dir
from control_center.runtime_registry import RuntimeRegistry, RuntimeRegistryError

DB_PATH = Path(os.environ.get("WEALIHUB_KEY_DB", data_dir() / "keys.sqlite3"))
RUNTIME_REGISTRY = RuntimeRegistry(data_dir() / "runtimes.sqlite3")
ADMIN_PASSWORD = os.environ.get("WEALIHUB_ADMIN_PASSWORD", "")
HOST = os.environ.get("WEALIHUB_API_HOST", "127.0.0.1")
PORT = int(os.environ.get("WEALIHUB_API_PORT", "8765"))
ADMIN_TOKENS: dict[str, float] = {}
TOKEN_TTL = 8 * 60 * 60
ALLOWED_DURATIONS = {1, 7, 15, 30}
_SERVER: ThreadingHTTPServer | None = None
_SERVER_THREAD = None


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS license_keys (
            id TEXT PRIMARY KEY,
            key_hash TEXT NOT NULL UNIQUE,
            label TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            expires_at INTEGER,
            revoked_at INTEGER,
            duration_days INTEGER,
            activated_at INTEGER
        )
    """)
    columns = {row["name"] for row in db.execute("PRAGMA table_info(license_keys)")}
    if "duration_days" not in columns:
        db.execute("ALTER TABLE license_keys ADD COLUMN duration_days INTEGER")
    if "activated_at" not in columns:
        db.execute("ALTER TABLE license_keys ADD COLUMN activated_at INTEGER")
    # Preserve licenses created by the previous version: their term started at creation.
    db.execute(
        "UPDATE license_keys SET activated_at=created_at WHERE activated_at IS NULL AND duration_days IS NULL"
    )
    db.commit()
    return db

@contextmanager
def connection():
    """Yield a SQLite connection and always close its file handle."""
    db = connect()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()



def issue_key(label: str, days: int | None) -> tuple[str, dict]:
    if days is not None and days not in ALLOWED_DURATIONS:
        raise ValueError("Duration must be 1, 7, 15, 30 days or forever.")
    raw_key = "WH-" + secrets.token_urlsafe(32)
    now = int(time.time())
    duration_value = days if days is not None else -1
    key_id = secrets.token_hex(8)
    with connection() as db:
        db.execute(
            """INSERT INTO license_keys
               (id,key_hash,label,created_at,expires_at,revoked_at,duration_days,activated_at)
               VALUES(?,?,?,?,NULL,NULL,?,NULL)""",
            (key_id, digest(raw_key), label[:80], now, duration_value),
        )
    return raw_key, {
        "id": key_id, "label": label[:80], "created_at": now,
        "expires_at": None, "duration_days": days,
        "status": "not_activated"
    }


def list_keys() -> list[dict]:
    now = int(time.time())
    with connection() as db:
        rows = db.execute(
            """SELECT id,label,created_at,expires_at,revoked_at,duration_days,activated_at
               FROM license_keys ORDER BY created_at DESC"""
        ).fetchall()
    result = []
    for row in rows:
        if row["revoked_at"]:
            status = "revoked"
        elif row["activated_at"] is None:
            status = "not_activated"
        elif row["expires_at"] and row["expires_at"] <= now:
            status = "expired"
        else:
            status = "active"
        item = dict(row)
        if item["duration_days"] == -1:
            item["duration_days"] = None
            item["perpetual"] = True
        else:
            item["perpetual"] = False
        item["status"] = status
        result.append(item)
    return result


def revoke_key(key_id: str) -> bool:
    with connection() as db:
        cur = db.execute(
            "UPDATE license_keys SET revoked_at=? WHERE id=? AND revoked_at IS NULL",
            (int(time.time()), key_id),
        )
        return cur.rowcount == 1


def verify_key(raw_key: str) -> dict:
    if not raw_key or len(raw_key) > 160:
        return {"valid": False, "reason": "invalid_key"}
    now = int(time.time())
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            """SELECT expires_at,revoked_at,duration_days,activated_at
               FROM license_keys WHERE key_hash=?""",
            (digest(raw_key),),
        ).fetchone()
        if not row:
            db.commit()
            return {"valid": False, "reason": "invalid_key", "server_time": now}
        if row["revoked_at"] is not None:
            db.commit()
            return {"valid": False, "reason": "revoked", "server_time": now}

        activated_at = row["activated_at"]
        expires_at = row["expires_at"]
        duration_days = row["duration_days"]

        # Start the license clock exactly once, on first successful activation.
        if activated_at is None:
            activated_at = now
            expires_at = None if duration_days == -1 else now + int(duration_days) * 86400
            db.execute(
                "UPDATE license_keys SET activated_at=?,expires_at=? WHERE key_hash=? AND activated_at IS NULL",
                (activated_at, expires_at, digest(raw_key)),
            )
        db.commit()

    if expires_at is not None and expires_at <= now:
        return {"valid": False, "reason": "expired", "server_time": now, "expires_at": expires_at}
    return {
        "valid": True, "reason": "ok", "server_time": now,
        "activated_at": activated_at, "expires_at": expires_at,
        "remaining_seconds": (expires_at - now) if expires_at else None,
        "perpetual": expires_at is None
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "wealihub-key-api/1.2"

    def log_message(self, fmt, *args):
        print("[wealihub-api]", fmt % args)

    def send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = min(int(self.headers.get("Content-Length", "0")), 8192)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            value = json.loads(raw.decode("utf-8"))
            return value if isinstance(value, dict) else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}

    def admin_ok(self) -> bool:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return False
        token = auth[7:]
        expiry = ADMIN_TOKENS.get(token, 0)
        if expiry <= time.time():
            ADMIN_TOKENS.pop(token, None)
            return False
        return True

    def do_POST(self):
        path = urlparse(self.path).path
        data = self.read_json()

        if path == "/admin/login":
            if not ADMIN_PASSWORD:
                return self.send_json(503, {"error": "Set WEALIHUB_ADMIN_PASSWORD before starting the API."})
            supplied = str(data.get("password", ""))
            if not hmac.compare_digest(supplied, ADMIN_PASSWORD):
                return self.send_json(401, {"error": "Invalid credentials"})
            token = secrets.token_urlsafe(32)
            ADMIN_TOKENS[token] = time.time() + TOKEN_TTL
            return self.send_json(200, {"token": token, "expires_in": TOKEN_TTL})

        if path == "/runtime/verify":
            return self.send_json(200, verify_key(str(data.get("key", ""))))

        if path == "/runtime/heartbeat":
            try:
                result = RUNTIME_REGISTRY.heartbeat(
                    str(data.get("runtime_id", "")),
                    str(data.get("token", "")),
                    data.get("sequence"),
                    data.get("config_version", 0),
                )
                return self.send_json(200, result)
            except RuntimeRegistryError as exc:
                status = 401 if "authentication" in str(exc).lower() or "disabled" in str(exc).lower() else 400
                return self.send_json(status, {"error": str(exc)})

        if not self.admin_ok():
            return self.send_json(401, {"error": "Authentication required"})

        if path == "/admin/keys":
            label = str(data.get("label", "Unlabelled")).strip() or "Unlabelled"
            raw_days = data.get("days")
            try:
                days = None if raw_days in (None, "", 0, "0", "forever") else int(raw_days)
                raw, metadata = issue_key(label, days)
            except (ValueError, TypeError) as exc:
                return self.send_json(400, {"error": str(exc)})
            return self.send_json(201, {"key": raw, "license": metadata})

        if path == "/admin/runtimes":
            try:
                runtime_id, token = RUNTIME_REGISTRY.create_runtime(str(data.get("label", "")))
                return self.send_json(201, {"runtime_id": runtime_id, "token": token})
            except RuntimeRegistryError as exc:
                return self.send_json(400, {"error": str(exc)})

        if path.startswith("/admin/runtimes/") and path.endswith("/config"):
            runtime_id = path.removeprefix("/admin/runtimes/").removesuffix("/config").strip("/")
            try:
                result = RUNTIME_REGISTRY.publish_config(runtime_id, data.get("config", {}))
                return self.send_json(200, result)
            except RuntimeRegistryError as exc:
                return self.send_json(400, {"error": str(exc)})

        if path.startswith("/admin/runtimes/") and path.endswith("/disable"):
            runtime_id = path.removeprefix("/admin/runtimes/").removesuffix("/disable").strip("/")
            return self.send_json(200, {"disabled": RUNTIME_REGISTRY.disable_runtime(runtime_id)})

        if path.startswith("/admin/keys/") and path.endswith("/revoke"):
            key_id = path.removeprefix("/admin/keys/").removesuffix("/revoke").strip("/")
            if not key_id or len(key_id) > 40:
                return self.send_json(400, {"error": "Invalid key id"})
            return self.send_json(200, {"revoked": revoke_key(key_id)})

        return self.send_json(404, {"error": "Not found"})

    def do_GET(self):
        if not self.admin_ok():
            return self.send_json(401, {"error": "Authentication required"})
        path = urlparse(self.path).path
        if path == "/admin/keys":
            return self.send_json(200, {"keys": list_keys()})
        if path == "/admin/runtimes":
            return self.send_json(200, {"runtimes": RUNTIME_REGISTRY.list_runtimes()})
        return self.send_json(404, {"error": "Not found"})


def start_background_server():
    """Start one local API instance inside the desktop app."""
    global _SERVER, _SERVER_THREAD
    if not ADMIN_PASSWORD:
        return None
    if _SERVER is not None:
        return _SERVER
    connect().close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    import threading
    thread = threading.Thread(target=server.serve_forever, name="wealihub-key-api", daemon=True)
    thread.start()
    _SERVER = server
    _SERVER_THREAD = thread
    return server


def stop_background_server():
    """Stop the embedded API cleanly when the desktop application exits."""
    global _SERVER, _SERVER_THREAD
    server, thread = _SERVER, _SERVER_THREAD
    _SERVER = None
    _SERVER_THREAD = None
    if server is not None:
        server.shutdown()
        server.server_close()
    if thread is not None and thread.is_alive():
        thread.join(timeout=3)


def main():
    if not ADMIN_PASSWORD:
        raise SystemExit("Set WEALIHUB_ADMIN_PASSWORD before starting the developer API.")
    connect().close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"wealihub key API listening on http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
