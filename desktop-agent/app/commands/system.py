"""Windows system control actions."""
from __future__ import annotations

from typing import Any

from app.core.base import ActionSpec, ok, fail
from app.windows import screen, system as winsys, volume


def _set_volume(params: dict[str, Any]) -> dict[str, Any]:
    return volume.set_volume(int(params.get("level", 50)))


def _volume_up(params: dict[str, Any]) -> dict[str, Any]:
    return volume.step_volume("up", int(params.get("steps", 5) or 5))


def _volume_down(params: dict[str, Any]) -> dict[str, Any]:
    return volume.step_volume("down", int(params.get("steps", 5) or 5))


def _mute(params: dict[str, Any]) -> dict[str, Any]:
    return volume.set_mute(True)


def _unmute(params: dict[str, Any]) -> dict[str, Any]:
    current = volume.get_mute()
    if current is False:
        return ok("Suara sudah aktif.")
    return volume.set_mute(False)


def _lock(params: dict[str, Any]) -> dict[str, Any]:
    return winsys.lock_workstation()


def _screenshot(params: dict[str, Any]) -> dict[str, Any]:
    return screen.take_screenshot()


def _battery(params: dict[str, Any]) -> dict[str, Any]:
    data = winsys.battery_status()
    vol = volume.get_volume()
    if data.get("data") is not None:
        data["data"]["volume"] = vol
    return data


def _open_settings(params: dict[str, Any]) -> dict[str, Any]:
    return winsys.open_settings(str(params.get("page", "") or ""))


def _shutdown(params: dict[str, Any]) -> dict[str, Any]:
    return winsys.shutdown_later(int(params.get("seconds", 30) or 30), restart=False)


def _restart(params: dict[str, Any]) -> dict[str, Any]:
    return winsys.shutdown_later(int(params.get("seconds", 30) or 30), restart=True)


def _cancel_shutdown(params: dict[str, Any]) -> dict[str, Any]:
    return winsys.cancel_shutdown()


def _clipboard(params: dict[str, Any]) -> dict[str, Any]:
    text = str(params.get("text", ""))
    try:
        import pyperclip  # type: ignore

        pyperclip.copy(text)
        return ok("Teks disalin ke clipboard.", {"length": len(text)})
    except Exception:
        return fail("Modul clipboard tidak tersedia. Pasang paket pyperclip.")


ACTIONS = [
    ActionSpec(
        name="set_volume",
        description="Atur volume sistem ke persentase tertentu (0-100).",
        handler=_set_volume,
        parameters={"level": {"type": "integer", "description": "Persentase volume 0-100."}},
        required=["level"],
        permission="system_control",
    ),
    ActionSpec(
        name="volume_up",
        description="Naikkan volume suara.",
        handler=_volume_up,
        parameters={"steps": {"type": "integer", "description": "Jumlah langkah, default 5."}},
        permission="system_control",
    ),
    ActionSpec(
        name="volume_down",
        description="Turunkan volume suara.",
        handler=_volume_down,
        parameters={"steps": {"type": "integer", "description": "Jumlah langkah, default 5."}},
        permission="system_control",
    ),
    ActionSpec(
        name="mute_audio",
        description="Matikan suara laptop (mute).",
        handler=_mute,
        permission="system_control",
    ),
    ActionSpec(
        name="unmute_audio",
        description="Aktifkan kembali suara laptop.",
        handler=_unmute,
        permission="system_control",
    ),
    ActionSpec(
        name="lock_screen",
        description="Kunci layar Windows.",
        handler=_lock,
        permission="system_control",
    ),
    ActionSpec(
        name="take_screenshot",
        description="Ambil screenshot layar penuh dan simpan ke folder Pictures/KIRA Screenshots.",
        handler=_screenshot,
        permission="system_control",
    ),
    ActionSpec(
        name="system_status",
        description="Ambil status laptop: persentase baterai dan volume.",
        handler=_battery,
        permission="system_control",
    ),
    ActionSpec(
        name="open_windows_settings",
        description="Buka halaman pengaturan Windows, misalnya display, wifi, sound, bluetooth.",
        handler=_open_settings,
        parameters={"page": {"type": "string", "description": "Halaman pengaturan. Opsional."}},
        permission="system_control",
    ),
    ActionSpec(
        name="shutdown_computer",
        description="Matikan laptop setelah hitungan detik. Butuh konfirmasi pengguna.",
        handler=_shutdown,
        parameters={"seconds": {"type": "integer", "description": "Jeda detik sebelum shutdown, 10-600."}},
        permission="power",
        risk="high",
        confirm_prompt="Matikan laptop sekarang? Ada jeda 30 detik untuk membatalkan.",
    ),
    ActionSpec(
        name="restart_computer",
        description="Restart laptop setelah hitungan detik. Butuh konfirmasi pengguna.",
        handler=_restart,
        parameters={"seconds": {"type": "integer", "description": "Jeda detik sebelum restart, 10-600."}},
        permission="power",
        risk="high",
        confirm_prompt="Restart laptop sekarang? Ada jeda 30 detik untuk membatalkan.",
    ),
    ActionSpec(
        name="cancel_shutdown",
        description="Batalkan shutdown atau restart yang sedang dijadwalkan.",
        handler=_cancel_shutdown,
        permission="power",
    ),
    ActionSpec(
        name="copy_to_clipboard",
        description="Salin teks ke clipboard Windows.",
        handler=_clipboard,
        parameters={"text": {"type": "string"}},
        required=["text"],
        permission="system_control",
    ),
]
