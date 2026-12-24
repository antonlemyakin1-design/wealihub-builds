from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("WEALIHUB_KEY_DB", ROOT / "data" / "keys.sqlite3"))
ADMIN_PASSWORD = os.environ.get("WEALIHUB_ADMIN_PASSWORD", "")
HOST = os.environ.get("WEALIHUB_API_HOST", "127.0.0.1")
PORT = int(os.environ.get("WEALIHUB_API_PORT", "8765"))
ADMIN_TOKENS: dict[str, float] = {}
TOKEN_TTL = 8 * 60 * 60
ALLOWED_DURATIONS = {1, 7, 15, 30}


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
            revoked_at INTEGER
        )
    """)
    db.commit()
    return db


def issue_key(label: str, days: int | None) -> tuple[str, dict]:
    if days is not None and days not in ALLOWED_DURATIONS:
        raise ValueError("Duration must be 1, 7, 15, 30 days or forever.")
    raw_key = "WH-" + secrets.token_urlsafe(32)
    now = int(time.time())
    expires = now + days * 86400 if days is not None else None
    key_id = secrets.token_hex(8)
    with connect() as db:
        db.execute(
            "INSERT INTO license_keys(id,key_hash,label,created_at,expires_at,revoked_at) VALUES(?,?,?,?,?,NULL)",
            (key_id, digest(raw_key), label[:80], now, expires),
        )
    return raw_key, {
        "id": key_id, "label": label[:80], "created_at": now,
        "expires_at": expires, "duration_days": days, "status": "active"
    }


def list_keys() -> list[dict]:
    now = int(time.time())
    with connect() as db:
        rows = db.execute(
            "SELECT id,label,created_at,expires_at,revoked_at FROM license_keys ORDER BY created_at DESC"
        ).fetchall()
    result = []
    for row in rows:
        status = "revoked" if row["revoked_at"] else (
            "expired" if row["expires_at"] and row["expires_at"] <= now else "active"
        )
        result.append({**dict(row), "status": status})
    return result


def revoke_key(key_id: str) -> bool:
    with connect() as db:
        cur = db.execute(
            "UPDATE license_keys SET revoked_at=? WHERE id=? AND revoked_at IS NULL",
            (int(time.time()), key_id),
        )
        return cur.rowcount == 1


def verify_key(raw_key: str) -> dict:
    if not raw_key or len(raw_key) > 160:
        return {"valid": False, "reason": "invalid_key"}
    now = int(time.time())
    with connect() as db:
        row = db.execute(
            "SELECT expires_at,revoked_at FROM license_keys WHERE key_hash=?",
            (digest(raw_key),),
        ).fetchone()
    if not row:
        return {"valid": False, "reason": "invalid_key", "server_time": now}
    if row["revoked_at"] is not None:
        return {"valid": False, "reason": "revoked", "server_time": now}
    expires_at = row["expires_at"]
    if expires_at is not None and expires_at <= now:
        return {"valid": False, "reason": "expired", "server_time": now, "expires_at": expires_at}
    return {
        "valid": True, "reason": "ok", "server_time": now,
        "expires_at": expires_at, "remaining_seconds": (expires_at - now) if expires_at else None,
        "perpetual": expires_at is None
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "wealihub-key-api/1.1"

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

        if not self.admin_ok():
            return self.send_json(401, {"error": "Authentication required"})

        if path == "/admin/keys":
            label = str(data.get("label", "Unlabelled")).strip() or "Unlabelled"
            raw_days = data.get("days")
            days = None if raw_days in (None, "", 0, "0", "forever") else int(raw_days)
            try:
                raw, metadata = issue_key(label, days)
            except ValueError as exc:
                return self.send_json(400, {"error": str(exc)})
            return self.send_json(201, {"key": raw, "license": metadata})

        if path.startswith("/admin/keys/") and path.endswith("/revoke"):
            key_id = path.removeprefix("/admin/keys/").removesuffix("/revoke").strip("/")
            if not key_id or len(key_id) > 40:
                return self.send_json(400, {"error": "Invalid key id"})
            return self.send_json(200, {"revoked": revoke_key(key_id)})

        return self.send_json(404, {"error": "Not found"})

    def do_GET(self):
        if not self.admin_ok():
            return self.send_json(401, {"error": "Authentication required"})
        if urlparse(self.path).path == "/admin/keys":
            return self.send_json(200, {"keys": list_keys()})
        return self.send_json(404, {"error": "Not found"})


def main():
    if not ADMIN_PASSWORD:
        raise SystemExit("Set WEALIHUB_ADMIN_PASSWORD before starting the developer API.")
    connect().close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"wealihub key API listening on http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
