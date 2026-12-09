"""Trust check for application names."""
from __future__ import annotations

from app.core import db
from app.windows import app_registry

SAFE_BUILTIN = {
    "brave", "chrome", "msedge", "vscode", "notepad", "calculator",
    "taskmgr", "explorer", "spotify", "settings", "paint", "cmd", "firefox",
}


def is_known(name: str) -> bool:
    entry = db.find_app(name)
    if entry is not None:
        return bool(entry["trusted"])
    # A name from the built in catalogue is trusted even when it is not
    # installed; the launcher then reports a real "not found" error.
    if app_registry._known_key(name) is not None:
        return True
    resolved = app_registry.resolve_app(name)
    if resolved is None:
        return False
    return resolved.get("source") in {
        "builtin",
        "builtin-protocol",
        "store-alias",
        "path",
        "app-paths",
        "start-menu",
    }
