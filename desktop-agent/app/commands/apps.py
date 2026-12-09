"""Application control actions."""
from __future__ import annotations

from typing import Any

from app.commands import app_trust
from app.core import db
from app.core.base import ActionSpec, ok, fail
from app.windows import app_registry


def _open_application(params: dict[str, Any]) -> dict[str, Any]:
    name = str(params.get("name", "")).strip()
    args = params.get("args") or []
    if isinstance(args, str):
        args = [args]
    apps = {item["name"].lower(): item for item in db.list_apps()}
    entry = apps.get(name.lower())
    trusted = entry["trusted"] if entry else app_trust.is_known(name)
    if not trusted and not db.get_permissions().get("untrusted_apps", False):
        return fail(
            f"'{name}' belum ada di daftar aplikasi terpercaya. Tambahkan dulu di Pengaturan > Daftar Aplikasi.",
            {"reason": "untrusted"},
        )
    return app_registry.launch_application(name, [str(a) for a in args])


def _close_application(params: dict[str, Any]) -> dict[str, Any]:
    name = str(params.get("name", "")).strip()
    return app_registry.close_application(name)


def _list_applications(params: dict[str, Any]) -> dict[str, Any]:
    items = []
    for app in db.list_apps():
        resolved = app_registry.resolve_app(app["name"])
        items.append(
            {
                "name": app["name"],
                "target": app["target"],
                "trusted": app["trusted"],
                "installed": bool(resolved),
                "resolved": resolved["target"] if resolved else None,
            }
        )
    installed = [i["name"] for i in items if i["installed"]]
    missing = [i["name"] for i in items if not i["installed"]]
    message = f"{len(installed)} aplikasi terdeteksi."
    if missing:
        message += f" Tidak terdeteksi: {', '.join(missing)}."
    return ok(message, {"apps": items})


def _check_application(params: dict[str, Any]) -> dict[str, Any]:
    name = str(params.get("name", "")).strip()
    resolved = app_registry.resolve_app(name)
    if resolved is None:
        return fail(f"Aplikasi '{name}' tidak ditemukan.", {"installed": False})
    return ok(f"'{name}' ditemukan.", {"installed": True, "target": resolved["target"]})


ACTIONS = [
    ActionSpec(
        name="open_application",
        description="Buka aplikasi Windows terdaftar, misalnya Brave, Notepad, VS Code, Spotify, Task Manager.",
        handler=_open_application,
        parameters={
            "name": {"type": "string", "description": "Nama aplikasi, contoh: Brave"},
            "args": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Argumen tambahan opsional untuk aplikasi.",
            },
        },
        required=["name"],
        permission="apps",
    ),
    ActionSpec(
        name="close_application",
        description="Tutup aplikasi Windows yang sedang berjalan berdasarkan nama.",
        handler=_close_application,
        parameters={"name": {"type": "string", "description": "Nama aplikasi yang akan ditutup."}},
        required=["name"],
        permission="apps",
    ),
    ActionSpec(
        name="list_applications",
        description="Tampilkan daftar aplikasi terdaftar dan status terpasangnya.",
        handler=_list_applications,
        permission="apps",
    ),
    ActionSpec(
        name="check_application",
        description="Periksa apakah sebuah aplikasi terpasang di laptop ini.",
        handler=_check_application,
        parameters={"name": {"type": "string"}},
        required=["name"],
        permission="apps",
    ),
]
