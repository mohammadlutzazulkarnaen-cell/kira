"""Keyboard and mouse automation. Strict key allowlist."""
from __future__ import annotations

from typing import Any

from app.core.base import ActionSpec, fail
from app.windows import screen


def _press_keys(params: dict[str, Any]) -> dict[str, Any]:
    keys = params.get("keys")
    if isinstance(keys, str):
        keys = [item.strip() for item in keys.replace("+", " ").split() if item.strip()]
    if not isinstance(keys, list) or not keys:
        return fail("Daftar tombol kosong.")
    try:
        return screen.press_keys([str(item) for item in keys])
    except ValueError as exc:
        return fail(str(exc))


def _type_text(params: dict[str, Any]) -> dict[str, Any]:
    text = str(params.get("text", ""))
    return screen.type_text(text, float(params.get("interval", 0.01) or 0.01))


def _move_mouse(params: dict[str, Any]) -> dict[str, Any]:
    x = params.get("x")
    y = params.get("y")
    try:
        return screen.move_mouse(int(x) if x is not None else None, int(y) if y is not None else None)
    except Exception as exc:  # noqa: BLE001
        return fail(f"Gagal memindahkan kursor: {exc}")


def _click(params: dict[str, Any]) -> dict[str, Any]:
    button = str(params.get("button", "left") or "left")
    if button not in ("left", "right", "middle"):
        return fail("Tombol mouse harus left, right, atau middle.")
    try:
        return screen.click(
            int(params["x"]) if params.get("x") is not None else None,
            int(params["y"]) if params.get("y") is not None else None,
            button,
        )
    except Exception as exc:  # noqa: BLE001
        return fail(f"Klik gagal: {exc}")


def _scroll(params: dict[str, Any]) -> dict[str, Any]:
    try:
        return screen.scroll(int(params.get("amount", 0) or 0))
    except Exception as exc:  # noqa: BLE001
        return fail(f"Scroll gagal: {exc}")


def _screen_size(params: dict[str, Any]) -> dict[str, Any]:
    try:
        width, height = screen.screen_size()
    except Exception as exc:  # noqa: BLE001
        return fail(f"Ukuran layar tidak terbaca: {exc}")
    return {"ok": True, "message": f"Layar {width}x{height}.", "data": {"width": width, "height": height}}


ACTIONS = [
    ActionSpec(
        name="press_keys",
        description="Tekan kombinasi tombol, contoh ['ctrl','shift','esc'] atau ['win'].",
        handler=_press_keys,
        parameters={
            "keys": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Daftar tombol. Contoh: ['ctrl','c'].",
            }
        },
        required=["keys"],
        permission="input_control",
        risk="medium",
    ),
    ActionSpec(
        name="type_text",
        description="Ketikkan teks ke jendela yang sedang aktif.",
        handler=_type_text,
        parameters={
            "text": {"type": "string"},
            "interval": {"type": "number", "description": "Jeda antar karakter, default 0.01."},
        },
        required=["text"],
        permission="input_control",
        risk="medium",
    ),
    ActionSpec(
        name="move_mouse",
        description="Pindahkan kursor. Tanpa koordinat, kursor pindah ke tengah layar.",
        handler=_move_mouse,
        parameters={
            "x": {"type": "integer"},
            "y": {"type": "integer"},
        },
        permission="input_control",
        risk="medium",
    ),
    ActionSpec(
        name="click_mouse",
        description="Klik mouse pada posisi tertentu atau posisi kursor saat ini.",
        handler=_click,
        parameters={
            "x": {"type": "integer"},
            "y": {"type": "integer"},
            "button": {"type": "string", "enum": ["left", "right", "middle"]},
        },
        permission="input_control",
        risk="medium",
    ),
    ActionSpec(
        name="scroll_screen",
        description="Scroll layar. Nilai positif ke atas, negatif ke bawah.",
        handler=_scroll,
        parameters={"amount": {"type": "integer"}},
        required=["amount"],
        permission="input_control",
        risk="medium",
    ),
    ActionSpec(
        name="screen_size",
        description="Dapatkan resolusi layar utama.",
        handler=_screen_size,
        permission="input_control",
    ),
]
