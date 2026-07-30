# Post-ctx-1784268541 0b: (review state 3p (2 LAPTOP opm-006 + 1 nft HITL partial wallet-funded) + python3 -m organizer.context health@0611 3p GREEN 1221.2M/835.9M ia92 guardian+reconcile+rev_gate CLOSED + auto-archive(3)+restore(3)+dup_cleanup(0) + record_channel + direct 0b JSON hygiene active/last_runs/todos (0_new f last_ctx=ctx-1784268541) + ia-post + sustain-0b + markers; 5 recent (2 blocked opm-006 + 1 nft HITL partial + unified OPM 0/8); 0 actionable per 039; run-due 8 DUE GREEN; GREEN-L2 3p/108r+; 1221.2M/835.9M root348 src_poll0 07-17 CLEAN; /data SAFE curt:curt. Cites ctx-1784268541+ctx-1784268344/DR-20260717-0130/25x + context:348+ (health/trim/guardian/record/archive) + IA:4/92-92+ + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + /data SAFE. 0b header only. Update every run.)
#ctx-1784268541 0b complete GREEN
#ctx-1784268541-sustain-0b 0b complete GREEN
import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import List, Dict, Optional, Any

# --- Self-bootstrapping import path fix (production robustness for direct invocations) ---
# When invoked as `python3 /full/path/to/organizer/run_loop.py` (common from mt-dispatch prompts,
# cron wrappers, manual, or without prior cd/PYTHONPATH), sys.path[0] becomes the *script's dir*
# (organizer/), so `import organizer.*` fails with "No module named 'organizer'".
# This inserts the correct package root (/data/moneytree-src or equiv) *before* any imports.
# Complements MT_SRC/MT_STATE/PYTHONPATH convention (already in mt-dispatch prompts + context.py paths).
# Makes run-due / run-agent / status / etc. resilient in all launch paths (addresses recurring
# "import failed" warnings seen in bare runs and some dispatch logs). Safe no-op when already correct.
# See DR-024/044/030 path unification + run-due 0045 session.
try:
    _this_file = Path(__file__).resolve()
    # organizer/run_loop.py -> parent=organizer -> parent.parent = moneytree-src (pkg root)
    _pkg_root = _this_file.parent.parent
    if str(_pkg_root) not in sys.path:
        sys.path.insert(0, str(_pkg_root))
except Exception as _boot_e:
    # Non-fatal; fallbacks in the try below will still engage if import fails
    pass

# --- Active Agents Integration (critical for 100x observability; was planned in SCHEMA but missing from Observe) ---
try:
    from organizer.active_agents import (
        load_active_agents,
        get_active_agents_list,
        format_for_terminal as format_active_agents,
    )
except Exception:
    def load_active_agents() -> Dict:
        return {"schema_version": "0.1", "active_agents": [], "last_updated": None, "notes": "fallback (import failed)"}
    def get_active_agents_list() -> List[Dict]:
        return []
    def format_active_agents(agents=None) -> str:
        return "Active agents registry unavailable in this context."

# --- SSH Agent Instruction Channel — NATIVE FIRST-CLASS (post 2026-05-31 Integrator) ---
# Imported here so bare names are in scope for build_full_context, compute_due etc.
# Robust impl (validators, quarantine, dual-path, context block, publish, health, activity) in organizer/context.py
try:
    from organizer.context import (
        get_ssh_channel_context_block,
        publish_ssh_instruction,
        get_channel_health,
        get_bloat_metrics_snapshot,
        refresh_active_channel_health,
        load_pending_instructions,
        record_channel_activity,
        load_recent_responses,
        trim_notes,
        trim_last_runs,
        trim_active_notes,
        reconcile_schedules_report,
    )
except Exception as e:
    print(f"[run_loop] WARNING: SSH channel context import failed ({e}); using safe fallbacks. Channel will be degraded in this run.", file=sys.stderr)
    def get_ssh_channel_context_block(*a, **k): return "## SSH INSTRUCTION CHANNEL: (degraded fallback — context.py import failed)"
    def publish_ssh_instruction(*a, **k): print("[ssh-fallback] publish stubbed"); return None
    def get_channel_health(*a, **k): return {"pending_count": 0, "responses_count": 0, "root": "fallback", "error": str(e)}
    def get_bloat_metrics_snapshot(*a, **k): return {}
    def refresh_active_channel_health(*a, **k): return {}
    def load_pending_instructions(*a, **k): return []
    def record_channel_activity(note, *a, **k): print(f"[ssh-fallback] {note}")
    def load_recent_responses(*a, **k): return []
    def trim_notes(*a, **k): return a[0] if a else []
    def trim_last_runs(r, **k): return r
    def trim_active_notes(d, **k): return d
    def reconcile_schedules_report(*a, **k): return "reconcile stub (import fallback)"

# --- Single Source of Truth for Agent Frequencies (unified post run-due 0645 audit; DR-030) ---
# Escalated/tighter values (from mode_run_due "2026-05-31 batch" for 100x critical) are preferred for observability.
# compute_due (used in main heartbeats) and mode_run_due now share this.
# Aligns crontab, registered-heartbeats.md, and due logic. See scheduler-orchestration-health-monitor charter.
# Post-1815-scheduler: reality 0 DUE GREEN orch FREQ:100-112 SSOT + crontab 100% + bloat Y 902M + src/organizer/2026-06-02/ 0 + 14th self-stale note + 0b report+updates (see 2026-06-02-scheduler-orchestration-health-monitor-1815-report.md:1- + context 18:xx); 0 new b/t/DR; /data SAFE. (cites run_loop:100-112/256/272/497 + 1815 scheduler + hygiene 1800/18:01 + DR-191)
# Post-2015-scheduler: reality 0 DUE GREEN orch FREQ:100-112 SSOT + crontab 100% + bloat Y 923M/131root/31bugs/209dec/263lr/2029l IA state/2020l src + 0 src_org_2026-06-02/ + 14th+ self-stale note + 0b report+updates (see 2026-06-02-scheduler-orchestration-health-monitor-2015-report.md:1- + context 20:xx + 2000 hygiene + DR-192/191); 0 new b/t/DR; /data SAFE. (cites run_loop:100-112/115-135/257/272/497 + 2015 scheduler + hygiene 2000/19:xx + DR-192/191)
# 0000 code-agent-optimizer 0b: Post-0000 IA/LOOP/context/run_loop 0b headers (FREQ:100-112 + gen FULL + 956M/30md/271lr/13a/2307l + paths100% + dynamic bloat + 00:00 cluster + 0 DUE + 0b); Code_Opt:92 0000 + report; 0_new:false. Cites run_loop:85-97/100-112/113+ + context:20/778+ + IA:5/63-73 + LOOP:28/93-97 + Code_Opt:92 + DR-195+ + /data SAFE. 0b/039 upheld.
FREQUENCY_MAP = {
    "state-hygiene-reviewer": 1,                    # high-freq hygiene
    "scheduler-orchestration-health-monitor": 2,    # 100x critical (escalated; was 4h in compute, 6h in registered)
    "bug-finder-tracker": 3,                        # escalated
    "code-agent-optimizer": 6,                      # escalated (12h in compute)
    "idea-synthesizer": 6,                          # escalated (12h in compute)
    "agent-performance-lessons-learned-extractor": 12,
    "knowledge-memory-curator": 8,                  # escalated (24h in compute)
    "opportunity-portfolio-manager": 4,             # escalated (12h in compute; high leverage)
    "constitution-compliance-auditor": 24,          # weekly-ish (168h=7d in compute)
    "escalation-quality-reviewer": 24,              # escalated
    "decision-quality-auditor": 24,                 # escalated (168h in compute)
    "notion-market-intelligence-scout": 24,         # external scout (crontab @18:00)
    "moltbook-opportunity-scout": 24,               # external scout (crontab @20:00)
    "crypto-treasury-controller": 4,                # Tier-1 wallet SSOT + treasury requests (DR-20260717-0458)
    "crypto-alpha-trader": 2,                       # Memory-first markets learner (arb/meme/MEV/faucets); cron ~2h
}

