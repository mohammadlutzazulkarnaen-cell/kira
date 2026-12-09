"""Start the agent automatically at Windows login (Startup folder shortcut)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from app import config

RUN_SCRIPT = config.BASE_DIR / "run.py"


def startup_folder() -> Path:
    appdata = os.environ.get("APPDATA", "")
    return Path(appdata) / "Microsoft/Windows/Start Menu/Programs/Startup"


def startup_file() -> Path:
    return startup_folder() / config.STARTUP_VBS_NAME


def is_enabled() -> bool:
    return startup_file().exists()


def _python_command() -> tuple[str, str]:
    python_exe = sys.executable
    entry = Path(sys.argv[0]).resolve()
    if entry.suffix.lower() == ".exe" and "python" not in entry.name.lower():
        return (str(entry), "")
    return (python_exe, str(RUN_SCRIPT))


def set_enabled(enabled: bool) -> dict:
    folder = startup_folder()
    target = startup_file()
    if not enabled:
        if target.exists():
            target.unlink()
        return {"ok": True, "message": "Startup otomatis dimatikan.", "data": {"enabled": False}}
    if not folder.exists():
        return {"ok": False, "message": "Folder Startup Windows tidak ditemukan."}
    python_exe, script = _python_command()
    if script:
        run_line = f'"{python_exe}" "{script}"'
    else:
        run_line = f'"{python_exe}"'
    content = (
        'Set WshShell = CreateObject("WScript.Shell")\n'
        f'WshShell.Run "{run_line}", 0, False\n'
    )
    try:
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        return {"ok": False, "message": f"Gagal menulis file startup: {exc}"}
    return {
        "ok": True,
        "message": "Startup otomatis diaktifkan.",
        "data": {"enabled": True, "file": str(target)},
    }


def launch_detached() -> dict:
    """Debug helper: start the agent in a background process."""
    python_exe, script = _python_command()
    if not script:
        return {"ok": False, "message": "Tidak bisa menemukan run.py."}
    try:
        subprocess.Popen(  # noqa: S603
            [python_exe, script],
            cwd=str(config.BASE_DIR),
            creationflags=0x00000008,
            close_fds=True,
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"Gagal menjalankan agent: {exc}"}
    return {"ok": True, "message": "Agent dijalankan di background."}
