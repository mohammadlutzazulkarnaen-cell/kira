"""Rule based intent parser.

Used when no LLM API key is configured, and as the recovery path when the
LLM request fails. It understands common Indonesian and English phrasings,
but it is not the primary brain when AI is enabled.
"""
from __future__ import annotations

import re
from typing import Any

from app.commands.browser import SITES
from app.core import db
from app.windows import app_registry, system as winsys

WAKE_WORDS = ["hello kira", "hai kira", "halo kira", "hey kira", "kira"]

GREETINGS = {
    "hi", "hai", "hello", "halo", "hey", "selamat pagi", "selamat siang",
    "selamat malam", "good morning", "good evening", "pagi", "sore", "malam",
}
CANCEL_WORDS = {"berhenti", "stop", "diam", "batal", "cancel", "silence", "shut up"}
THANKS_WORDS = {"terima kasih", "thanks", "thank you", "makasih", "thx"}


def strip_wake_word(text: str) -> str:
    lowered = text.lower().strip()
    for word in WAKE_WORDS:
        if lowered.startswith(word):
            lowered = lowered[len(word):].lstrip(" ,.!?-")
            break
    return lowered.strip()


def _normalize(text: str) -> str:
    cleaned = text.lower().strip()
    cleaned = re.sub(r"[^\w\s\+:./%-]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _known_apps() -> list[tuple[str, str]]:
    """Return (spoken alias, registry/known name) pairs, longest first."""
    pairs: list[tuple[str, str]] = []
    for item in db.list_apps():
        pairs.append((item["name"].lower(), item["name"]))
    for key, item in app_registry.KNOWN_APPS.items():
        for alias in item.get("aliases", []):
            pairs.append((alias, key))
    pairs.sort(key=lambda pair: len(pair[0]), reverse=True)
    return pairs


def _match_app(text: str) -> str | None:
    for alias, name in _known_apps():
        if re.search(rf"\b{re.escape(alias)}\b", text):
            return name
    return None


def _match_site(text: str) -> str | None:
    for site in sorted(SITES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(site)}\b", text):
            return site
    return None


def _match_folder(text: str) -> str | None:
    for alias in sorted(winsys.KNOWN_FOLDERS, key=len, reverse=True):
        if alias and re.search(rf"\b{re.escape(alias)}\b", text):
            return alias
    return None


def _key_combo(text: str) -> list[str] | None:
    vocabulary = {
        "ctrl": "ctrl", "control": "ctrl", "alt": "alt", "shift": "shift",
        "win": "win", "windows": "win", "esc": "esc", "escape": "esc",
        "enter": "enter", "tab": "tab", "space": "space", "delete": "delete",
        "backspace": "backspace", "prtsc": "printscreen", "printscreen": "printscreen",
    }
    found = [value for word, value in vocabulary.items() if re.search(rf"\b{word}\b", text)]
    for letter in re.findall(r"\b([a-z0-9])\b", text):
        if letter not in ("a",):  # keep 'a' only if it looks like a real key list
            found.append(letter)
    return found or None


def parse(text: str) -> dict[str, Any]:
    lowered = strip_wake_word(text)
    normalized = _normalize(lowered)

    if not normalized:
        return {"reply": "Ya, saya di sini. Ada yang bisa saya bantu?", "actions": []}

    if normalized in GREETINGS or normalized.startswith(("hello", "hi ", "hai ")):
        return {
            "reply": "Halo, saya KIRA. Saya siap membantu. Mau buka aplikasi, folder, atau atur laptop?",
            "actions": [],
        }
    if normalized in THANKS_WORDS or normalized.startswith("terima kasih"):
        return {"reply": "Sama-sama. Saya siap kalau ada perintah lain.", "actions": []}
    if normalized in CANCEL_WORDS:
        return {"reply": "Baik, saya berhenti.", "actions": [], "cancel_speech": True}

    # emergency stop
    if "emergency stop" in normalized or "hentikan semua" in normalized:
        return {"reply": "Semua otomatisasi dihentikan.", "actions": [], "emergency_stop": True}

    actions: list[dict[str, Any]] = []

    # ---------------------------------------------------------- volume
    if re.search(r"\b(mute|bisu|matikan suara|senyapkan)\b", normalized) and "unmute" not in normalized:
        actions.append({"name": "mute_audio", "params": {}})
        return {"reply": "Baik, suara saya matikan.", "actions": actions}
    if re.search(r"\b(unmute|nyalakan suara|aktifkan suara|matikan mute)\b", normalized):
        actions.append({"name": "unmute_audio", "params": {}})
        return {"reply": "Baik, suara saya aktifkan kembali.", "actions": actions}

    volume_set = re.search(r"volume\s*(?:ke|to|=)?\s*(\d{1,3})", normalized)
    if volume_set:
        level = max(0, min(100, int(volume_set.group(1))))
        actions.append({"name": "set_volume", "params": {"level": level}})
        return {"reply": f"Baik, volume saya atur ke {level} persen.", "actions": actions}
    if re.search(r"\b(naikkan|naikin|tinggikan|volume up|turn up|keraskan)\b", normalized):
        actions.append({"name": "volume_up", "params": {"steps": 5}})
        return {"reply": "Baik, volume saya naikkan.", "actions": actions}
    if re.search(r"\b(turunkan|turunin|kecilkan|volume down|turn down|pelankan)\b", normalized):
        actions.append({"name": "volume_down", "params": {"steps": 5}})
        return {"reply": "Baik, volume saya turunkan.", "actions": actions}

    # --------------------------------------------------------- power
    if re.search(r"\b(batalkan shutdown|batalkan restart|cancel shutdown)\b", normalized):
        actions.append({"name": "cancel_shutdown", "params": {}})
        return {"reply": "Baik, shutdown saya batalkan.", "actions": actions}
    if re.search(r"\b(shutdown|matikan laptop|matikan komputer|turn off)\b", normalized):
        actions.append({"name": "shutdown_computer", "params": {"seconds": 30}})
        return {"reply": "Saya butuh konfirmasi sebelum mematikan laptop.", "actions": actions}
    if re.search(r"\b(restart|reboot|mulai ulang)\b", normalized):
        actions.append({"name": "restart_computer", "params": {"seconds": 30}})
        return {"reply": "Saya butuh konfirmasi sebelum restart laptop.", "actions": actions}

    # --------------------------------------------------------- system
    if re.search(r"\b(baterai|battery|daya)\b", normalized):
        actions.append({"name": "system_status", "params": {}})
        return {"reply": "Saya cek status baterai.", "actions": actions}
    if re.search(r"\b(kunci|lock)\b.*\b(laptop|screen|layar|windows)\b", normalized):
        actions.append({"name": "lock_screen", "params": {}})
        return {"reply": "Baik, laptop saya kunci.", "actions": actions}
    if re.search(r"\b(screenshot|tangkapan layar|screenshot|capture layar|screen capture)\b", normalized):
        actions.append({"name": "take_screenshot", "params": {}})
        return {"reply": "Baik, saya ambil screenshot.", "actions": actions}
    if re.search(r"\b(pengaturan|settings)\b", normalized) and "windows" in normalized:
        page = ""
        for word in ("display", "wifi", "bluetooth", "sound", "privacy", "update", "battery"):
            if word in normalized:
                page = word
                break
        actions.append({"name": "open_windows_settings", "params": {"page": page}})
        return {"reply": "Baik, pengaturan Windows saya buka.", "actions": actions}
    if re.search(r"\b(resolusi|screen size|ukuran layar)\b", normalized):
        actions.append({"name": "screen_size", "params": {}})
        return {"reply": "Saya cek resolusi layar.", "actions": actions}

    # -------------------------------------------------------- input
    type_match = re.search(r"\b(?:ketik(?:kan)?|type)\s+(.+)$", lowered)
    if type_match:
        text_to_type = type_match.group(1).strip().strip('"')
        actions.append({"name": "type_text", "params": {"text": text_to_type}})
        return {"reply": "Baik, saya ketikkan.", "actions": actions}

    if re.search(r"\b(tekan|press)\b", normalized):
        combo = _key_combo(normalized)
        if combo:
            actions.append({"name": "press_keys", "params": {"keys": combo}})
            return {"reply": "Baik, tombol saya tekan.", "actions": actions}

    if re.search(r"\b(kursor|mouse|cursor)\b", normalized):
        if re.search(r"\b(tengah|center|middle)\b", normalized):
            actions.append({"name": "move_mouse", "params": {}})
            return {"reply": "Baik, kursor saya pindahkan ke tengah layar.", "actions": actions}
        if "klik" in normalized or "click" in normalized:
            actions.append({"name": "click_mouse", "params": {}})
            return {"reply": "Baik, saya klik.", "actions": actions}

    # -------------------------------------------------------- browser
    if re.search(r"\b(cari|search|googling|google)\b", normalized):
        query = re.sub(
            r".*\b(?:cari(?:kan)?|search(?: for)?|googling|google)\b",
            "",
            normalized,
        )
        query = re.sub(r"\b(di|on|tentang|about|in google|google)\b", " ", query)
        query = re.sub(r"\s+", " ", query).strip()
        if re.search(r"\byoutube\b", normalized) and "cari" in normalized:
            actions.append({"name": "web_search", "params": {"query": query or "youtube", "engine": "youtube"}})
            return {"reply": "Baik, saya cari di YouTube.", "actions": actions}
        if query:
            actions.append({"name": "web_search", "params": {"query": query}})
            return {"reply": f"Baik, saya cari '{query}' di Google.", "actions": actions}

    if re.search(r"\b(tab baru|new tab)\b", normalized):
        actions.append({"name": "open_new_tab", "params": {}})
        return {"reply": "Baik, tab baru saya buka.", "actions": actions}

    url_match = re.search(r"(https?://[^\s]+)", lowered)
    if url_match:
        actions.append({"name": "open_url", "params": {"url": url_match.group(1)}})
        return {"reply": "Baik, website saya buka.", "actions": actions}

    site = _match_site(normalized)
    if site and re.search(r"\b(buka|open|go to|browse)\b", normalized):
        actions.append({"name": "open_url", "params": {"url": site}})
        return {"reply": f"Baik, saya buka {site}.", "actions": actions}

    # ---------------------------------------------------------- files
    folder = _match_folder(normalized)
    if folder and re.search(r"\b(buka|open|tampilkan|show|isi|list)\b", normalized):
        if re.search(r"\b(isi|list|tampilkan|show|contents)\b", normalized):
            actions.append({"name": "list_folder", "params": {"path": folder}})
            return {"reply": f"Baik, saya tampilkan isi folder {folder}.", "actions": actions}
        actions.append({"name": "open_folder", "params": {"path": folder}})
        return {"reply": f"Baik, folder {folder} saya buka.", "actions": actions}

    file_search = re.search(r"\b(?:cari|find|search)\s+file\s+(.+)$", lowered)
    if file_search:
        actions.append({"name": "search_files", "params": {"query": file_search.group(1).strip()}})
        return {"reply": "Baik, saya cari file itu.", "actions": actions}

    delete_match = re.search(r"\b(?:hapus|delete)\s+(?:file\s+)?(.+)$", lowered)
    if delete_match:
        actions.append({"name": "delete_file", "params": {"path": delete_match.group(1).strip()}})
        return {"reply": "Saya butuh konfirmasi sebelum menghapus file.", "actions": actions}

    # ------------------------------------------------------- apps close
    if re.search(r"\b(tutup|close|kill)\b", normalized):
        app = _match_app(normalized)
        if app:
            actions.append({"name": "close_application", "params": {"name": app}})
            return {"reply": f"Baik, saya tutup {app}.", "actions": actions}

    # ------------------------------------------------------- apps open
    if re.search(r"\b(buka|open|jalankan|launch|start|buka aplikasi)\b", normalized):
        app = _match_app(normalized)
        if app:
            actions.append({"name": "open_application", "params": {"name": app}})
            return {"reply": f"Baik, saya buka {app}.", "actions": actions}
        if "explorer" in normalized or "file explorer" in normalized:
            actions.append({"name": "open_file_explorer", "params": {}})
            return {"reply": "Baik, File Explorer saya buka.", "actions": actions}
        site = _match_site(normalized)
        if site:
            actions.append({"name": "open_url", "params": {"url": site}})
            return {"reply": f"Baik, saya buka {site}.", "actions": actions}

        # Unknown name: still try the registry so the agent can report a real
        # "not installed" error instead of guessing.
        unknown = re.search(
            r"\b(?:buka|open|jalankan|launch|start)\s+(?:aplikasi\s+|app\s+|application\s+)?([\w .+-]{2,60})$",
            normalized,
        )
        if unknown:
            name = unknown.group(1).strip()
            for filler in (" sekarang", " dong", " ya", " please", " for me"):
                name = name.replace(filler, "")
            if name:
                actions.append({"name": "open_application", "params": {"name": name}})
                return {"reply": f"Baik, saya coba buka {name}.", "actions": actions}

    if "coding" in normalized or "ngoding" in normalized:
        actions.append({"name": "open_application", "params": {"name": "vscode"}})
        return {
            "reply": "Baik, saya buka Visual Studio Code untuk mulai coding.",
            "actions": actions,
        }

    # ------------------------------------------------------- unknown
    return {
        "reply": (
            "Maaf, saya belum yakin maksud perintahnya. Bisa sebutkan aplikasi, folder, "
            "atau aksi yang diinginkan? Contoh: 'buka Brave' atau 'naikkan volume'."
        ),
        "actions": [],
    }
