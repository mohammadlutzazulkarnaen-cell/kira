"""KIRA Desktop Agent configuration.

All secrets come from environment variables or local runtime files.
No API key or password is stored in the SQLite database.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - dotenv is optional at import time
    def load_dotenv(*_args, **_kwargs):
        return False

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = "KIRA"
APP_TITLE = "KIRA - Your Personal AI Desktop Assistant"
VERSION = "1.0.0"

HOST = os.getenv("KIRA_HOST", "127.0.0.1")
PORT = int(os.getenv("KIRA_PORT", "8756"))

DATA_DIR = Path(os.getenv("KIRA_DATA_DIR", str(BASE_DIR / "data"))).expanduser()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "kira.db"
TOKEN_FILE = DATA_DIR / "auth_token.txt"
LOG_DIR = DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

SCREENSHOT_DIR = Path(
    os.getenv("KIRA_SCREENSHOT_DIR", str(Path.home() / "Pictures" / "KIRA Screenshots"))
).expanduser()

AGENT_LOG = LOG_DIR / "agent.log"

# ---------------------------------------------------------------- security
def _load_token() -> str:
    env_token = os.getenv("KIRA_AUTH_TOKEN", "").strip()
    if env_token:
        return env_token
    if TOKEN_FILE.exists():
        token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(32)
    TOKEN_FILE.write_text(token, encoding="utf-8")
    try:
        os.chmod(TOKEN_FILE, 0o600)
    except Exception:
        pass
    return token


AUTH_TOKEN = _load_token()

DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:8756",
    "http://127.0.0.1:8756",
]
_extra_origins = [
    item.strip()
    for item in os.getenv("KIRA_ALLOWED_ORIGINS", "").split(",")
    if item.strip()
]
ALLOWED_ORIGINS = DEFAULT_ORIGINS + _extra_origins

# Directories the agent may touch. Nothing outside these roots is allowed.
DEFAULT_ALLOWED_DIRS = [
    Path.home() / "Desktop",
    Path.home() / "Documents",
    Path.home() / "Downloads",
    Path.home() / "Pictures",
    Path.home() / "Music",
    Path.home() / "Videos",
    Path.home() / "OneDrive",
    SCREENSHOT_DIR,
]
_extra_dirs = [
    Path(item.strip()).expanduser()
    for item in os.getenv("KIRA_ALLOWED_DIRS", "").split(",")
    if item.strip()
]


def allowed_dirs() -> list[Path]:
    roots: list[Path] = []
    for candidate in DEFAULT_ALLOWED_DIRS + _extra_dirs:
        try:
            resolved = candidate.resolve()
        except Exception:
            continue
        if resolved.exists() and resolved not in roots:
            roots.append(resolved)
    return roots


ACTION_TIMEOUT_SECONDS = float(os.getenv("KIRA_ACTION_TIMEOUT", "20"))
CONFIRM_TTL_SECONDS = float(os.getenv("KIRA_CONFIRM_TTL", "180"))

# ---------------------------------------------------------------- AI engine
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT", "45"))
AI_MAX_ROUNDS = int(os.getenv("AI_MAX_ROUNDS", "4"))
AI_ENABLED = bool(AI_API_KEY)

# ---------------------------------------------------------------- voice
WAKE_WORD = os.getenv("KIRA_WAKE_WORD", "hello kira").strip().lower()
WAKE_VARIANTS = [
    item.strip().lower()
    for item in os.getenv("KIRA_WAKE_VARIANTS", "hello kira,hai kira,halo kira,hey kira,kira").split(",")
    if item.strip()
]
WAKE_MODEL_PATH = os.getenv("KIRA_WAKE_MODEL", "").strip()
WHISPER_MODEL = os.getenv("KIRA_WHISPER_MODEL", "small").strip()
WHISPER_DEVICE = os.getenv("KIRA_WHISPER_DEVICE", "cpu").strip()
WHISPER_COMPUTE = os.getenv("KIRA_WHISPER_COMPUTE", "int8").strip()
STT_LANGUAGE = os.getenv("KIRA_STT_LANGUAGE", "").strip()  # empty = auto detect
TTS_RATE = int(os.getenv("KIRA_TTS_RATE", "175"))
TTS_VOLUME = float(os.getenv("KIRA_TTS_VOLUME", "1.0"))
TTS_VOICE_HINT = os.getenv("KIRA_TTS_VOICE", "").strip()
AUDIO_SAMPLE_RATE = 16000

STARTUP_VBS_NAME = "KIRA-Agent.vbs"
