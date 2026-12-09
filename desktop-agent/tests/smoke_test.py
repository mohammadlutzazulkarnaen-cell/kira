"""Local smoke test for the KIRA Desktop Agent.

Runs against a live agent on 127.0.0.1:8756. It checks auth, the WebSocket
handshake, and a few real actions. Destructive actions are not tested.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx
from websockets.sync.client import connect

BASE = "http://127.0.0.1:8756"
TOKEN_FILE = Path(__file__).resolve().parent.parent / "data" / "auth_token.txt"
TOKEN = TOKEN_FILE.read_text(encoding="utf-8").strip()

results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


def check_auth() -> None:
    with httpx.Client(timeout=10) as client:
        health = client.get(f"{BASE}/api/health")
        record("health tanpa token", health.status_code == 200, str(health.json()))
        status = client.get(f"{BASE}/api/status")
        record("status tanpa token ditolak", status.status_code == 401, f"HTTP {status.status_code}")
        data = client.get(f"{BASE}/api/status", headers={"X-Kira-Token": TOKEN}).json()
        record(
            "status dengan token",
            data.get("app") == "KIRA",
            f"voice STT={data['voice'].get('stt_backend')} mic={data['voice'].get('mic_available')}",
        )
        print("  AI enabled:", data.get("ai_enabled"), "| actions:", len(data.get("actions", [])))


def read_until(ws, wanted: list[str], timeout: float = 40.0, role: str | None = None) -> list[dict]:
    events: list[dict] = []
    deadline = time.time() + timeout
    while time.time() < deadline:
        raw = ws.recv(timeout=max(0.1, deadline - time.time()))
        event = json.loads(raw)
        events.append(event)
        if event.get("type") in wanted:
            if role is None:
                return events
            message = event.get("message") or {}
            if message.get("role") == role:
                return events
    return events


def check_websocket() -> None:
    bad_closed = False
    try:
        with connect(f"ws://127.0.0.1:8756/ws?token=wrong") as ws:
            ws.recv(timeout=3)
    except Exception:
        bad_closed = True
    record("websocket token salah ditolak", bad_closed)

    with connect(f"ws://127.0.0.1:8756/ws?token={TOKEN}") as ws:
        events = read_until(ws, ["hello"], timeout=10)
        hello = next((item for item in events if item.get("type") == "hello"), None)
        record("websocket hello", hello is not None, (hello or {}).get("version", ""))

        commands = [
            ("Berapa persen baterai laptopku?", "system_status"),
            ("Ambil screenshot", "take_screenshot"),
            ("Buka aplikasi yang tidak terpasang xyzapp", "open_application"),
            ("Naikkan volume", "volume_up"),
        ]
        for text, expected_action in commands:
            ws.send(json.dumps({"type": "command", "text": text}))
            events = read_until(ws, ["message"], timeout=60, role="assistant")
            assistant = [e for e in reversed(events) if e.get("type") == "message" and e["message"]["role"] == "assistant"]
            if not assistant:
                record(f"perintah: {text}", False, "tidak ada jawaban")
                continue
            message = assistant[0]["message"]
            actions = [item.get("action") for item in message.get("results", [])]
            record(
                f"perintah: {text}",
                expected_action in actions,
                f"aksi={actions} jawab='{message['text'][:90]}'",
            )


def check_confirm_flow() -> None:
    downloads = Path.home() / "Downloads"
    if not downloads.exists():
        record("konfirmasi hapus file", False, "folder Downloads tidak ada")
        return
    target = downloads / "kira-smoke-test.txt"
    target.write_text("KIRA smoke test", encoding="utf-8")
    with connect(f"ws://127.0.0.1:8756/ws?token={TOKEN}") as ws:
        read_until(ws, ["hello"], timeout=10)
        ws.send(json.dumps({"type": "command", "text": f"Hapus file {target}"}))
        events = read_until(ws, ["message"], timeout=60, role="assistant")
        assistant = [e for e in reversed(events) if e.get("type") == "message" and e["message"]["role"] == "assistant"]
        token = None
        if assistant:
            for item in assistant[0]["message"].get("results", []):
                if item.get("needs_confirmation"):
                    token = item.get("token")
        record("hapus file minta konfirmasi", bool(token))
        if token:
            with httpx.Client(timeout=30, headers={"X-Kira-Token": TOKEN}) as client:
                denied = client.post(f"{BASE}/api/deny/{token}").json()
            record("konfirmasi bisa dibatalkan", denied.get("ok") is True, denied.get("message", ""))
            record("file masih ada setelah batal", target.exists())
    if target.exists():
        target.unlink()


def main() -> int:
    try:
        check_auth()
        check_websocket()
        check_confirm_flow()
    except Exception as exc:  # noqa: BLE001
        record("smoke test", False, f"exception: {exc}")
    failed = [name for name, ok, _ in results if not ok]
    print("\n" + "=" * 60)
    print(f"{len(results) - len(failed)}/{len(results)} checks passed")
    if failed:
        print("Failed:", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
