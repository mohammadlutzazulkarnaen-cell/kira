"""Shared action types used by every command module."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


Handler = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass
class ActionSpec:
    name: str
    description: str
    handler: Handler
    parameters: dict[str, dict[str, Any]] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)
    permission: str | None = None
    risk: str = "low"  # low | medium | high
    confirm_prompt: str | None = None
    timeout: float | None = None

    def tool_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": self.parameters,
                    "required": self.required,
                    "additionalProperties": False,
                },
            },
        }


def ok(message: str, data: dict | None = None) -> dict[str, Any]:
    return {"ok": True, "message": message, "data": data or {}}


def fail(message: str, data: dict | None = None) -> dict[str, Any]:
    return {"ok": False, "message": message, "data": data or {}}
