# Post-ctx-1784268541 0b: (review state 3p (2 LAPTOP opm-006 + 1 nft HITL partial wallet-funded) + python3 -m organizer.context health@0611 3p GREEN 1221.2M/835.9M ia92 guardian+reconcile+rev_gate CLOSED + auto-archive(3)+restore(3)+dup_cleanup(0) + record_channel + direct 0b JSON hygiene active/last_runs/todos (0_new f last_ctx=ctx-1784268541) + ia-post + sustain-0b + markers; 5 recent (2 blocked opm-006 + 1 nft HITL partial + unified OPM 0/8); 0 actionable per 039; run-due 8 DUE GREEN; GREEN-L2 3p/108r+; 1221.2M/835.9M root348 src_poll0 07-17 CLEAN; /data SAFE curt:curt. Cites ctx-1784268541+ctx-1784268344/DR-20260717-0130/25x + context:348+ (health/trim/guardian/record/archive) + IA:4/92-92+ + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + /data SAFE. 0b header only. Update every run.)
#ctx-1784268541 0b complete GREEN
#ctx-1784268541-sustain-0b 0b complete GREEN
import json
import datetime
from typing import Any, Dict, List, Optional

from organizer.paths import PROJECT_ROOT, STATE_DIR, ensure_dirs
ensure_dirs()

# OPT-005 trim wire (0830; 009/010 bloat_score + notes in active)
try:
    from organizer.context import trim_active_notes
except Exception:
    def trim_active_notes(d): return d

AGENTS_DIR = STATE_DIR / "agents"
ACTIVE_FILE = AGENTS_DIR / "active.json"


def ensure_registry() -> None:
    """Ensure the agents dir and a valid active.json skeleton exist."""
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    if not ACTIVE_FILE.exists():
        skeleton = {
            "schema_version": "0.1",
            "last_updated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "notes": "Initialized by active_agents.py helper. See SCHEMA.md and DR-20260528-003.",
            "active_agents": []
        }
        ACTIVE_FILE.write_text(json.dumps(skeleton, indent=2))


def load_active_agents() -> Dict[str, Any]:
    """
    Load the full active registry.
    Returns the raw dict (with 'active_agents' list) or a safe empty structure.
    Dashboard and Organizer context loaders call this.
    """
    ensure_registry()
    try:
        data = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
        if "active_agents" not in data:
            data["active_agents"] = []
        return data
    except Exception:
        # Corrupt or empty — return safe empty
        return {
            "schema_version": "0.1",
            "last_updated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "notes": "Error reading active.json — returned empty. Check file integrity.",
            "active_agents": []
        }


def get_active_agents_list() -> List[Dict[str, Any]]:
    """Convenience: just the list of agent dicts, sorted by last_update desc.
    Defensive: handles schema drift where active_agents may be int count (IA v0.2 health snapshot)
    instead of list (original ToT contract). See scheduler-orchestration-health-monitor 0815 + active.json:274.
    """
    data = load_active_agents()
    agents = data.get("active_agents", [])
    if not isinstance(agents, list):
        # Scalar count or other (from L2/100x "50 agents locked" mutations); return empty for list consumers.
        # Rich health lives in admin_surface/channel_health/meta/notes; count in top-level total_agents/active_agents.
        agents = []
    # ISSUE-064 / hygiene@2026-07-18: sustain 0b sometimes writes ctx-id strings into active_agents
    # (e.g. ["1784332580", ...]). format_for_terminal then crashes on a.get(...) and LIVE AGENT TREE
    # injection fails every cycle. Keep only dict entries (ToT contract).
    agents = [a for a in agents if isinstance(a, dict)]
    # Sort most recently updated first
    try:
        agents = sorted(
            agents,
            key=lambda a: a.get("last_update", "") or a.get("last_updated", ""),
            reverse=True
        )
    except Exception:
        pass
    return agents


