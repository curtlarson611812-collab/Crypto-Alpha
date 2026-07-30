"""Autonomous executor skeleton (BUG-070 restore).

Future pure-Python + xAI API closed-loop path per
AUTONOMOUS_EXECUTION_ARCHITECTURE.md. Not the live dispatch path —
mt-dispatch + run_loop.run_agent remain SSOT for production heartbeats.

This module must remain importable with a non-empty body so
check_module_imports (BUG-070) does not flag DEGRADED.
"""
from __future__ import annotations

from typing import Any, Optional


def is_live_dispatch_path() -> bool:
    """Return False — live path is mt-dispatch → run_loop, not this skeleton."""
    return False


def describe() -> dict:
    """Capability descriptor for health / planner introspection."""
    return {
        "module": "organizer.autonomous_executor",
        "status": "skeleton",
        "live_dispatch": False,
        "ssot": "organizer.run_loop.run_agent + mt-dispatch",
        "bug070_restored": True,
    }


def run_once(agent: Optional[str] = None, **kwargs: Any) -> dict:
    """Placeholder entrypoint — refuses to run; points operators at run_loop."""
    return {
        "ok": False,
        "error": "skeleton_only",
        "hint": (
            "Use: MT_SRC=... MT_STATE=... PYTHONPATH=... "
            "python3 -m organizer.run_loop --mode run-agent --agent <name>"
        ),
        "agent": agent,
        "kwargs_keys": sorted(kwargs.keys()),
    }


__all__ = ["is_live_dispatch_path", "describe", "run_once"]