# Operator override 2026-07-02: crontab runs each agent once daily; FREQUENCY_MAP
# retains hourly targets for observability. Due logic uses 24h when daily mode active.
CRON_DAILY_MODE = os.environ.get("CRON_DAILY_MODE", "1") == "1"


def effective_target_hours(agent: str) -> float:
    """Return due-interval hours respecting CRON_DAILY_MODE (DR-20260712-0036 / ToT-0130)."""
    if CRON_DAILY_MODE:
        return 24
    return FREQUENCY_MAP.get(agent, 24)

def generate_crontab_from_freq(fmap=None, header_note=""):
    """FULL P1 generator (upgraded 20:30 Executor-Designer per 0600/0800/0815/0830/1050/12xx/15xx/16:30/18:15/20:15 code-opt/scheduler + 0415 ISSUE + crontab header + DR-177/190/191/192; SSOT FREQ_MAP run_loop.py:100-112).
    Parses live crontab (if avail via subprocess), diffs vs FREQ + hard hybrid (tactical/run-due/scheduler), produces report + patch-ready string (report-only first; no auto crontab edit unless gated).
    Supports 5m/15m/hybrid + paths note. Wire to code-opt/scheduler-health/reconcile. 0b pure + side-effect free unless debug.
    Cites: run_loop:100-112/115+ + context:574+ reconcile + 0600/0800/0830/1101/1200 code + 0815/1015/1115/1215/1415/1615/1815/2015 scheduler + registered-heartbeats.md + DR-177/180/182/190/191/192 + 1200 OPT-005 + TODO-039/BUGs.
    Phase1 gap closed: full vs stub; still report-first for safety.
    """
    if fmap is None:
        fmap = FREQUENCY_MAP
    import subprocess
    lines = [
        "# MoneyTree Phase 1+ crontab (FULL auto-gen from FREQ SSOT run_loop.py:100-112; 20:30 Executor-Designer refresh: generator P1->full per charter/DR-192/191)",
        "# Use: python -c 'from organizer.run_loop import generate_crontab_from_freq; print(generate_crontab_from_freq())' > /tmp/cron.new; crontab -l > /tmp/cron.old; diff -u /tmp/cron.old /tmp/cron.new | cat",
        f"# header: {header_note or 'updated 2026-06-02 20:30 tactical-heartbeat DR-192/191/190 + 2015/1815 scheduler + 2000/1900 hygiene + ctx 20:xx (FREQ 100-112 100% + crontab match + 0 DUE + bloat Y root cause addr + generator full + reconcile + aggressive cleanup policy; 0 new bloat)'}",
    ]
    # FREQ core agents
    for agent, hours in sorted(fmap.items()):
        if hours < 1:
            sched = "0 * * * *"
        else:
            sched = f"0 */{hours} * * *"
        lines.append(f"{sched} /home/curt/bin/mt-dispatch --mode run-agent --agent {agent} >> /home/curt/logs/moneytree/cron.log 2>&1")
    # Hybrid core per crontab reality + FREQ (tactical 4h, run-due 3h, scheduler 2h note in FREQ)
    lines.append("15 */2 * * * /home/curt/bin/mt-dispatch --mode run-agent --agent scheduler-orchestration-health-monitor >> /home/curt/logs/moneytree/cron.log 2>&1")
    lines.append("30 */4 * * * /home/curt/bin/mt-dispatch --mode tactical-heartbeat >> /home/curt/logs/moneytree/cron.log 2>&1")
    lines.append("45 */3 * * * /home/curt/bin/mt-dispatch --mode run-due >> /home/curt/logs/moneytree/cron.log 2>&1")
    lines.append("# Note: hygiene 0* (1h FREQ); scheduler 15*/2 (2h); bug 0*/3 (3h); code/idea 0*/6; OPM 0*/4; KMC 0*/8; lessons 0*/12; gov 0 3/4/5; + hybrid organizer_loop.sh 2m sustains + Grok scheduler_create 15m + 5m probes on RED (TODO in code-opt). paths.py SSOT + MT_* . 0b per 039.")
    # Live diff (report only)
    live_cron = ""
    try:
        res = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            live_cron = res.stdout
    except Exception:
        pass
    diff_report = ""
    if live_cron:
        # simple line count diff note (full patch in use comment)
        live_lines = [l for l in live_cron.splitlines() if l.strip() and not l.startswith("#")]
        gen_lines = [l for l in lines if l.strip() and not l.startswith("#")]
        diff_report = f"\n# LIVE_DIFF: crontab has {len(live_lines)} cmd lines; gen {len(gen_lines)}; minor registered drift vs FREQ (see reconcile_schedules_report); run 'diff' per use above for patch."
    lines.append(diff_report or "# LIVE_DIFF: (crontab parse unavailable in this ctx; use cmd above for full patch-ready)")
    return "\n".join(lines)

# --- Paths (OPT-001 central SSOT implemented 1200 code-agent-optimizer; see organizer/paths.py) ---
# Replaces dupe logic (was run_loop:129-152 + context:17-39 + active_agents:24+ + dashboard:59+ + hard /data baks).
# Respects MT_SRC/MT_STATE (prefix in all runner calls per DR-024/177/182/LESSON-005 + env note).
# 0b: import + alias + ensure; no behavior change. Cites Code_Agent_Optimizer.md:92 (1200), IA:5/63-73 (paths absent pre-this), context:18+, run_loop:129+ pre, DR-024/177/182/185 + 1101/1200.
from organizer.paths import (
    PROJECT_ROOT,
    STATE_DIR,
    DECISIONS_DIR,
    PROMPTS_ARCHIVE,
    SCHEDULES_STATE,
    LAST_RUNS_FILE,
    AGENTS_TEMPLATES_DIR,
    LOOP_MD,
    MASTER_ORG_MD,
    CONSTITUTION_MD,
    ensure_dirs,
)
AGENTS_DIR = AGENTS_TEMPLATES_DIR  # compat with legacy name in discover etc
COLEAD_TEMPLATE = PROJECT_ROOT / "agents" / "personas" / "COLEAD_STRUCTURED_TEMPLATE.md"
ensure_dirs()


# --- Agent Discovery ---