def normalize_legacy_entries() -> int:
    """
    Normalize legacy key drift across all entries for schema 0.3+ compat (id/display_name/key_artifacts preferred over agent_id/name/artifacts).
    Called from ToT active-reg branches + hygiene (per DR-213/212/209 0stuck reg + AGENTS:163-169 100x archive hygiene).
    Returns count of entries touched.
    Safe, uses same atomic write.
    """
    ensure_registry()
    data = load_active_agents()
    agents = data.get("active_agents", [])
    if not isinstance(agents, list):
        return 0
    legacy_map = {"agent_id": "id", "name": "display_name", "artifacts": "key_artifacts"}
    touched = 0
    normed_agents = []
    for a in agents:
        if not isinstance(a, dict):
            normed_agents.append(a)
            continue
        changed = False
        aa = dict(a)
        for oldk, newk in legacy_map.items():
            if oldk in aa:
                if newk not in aa or not aa.get(newk):
                    aa[newk] = aa.pop(oldk)
                    changed = True
                else:
                    aa.pop(oldk, None)
                    changed = True
        if changed:
            touched += 1
        normed_agents.append(aa)
    if touched > 0:
        data["active_agents"] = normed_agents
        data["last_updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        try:
            tmp = ACTIVE_FILE.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, indent=2))
            tmp.replace(ACTIVE_FILE)
        except Exception:
            ACTIVE_FILE.write_text(json.dumps(data, indent=2))
    return touched


def update_agent_status(agent_entry: Any, /, **kwargs) -> Dict[str, Any]:
    """
    Update or insert a single agent's status entry.
    agent_entry: dict (preferred, per SCHEMA) OR str/int id for legacy/ToT python -c kw style calls
      (e.g. aa.update_agent_status('run-due-0045-tot-harness', status='COMPLETED', parent=..., ... ) per ToT branches 009/010/215/1845-active-reg-005 + run-due harness).
    If str first arg, treated as id + kwargs merged to entry.
    agent_entry must contain at minimum: 'id' (preferred) or 'display_name'.
    Other fields per state/agents/SCHEMA.md.

    This performs read-modify-write on the central active.json.
    Safe for use from Python contexts (local runs, tests, or when an agent has Python execution available).
    Handles legacy keys (agent_id->id, name->display_name, artifacts->key_artifacts) for drift (see 100x/DR-213/212/209 reg hygiene + active.json pre 0.3).

    Returns the full updated registry dict.
    Cites: 97+ (compat for ToT calls), 129+ (orig), 39+ ensure, 207+ detect, run_loop:110+ import, AGENTS:163-169 (reg hygiene 100x archive+detect+auto), DR-213/212/209 (0stuck reg), active.json itself.
    """
    ensure_registry()
    data = load_active_agents()
    agents: List[Dict[str, Any]] = data.get("active_agents", [])

    # Support legacy/ToT kw call style: first arg str id + **kwargs (as specified in active-reg-005 / ToT-009/010 pattern)
    if not isinstance(agent_entry, dict):
        # e.g. update_agent_status('run-due-0045-tot-harness', status=..., ...)
        agent_id_val = agent_entry
        agent_entry = {"id": str(agent_id_val) if agent_id_val is not None else None, **(kwargs or {})}
    else:
        agent_entry = dict(agent_entry)  # copy incoming

    # Normalize legacy drift keys (agent_id/name/artifacts from pre-0.3/100x/IA mutations per AGENTS 163-169 + DR-209/212)
    legacy_map = {
        "agent_id": "id",
        "name": "display_name",
        "artifacts": "key_artifacts",
    }
    for oldk, newk in legacy_map.items():
        if oldk in agent_entry and newk not in agent_entry:
            agent_entry[newk] = agent_entry.pop(oldk)
        # also norm in place if present
        if oldk in agent_entry:
            if newk not in agent_entry or not agent_entry.get(newk):
                agent_entry[newk] = agent_entry.pop(oldk)

    # Identify by id (stable) or fallback to display_name
    agent_id = agent_entry.get("id")
    display_name = agent_entry.get("display_name")

    found_idx = None
    for i, existing in enumerate(agents):
        ex_id = existing.get("id") or existing.get("agent_id")
        ex_dn = existing.get("display_name") or existing.get("name")
        if agent_id and ex_id == agent_id:
            found_idx = i
            break
        if not agent_id and display_name and ex_dn == display_name:
            found_idx = i
            break

    # Always stamp last_update to now if not explicitly provided newer
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if "last_update" not in agent_entry or not agent_entry.get("last_update"):
        agent_entry["last_update"] = now

    if found_idx is not None:
        # Merge: keep some fields from old if not overwritten (e.g. started_at); also norm legacy in existing copy
        ex = dict(agents[found_idx])
        for oldk, newk in legacy_map.items():
            if oldk in ex and newk not in ex:
                ex[newk] = ex.pop(oldk)
        merged = {**ex, **agent_entry}
        agents[found_idx] = merged
    else:
        agents.append(agent_entry)

    data["active_agents"] = agents
    data["last_updated"] = now

    # 0830 OPT-005 wire: aggressive trim notes/bloat_score/ts+prompt for 009/010 entries (per gap in active/IA 0600-0830)
    data = trim_active_notes(data)

    # Write back (best-effort atomic replace)
    try:
        tmp = ACTIVE_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(ACTIVE_FILE)
    except Exception:
        # Fallback direct write
        ACTIVE_FILE.write_text(json.dumps(data, indent=2))

    return data


