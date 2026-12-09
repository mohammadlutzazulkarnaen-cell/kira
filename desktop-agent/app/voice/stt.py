"""Speech to text with Whisper. Backend is chosen at runtime."""
from __future__ import annotations

import logging
import tempfile
import wave
from typing import Any

from app import config
from app.core import db

logger = logging.getLogger("kira.stt")


class Transcriber:
    def __init__(self) -> None:
        self._backend: str | None = None
        self._model: Any | None = None
        self._error: str | None = None
        self._checked = False

    # ------------------------------------------------------------- setup
    def _detect(self) -> None:
        if self._checked:
            return
        self._checked = True
        try:
            from faster_whisper import WhisperModel  # type: ignore  # noqa: F401

            self._backend = "faster-whisper"
            return
        except Exception:
            pass
        try:
            import whisper  # type: ignore  # noqa: F401

            self._backend = "whisper"
            return
        except Exception:
            pass
        try:
            import speech_recognition  # type: ignore  # noqa: F401

            self._backend = "speech_recognition"
            return
        except Exception:
            self._error = (
                "Whisper belum terpasang. Jalankan: "
                "pip install faster-whisper sounddevice numpy"
            )
            self._backend = None

    @property
    def available(self) -> bool:
        self._detect()
        return self._backend is not None

    @property
    def backend(self) -> str:
        self._detect()
        return self._backend or "unavailable"

    @property
    def error(self) -> str | None:
        self._detect()
        return None if self._backend else self._error

    # ------------------------------------------------------------ model
    def _load_model(self):
        if self._model is not None:
            return self._model
        if self._backend == "faster-whisper":
            from faster_whisper import WhisperModel  # type: ignore

            self._model = WhisperModel(
                config.WHISPER_MODEL,
                device=config.WHISPER_DEVICE,
                compute_type=config.WHISPER_COMPUTE,
            )
        elif self._backend == "whisper":
            import whisper  # type: ignore

            self._model = whisper.load_model(config.WHISPER_MODEL)
        return self._model

    # -------------------------------------------------------- transcribe
    def transcribe(self, audio: Any, sample_rate: int | None = None) -> str:
        if audio is None or not self.available:
            return ""
        sample_rate = sample_rate or config.AUDIO_SAMPLE_RATE
        language = self._language()
        try:
            if self._backend == "faster-whisper":
                return self._transcribe_faster(audio, language)
            if self._backend == "whisper":
                return self._transcribe_openai_whisper(audio, language)
            if self._backend == "speech_recognition":
                return self._transcribe_sr(audio, sample_rate, language)
        except Exception as exc:  # noqa: BLE001
            logger.warning("STT failed: %s", exc)
            return ""
        return ""

    def _language(self) -> str | None:
        if config.STT_LANGUAGE:
            return config.STT_LANGUAGE.split("-")[0]
        setting = str(db.get_setting("language", "id-ID"))
        if setting.startswith("id"):
            return "id"
        if setting.startswith("en"):
            return "en"
        return None

    def _transcribe_faster(self, audio: Any, language: str | None) -> str:
        import numpy as np  # type: ignore

        model = self._load_model()
        samples = audio.astype("float32") / 32768.0
        if len(samples) < 1600:
            return ""
        segments, _info = model.transcribe(
            samples,
            language=language,
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        np.asarray(samples)  # keep numpy referenced for clarity
        return text

    def _transcribe_openai_whisper(self, audio: Any, language: str | None) -> str:
        import numpy as np  # type: ignore

        model = self._load_model()
        samples = audio.astype("float32") / 32768.0
        if len(samples) < 1600:
            return ""
        result = model.transcribe(samples, language=language, fp16=False)
        return str(result.get("text", "")).strip()

    def _transcribe_sr(self, audio: Any, sample_rate: int, language: str | None) -> str:
        import numpy as np  # type: ignore
        import speech_recognition as sr  # type: ignore

        recognizer = sr.Recognizer()
        data = audio.astype("int16").tobytes()
        source = sr.AudioData(data, sample_rate, 2)
        lang = "id-ID" if language == "id" else ("en-US" if language == "en" else "id-ID")
        try:
            return recognizer.recognize_google(source, language=lang)
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as exc:
            logger.warning("Google STT request failed: %s", exc)
            return ""


def save_wav(audio: Any, sample_rate: int = config.AUDIO_SAMPLE_RATE) -> str:
    import numpy as np  # type: ignore

    path = tempfile.mktemp(suffix=".wav")
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(np.asarray(audio, dtype="int16").tobytes())
    return path


transcriber = Transcriber()
