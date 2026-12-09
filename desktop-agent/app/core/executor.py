"""Action executor: validation, permissions, confirmation, timeout, logging."""
from __future__ import annotations

import concurrent.futures
import logging
import threading
import time
from typing import Any

from app import config
from app.core import db
from app.core.base import ActionSpec
from app.core.hub import hub
from app.core.state import runtime

logger = logging.getLogger("kira.executor")

_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="kira-action")
_specs: dict[str, ActionSpec] = {}


def register_specs(specs: list[ActionSpec]) -> None:
    for spec in specs:
        if spec.name in _specs:
            raise ValueError(f"Duplicate action name: {spec.name}")
        _specs[spec.name] = spec


def get_spec(name: str) -> ActionSpec | None:
    return _specs.get(name)


def all_specs() -> list[ActionSpec]:
    return list(_specs.values())


def tool_schemas() -> list[dict[str, Any]]:
    return [spec.tool_schema() for spec in _specs.values()]


# ------------------------------------------------------------- validation
def _check_type(value: Any, expected: str) -> bool:
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    return True


def validate_params(spec: ActionSpec, params: dict[str, Any]) -> str | None:
    if not isinstance(params, dict):
        return "Parameter perintah tidak valid."
    unknown = set(params) - set(spec.parameters)
    if unknown:
        return f"Parameter tidak dikenal: {', '.join(sorted(unknown))}"
    for name in spec.required:
        if name not in params or params[name] in ("", None):
            return f"Parameter wajib tidak ada: {name}"
    for name, schema in spec.parameters.items():
        if name not in params or params[name] is None:
            continue
        expected = schema.get("type")
        if expected and not _check_type(params[name], expected):
            return f"Parameter '{name}' harus bertipe {expected}."
        enum = schema.get("enum")
        if enum and params[name] not in enum:
            return f"Parameter '{name}' harus salah satu dari: {', '.join(map(str, enum))}"
        if expected in ("string",) and len(str(params[name])) > 4000:
            return f"Parameter '{name}' terlalu panjang."
    return None


# -------------------------------------------------------------- execution
def _publish_activity(entry: dict[str, Any]) -> None:
    hub.publish({"type": "activity", "item": entry})


def run_action(
    name: str,
    params: dict[str, Any] | None = None,
    *,
    source: str = "ai",
    approved: bool = False,
) -> dict[str, Any]:
    params = params or {}
    spec = get_spec(name)
    if spec is None:
        message = f"Perintah tidak didukung: {name}"
        db.log_command(source, name or "unknown", params, "rejected", message)
        return {
            "ok": False,
            "message": message,
            "action": name,
            "needs_confirmation": False,
        }

    try:
        runtime.assert_running()
    except RuntimeError as exc:
        return _deny(source, spec, params, str(exc), "stopped")

    error = validate_params(spec, params)
    if error:
        db.log_command(source, spec.name, params, "invalid", error)
        _publish_activity(
            {"action": spec.name, "status": "error", "detail": error, "ts": db.now()}
        )
        return {"ok": False, "message": error, "action": spec.name, "needs_confirmation": False}

    if spec.permission:
        permissions = db.get_permissions()
        if not permissions.get(spec.permission, False):
            message = {
                "apps": "Izin membuka aplikasi dimatikan di pengaturan.",
                "browser": "Izin kontrol browser dimatikan di pengaturan.",
                "files_read": "Izin membaca file dimatikan di pengaturan.",
                "files_write": "Izin mengubah file dimatikan di pengaturan.",
                "destructive": "Izin tindakan berisiko dimatikan di pengaturan.",
                "system_control": "Izin kontrol sistem dimatikan di pengaturan.",
                "input_control": "Izin kontrol keyboard dan mouse dimatikan di pengaturan.",
                "power": "Izin tindakan daya (shutdown/restart) dimatikan di pengaturan.",
                "send_data": "Izin mengirim data keluar dimatikan di pengaturan.",
                "untrusted_apps": "Izin menjalankan aplikasi yang belum dipercaya dimatikan di pengaturan.",
            }.get(spec.permission, "Izin tindakan ditolak.")
            return _deny(source, spec, params, message, "denied")

    if spec.risk == "high" and not approved:
        if db.get_setting("confirm_risky", True):
            prompt = spec.confirm_prompt or f"Setujui tindakan berisiko: {spec.name}?"
            token = runtime.create_confirmation(spec.name, params, prompt)
            message = "Saya membutuhkan konfirmasi sebelum melanjutkan."
            db.log_command(source, spec.name, params, "pending_confirmation", message)
            return {
                "ok": False,
                "message": message,
                "action": spec.name,
                "needs_confirmation": True,
                "token": token,
                "prompt": prompt,
                "params": params,
            }

    return _execute(spec, params, source)


def _deny(source: str, spec: ActionSpec, params: dict[str, Any], message: str, status: str) -> dict:
    db.log_command(source, spec.name, params, status, message)
    _publish_activity({"action": spec.name, "status": "error", "detail": message, "ts": db.now()})
    return {"ok": False, "message": message, "action": spec.name, "needs_confirmation": False}


def _execute(spec: ActionSpec, params: dict[str, Any], source: str) -> dict[str, Any]:
    started = time.time()
    timeout = spec.timeout or config.ACTION_TIMEOUT_SECONDS
    runtime.set_state("executing", spec.name)
    try:
        future = _pool.submit(spec.handler, params)
        result = future.result(timeout=timeout)
        if not isinstance(result, dict):
            result = {"ok": False, "message": "Hasil aksi tidak valid."}
    except concurrent.futures.TimeoutError:
        result = {"ok": False, "message": f"Perintah melewati batas waktu {timeout:.0f} detik."}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Action %s failed", spec.name)
        result = {"ok": False, "message": f"Gagal menjalankan {spec.name}: {exc}"}

    duration_ms = int((time.time() - started) * 1000)
    status = "success" if result.get("ok") else "error"
    message = str(result.get("message", ""))
    db.log_command(source, spec.name, params, status, message, duration_ms)
    _publish_activity(
        {
            "action": spec.name,
            "status": status,
            "detail": message,
            "duration_ms": duration_ms,
            "ts": db.now(),
        }
    )
    runtime.set_state("success" if result.get("ok") else "error", message)
    return {
        "ok": bool(result.get("ok")),
        "message": message,
        "action": spec.name,
        "data": result.get("data", {}),
        "needs_confirmation": False,
        "duration_ms": duration_ms,
    }


def confirm_action(token: str) -> dict[str, Any]:
    pending = runtime.pop_confirmation(token)
    if pending is None:
        return {"ok": False, "message": "Permintaan konfirmasi tidak ditemukan atau sudah kedaluwarsa."}
    spec = get_spec(pending["action"])
    if spec is None:
        return {"ok": False, "message": "Aksi tidak dikenal."}
    return _execute(spec, pending["params"], "confirmed")


def deny_action(token: str) -> dict[str, Any]:
    pending = runtime.pop_confirmation(token)
    if pending is None:
        return {"ok": False, "message": "Permintaan konfirmasi tidak ditemukan."}
    message = "Tindakan dibatalkan oleh pengguna."
    db.log_command("user", pending["action"], pending["params"], "denied", message)
    runtime.set_state("idle", message)
    return {"ok": True, "message": message}


_hook_lock = threading.Lock()
