"""Microphone capture. Optional dependencies are imported lazily."""
from __future__ import annotations

import queue
import time
from typing import Any

from app import config

_sd = None
_np = None
_import_error: str | None = None


def _load():
    global _sd, _np, _import_error
    if _sd is not None and _np is not None:
        return True
    try:
        import numpy as np  # type: ignore
        import sounddevice as sd  # type: ignore

        _sd, _np = sd, np
        return True
    except Exception as exc:  # noqa: BLE001
        _import_error = str(exc)
        return False


def available() -> bool:
    return _load()


def import_error() -> str | None:
    if _load():
        return None
    return _import_error


def list_devices() -> list[dict[str, Any]]:
    if not _load():
        return []
    devices = []
    try:
        for index, device in enumerate(_sd.query_devices()):
            if device.get("max_input_channels", 0) > 0:
                devices.append(
                    {
                        "id": index,
                        "name": device.get("name", f"Input {index}"),
                        "channels": device.get("max_input_channels", 1),
                        "default": index == _sd.default.device[0],
                    }
                )
    except Exception:
        return []
    return devices


def device_index(selected: str | int | None) -> int | None:
    if selected in (None, "", "default"):
        return None
    try:
        return int(selected)
    except (TypeError, ValueError):
        return None


def rms(block) -> float:
    _load()
    if _np is None or block is None or len(block) == 0:
        return 0.0
    samples = block.astype("float32")
    return float((_np.sqrt(_np.mean(_np.square(samples))) / 32768.0) * 1000.0)


def capture_utterance(
    *,
    threshold: float = 12.0,
    silence_seconds: float = 1.1,
    max_seconds: float = 12.0,
    pre_roll_seconds: float = 0.4,
    stop_event=None,
) -> Any | None:
    """Record one utterance. Returns a numpy int16 mono array or None."""
    if not _load():
        return None
    samplerate = config.AUDIO_SAMPLE_RATE
    blocksize = int(samplerate * 0.1)
    device = device_index(_device_setting())
    frames: list[Any] = []
    pre_roll: list[Any] = []
    started = False
    silence_started: float | None = None
    start_time = time.time()
    audio_queue: queue.Queue = queue.Queue()

    def callback(indata, _frames, _time_info, status):  # noqa: ANN001
        audio_queue.put(indata.copy())

    try:
        with _sd.InputStream(
            samplerate=samplerate,
            blocksize=blocksize,
            channels=1,
            dtype="int16",
            device=device,
            callback=callback,
        ):
            while True:
                if stop_event is not None and stop_event.is_set():
                    return None
                try:
                    block = audio_queue.get(timeout=0.5)
                except queue.Empty:
                    if started and time.time() - start_time > max_seconds:
                        break
                    continue
                level = rms(block)
                if not started:
                    pre_roll.append(block)
                    if len(pre_roll) > int(pre_roll_seconds / 0.1):
                        pre_roll.pop(0)
                    if level >= threshold:
                        started = True
                        start_time = time.time()
                        frames.extend(pre_roll)
                        pre_roll = []
                    elif time.time() - start_time > 30:
                        return None
                else:
                    frames.append(block)
                    if level < threshold * 0.6:
                        silence_started = silence_started or time.time()
                        if time.time() - silence_started > silence_seconds:
                            break
                    else:
                        silence_started = None
                    if time.time() - start_time > max_seconds:
                        break
    except Exception:
        return None

    if not frames:
        return None
    return _np.concatenate(frames, axis=0).flatten()


def _device_setting() -> str:
    from app.core import db

    return str(db.get_setting("microphone_device", "default"))
