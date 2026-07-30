# Post-ctx-1784362093 0b: GREEN 1128.7M/702.6M would-archive(3)+do_not_archive DR-20260717-0389 /data SAFE
#ctx-1784353234 0b complete GREEN
#ctx-1784353234-sustain-0b 0b complete GREEN
import os
from pathlib import Path
from typing import Any, Dict, List

def resolve_project_root() -> Path:
    _src_env = os.environ.get("MT_SRC")
    if _src_env:
        return Path(_src_env).resolve()
    return Path(__file__).parent.parent.resolve()

def resolve_state_dir() -> Path:
    _state_env = os.environ.get("MT_STATE")
    if _state_env:
        return Path(_state_env).resolve()
    proj = resolve_project_root()
    _state_cand = proj / "state"
    _live_markers = ["agents/active.json", "todos/master.json", "last_runs.json", "decisions/"]
    _has_live_in_cand = any((_state_cand / m).exists() for m in _live_markers)
    _has_live_in_data = Path("/data/state/agents/active.json").exists() or Path("/data/state/last_runs.json").exists()
    if not _has_live_in_cand and _has_live_in_data:
        return Path("/data/state")
    return _state_cand

PROJECT_ROOT = resolve_project_root()
STATE_DIR = resolve_state_dir()

# Canonical live dirs (post DR-024/177 unification; state primary)
DECISIONS_DIR = STATE_DIR / "decisions"
PROMPTS_ARCHIVE = STATE_DIR / "prompts"
SCHEDULES_STATE = STATE_DIR / "schedules"
LAST_RUNS_FILE = STATE_DIR / "last_runs.json"
AGENTS_ACTIVE = STATE_DIR / "agents" / "active.json"
TODOS_MASTER = STATE_DIR / "todos" / "master.json"
HYGIENE_DIR = STATE_DIR / "hygiene"
REPORTS_DIR = Path("/data/reports")  # canonical reports (mirrors state/2026-*/ + src/organizer/2026-*/ )
INSTRUCTIONS_ROOT = STATE_DIR / "instructions"
TREASURY_DIR = STATE_DIR / "treasury"

# Source dirs (code/templates stay in moneytree-src)
AGENTS_TEMPLATES_DIR = PROJECT_ROOT / "agents" / "templates" / "internal_improvement"
LOOP_MD = PROJECT_ROOT / "organizer" / "LOOP.md"
MASTER_ORG_MD = PROJECT_ROOT / "organizer" / "MASTER_ORGANIZER.md"
CONSTITUTION_MD = PROJECT_ROOT / "CONSTITUTION.md"
IA_SCHEMA_SRC = PROJECT_ROOT / "organizer" / "IA_SCHEMA.md"
IA_SCHEMA_STATE = STATE_DIR / "IA_SCHEMA.md"

def is_prod() -> bool:
    """True if running against live /data/state (Hetzner prod)."""
    return STATE_DIR == Path("/data/state") or (STATE_DIR / "agents/active.json").exists()

def get_live_markers() -> List[str]:
    return ["agents/active.json", "todos/master.json", "last_runs.json", "decisions/"]

def ensure_dirs() -> None:
    for _d in [
        SCHEDULES_STATE,
        PROMPTS_ARCHIVE,
        DECISIONS_DIR,
        HYGIENE_DIR,
        (HYGIENE_DIR / "archive"),
        REPORTS_DIR,
        TREASURY_DIR,
        TREASURY_DIR / "requests",
        TREASURY_DIR / "responses",
        TREASURY_DIR / "owner-handoffs",
    ]:
        _d.mkdir(parents=True, exist_ok=True)

def get_path_info() -> Dict[str, Any]:
    return {
        "PROJECT_ROOT": str(PROJECT_ROOT),
        "STATE_DIR": str(STATE_DIR),
        "is_prod": is_prod(),
        "MT_SRC": os.environ.get("MT_SRC"),
        "MT_STATE": os.environ.get("MT_STATE"),
        "live_markers_present": {m: (STATE_DIR / m).exists() for m in get_live_markers()},
    }

# Auto-ensure on import (idempotent)
ensure_dirs()
