"""SQLite persistence for KIRA.

Tables: command_history, conversation_history, application_registry,
user_settings, permission_settings.
Secrets are never written here.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any

from app import config

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS command_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    source TEXT NOT NULL,
    action TEXT NOT NULL,
    params TEXT NOT NULL,
    status TEXT NOT NULL,
    message TEXT NOT NULL,
    duration_ms INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conversation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    meta TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS application_registry (
    name TEXT PRIMARY KEY,
    target TEXT NOT NULL,
    args TEXT NOT NULL DEFAULT '',
    trusted INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS permission_settings (
    key TEXT PRIMARY KEY,
    enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);
"""

DEFAULT_SETTINGS: dict[str, Any] = {
    "wake_word_enabled": True,
    "always_listening": True,
    "wake_sensitivity": 0.5,
    "microphone_device": "default",
    "language": "id-ID",
    "tts_enabled": True,
    "tts_voice": "",
    "tts_rate": 175,
    "tts_volume": 1.0,
    "ai_model": "",
    "ai_base_url": "",
    "startup_enabled": False,
    "speak_browser_fallback": True,
}

DEFAULT_PERMISSIONS: dict[str, bool] = {
    "apps": True,
    "browser": True,
    "files_read": True,
    "files_write": True,
    "destructive": True,
    "system_control": True,
    "input_control": True,
    "power": True,
    "send_data": False,
    "untrusted_apps": False,
}

DEFAULT_APPS: list[tuple[str, str, str, int]] = [
    ("Brave", "brave", "", 1),
    ("Google Chrome", "chrome", "", 1),
    ("Microsoft Edge", "msedge", "", 1),
    ("Visual Studio Code", "vscode", "", 1),
    ("Notepad", "notepad", "", 1),
    ("Calculator", "calculator", "", 1),
    ("Task Manager", "taskmgr", "", 1),
    ("Spotify", "spotify", "", 1),
    ("File Explorer", "explorer", "", 1),
    ("Windows Settings", "ms-settings:", "", 1),
]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def init_db() -> None:
    with _lock, connect() as conn:
        conn.executescript(SCHEMA)
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO user_settings (key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
        for key, enabled in DEFAULT_PERMISSIONS.items():
            conn.execute(
                "INSERT OR IGNORE INTO permission_settings (key, enabled, updated_at) VALUES (?, ?, ?)",
                (key, 1 if enabled else 0, now()),
            )
        for name, target, args, trusted in DEFAULT_APPS:
            conn.execute(
                "INSERT OR IGNORE INTO application_registry (name, target, args, trusted, created_at) VALUES (?, ?, ?, ?, ?)",
                (name, target, args, trusted, now()),
            )
        conn.commit()


# ------------------------------------------------------------------ settings
def get_setting(key: str, default: Any = None) -> Any:
    with _lock, connect() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        return DEFAULT_SETTINGS.get(key, default)
    try:
        return json.loads(row["value"])
    except json.JSONDecodeError:
        return default


def set_setting(key: str, value: Any) -> None:
    with _lock, connect() as conn:
        conn.execute(
            "INSERT INTO user_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )
        conn.commit()


def all_settings() -> dict[str, Any]:
    data = dict(DEFAULT_SETTINGS)
    with _lock, connect() as conn:
        rows = conn.execute("SELECT key, value FROM user_settings").fetchall()
    for row in rows:
        try:
            data[row["key"]] = json.loads(row["value"])
        except json.JSONDecodeError:
            continue
    return data


# --------------------------------------------------------------- permissions
def get_permissions() -> dict[str, bool]:
    data = dict(DEFAULT_PERMISSIONS)
    with _lock, connect() as conn:
        rows = conn.execute("SELECT key, enabled FROM permission_settings").fetchall()
    for row in rows:
        data[row["key"]] = bool(row["enabled"])
    return data


def set_permission(key: str, enabled: bool) -> None:
    with _lock, connect() as conn:
        conn.execute(
            "INSERT INTO permission_settings (key, enabled, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET enabled = excluded.enabled, updated_at = excluded.updated_at",
            (key, 1 if enabled else 0, now()),
        )
        conn.commit()


# --------------------------------------------------------------------- apps
def list_apps() -> list[dict[str, Any]]:
    with _lock, connect() as conn:
        rows = conn.execute(
            "SELECT name, target, args, trusted FROM application_registry ORDER BY name"
        ).fetchall()
    return [
        {
            "name": row["name"],
            "target": row["target"],
            "args": row["args"],
            "trusted": bool(row["trusted"]),
        }
        for row in rows
    ]


def upsert_app(name: str, target: str, args: str = "", trusted: bool = True) -> None:
    with _lock, connect() as conn:
        conn.execute(
            "INSERT INTO application_registry (name, target, args, trusted, created_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(name) DO UPDATE SET target = excluded.target, args = excluded.args, trusted = excluded.trusted",
            (name, target, args, 1 if trusted else 0, now()),
        )
        conn.commit()


def delete_app(name: str) -> None:
    with _lock, connect() as conn:
        conn.execute("DELETE FROM application_registry WHERE name = ?", (name,))
        conn.commit()


def find_app(name: str) -> dict[str, Any] | None:
    wanted = (name or "").strip().lower()
    for item in list_apps():
        if item["name"].lower() == wanted:
            return item
    return None


# ------------------------------------------------------------------ history
def log_command(
    source: str,
    action: str,
    params: dict[str, Any],
    status: str,
    message: str,
    duration_ms: int = 0,
) -> int:
    with _lock, connect() as conn:
        cursor = conn.execute(
            "INSERT INTO command_history (ts, source, action, params, status, message, duration_ms) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (now(), source, action, json.dumps(params, default=str), status, message, duration_ms),
        )
        conn.commit()
        return int(cursor.lastrowid)


def log_conversation(session_id: str, role: str, content: str, meta: dict | None = None) -> None:
    with _lock, connect() as conn:
        conn.execute(
            "INSERT INTO conversation_history (ts, session_id, role, content, meta) VALUES (?, ?, ?, ?, ?)",
            (now(), session_id, role, content, json.dumps(meta or {}, default=str)),
        )
        conn.commit()


def recent_commands(limit: int = 40) -> list[dict[str, Any]]:
    with _lock, connect() as conn:
        rows = conn.execute(
            "SELECT id, ts, source, action, status, message, duration_ms "
            "FROM command_history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def recent_conversation(session_id: str, limit: int = 20) -> list[dict[str, str]]:
    with _lock, connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM conversation_history WHERE session_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]
