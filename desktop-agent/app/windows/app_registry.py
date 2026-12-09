"""Resolve and launch Windows applications without a shell."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from app.core import db

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None

CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008

# Aliases and candidate locations. Nothing here is assumed to exist.
KNOWN_APPS: dict[str, dict[str, Any]] = {
    "brave": {
        "aliases": ["brave", "brave browser", "browser brave", "brave-browser"],
        "paths": [
            r"%PROGRAMFILES%\BraveSoftware\Brave-Browser\Application\brave.exe",
            r"%PROGRAMFILES(X86)%\BraveSoftware\Brave-Browser\Application\brave.exe",
            r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe",
        ],
        "procs": ["brave.exe"],
    },
    "chrome": {
        "aliases": ["chrome", "google chrome", "browser chrome"],
        "paths": [
            r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe",
            r"%PROGRAMFILES(X86)%\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        ],
        "procs": ["chrome.exe"],
    },
    "msedge": {
        "aliases": ["edge", "microsoft edge", "msedge"],
        "paths": [
            r"%PROGRAMFILES(X86)%\Microsoft\Edge\Application\msedge.exe",
            r"%PROGRAMFILES%\Microsoft\Edge\Application\msedge.exe",
        ],
        "procs": ["msedge.exe"],
    },
    "firefox": {
        "aliases": ["firefox", "mozilla firefox"],
        "paths": [r"%PROGRAMFILES%\Mozilla Firefox\firefox.exe"],
        "procs": ["firefox.exe"],
    },
    "vscode": {
        "aliases": ["vscode", "vs code", "visual studio code", "code editor"],
        "paths": [
            r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
            r"%PROGRAMFILES%\Microsoft VS Code\Code.exe",
        ],
        "procs": ["Code.exe"],
    },
    "notepad": {
        "aliases": ["notepad", "editor", "notepad windows"],
        "paths": [r"%WINDIR%\System32\notepad.exe", r"%WINDIR%\notepad.exe"],
        "procs": ["notepad.exe"],
    },
    "calculator": {
        "aliases": ["calculator", "calc", "kalkulator"],
        "paths": [r"%WINDIR%\System32\calc.exe"],
        "protocol": "calculator:",
        "procs": ["CalculatorApp.exe", "calc.exe"],
    },
    "taskmgr": {
        "aliases": ["task manager", "taskmgr", "taskmanager", "pengelola tugas"],
        "paths": [r"%WINDIR%\System32\Taskmgr.exe"],
        "procs": ["Taskmgr.exe"],
    },
    "explorer": {
        "aliases": ["file explorer", "explorer", "windows explorer", "penjelajah file"],
        "paths": [r"%WINDIR%\explorer.exe"],
        "procs": ["explorer.exe"],
    },
    "spotify": {
        "aliases": ["spotify", "spotify app"],
        "paths": [
            r"%APPDATA%\Spotify\Spotify.exe",
            r"%LOCALAPPDATA%\Microsoft\WindowsApps\Spotify.exe",
        ],
        "protocol": "spotify:",
        "procs": ["Spotify.exe"],
    },
    "settings": {
        "aliases": ["settings", "windows settings", "pengaturan windows", "pengaturan"],
        "protocol": "ms-settings:",
        "procs": ["SystemSettings.exe"],
    },
    "paint": {
        "aliases": ["paint", "ms paint"],
        "paths": [r"%WINDIR%\System32\mspaint.exe", r"%WINDIR%\mspaint.exe"],
        "alias_exe": "mspaint.exe",
        "procs": ["mspaint.exe"],
    },
    "cmd": {
        "aliases": ["command prompt", "cmd"],
        "paths": [r"%WINDIR%\System32\cmd.exe"],
        "procs": ["cmd.exe"],
    },
}


def _expand(path: str) -> Path | None:
    expanded = os.path.expandvars(path)
    for key, value in {
        "%PROGRAMFILES(X86)%": os.environ.get("ProgramFiles(x86)", ""),
        "%PROGRAMFILES%": os.environ.get("ProgramFiles", ""),
        "%LOCALAPPDATA%": os.environ.get("LOCALAPPDATA", ""),
        "%APPDATA%": os.environ.get("APPDATA", ""),
        "%WINDIR%": os.environ.get("WINDIR", r"C:\Windows"),
    }.items():
        expanded = expanded.replace(key, value)
    candidate = Path(expanded)
    return candidate if candidate.exists() else None


def _normalize(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


def _known_key(name: str) -> str | None:
    wanted = _normalize(name)
    for key, item in KNOWN_APPS.items():
        if wanted == key or wanted in item.get("aliases", []):
            return key
    if wanted.endswith(".exe") and wanted[:-4] in KNOWN_APPS:
        return wanted[:-4]
    return None


def _start_menu_shortcut(name: str) -> Path | None:
    wanted = _normalize(name).replace(" ", "")
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
    ]
    for root in roots:
        if not root.exists():
            continue
        for entry in root.rglob("*.lnk"):
            stem = _normalize(entry.stem).replace(" ", "")
            if wanted and (wanted == stem or wanted in stem):
                return entry
    return None


def _app_paths_registry(name: str) -> Path | None:
    try:
        import winreg
    except Exception:
        return None
    exe = name if name.lower().endswith(".exe") else f"{name}.exe"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(
                hive,
                rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "")
                path = Path(os.path.expandvars(str(value).strip('"')))
                if path.exists():
                    return path
        except OSError:
            continue
    return None


def resolve_app(name: str) -> dict[str, Any] | None:
    """Return {'target', 'args', 'procs', 'source'} for a name, or None."""
    registry_entry = db.find_app(name)
    if registry_entry and registry_entry["target"]:
        target = registry_entry["target"].strip()
        known = _known_key(target)
        if known:
            base = KNOWN_APPS[known]
            exe = _first_existing(base.get("paths", []))
            if exe:
                return {
                    "target": str(exe),
                    "args": registry_entry.get("args", ""),
                    "procs": base.get("procs", []),
                    "source": "registry-custom",
                    "trusted": registry_entry.get("trusted", True),
                }
        if target.startswith("http") or os.path.exists(os.path.expandvars(target)):
            return {
                "target": target,
                "args": registry_entry.get("args", ""),
                "procs": [],
                "source": "registry",
                "trusted": registry_entry.get("trusted", True),
            }
        known = _known_key(name)

    key = _known_key(name)
    if key:
        item = KNOWN_APPS[key]
        exe = _first_existing(item.get("paths", []))
        if exe:
            return {
                "target": str(exe),
                "args": "",
                "procs": item.get("procs", []),
                "source": "builtin",
                "trusted": True,
            }
        # Microsoft Store apps install an execution alias in WindowsApps.
        alias_candidates = []
        if item.get("alias_exe"):
            alias_candidates.append(rf"%LOCALAPPDATA%\Microsoft\WindowsApps\{item['alias_exe']}")
        alias_candidates.append(rf"%LOCALAPPDATA%\Microsoft\WindowsApps\{key}.exe")
        alias_exe = _first_existing(alias_candidates)
        if alias_exe:
            return {
                "target": str(alias_exe),
                "args": "",
                "procs": item.get("procs", []),
                "source": "store-alias",
                "trusted": True,
            }
        if item.get("protocol"):
            return {
                "target": item["protocol"],
                "args": "",
                "procs": item.get("procs", []),
                "source": "builtin-protocol",
                "trusted": True,
            }

    which = shutil.which(name)
    if which:
        return {"target": which, "args": "", "procs": [Path(which).name], "source": "path", "trusted": True}

    registry_path = _app_paths_registry(name)
    if registry_path:
        return {
            "target": str(registry_path),
            "args": "",
            "procs": [registry_path.name],
            "source": "app-paths",
            "trusted": True,
        }

    shortcut = _start_menu_shortcut(name)
    if shortcut:
        return {"target": str(shortcut), "args": "", "procs": [], "source": "start-menu", "trusted": True}

    direct = Path(os.path.expandvars(name))
    if direct.exists():
        return {"target": str(direct), "args": "", "procs": [], "source": "path", "trusted": True}
    return None


def _first_existing(paths: list[str]) -> Path | None:
    for raw in paths:
        found = _expand(raw)
        if found:
            return found
    return None


def process_running(names: list[str]) -> list[str]:
    if psutil is None or not names:
        return []
    lowered = {item.lower() for item in names}
    running = []
    for proc in psutil.process_iter(["name"]):
        try:
            pname = (proc.info.get("name") or "").lower()
        except Exception:
            continue
        if pname in lowered:
            running.append(pname)
    return sorted(set(running))


def launch_application(name: str, extra_args: list[str] | None = None) -> dict[str, Any]:
    target_info = resolve_app(name)
    if target_info is None:
        return {
            "ok": False,
            "message": f"Aplikasi '{name}' tidak ditemukan di laptop ini. Tambahkan di Pengaturan > Daftar Aplikasi.",
        }

    target = target_info["target"]
    args: list[str] = []
    registry_args = (target_info.get("args") or "").strip()
    if registry_args:
        args.extend(registry_args.split())
    if extra_args:
        args.extend([str(item) for item in extra_args])

    # Refuse shell-like targets.
    if any(ch in target for ch in ("&", "|", ">", "<", ";", "`", "$(")):
        return {"ok": False, "message": "Target aplikasi mengandung karakter yang tidak diizinkan."}

    try:
        if target.lower().endswith(".lnk"):
            os.startfile(target)  # noqa: S606 - shortcut launch
        elif target.endswith(":"):
            os.startfile(target)  # noqa: S606 - protocol handler
        elif target.lower().startswith(("http://", "https://")):
            os.startfile(target)  # noqa: S606
        else:
            subprocess.Popen(  # noqa: S603 - executable is validated above
                [target, *args],
                close_fds=True,
                creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                cwd=str(Path(target).parent) if Path(target).parent.exists() else None,
            )
    except FileNotFoundError:
        return {"ok": False, "message": f"File aplikasi tidak ditemukan: {target}"}
    except OSError as exc:
        return {"ok": False, "message": f"Aplikasi '{name}' gagal dijalankan: {exc}"}

    procs = target_info.get("procs", [])
    detected: list[str] = []
    if procs:
        deadline = time.time() + 4
        while time.time() < deadline:
            detected = process_running(procs)
            if detected:
                break
            time.sleep(0.3)

    if procs and not detected:
        return {
            "ok": False,
            "message": f"Perintah buka terkirim, tetapi proses {', '.join(procs)} tidak terdeteksi. Aplikasi mungkin lambat atau gagal dibuka.",
            "data": {"target": target},
        }
    return {
        "ok": True,
        "message": f"{name} berhasil dibuka.",
        "data": {"target": target, "processes": detected, "source": target_info.get("source")},
    }


def close_application(name: str) -> dict[str, Any]:
    target_info = resolve_app(name)
    procs: list[str] = []
    if target_info:
        procs = [item for item in target_info.get("procs", []) if item]
    if not procs:
        candidate = name if name.lower().endswith(".exe") else f"{name}.exe"
        procs = [candidate]

    if psutil is None:
        return {"ok": False, "message": "Modul psutil tidak tersedia, penutupan aplikasi tidak bisa dilakukan."}

    closed: list[str] = []
    denied: list[str] = []
    for proc in psutil.process_iter(["name", "pid"]):
        try:
            pname = (proc.info.get("name") or "").lower()
        except Exception:
            continue
        if pname in {p.lower() for p in procs}:
            try:
                proc.terminate()
                closed.append(pname)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                denied.append(pname)
    if closed:
        time.sleep(0.5)
        return {"ok": True, "message": f"Aplikasi {name} ditutup.", "data": {"closed": sorted(set(closed))}}
    if denied:
        return {"ok": False, "message": f"Tidak punya akses untuk menutup {name}."}
    return {"ok": False, "message": f"{name} tidak sedang berjalan."}
