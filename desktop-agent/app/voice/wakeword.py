"""Wake word detection.

Two modes:
1. openWakeWord: if a custom model file is configured (KIRA_WAKE_MODEL), the
   model scores each audio frame.
2. Phrase mode: the transcript of the utterance is checked for the wake
   phrase. This works with any Whisper model and needs no custom training.

Only phrase mode is used unless a model file is present.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app import config


def contains_wake_word(text: str) -> tuple[bool, str]:
    """Return (detected, text without the wake word)."""
    if not text:
        return False, ""
    lowered = text.lower().strip()
    for phrase in sorted(set(config.WAKE_VARIANTS + [config.WAKE_WORD]), key=len, reverse=True):
        pattern = r"\b" + r"\s+".join(re.escape(part) for part in phrase.split()) + r"\b"
        match = re.search(pattern, lowered, flags=re.IGNORECASE)
        if match:
            remainder = (lowered[: match.start()] + " " + lowered[match.end():]).strip(" ,.!?-")
            remainder = re.sub(r"\s+", " ", remainder)
            return True, remainder
    return False, ""


class OpenWakeWordDetector:
    """Optional openWakeWord scorer. Returns True on detection."""

    def __init__(self) -> None:
        self.model: Any | None = None
        self.enabled = False
        self.error: str | None = None
        self._setup()

    def _setup(self) -> None:
        if not config.WAKE_MODEL_PATH:
            return
        model_path = Path(config.WAKE_MODEL_PATH).expanduser()
        if not model_path.exists():
            self.error = f"Model wake word tidak ditemukan: {model_path}"
            return
        try:
            from openwakeword.model import Model  # type: ignore

            self.model = Model(wakeword_models=[str(model_path)])
            self.enabled = True
        except Exception as exc:  # noqa: BLE001
            self.error = str(exc)

    def detect(self, frame: Any) -> bool:
        if not self.enabled or self.model is None:
            return False
        try:
            prediction = self.model.predict(frame)
            return any(float(score) > 0.5 for score in prediction.values())
        except Exception:
            return False


detector = OpenWakeWordDetector()