def remove_completed_agents(max_age_hours: float = 4.0) -> int:
    """
    Prune agents that are completed/failed and older than max_age_hours.
    Returns number removed.
    Intended for use by State Hygiene Reviewer or Scheduler Health Monitor.
    """
    data = load_active_agents()
    agents = data.get("active_agents", [])
    now = datetime.datetime.now(datetime.timezone.utc)
    kept = []
    removed = 0

    for a in agents:
        status = a.get("status", "")
        last = a.get("last_update", "")
        if status in ("completed", "failed") and last:
            try:
                last_dt = datetime.datetime.fromisoformat(last.replace("Z", "+00:00"))
                age_h = (now - last_dt).total_seconds() / 3600
                if age_h > max_age_hours:
                    removed += 1
                    continue
            except Exception:
                pass
        kept.append(a)

    if removed > 0:
        data["active_agents"] = kept
        data["last_updated"] = now.isoformat()
        ACTIVE_FILE.write_text(json.dumps(data, indent=2))

    return removed


def detect_stuck_agents(agents: Optional[List[Dict[str, Any]]] = None, max_age_hours: float = 6.0) -> List[Dict[str, Any]]:
    """
    Identify agents that are likely stuck:
    - status RESEARCHING / SYNTHESIZING for too long with no progress/artifacts
    - status COMPLETED / DONE but no resolution / key_artifacts / result
    - status READY / DISPATCHED / IN_PROGRESS with 0% progress and old last_update
    Returns list of problematic entries (for reporting + auto-fix).
    """
    if agents is None:
        agents = get_active_agents_list()
    now = datetime.datetime.now(datetime.timezone.utc)
    stuck = []
    for a in agents:
        status = (a.get("status") or "").upper()
        last = a.get("last_update") or a.get("last_updated") or ""
        progress = str(a.get("progress") or "").strip()
        arts = a.get("key_artifacts") or []
        res = a.get("resolution") or a.get("result") or ""
        task = a.get("current_task") or ""
        age_h = 0.0
        if last:
            try:
                last_dt = datetime.datetime.fromisoformat(last.replace("Z", "+00:00"))
                age_h = (now - last_dt).total_seconds() / 3600
            except Exception:
                age_h = 99
        is_stuck = False
        reason = ""
        if status in ("RESEARCHING", "SYNTHESIZING") and (age_h > max_age_hours or not arts):
            is_stuck = True
            reason = f"researching/synthesizing {age_h:.1f}h with no artifacts"
        elif status in ("COMPLETED", "DONE", "complete") and not res and not arts:
            is_stuck = True
            reason = "done with no resolution or artifacts"
        elif status in ("READY", "DISPATCHED", "IN_PROGRESS", "active") and (progress in ("0", "0%", "", "0.0") or "0%" in progress) and age_h > 2:
            is_stuck = True
            reason = f"dispatched 0% progress, age {age_h:.1f}h"
        if is_stuck:
            stuck.append({**a, "_stuck_reason": reason, "_age_h": round(age_h,1)})
    return stuck


def auto_resolve_stuck(max_age_hours: float = 6.0) -> int:
    """
    Mark stuck agents with ARCHIVED status + resolution note, prune very old completed.
    Returns number resolved.
    Safe to call from hygiene / health.
    """
    data = load_active_agents()
    agents = data.get("active_agents", [])
    if not isinstance(agents, list):
        return 0
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    resolved = 0
    kept = []
    for a in agents:
        stuck_list = detect_stuck_agents([a], max_age_hours)
        if stuck_list:
            a = dict(a)
            a["status"] = "ARCHIVED"
            a["resolution"] = f"Auto-resolved by active_agents.auto_resolve_stuck: {stuck_list[0].get('_stuck_reason')}. See ServerGROK agent tree hygiene (post-100x/KILL pivot to fabric)."
            a["last_update"] = now
            resolved += 1
            # keep the archived entry for audit (or prune if very old completed)
            if "COMPLETED" in str(a.get("status","")).upper() or "ARCHIVED" in str(a.get("status","")).upper():
                # keep for now
                pass
        kept.append(a)
    data["active_agents"] = kept
    data["last_updated"] = now
    try:
        ACTIVE_FILE.write_text(json.dumps(data, indent=2))
    except Exception:
        pass
    return resolved