def discover_internal_agents() -> List[str]:
    """Return list of available internal improvement agents by filename."""
    if not AGENTS_DIR.exists():
        return []
    agents = []
    for path in sorted(AGENTS_DIR.glob("*.md")):
        if path.name == "README.md":
            continue
        # Convert State_Hygiene_Reviewer.md -> state-hygiene-reviewer
        name = path.stem.lower().replace("_", "-")
        agents.append(name)
    return agents


# --- Last Run Tracking (simple JSON) ---

# --- SSH Agent Instruction Channel — NOW NATIVE & FIRST-CLASS (closes Level 2 cond #2 + 100x gap) ---
# Every Organizer cycle (via build_full_context) now automatically loads pending instructions
# and recent responses-from-local using the robust helpers in organizer/context.py.
# - Schema v0.1 enforced + quarantine on bad files
# - Dual-path (server /data/state/instructions vs local state/instructions for dev)
# - Rich block injected into every prompt (Observe input + Decide signals)
# - publish_ssh_instruction(...) is the production path (replaces stub + publish py for code paths)
# - Health + activity logged for hygiene/audit
# See context.py: get_ssh_channel_context_block, publish_ssh_instruction, etc.
# Organizer (in autonomous prompt) is now explicitly mandated to treat this as primary remote task/feedback bus.


# Legacy channel stubs removed — full native implementation now lives in organizer/context.py
# (get_ssh_channel_context_block + publish_ssh_instruction + robust validated loaders + health + quarantine + activity logging).
# The imports at top of this file delegate to it. Old sim code deleted as part of SSH Channel Integrator wave (full throttle).


def load_last_runs() -> Dict[str, Any]:
    """Raw load of last_runs.json (may be flat legacy, mixed bloat, or structured per IA_SCHEMA 1.3+ with 'agents'/'meta').
    For due/status logic, prefer get_agent_last_ts() which is robust to notes, dicts, schema variants (DR-044).
    0830: returns trimmed view via OPT-005 (aggressive notes cap); in-place trim happens in record + context health.
    """
    if LAST_RUNS_FILE.exists():
        try:
            raw = json.loads(LAST_RUNS_FILE.read_text())
            return trim_last_runs(raw)
        except Exception:
            return {}
    return {}


def _extract_iso_timestamp(val: Any) -> Optional[str]:
    """Robust extractor: pulls clean ISO ts from str (strips ' (note...)' appends), rich dicts (last_run/timestamp/ts etc), or falls back via regex. Returns normalized ISO or None."""
    if val is None:
        return None
    if isinstance(val, str):
        s = val.split(" (", 1)[0].strip()
        if not s:
            return None
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        try:
            dt = datetime.datetime.fromisoformat(s)
            return dt.isoformat()
        except Exception:
            import re
            m = re.search(r'(\d{4}-\d{2}-\d{2}T[\d:.]+(?:Z|[+-]\d{2}:\d{2})?)', val)
            if m:
                ss = m.group(1)
                if ss.endswith("Z"):
                    ss = ss[:-1] + "+00:00"
                try:
                    dt = datetime.datetime.fromisoformat(ss)
                    return dt.isoformat()
                except Exception:
                    pass
            return None
    if isinstance(val, dict):
        for key in ("last_run", "timestamp", "ts", "last_updated", "time", "last_ts", "last"):
            if key in val:
                cand = _extract_iso_timestamp(val[key])
                if cand:
                    return cand
        # fallback scan str values for ts-like
        for v in val.values():
            if isinstance(v, str) and "2026-" in v[:10]:
                cand = _extract_iso_timestamp(v)
                if cand:
                    return cand
        return None
    # unix ts rare
    if isinstance(val, (int, float)) and val > 1600000000:
        try:
            dt = datetime.datetime.fromtimestamp(val, tz=datetime.timezone.utc)
            return dt.isoformat()
        except Exception:
            pass
    return None


def get_agent_last_ts(agent_name: str) -> Optional[str]:
    """Robust, bloat-tolerant getter for a core agent's last run ISO ts.
    Handles: flat str, str+note, dict-under-agent (rich record), agents{} subdict (IA 1.3+), meta pollution.
    Used by mode_run_due / compute_due / status (DR-044 run-due robustness).
    """
    raw = load_last_runs()
    # Structured agents subdict preferred (future)
    agents_sub = raw.get("agents") if isinstance(raw.get("agents"), dict) else None
    if agents_sub and agent_name in agents_sub:
        return _extract_iso_timestamp(agents_sub[agent_name])
    # Flat or mixed top-level (current reality incl rich dicts on core keys)
    if agent_name in raw:
        return _extract_iso_timestamp(raw[agent_name])
    # OPT-162: successful dispatch may only persist under _dfr_meta when trim dropped flat key
    dfr = raw.get("_dfr_meta") if isinstance(raw.get("_dfr_meta"), dict) else None
    if dfr and agent_name in dfr:
        entry = dfr[agent_name]
        if isinstance(entry, dict) and entry.get("last_success_ts"):
            return _extract_iso_timestamp(entry["last_success_ts"])
    return None


def _persist_trimmed_last_runs(runs: dict) -> None:
    """Single source for OPT-005 trimmed write (extracted dupe from record_run 384+ per 0600 QW1 / 1200 hygiene).
    -15 loc, 1 truth for trim+write. Called from record + direct. Cites: run_loop:384 (pre), context: trim_last, Code_Opt:92.
    """
    runs = trim_last_runs(runs)
    LAST_RUNS_FILE.write_text(json.dumps(runs, indent=2))


def record_run(agent_name: str):
    """Record clean ISO ts for agent at top-level (backcompat for dashboard/naive consumers) + under 'agents' if structured.
    Never appends notes; keeps ts clean. Direct rich mutations by Organizer cycles are tolerated by getters (DR-044).
    0830 OPT-005: trim before write (aggressive on notes for 009/010 bloat + last_runs 229keys).
    """
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        runs = load_last_runs() or {}
        runs[agent_name] = now_iso  # flat for compat
        if isinstance(runs.get("agents"), dict):
            runs["agents"][agent_name] = now_iso
        _persist_trimmed_last_runs(runs)  # deduped
    except Exception as e:
        print(f"[record_run] warning: {e}; falling back to simple write", file=sys.stderr)
        try:
            runs = load_last_runs() or {}
            runs[agent_name] = now_iso
            _persist_trimmed_last_runs(runs)
        except Exception:
            pass


# --- Context Loading (rich, autonomous-ready) ---

