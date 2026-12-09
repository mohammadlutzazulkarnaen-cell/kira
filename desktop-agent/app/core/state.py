"""Shared runtime state for the agent process."""
from __future__ import annotations

import secrets
import threading
import time
from typing import Any

from app import config
from app.core.hub import hub

STATES = ("idle", "listening", "processing", "executing", "speaking", "success", "error")


class Runtime:
    def __init__(self) -> None:
        self.state: str = "idle"
        self.state_detail: str = ""
        self.started_at = time.time()
        self.stop_event = threading.Event()
        self.speak_stop = threading.Event()
        self.pending: dict[str, dict[str, Any]] = {}
        self.pending_lock = threading.Lock()
        self.session_id = "local"
        self._speaking = False

    # ------------------------------------------------------------- state
    def set_state(self, state: str, detail: str = "") -> None:
        if state not in STATES:
            state = "idle"
        self.state = state
        self.state_detail = detail
        hub.publish({"type": "state", "state": state, "detail": detail})

    # -------------------------------------------------------------- stop
    def trigger_stop(self) -> None:
        self.stop_event.set()
        self.speak_stop.set()
        with self.pending_lock:
            self.pending.clear()
        self.set_state("idle", "Emergency stop aktif")
        hub.publish({"type": "control", "stop_active": True})
        hub.publish(
            {
                "type": "log",
                "level": "warn",
                "message": "Emergency stop aktif. Semua aksi menunggu dihentikan.",
            }
        )

    def clear_stop(self) -> None:
        self.stop_event.clear()
        hub.publish({"type": "control", "stop_active": False})

    def assert_running(self) -> None:
        if self.stop_event.is_set():
            raise RuntimeError(
                "Emergency stop aktif. Tekan 'Lanjutkan' di dashboard untuk mengaktifkan lagi."
            )

    # ------------------------------------------------------ confirmations
    def create_confirmation(self, action: str, params: dict[str, Any], prompt: str) -> str:
        token = secrets.token_urlsafe(16)
        with self.pending_lock:
            self._purge_expired()
            self.pending[token] = {
                "action": action,
                "params": params,
                "prompt": prompt,
                "created": time.time(),
            }
        return token

    def pop_confirmation(self, token: str) -> dict[str, Any] | None:
        with self.pending_lock:
            self._purge_expired()
            return self.pending.pop(token, None)

    def _purge_expired(self) -> None:
        limit = time.time() - config.CONFIRM_TTL_SECONDS
        for token in [t for t, item in self.pending.items() if item["created"] < limit]:
            self.pending.pop(token, None)

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    def set_speaking(self, value: bool) -> None:
        self._speaking = value


runtime = Runtime()
