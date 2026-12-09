"""Text to speech with pyttsx3 (Windows SAPI5).

pyttsx3 uses COM and must be created and used in the same thread. One dedicated
speech thread owns the engine; callers push text into a queue and wait for the
result with a deadline.
"""
from __future__ import annotations

import logging
import queue
import threading
from typing import Any

from app import config
from app.core import db
from app.core.hub import hub
from app.core.state import runtime

logger = logging.getLogger("kira.tts")

_worker: "_Speaker | None" = None
_worker_lock = threading.Lock()


class _Speaker(threading.Thread):
    def __init__(self) -> None:
        super().__init__(name="kira-tts", daemon=True)
        self.requests: queue.Queue = queue.Queue()
        self.ready = threading.Event()
        self.engine: Any | None = None
        self.error: str | None = None
        self._stopping = threading.Event()
        self._speaking = threading.Event()

    def run(self) -> None:
        try:
            import pyttsx3  # type: ignore

            self.engine = pyttsx3.init()
        except Exception as exc:  # noqa: BLE001
            self.error = str(exc)
            logger.warning("TTS unavailable: %s", exc)
            self.ready.set()
            return
        self.ready.set()
        while True:
            item = self.requests.get()
            if item is None:
                break
            text, done, outcome = item
            self._speaking.set()
            try:
                self._configure()
                self.engine.say(text)
                self.engine.runAndWait()
                outcome["ok"] = not runtime.speak_stop.is_set()
            except Exception as exc:  # noqa: BLE001
                logger.warning("TTS failed: %s", exc)
                outcome["ok"] = False
            finally:
                self._speaking.clear()
                done.set()

    def _configure(self) -> None:
        engine = self.engine
        if engine is None:
            raise RuntimeError("TTS engine tidak tersedia")
        wanted = str(db.get_setting("tts_voice", "") or "")
        voices = engine.getProperty("voices") or []
        chosen = None
        if wanted:
            for voice in voices:
                if wanted == voice.id or wanted.lower() in voice.name.lower():
                    chosen = voice
                    break
        if chosen is None:
            language = str(db.get_setting("language", "id-ID"))
            if language.startswith("id"):
                for voice in voices:
                    marker = f"{voice.name} {' '.join(getattr(voice, 'languages', []) or [])}".lower()
                    if "indonesia" in marker or "id-id" in marker or "id_id" in marker:
                        chosen = voice
                        break
        if chosen is not None:
            engine.setProperty("voice", chosen.id)
        rate = int(db.get_setting("tts_rate", config.TTS_RATE) or config.TTS_RATE)
        volume = float(db.get_setting("tts_volume", config.TTS_VOLUME) or config.TTS_VOLUME)
        engine.setProperty("rate", max(80, min(rate, 320)))
        engine.setProperty("volume", max(0.0, min(volume, 1.0)))

    def speak(self, text: str, timeout: float) -> bool:
        done = threading.Event()
        outcome = {"ok": False}
        self.requests.put((text, done, outcome))
        if not done.wait(timeout=timeout):
            logger.warning("TTS timed out after %.0fs", timeout)
            self.stop()
            return False
        return bool(outcome["ok"])

    def stop(self) -> None:
        engine = self.engine
        if engine is not None:
            try:
                engine.stop()
            except Exception:
                pass


def _get_worker() -> _Speaker:
    global _worker
    with _worker_lock:
        if _worker is None:
            _worker = _Speaker()
            _worker.start()
        _worker.ready.wait(timeout=10)
        return _worker


def available() -> bool:
    worker = _get_worker()
    return worker.engine is not None and worker.error is None


def list_voices() -> list[dict[str, Any]]:
    worker = _get_worker()
    engine = worker.engine
    if engine is None:
        return []
    voices = []
    try:
        for voice in engine.getProperty("voices"):
            languages = [str(item) for item in getattr(voice, "languages", []) or []]
            voices.append(
                {
                    "id": voice.id,
                    "name": voice.name,
                    "languages": languages,
                    "indonesian": any("id" in lang.lower() or "indonesia" in lang.lower() for lang in languages)
                    or "indonesia" in voice.name.lower(),
                }
            )
    except Exception:
        return []
    return voices


def speak(text: str) -> bool:
    """Speak the text. Returns True when the agent did the speech."""
    text = (text or "").strip()
    if not text:
        return False
    if not db.get_setting("tts_enabled", True):
        return False
    worker = _get_worker()
    if worker.engine is None:
        return False

    runtime.speak_stop.clear()
    runtime.set_speaking(True)
    runtime.set_state("speaking", text[:80])
    hub.publish({"type": "speech", "status": "start"})
    budget = max(12.0, min(180.0, len(text) * 0.09 + 10))
    try:
        return worker.speak(text, timeout=budget)
    finally:
        runtime.set_speaking(False)
        hub.publish({"type": "speech", "status": "end"})
        if runtime.state == "speaking":
            runtime.set_state("idle", "")


def stop_speaking() -> None:
    runtime.speak_stop.set()
    if _worker is not None:
        _worker.stop()


def announce(text: str) -> None:
    """Speak and tell the website which engine produced the sound."""
    text = (text or "").strip()
    if not text:
        return
    spoke = speak(text)
    hub.publish({"type": "speak", "text": text, "via": "agent" if spoke else "browser"})
