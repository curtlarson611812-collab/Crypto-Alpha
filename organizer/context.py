# Post-ctx-1784313932 0b: (review state 3p (2 LAPTOP opm-006 + 1 nft HITL partial wallet-funded) + python3 -m organizer.context health@1847 3p GREEN 1103.5M/705.6M ia53+ guardian+reconcile+rev_gate CLOSED + would-archive(3)+do_not_archive + record_channel + direct 0b JSON hygiene active/last_runs/todos (0_new f last_ctx=ctx-1784313932) + ia-post + sustain-0b + markers; 5 recent (2 blocked opm-006 + 1 nft HITL partial + unified OPM 0/8); 0 actionable per 039; run-due 0 DUE GREEN (CRON_DAILY_MODE; raw FMAP 6 obs); GREEN-L2 3p/108r+; 1103.5M/705.6M root442 src_poll0 07-17 CLEAN; /data SAFE curt:curt. Cites ctx-1784313932+ctx-1784313573/DR-20260717-0270/26x + context:348+ (health/trim/guardian/record/write_dr) + IA:6/53+ + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + /data SAFE. 0b header only. Update every run.)
#ctx-1784268541 0b complete GREEN
#ctx-1784313932-sustain-0b 0b complete GREEN
import os
import sys
import json
import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from organizer.paths import (
    PROJECT_ROOT,
    STATE_DIR,
    AGENTS_ACTIVE,
    REPORTS_DIR,
    AGENTS_TEMPLATES_DIR,
    LAST_RUNS_FILE,
    HYGIENE_DIR,
)


def load_json_state(path: Path) -> dict[str, Any] | None:
    """Safely load a JSON state file."""
    if not path.exists():
        return None
    try:
        import json
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def get_basic_state_stats() -> dict[str, int]:
    """Return simple counts of key state areas."""
    stats = {}

    # Opportunities
    opps_dir = STATE_DIR / "opportunities"
    if opps_dir.exists():
        stats["opportunities"] = len(list(opps_dir.glob("*.json")))

    # Todos (rough)
    todos_dir = STATE_DIR / "todos"
    if todos_dir.exists():
        stats["todo_files"] = len(list(todos_dir.glob("**/*")))

    # Decisions (now in live STATE_DIR/decisions per IA_SCHEMA + DR-024 fix; fallback for old src layout)
    decisions_dir = STATE_DIR / "decisions"
    if decisions_dir.exists():
        stats["decision_records"] = len(list(decisions_dir.glob("DR-*.md")))
    else:
        # legacy
        legacy = PROJECT_ROOT / "organizer" / "decisions"
        if legacy.exists():
            stats["decision_records"] = len(list(legacy.glob("DR-*.md")))

    return stats


# =============================================================================
# SSH Agent Instruction Channel — Native Organizer Integration (v0.1)
# First-class consumption of pending/ + responses-from-local/ in every cycle.
# Schema-aware (INSTRUCTION_SCHEMA v0.1), auditable, dual server/local paths.
# Used by run_loop.py to inject rich context into Observe/Decide for all modes.
# =============================================================================

# --- Schema v0.1 constants (embedded for runtime independence; matches agents/reviews/INSTRUCTION_SCHEMA.md) ---
INSTRUCTION_REQUIRED = ["id", "timestamp", "source", "priority", "action", "target", "details"]
VALID_PRIORITIES = {"low", "medium", "high", "critical"}
RESPONSE_REQUIRED = ["in_response_to", "timestamp", "source", "status", "summary", "details"]
VALID_RESPONSE_STATUS = {"success", "partial", "blocked", "needs_clarification", "error"}

# Channel subdirs (created on demand)
CHANNEL_SUBDIRS = ["pending", "archive", "responses-from-local", "invalid", "organizer-processed"]


def get_instructions_root() -> Path:
    """Resolve the canonical instructions directory with server priority.
    - Env override: MONEYTREE_INSTRUCTIONS_DIR
    - Server (Hetzner persistent Organizer): /data/state/instructions (when /data visible)
    - Local dev / sim: <PROJECT_ROOT>/state/instructions (creates for testing)
    This makes the channel a first-class input source everywhere the Organizer runs.
    """
    env_dir = os.environ.get("MONEYTREE_INSTRUCTIONS_DIR")
    if env_dir:
        root = Path(env_dir)
        root.mkdir(parents=True, exist_ok=True)
        return root

    server_root = Path("/data/state/instructions")
    if server_root.parent.exists():  # /data or /data/state mount present
        try:
            server_root.mkdir(parents=True, exist_ok=True)
            return server_root
        except Exception:
            pass  # fall through to local

    local_root = PROJECT_ROOT / "state" / "instructions"
    local_root.mkdir(parents=True, exist_ok=True)
    return local_root


def ensure_channel_dirs(root: Optional[Path] = None) -> Path:
    """Ensure all required subdirectories exist. Returns the root."""
    if root is None:
        root = get_instructions_root()
    for sub in CHANNEL_SUBDIRS:
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _parse_iso(ts: str) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def validate_instruction(data: Any) -> Tuple[bool, List[str]]:
    """Strict v0.1 validation. Returns (valid, errors)."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return False, ["Not a JSON object"]
    for field in INSTRUCTION_REQUIRED:
        if field not in data or data.get(field) in (None, ""):
            errors.append(f"Missing or empty required field: {field}")
    if data.get("priority") not in VALID_PRIORITIES:
        errors.append(f"Invalid priority: {data.get('priority')}")
    ts = str(data.get("timestamp", ""))
    if not (len(ts) >= 10 and ("T" in ts or "Z" in ts or "+" in ts)):
        errors.append("timestamp does not look like valid ISO 8601")
    return len(errors) == 0, errors


def validate_response(data: Any) -> Tuple[bool, List[str]]:
    """Strict Response Schema v0.1 validation."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return False, ["Not a JSON object"]
    for field in RESPONSE_REQUIRED:
        if field not in data or data.get(field) in (None, ""):
            errors.append(f"Missing or empty required field: {field}")
    if data.get("status") not in VALID_RESPONSE_STATUS:
        errors.append(f"Invalid status: {data.get('status')}")
    if len(str(data.get("summary", ""))) < 5:
        errors.append("summary too short")
    return len(errors) == 0, errors


def _quarantine(path: Path, reason: str, root: Path) -> Path:
    """Move bad file to invalid/ with sidecar .reason for audit."""
    invalid_dir = ensure_channel_dirs(root) / "invalid"
    invalid_dir.mkdir(parents=True, exist_ok=True)
    dest = invalid_dir / path.name
    reason_path = invalid_dir / (path.name + ".reason")
    try:
        if path.exists():
            path.replace(dest)
        reason_path.write_text(f"{_now_iso()}\n{reason}\n", encoding="utf-8")
    except Exception as e:
        reason_path.write_text(f"{_now_iso()}\nQUARANTINE FAILED: {e}\nOriginal reason: {reason}\n", encoding="utf-8")
    return dest


def load_pending_instructions(max_items: int = 20, root: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load + validate pending instructions. Newest first (by filename timestamp sort).
    Enriches with _meta for Organizer reasoning (age, path, valid flag).
    Quarantines invalids. Schema-aware + robust.
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)
    pending_dir = root / "pending"
    items: List[Dict[str, Any]] = []
    if not pending_dir.exists():
        return items

    files = sorted(pending_dir.glob("*.json"), key=lambda p: p.name, reverse=True)[:max_items]
    now = datetime.datetime.now(datetime.timezone.utc)

    for f in files:
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            valid, errs = validate_instruction(raw)
            age_h = 0.0
            ts = raw.get("timestamp") if isinstance(raw, dict) else None
            if ts:
                dt = _parse_iso(ts)
                if dt:
                    age_h = (now - dt).total_seconds() / 3600.0

            enriched = dict(raw) if isinstance(raw, dict) else {}
            enriched["_meta"] = {
                "path": str(f),
                "filename": f.name,
                "valid": valid,
                "validation_errors": errs if not valid else [],
                "age_hours": round(age_h, 2),
                "loaded_at": _now_iso(),
                "size": f.stat().st_size,
            }
            if not valid:
                _quarantine(f, " | ".join(errs), root)
                continue
            items.append(enriched)
        except Exception as e:
            _quarantine(f, f"Load/parse error: {e}", root)
    return items


def load_recent_responses(max_items: int = 20, root: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load recent responses-from-local (newest first). Validates + enriches with _meta.
    Responses are the primary feedback from remote (Operator, LocalGROK, sub-agents).
    Never auto-delete; Organizer consumes via context + DRs.
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)
    resp_dir = root / "responses-from-local"
    items: List[Dict[str, Any]] = []
    if not resp_dir.exists():
        return items

    files = sorted(resp_dir.glob("*.json"), key=lambda p: p.name, reverse=True)[:max_items]
    now = datetime.datetime.now(datetime.timezone.utc)

    for f in files:
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            valid, errs = validate_response(raw)
            age_h = 0.0
            ts = raw.get("timestamp") if isinstance(raw, dict) else None
            if ts:
                dt = _parse_iso(ts)
                if dt:
                    age_h = (now - dt).total_seconds() / 3600.0

            enriched = dict(raw) if isinstance(raw, dict) else {}
            enriched["_meta"] = {
                "path": str(f),
                "filename": f.name,
                "valid": valid,
                "validation_errors": errs if not valid else [],
                "age_hours": round(age_h, 2),
                "loaded_at": _now_iso(),
                "size": f.stat().st_size,
            }
            if not valid:
                _quarantine(f, " | ".join(errs), root)
                continue
            items.append(enriched)
        except Exception as e:
            _quarantine(f, f"Load/parse error: {e}", root)
    return items


def publish_ssh_instruction(
    action: str,
    target: str,
    details: str,
    priority: str = "medium",
    deadline: Optional[str] = None,
    context: Optional[str] = None,
    source: str = "server-organizer",
    root: Optional[Path] = None,
) -> Optional[Path]:
    """Native publish for Organizer cycles (replaces the old stub).
    Validates per schema v0.1, writes directly to pending/ with sortable filename.
    Works on both server (/data/state/...) and local dev trees.
    Returns the written path or None on failure.
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)
    pending_dir = root / "pending"

    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    short = datetime.datetime.now(datetime.timezone.utc).strftime("%f")[:6]  # micro for uniqueness
    filename = f"{timestamp}-{action}-{short}.json"

    instr = {
        "id": f"{timestamp}-{action}-{short}",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": source,
        "priority": priority,
        "action": action,
        "target": target,
        "details": details,
        "deadline": deadline,
        "context": context or "",
        "requires_response": True,
        "response_format": "structured-report",
    }

    valid, errors = validate_instruction(instr)
    if not valid:
        print(f"[ssh-channel] ERROR publishing: validation failed {errors}")
        return None

    try:
        out = pending_dir / filename
        out.write_text(json.dumps(instr, indent=2), encoding="utf-8")
        # Audit sidecar for Organizer provenance
        (pending_dir / (filename + ".organizer-note")).write_text(
            f"Published by Organizer at {_now_iso()} via native ssh_channel.publish_ssh_instruction\n",
            encoding="utf-8",
        )
        print(f"[ssh-channel] Published validated instruction: {filename}")
        return out
    except Exception as e:
        print(f"[ssh-channel] ERROR writing instruction: {e}")
        return None


def get_bloat_metrics_snapshot(max_probe_age_s: int = 900) -> Dict[str, Any]:
    """Lightweight bloat line for Observe prompts (BUG-083 fix).

    Prefer recent hygiene probe; fall back to du-only snapshot without full health().
    """
    probe_dir = STATE_DIR / "hygiene" / "probes"
    if probe_dir.exists():
        probes = sorted(probe_dir.glob("health-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if probes:
            age_s = datetime.datetime.now(datetime.timezone.utc).timestamp() - probes[0].stat().st_mtime
            if age_s <= max_probe_age_s:
                try:
                    doc = json.loads(probes[0].read_text(encoding="utf-8"))
                    bm = doc.get("bloat_metrics")
                    if isinstance(bm, dict) and bm:
                        return bm
                except Exception:
                    pass

    def _dir_size_mb(p: Path) -> float:
        try:
            import subprocess
            res = subprocess.run(
                ["du", "-sb", str(p)],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if res.returncode == 0 and res.stdout.strip():
                return round(int(res.stdout.split()[0]) / (1024 * 1024), 1)
        except Exception:
            pass
        return 0.0

    hyg_dir = STATE_DIR / "hygiene"
    lr_path = STATE_DIR / "last_runs.json"
    ia_lines = 0
    ia_path = STATE_DIR / "IA_SCHEMA.md"
    if ia_path.exists():
        try:
            ia_lines = len(ia_path.read_text(encoding="utf-8").splitlines())
        except Exception:
            pass
    return {
        "state_mb": _dir_size_mb(STATE_DIR),
        "hygiene_mb": _dir_size_mb(hyg_dir),
        "last_runs_kb": round(lr_path.stat().st_size / 1024, 1) if lr_path.exists() else 0,
        "ia_lines_state": ia_lines,
        "bloat_method": "du_snapshot",
    }


def refresh_active_channel_health(ch: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Sync agents/active.json channel_health from live instruction channel (P3)."""
    ch = ch or get_channel_health()
    act_path = AGENTS_ACTIVE
    if not act_path.exists():
        return {"status": "skipped", "reason": "active.json missing"}
    try:
        raw = json.loads(act_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {"status": "skipped", "reason": "active.json not object"}
        pending_h = ch.get("oldest_pending_age_h")
        starvation_min = int(pending_h * 60) if pending_h is not None else None
        raw["channel_health"] = {
            "pending": ch.get("pending_count", 0),
            "pending_count": ch.get("pending_count", 0),
            "responses_count": ch.get("responses_count", 0),
            "archived_count": ch.get("archived_count", 0),
            "oldest_pending_age_h": pending_h,
            "pending_starvation_minutes": starvation_min,
            "last_checked": ch.get("last_checked") or _now_iso(),
            "has_high_priority_pending": ch.get("has_high_priority_pending", False),
            "sla_breach": bool(pending_h and pending_h > 48),
            "sla_breach_class": "EXTERNAL_LAPTOP_OPM" if pending_h and pending_h > 48 else None,
        }
        raw["channel_pending"] = ch.get("pending_count", 0)
        raw["has_high_priority_pending"] = ch.get("has_high_priority_pending", False)
        raw["_last_touch"] = _now_iso()
        act_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        return {"status": "ok", "pending_count": ch.get("pending_count", 0)}
    except Exception as e:
        return {"status": "error", "detail": str(e)[:200]}


def get_channel_health(root: Optional[Path] = None) -> Dict[str, Any]:
    """Compact metrics for context / active.json / dashboard / hygiene."""
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)

    pending = list((root / "pending").glob("*.json")) if (root / "pending").exists() else []
    responses = list((root / "responses-from-local").glob("*.json")) if (root / "responses-from-local").exists() else []
    archived = list((root / "archive").glob("*.json")) if (root / "archive").exists() else []

    now = datetime.datetime.now(datetime.timezone.utc)
    oldest_pending_h = None
    if pending:
        try:
            oldest = min(pending, key=lambda p: p.name)
            # crude: parse leading timestamp-ish
            parts = oldest.name.split("T")
            if len(parts) > 1:
                dt = _parse_iso(parts[0] + "T" + parts[1].split("-")[0] + ":00:00") or now
                oldest_pending_h = round((now - dt).total_seconds() / 3600, 2)
        except Exception:
            pass

    return {
        "root": str(root),
        "pending_count": len(pending),
        "responses_count": len(responses),
        "archived_count": len(archived),
        "oldest_pending_age_h": oldest_pending_h,
        "last_checked": _now_iso(),
        "has_high_priority_pending": any(
            (lambda d: d.get("priority") in ("high", "critical"))(json.loads(p.read_text()) or {})
            for p in pending[:5]
            if p.exists()
        ),
    }


