"""KIRA Desktop Agent: FastAPI + WebSocket server on localhost."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import config
from app.ai.engine import assistant, init_engine
from app.commands import all_specs
from app.core import db
from app.core.executor import confirm_action, deny_action, get_spec, run_action
from app.core.hub import hub
from app.core.security import origin_ok, token_ok
from app.core.state import runtime
from app.voice import audio as audio_capture
from app.voice import listener as listener_module
from app.voice import stt, tts
from app.windows import startup as startup_helper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(config.AGENT_LOG, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("kira")

app = FastAPI(title=config.APP_TITLE, version=config.VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Kira-Token"],
)

BUSY_LOCK = asyncio.Lock()

# Routes that help the user find the token before a valid token exists.
# They still need an allowed browser Origin (see require_local_browser).
TOKEN_HELPER_PATHS = {"/api/token", "/api/token/open"}


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api") and path != "/api/health":
        if not origin_ok(request.headers.get("origin")):
            return JSONResponse({"detail": "Origin tidak diizinkan."}, status_code=403)
        if path not in TOKEN_HELPER_PATHS:
            token = request.headers.get("x-kira-token") or request.query_params.get("token")
            if not token_ok(token):
                return JSONResponse({"detail": "Token tidak valid."}, status_code=401)
    return await call_next(request)


@app.on_event("startup")
async def on_startup() -> None:
    db.init_db()
    init_engine()
    hub.bind(asyncio.get_running_loop())
    startup_active = startup_helper.is_enabled()
    if db.get_setting("startup_enabled", False) != startup_active:
        db.set_setting("startup_enabled", startup_active)
    listener_module.start_listener(asyncio.get_running_loop())
    logger.info("KIRA agent ready on http://%s:%s", config.HOST, config.PORT)
    logger.info("Auth token file: %s", config.TOKEN_FILE)
    if not config.AI_ENABLED:
        logger.warning("AI_API_KEY belum diset. KIRA memakai intent parser lokal.")


# ----------------------------------------------------------------- helpers
def require_token(x_kira_token: str | None = Header(default=None)) -> None:
    if not token_ok(x_kira_token):
        raise HTTPException(status_code=401, detail="Token tidak valid.")


def require_local_browser(request: Request) -> None:
    """Allow only pages from the local frontend origins (not plain clients)."""
    origin = request.headers.get("origin")
    if not origin or not origin_ok(origin):
        raise HTTPException(
            status_code=401,
            detail="Buka halaman ini dari http://127.0.0.1:8756 untuk membaca token.",
        )


def voice_status() -> dict[str, Any]:
    status = {
        "mic_available": audio_capture.available(),
        "stt_available": stt.transcriber.available,
        "stt_backend": stt.transcriber.backend,
        "tts_available": tts.available(),
    }
    if listener_module.listener is not None:
        status.update(listener_module.listener.status())
    return status


async def process_command(text: str, source: str = "web") -> None:
    async with BUSY_LOCK:
        try:
            reply = await assistant.handle(text, source)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Command failed")
            hub.publish({"type": "log", "level": "error", "message": f"Gagal memproses: {exc}"})
            runtime.set_state("error", str(exc))
            return
    if reply and db.get_setting("tts_enabled", True):
        await asyncio.to_thread(tts.announce, reply)
    elif reply:
        hub.publish({"type": "speak", "text": reply, "via": "browser"})


# ------------------------------------------------------------------- models
class SettingsPayload(BaseModel):
    settings: dict[str, Any] | None = None
    permissions: dict[str, bool] | None = None


class AppPayload(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    target: str = Field(default="", max_length=500)
    args: str = Field(default="", max_length=500)
    trusted: bool = True


class TextPayload(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    source: str = "web"


class StartupPayload(BaseModel):
    enabled: bool


class SpeakPayload(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


ALLOWED_SETTING_KEYS = set(db.DEFAULT_SETTINGS) | {"confirm_risky"}
READ_ONLY_SETTINGS = {"startup_enabled"}


# ------------------------------------------------------------------- routes
@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "app": config.APP_NAME, "version": config.VERSION}


@app.get("/api/token", dependencies=[Depends(require_local_browser)])
async def token_info() -> dict[str, Any]:
    return {"token": config.AUTH_TOKEN, "file": str(config.TOKEN_FILE)}


@app.post("/api/token/open", dependencies=[Depends(require_local_browser)])
async def token_open() -> dict[str, Any]:
    try:
        subprocess.Popen(["explorer", f"/select,{config.TOKEN_FILE}"])
        return {"ok": True, "message": f"Explorer dibuka di {config.TOKEN_FILE}"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("explorer gagal: %s", exc)
    try:
        os.startfile(str(config.TOKEN_FILE))  # type: ignore[attr-defined]
        return {"ok": True, "message": f"File token dibuka: {config.TOKEN_FILE}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"Gagal membuka file token: {exc}"}


@app.get("/api/status", dependencies=[Depends(require_token)])
async def status() -> dict[str, Any]:
    return {
        "app": config.APP_NAME,
        "version": config.VERSION,
        "state": runtime.state,
        "detail": runtime.state_detail,
        "uptime_seconds": int(time.time() - runtime.started_at),
        "ai_enabled": config.AI_ENABLED,
        "ai_model": db.get_setting("ai_model") or config.AI_MODEL,
        "voice": voice_status(),
        "clients": hub.client_count,
        "stop_active": runtime.stop_event.is_set(),
        "pending_confirmations": len(runtime.pending),
        "actions": [
            {"name": spec.name, "description": spec.description, "risk": spec.risk}
            for spec in all_specs()
        ],
    }


@app.get("/api/settings", dependencies=[Depends(require_token)])
async def get_settings() -> dict[str, Any]:
    return {"settings": db.all_settings(), "permissions": db.get_permissions()}


@app.put("/api/settings", dependencies=[Depends(require_token)])
async def update_settings(payload: SettingsPayload) -> dict[str, Any]:
    if payload.settings:
        for key, value in payload.settings.items():
            if key not in ALLOWED_SETTING_KEYS or key in READ_ONLY_SETTINGS:
                raise HTTPException(status_code=400, detail=f"Pengaturan tidak dikenal: {key}")
            db.set_setting(key, value)
    if payload.permissions:
        for key, value in payload.permissions.items():
            if key not in db.DEFAULT_PERMISSIONS:
                raise HTTPException(status_code=400, detail=f"Izin tidak dikenal: {key}")
            db.set_permission(key, bool(value))
    hub.publish({"type": "settings", "settings": db.all_settings(), "permissions": db.get_permissions()})
    return {"ok": True, "settings": db.all_settings(), "permissions": db.get_permissions()}


@app.get("/api/apps", dependencies=[Depends(require_token)])
async def get_apps() -> dict[str, Any]:
    return {"apps": db.list_apps()}


@app.post("/api/apps", dependencies=[Depends(require_token)])
async def save_app(payload: AppPayload) -> dict[str, Any]:
    db.upsert_app(payload.name.strip(), payload.target.strip(), payload.args.strip(), payload.trusted)
    return {"ok": True, "apps": db.list_apps()}


@app.delete("/api/apps/{name}", dependencies=[Depends(require_token)])
async def remove_app(name: str) -> dict[str, Any]:
    db.delete_app(name)
    return {"ok": True, "apps": db.list_apps()}


@app.get("/api/history", dependencies=[Depends(require_token)])
async def history(limit: int = 50) -> dict[str, Any]:
    return {
        "commands": db.recent_commands(max(1, min(limit, 200))),
        "conversation": db.recent_conversation(runtime.session_id, 30),
    }


@app.get("/api/voices", dependencies=[Depends(require_token)])
async def voices() -> dict[str, Any]:
    return {"voices": tts.list_voices(), "tts_available": tts.available()}


@app.get("/api/microphones", dependencies=[Depends(require_token)])
async def microphones() -> dict[str, Any]:
    return {"devices": audio_capture.list_devices(), "available": audio_capture.available()}


@app.post("/api/command", dependencies=[Depends(require_token)])
async def text_command(payload: TextPayload) -> dict[str, Any]:
    asyncio.create_task(process_command(payload.text, payload.source))
    return {"ok": True, "queued": True}


@app.post("/api/confirm/{token}", dependencies=[Depends(require_token)])
async def confirm(token: str) -> dict[str, Any]:
    result = await asyncio.to_thread(confirm_action, token)
    if result.get("message"):
        await asyncio.to_thread(tts.announce, result["message"])
    return result


@app.post("/api/deny/{token}", dependencies=[Depends(require_token)])
async def deny(token: str) -> dict[str, Any]:
    result = await asyncio.to_thread(deny_action, token)
    return result


@app.post("/api/stop", dependencies=[Depends(require_token)])
async def emergency_stop() -> dict[str, Any]:
    runtime.trigger_stop()
    tts.stop_speaking()
    return {"ok": True, "message": "Emergency stop aktif."}


@app.post("/api/resume", dependencies=[Depends(require_token)])
async def resume() -> dict[str, Any]:
    runtime.clear_stop()
    runtime.set_state("idle", "")
    return {"ok": True, "message": "Agent aktif kembali."}


@app.post("/api/speech/stop", dependencies=[Depends(require_token)])
async def stop_speech() -> dict[str, Any]:
    tts.stop_speaking()
    runtime.set_state("idle", "")
    return {"ok": True}


@app.post("/api/listen", dependencies=[Depends(require_token)])
async def listen_now() -> dict[str, Any]:
    if listener_module.listener is None:
        return {"ok": False, "message": "Voice listener tidak berjalan."}
    started = listener_module.listener.request_listen()
    if not started:
        return {"ok": False, "message": "Mikrofon atau speech recognition tidak tersedia."}
    return {"ok": True, "message": "Mendengarkan perintah."}


@app.post("/api/speak", dependencies=[Depends(require_token)])
async def speak_text(payload: SpeakPayload) -> dict[str, Any]:
    spoken = await asyncio.to_thread(tts.speak, payload.text)
    if not spoken:
        hub.publish({"type": "speak", "text": payload.text, "via": "browser"})
    return {"ok": True, "spoken": spoken}


@app.post("/api/startup", dependencies=[Depends(require_token)])
async def startup_setting(payload: StartupPayload) -> dict[str, Any]:
    result = startup_helper.set_enabled(payload.enabled)
    if result.get("ok"):
        db.set_setting("startup_enabled", payload.enabled)
    return result


@app.get("/api/commands", dependencies=[Depends(require_token)])
async def command_registry() -> dict[str, Any]:
    return {
        "actions": [
            {
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.parameters,
                "required": spec.required,
                "risk": spec.risk,
                "permission": spec.permission,
            }
            for spec in all_specs()
        ]
    }


# ---------------------------------------------------------------- websocket
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token")
    origin = websocket.headers.get("origin")
    if not token_ok(token) or not origin_ok(origin):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    await hub.register(websocket)
    await websocket.send_text(
        json.dumps(
            {
                "type": "hello",
                "app": config.APP_NAME,
                "version": config.VERSION,
                "state": runtime.state,
                "settings": db.all_settings(),
                "permissions": db.get_permissions(),
                "voice": voice_status(),
                "ai_enabled": config.AI_ENABLED,
                "stop_active": runtime.stop_event.is_set(),
                "history": db.recent_commands(40),
                "conversation": db.recent_conversation(runtime.session_id, 30),
            },
            default=str,
        )
    )
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                continue
            kind = message.get("type")
            if kind == "command":
                text = str(message.get("text", "")).strip()
                if text:
                    asyncio.create_task(process_command(text, "web"))
            elif kind == "action":
                name = str(message.get("action", ""))
                params = message.get("params") or {}
                approved = bool(message.get("approved", False))
                if get_spec(name) is None:
                    await websocket.send_text(
                        json.dumps({"type": "log", "level": "error", "message": f"Aksi tidak dikenal: {name}"})
                    )
                    continue
                result = await asyncio.to_thread(
                    run_action, name, params, source="web", approved=approved
                )
                await websocket.send_text(json.dumps({"type": "action_result", "result": result}, default=str))
            elif kind == "stop":
                runtime.trigger_stop()
                tts.stop_speaking()
            elif kind == "resume":
                runtime.clear_stop()
                runtime.set_state("idle", "")
            elif kind == "stop_speech":
                tts.stop_speaking()
                runtime.set_state("idle", "")
            elif kind == "ping":
                await websocket.send_text(json.dumps({"type": "pong", "t": time.time()}))
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # noqa: BLE001
        logger.warning("WebSocket error: %s", exc)
    finally:
        await hub.unregister(websocket)


# ------------------------------------------------------------ static website
DIST_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=str(DIST_DIR), html=True), name="frontend")
