"""Windows system helpers: battery, lock, power, settings pages, folders."""
from __future__ import annotations

import ctypes
import os
import subprocess
import time
from pathlib import Path
from typing import Any

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None

KNOWN_FOLDERS = {
    "downloads": "Downloads",
    "download": "Downloads",
    "unduhan": "Downloads",
    "documents": "Documents",
    "document": "Documents",
    "dokumen": "Documents",
    "desktop": "Desktop",
    "pictures": "Pictures",
    "photos": "Pictures",
    "gambar": "Pictures",
    "music": "Music",
    "musik": "Music",
    "videos": "Videos",
    "video": "Videos",
    "home": None,
    "user": None,
    "beranda": None,
}

SETTINGS_PAGES = {
    "display": "display",
    "tampilan": "display",
    "wifi": "network-wifi",
    "network": "network",
    "jaringan": "network",
    "bluetooth": "bluetooth",
    "sound": "sound",
    "suara": "sound",
    "privacy": "privacy",
    "privasi": "privacy",
    "update": "windowsupdate",
    "apps": "appsfeatures",
    "aplikasi": "appsfeatures",
    "battery": "batterysaver",
    "baterai": "batterysaver",
    "default": "",
}


def folder_path(name: str) -> Path | None:
    key = (name or "").strip().lower()
    home = Path.home()
    if key in KNOWN_FOLDERS:
        sub = KNOWN_FOLDERS[key]
        return home if sub is None else home / sub
    for alias, sub in KNOWN_FOLDERS.items():
        if alias and alias in key:
            return home if sub is None else home / sub
    candidate = Path(name).expanduser()
    return candidate if candidate.exists() and candidate.is_dir() else None


def open_path(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"ok": False, "message": f"Folder tidak ditemukan: {path}"}
    try:
        os.startfile(str(path))  # noqa: S606
    except OSError as exc:
        return {"ok": False, "message": f"Gagal membuka {path}: {exc}"}
    return {"ok": True, "message": f"{path.name or str(path)} berhasil dibuka.", "data": {"path": str(path)}}


def battery_status() -> dict[str, Any]:
    percent: int | None = None
    plugged: bool | None = None
    if psutil is not None:
        try:
            battery = psutil.sensors_battery()
            if battery is not None:
                percent = int(round(battery.percent))
                plugged = bool(battery.power_plugged)
        except Exception:
            pass
    if percent is None:
        try:
            class PowerStatus(ctypes.Structure):
                _fields_ = [
                    ("ACLineStatus", ctypes.c_byte),
                    ("BatteryFlag", ctypes.c_byte),
                    ("BatteryLifePercent", ctypes.c_byte),
                    ("SystemStatusFlag", ctypes.c_byte),
                    ("BatteryLifeTime", ctypes.c_ulong),
                    ("BatteryFullLifeTime", ctypes.c_ulong),
                ]

            status = PowerStatus()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
                if status.BatteryLifePercent != 255:
                    percent = int(status.BatteryLifePercent)
                plugged = status.ACLineStatus == 1
        except Exception:
            pass
    if percent is None:
        return {"ok": False, "message": "Informasi baterai tidak tersedia di perangkat ini."}
    charging = " (terisi listrik)" if plugged else " (memakai baterai)"
    message = f"Baterai laptop {percent}%{charging}."
    if percent <= 20 and not plugged:
        message += " Baterai rendah, segera isi daya."
    return {"ok": True, "message": message, "data": {"percent": percent, "plugged": plugged}}


def lock_workstation() -> dict[str, Any]:
    try:
        result = ctypes.windll.user32.LockWorkStation()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"Gagal mengunci laptop: {exc}"}
    if result:
        return {"ok": True, "message": "Laptop dikunci."}
    return {"ok": False, "message": "Windows menolak permintaan kunci layar."}


def open_settings(page: str = "") -> dict[str, Any]:
    key = SETTINGS_PAGES.get((page or "").strip().lower(), page.strip())
    uri = f"ms-settings:{key}" if key else "ms-settings:"
    try:
        os.startfile(uri)  # noqa: S606
    except OSError as exc:
        return {"ok": False, "message": f"Gagal membuka pengaturan Windows: {exc}"}
    return {"ok": True, "message": "Pengaturan Windows dibuka.", "data": {"uri": uri}}


def shutdown_later(seconds: int = 30, restart: bool = False) -> dict[str, Any]:
    seconds = max(10, min(int(seconds), 600))
    flag = "/r" if restart else "/s"
    try:
        result = subprocess.run(  # noqa: S603, S607 - fixed Windows binary, validated args
            ["shutdown", flag, "/t", str(seconds)],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"Gagal menjadwalkan: {exc}"}
    if result.returncode != 0:
        return {"ok": False, "message": f"Windows menolak: {result.stderr.strip() or result.stdout.strip()}"}
    action = "Restart" if restart else "Shutdown"
    return {
        "ok": True,
        "message": f"{action} dijadwalkan dalam {seconds} detik. Jalankan 'batalkan shutdown' untuk membatalkan.",
        "data": {"seconds": seconds, "restart": restart},
    }


def cancel_shutdown() -> dict[str, Any]:
    try:
        result = subprocess.run(  # noqa: S603, S607
            ["shutdown", "/a"], capture_output=True, text=True, timeout=10
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"Gagal membatalkan: {exc}"}
    if result.returncode != 0:
        return {"ok": False, "message": "Tidak ada shutdown yang sedang dijadwalkan."}
    return {"ok": True, "message": "Shutdown dibatalkan."}


def now_string() -> str:
    return time.strftime("%H:%M, %A %d %B %Y", time.localtime())
