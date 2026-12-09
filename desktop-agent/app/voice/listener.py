"""Independent voice loop. Runs in its own thread, outside the browser."""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from typing import Any

from app import config
from app.ai.engine import assistant
from app.core import db
from app.core.hub import hub
from app.core.state import runtime
from app.voice import audio as audio_capture
from app.voice import stt, tts
from app.voice.wakeword import contains_wake_word

logger = logging.getLogger("kira.voice")


class VoiceListener(threading.Thread):
    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        super().__init__(name="kira-voice", daemon=True)
        self.loop = loop
        self._stop = threading.Event()
        self._manual = threading.Event()
        self._running = False
        self._last_text = ""
        self._last_error: str | None = None
        self._wake_hits = 0

    # ------------------------------------------------------------- control
    def stop(self) -> None:
        self._stop.set()

    def request_listen(self) -> bool:
        if not audio_capture.available() or not stt.transcriber.available:
            return False
        self._manual.set()
        return True

    def status(self) -> dict[str, Any]:
        return {
            "running": self._running,
            "mic_available": audio_capture.available(),
            "mic_error": audio_capture.import_error(),
            "stt_available": stt.transcriber.available,
            "stt_backend": stt.transcriber.backend,
            "tts_available": tts.available(),
            "wake_word": config.WAKE_WORD,
            "wake_enabled": bool(db.get_setting("wake_word_enabled", True)),
            "always_listening": bool(db.get_setting("always_listening", True)),
            "last_text": self._last_text,
            "last_error": self._last_error,
            "wake_hits": self._wake_hits,
        }

    # ---------------------------------------------------------------- loop
    def run(self) -> None:  # noqa: C901
        self._running = True
        if not audio_capture.available():
            self._last_error = f"Mikrofon tidak tersedia: {audio_capture.import_error()}"
            hub.publish({"type": "log", "level": "error", "message": self._last_error})
        elif not stt.transcriber.available:
            self._last_error = f"Speech recognition tidak tersedia: {stt.transcriber.error}"
            hub.publish({"type": "log", "level": "error", "message": self._last_error})

        while not self._stop.is_set():
            if not audio_capture.available() or not stt.transcriber.available:
                self._stop.wait(2.0)
                continue
            wake_enabled = bool(db.get_setting("wake_word_enabled", True))
            always = bool(db.get_setting("always_listening", True))
            manual = self._manual.is_set()
            if not manual and (not wake_enabled or not always):
                self._stop.wait(0.4)
                continue
            if runtime.is_speaking:
                self._stop.wait(0.2)
                continue

            try:
                self._capture_cycle(manual)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Voice cycle failed")
                self._last_error = str(exc)
                hub.publish({"type": "log", "level": "error", "message": f"Voice error: {exc}"})
                runtime.set_state("error", self._last_error or "")
                self._stop.wait(1.0)
        self._running = False

    # ------------------------------------------------------------- capture
    def _threshold(self) -> float:
        sensitivity = float(db.get_setting("wake_sensitivity", 0.5) or 0.5)
        # sensitivity 0 -> 24, sensitivity 1 -> 4
        return max(4.0, 24.0 - (sensitivity * 20.0))

    def _capture_cycle(self, manual: bool) -> None:
        if manual:
            self._manual.clear()
            runtime.set_state("listening", "Menunggu perintah")
            hub.publish({"type": "log", "level": "info", "message": "Mikrofon aktif, silakan bicara."})

        audio = audio_capture.capture_utterance(threshold=self._threshold(), stop_event=self._stop)
        if audio is None:
            if manual:
                self._say("Saya tidak mendengar suara. Coba lagi ya.")
            return

        text = stt.transcriber.transcribe(audio)
        if not text:
            if manual:
                self._say("Maaf, suara tidak dikenali. Tolong ulangi perintahnya.")
            return

        self._last_text = text
        hub.publish({"type": "transcript", "text": text, "final": True, "source": "voice"})

        wake_detected, remainder = contains_wake_word(text)
        if wake_detected:
            self._wake_hits += 1

        if not wake_detected and not manual:
            runtime.set_state("idle", "")
            return

        command = remainder if wake_detected else text.strip()
        if not command:
            self._wake_conversation()
            return
        self._execute(command)

    def _wake_conversation(self) -> None:
        runtime.set_state("listening", "Wake word terdeteksi")
        self._say("Ya, saya di sini. Ada yang bisa saya bantu?")
        audio = audio_capture.capture_utterance(
            threshold=self._threshold(), max_seconds=12.0, stop_event=self._stop
        )
        if audio is None:
            runtime.set_state("idle", "")
            return
        text = stt.transcriber.transcribe(audio)
        if not text:
            self._say("Maaf, saya tidak mendengar perintah. Silakan ulangi.")
            runtime.set_state("idle", "")
            return
        self._last_text = text
        hub.publish({"type": "transcript", "text": text, "final": True, "source": "voice"})
        _wake, remainder = contains_wake_word(text)
        self._execute(remainder or text)

    def _execute(self, command: str) -> None:
        if not command.strip():
            runtime.set_state("idle", "")
            return
        try:
            future = asyncio.run_coroutine_threadsafe(assistant.handle(command, "voice"), self.loop)
            reply = future.result(timeout=180)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Voice command failed")
            reply = "Maaf, terjadi kesalahan saat memproses perintah."
            hub.publish({"type": "log", "level": "error", "message": str(exc)})
        if reply:
            self._say(reply)

    def _say(self, text: str) -> None:
        try:
            tts.announce(text)
        except Exception:
            logger.exception("TTS announce failed")
        runtime.set_state("idle", "")


listener: VoiceListener | None = None


def start_listener(loop: asyncio.AbstractEventLoop) -> VoiceListener:
    global listener
    listener = VoiceListener(loop)
    listener.start()
    return listener