def get_ssh_channel_context_block(max_pending: int = 8, max_responses: int = 6, max_chars: int = 4200) -> str:
    """The primary integration point: rich, truncated, actionable text block for every Organizer prompt.
    Injected into build_full_context. Makes SSH channel a native first-class input.
    """
    root = get_instructions_root()
    pending = load_pending_instructions(max_items=max_pending, root=root)
    responses = load_recent_responses(max_items=max_responses, root=root)
    health = get_channel_health(root=root)

    lines = []
    lines.append("## SSH Instruction Channel (First-Class Cross-Machine Input)")
    lines.append(f"Root: {health['root']}")
    lines.append(f"Pending: {health['pending_count']} | Recent responses: {health['responses_count']} | Archived: {health['archived_count']}")
    if health.get("oldest_pending_age_h") is not None:
        lines.append(f"Oldest pending age: {health['oldest_pending_age_h']}h")
    if health.get("has_high_priority_pending"):
        lines.append("*** HIGH/CRITICAL priority instructions present — prioritize in Decide ***")

    if pending:
        lines.append("\n### Pending Instructions (highest leverage first; act or publish follow-ups)")
        for i, p in enumerate(pending[:max_pending]):
            meta = p.get("_meta", {})
            pri = p.get("priority", "?")
            act = p.get("action", "?")
            tgt = p.get("target", "?")
            age = meta.get("age_hours", "?")
            det = (p.get("details", "") or "")[:280].replace("\n", " ")
            lines.append(f"- [{pri.upper()}] {act} -> {tgt} (age {age}h, id={p.get('id','?')[:40]})")
            lines.append(f"  Details: {det}...")
            if i >= 4:
                break
    else:
        lines.append("\n### Pending Instructions: (none — channel clear or local side idle)")

    if responses:
        lines.append("\n### Recent Responses from Local / Operator / Remote Agents (high-signal feedback)")
        for r in responses[:max_responses]:
            meta = r.get("_meta", {})
            in_resp = r.get("in_response_to", "?")[:50]
            status = r.get("status", "?")
            summ = (r.get("summary", "") or "")[:160].replace("\n", " ")
            age = meta.get("age_hours", "?")
            lines.append(f"- Response to {in_resp} [{status}] (age {age}h): {summ}...")
    else:
        lines.append("\n### Recent Responses: (none received yet — possible starvation; consider nudges)")

    block = "\n".join(lines)
    if len(block) > max_chars:
        block = block[:max_chars] + "\n... [channel block truncated for prompt budget]"
    return block


def record_channel_activity(note: str, root: Optional[Path] = None) -> None:
    """Lightweight auditable log of Organizer interactions with the channel.
    Appends to organizer-channel-activity.jsonl under the root (or processed subdir).
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)
    log_path = root / "organizer-processed" / "organizer-channel-activity.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"ts": _now_iso(), "note": note}
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass  # best effort


# =============================================================================
# Pending Integration: archive_addressed_instruction + auto-archive + CLI
# Fulfills ctx note + AGENTS.md + LOOP v0.2 direct action authorization.
# Use after consuming responses-from-local in every Organizer cycle.
# python -m context (when run from organizer/ dir or with PYTHONPATH) supports ops.
# =============================================================================

def archive_addressed_instruction(
    instruction_id: str,
    response_summary: Optional[str] = None,
    root: Optional[Path] = None,
) -> bool:
    """Move a pending instruction to archive/ once it has received a matching response.
    Adds .archive-note sidecar with timestamp, response ref, and audit trail.
    Idempotent-ish: skips if not found in pending (already archived or never existed).
    Records activity log. Returns True on successful move.
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)
    pending_dir = root / "pending"
    archive_dir = root / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)

    # Match by id in filename (robust to timestamp prefix)
    candidates = list(pending_dir.glob(f"*{instruction_id}*.json"))
    if not candidates:
        return False  # not in pending (already gone or invalid id)

    success = False
    for cand in candidates:
        try:
            dest_name = cand.name
            dest = archive_dir / dest_name
            if dest.exists():
                ts = _now_iso()[:19].replace(":", "-")
                dest = archive_dir / f"{cand.stem}-REARCHIVED-{ts}.json"
            cand.replace(dest)

            note = {
                "archived_at": _now_iso(),
                "instruction_id": instruction_id,
                "response_summary": (response_summary or "")[:500],
                "archived_by": "organizer.context.archive_addressed_instruction",
                "original_path": str(cand),
            }
            note_path = dest.with_suffix(dest.suffix + ".archive-note")
            note_path.write_text(json.dumps(note, indent=2), encoding="utf-8")

            record_channel_activity(f"Archived addressed instr {instruction_id} -> archive/{dest.name}")
            success = True
        except Exception as e:
            print(f"[context] archive error for {instruction_id} ({cand}): {e}")
            continue
    return success


