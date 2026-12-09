"""Command registry: collects every action module."""
from __future__ import annotations

from app.core.base import ActionSpec
from app.core.executor import all_specs, get_spec, register_specs, tool_schemas
from app.commands import apps, browser, files, input_control, system


def _all_actions() -> list[ActionSpec]:
    actions: list[ActionSpec] = []
    for module in (apps, browser, files, system, input_control):
        actions.extend(module.ACTIONS)
    return actions


def load_registry() -> None:
    if all_specs():
        return
    register_specs(_all_actions())


__all__ = ["load_registry", "all_specs", "get_spec", "tool_schemas"]
