"""Screenshot capture and basic input automation helpers."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from app import config

ALLOWED_KEYS = {
    "ctrl", "alt", "shift", "win", "windows", "cmd", "enter", "return", "esc", "escape",
    "tab", "space", "backspace", "delete", "del", "insert", "home", "end",
    "pageup", "pagedown", "up", "down", "left", "right", "printscreen", "capslock",
    "numlock", "scrolllock", "pause", "apps",
    "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
    "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
    "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
    "volumeup", "volumedown", "volumemute", "playpause", "nexttrack", "prevtrack",
}
KEY_ALIASES = {
    "control": "ctrl",
    "windows": "win",
    "option": "alt",
    "return": "enter",
    "escape": "esc",
    "del": "delete",
    "pgup": "pageup",
    "pgdn": "pagedown",
}


def take_screenshot() -> dict[str, Any]:
    config.SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"kira-{time.strftime('%Y%m%d-%H%M%S')}.png"
    path = config.SCREENSHOT_DIR / filename
    try:
        from PIL import ImageGrab  # type: ignore

        image = ImageGrab.grab(all_screens=True)
        image.save(path)
    except Exception:
        try:
            import pyautogui  # type: ignore

            pyautogui.screenshot(str(path))  # type: ignore[arg-type]
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"Screenshot gagal: {exc}"}
    if not path.exists() or path.stat().st_size == 0:
        return {"ok": False, "message": "Screenshot gagal dibuat."}
    return {
        "ok": True,
        "message": f"Screenshot disimpan di {path}",
        "data": {"path": str(path)},
    }


def _pyautogui():
    import pyautogui  # type: ignore

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.05
    return pyautogui


def normalize_keys(keys: list[str]) -> list[str]:
    normalized: list[str] = []
    for key in keys:
        item = KEY_ALIASES.get(str(key).strip().lower(), str(key).strip().lower())
        if item not in ALLOWED_KEYS:
            raise ValueError(f"Tombol tidak diizinkan: {key}")
        normalized.append(item)
    if not normalized:
        raise ValueError("Daftar tombol kosong.")
    return normalized


def press_keys(keys: list[str]) -> dict[str, Any]:
    normalized = normalize_keys(keys)
    gui = _pyautogui()
    if len(normalized) == 1:
        gui.press(normalized[0])
    else:
        gui.hotkey(*normalized)
    return {
        "ok": True,
        "message": f"Tombol {' + '.join(normalized)} ditekan.",
        "data": {"keys": normalized},
    }


def type_text(text: str, interval: float = 0.01) -> dict[str, Any]:
    if not text:
        return {"ok": False, "message": "Teks yang diketik kosong."}
    gui = _pyautogui()
    gui.write(text, interval=max(0.0, min(interval, 0.2)))
    return {"ok": True, "message": "Teks diketik.", "data": {"length": len(text)}}


def screen_size() -> tuple[int, int]:
    gui = _pyautogui()
    return gui.size()


def move_mouse(x: int | None, y: int | None) -> dict[str, Any]:
    gui = _pyautogui()
    width, height = gui.size()
    target_x = int(x) if x is not None else width // 2
    target_y = int(y) if y is not None else height // 2
    if not (0 <= target_x <= width and 0 <= target_y <= height):
        return {"ok": False, "message": "Koordinat di luar layar."}
    gui.moveTo(target_x, target_y, duration=0.3)
    return {
        "ok": True,
        "message": f"Kursor dipindahkan ke ({target_x}, {target_y}).",
        "data": {"x": target_x, "y": target_y},
    }


def click(x: int | None = None, y: int | None = None, button: str = "left") -> dict[str, Any]:
    gui = _pyautogui()
    if x is not None and y is not None:
        width, height = gui.size()
        if not (0 <= int(x) <= width and 0 <= int(y) <= height):
            return {"ok": False, "message": "Koordinat di luar layar."}
        gui.click(int(x), int(y), button=button)
    else:
        gui.click(button=button)
    return {
        "ok": True,
        "message": f"Klik {button} dijalankan" + (f" pada ({x}, {y})." if x is not None else " pada posisi kursor."),
        "data": {"x": x, "y": y, "button": button},
    }


def scroll(amount: int) -> dict[str, Any]:
    gui = _pyautogui()
    gui.scroll(int(amount))
    return {"ok": True, "message": f"Scroll {amount}.", "data": {"amount": amount}}
