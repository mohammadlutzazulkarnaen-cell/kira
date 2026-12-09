"""Windows audio control: absolute volume via pycaw, keys as fallback."""
from __future__ import annotations

import ctypes
import time
from typing import Any

VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
KEYEVENTF_KEYUP = 0x0002


def _press_vk(vk: int, times: int = 1) -> None:
    user32 = ctypes.windll.user32
    times = max(1, min(int(times), 50))
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.02)


def _pycaw_endpoint():
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    except Exception:
        return None
    try:
        device = AudioUtilities.GetSpeakers()
        interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))
    except Exception:
        return None


def get_volume() -> int | None:
    endpoint = _pycaw_endpoint()
    if endpoint is None:
        return None
    try:
        return int(round(endpoint.GetMasterVolumeLevelScalar() * 100))
    except Exception:
        return None


def get_mute() -> bool | None:
    endpoint = _pycaw_endpoint()
    if endpoint is None:
        return None
    try:
        return bool(endpoint.GetMute())
    except Exception:
        return None


def set_volume(level: int) -> dict[str, Any]:
    level = max(0, min(100, int(level)))
    endpoint = _pycaw_endpoint()
    if endpoint is None:
        return {
            "ok": False,
            "message": "Kontrol volume absolut tidak tersedia. Pasang paket pycaw, atau gunakan perintah naikkan/turunkan volume.",
        }
    try:
        endpoint.SetMasterVolumeLevelScalar(level / 100.0, None)
        endpoint.SetMute(0, None)
        return {"ok": True, "message": f"Volume diatur ke {level}%.", "data": {"volume": level}}
    except Exception as exc:
        return {"ok": False, "message": f"Gagal mengatur volume: {exc}"}


def step_volume(direction: str, steps: int = 5) -> dict[str, Any]:
    steps = max(1, min(int(steps), 25))
    vk = VK_VOLUME_UP if direction == "up" else VK_VOLUME_DOWN
    endpoint = _pycaw_endpoint()
    if endpoint is not None:
        try:
            current = int(round(endpoint.GetMasterVolumeLevelScalar() * 100))
            new_level = max(0, min(100, current + (steps * 2 if direction == "up" else -steps * 2)))
            endpoint.SetMasterVolumeLevelScalar(new_level / 100.0, None)
            return {
                "ok": True,
                "message": f"Volume {'dinaikkan' if direction == 'up' else 'diturunkan'} ke {new_level}%.",
                "data": {"volume": new_level},
            }
        except Exception:
            pass
    _press_vk(vk, steps)
    label = "dinaikkan" if direction == "up" else "diturunkan"
    return {"ok": True, "message": f"Volume {label}.", "data": {"steps": steps}}


def set_mute(mute: bool) -> dict[str, Any]:
    endpoint = _pycaw_endpoint()
    if endpoint is not None:
        try:
            endpoint.SetMute(1 if mute else 0, None)
            return {
                "ok": True,
                "message": "Suara dimatikan." if mute else "Suara diaktifkan kembali.",
                "data": {"muted": mute},
            }
        except Exception:
            pass
    current = get_mute()
    if current is not None and current == mute:
        return {"ok": True, "message": "Status suara tidak berubah.", "data": {"muted": mute}}
    _press_vk(VK_VOLUME_MUTE)
    return {
        "ok": True,
        "message": "Tombol mute ditekan." if mute else "Tombol mute ditekan (toggle).",
        "data": {"muted": mute, "verified": False},
    }
