"""Check real application control: resolve, launch, verify a process, then close it.

Paint is used because it holds no user data. The process is closed again by KIRA.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import psutil
from websockets.sync.client import connect

TOKEN = (Path(__file__).resolve().parent.parent / "data" / "auth_token.txt").read_text(encoding="utf-8").strip()
PROC = "mspaint.exe"


def running() -> bool:
    return any((proc.info.get("name") or "").lower() == PROC for proc in psutil.process_iter(["name"]))


def wait_reply(ws, timeout: float = 90.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        event = json.loads(ws.recv(timeout=max(0.1, deadline - time.time())))
        if event.get("type") == "message" and event["message"].get("role") == "assistant":
            return event["message"]
    raise TimeoutError("no assistant reply")


def main() -> int:
    if running():
        print("Paint sudah berjalan, test dilewati agar tidak menutup aplikasi pengguna.")
        return 0
    ok = True
    with connect(f"ws://127.0.0.1:8756/ws?token={TOKEN}") as ws:
        json.loads(ws.recv(timeout=10))  # hello
        ws.send(json.dumps({"type": "command", "text": "Buka Paint"}))
        message = wait_reply(ws)
        result = (message.get("results") or [{}])[0]
        print("buka:", result.get("action"), result.get("ok"), result.get("message"))
        time.sleep(1.5)
        started = running()
        print("proses berjalan:", started)
        ok = ok and bool(result.get("ok")) and started

        ws.send(json.dumps({"type": "command", "text": "Tutup Paint aplikasi paint"}))
        message = wait_reply(ws)
        result = (message.get("results") or [{}])[0]
        print("tutup:", result.get("action"), result.get("ok"), result.get("message"))
        time.sleep(1.5)
        stopped = not running()
        print("proses berhenti:", stopped)
        ok = ok and bool(result.get("ok")) and stopped

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