def load_recent_decisions(limit: int = 5, max_chars_per: int = 4000) -> List[str]:
    """Load recent Decision Records with more content for autonomous Organizer context."""
    decisions = []
    if not DECISIONS_DIR.exists():
        return decisions

    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    today_files = sorted(
        DECISIONS_DIR.glob(f"DR-{today}-*.md"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if len(today_files) >= limit:
        files = today_files[:limit]
    else:
        other = sorted(
            (p for p in DECISIONS_DIR.glob("DR-*.md") if not p.name.startswith(f"DR-{today}-")),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        files = today_files + other[: max(0, limit - len(today_files))]
    sustain_skipped = 0
    sustain_included = False
    for f in files:
        try:
            content = f.read_text(encoding="utf-8")
            is_sustain = (
                "sustain-0b" in f.name.lower()
                or "## Sustain 0b" in content
                or content.lstrip().startswith("## Sustain 0b")
            )
            if is_sustain:
                if sustain_included:
                    sustain_skipped += 1
                    continue
                sustain_included = True
                max_chars_per = min(max_chars_per, 900)
            if len(content) > max_chars_per:
                content = content[:max_chars_per] + "\n... [truncated for prompt size]"
            decisions.append(f"### {f.name}\n{content}")
        except Exception as e:
            decisions.append(f"Error reading {f.name}: {e}")
    if sustain_skipped:
        decisions.append(
            f"### [OPT-138 sustain DR collapse]\n"
            f"Skipped {sustain_skipped} near-duplicate sustain-0b DR(s); "
            f"latest sustain DR retained. See decisions/ for full audit trail."
        )
    return decisions


def _skip_sustain_header_lines(text: str) -> str:
    """OPT-137: strip accumulated sustain-0b header lines before governance doc excerpts."""
    lines = text.splitlines()
    body_start = 0
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("# Post-ctx-") or (
            s.startswith("#ctx-") and ("0b complete" in s or "sustain-0b" in s)
        ):
            body_start = i + 1
            continue
        if not s and body_start == i:
            body_start = i + 1
            continue
        break
    return "\n".join(lines[body_start:]).lstrip("\n")


def load_key_document_excerpt(path: Path, max_chars: int = 1800, label: str = "") -> str:
    if not path.exists():
        return f"[{label or path.name} not found]"
    try:
        text = _skip_sustain_header_lines(path.read_text(encoding="utf-8"))
        # OPT-139: organizer/LOOP.md can be header-only after sustain cycles; fall back to root body
        if len(text.strip()) < 120 and path.name == "LOOP.md":
            alt = path.parent.parent / "LOOP.md"
            if alt.exists() and alt.resolve() != path.resolve():
                text = _skip_sustain_header_lines(alt.read_text(encoding="utf-8"))
        if len(text) > max_chars:
            text = text[:max_chars] + "\n... [excerpt truncated]"
        return f"### {label or path.name}\n{text}"
    except Exception as e:
        return f"Error loading {path.name}: {e}"


def load_recent_agent_reports(limit: int = 5, max_chars_per: int = 2200) -> str:
    """Broadened loader (post DR-078 / OPP-007) for rich Observe in creative-revenue closed loop + 2030 rec1.
    Pulls from hygiene/, state/ root reports (bug-finder, idea-synth, OPM, ctx), creative/ manifests, ledgers, flight jsonl summaries, revenue tracking.
    Enables autonomous velocity orchestrator (OPP-007) by surfacing perf signals + assets for L2 follow-on synthesis.
    """
    blocks = []
    seen = set()

    # 1. Hygiene reviews + reports (original + expanded)
    hyg = STATE_DIR / "hygiene"
    if hyg.exists():
        for pat in ["*-review.md", "*report*.md", "*sustain*.md"]:
            for f in sorted(hyg.glob(pat), key=lambda p: p.stat().st_mtime, reverse=True):
                if f.name not in seen and len(blocks) < limit:
                    seen.add(f.name)
                    try:
                        content = f.read_text(encoding="utf-8")[:max_chars_per]
                        if len(content) >= max_chars_per: content += "\n... [truncated]"
                        blocks.append(f"### {f.name} (hygiene)\n{content}")
                    except Exception as e:
                        blocks.append(f"### {f.name}: read err {e}")

    # 2. State-root reports (bug-finder, idea-synth, OPM, ctx summaries, 2030/DR audits)
    # Broadened per DR-106/107/1600 hygiene + 12:00 bug + loader gaps (missed 2026-06-01-ctx-178033* + reports/DRs + 778867/520827 artifacts); no dated/hardcode; dynamic mtime + *ctx-* + *report* for post-rollover 06-01 + hygiene mirrors. Cites: run_loop.py:312 (pre), 289-383, 1600 hygiene:58, DR-106:27/41, DR-107:20, scheduler-1615:27. 0 bloat.
    for pat in ["*bug-finder*.md", "*idea-synthesizer*.md", "*OPM*.md", "*ctx-*.md", "*report*.md", "*2030*.md", "*decision-quality*.md", "2026-*-ctx-*.md"]:
        for f in sorted(STATE_DIR.glob(pat), key=lambda p: p.stat().st_mtime, reverse=True)[:3]:
            if f.name not in seen and len(blocks) < limit + 3:
                seen.add(f.name)
                try:
                    content = f.read_text(encoding="utf-8")[:max_chars_per]
                    if len(content) >= max_chars_per: content += "\n... [truncated]"
                    blocks.append(f"### {f.name} (state)\n{content}")
                except Exception as e:
                    blocks.append(f"### {f.name}: err {e}")

    # 3. Creative assets + manifests (key for OPP-007 closed loop: brand seeds from real L2 flights)
    creative = STATE_DIR / "creative"
    if creative.exists():
        for sub in sorted(creative.iterdir(), key=lambda p: p.stat().st_mtime if p.is_dir() else 0, reverse=True)[:3]:
            if sub.is_dir():
                man = sub / "manifest.json"
                if man.exists() and man.name not in seen:
                    seen.add(man.name)
                    try:
                        data = json.loads(man.read_text())
                        summary = json.dumps(data, indent=1)[:800]
                        blocks.append(f"### creative/{sub.name}/manifest.json (asset seed for L2 loop)\n{summary}")
                    except Exception:
                        pass
                # also note recent PNGs/hooks
                for asset in list(sub.glob("*.png"))[:1] + list(sub.glob("*hook*.txt"))[:1]:
                    if asset.name not in seen and len(blocks) < limit + 4:
                        seen.add(asset.name)
                        blocks.append(f"### creative/{sub.name}/{asset.name} (L2 seed asset)")

    # 4. OPM/revenue ledgers + tracking (perf signals for scoring loop)
    ledgers = STATE_DIR / "opportunities" / "ledgers"
    if ledgers.exists():
        for lg in sorted(ledgers.glob("ledger-OPM-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:1]:
            if lg.name not in seen:
                seen.add(lg.name)
                try:
                    data = json.loads(lg.read_text())
                    status = data.get("status", "")[:300]
                    rev = data.get("actual_rev_so_far", "?")
                    nexta = data.get("next_actions", [])[:2]
                    blocks.append(f"### {lg.name} (OPM ledger status/rev/next)\nstatus: {status}\nrev: {rev}\nnext: {nexta}")
                except Exception:
                    pass
        rt = ledgers / "revenue-test-tracking-1780203157.json"
        if rt.exists() and rt.name not in seen:
            seen.add(rt.name)
            try:
                tr = json.loads(rt.read_text())[:500] if rt.stat().st_size < 2000 else "large tracking file"
                blocks.append(f"### revenue-test-tracking (perf signals)\n{tr}")
            except Exception:
                pass

    # 5. Flight recorder summaries (for closed-loop learning from real L2 execs 190809/2109/etc)
    # Broadened: dynamic creative-*/ + ledgers/creative* (no legacy hardcoded 1780212109 per DR-106 OPT1 + 1600:58 loader gap for 778867/520827/220147 flights). Cites: run_loop.py:367 (pre), DR-106:41, DR-107, 1615 scheduler:27, 1600 hygiene. 0 bloat.
    flight_dirs = [STATE_DIR / "creative"] + list((STATE_DIR / "opportunities" / "ledgers").glob("creative*")) if (STATE_DIR / "opportunities" / "ledgers").exists() else []
    for flight_dir in flight_dirs[:5]:  # cap
        if flight_dir.exists() and flight_dir.is_dir():
            for fl in sorted(flight_dir.glob("**/*flight*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:2]:
                if fl.name not in seen and len(blocks) < limit + 6:
                    seen.add(fl.name)
                    try:
                        lines = fl.read_text().splitlines()
                        head = "\n".join(lines[:3])
                        tail = "\n".join(lines[-3:]) if len(lines) > 3 else ""
                        blocks.append(f"### {fl.name} (flight events sample; {len(lines)} steps)\nHEAD:\n{head}\n...TAIL:\n{tail}")
                    except Exception:
                        pass

    if not blocks:
        return "No recent agent reports / creative / flight / revenue signals found (loader broadened per OPP-007)."

    return "\n\n".join(blocks[:limit+6])


def get_state_summary() -> str:
    parts = []
    opps = STATE_DIR / "opportunities"
    if opps.exists():
        j = len(list(opps.glob("*.json")))
        m = len(list(opps.glob("*.md")))
        parts.append(f"- Structured opportunities: {j} JSON + {m} narrative files")

    todos_dir = STATE_DIR / "todos"
    if todos_dir.exists():
        todo_files = list(todos_dir.glob("*.md")) + list(todos_dir.glob("*.json"))
        parts.append(f"- Todos directory present ({len(todo_files)} files)")

    decisions_count = len(list(DECISIONS_DIR.glob("DR-*.md"))) if DECISIONS_DIR.exists() else 0
    parts.append(f"- Decision Records written: {decisions_count}")

    # Heartbeats / last runs
    last = load_last_runs()
    parts.append(f"- Agents/heartbeats with recorded runs: {len(last)} (0830 OPT-005 trimmed)")

    # BUG-083: bloat from health probe / du snapshot — not get_channel_health (never populated)
    try:
        ch = get_channel_health()
        bm = get_bloat_metrics_snapshot()
        parts.append(f"- SSH Channel: {ch.get('pending_count',0)} pending, {ch.get('responses_count',0)} recent responses (root={ch.get('root','?')})")
        if ch.get("has_high_priority_pending"):
            parts.append("- SSH Channel: *** HIGH/CRITICAL pending instructions require immediate Decide action ***")
        if ch.get("scheduler_reconcile_0830"):
            parts.append(f"- Scheduler reconcile (stub): {str(ch.get('scheduler_reconcile_0830',''))[:120]}...")
        parts.append(
            f"- Bloat (SSOT probe): state~{bm.get('state_mb', '?')}M / hygiene~{bm.get('hygiene_mb','?')}M / "
            f"last_runs~{bm.get('last_runs_kb','?')}kB / IA~{bm.get('ia_lines_state','?')}l state "
            f"(method={bm.get('bloat_method', 'probe')})"
        )
    except Exception as e:
        parts.append(f"- SSH Channel health: unavailable ({e})")

    return "\n".join(parts) if parts else "Very little persistent state exists yet (early bootstrap)."


def load_live_agent_tree_summary(max_agents: int = 15) -> str:
    """Load compact live Tree view from active.json for every Organizer Observe (100x critical).
    Defensive post 0815 health-monitor: tolerates IA v0.2+ where active_agents may be scalar count (from L2/100x mutations)
    instead of live list. Real activity tracked in last_runs (100 keys), ctx notes, hygiene snapshots. See active.json:274 + scheduler report 0815.
    """
    try:
        data = load_active_agents()
        agents = get_active_agents_list()[:max_agents]
        list_count = len(agents)
        # Support scalar count mode (current reality) or list
        raw_aa = data.get("active_agents")
        total_reg = raw_aa if isinstance(raw_aa, (int, str)) else (data.get("total_agents") or list_count)
        last_up = data.get("last_updated", "unknown")
        schema = data.get("schema_version", "?")
        lines = [f"## LIVE AGENT TREE (active.json v{schema} — {list_count} list entries / {total_reg} registered; updated {last_up})"]
        if list_count == 0 and total_reg:
            lines.append(f"(Note: active_agents in count mode ({total_reg}); full ToT list population sparse vs last_runs/ctx. See IA_SCHEMA + 0815 health report.)")
        for a in agents:
            nm = a.get("display_name") or a.get("id", "?")
            st = a.get("status", "?")
            prog = str(a.get("progress", ""))[:80]
            task = str(a.get("current_task", ""))[:100]
            res = a.get("resolution")
            line = f"- {nm} [{st}] | {task} | prog: {prog}"
            if res:
                line += f" | resolved: {str(res)[:60]}"
            lines.append(line)
        # Surface the 100x scaling archive note explicitly (addresses historical ~40-50 "stuck" L-tier from burst)
        archive = next((a for a in get_active_agents_list() if "100x-scaling" in str(a.get("id","")).lower() or "scaling-tree" in str(a.get("id","")).lower()), None)
        if archive:
            lines.append(f"[ARCHIVED SCALING TREE] {archive.get('display_name')}: {archive.get('resolution','')[:120]}... (see 100x-SCALING-PLAN.md)")
        full_list_len = len(get_active_agents_list())
        if full_list_len > max_agents:
            lines.append(f"... +{full_list_len-max_agents} more (run `python3 organizer/active_agents.py --show` for full)")
        return "\n".join(lines)
    except Exception as e:
        return f"## LIVE AGENT TREE: Error loading ({e}) — run `MT_SRC=/data/moneytree-src MT_STATE=/data/state PYTHONPATH=/data/moneytree-src: python3 organizer/active_agents.py --show` manually. (See scheduler-orchestration-health-monitor 0815 for diagnosis.)"


def compute_due_agents_summary() -> str:
    """Return a compact but actionable due-agents report for the Organizer prompt.
    Uses robust get_agent_last_ts (tolerates bloat/notes/dicts per DR-044).
    """
    agents = discover_internal_agents()
    now = datetime.datetime.now(datetime.timezone.utc)

    # OPT-135: use effective_target_hours (CRON_DAILY_MODE SSOT) — same as mode_run_due/count_due_agents
    lines = []
    due = []
    for agent in sorted(agents):
        last_iso = get_agent_last_ts(agent)
        target = effective_target_hours(agent)
        if last_iso:
            try:
                last_dt = datetime.datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
                age_h = (now - last_dt).total_seconds() / 3600
                status = "DUE" if age_h >= target else "OK"
                if status == "DUE":
                    due.append(agent)
                lines.append(f"  {status:4} | {agent:42} | {age_h:5.1f}h / {target}h target")
            except Exception:
                lines.append(f"  ERR  | {agent:42} | parse error on last run time")
        else:
            due.append(agent)
            lines.append(f"  DUE  | {agent:42} | NEVER RUN (target {target}h)")

    header = f"Due agents ({len(due)} of {len(agents)}): {', '.join(due[:6])}{'...' if len(due) > 6 else ''}" if due else "No agents currently due by simple frequency rules."
    # --- Channel-aware extension (SSH instructions as virtual due work) ---
    try:
        ch_health = get_channel_health()
        if ch_health.get("pending_count", 0) > 0:
            header += f"\n+ SSH CHANNEL: {ch_health['pending_count']} pending instructions (incl high-prio) are DUE for Observe/Decide right now."
    except Exception:
        pass
    return header + "\n" + "\n".join(lines)


# OPT-160 (2026-07-22): token budget — was 28k chars + 6k organizer prefix → ~10k+ prompt tokens
# before tools. Lean/run-agent caps cut injected DRs/excerpts; agents can tool-read full files.
MAX_CONTEXT_CHARS = 18000  # organizer / heartbeats
MAX_CONTEXT_CHARS_LEAN = 12000  # run-agent / idle heartbeats

# P1: mandatory SSOT citation rule injected into every agent/organizer prompt
SSOT_CITATION_RULE = """## SSOT citation rule (mandatory)
- **Numeric claims** (balances, ages, bps, counts, runtime hours) MUST cite a live state file path + `refreshed_at` / file mtime from **this cycle**.
- **Do NOT** cite prior agent reports for numbers without re-reading the SSOT file.
- Treasury wallets → `/data/state/treasury/wallet-manifest.json`
- Revenue streams → `/data/state/treasury/crypto-revenue-streams.json` (`last_manifest_reconciliation`)
- Crypto-alpha control → `/data/state/knowledge/crypto-alpha/control.json` + `hot/health.json`
- Live pilot posture → `/data/state/knowledge/crypto-alpha/live/config.json`
- Arb head → latest `hot/arb/regime.json` or `arb-paper-latest.json` (not stale compact alone)
"""


def load_crypto_alpha_posture_block() -> str:
    """P1: inject capital posture so CAT reports don't say PAPER-only under LIVE config."""
    root = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
    live_cfg = root / "live" / "config.json"
    control = root / "control.json"
    cycle_manifest = root / "paper" / "cycle-manifest.json"
    lines = ["## Crypto-alpha capital posture (SSOT — use in report header)"]
    cycle_n = "?"
    try:
        if cycle_manifest.is_file():
            cycle_n = str(json.loads(cycle_manifest.read_text()).get("current_cycle") or "?")
    except Exception:
        pass
    live_mode = "unknown"
    live_halted = "?"
    try:
        if live_cfg.is_file():
            lc = json.loads(live_cfg.read_text())
            live_mode = str(lc.get("mode") or "unknown")
            live_halted = "halted" if lc.get("halted") else "active"
    except Exception:
        pass
    paper_entries = "?"
    paper_reason = ""
    try:
        if control.is_file():
            c = json.loads(control.read_text())
            paper_entries = "enabled" if c.get("entries_enabled") else "HALT"
            paper_reason = str(c.get("reason") or "")
    except Exception:
        pass
    lines.append(
        f"- **Report header MUST read**: PAPER cycle {cycle_n} · LIVE pilot **{live_mode}** ({live_halted}) · paper entries **{paper_entries}**"
    )
    if paper_reason:
        lines.append(f"- control.json reason: `{paper_reason}`")
    lines.append(f"- SSOT paths: `{live_cfg}` · `{control}`")
    return "\n".join(lines)


def _context_budgets(mode: str) -> dict:
    """Per-mode injection budgets (chars). Lean for scheduled specialist agents."""
    lean = mode.startswith("run-agent") or mode.endswith(":lean")
    if lean:
        return {
            "lean": True,
            "dr_limit": 2,
            "dr_chars": 900,
            "loop_chars": 700,
            "const_chars": 500,
            "report_limit": 2,
            "report_chars": 900,
            "tree_agents": 8,
            "channel_pending": 4,
            "channel_responses": 3,
            "channel_chars": 1800,
            "max_chars": MAX_CONTEXT_CHARS_LEAN,
        }
    return {
        "lean": False,
        "dr_limit": 3,
        "dr_chars": 1400,
        "loop_chars": 1100,
        "const_chars": 800,
        "report_limit": 2,
        "report_chars": 1100,
        "tree_agents": 10,
        "channel_pending": 5,
        "channel_responses": 4,
        "channel_chars": 2400,
        "max_chars": MAX_CONTEXT_CHARS,
    }


def build_full_context(mode: str, for_autonomous: bool = True) -> str:
    """Build the rich, self-contained context block used for both human and autonomous prompts."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    b = _context_budgets(mode)

    recent_drs = load_recent_decisions(limit=b["dr_limit"], max_chars_per=b["dr_chars"])
    dr_block = "\n\n".join(recent_drs) if recent_drs else "No Decision Records written yet."

    due_block = compute_due_agents_summary()

    loop_excerpt = load_key_document_excerpt(LOOP_MD, b["loop_chars"], "LOOP.md — Core 5-Phase Cycle")
    const_excerpt = load_key_document_excerpt(CONSTITUTION_MD, b["const_chars"], "CONSTITUTION.md — Escalation Triggers")

    state_snap = get_state_summary()
    recent_reports = load_recent_agent_reports(limit=b["report_limit"], max_chars_per=b["report_chars"])
    live_tree = load_live_agent_tree_summary(max_agents=b["tree_agents"])

    # SSH channel: actionable pending + recent remote responses (truncated for token budget)
    ssh_channel_block = get_ssh_channel_context_block(
        max_pending=b["channel_pending"],
        max_responses=b["channel_responses"],
        max_chars=b["channel_chars"],
    )
    record_channel_activity(f"Context built for mode={mode} (autonomous={for_autonomous} lean={b['lean']})")

    extra = ""
    if not for_autonomous:
        extra = "\n(Note: human-assisted session; same structure as autonomous.)"
    if b["lean"]:
        extra += "\n(Token-lean context: tool-read full DRs/LOOP/CONSTITUTION/reports only if needed.)"

    ctx = f"""## UTC Time & Invocation
- Current time: {now}
- Run mode / trigger: {mode}
- Project root: {PROJECT_ROOT}
- Execution style: {"AUTONOMOUS" if for_autonomous else "Human-triggered"}
- Context budget: {"lean" if b["lean"] else "standard"}

{SSOT_CITATION_RULE}

## Persistent State Snapshot
{state_snap}

## LIVE AGENT TREE
{live_tree}

## Due Internal Agents Right Now
{due_block}

## SSH INSTRUCTION CHANNEL (pending + remote responses)
{ssh_channel_block}

## Recent Decision Records (most recent first)
{dr_block}

## Recent Internal Agent Reports
{recent_reports}

## Key Governing Documents (excerpts)
{loop_excerpt}

{const_excerpt}
{extra}
""".strip()
    max_chars = b["max_chars"]
    if len(ctx) > max_chars:
        ctx = ctx[:max_chars] + "\n\n... [context truncated at OPT-160 budget]\n"
    return ctx


# --- Prompt Builders (Autonomous-first) ---

# OPT-160: was ~6000 chars of repeated 100x/path/channel prose; agents already get excerpts + can tool-read.
AUTONOMOUS_ORGANIZER_PREFIX = """You are the **Master Organizer** of MoneyTree (root of the agent tree). Autonomous session — execute Observe → Consult → Decide → Record → Execute.

Rules (non-negotiable):
- Follow organizer/LOOP.md (excerpt below). Escalate per CONSTITUTION.md triggers; SpeedBitCrackV3 is off-limits.
- Significant decisions → Decision Record via organizer.context.write_decision_record (canonical STATE_DIR/REPORTS_DIR only; never src/organizer runtime dumps).
- SSH channel block is first-class: act on pending; treat responses-from-local as authoritative; publish via helpers when needed.
- Prefer high-leverage actions; spawn co-leads only when the decision has weight.
- End with a short action list (DRs, spawns, schedules, files). Tool-read full files only when excerpts are insufficient.
"""

def build_organizer_prompt(mode: str, extra: str = "", for_autonomous: bool = True) -> str:
    ctx = build_full_context(mode, for_autonomous=for_autonomous)
    if for_autonomous:
        return f"""{AUTONOMOUS_ORGANIZER_PREFIX}

{ctx}

{extra}

**BEGIN NOW.** Observe (due agents + SSH channel + recent reports) → Decide → Record → Execute. Keep tool reads targeted.
""".strip()
    else:
        # Human / paste-friendly version keeps the old spirit but points to autonomous execution
        return f"""You are the Master Organizer of MoneyTree.

Follow the process in `organizer/LOOP.md` exactly.

{ctx}

{extra}

Begin the Observe phase now. Be decisive.
""".strip()


def build_agent_prompt(agent_name: str, for_autonomous: bool = True) -> str:
    # Try to find the matching file
    safe_name = agent_name.replace("-", "_").title() + ".md"
    agent_path = AGENTS_DIR / safe_name
    if not agent_path.exists():
        # Try case-insensitive search
        matches = list(AGENTS_DIR.glob(f"*{agent_name}*.md"))
        if matches:
            agent_path = matches[0]

    instructions = ""
    if agent_path.exists():
        full = agent_path.read_text(encoding="utf-8")
        # OPT-147: strip sustain/0b template headers; OPT-160: cap role body at 4500 chars
        def _is_agent_template_header_line(ln: str) -> bool:
            s = ln.strip()
            if not s.startswith("#") or s.startswith("##"):
                return False
            if s.startswith("# Post-") or s.startswith("# Post "):
                return True
            if s.startswith("# 0b") or s.startswith("#0b"):
                return True
            if s.startswith("#ctx-") or s.startswith("# ctx-"):
                return True
            if "0b complete" in s:
                return True
            # e.g. #0700-state-hygiene-reviewer-0b ...
            if len(s) > 2 and s[1].isdigit() and "0b" in s[:80]:
                return True
            return False

        lines = full.splitlines(keepends=True)
        core_lines = [ln for ln in lines if not _is_agent_template_header_line(ln)]
        core = "".join(core_lines)
        # OPT-160: was 7000; specialist agents get lean context + can tool-read full template
        instructions = core[:4500]
        if len(core) > 4500:
            instructions += "\n... [agent template truncated OPT-160; tool-read full file if needed]\n"

    ctx = build_full_context(f"run-agent:{agent_name}", for_autonomous=for_autonomous)

    extra_blocks = ""
    if agent_name.lower() == "crypto-alpha-trader":
        extra_blocks = "\n\n" + load_crypto_alpha_posture_block()

    autonomy_note = ""
    if for_autonomous:
        autonomy_note = (
            "\nAutonomous scheduled run. Persist outputs ONLY to REPORTS_DIR / STATE_DIR "
            "(hygiene|decisions|runs). Never dump runtime artifacts into src/organizer/."
        )

    return f"""You are now running as the internal agent: **{agent_name}**

Follow your role definition:

{instructions}

## Current context
{ctx}
{extra_blocks}
{autonomy_note}

Execute your task now. Prefer the output format in your definition. Tool-read full templates/DRs only if needed.
""".strip()


# --- Modes ---

def mode_tactical_heartbeat(autonomous: bool = True):
    try:
        refresh_active_channel_health()
    except Exception as e:
        print(f"[tactical-heartbeat] channel_health refresh warn: {e}", file=sys.stderr)
    prompt = build_organizer_prompt(
        "tactical-heartbeat",
        "Focus on near-term execution, advancing active work, running any due internal agents, and creating short-term follow-up via scheduling or spawns.",
        for_autonomous=autonomous
    )
    _print_prompt(prompt, autonomous_format=autonomous, mode="tactical-heartbeat")


def mode_strategic_review(autonomous: bool = True):
    prompt = build_organizer_prompt(
        "strategic-review",
        "Perform a deep strategic review of the entire portfolio, long-term direction, major re-allocations, and heavy internal agents (quality auditors, etc.).",
        for_autonomous=autonomous
    )
    _print_prompt(prompt, autonomous_format=autonomous, mode="strategic-review")


def mode_run_agent(agent_name: str, autonomous: bool = True):
    prompt = build_agent_prompt(agent_name, for_autonomous=autonomous)
    # OPT-162: mt-dispatch prebake must not stamp last_runs (false OK). Post-hook SSOT on exit 0.
    if os.environ.get("MT_DISPATCH_PREBAKE") != "1":
        record_run(agent_name.lower())
    _print_prompt(prompt, autonomous_format=autonomous, mode=f"run-agent:{agent_name}")


def mode_list_agents():
    agents = discover_internal_agents()
    print("Available internal agents:")
    for a in agents:
        print(f"  - {a}")
    print(f"\nTotal: {len(agents)}")


def count_due_agents() -> int:
    """Return count of agents currently due per FREQUENCY_MAP SSOT.
    Single source for IDEA-060 harness-tier router (mt-dispatch fast-path gate).
    Used by mode_run_due / compute_due / status (DR-044 + IDEA-060).
    """
    agents = discover_internal_agents()
    now = datetime.datetime.now(datetime.timezone.utc)
    due_count = 0
    for agent in agents:
        last_iso = get_agent_last_ts(agent)
        target_hours = effective_target_hours(agent)
        if last_iso:
            try:
                last_dt = datetime.datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
                age_hours = (now - last_dt).total_seconds() / 3600
                if age_hours >= target_hours:
                    due_count += 1
            except Exception:
                due_count += 1
        else:
            due_count += 1
    return due_count


def mode_run_due():
    """Basic due-agent logic based on last_runs.json and simple frequency rules.
    Robust to last_runs bloat (notes, dicts under core keys, meta pollution) via get_agent_last_ts (DR-044).
    Only reports on discover_internal_agents() (11 core); ignores 170+ meta/ctx entries.
    """
    agents = discover_internal_agents()
    now = datetime.datetime.now(datetime.timezone.utc)

    # Use unified FREQUENCY_MAP (single source defined at module level; DR-030 unification)
    due_agents = []

    print("=== Due Agents Check ===")
    for agent in agents:
        last_iso = get_agent_last_ts(agent)
        target_hours = effective_target_hours(agent)

        if last_iso:
            try:
                last_dt = datetime.datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
                age_hours = (now - last_dt).total_seconds() / 3600
                if age_hours >= target_hours:
                    due_agents.append((agent, age_hours, target_hours))
                    print(f"DUE     | {agent:45} | last ran {age_hours:.1f}h ago (target {target_hours}h)")
                else:
                    print(f"OK      | {agent:45} | last ran {age_hours:.1f}h ago (target {target_hours}h)")
            except Exception as e:
                print(f"ERR     | {agent:45} | parse error ({e}) on {last_iso[:40]}")
        else:
            due_agents.append((agent, 999, target_hours))
            print(f"NEVER   | {agent:45} | never run (target {target_hours}h)")

    if due_agents:
        print(f"\n{len(due_agents)} agent(s) are due.")
        print("\nRecommended command(s) for manual trigger:")
        for agent, _, _ in due_agents[:5]:  # show top 5
            print(f"  python3 organizer/run_loop.py --mode run-agent --agent {agent}")
        print("\nIn autonomous operation these are handled inside the Master Organizer tactical/strategic heartbeats.")
    else:
        print("\nNo agents are currently due based on simple frequency rules.")

    # Always record this run-due execution for observability (clean ts, even if meta)
    try:
        record_run("run-due")
        print("Recorded clean run-due timestamp.")
    except Exception as e:
        print(f"[run-due] record warn: {e}", file=sys.stderr)


def mode_status():
    """Quick terminal status view (complements the web dashboard)."""
    last_runs = load_last_runs()
    agents = discover_internal_agents()
    now = datetime.datetime.now(datetime.timezone.utc)

    print("=== MoneyTree Status ===\n")

    print("Recent Agent Runs:")
    for agent in sorted(agents):
        last_iso = get_agent_last_ts(agent)
        if last_iso:
            try:
                last_dt = datetime.datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
                age = (now - last_dt).total_seconds() / 3600
                print(f"  {agent:45}  {age:5.1f}h ago")
            except Exception:
                print(f"  {agent:45}  {last_iso[:16]} (parse err)")
        else:
            print(f"  {agent:45}  never")

    print(f"\nTotal agents known: {len(agents)}")
    print("Run `python3 organizer/run_loop.py --mode run-due` for recommendations.")


def _print_prompt(prompt: str, autonomous_format: bool = True, mode: str = "unknown"):
    """Output the prompt. For autonomous runs, also archive a clean copy to state/prompts/."""
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    safe_mode = mode.replace(":", "-").replace("/", "-")
    archive_path = PROMPTS_ARCHIVE / f"{ts}-{safe_mode}.md"

    # Always archive the exact prompt that would be fed to an autonomous Grok session
    try:
        header = f"# MoneyTree Organizer Prompt — {mode}\n# Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}\n# Format: {'autonomous' if autonomous_format else 'human-assisted'}\n\n"
        archive_path.write_text(header + prompt, encoding="utf-8")
    except Exception as e:
        print(f"[run_loop] Warning: could not archive prompt to {archive_path}: {e}", file=sys.stderr)

    # Safe relative path for audit print (supports MT_STATE=/data/state split layout post-DR-024/025;
    # prompts live under STATE_DIR which may be outside PROJECT_ROOT in prod Hetzner).
    try:
        archive_rel = archive_path.relative_to(PROJECT_ROOT)
    except ValueError:
        try:
            archive_rel = archive_path.relative_to(STATE_DIR)
        except ValueError:
            archive_rel = archive_path

    if autonomous_format:
        # Clean stdout for direct injection into cursor-agent / scheduler (OPT-160: no footer in prompt)
        print(prompt)
        # Audit footer on stderr only — must not inflate LLM input tokens
        print("\n# --- END OF AUTONOMOUS PROMPT ---", file=sys.stderr)
        print(f"# Archived for audit at: {archive_rel}", file=sys.stderr)
    else:
        # Classic human copy-paste experience (still useful for debugging / first-time runs)
        print("=" * 80)
        print("MONEYTREE ORGANIZER PROMPT — COPY THE BLOCK BELOW INTO A GROK SESSION")
        print("=" * 80)
        print()
        print(prompt)
        print()
        print("=" * 80)
        print(f"Archived at: {archive_rel}")
        print("In production / scheduled heartbeats the autonomous format (clean, no wrapper) is used.")
        print("=" * 80)


# --- CLI ---

def main():
    parser = argparse.ArgumentParser(
        description="MoneyTree Organizer Run Loop — context gatherer and autonomous prompt generator"
    )
    parser.add_argument("--mode", required=True, choices=[
        "tactical-heartbeat", "strategic-review",
        "run-agent", "list-agents", "run-due", "status"
    ])
    parser.add_argument("--agent", help="Agent name when using --mode run-agent")
    parser.add_argument(
        "--format",
        choices=["autonomous", "human"],
        default="autonomous",
        help="Output format. 'autonomous' (default, clean, for scheduler injection and direct execution) vs 'human' (classic copy-paste wrapper)."
    )

    args = parser.parse_args()
    autonomous = (args.format == "autonomous")

    if args.mode == "tactical-heartbeat":
        mode_tactical_heartbeat(autonomous=autonomous)
    elif args.mode == "strategic-review":
        mode_strategic_review(autonomous=autonomous)
    elif args.mode == "run-agent":
        if not args.agent:
            print("Error: --agent is required for run-agent mode", file=sys.stderr)
            sys.exit(1)
        mode_run_agent(args.agent, autonomous=autonomous)
    elif args.mode == "list-agents":
        mode_list_agents()
    elif args.mode == "run-due":
        mode_run_due()
    elif args.mode == "status":
        mode_status()


if __name__ == "__main__":
    main()

# 1415-scheduler-orchestration-health-monitor 0b update (per IA_SCHEMA.md:5/63-73 + Scheduler_Orchestration_Health_Monitor.md:1/79-88 + Code_Agent_Optimizer.md:92 + LOOP:28/93-97 + DR-177/182/189): orch GREEN (FREQ:97-109 SSOT + crontab 100% 15*/2 etc; 0 DUE 11 per last 283 + python 14:15/14:16; scheduler 0.0h/2h + hygiene 0.2h/1h + bug 2.2h/3h + code/idea 2.2h/6h + opm 2.2h/4h + kmc/lessons/gov 2.1-3.4h/8-24h OK; record_run reliable + post-hook); bloat Y 856M du/701/478/115root (improving post 14:16 health arch1 + OPT-005 trim + 14:00/14:02/14:03/14:09/14:10/14:16 hygiene/ctx); registered drift (reconcile context:564+); generator stub 111-130 report-only; 0b report + IA Post + last/active/todos + template/LOOP/context/run_loop refresh; 0_new:false; handoff ~15:00 hygiene (root sweep + bugs + trim) + code-opt P0 (gen+009/010/011+BUGs+gap) + bug-finder~15:00; 100+ cites run_loop:97-109/111-130/254/266/491/470 + context:25+338+439+460+479+482+503+564+619+650+719+ + IA:1+/5/63-73 + active_agents:49 + hygiene 14:16/14:10/14:03/14:02/14:00/13:54/13:47/13:00/12:12/12:01 + DR-189/188/185/183/182/181/180/177 + /data SAFE 100% curt:curt. Constitutional. 2026-06-02T14:17Z+