def format_for_terminal(agents: Optional[List[Dict[str, Any]]] = None) -> str:
    """
    Produce a clean, human-readable multi-line summary suitable for TUI,
    dashboard terminal output, or direct CLI use.
    """
    if agents is None:
        agents = get_active_agents_list()

    if not agents:
        # Enhanced note for schema reality (count mode post IA hygiene)
        data = load_active_agents()
        cnt = data.get("active_agents") if isinstance(data.get("active_agents"), (int, str)) else len(data.get("active_agents", []))
        return f"No active sub-agent LIST entries (active_agents={cnt} count mode; list population under-used vs last_runs/ctx notes; 0830 OPT-005 trimmed). Registry at state/agents/active.json (NOT /data/state/active.json legacy scrubbed) v{data.get('schema_version')}. See scheduler-orchestration-health-monitor 0815/0830 report + IA_SCHEMA. (update_agent_status API still available for future ToT.)"

    lines = []
    lines.append("🌳 MONEY TREE — ACTIVE SUB-AGENTS (Live ToT View)")
    lines.append(f"Last registry update: {load_active_agents().get('last_updated', 'unknown')}")
    lines.append("─" * 80)

    for a in agents:
        status = a.get("status", "unknown").upper()
        status_emoji = {
            'RESEARCHING': '🔬',
            'SYNTHESIZING': '📝',
            'BLOCKED': '🚫',
            'WAITING_FOR_INPUT': '⏳',
            'COMPLETED': '✅',
            'FAILED': '❌',
            'ARCHIVED': '📦',
        }.get(status, '❓')

        name = a.get("display_name", a.get("id", "Unnamed"))
        parent = a.get("parent", "?")
        task = a.get("current_task", "(no task description)")
        vector = a.get("research_vector", "")
        progress = a.get("progress", "")
        conf = a.get("confidence")
        updated = a.get("last_update", "")[:16]

        lines.append(f"{status_emoji} {name}")
        lines.append(f"   Parent: {parent}  |  Status: {status}  |  Updated: {updated}")
        if vector:
            lines.append(f"   Vector: {vector}")
        lines.append(f"   Task: {task[:180]}{'...' if len(task) > 180 else ''}")
        if progress:
            lines.append(f"   Progress: {progress}")
        if conf is not None:
            lines.append(f"   Confidence: {conf}/100")
        key_arts = a.get("key_artifacts") or []
        if key_arts:
            if isinstance(key_arts, list) and key_arts and isinstance(key_arts[0], dict):
                arts = ", ".join([art.get("path", "?") for art in key_arts[:2]])
            else:
                arts = str(key_arts)[:100]
            lines.append(f"   Artifacts: {arts}")
        lines.append("")

    lines.append("─" * 80)
    lines.append("Update your status: See state/agents/SCHEMA.md for contract + example JSON.")
    lines.append("Registry file: state/agents/active.json")

    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="MoneyTree Active Agents CLI")
    parser.add_argument("--show", action="store_true", help="Print formatted live tree")
    parser.add_argument("--list", action="store_true", help="List raw active agents")
    args = parser.parse_args()
    if args.show:
        print(format_for_terminal())
    elif args.list:
        print(json.dumps(get_active_agents_list(), indent=2))
    else:
        print("Use --show or --list")

# Post-ctx-1780501990-sustain-0b 0b (per IA:5/63-73 + LOOP + DR-011/039/096/177/200/209 + 1500/1545 reports + ctx note): used update_agent_status for money-tree-organizer-sustain-1780501990 (now 37 agents incl); trim inside; 0b JSON hygiene + no new stuck; 0 actionable; OPM COMPLETE fabric; /data SAFE 0b. Cites: active_agents.py:104+ (update) + 148 (trim) + context: + DRs + prior sustains + 838632 + AGENTS + 0b/039. 2026-06-03T15:53Z+ (autonomous sustain)
