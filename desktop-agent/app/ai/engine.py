"""KIRA brain: LLM tool calling with a rule based fallback."""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from app import config
from app.ai import fallback
from app.ai.prompts import SYSTEM_PROMPT
from app.commands import load_registry, tool_schemas
from app.core import db
from app.core.executor import run_action
from app.core.hub import hub
from app.core.state import runtime

logger = logging.getLogger("kira.ai")

MAX_HISTORY = 12


class Assistant:
    def __init__(self) -> None:
        self.history: list[dict[str, Any]] = []
        self.last_results: list[dict[str, Any]] = []

    # ------------------------------------------------------------ public
    async def handle(self, text: str, source: str = "web") -> str:
        text = (text or "").strip()
        if not text:
            return "Perintah kosong."

        hub.publish(
            {
                "type": "message",
                "message": {"role": "user", "text": text, "source": source, "at": db.now()},
            }
        )
        db.log_conversation(runtime.session_id, "user", text, {"source": source})
        runtime.set_state("processing", text)

        reply = ""
        self.last_results = []
        try:
            if config.AI_ENABLED:
                reply = await self._run_llm(text)
            else:
                reply, self.last_results = self._run_rules(text)
        except Exception as exc:  # noqa: BLE001
            logger.exception("AI engine failed")
            hub.publish({"type": "log", "level": "warn", "message": f"AI gagal: {exc}"})
            if not reply:
                reply, self.last_results = self._run_rules(text)

        if not reply:
            reply = "Perintah sudah dijalankan, tetapi saya tidak mendapat jawaban yang jelas."

        self.history.append({"role": "user", "content": text})
        self.history.append({"role": "assistant", "content": reply})
        self.history = self.history[-MAX_HISTORY:]
        db.log_conversation(runtime.session_id, "assistant", reply)

        failed = any(not item.get("ok") for item in self.last_results)
        pending = any(item.get("needs_confirmation") for item in self.last_results)
        hub.publish(
            {
                "type": "message",
                "message": {
                    "role": "assistant",
                    "text": reply,
                    "at": db.now(),
                    "results": self.last_results,
                    "ok": not failed,
                },
            }
        )
        if pending:
            runtime.set_state("idle", "Menunggu konfirmasi")
        elif self.last_results:
            runtime.set_state("success" if not failed else "error", reply[:120])
        else:
            runtime.set_state("idle", "")
        return reply

    # -------------------------------------------------------------- rules
    def _run_rules(self, text: str) -> tuple[str, list[dict[str, Any]]]:
        plan = fallback.parse(text)
        results: list[dict[str, Any]] = []
        for call in plan.get("actions", []):
            result = run_action(call["name"], call.get("params", {}), source="rules")
            results.append(result)
            if result.get("needs_confirmation"):
                break
        if plan.get("emergency_stop"):
            runtime.trigger_stop()
        reply = plan.get("reply", "")
        if results:
            reply = _compose_reply(reply, results)
        return reply, results

    # ---------------------------------------------------------------- LLM
    async def _run_llm(self, text: str) -> str:
        model = db.get_setting("ai_model") or config.AI_MODEL
        base_url = (db.get_setting("ai_base_url") or config.AI_BASE_URL).rstrip("/")
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT.format(time=time.strftime("%Y-%m-%d %H:%M"))},
            *self.history[-MAX_HISTORY:],
            {"role": "user", "content": text},
        ]
        tools = tool_schemas()
        headers = {"Authorization": f"Bearer {config.AI_API_KEY}", "Content-Type": "application/json"}

        async with httpx.AsyncClient(timeout=config.AI_TIMEOUT) as client:
            for _round in range(config.AI_MAX_ROUNDS):
                payload: dict[str, Any] = {
                    "model": model,
                    "messages": messages,
                    "temperature": 0.2,
                }
                if tools:
                    payload["tools"] = tools
                    payload["tool_choice"] = "auto"
                response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
                if response.status_code >= 400:
                    detail = response.text[:300]
                    raise RuntimeError(f"AI API {response.status_code}: {detail}")
                data = response.json()
                message = data["choices"][0]["message"]
                tool_calls = message.get("tool_calls") or []
                if not tool_calls:
                    return (message.get("content") or "").strip()

                messages.append(
                    {
                        "role": "assistant",
                        "content": message.get("content") or "",
                        "tool_calls": tool_calls,
                    }
                )
                confirmation_needed = False
                for call in tool_calls:
                    fn = call.get("function", {})
                    name = fn.get("name", "")
                    raw_args = fn.get("arguments") or "{}"
                    try:
                        params = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                    except json.JSONDecodeError:
                        params = {}
                    result = run_action(name, params, source="ai")
                    self.last_results.append(result)
                    if result.get("needs_confirmation"):
                        confirmation_needed = True
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.get("id", ""),
                            "content": json.dumps(
                                {
                                    "ok": result.get("ok"),
                                    "message": result.get("message"),
                                    "data": result.get("data", {}),
                                    "needs_confirmation": result.get("needs_confirmation", False),
                                },
                                default=str,
                            ),
                        }
                    )
                if confirmation_needed:
                    return _compose_reply("", self.last_results[-1:])

            # Ran out of rounds; ask for a final answer without tools.
            payload = {"model": model, "messages": messages, "temperature": 0.2}
            response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
            if response.status_code >= 400:
                raise RuntimeError(f"AI API {response.status_code}")
            message = response.json()["choices"][0]["message"]
            return (message.get("content") or "").strip()


def _compose_reply(prefix: str, results: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    if prefix:
        lines.append(prefix.rstrip(". "))
    for result in results:
        text = str(result.get("message", "")).strip()
        if not text:
            continue
        if result.get("needs_confirmation"):
            prompt = result.get("prompt", "Lanjutkan tindakan ini?")
            text = f"{text} {prompt}"
        if text and text not in lines:
            lines.append(text)
    return " ".join(lines).strip() or "Perintah selesai diproses."


assistant = Assistant()


def init_engine() -> None:
    load_registry()
