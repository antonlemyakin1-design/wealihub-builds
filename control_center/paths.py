from __future__ import annotations

import os
import sys
from pathlib import Path


def resource_dir() -> Path:
    """Return the read-only directory containing bundled application resources."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    """Return a writable per-user data directory, never the PyInstaller bundle."""
    override = os.environ.get("WEALIHUB_DATA_DIR")
    if override:
        path = Path(override).expanduser()
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        path = Path(base) / "wealihub" if base else Path.home() / "AppData" / "Local" / "wealihub"
    elif os.environ.get("XDG_DATA_HOME"):
        path = Path(os.environ["XDG_DATA_HOME"]) / "wealihub"
    else:
        path = Path.home() / ".local" / "share" / "wealihub"
    path.mkdir(parents=True, exist_ok=True)
    return path
