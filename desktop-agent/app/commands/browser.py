"""Browser control actions. No shell, only validated URLs."""
from __future__ import annotations

import webbrowser
from typing import Any
from urllib.parse import quote_plus

from app.core.base import ActionSpec, ok, fail
from app.core.security import safe_url

SITES = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "google": "https://www.google.com",
    "chatgpt": "https://chatgpt.com",
    "gmail": "https://mail.google.com",
    "drive": "https://drive.google.com",
    "maps": "https://maps.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "x": "https://x.com",
    "twitter": "https://x.com",
    "netflix": "https://www.netflix.com",
    "spotify web": "https://open.spotify.com",
    "stackoverflow": "https://stackoverflow.com",
    "wikipedia": "https://www.wikipedia.org",
    "npm": "https://www.npmjs.com",
    "linkedin": "https://www.linkedin.com",
}


def _open_url(params: dict[str, Any]) -> dict[str, Any]:
    raw = str(params.get("url", "")).strip()
    lowered = raw.lower()
    if lowered in SITES:
        url = SITES[lowered]
    else:
        try:
            url = safe_url(raw)
        except ValueError as exc:
            return fail(str(exc))
    try:
        opened = webbrowser.open(url, new=2)
    except Exception as exc:  # noqa: BLE001
        return fail(f"Gagal membuka browser: {exc}")
    if not opened:
        return fail("Browser default tidak merespons permintaan membuka URL.")
    return ok(f"Website {url} dibuka di browser default.", {"url": url})


def _web_search(params: dict[str, Any]) -> dict[str, Any]:
    query = str(params.get("query", "")).strip()
    engine = str(params.get("engine", "google")).strip().lower() or "google"
    if not query:
        return fail("Kata kunci pencarian kosong.")
    templates = {
        "google": "https://www.google.com/search?q=",
        "bing": "https://www.bing.com/search?q=",
        "duckduckgo": "https://duckduckgo.com/?q=",
        "youtube": "https://www.youtube.com/results?search_query=",
    }
    base = templates.get(engine)
    if base is None:
        return fail(f"Mesin pencari tidak didukung: {engine}")
    url = base + quote_plus(query)
    try:
        webbrowser.open(url, new=2)
    except Exception as exc:  # noqa: BLE001
        return fail(f"Gagal membuka pencarian: {exc}")
    return ok(f"Pencarian '{query}' dibuka di {engine}.", {"url": url})


def _new_tab(params: dict[str, Any]) -> dict[str, Any]:
    from app.windows.screen import press_keys

    return press_keys(["ctrl", "t"])


ACTIONS = [
    ActionSpec(
        name="open_url",
        description="Buka website di browser default. Contoh: youtube, github, chatgpt, atau URL lengkap.",
        handler=_open_url,
        parameters={
            "url": {
                "type": "string",
                "description": "Nama situs populer atau URL http/https.",
            }
        },
        required=["url"],
        permission="browser",
    ),
    ActionSpec(
        name="web_search",
        description="Cari sesuatu di mesin pencari memakai browser default.",
        handler=_web_search,
        parameters={
            "query": {"type": "string", "description": "Kata kunci pencarian."},
            "engine": {
                "type": "string",
                "enum": ["google", "bing", "duckduckgo", "youtube"],
                "description": "Mesin pencari. Default google.",
            },
        },
        required=["query"],
        permission="browser",
    ),
    ActionSpec(
        name="open_new_tab",
        description="Buka tab baru di jendela browser yang sedang aktif.",
        handler=_new_tab,
        permission="input_control",
    ),
]
