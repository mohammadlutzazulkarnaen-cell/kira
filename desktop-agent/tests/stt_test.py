"""Check the Whisper pipeline with a WAV file (no microphone needed).

Creates speech with Windows SAPI, then transcribes it through the agent module.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.voice.stt import transcriber  # noqa: E402
from app.voice.wakeword import contains_wake_word  # noqa: E402

PHRASE = "Hello Kira, open notepad please"


def make_wav(path: Path, text: str) -> None:
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{path}'); "
        f"$s.Speak('{text}'); "
        "$s.Dispose();"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        check=True,
        capture_output=True,
        timeout=90,
    )


def read_wav(path: Path, target_rate: int = 16000) -> np.ndarray:
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != target_rate:
        duration = len(audio) / rate
        target_len = int(duration * target_rate)
        audio = np.interp(
            np.linspace(0, len(audio) - 1, target_len),
            np.arange(len(audio)),
            audio,
        )
    return audio.astype(np.int16)


def main() -> int:
    print("STT backend:", transcriber.backend, "| available:", transcriber.available)
    if not transcriber.available:
        print("FAIL: tidak ada backend STT")
        return 1
    path = Path(tempfile.gettempdir()) / "kira-stt-test.wav"
    make_wav(path, PHRASE)
    print("wav dibuat:", path, path.stat().st_size, "bytes")
    audio = read_wav(path)
    text = transcriber.transcribe(audio)
    print("transkrip:", repr(text))
    detected, remainder = contains_wake_word(text)
    print("wake word terdeteksi:", detected, "| sisa perintah:", repr(remainder))
    ok = bool(text) and detected
    print("PASS" if ok else "FAIL")
    path.unlink(missing_ok=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