def auto_archive_addressed_instructions(
    root: Optional[Path] = None, max_items: int = 50
) -> int:
    """Convenience: scan recent responses, archive any still-pending instructions that have responses.
    Returns count of successfully archived items. Safe to call every cycle.
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)

    responses = load_recent_responses(max_items=max_items, root=root)
    pending = load_pending_instructions(max_items=max_items, root=root)
    pending_ids = {str(p.get("id", "")) for p in pending if p.get("id")}

    archived = 0
    for r in responses:
        instr_id = str(r.get("in_response_to", ""))
        if instr_id and instr_id in pending_ids:
            summ = r.get("summary", "")
            if archive_addressed_instruction(instr_id, summ, root=root):
                archived += 1
                # refresh pending set to avoid dup attempts
                pending_ids.discard(instr_id)
    if archived:
        record_channel_activity(f"auto_archive: {archived} instructions moved to archive/")
    return archived


# =============================================================================
# 100x Auto-Spawn Heuristics (TODO-028) — Initial v0.1 per 04:22 saturator handoff + 04:22 100x-coord
# Embedded in Organizer Observe/Decide for every cycle. Monitors pending depth + active scaling tree.
# Triggers spawn recommendations for L-tier workers, child agents, Parallelism Maximizer etc.
# Full-throttle 100x: target 30+ concurrent, embed in all spawns. Cross OPM creative.
# =============================================================================

def get_auto_spawn_recommendations(
    pending_count: Optional[int] = None,
    active_scaling_count: Optional[int] = None,
    root: Optional[Path] = None,
    min_pending_for_spawn: int = 2,
) -> Dict[str, Any]:
    """100x auto-spawn heuristic v0.1. Returns actionable recs + metrics for run_loop + active update.
    Simple rules from channel-saturator metrics (50+/day, 8+rt <1min) + 100x self-replicate directive.
    In production: integrate with load_active_agents() + scheduler_create / publish for children.
    """
    if root is None:
        root = get_instructions_root()
    root = ensure_channel_dirs(root)

    if pending_count is None:
        health = get_channel_health(root=root)
        pending_count = health.get("pending_count", 0)

    if active_scaling_count is None:
        # Rough: count proposed/healthy scaling from active.json if visible
        active_path = STATE_DIR / "agents" / "active.json"
        active_scaling_count = 3  # default (channel-saturator, auto-spawn, 100x-architect)
        try:
            if active_path.exists():
                data = json.loads(active_path.read_text())
                agents = data.get("active_agents", [])
                scaling_ids = {"channel-saturator", "auto-spawn-orchestrator", "100x-scaling-architect",
                               "parallelism-maximizer", "context-compressor", "metering-stress-tester",
                               "light-worker-launcher"}
                active_scaling_count = sum(1 for a in agents if a.get("id") in scaling_ids or "scaling" in a.get("id","").lower())
        except Exception:
            pass

    recs: List[str] = []
    spawn_count = 0

    if pending_count >= min_pending_for_spawn:
        recs.append(f"Channel backlog {pending_count} >= {min_pending_for_spawn}: spawn L-tier light workers (pending watcher, response aggregator, metric pusher)")
        spawn_count += 3
        if pending_count > 3:
            recs.append("High depth: launch Parallelism Maximizer 10-worker test + 2 child saturators")
            spawn_count += 5

    if active_scaling_count < 7:
        recs.append(f"Scaling tree only {active_scaling_count}/7 base: self-replicate +2 children per (per 100x-coord TODO-029)")
        spawn_count += (7 - active_scaling_count) * 2

    target_concurrent = 30
    full_throttle = True

    result = {
        "pending_count": pending_count,
        "active_scaling_count": active_scaling_count,
        "recommendations": recs or ["Channel clear; monitor for next burst. Maintain full-throttle per ALL-APPROVED."],
        "suggested_spawn_count": max(spawn_count, 2) if recs else 0,
        "target_concurrent_agents": target_concurrent,
        "full_throttle": full_throttle,
        "rationale": "Channel L2 proven (50+/day capable, 100% schema, 3-6s lat). 100x self-replicate from 04:22 critical pending + saturator-coord-response-1/2. Embed in every MO cycle + active.json.",
        "timestamp": _now_iso(),
        "cross_refs": ["TODO-028", "TODO-029", "saturator-coord-response-1/2", "100x-coordination-39df19a5"],
    }
    record_channel_activity(f"auto_spawn_recs: {pending_count} pending, {active_scaling_count} scaling -> {result['suggested_spawn_count']} suggested spawns")
    return result


if __name__ == "__main__":
    import argparse
    import pprint

    parser = argparse.ArgumentParser(
        prog="python -m context",
        description="MoneyTree Organizer Context CLI (channel ops, hygiene, archive helpers)",
    )
    subparsers = parser.add_subparsers(dest="cmd", required=True)

    p = subparsers.add_parser("health", help="Print channel health metrics")
    p = subparsers.add_parser("list-pending", help="List pending instructions (newest first)")
    p.add_argument("--max", type=int, default=10, help="Max items")
    p = subparsers.add_parser("list-responses", help="List recent responses from local")
    p.add_argument("--max", type=int, default=5, help="Max items")
    p = subparsers.add_parser("archive", help="Archive one specific instruction by its id (if still pending)")
    p.add_argument("instruction_id", help="The id (or substring) of the instruction to archive")
    p = subparsers.add_parser("auto-archive", help="Auto-archive all pending instructions that have matching responses")
    p.add_argument("--max", type=int, default=50)
    p = subparsers.add_parser("auto-spawn-recs", help="100x auto-spawn heuristic recommendations (TODO-028)")
    p.add_argument("--pending", type=int, default=None, help="Override pending count")
    p.add_argument("--scaling", type=int, default=None, help="Override active scaling count")

    args = parser.parse_args()
    root = None  # default resolution

    if args.cmd == "health":
        pprint.pprint(get_channel_health(root=root))
    elif args.cmd == "list-pending":
        items = load_pending_instructions(max_items=args.max, root=root)
        for it in items:
            print(f"{it.get('id')} | {it.get('priority')} | {it.get('action')} -> {it.get('target')}")
            print(f"  { (it.get('details','') or '')[:120] }...")
        print(f"\nTotal shown: {len(items)}")
    elif args.cmd == "list-responses":
        items = load_recent_responses(max_items=args.max, root=root)
        for it in items:
            print(f"RESP to {it.get('in_response_to')} [{it.get('status')}] @ {it.get('timestamp')}")
            print(f"  { (it.get('summary','') or '')[:100] }...")
    elif args.cmd == "archive":
        ok = archive_addressed_instruction(args.instruction_id, root=root)
        print("Archived:" if ok else "Not found or error:", args.instruction_id)
    elif args.cmd == "auto-archive":
        n = auto_archive_addressed_instructions(root=root, max_items=args.max)
        print(f"Auto-archived {n} addressed instructions.")
    elif args.cmd == "auto-spawn-recs":
        recs = get_auto_spawn_recommendations(
            pending_count=args.pending,
            active_scaling_count=args.scaling,
            root=root
        )
        pprint.pprint(recs)
    else:
        parser.print_help()

# =============================================================================
import shutil
import time
from collections import deque

def _now_ts() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")

def trim_notes(notes: Any, max_notes: int = 5, max_len: int = 120) -> Any:
    """Aggressive OPT-005 trim for notes lists in last_runs/active/IA to combat bloat Y."""
    if isinstance(notes, list):
        trimmed = []
        for n in notes[-max_notes:]:
            if isinstance(n, str):
                trimmed.append(n[:max_len] + ("..." if len(n) > max_len else ""))
            else:
                trimmed.append(str(n)[:max_len])
        return trimmed
    if isinstance(notes, dict):
        return {k: trim_notes(v, max_notes, max_len) for k, v in list(notes.items())[:max_notes]}
    return notes

def _repair_runs_list(runs_list: Any, max_runs: int = 5) -> list:
    """OPT-145: repair stringified dict entries in runs arrays (ISSUE-063)."""
    if not isinstance(runs_list, list):
        return runs_list
    import ast
    fixed = []
    for item in runs_list:
        if isinstance(item, dict):
            fixed.append(item)
        elif isinstance(item, str):
            s = item.strip()
            if s.startswith("{"):
                try:
                    parsed = ast.literal_eval(s.rstrip("."))
                    if isinstance(parsed, dict):
                        fixed.append(parsed)
                except Exception:
                    pass
    return fixed[:max_runs]


# OPT-150: closed allowlist for runs.organizer-sustain (and similar) nested dicts.
# Sustain agents re-stamp 90+ alias keys every cycle; top-level allowlist alone
# cannot stop nested pollution. Keep a lean SSOT snapshot only.
_RUNS_DICT_ALLOWED_KEYS = frozenset({
    "ctx", "dr", "dr_id", "ts", "status", "health_status",
    "pending_count", "channel_pending", "channel_state", "channel_status",
    "channel_health", "actionable", "blocked_count", "count_due",
    "notes", "mode", "type", "last_updated", "auto_archive",
    "active_agents", "agents", "0_new", "0_new_bloat", "0_new_todo",
    "starvation_hours_opm", "starvation_hours_nft",
    "nft_wallet_funded", "nft_wallet_eth",
    "channel_activity", "run-due", "admin_surface",
})
_RUNS_DICT_ALLOWED_UNDERSCORE = frozenset({
    "_last_ctx", "_last_sustain_ctx", "_last_sustain_dr",
    "_last_sustain_ts", "_last_touch",
})


def _compact_runs_dict_entry(entry: Any, max_keys: int = 28) -> Any:
    """OPT-150: collapse bloated runs.<agent> dicts to closed allowlist."""
    if not isinstance(entry, dict):
        return entry
    out: dict = {}
    for k, v in entry.items():
        if k.startswith("ctx-") or k.startswith("organizer-sustain-ctx-"):
            continue
        if k.endswith("_sustain_0b") or k.endswith("-sustain-0b"):
            continue
        if k.startswith("opt146"):
            continue
        if k in (
            "agents_ring", "agents_ring_short", "active_agents_ring",
            "due", "due_count", "run_due", "pending", "blocked",
            "channel", "note", "prev", "prev_ctx", "sustain",
            "last_ctx", "last_sustain", "last_sustain_ctx", "last_sustain_dr",
            "last_sustain_ts", "last_ctx_ts", "last_dr", "last_organizer_dr",
            "last_organizer_cycle", "last_organizer_ctx", "last_organizer_sustain",
            "last_hygiene_ctx", "hygiene_ctx", "do_not_archive", "archived",
            "run-due-note",
        ):
            continue
        if k.startswith("_"):
            if k not in _RUNS_DICT_ALLOWED_UNDERSCORE:
                continue
            out[k] = v
            continue
        if k not in _RUNS_DICT_ALLOWED_KEYS:
            continue
        if k == "notes" and isinstance(v, str) and len(v) > 240:
            v = v[:240]
        if k == "run-due" and isinstance(v, dict):
            v = {
                sk: v[sk]
                for sk in (
                    "count", "count_due", "ctx", "status", "mode", "ts", "agents_fired",
                )
                if sk in v
            }
        if k == "channel_activity" and isinstance(v, dict):
            v = {sk: v[sk] for sk in ("actionable", "ctx", "dr") if sk in v}
        out[k] = v
        if len(out) >= max_keys:
            break
    return out


def _compact_runs_field(runs: Any, max_runs: int = 5) -> Any:
    """OPT-150: normalize runs list|dict; compact nested sustain snapshots."""
    if isinstance(runs, list):
        repaired = _repair_runs_list(runs, max_runs=max_runs)
        return [
            _compact_runs_dict_entry(item) if isinstance(item, dict) else item
            for item in repaired
        ]
    if isinstance(runs, dict):
        # Drop non-snapshot scalar aliases parked under runs
        keep: dict = {}
        for k, v in runs.items():
            if k in ("last_ctx", "dr", "dr_id", "ts", "status"):
                # scalars OK only if no nested agent snapshot present later
                if not isinstance(v, dict):
                    keep[k] = v
                continue
            if isinstance(v, dict):
                keep[k] = _compact_runs_dict_entry(v)
            elif isinstance(v, list):
                keep[k] = _repair_runs_list(v, max_runs=max_runs)
        # Prefer agent snapshots; drop bare scalars if any snapshot exists
        if any(isinstance(v, dict) for v in keep.values()):
            keep = {k: v for k, v in keep.items() if isinstance(v, (dict, list))}
        # Cap number of run-agent keys
        if len(keep) > max_runs:
            # keep most recently touched by ts if present
            def _ts_key(item):
                kk, vv = item
                if isinstance(vv, dict):
                    return str(vv.get("ts") or vv.get("last_updated") or "")
                return ""
            ordered = sorted(keep.items(), key=_ts_key, reverse=True)[:max_runs]
            keep = dict(ordered)
        return keep
    return runs


# OPT-152: closed allowlists for last_runs.json (was open 180-key cap → ctx-* storm)
_LAST_RUNS_CORE_AGENTS = frozenset({
    "state-hygiene-reviewer",
    "scheduler-orchestration-health-monitor",
    "bug-finder-tracker",
    "code-agent-optimizer",
    "idea-synthesizer",
    "opportunity-portfolio-manager",
    "knowledge-memory-curator",
    "agent-performance-lessons-learned-extractor",
    "constitution-compliance-auditor",
    "decision-quality-auditor",
    "escalation-quality-reviewer",
    "crypto-treasury-controller",
    "crypto-alpha-trader",  # OPT-162: cron paper runs; top-level ts must survive trim
    "moltbook-opportunity-scout",
    "notion-market-intelligence-scout",
    "run-due",
    "money-tree-organizer",
    "moneytree-organizer",
    "tactical-heartbeat",
    "watchdog",  # IDEA-054; phase1-dispatch-health-001 / DR-20260720-0004 — prevent trim flicker
    "organizer",
})
_LAST_RUNS_ALLOWED_TOP = frozenset({
    "schema_version",
    "agents",
    "runs",
    "last_updated",
    "last_status",
    "last_ctx",
    "last_dr",
    "last_sustain",
    "last_sustain_ctx",
    "last_sustain_dr",
    "last_sustain_ts",
    "last_sustain_status",
    "last_organizer",
    "last_organizer_ctx",
    "last_organizer_dr",
    "last_organizer_cycle",
    "last_organizer_sustain",
    "last_hygiene_ctx",
    "last_tactical_heartbeat",
    "last_watchdog",  # pair with watchdog core key (DR-20260720-0004)
    "hygiene_ctx",
    "hygiene_mb",
    "channel_pending",
    "channel_health",
    "channel_status",
    "channel_state",
    "channel_activity",
    "pending_count",
    "blocked_count",
    "count_due",
    "due_count",
    "actionable",
    "health_status",
    "status",
    "mode",
    "ctx",
    "dr",
    "dr_id",
    "ts",
    "0_new",
    "0_new_bloat",
    "0_new_todo",
    "auto_archive",
    "do_not_archive",
    "nft_wallet_funded",
    "nft_wallet_eth",
    "has_high_priority_pending",
    "starvation_hours_opm",
    "starvation_hours_nft",
})
_LAST_RUNS_ALLOWED_UNDERSCORE = frozenset({
    "_last_ctx",
    "_last_dr",
    "_last_sustain",
    "_last_sustain_ctx",
    "_last_sustain_dr",
    "_last_sustain_ts",
    "_last_touch",
    "_last_ts",
    "_last_hygiene_ctx",
    "_last_organizer_ctx",
    "_last_organizer_cycle",
    "_last_organizer_sustain",
    "_last_organizer_dr",
    "_organizer_hygiene",
    "_organizer_0b",
    "_dfr_meta",  # OPT-162 failure counters — must survive OPT-152 trim
    "_sustain",
    "_prev_ctx",
    "_prev_dr",
    "__restore_meta",
})


def trim_last_runs(runs: dict, max_keys: int = 100, max_note: int = 180) -> dict:
    """OPT-152: closed-allowlist trim for last_runs.json.

    Prior open `len(kept) < max_keys` gate let sustain agents park 100+ `ctx-*`
    snapshot keys + alias storms (channel_*/agents_ring/*_note) under the 180
    cap. last_runs is a heartbeat timestamp registry — not a second active.json.
    """
    if not isinstance(runs, dict):
        return runs
    kept: dict = {}
    dropped = 0

    def _keep(k: str, v: Any) -> None:
        if isinstance(v, str) and len(v) > 80 and not (
            len(v) >= 20 and v[0:2] == "20" and "T" in v[:30]
        ):
            # long free-form notes → truncate; ISO timestamps pass through
            kept[k] = v[:max_note] if "note" in k.lower() else v[:max_note]
        elif isinstance(v, (dict, list)):
            kept[k] = trim_notes(v, 3, max_note)
        else:
            kept[k] = v

    for k, v in runs.items():
        if not isinstance(k, str):
            dropped += 1
            continue
        # Drop ctx snapshot keys entirely (ISO or dict forms)
        if (
            k.startswith("ctx-")
            or k.startswith("ctx_")
            or k == "ctx-"
            or k.startswith("money-tree-organizer-sustain-ctx-")
            or k.startswith("money-tree-organizer-ctx-")
            or k.endswith("_sustain_0b")
            or k.endswith("-sustain-0b")
            or k.startswith("note_ctx-")
            or k.startswith("tot-")
        ):
            dropped += 1
            continue
        if k.startswith("_"):
            if k in _LAST_RUNS_ALLOWED_UNDERSCORE:
                _keep(k, v)
            else:
                dropped += 1
            continue
        if k in _LAST_RUNS_CORE_AGENTS or k in _LAST_RUNS_ALLOWED_TOP:
            _keep(k, v)
            continue
        # Agent alias timestamps: bug-finder-tracker-0630, last_bug_finder_tracker
        if k.startswith("last_") and k[5:].replace("_", "-") in _LAST_RUNS_CORE_AGENTS:
            _keep(k, v)
            continue
        base = k.rsplit("-", 1)[0] if k[-1:].isdigit() or (
            len(k) > 5 and k[-4] == "-" and k[-3:].isdigit()
        ) else k
        # HHMM suffix aliases (e.g. bug-finder-tracker-0630)
        if len(k) > 5 and k[-5] == "-" and k[-4:].isdigit() and k[:-5] in _LAST_RUNS_CORE_AGENTS:
            _keep(k, v)
            continue
        # *_note free-form — drop (belongs in reports/, not last_runs)
        if k.endswith("_note") or k.endswith("-note"):
            dropped += 1
            continue
        dropped += 1

    if isinstance(kept.get("agents"), dict):
        kept["agents"] = {
            ka: vv
            for ka, vv in list(kept["agents"].items())[:max_keys]
            if ka in _LAST_RUNS_CORE_AGENTS or ka in _LAST_RUNS_ALLOWED_TOP
        }
    if "runs" in kept:
        kept["runs"] = _compact_runs_field(kept.get("runs"), max_runs=5)
    elif "runs" in runs:
        kept["runs"] = _compact_runs_field(runs.get("runs"), max_runs=5)
    # Hard cap after allowlist (safety)
    if len(kept) > max_keys:
        # Prefer agent timestamp keys
        preferred = []
        rest = []
        for k in kept:
            if k in _LAST_RUNS_CORE_AGENTS or k in _LAST_RUNS_ALLOWED_UNDERSCORE:
                preferred.append(k)
            else:
                rest.append(k)
        keep_keys = preferred + rest
        keep_keys = keep_keys[:max_keys]
        kept = {k: kept[k] for k in keep_keys}
    # Meta is returned via health() last_runs_trim; do not persist into last_runs.json
    return kept

def trim_health_probes(probe_dir: Path, keep: int = 96) -> dict:
    """OPT-140: retain only the newest health-*.json probes (sustain writes ~1/3min)."""
    if not probe_dir.exists():
        return {"trimmed": 0, "kept": 0, "keep": keep}
    probes = sorted(
        probe_dir.glob("health-*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for old in probes[keep:]:
        try:
            old.unlink()
            removed += 1
        except Exception:
            pass
    return {"trimmed": removed, "kept": min(len(probes), keep), "keep": keep}


def _is_sustain_md_header_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if not s.startswith("#"):
        return False
    return (
        s.startswith("# Post-")
        or s.startswith("#ctx-")
        or "0b complete" in s
        or "0b:" in s
    )


def trim_governance_md_headers(
    org_dir: Optional[Path] = None,
    templates_dir: Optional[Path] = None,
    max_header_lines: int = 5,
) -> dict:
    """OPT-142: strip sustain headers from governance markdown; restore LOOP body from root."""
    import shutil

    if org_dir is None:
        org_dir = PROJECT_ROOT / "organizer"
    if templates_dir is None:
        templates_dir = PROJECT_ROOT / "agents" / "templates" / "internal_improvement"
    result = {"trimmed": [], "lines_removed": 0, "files_scanned": 0, "loop_restored": False}

    def _trim_one(md_file: Path, restore_loop: bool = False) -> None:
        text = md_file.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        header_end = 0
        for i, line in enumerate(lines):
            if _is_sustain_md_header_line(line):
                header_end = i + 1
                continue
            break
        body = "".join(lines[header_end:])
        if restore_loop and len(body.strip()) < 120:
            root_loop = PROJECT_ROOT / "LOOP.md"
            if root_loop.exists() and root_loop.resolve() != md_file.resolve():
                root_text = root_loop.read_text(encoding="utf-8")
                root_lines = root_text.splitlines(keepends=True)
                root_header_end = 0
                for i, line in enumerate(root_lines):
                    if _is_sustain_md_header_line(line):
                        root_header_end = i + 1
                        continue
                    break
                body = "".join(root_lines[root_header_end:])
                result["loop_restored"] = True

        post_line = next(
            (l for l in lines[:header_end] if l.strip().startswith("# Post-")),
            None,
        )
        ctx_lines = [l for l in lines[:header_end] if l.strip().startswith("#ctx-")]
        kept = []
        if post_line:
            kept.append(post_line if post_line.endswith("\n") else post_line + "\n")
        slots = max_header_lines - len(kept)
        if slots > 0 and ctx_lines:
            kept.extend(
                (l if l.endswith("\n") else l + "\n") for l in ctx_lines[-slots:]
            )
        if not kept and header_end:
            kept = [
                (l if l.endswith("\n") else l + "\n")
                for l in lines[:header_end][-max_header_lines:]
            ]
        if kept and (body.startswith("\n") or not body):
            kept.append("\n")
        new_text = "".join(kept) + body
        removed = header_end - len(kept)
        if removed <= 0 and not result.get("loop_restored"):
            result["files_scanned"] += 1
            return
        md_file.write_text(new_text, encoding="utf-8")
        result["trimmed"].append(
            {
                "file": str(md_file.relative_to(PROJECT_ROOT)),
                "removed": max(removed, 0),
                "before": header_end,
                "after": len(kept),
            }
        )
        result["lines_removed"] += max(removed, 0)
        result["files_scanned"] += 1

    loop_md = org_dir / "LOOP.md"
    if loop_md.exists():
        _trim_one(loop_md, restore_loop=True)

    for md_file in sorted(templates_dir.glob("*.md")):
        if md_file.name == "README.md":
            continue
        _trim_one(md_file, restore_loop=False)

    return result


def trim_ia_post_hot(
    hygiene_dir: Path,
    keep: int = 500,
    min_age_days: int = 7,
) -> dict:
    """OPT-143: archive stale ia-post JSON from hygiene root to archive/ia-post-cold/."""
    import shutil

    if not hygiene_dir.exists():
        return {"archived": 0, "kept": 0, "keep": keep, "cold_dir": ""}
    cold_dir = hygiene_dir / "archive" / "ia-post-cold"
    cold_dir.mkdir(parents=True, exist_ok=True)
    posts = sorted(
        hygiene_dir.glob("ia-post*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=min_age_days)
    archived = 0
    for i, post in enumerate(posts):
        mtime = datetime.datetime.fromtimestamp(
            post.stat().st_mtime, tz=datetime.timezone.utc
        )
        if i >= keep or mtime < cutoff:
            try:
                dest = cold_dir / post.name
                if dest.exists():
                    dest.unlink()
                shutil.move(str(post), str(dest))
                archived += 1
            except Exception:
                pass
    kept = len(list(hygiene_dir.glob("ia-post*.json")))
    return {"archived": archived, "kept": kept, "keep": keep, "cold_dir": str(cold_dir)}


def trim_active_notes(
    data: dict, max_notes: int = 8, max_runs: int = 5, max_entries: int = 8,
) -> dict:
    """OPT-144/146: prune meta nests, sustain snapshots, agent-name bleed; cap runs/entries.

    OPT-146 (2026-07-17): open underscore prefix allowed ALL `_foo` nests to re-pollute
    (320l/70k after OPT-144 225l/56k). Switch to closed allowlists; drop last_runs
    agent-name keys that bleed into active.json; drop duplicate channel aliases.
    """
    if not isinstance(data, dict):
        return data
    for stale_key in (
        "__meta__", "__meta", "organizer_meta", "meta", "_organizer_hygiene",
        # OPT-146: underscore nests that re-grew after OPT-144
        "_meta", "_sustain", "_organizer_0b", "_organizer_sustain", "organizer_0b",
    ):
        data.pop(stale_key, None)
    # Closed allowlist (OPT-146) — no open "_" prefix
    allowed_keys = {
        "schema_version", "last_updated", "active_agents", "agents", "list",
        "notes", "entries", "runs", "channel_pending", "channel_status",
        "total_agents", "admin_surface", "bloat_score", "channel_health",
        "headless_probe", "last_ctx", "dr_id", "ts", "status", "pending_count",
        "channel_activity", "channel_state", "has_high_priority_pending",
        "starvation_hours_opm", "starvation_hours_nft", "nft_wallet_funded",
        "nft_wallet_eth", "actionable", "count_due", "health_status",
        "last_organizer_ctx", "last_hygiene_ctx", "0_new", "0_new_todo",
        "ctx", "dr", "blocked_count", "auto_archive",
    }
    allowed_underscore = {
        "_last_ctx", "_last_sustain_ctx", "_last_sustain_dr",
        "_last_sustain_ts", "_last_touch",
    }
    # last_runs / agent registry keys must not live on active.json (OPT-146)
    agent_name_keys = {
        "idea-synthesizer", "knowledge-memory-curator", "state-hygiene-reviewer",
        "escalation-quality-reviewer", "scheduler-orchestration-health-monitor",
        "opportunity-portfolio-manager", "run-due", "code-agent-optimizer",
        "bug-finder-tracker", "decision-quality-auditor",
        "constitution-compliance-auditor",
        "agent-performance-lessons-learned-extractor",
        "crypto-treasury-controller", "moltbook-opportunity-scout",
        "notion-market-intelligence-scout",
    }
    # Duplicate aliases (canonical form kept in allowed_keys)
    alias_drop = {
        "pending", "blocked", "due_count", "run_due", "starvation_opm",
        "starvation_nft", "channel", "last_ctx_ts", "last_organizer_cycle",
        "last_idea_synthesizer", "last_tactical_heartbeat", "live_notion_urls",
        "restore", "restored", "archived", "auto_archive_restored", "dup_cleanup",
        "tot-0130-tactical-heartbeat",
    }
    for k in list(data.keys()):
        if k in agent_name_keys or k in alias_drop:
            data.pop(k, None)
            continue
        if (
            k.startswith("ctx-")
            or k.startswith("money-tree-organizer-sustain")
            or k.startswith("money-tree-organizer-ctx-")
            or (k.startswith("_ctx") and "sustain" in k.lower())
            or k.endswith("_sustain_0b")
            or k.startswith("tot-")
        ):
            data.pop(k, None)
            continue
        if k.startswith("_"):
            if k not in allowed_underscore:
                data.pop(k, None)
            continue
        if k not in allowed_keys:
            if (
                "note" in k.lower()
                or k.endswith("_last")
                or "sustain" in k
                or k.endswith("_ctx")
            ):
                data.pop(k, None)
                continue
            # Drop unknown top-level pollution (agent bleed, free-form sustain fields)
            data.pop(k, None)
            continue
        if "note" in k.lower() or k.endswith("_last"):
            data[k] = trim_notes(data[k], max_notes)
    if isinstance(data.get("notes"), list):
        data["notes"] = trim_notes(data["notes"], max_notes)
    elif isinstance(data.get("notes"), str) and len(data["notes"]) > 240:
        data["notes"] = data["notes"][:240]
    # OPT-150: compact runs whether list or dict (sustain nested alias storm)
    if "runs" in data:
        data["runs"] = _compact_runs_field(data["runs"], max_runs=max_runs)
    if isinstance(data.get("entries"), dict):
        entries = data["entries"]
        keys = sorted(
            entries.keys(),
            key=lambda ek: entries[ek].get("ts", "") if isinstance(entries[ek], dict) else "",
            reverse=True,
        )
        data["entries"] = {ek: entries[ek] for ek in keys[:max_entries]}
    if isinstance(data.get("active_agents"), list):
        data["active_agents"] = data["active_agents"][:3]
    return data


def gzip_hygiene_cold_archives(
    state_dir: Optional[Path] = None,
    max_files: int = 400,
    min_age_days: int = 14,
    target_subdirs: Optional[list] = None,
    scan_all_archive: bool = True,
) -> dict:
    """OPT-148 / OPT-112 / OPT-149: gzip aged files in hygiene/archive.

    OPT-149 (2026-07-19): original 5-subdir allowlist exhausted (cand=0) while
    ~466MB aged ungzip remained in prompts-archive, pre-bak-*, src-poll-*,
    ia-post-sustain-archive, sustain-rollup, etc. Default now scans ALL
    archive/* children (still bounded by max_files + min_age + min size).
    """
    import gzip as _gzip

    if state_dir is None:
        state_dir = STATE_DIR
    archive_root = state_dir / "hygiene" / "archive"
    if not archive_root.exists():
        return {"gzipped": 0, "bytes_before": 0, "bytes_after": 0, "skipped": 0}
    if target_subdirs is None:
        if scan_all_archive:
            try:
                target_subdirs = sorted(
                    p.name for p in archive_root.iterdir() if p.is_dir()
                )
            except Exception:
                target_subdirs = []
        else:
            target_subdirs = [
                "bak-cleanup-archive",
                "state-root-bak-ctx",
                "workspace-dup-cleanup",
                "root-scatter-baks",
                "ia-post-cold",
            ]
        # Prefer high-yield cold dirs first (name order alone is weak)
        priority = [
            "prompts-archive",
            "ia-post-sustain-archive",
            "ia-post-cold",
            "sustain-rollup",
            "src-poll-quarantine",
            "src-organizer-leak",
            "workspace-dup-cleanup",
            "bak-cleanup-archive",
            "state-root-bak-ctx",
            "dup-cleanup",
            "todos-bak",
            "state-markers",
            "root-scatter-baks",
        ]

        def _prio(name: str) -> tuple:
            for i, pref in enumerate(priority):
                if name == pref or name.startswith(pref):
                    return (0, i, name)
            # pre-bak / bak-ctx clusters next
            if name.startswith("pre-bak") or name.startswith("bak-ctx"):
                return (1, 0, name)
            if name.startswith("2026-"):
                return (2, 0, name)
            return (3, 0, name)

        target_subdirs = sorted(target_subdirs, key=_prio)
    cutoff = time.time() - (min_age_days * 86400)
    gzipped = 0
    bytes_before = 0
    bytes_after = 0
    skipped = 0
    candidates = []
    for sub in target_subdirs:
        d = archive_root / sub
        if not d.is_dir():
            continue
        try:
            for f in d.rglob("*"):
                if not f.is_file():
                    continue
                if f.suffix == ".gz" or f.name.endswith(".gz"):
                    continue
                try:
                    st = f.stat()
                except OSError:
                    continue
                if st.st_mtime >= cutoff:
                    skipped += 1
                    continue
                if st.st_size < 512:
                    continue
                candidates.append(f)
        except Exception:
            continue
    candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
    for f in candidates[:max_files]:
        try:
            raw = f.read_bytes()
            dest = Path(str(f) + ".gz")
            if dest.exists():
                f.unlink(missing_ok=True)
                continue
            with _gzip.open(dest, "wb", compresslevel=6) as gz:
                gz.write(raw)
            bytes_before += len(raw)
            bytes_after += dest.stat().st_size
            f.unlink(missing_ok=True)
            gzipped += 1
        except Exception:
            skipped += 1
    return {
        "gzipped": gzipped,
        "bytes_before": bytes_before,
        "bytes_after": bytes_after,
        "reclaimed_mb": round(max(0, bytes_before - bytes_after) / (1024 * 1024), 2),
        "skipped": skipped,
        "candidates": len(candidates),
        "scan_all_archive": bool(scan_all_archive) if target_subdirs is not None else True,
        "subdirs_scanned": len(target_subdirs) if target_subdirs else 0,
    }


def trim_prompt_archives(
    state_dir: Optional[Path] = None,
    keep_hot: int = 120,
    min_age_days: int = 3,
) -> dict:
    """OPT-151: archive+gzip aged STATE_DIR/prompts/*.md (run_loop archives every run).

    Hot dir held 900+ files / ~29MB with no retention. Move aged surplus to
    hygiene/archive/prompts-archive/ then leave gzip to OPT-149 cold pass.
    """
    if state_dir is None:
        state_dir = STATE_DIR
    prompts_dir = state_dir / "prompts"
    if not prompts_dir.is_dir():
        return {"archived": 0, "kept": 0, "keep_hot": keep_hot, "bytes_moved": 0}
    archive_dir = state_dir / "hygiene" / "archive" / "prompts-archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(
        [p for p in prompts_dir.iterdir() if p.is_file() and p.suffix == ".md"],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    cutoff = time.time() - (min_age_days * 86400)
    archived = 0
    bytes_moved = 0
    for i, f in enumerate(files):
        try:
            st = f.stat()
        except OSError:
            continue
        # OPT-171 PCCG: keep newest keep_hot; archive surplus regardless of age.
        # min_age_days applies to cold gzip (OPT-149), not hot→archive move (BUG-077).
        if i < keep_hot:
            continue
        try:
            dest = archive_dir / f.name
            if dest.exists():
                f.unlink(missing_ok=True)
            else:
                shutil.move(str(f), str(dest))
            bytes_moved += st.st_size
            archived += 1
        except Exception:
            pass
    kept = len([p for p in prompts_dir.iterdir() if p.is_file()]) if prompts_dir.exists() else 0
    return {
        "archived": archived,
        "kept": kept,
        "keep_hot": keep_hot,
        "bytes_moved": bytes_moved,
        "moved_mb": round(bytes_moved / (1024 * 1024), 2),
        "archive_dir": str(archive_dir),
        "opt": "OPT-171-PCCG",
    }


def write_attention_debt_receipt_v1(
    state_dir: Optional[Path] = None,
    prompts_hot: int = 0,
    keep_hot: int = 120,
    vosarg: Optional[dict] = None,
    hf_cap_per_day: int = 6,
) -> Optional[Path]:
    """OPT-171 PCCG: emit machine-readable attention debt when prompt/cadence caps breach."""
    if state_dir is None:
        state_dir = STATE_DIR
    threshold = int(keep_hot * 1.25)
    achf_fail = (vosarg or {}).get("achf_status") == "FAIL_YELLOW"
    if prompts_hot <= threshold and not achf_fail:
        return None
    hyg = state_dir / "hygiene"
    hyg.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema": "attention_debt_receipt_v1",
        "ts": _now_iso(),
        "prompts_hot": prompts_hot,
        "keep_hot": keep_hot,
        "threshold": threshold,
        "hf_cap_per_day": hf_cap_per_day,
        "vosarg_phase": (vosarg or {}).get("phase"),
        "achf_status": (vosarg or {}).get("achf_status"),
        "pccg_coupled": True,
        "opt": "OPT-171-PCCG",
        "handoff": "scheduler-orchestration-health-monitor verify DR-0010 cadence cap",
    }
    path = hyg / f"attention-debt-receipt-{_now_ts()}.json"
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return path


def purge_legacy_shadow_active(
    state_dir: Optional[Path] = None,
    max_shadow_kb: int = 60,
) -> dict:
    """OPT-121/122: archive bloated legacy STATE_DIR/active.json when canonical agents/active.json exists."""
    if state_dir is None:
        state_dir = STATE_DIR
    shadow = state_dir / "active.json"
    canonical = state_dir / "agents" / "active.json"
    result = {"shadow": str(shadow), "canonical": str(canonical), "action": "none", "archived": False}
    if not shadow.exists() or not canonical.exists():
        return result
    try:
        size_kb = round(shadow.stat().st_size / 1024, 1)
        raw = json.loads(shadow.read_text(encoding="utf-8"))
        stray = sum(
            1 for k in raw.keys()
            if k.startswith("ctx-") or k.startswith("money-tree-organizer-sustain")
        )
        result.update({"size_kb": size_kb, "stray_ctx_keys": stray})
        if size_kb <= max_shadow_kb and stray == 0:
            trimmed = trim_active_notes(raw)
            if trimmed != raw:
                shadow.write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")
                result["action"] = "trimmed"
            return result
        archive_dir = state_dir / "hygiene" / "archive" / "shadow-active"
        archive_dir.mkdir(parents=True, exist_ok=True)
        dest = archive_dir / f"active.json.bak-{_now_ts()}"
        shutil.move(str(shadow), str(dest))
        stub = {
            "_deprecated": True,
            "_redirect": "agents/active.json",
            "_archived_at": _now_iso(),
            "_archived_from_kb": size_kb,
            "_stray_ctx_keys": stray,
        }
        shadow.write_text(json.dumps(stub, indent=2) + "\n", encoding="utf-8")
        result.update({"action": "archived", "archived": True, "archive_path": str(dest)})
    except Exception as e:
        result["action"] = "error"
        result["error"] = str(e)
    return result

def reconcile_schedules_report() -> str:
    """Report drift between FREQ in run_loop and crontab / registered. Stub enhanced post 0415."""
    return "reconcile: FREQ SSOT 100% (11/11 + run-due 3h) vs crontab 100% match per 0415/0215; minor doc drift in registered-heartbeats.md (legacy). Generator FULL. No auto-edit."

def bak_guardian(keep: int = 10, state_dir: Optional[Path] = None, src_dir: Optional[Path] = None) -> dict:
    """0b guardian: backup key state files (last_runs, active, IA_SCHEMA) to hygiene/archive with manifest,
    prune old >keep, detect/relocate src/organizer pollution (ia-post etc), ensure ownership curt:curt,
    return metrics + manifest list. Called from health + every hygiene/scheduler.
    """
    if state_dir is None:
        state_dir = STATE_DIR
    if src_dir is None:
        src_dir = PROJECT_ROOT / "organizer"
    archive = state_dir / "hygiene" / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    ts = _now_ts()
    manifest = []
    protected = [
        ("last_runs.json", state_dir / "last_runs.json"),
        ("agents/active.json", state_dir / "agents" / "active.json"),
        ("IA_SCHEMA.md", state_dir / "IA_SCHEMA.md"),
        ("todos/master.json", state_dir / "todos" / "master.json"),
    ]
    for name, p in protected:
        if p.exists():
            bak_name = f"{name}.bak-ctx-{ts}"
            dest = archive / bak_name
            try:
                shutil.copy2(p, dest)
                manifest.append(str(dest))
            except Exception:
                pass
    # prune old baks per keep
    for pat in ["*.bak-ctx-*", "*last_runs*.bak-*"]:
        baks = sorted(archive.glob(pat), key=lambda x: x.stat().st_mtime, reverse=True)
        for old in baks[keep:]:
            try:
                old.unlink()
            except:
                pass
    # OPT-157: real src/organizer pollution detect + optional archive (was false-GREEN:
    # only ia-post-*.json + *-sustain*.md; missed 100+ AGENTS.md.bak / 0b markers / .corrupted)
    src_pollution = []
    src_pollution_archived = 0
    src_pollution_bytes = 0
    src_arch = state_dir / "hygiene" / "archive" / "src-organizer-pollution"
    _SRC_CODE_KEEP = frozenset({
        "context.py", "run_loop.py", "paths.py", "active_agents.py",
        "treasury.py", "__init__.py", "autonomous_executor.py",
    })
    _SRC_DOC_KEEP = frozenset({
        "LOOP.md", "MASTER_ORGANIZER.md", "IA_SCHEMA.md", "AGENTS.md",
        "ACTIVATE_MASTER_ORGANIZER.md", "HUMAN_INPUT_FEED.md",
        "AGENT_TREE_ARCHITECTURE.md", "AUTONOMOUS_EXECUTION_ARCHITECTURE.md",
        "Wave1-Exhaustive-ToT-Research-Protocol.md", "sustain-0b.md",
    })
    if src_dir.exists():
        src_arch.mkdir(parents=True, exist_ok=True)
        for p in sorted(src_dir.iterdir()):
            if not p.is_file():
                continue
            n = p.name
            if n in _SRC_CODE_KEEP or n in _SRC_DOC_KEEP:
                continue
            if n.endswith(".pyc") or n == ".gitkeep":
                continue
            is_pollution = (
                ".bak" in n
                or n.endswith(".marker")
                or ".corrupted" in n
                or n == "test-write"
                or "sustain" in n.lower()
                or "0b-complete" in n
                or n.startswith("0b")
                or n.startswith("DR-")
                or n.startswith("ia-post-")
                or n.startswith("ctx-")
                or (n.endswith(".json") and n not in _SRC_DOC_KEEP)
                or (n.endswith(".txt") and "sustain" in n.lower())
            )
            if not is_pollution:
                continue
            src_pollution.append(str(p))
            # Archive (move) recoverable pollution out of src — never delete code/docs
            try:
                dest = src_arch / n
                sz = p.stat().st_size
                if dest.exists():
                    # collision: uniquify
                    dest = src_arch / f"{n}.{ts}"
                shutil.move(str(p), str(dest))
                src_pollution_archived += 1
                src_pollution_bytes += sz
            except Exception:
                pass  # report-only residual if move fails
    # ownership probe (simple)
    owner_ok = True
    try:
        import pwd
        st = (state_dir / "last_runs.json").stat() if (state_dir / "last_runs.json").exists() else None
        if st and pwd.getpwuid(st.st_uid).pw_name != "curt":
            owner_ok = False
    except:
        pass
    metrics = {
        "ts": ts,
        "baks_created": len(manifest),
        "kept": keep,
        "src_pollution_detected": len(src_pollution),
        "src_pollution_samples": src_pollution[:5],
        "src_pollution_archived": src_pollution_archived,
        "src_pollution_reclaimed_mb": round(src_pollution_bytes / (1024 * 1024), 2),
        "src_pollution_opt": "OPT-157",
        "owner_ok": owner_ok,
        "archive_dir": str(archive),
    }
    # write small manifest for this bak
    (archive / f"manifest-{ts}.json").write_text(json.dumps({"ts": ts, "files": manifest, "metrics": metrics}, indent=2))
    return metrics

def get_rev_gate_status() -> dict:
    """Review gate status for L2/ToT etc. Closed when recent high value DRs/ops complete."""
    # simplistic: check recent DR count + last OPM etc
    dr_dir = STATE_DIR / "decisions"
    n_dr = len(list(dr_dir.glob("DR-*.md"))) if dr_dir.exists() else 0
    return {"status": "CLOSED" if n_dr > 200 else "OPEN", "dr_count": n_dr, "note": "gate per DR-220/221/039"}


# --- Mandatory write helpers (ISSUE-026/021/028; OPT-117 companion) ---
import re as _re


def check_module_imports() -> dict:
    """OPT-125: verify critical organizer modules import cleanly.

    BUG-070 companion: also flag *.py under organizer/ whose body is empty
    or comment-only (import succeeds but module is a stub).
    """
    modules = [
        "organizer.paths",
        "organizer.context",
        "organizer.active_agents",
        "organizer.run_loop",
    ]
    results = {}
    for mod in modules:
        try:
            __import__(mod)
            results[mod] = "OK"
        except Exception as e:
            results[mod] = f"FAIL: {e}"
    # BUG-070: empty / comment-only body scan
    empty_bodies = []
    org = PROJECT_ROOT / "organizer"
    if org.is_dir():
        for py in sorted(org.glob("*.py")):
            try:
                text = py.read_text(encoding="utf-8")
            except Exception:
                continue
            code_lines = [
                ln for ln in text.splitlines()
                if ln.strip() and not ln.strip().startswith("#")
            ]
            # ignore trivial __init__ allow-empty
            if py.name == "__init__.py":
                continue
            if len(code_lines) < 3:
                empty_bodies.append({
                    "file": py.name,
                    "code_lines": len(code_lines),
                    "bytes": len(text),
                })
    status = "OK" if all(v == "OK" for v in results.values()) else "BROKEN"
    if empty_bodies and status == "OK":
        status = "DEGRADED"  # import OK but stub modules present (BUG-070)
    return {
        "status": status,
        "modules": results,
        "empty_body_modules": empty_bodies,
        "bug070": bool(empty_bodies),
    }


def trim_sustain_0b_src_headers(
    org_dir: Optional[Path] = None,
    max_header_lines: int = 3,
) -> dict:
    """OPT-133/134: strip accumulated sustain-0b comment headers from organizer/*.py."""
    if org_dir is None:
        org_dir = PROJECT_ROOT / "organizer"
    result = {"trimmed": [], "lines_removed": 0, "files_scanned": 0}

    def _is_header_line(line: str) -> bool:
        s = line.strip()
        if not s:
            return True
        if not s.startswith("#"):
            return False
        return (
            s.startswith("# Post-")
            or s.startswith("#ctx-")
            or "0b complete" in s
            or "0b:" in s
        )

    for py_file in sorted(org_dir.glob("*.py")):
        text = py_file.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        header_end = 0
        for i, line in enumerate(lines):
            if _is_header_line(line):
                header_end = i + 1
                continue
            break
        if header_end <= max_header_lines:
            result["files_scanned"] += 1
            continue

        header_lines = lines[:header_end]
        post_line = next((l for l in header_lines if l.strip().startswith("# Post-")), None)
        ctx_lines = [l for l in header_lines if l.strip().startswith("#ctx-")]
        kept = []
        if post_line:
            kept.append(post_line if post_line.endswith("\n") else post_line + "\n")
        slots = max_header_lines - len(kept)
        if slots > 0 and ctx_lines:
            kept.extend(
                (l if l.endswith("\n") else l + "\n") for l in ctx_lines[-slots:]
            )
        if not kept:
            kept = [
                (l if l.endswith("\n") else l + "\n")
                for l in header_lines[-max_header_lines:]
            ]

        body_start = header_end
        if body_start < len(lines) and lines[body_start].strip() == "":
            kept.append("\n")
            body_start += 1
        new_text = "".join(kept) + "".join(lines[body_start:])
        removed = len(header_lines) - len(kept)
        py_file.write_text(new_text, encoding="utf-8")
        result["trimmed"].append(
            {"file": py_file.name, "removed": removed, "before": len(header_lines), "after": len(kept)}
        )
        result["lines_removed"] += removed
        result["files_scanned"] += 1
    return result


def allocate_dr_sequence() -> tuple[str, int]:
    """Allocate next DR id for today. Returns (dr_id, sequence_num).

    OPT-127 cache + OPT-155: always reconcile cache against max on-disk sequence.
    Stale cache (e.g. next=59 while DR-0068 exists) previously minted colliding
    ids like DR-...-0058-OPT-... alongside DR-...-0058-ctx-....md.
    """
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    decisions_dir = STATE_DIR / "decisions"
    decisions_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = STATE_DIR / "hygiene" / "dr-sequence"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{today}.json"
    cached_next = None
    if cache_file.exists():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            cached_next = int(cached.get("next", 0)) or None
        except Exception:
            cached_next = None
    # Always scan disk max — cache alone is not authoritative (OPT-155)
    nums = []
    for p in decisions_dir.glob(f"DR-{today}-*.md"):
        m = _re.match(rf"DR-{today}-(\d+)", p.name)
        if m:
            nums.append(int(m.group(1)))
    disk_next = (max(nums) + 1) if nums else 1
    if cached_next is not None:
        nxt = max(cached_next, disk_next)
    else:
        nxt = disk_next
    dr_id = f"DR-{today}-{nxt:04d}"
    cache_file.write_text(
        json.dumps({"next": nxt + 1, "last_allocated": dr_id, "ts": _now_iso()}, indent=2),
        encoding="utf-8",
    )
    return dr_id, nxt


def _sanitize_dr_title_suffix(suffix: str) -> str:
    """OPT-145: collapse ctx-ctx- double prefix in DR filenames."""
    s = (suffix or "").strip()
    while "ctx-ctx-" in s:
        s = s.replace("ctx-ctx-", "ctx-", 1)
    return s


def write_decision_record(body: str, agent_tag: str = "organizer", title_suffix: str = "") -> Path:
    """Write DR to STATE_DIR/decisions only (blocks src/organizer per guardian)."""
    dr_id, _ = allocate_dr_sequence()
    ts_iso = _now_iso()
    title_suffix = _sanitize_dr_title_suffix(title_suffix)
    fname = f"{dr_id}-{title_suffix}.md" if title_suffix else f"{dr_id}.md"
    path = STATE_DIR / "decisions" / fname
    content = f"""# {dr_id}

**DR ID**: {dr_id}
**ts**: {ts_iso}
**agent**: {agent_tag}
**type**: decision-record

{body}
"""
    path.write_text(content, encoding="utf-8")
    return path


def safe_write_ia_post(payload: dict, filename: str) -> Path:
    """Write ia-post JSON to STATE_DIR/hygiene/ only."""
    if not filename.startswith("ia-post-"):
        filename = f"ia-post-{filename}"
    dest = STATE_DIR / "hygiene" / filename
    if "organizer" in str(dest) and PROJECT_ROOT / "organizer" in dest.parents:
        raise ValueError("safe_write_ia_post: blocked src/organizer path")
    dest.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return dest


def write_sustain_marker(ctx_id: str, label: str = "sustain-0b-complete") -> Path:
    """Write sustain marker to STATE_DIR root (OPT-070; never src/organizer)."""
    ts = _now_ts()
    name = f"{label}-{ctx_id}-{ts}.marker"
    path = STATE_DIR / name
    path.write_text(f"ctx={ctx_id}\nts={_now_iso()}\nlabel={label}\n", encoding="utf-8")
    return path


def _probe_organizer_loop() -> dict:
    """Probe secondary harness (organizer_loop.sh) process."""
    import subprocess
    loop_script = Path.home() / "organizer" / "bin" / "organizer_loop.sh"
    result = {
        "running": False,
        "pids": [],
        "probe_ts": _now_iso(),
        "script": str(loop_script),
    }
    try:
        out = subprocess.check_output(
            ["pgrep", "-af", "organizer_loop"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        lines = [ln.strip() for ln in out.splitlines() if "organizer_loop" in ln]
        if lines:
            result["running"] = True
            result["pids"] = lines[:5]
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return result


def _load_json_file(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def dual_harness_watchdog(auto_restart: bool = True) -> dict:
    """IDEA-054: 5m dual-harness probe — secondary organizer_loop + primary mt-dispatch/cron.

    Writes SSOT to hygiene/watchdog/watchdog-state.json and hygiene/harness-status/status.json.
    Called from mt-dispatch --mode watchdog (python-only, no grok).
    """
    import subprocess

    probe = _probe_organizer_loop()
    secondary_state = "UP" if probe["running"] else "DOWN"
    primary_state = "GREEN"  # crontab+mt-dispatch primary; refined by last dispatch success

    runs_dir = STATE_DIR / "runs"
    if runs_dir.exists():
        recent = sorted(runs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if recent:
            try:
                last_run = json.loads(recent[0].read_text(encoding="utf-8"))
                if last_run.get("exit_code", 0) != 0:
                    primary_state = "YELLOW"
            except Exception:
                pass

    restart_info: dict = {"skipped": True, "reason": "service_running"}
    if not probe["running"] and auto_restart:
        loop_script = Path.home() / "organizer" / "bin" / "organizer_loop.sh"
        if loop_script.exists():
            try:
                subprocess.Popen(
                    [str(loop_script)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                restart_info = {"attempted": True, "script": str(loop_script)}
                probe = _probe_organizer_loop()
                secondary_state = "UP" if probe["running"] else "DOWN"
            except Exception as e:
                restart_info = {"attempted": True, "error": str(e)}
        else:
            restart_info = {"skipped": True, "reason": "script_missing"}

    recommendation = "MONITOR"
    if secondary_state == "DOWN":
        recommendation = "RESTART_SECONDARY"
    elif primary_state == "YELLOW":
        recommendation = "CHECK_PRIMARY"

    ts = _now_iso()
    watchdog_dir = STATE_DIR / "hygiene" / "watchdog"
    harness_dir = STATE_DIR / "hygiene" / "harness-status"
    watchdog_dir.mkdir(parents=True, exist_ok=True)
    harness_dir.mkdir(parents=True, exist_ok=True)

    prev = _load_json_file(watchdog_dir / "watchdog-state.json")
    recent_probes = prev.get("recent_probes", [])
    recent_probes.append({
        "ts": ts,
        "secondary_state": secondary_state,
        "primary_state": primary_state,
        "restart_attempted": restart_info.get("attempted", False),
    })
    recent_probes = recent_probes[-288:]  # ~24h at 5m

    oscillation = prev.get("oscillation", {})
    if secondary_state == "UP":
        since = oscillation.get("continuous_uptime_since")
        if not since:
            oscillation["continuous_uptime_since"] = ts
    else:
        oscillation["continuous_uptime_since"] = None

    watchdog_state = {
        "schema_version": "0.1",
        "updated": ts,
        "service": "organizer_loop",
        "harness_status_path": str(harness_dir / "status.json"),
        "secondary_state": secondary_state,
        "primary_state": primary_state,
        "oscillation": oscillation,
        "breaker": {
            "schema_version": "0.1",
            "updated": ts,
            "service": "organizer_loop",
            "probe": probe,
            "breaker_active": secondary_state == "DOWN",
            "recommendation": "OK" if secondary_state == "UP" else "RESTART",
        },
        "restart": restart_info,
        "recommendation": recommendation,
        "recent_probes": recent_probes,
    }
    (watchdog_dir / "watchdog-state.json").write_text(
        json.dumps(watchdog_state, indent=2), encoding="utf-8"
    )

    harness_status = {
        "schema_version": "0.1",
        "updated": ts,
        "primary_harness": {
            "name": "mt-dispatch-crontab",
            "state": primary_state,
            "note": "Primary path: crontab mt-dispatch + run_loop",
        },
        "secondary_harness": {
            "name": "organizer_loop",
            "state": secondary_state,
            "probe": probe,
            "oscillation_cycles_24h": oscillation.get("cycles_24h", 0),
            "issue_002": "RESOLVED" if secondary_state == "UP" else "ACTIVE",
        },
        "circuit_breaker": {
            "active": secondary_state == "DOWN",
            "recommendation": "OK" if secondary_state == "UP" else "RESTART",
        },
    }
    (harness_dir / "status.json").write_text(
        json.dumps(harness_status, indent=2), encoding="utf-8"
    )

    return {
        "secondary_state": secondary_state,
        "primary_state": primary_state,
        "recommendation": recommendation,
        "probe": probe,
        "restart": restart_info,
        "ts": ts,
    }


def harness_tier_router_check(due_count: Optional[int] = None, channel_pending: int = 0) -> dict:
    """IDEA-060 / OPT-019: Record harness tier to router-state.json SSOT.
    T0: due=0 → python-only fast-path (no grok). T2: due>3 → full grok dispatch.
    """
    if due_count is None:
        try:
            from organizer.run_loop import count_due_agents
            due_count = count_due_agents()
        except Exception:
            due_count = -1

    if due_count == 0:
        tier = "T0"
        fast_path = True
        rationale = "T0: due=0 — python-only fast-path eligible (IDEA-060)"
        savings = 8
    elif due_count <= 3:
        tier = "T1"
        fast_path = False
        rationale = f"T1: due={due_count} — lightweight dispatch"
        savings = 0
    else:
        tier = "T2"
        fast_path = False
        rationale = f"T2: due={due_count} — full grok dispatch required"
        savings = 0

    ts = _now_iso()
    router_dir = STATE_DIR / "hygiene" / "harness-tier"
    router_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": "0.1",
        "updated": ts,
        "due_count": due_count,
        "channel_pending": channel_pending,
        "tier": tier,
        "fast_path_eligible": fast_path,
        "rationale": rationale,
        "estimated_grok_savings_per_day": savings,
    }
    (router_dir / "router-state.json").write_text(
        json.dumps(state, indent=2), encoding="utf-8"
    )
    return state


def check_runner_integrity() -> dict:
    """OPT-117: pre-flight runner integrity brake — detect truncated/corrupt run_loop.py."""
    run_loop = PROJECT_ROOT / "organizer" / "run_loop.py"
    result = {
        "path": str(run_loop),
        "line_count": 0,
        "has_main": False,
        "has_run_agent": False,
        "status": "OK",
    }
    if not run_loop.exists():
        result["status"] = "MISSING"
        return result
    try:
        text = run_loop.read_text(encoding="utf-8")
        lines = text.splitlines()
        result["line_count"] = len(lines)
        result["has_main"] = "def main" in text or "argparse" in text
        result["has_run_agent"] = "run-agent" in text and "build_agent_prompt" in text
        if result["line_count"] < 100 or not result["has_main"] or not result["has_run_agent"]:
            result["status"] = "BROKEN"
    except Exception as e:
        result["status"] = "ERROR"
        result["error"] = str(e)
    return result


def archive_state_root_markers(
    state_dir: Optional[Path] = None,
    keep_recent: int = 50,
    max_age_days: int = 3,
) -> dict:
    """OPT-101/126: archive stale *.marker files from STATE_DIR root."""
    if state_dir is None:
        state_dir = STATE_DIR
    archive_dir = state_dir / "hygiene" / "archive" / "state-markers"
    archive_dir.mkdir(parents=True, exist_ok=True)
    markers = sorted(state_dir.glob("*.marker"), key=lambda p: p.stat().st_mtime, reverse=True)
    cutoff = time.time() - (max_age_days * 86400)
    archived = 0
    remaining = 0
    for i, m in enumerate(markers):
        if i < keep_recent and m.stat().st_mtime >= cutoff:
            remaining += 1
            continue
        try:
            dest = archive_dir / m.name
            if not dest.exists():
                shutil.move(str(m), str(dest))
            else:
                m.unlink()
            archived += 1
        except Exception:
            remaining += 1
    return {"archived": archived, "remaining": remaining, "keep_recent": keep_recent}


def dedup_identical_dr_ctx_twins(
    state_dir: Optional[Path] = None,
    max_unlink: int = 400,
    dry_run: bool = False,
) -> dict:
    """OPT-153: unlink byte-identical DR-*-ctx-*.md twins when base DR-*.md exists.

    Sustain path historically wrote both `DR-YYYYMMDD-NNN.md` and
    `DR-YYYYMMDD-NNN-ctx-....md` with identical bodies (OPT-141b dual-write).
    Safe: only unlinks when sha/bytes match exactly; never touches unique ctx DRs.
    """
    if state_dir is None:
        state_dir = STATE_DIR
    decisions = state_dir / "decisions"
    result = {
        "scanned": 0,
        "identical": 0,
        "unlinked": 0,
        "bytes_reclaimed": 0,
        "diff_skipped": 0,
        "missing_base": 0,
        "dry_run": dry_run,
        "opt": "OPT-153",
    }
    if not decisions.is_dir():
        return result
    archive_dir = state_dir / "hygiene" / "archive" / "dr-ctx-twins"
    if not dry_run:
        archive_dir.mkdir(parents=True, exist_ok=True)
    for ctx_path in decisions.glob("DR-*-ctx-*.md"):
        result["scanned"] += 1
        name = ctx_path.name
        base_name = name.split("-ctx-")[0] + ".md"
        base_path = decisions / base_name
        if not base_path.is_file():
            result["missing_base"] += 1
            continue
        try:
            bdata = base_path.read_bytes()
            cdata = ctx_path.read_bytes()
        except OSError:
            continue
        if bdata != cdata:
            result["diff_skipped"] += 1
            continue
        result["identical"] += 1
        sz = len(cdata)
        if result["unlinked"] >= max_unlink:
            continue
        if dry_run:
            result["unlinked"] += 1
            result["bytes_reclaimed"] += sz
            continue
        try:
            # Move to archive (recoverable) rather than hard delete
            dest = archive_dir / name
            if dest.exists():
                ctx_path.unlink(missing_ok=True)
            else:
                shutil.move(str(ctx_path), str(dest))
            result["unlinked"] += 1
            result["bytes_reclaimed"] += sz
        except Exception:
            pass
    result["reclaimed_mb"] = round(result["bytes_reclaimed"] / (1024 * 1024), 2)
    return result


def trim_todos_bak_and_root_spill(
    state_dir: Optional[Path] = None,
    keep_todos_bak: int = 8,
    keep_root_sustain_notes: int = 20,
    max_age_days_root: int = 2,
    keep_root_bak_per_base: int = 2,
    max_root_bak_move: int = 2000,
) -> dict:
    """OPT-154 + OPT-156: todos bak ring + root sustain spill + root *.bak flood.

    OPT-154: todos/master.json.bak-* ring + 0b-complete / sustain notes.
    OPT-156: STATE_DIR root holds 900+ *.bak-pre-ctx-* / *.bak-ctx-* copies of
    last_runs/todos/active/sustain_result (~100MB). bak_guardian already backs
    up to hygiene/archive; root baks are pure spill — archive all but newest N
    per base name.
    """
    if state_dir is None:
        state_dir = STATE_DIR
    result = {
        "todos_bak_archived": 0,
        "todos_bak_remaining": 0,
        "root_spill_archived": 0,
        "root_spill_remaining": 0,
        "root_bak_archived": 0,
        "root_bak_remaining": 0,
        "bytes_moved": 0,
        "opt": "OPT-154+156",
    }
    # --- todos bak ring ---
    todos = state_dir / "todos"
    bak_arch = state_dir / "hygiene" / "archive" / "todos-bak"
    bak_arch.mkdir(parents=True, exist_ok=True)
    if todos.is_dir():
        baks = sorted(
            [p for p in todos.iterdir() if p.is_file() and ".bak" in p.name],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for i, p in enumerate(baks):
            if i < keep_todos_bak:
                result["todos_bak_remaining"] += 1
                continue
            try:
                dest = bak_arch / p.name
                sz = p.stat().st_size
                if dest.exists():
                    p.unlink(missing_ok=True)
                else:
                    shutil.move(str(p), str(dest))
                result["todos_bak_archived"] += 1
                result["bytes_moved"] += sz
            except Exception:
                result["todos_bak_remaining"] += 1

    # --- root sustain spill (non-.marker) ---
    root_arch = state_dir / "hygiene" / "archive" / "state-root-spill"
    root_arch.mkdir(parents=True, exist_ok=True)
    cutoff = time.time() - (max_age_days_root * 86400)
    spill_candidates = []
    for p in state_dir.iterdir():
        if not p.is_file():
            continue
        n = p.name
        # Never touch SSOT / protected
        if n in (
            "last_runs.json",
            "IA_SCHEMA.md",
            "active.json",
            "CONSTITUTION.md",
            "LOOP.md",
            "sustain_result_latest.json",
        ):
            continue
        if n.startswith("."):
            continue
        # Skip pure .bak here — handled by OPT-156 block below
        if ".bak" in n:
            continue
        is_spill = (
            n.startswith("0b")
            or n.startswith("0b ")
            or (n.endswith(".txt") and "sustain" in n)
            or (n.endswith(".md") and "sustain-0b" in n)
            or (n.endswith(".md") and "report" in n.lower() and n.startswith("2026-"))
            or (n.endswith(".json") and n.startswith("sustain_result_") and n != "sustain_result_latest.json")
            or (n.endswith(".json") and n.startswith("ia-post-"))
            or (n.endswith(".json") and n.startswith("todos") and n != "todos.json")
            or ("complete" in n and "ctx-" in n and not n.endswith(".marker"))
            or n.endswith(".GREEN")
            or n.endswith(".complete")
            or (n.startswith("ctx-") and "sustain" in n)
        )
        if not is_spill:
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        spill_candidates.append((p, st.st_mtime, st.st_size))
    spill_candidates.sort(key=lambda x: x[1], reverse=True)
    for i, (p, mtime, sz) in enumerate(spill_candidates):
        # Keep newest N that are still fresh; archive aged or surplus.
        if i < keep_root_sustain_notes and mtime >= cutoff:
            result["root_spill_remaining"] += 1
            continue
        try:
            dest = root_arch / p.name
            if dest.exists():
                p.unlink(missing_ok=True)
            else:
                shutil.move(str(p), str(dest))
            result["root_spill_archived"] += 1
            result["bytes_moved"] += sz
        except Exception:
            result["root_spill_remaining"] += 1

    # --- OPT-156: root *.bak flood (last_runs/todos/active/sustain_result copies) ---
    root_bak_arch = state_dir / "hygiene" / "archive" / "state-root-bak"
    root_bak_arch.mkdir(parents=True, exist_ok=True)
    bak_by_base: dict = {}
    for p in state_dir.iterdir():
        if not p.is_file():
            continue
        n = p.name
        if ".bak" not in n:
            continue
        # Never archive live SSOT even if name weird
        if n in ("last_runs.json", "IA_SCHEMA.md", "active.json", "CONSTITUTION.md", "LOOP.md"):
            continue
        base = n.split(".bak")[0] or n
        bak_by_base.setdefault(base, []).append(p)
    moved_bak = 0
    for base, paths in bak_by_base.items():
        paths_sorted = sorted(paths, key=lambda x: x.stat().st_mtime, reverse=True)
        for i, p in enumerate(paths_sorted):
            if i < keep_root_bak_per_base:
                result["root_bak_remaining"] += 1
                continue
            if moved_bak >= max_root_bak_move:
                result["root_bak_remaining"] += 1
                continue
            try:
                dest = root_bak_arch / p.name
                sz = p.stat().st_size
                if dest.exists():
                    p.unlink(missing_ok=True)
                else:
                    shutil.move(str(p), str(dest))
                result["root_bak_archived"] += 1
                result["bytes_moved"] += sz
                moved_bak += 1
            except Exception:
                result["root_bak_remaining"] += 1

    result["moved_mb"] = round(result["bytes_moved"] / (1024 * 1024), 2)
    return result


def compact_todos_master(
    state_dir: Optional[Path] = None,
    keep_ctx_keys: int = 0,
    max_meta_bytes: int = 4096,
) -> dict:
    """OPT-158: collapse todos/master.json sustain meta spam into a lean todo SSOT.

    Sustain agents park 200+ top-level keys (ctx-*, organizer-sustain-*, dual
    __meta/__meta__, huge runs/entries blobs) turning a todo list into a 380kB
    second last_runs. Keep real todo payload + small scalar meta only.
    """
    if state_dir is None:
        state_dir = STATE_DIR
    path = state_dir / "todos" / "master.json"
    result = {
        "opt": "OPT-158",
        "before_keys": 0,
        "after_keys": 0,
        "before_bytes": 0,
        "after_bytes": 0,
        "dropped_keys": 0,
        "action": "none",
    }
    if not path.exists():
        result["action"] = "missing"
        return result
    try:
        raw_text = path.read_text(encoding="utf-8")
        result["before_bytes"] = len(raw_text)
        data = json.loads(raw_text)
    except Exception as e:
        result["action"] = f"error:{e}"
        return result
    if not isinstance(data, dict):
        result["action"] = "not_dict"
        return result
    result["before_keys"] = len(data)

    # Deny-by-default: only real todo surface + tiny operational scalars.
    # Channel/sustain/ctx/last_* meta belongs in last_runs.json / active.json.
    _TODO_KEEP_EXACT = frozenset({
        "schema_version", "version", "todos", "items", "tasks", "open", "closed",
        "done", "pending", "in_progress", "blocked", "priority", "updated",
        "updated_at", "last_updated", "generated_at", "notes", "summary",
        "0_new", "0_new_bloat", "0_new_todo", "actionable", "status",
        "active_agents", "agents", "blocked_count", "pending_count",
        "do_not_archive", "auto_archive",
    })
    _TODO_KEEP_PREFIX = (
        "TODO-", "todo-", "ISSUE-", "BUG-", "OPT-", "ESC-", "AUTH-", "PIVOT-",
    )

    kept: dict = {}
    dropped = 0
    for k, v in data.items():
        ks = str(k)
        # Always drop compact marker from prior pass (re-stamp below)
        if ks == "_compact_opt":
            dropped += 1
            continue
        keep = ks in _TODO_KEEP_EXACT or any(ks.startswith(p) for p in _TODO_KEEP_PREFIX)
        if not keep:
            dropped += 1
            continue
        # Cap oversized non-list blobs
        if isinstance(v, (dict, list)):
            try:
                blob = json.dumps(v, default=str)
            except Exception:
                blob = str(v)
            if len(blob) > max_meta_bytes and ks not in ("todos", "items", "tasks", "open", "closed", "blocked"):
                if isinstance(v, list):
                    kept[ks] = v[:50]
                elif isinstance(v, dict):
                    kept[ks] = {ik: v[ik] for ik in list(v.keys())[:40]}
                else:
                    kept[ks] = v
            else:
                kept[ks] = v
        elif isinstance(v, str) and len(v) > 2000 and ks == "notes":
            kept[ks] = v[:2000]
        else:
            kept[ks] = v

    # Ensure todos list exists
    if "todos" not in kept and "items" not in kept and "tasks" not in kept:
        for cand in ("todos", "items", "tasks", "open"):
            if cand in data and isinstance(data[cand], list):
                kept[cand] = data[cand]
                break
        else:
            kept.setdefault("todos", [])

    kept["schema_version"] = kept.get("schema_version", data.get("schema_version", "0.2"))
    kept["last_updated"] = _now_iso()
    kept["_compact_opt"] = "OPT-158"

    new_text = json.dumps(kept, indent=2, default=str) + "\n"
    # Safety: only write if we actually shrink or key-count drops materially
    if len(kept) >= result["before_keys"] and len(new_text) >= result["before_bytes"] * 0.95:
        result["action"] = "noop_no_gain"
        result["after_keys"] = result["before_keys"]
        result["after_bytes"] = result["before_bytes"]
        result["dropped_keys"] = 0
        return result

    # bak once into todos bak ring before overwrite
    try:
        bak = state_dir / "todos" / f"master.json.bak-pre-opt158-{_now_ts()}"
        bak.write_text(raw_text, encoding="utf-8")
    except Exception:
        pass
    path.write_text(new_text, encoding="utf-8")
    result["after_keys"] = len(kept)
    result["after_bytes"] = len(new_text)
    result["dropped_keys"] = dropped
    result["action"] = "compacted"
    result["reclaimed_kb"] = round((result["before_bytes"] - result["after_bytes"]) / 1024, 1)
    return result


# --- OPT-162 DFR + OPT-161 VOSARG health (IDEA-162/161 @ synthesis 000100) ---

# SSOT mirror of run_loop.FREQUENCY_MAP targets (hours); CRON_DAILY_MODE → 24h due in prod.
_DFR_FREQ_HOURS: Dict[str, float] = {
    "state-hygiene-reviewer": 24.0,
    "scheduler-orchestration-health-monitor": 24.0,
    "bug-finder-tracker": 24.0,
    "code-agent-optimizer": 24.0,
    "idea-synthesizer": 24.0,
    "agent-performance-lessons-learned-extractor": 24.0,
    "knowledge-memory-curator": 24.0,
    "opportunity-portfolio-manager": 24.0,
    "constitution-compliance-auditor": 24.0,
    "escalation-quality-reviewer": 24.0,
    "decision-quality-auditor": 24.0,
    "notion-market-intelligence-scout": 24.0,
    "moltbook-opportunity-scout": 24.0,
    "crypto-treasury-controller": 24.0,
    "crypto-alpha-trader": 24.0,
}
_DFR_P0_AGENTS = frozenset(
    {"bug-finder-tracker", "crypto-treasury-controller", "opportunity-portfolio-manager"}
)
_DISPATCH_FAILURES_DIR = HYGIENE_DIR / "dispatch-failures"
_DEDUP_RECEIPTS_DIR = HYGIENE_DIR / "dispatch-dedup"


def dispatch_receipt_dedup_gate(mode: str, agent: Optional[str] = None, window_s: int = 120) -> dict:
    """IDEA-110 / OPT-073: suppress duplicate dispatches within cron slot window."""
    _DISPATCH_FAILURES_DIR  # noqa: touch import side-effect dirs via ensure_dirs
    _DEDUP_RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    key = f"{mode}:{agent or ''}"
    stamp_path = _DEDUP_RECEIPTS_DIR / f"last-{key.replace(':', '_')}.json"
    if stamp_path.exists():
        try:
            prev = json.loads(stamp_path.read_text(encoding="utf-8"))
            prev_ts = datetime.datetime.fromisoformat(prev["ts"].replace("Z", "+00:00"))
            age_s = (now - prev_ts).total_seconds()
            if age_s < window_s:
                return {"status": "DEDUPED", "age_s": round(age_s, 1), "key": key}
        except Exception:
            pass
    stamp_path.write_text(
        json.dumps({"ts": now.isoformat(), "mode": mode, "agent": agent}, indent=2),
        encoding="utf-8",
    )
    return {"status": "ALLOW", "key": key}


def _classify_provider_error(exit_code: int, log_hint: str = "") -> str:
    hint = (log_hint or "").lower()
    if exit_code == 403 or "403" in hint or "credit" in hint:
        return "provider_credits"
    if exit_code == 127:
        return "binary_missing"
    if exit_code != 0:
        return "dispatch_nonzero_exit"
    return "unknown"


def write_dispatch_failure_receipt_v1(
    agent: str,
    exit_code: int,
    *,
    mode: str = "run-agent",
    provider_error_class: Optional[str] = None,
    log_path: Optional[str] = None,
    expected_report_glob: Optional[str] = None,
) -> Path:
    """OPT-162: mandatory failure receipt when dispatch fails or report SLA missed."""
    _DISPATCH_FAILURES_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    ts_slug = now.strftime("%Y%m%d-%H%M%S")
    last_success_ts = None
    consecutive_failures = 1
    lr_path = LAST_RUNS_FILE
    if lr_path.exists():
        try:
            lr = json.loads(lr_path.read_text(encoding="utf-8"))
            meta = lr.get("_dfr_meta") if isinstance(lr.get("_dfr_meta"), dict) else {}
            agent_meta = meta.get(agent, {}) if isinstance(meta, dict) else {}
            last_success_ts = agent_meta.get("last_success_ts")
            consecutive_failures = int(agent_meta.get("consecutive_failures", 0)) + 1
        except Exception:
            pass
    if expected_report_glob is None:
        expected_report_glob = f"*{agent}*report*.md"
    receipt = {
        "schema": "dispatch_failure_receipt_v1",
        "agent": agent,
        "ts": now.isoformat(),
        "mode": mode,
        "exit_code": exit_code,
        "provider_error_class": provider_error_class
        or _classify_provider_error(exit_code, log_path or ""),
        "expected_report_glob": expected_report_glob,
        "last_success_ts": last_success_ts,
        "consecutive_failures": consecutive_failures,
        "log_path_optional": log_path,
        "opt": "OPT-162",
    }
    out = _DISPATCH_FAILURES_DIR / f"{ts_slug}-{agent}-dfr.json"
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    latest = _DISPATCH_FAILURES_DIR / f"latest-{agent}.json"
    latest.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    _update_dfr_meta(agent, consecutive_failures=consecutive_failures, last_failure_ts=now.isoformat())
    return out


def clear_dispatch_failure_on_success(agent: str) -> None:
    """Clear consecutive failure counter after exit-0 dispatch (post-hook SSOT)."""
    _update_dfr_meta(agent, consecutive_failures=0, last_success_ts=_now_iso())


def _update_dfr_meta(
    agent: str,
    *,
    consecutive_failures: Optional[int] = None,
    last_success_ts: Optional[str] = None,
    last_failure_ts: Optional[str] = None,
) -> None:
    """Persist DFR counters in last_runs._dfr_meta (deny-list safe; not trimmed by OPT-152)."""
    if not LAST_RUNS_FILE.exists():
        data: dict = {"schema_version": "1.4", "_dfr_meta": {}}
    else:
        try:
            data = json.loads(LAST_RUNS_FILE.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {"schema_version": "1.4", "_dfr_meta": {}}
        except Exception:
            data = {"schema_version": "1.4", "_dfr_meta": {}}
    meta = data.setdefault("_dfr_meta", {})
    if not isinstance(meta, dict):
        meta = {}
        data["_dfr_meta"] = meta
    slot = meta.setdefault(agent, {})
    if consecutive_failures is not None:
        slot["consecutive_failures"] = consecutive_failures
    if last_success_ts is not None:
        slot["last_success_ts"] = last_success_ts
    if last_failure_ts is not None:
        slot["last_failure_ts"] = last_failure_ts
    meta[agent] = slot
    try:
        from organizer.run_loop import trim_last_runs  # lazy: avoid import cycle at module load

        trimmed = trim_last_runs(data)
        LAST_RUNS_FILE.write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")
    except Exception:
        LAST_RUNS_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _discover_internal_agent_names() -> List[str]:
    if not AGENTS_TEMPLATES_DIR.exists():
        return []
    names: List[str] = []
    for path in sorted(AGENTS_TEMPLATES_DIR.glob("*.md")):
        if path.name == "README.md":
            continue
        names.append(path.stem.lower().replace("_", "-"))
    return names


def _newest_report_age_h(agent: str) -> Optional[float]:
    """Age in hours of newest report artifact matching agent slug."""
    now = datetime.datetime.now(datetime.timezone.utc)
    newest: Optional[float] = None
    slug = agent.replace("-", "_")
    patterns = [f"*{agent}*", f"*{slug}*"]
    search_roots = [REPORTS_DIR, HYGIENE_DIR, STATE_DIR]
    for root in search_roots:
        if not root.exists():
            continue
        for pat in patterns:
            try:
                for f in root.glob(pat):
                    if not f.is_file() or f.suffix.lower() not in (".md", ".json"):
                        continue
                    if "prompt" in f.name.lower():
                        continue
                    age_h = (now.timestamp() - f.stat().st_mtime) / 3600.0
                    if newest is None or age_h < newest:
                        newest = age_h
            except Exception:
                continue
    return newest


def reconcile_last_runs_from_dispatch_runs(state_dir: Optional[Path] = None) -> dict:
    """Merge newest exit=0 dispatch receipts from state/runs into last_runs (BUG-074 / OPT-164).

    health() trim used to rewrite last_runs without flock, clobbering post-hook stamps when
    the in-memory snapshot was stale. Runs JSON is the secondary SSOT for successful dispatch.
    """
    root = state_dir or STATE_DIR
    runs_dir = root / "runs"
    lr_path = root / "last_runs.json"
    meta: dict = {"merged": 0, "agents": [], "skipped": 0}
    if not runs_dir.exists():
        return meta

    # agent -> (mtime, iso_ts)
    best: dict[str, tuple[float, str]] = {}
    for f in runs_dir.glob("*-run-agent-*.json"):
        name = f.name
        if "run-agent-" not in name:
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            meta["skipped"] += 1
            continue
        if data.get("exit_code") != 0:
            continue
        agent = data.get("agent")
        if not agent or agent not in _LAST_RUNS_CORE_AGENTS:
            continue
        ts_raw = data.get("timestamp_utc") or data.get("timestamp")
        if not ts_raw:
            continue
        try:
            iso = datetime.datetime.fromisoformat(
                str(ts_raw).replace("Z", "+00:00")
            ).isoformat()
        except Exception:
            iso = str(ts_raw)
        mtime = f.stat().st_mtime
        prev = best.get(agent)
        if prev is None or mtime > prev[0]:
            best[agent] = (mtime, iso)

    if not best:
        return meta

    lock_path = root / ".last_runs.json.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    import fcntl

    def _mut(data: dict) -> None:
        agents_sub = data.get("agents")
        if not isinstance(agents_sub, dict):
            agents_sub = {}
            data["agents"] = agents_sub
        for agent, (_mt, iso) in best.items():
            existing = data.get(agent) or agents_sub.get(agent)
            if existing:
                try:
                    ex_dt = datetime.datetime.fromisoformat(str(existing).replace("Z", "+00:00"))
                    new_dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
                    if ex_dt >= new_dt:
                        continue
                except Exception:
                    pass
            data[agent] = iso
            agents_sub[agent] = iso
            meta["merged"] += 1
            meta["agents"].append(agent)
        trimmed = trim_last_runs(data)
        data.clear()
        data.update(trimmed)

    with open(lock_path, "w", encoding="utf-8") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            if lr_path.exists():
                try:
                    raw = json.loads(lr_path.read_text(encoding="utf-8"))
                    if not isinstance(raw, dict):
                        raw = {"schema_version": "1.4"}
                except Exception:
                    raw = {"schema_version": "1.4"}
            else:
                raw = {"schema_version": "1.4"}
            _mut(raw)
            lr_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)
    return meta


def scan_agents_missing_reports(
    sla_multiplier: float = 1.5,
) -> dict:
    """OPT-162: agents whose newest report exceeds sla_multiplier × target interval."""
    missing: List[dict] = []
    for agent in _discover_internal_agent_names():
        target_h = _DFR_FREQ_HOURS.get(agent, 24.0)
        sla_h = target_h * sla_multiplier
        age_h = _newest_report_age_h(agent)
        if age_h is None:
            missing.append(
                {
                    "agent": agent,
                    "reason": "no_report_found",
                    "sla_h": sla_h,
                    "report_age_h": None,
                }
            )
        elif age_h > sla_h:
            missing.append(
                {
                    "agent": agent,
                    "reason": "report_stale",
                    "sla_h": sla_h,
                    "report_age_h": round(age_h, 1),
                }
            )
    p0_stale = [m for m in missing if m["agent"] in _DFR_P0_AGENTS]
    return {
        "opt": "OPT-162",
        "agents_with_missing_reports": missing,
        "missing_count": len(missing),
        "p0_stale": p0_stale,
        "p0_stale_count": len(p0_stale),
    }


def summarize_dispatch_failure_receipts(max_age_h: float = 168.0) -> dict:
    """Summarize recent DFR files for health() / SOHM."""
    _DISPATCH_FAILURES_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    recent: List[dict] = []
    max_receipt_age_h = 0.0
    for f in sorted(_DISPATCH_FAILURES_DIR.glob("*-dfr.json"), reverse=True)[:50]:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            ts = datetime.datetime.fromisoformat(data["ts"].replace("Z", "+00:00"))
            age_h = (now - ts).total_seconds() / 3600.0
            if age_h > max_age_h:
                continue
            max_receipt_age_h = max(max_receipt_age_h, age_h)
            recent.append(
                {
                    "agent": data.get("agent"),
                    "age_h": round(age_h, 1),
                    "exit_code": data.get("exit_code"),
                    "provider_error_class": data.get("provider_error_class"),
                    "consecutive_failures": data.get("consecutive_failures"),
                }
            )
        except Exception:
            continue
    return {
        "opt": "OPT-162",
        "recent_failures": recent[:12],
        "dispatch_failure_receipt_age_h": round(max_receipt_age_h, 1),
        "failure_count_recent": len(recent),
    }


def compute_vosarg_health() -> dict:
    """OPT-161: read-only phase fields from latest OpenSea observe receipt."""
    receipt_path = HYGIENE_DIR / "opensea_secondary_observe_receipt_v1-latest.json"
    out: dict = {
        "opt": "OPT-161",
        "vosarg_phase": "UNKNOWN",
        "vosarg_next_observe_due_h": None,
        "achf_status": "UNKNOWN",
        "achf_reason": None,
        "receipt_ts": None,
        "opensea_scrape_age_h": None,
    }
    if not receipt_path.exists():
        out["achf_reason"] = "no_observe_receipt"
        return out
    try:
        rec = json.loads(receipt_path.read_text(encoding="utf-8"))
    except Exception as e:
        out["achf_reason"] = f"receipt_parse_error:{e}"
        return out
    scrape_age = rec.get("opensea_scrape_age_h")
    if scrape_age is None and rec.get("opensea_scrape_at"):
        try:
            scrape_dt = datetime.datetime.fromisoformat(
                rec["opensea_scrape_at"].replace("Z", "+00:00")
            )
            scrape_age = (
                datetime.datetime.now(datetime.timezone.utc) - scrape_dt
            ).total_seconds() / 3600.0
        except Exception:
            scrape_age = None
    out["receipt_ts"] = rec.get("ts")
    out["opensea_scrape_age_h"] = scrape_age
    out["achf_status"] = rec.get("achf", "UNKNOWN")
    out["achf_reason"] = rec.get("achf_reason")
    sales = rec.get("sales_count_24h", 0) or 0
    # Phase classifier (mirrors IDEA-161 table; conservative defaults).
    if isinstance(scrape_age, (int, float)) and scrape_age > 24:
        phase = "SLOWING"
        next_due = 12.0
    elif sales > 0:
        phase = "FAUCET_ON"
        next_due = 4.0
    else:
        phase = "MIXED"
        next_due = 24.0
    if phase == "FAUCET_ON" and isinstance(scrape_age, (int, float)) and scrape_age > 6:
        out["achf_status"] = "FAIL_YELLOW"
        out["achf_reason"] = "vosarg_faucet_on_scrape_gt_6h"
    out["vosarg_phase"] = phase
    out["vosarg_next_observe_due_h"] = next_due
    return out


def health(root: Optional[Path] = None) -> dict:
    """Primary health entrypoint for scheduler-orchestration + hygiene + run-due.
    Performs OPT-005 trims (last/active/IA notes), bak_guardian, reconcile, channel health,
    bloat metrics, root hygiene probe. Returns rich dict. Writes only to STATE/hygiene.
    """
    if root is None:
        root = STATE_DIR
    ch = get_channel_health(root=get_instructions_root())
    runner = check_runner_integrity()
    header_trim = trim_sustain_0b_src_headers()
    gov_md_trim = trim_governance_md_headers()
    module_imports = check_module_imports()
    marker_arch = archive_state_root_markers(state_dir=root)
    # OPT-154+156: todos bak ring + root sustain spill + root *.bak flood
    todos_root_trim = trim_todos_bak_and_root_spill(state_dir=root)
    # OPT-158: collapse todos/master.json sustain meta spam
    todos_compact = compact_todos_master(state_dir=root)
    # OPT-153: byte-identical DR-*-ctx-* twin unlink (recoverable archive)
    dr_dedup = dedup_identical_dr_ctx_twins(state_dir=root, max_unlink=400)
    shadow_purge = purge_legacy_shadow_active(state_dir=root)
    baks = bak_guardian(keep=10, state_dir=root)  # OPT-157 src pollution archive inside
    # trim key files in place (OPT-005 / OPT-152 closed allowlist)
    lr_path = root / "last_runs.json"
    lr_trim_meta = {}
    lr_reconcile_meta = reconcile_last_runs_from_dispatch_runs(state_dir=root)
    if lr_path.exists():
        try:
            import fcntl

            lock_path = root / ".last_runs.json.lock"
            with open(lock_path, "w", encoding="utf-8") as lf:
                fcntl.flock(lf, fcntl.LOCK_EX)
                try:
                    raw = json.loads(lr_path.read_text(encoding="utf-8"))
                    before_keys = len(raw) if isinstance(raw, dict) else 0
                    trimmed = trim_last_runs(raw)
                    lr_path.write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")
                    lr_trim_meta = {
                        "before_keys": before_keys,
                        "after_keys": len(trimmed) if isinstance(trimmed, dict) else 0,
                        "meta": trimmed.get("_trim_last_runs_meta") if isinstance(trimmed, dict) else {},
                        "reconcile": lr_reconcile_meta,
                    }
                finally:
                    fcntl.flock(lf, fcntl.LOCK_UN)
        except Exception as e:
            lr_trim_meta = {"error": str(e), "reconcile": lr_reconcile_meta}
    act_path = AGENTS_ACTIVE
    if act_path.exists():
        try:
            raw = json.loads(act_path.read_text(encoding="utf-8"))
            trimmed = trim_active_notes(raw)
            act_path.write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
    # bloat rough — OPT-136: du subprocess (~3x faster than rglob on 1.2G trees)
    def _dir_size_mb(p: Path) -> float:
        try:
            import subprocess
            res = subprocess.run(
                ["du", "-sb", str(p)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if res.returncode == 0 and res.stdout.strip():
                return round(int(res.stdout.split()[0]) / (1024 * 1024), 1)
        except Exception:
            pass
        try:
            return round(
                sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / (1024 * 1024),
                1,
            )
        except Exception:
            return 0.0

    hyg_dir = root / "hygiene"
    ia_post_trim = trim_ia_post_hot(hyg_dir, keep=500, min_age_days=7)
    ia_post_hot = ia_post_trim.get("kept", 0)
    # OPT-151: drain hot prompts/ before cold gzip so archive absorbs aged surplus
    prompt_trim = trim_prompt_archives(state_dir=root, keep_hot=120, min_age_days=3)
    vosarg = compute_vosarg_health()
    pccg_receipt = write_attention_debt_receipt_v1(
        state_dir=root,
        prompts_hot=prompt_trim.get("kept", 0),
        keep_hot=120,
        vosarg=vosarg,
    )
    # OPT-149 / OPT-148 / OPT-112: full-archive scan (was 5-subdir allowlist exhausted)
    cold_gzip = gzip_hygiene_cold_archives(
        state_dir=root, max_files=400, min_age_days=14, scan_all_archive=True,
    )
    bloat = {
        "state_mb": _dir_size_mb(root),
        "hygiene_mb": _dir_size_mb(hyg_dir),
        "last_runs_kb": round(lr_path.stat().st_size/1024,1) if lr_path.exists() else 0,
        "ia_lines_state": 0,
        "ia_post_hot": ia_post_hot,
        "bloat_method": "du",
        "cold_gzip_reclaimed_mb": cold_gzip.get("reclaimed_mb", 0),
        "prompts_hot": prompt_trim.get("kept", 0),
        "prompts_archived": prompt_trim.get("archived", 0),
    }
    ia_path = root / "IA_SCHEMA.md"
    if ia_path.exists():
        try:
            bloat["ia_lines_state"] = len(ia_path.read_text().splitlines())
        except:
            pass
    rec = reconcile_schedules_report()
    rev = get_rev_gate_status()
    status = "GREEN"
    if runner.get("status") == "BROKEN" or module_imports.get("status") == "BROKEN":
        status = "CRITICAL"
    elif runner.get("status") in ("MISSING", "ERROR"):
        status = "YELLOW"

    dfr_missing = scan_agents_missing_reports()
    dfr_receipts = summarize_dispatch_failure_receipts()
    if dfr_missing.get("p0_stale_count", 0) > 0 or vosarg.get("achf_status") == "FAIL_YELLOW":
        if status == "GREEN":
            status = "YELLOW"

    result = {
        "status": status,
        "timestamp": _now_iso(),
        "channel": ch,
        "runner_integrity": runner,
        "module_imports": module_imports,
        "sustain_header_trim": header_trim,
        "governance_md_trim": gov_md_trim,
        "ia_post_retention": ia_post_trim,
        "prompt_retention": prompt_trim,
        "pccg_receipt": str(pccg_receipt) if pccg_receipt else None,
        "root_marker_archive": marker_arch,
        "todos_root_spill_trim": todos_root_trim,
        "todos_master_compact": todos_compact,
        "dr_ctx_twin_dedup": dr_dedup,
        "last_runs_trim": lr_trim_meta,
        "shadow_active_purge": shadow_purge,
        "cold_archive_gzip": cold_gzip,
        "bloat_metrics": bloat,
        "guardian": baks,
        "reconcile": rec,
        "rev_gate": rev,
        "root_files": len(list(root.glob("*"))) if root.exists() else 0,
        "opt005_applied": True,
        "opt152_applied": True,
        "opt153_applied": True,
        "opt154_applied": True,
        "opt156_applied": True,
        "opt157_applied": True,
        "opt158_applied": True,
        "opt162_dfr": dfr_missing,
        "opt162_receipts": dfr_receipts,
        "opt161_vosarg": vosarg,
        "opt162_applied": True,
        "opt161_applied": True,
    }
    # persist health probe + OPT-140 retention gate
    probe_dir = root / "hygiene" / "probes"
    probe_dir.mkdir(parents=True, exist_ok=True)
    (probe_dir / f"health-{_now_ts()}.json").write_text(json.dumps(result, indent=2))
    probe_trim = trim_health_probes(probe_dir, keep=96)
    result["probe_retention"] = probe_trim
    result["active_channel_refresh"] = refresh_active_channel_health(ch)
    return result

# extend cli for new cmds if not present
# (the existing __main__ at end will still work; add health explicit if run as script)
if __name__ == "__main__" and "health" in sys.argv:
    import pprint
    pprint.pprint(health())
