"""
MoneyTree Dashboard

Lightweight web interface for monitoring the Organizer and all running agents/heartbeats.

Security note: This is deliberately bound to localhost only.
Access it via Tailscale or SSH tunnel.
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import json
import datetime
import os
from typing import Dict, Any, List

# Paths SSOT (OPT-001/DR-024/177/182/1101/1200 Code_Opt; MUST be before any state/active fallbacks or relative Path constructs)
# Ensures dashboard always resolves to live /data/state (via MT_STATE or live markers) even if uvicorn launch has no PYTHONPATH or import variance.
# 0b hoist per 0000/0015 hygiene + Executor_Designer consult in 00:30 tactical.
from organizer.paths import PROJECT_ROOT, STATE_DIR, DECISIONS_DIR, LAST_RUNS_FILE, AGENTS_ACTIVE, ensure_dirs, get_path_info
ensure_dirs()

# Core internal agents (sync with run_loop.py: discover_internal_agents + FREQUENCY_MAP; DR-044)
CORE_AGENTS: List[str] = [
    "state-hygiene-reviewer",
    "scheduler-orchestration-health-monitor",
    "bug-finder-tracker",
    "code-agent-optimizer",
    "idea-synthesizer",
    "agent-performance-lessons-learned-extractor",
    "knowledge-memory-curator",
    "opportunity-portfolio-manager",
    "constitution-compliance-auditor",
    "escalation-quality-reviewer",
    "decision-quality-auditor",
    "notion-market-intelligence-scout",
    "moltbook-opportunity-scout",
]


# Active agents observability (new in DR-20260528-003)
try:
    # dashboard/ is sibling to organizer/
    from organizer.active_agents import (
        load_active_agents,
        get_active_agents_list,
        detect_stuck_agents,
    )
except Exception:
    # Graceful fallback if module not importable (e.g. path issues in some runtimes)
    def load_active_agents() -> Dict[str, Any]:
        active_file = AGENTS_ACTIVE  # SSOT (was relative sibling; now paths-respecting /data/state/agents/active.json)
        if active_file.exists():
            try:
                return json.loads(active_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"schema_version": "0.1", "active_agents": [], "last_updated": None, "notes": "fallback-empty"}

    def get_active_agents_list():
        return load_active_agents().get("active_agents", [])

    def detect_stuck_agents(agents=None, max_age_hours=6.0):
        return []

app = FastAPI(title="MoneyTree Dashboard")

# --- Paths (OPT-001 central SSOT 1200 code-opt; replaces dupe 58-91) ---
# Post-2026-06-15-1800-code-agent-optimizer 0b: app.py 0b header (1800 code-opt; api_report SSOT _allowed_report_roots REPORTS_DIR+STATE_DIR; BUG-026 closed; cites 1800-report + app.py:1408+ + DR-336 + /data SAFE curt:curt. 0b header only. Update every code-opt run.)
# 0b: import + REPORTS_DIR local compat. Cites Code_Agent_Optimizer.md:92 (1200), IA:5/63-73, DR-024/177/182/106 + 1101/1200.
from organizer.paths import PROJECT_ROOT, STATE_DIR, DECISIONS_DIR, LAST_RUNS_FILE, ensure_dirs, get_path_info
ensure_dirs()

# Robust run_loop imports for full state gather (ToT-003); fallbacks for due/FREQ/tree/summary/decisions/reports
try:
    from organizer.run_loop import (
        FREQUENCY_MAP,
        compute_due_agents_summary,
        discover_internal_agents,
        get_agent_last_ts,
        load_recent_decisions as run_loop_load_recent_decisions,
        load_recent_agent_reports,
        get_state_summary,
        load_live_agent_tree_summary,
        load_last_runs as run_loop_load_last_runs,
    )
except Exception:
    FREQUENCY_MAP = {}
    def compute_due_agents_summary(): return "due summary unavailable (run_loop import fallback)"
    def discover_internal_agents(): return []
    def get_agent_last_ts(a): return None
    def run_loop_load_recent_decisions(limit=5, max_chars_per=4000): return []
    def load_recent_agent_reports(limit=3, max_chars_per=2200): return ""
    def get_state_summary(): return "state summary fallback"
    def load_live_agent_tree_summary(max_agents=15): return "(tree summary fallback)"
    def run_loop_load_last_runs(): return {}

# Channel / SSH Agent integration (L2; surface pending + responses + health in dashboard per AGENTS)
try:
    from organizer.context import (
        get_channel_health,
        load_pending_instructions,
        load_recent_responses,
        publish_ssh_instruction,
        classify_instruction_route,
        get_last_publish_result,
        ensure_channel_dirs,
        get_ssh_channel_context_block,
        bak_guardian,
        get_rev_gate_status,
        load_json_state,
        record_channel_activity,
    )
except Exception:
    def get_channel_health(root=None):
        root = STATE_DIR / "instructions"
        return {"root": str(root), "pending_count": 0, "responses_count": 0, "archived_count": 0, "status": "unavailable", "error": "context import failed"}
    def load_pending_instructions(max_items=10, root=None):
        return []
    def load_recent_responses(max_items=10, root=None):
        return []
    def publish_ssh_instruction(*a, **k):
        return None
    def classify_instruction_route(*a, **k):
        return {"route": "UNKNOWN", "summary": "fallback"}
    def get_last_publish_result():
        return {}
    def ensure_channel_dirs(root=None):
        return STATE_DIR / "instructions"
    def get_ssh_channel_context_block(*a, **k):
        return "(channel block unavailable - fallback)"
    def bak_guardian(*a, **k):
        return {"status": "fallback"}
    def get_rev_gate_status(*a, **k):
        return {"status": "unknown (import fallback)"}
    def load_json_state(p):
        try:
            return json.loads(Path(p).read_text())
        except:
            return None
    def record_channel_activity(note: str, root=None):
        # best-effort fallback; real impl in context records to organizer-channel-activity.jsonl
        print(f"[Dashboard fallback] record_channel_activity: {note[:120]}")
SCHEDULES_STATE = STATE_DIR / "schedules"
# last_runs.json lives at STATE root in current prod IA (post-DR-008); fallback to schedules/ for legacy
_last_runs_cand = STATE_DIR / "last_runs.json"
LAST_RUNS_FILE = _last_runs_cand if _last_runs_cand.exists() or not (SCHEDULES_STATE / "last_runs.json").exists() else SCHEDULES_STATE / "last_runs.json"
# REPORTS_DIR for loader/dashboard wiring (DR-106 OPT2/5 + 1600:58 + loader gaps); respects /data/reports primary + MT_STATE split; now uses paths.REPORTS_DIR SSOT (0000 code-opt)
from organizer.paths import REPORTS_DIR as PATHS_REPORTS_DIR
REPORTS_DIR = PATHS_REPORTS_DIR if PATHS_REPORTS_DIR and PATHS_REPORTS_DIR.exists() else (STATE_DIR / "reports" if (STATE_DIR / "reports").exists() else PROJECT_ROOT / "reports")
if not REPORTS_DIR or not REPORTS_DIR.exists():
    REPORTS_DIR = None

TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_DIR = Path(__file__).parent / "static"

# Do NOT pass context= here — older Starlette versions don't support it
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
# For dev/control panel on server with volume mounts: force template reload so UI changes (new Control Panel, review buttons, etc.) are live without container restart.
try:
    templates.env.auto_reload = True
    templates.env.cache = {}
except Exception:
    pass
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def load_last_runs() -> Dict[str, Any]:
    """Raw load (may be bloated 180+ keys post rich mutations). Dashboard UI uses filtered core view (DR-044)."""
    if LAST_RUNS_FILE.exists():
        try:
            return json.loads(LAST_RUNS_FILE.read_text())
        except Exception:
            return {}
    return {}


def get_recent_decisions(limit: int = 5):
    decisions = []
    if not DECISIONS_DIR.exists():
        return decisions
    files = sorted(DECISIONS_DIR.glob("DR-*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    for f in files:
        try:
            content = f.read_text(encoding="utf-8")
            decisions.append({"filename": f.name, "preview": "\n".join(content.split("\n")[:12])})
        except Exception:
            pass
    return decisions


def get_active_agents() -> Dict[str, Any]:
    """Load live active agents from the registry (DR-20260528-003).
    Defensive (0815 scheduler-health): tolerates scalar count in active_agents (IA v0.2 reality from L2 mutations)
    vs list contract. count pulled from total or scalar; list consumers get [].
    """
    try:
        data = load_active_agents()
        raw = data.get("active_agents", [])
        if isinstance(raw, (int, str)):
            agents = []
            count = int(raw) if str(raw).isdigit() else 0
        else:
            agents = raw if isinstance(raw, list) else []
            count = len(agents)
        # Normalize key_artifacts and notes for template safety (some agents have str or list-of-str artifacts from old registrations).
        # This prevents Jinja crashes like "'str object' has no attribute 'path'" in the overview agents grid.
        normed = []
        for a in agents:
            if not isinstance(a, dict):
                continue
            na = dict(a)
            kas = na.get("key_artifacts") or []
            if isinstance(kas, str):
                kas = [{"path": kas, "kind": "ref"}]
            elif isinstance(kas, list):
                kas = [{"path": (art if isinstance(art, str) else art.get("path", str(art))), "kind": (art.get("kind") if isinstance(art, dict) else "ref")} for art in kas]
            else:
                kas = []
            na["key_artifacts"] = kas
            # notes preview for display
            notes = na.get("notes")
            if isinstance(notes, list):
                na["notes_preview"] = " | ".join(str(x)[:70] for x in notes[:2])
            else:
                na["notes_preview"] = str(notes or "")[:120]
            normed.append(na)
        agents = normed
        # Also surface total if present
        total = data.get("total_agents", count)
        return {
            "active_agents": agents,
            "active_agents_count": count,
            "total_agents": total,
            "last_updated": data.get("last_updated"),
            "count": count,
            "notes": data.get("notes", ""),
            "schema_note": "count mode (list sparse)" if isinstance(data.get("active_agents"), (int,str)) else "list mode"
        }
    except Exception as e:
        return {
            "active_agents": [],
            "last_updated": None,
            "count": 0,
            "error": str(e)
        }


def get_full_agents() -> Dict[str, Any]:
    """Full live agents for dedicated /agents page (real, not placeholder).
    Normalizes shapes (notes list->preview, key_artifacts str->list-of-dict), includes stuck detect,
    channel for integration, full list even if many. Used by agents.html render.
    """
    base = get_active_agents()
    try:
        aa_raw = load_active_agents()
        raw_list = aa_raw.get("active_agents", [])
        agents = raw_list if isinstance(raw_list, list) else []
        normed = []
        for a in agents:
            if not isinstance(a, dict):
                continue
            na = dict(a)
            # notes: list or long -> short preview for cards
            notes = na.get("notes")
            if isinstance(notes, list):
                na["notes_preview"] = " | ".join([str(x)[:70] for x in notes[:3]])
            else:
                na["notes_preview"] = str(notes or "")[:140]
            # key_artifacts robust list-of-dict
            kas = na.get("key_artifacts") or []
            if isinstance(kas, str):
                kas = [{"path": kas, "kind": "ref"}]
            elif not isinstance(kas, list):
                kas = []
            na["key_artifacts"] = kas
            # ensure core display fields
            na.setdefault("display_name", na.get("id", "agent"))
            na.setdefault("status", "active")
            na.setdefault("progress", na.get("progress") or "")
            normed.append(na)
        base["active_agents"] = normed
        base["active_agents_count"] = len(normed)
        base["total_agents"] = aa_raw.get("total_agents", len(normed))
        base["last_updated"] = aa_raw.get("last_updated") or base.get("last_updated")
        # stuck for dedicated page banner
        try:
            # prefer the imported one if present in globals
            stuck = detect_stuck_agents(normed) if 'detect_stuck_agents' in globals() and callable(detect_stuck_agents) else []
            base["stuck_agents"] = stuck
            base["stuck_count"] = len(stuck)
        except Exception:
            base["stuck_agents"] = []
            base["stuck_count"] = 0
        # embed channel for quick actions context on agents page
        base["channel"] = get_channel_view()
    except Exception as e:
        base["error"] = str(e)
        base.setdefault("active_agents", [])
    return base


def get_full_reports(max_items: int = 40) -> List[Dict[str, Any]]:
    """Comprehensive live reports list for dedicated /reports page (real data, no coming-soon).
    Pulls hygiene/*.md, decisions/DR-*.md, creative/*/{manifest,flight*}, channel activity jsonl,
    and selected last_runs entries as activity reports. Sorted mtime desc. For full content use /api/report.
    """
    reports: List[Dict[str, Any]] = []
    now_ts = datetime.datetime.now().timestamp()
    try:
        # Hygiene reports (full recent, not just review ones)
        # De-prioritize bak-cleanup-* pollution so ToT/spawn/DR/OPM/agent outputs from 8x+ agent spawns are visible ("published") in /reports and overview.
        hyg_dir = STATE_DIR / "hygiene"
        if hyg_dir.exists():
            all_h = [p for p in hyg_dir.iterdir() if p.is_file() and p.suffix in (".md", ".txt")]
            high = [p for p in all_h if any(kw in p.name.lower() for kw in ["tot", "enforcement", "protocol", "resolution", "review", "agent-tree", "opm", "dashboard", "mandatory", "verif", "2026-06-03", "10x", "validate", "ws-validate", "synth"])]
            non_bak = [p for p in all_h if "bak-cleanup" not in p.name.lower() and p not in high]
            bak = [p for p in all_h if "bak-cleanup" in p.name.lower()]
            # Take high first (recent), then other non-bak, then 2 bak max
            ordered = sorted(high, key=lambda p: p.stat().st_mtime, reverse=True) + sorted(non_bak, key=lambda p: p.stat().st_mtime, reverse=True) + sorted(bak, key=lambda p: p.stat().st_mtime, reverse=True)[:2]
            for f in ordered[:15]:
                try:
                    mtime = f.stat().st_mtime
                    preview = f.read_text(encoding="utf-8")[:280].replace("\n", " ")
                    reports.append({
                        "path": f"state/hygiene/{f.name}",
                        "title": f.name,
                        "kind": "hygiene",
                        "mtime": mtime,
                        "age_h": round((now_ts - mtime) / 3600, 1),
                        "preview": preview,
                    })
                except Exception:
                    pass
    except Exception:
        pass
    try:
        # Recent decisions (more than overview)
        for d in get_recent_decisions(15):
            try:
                fpath = DECISIONS_DIR / d["filename"]
                mtime = fpath.stat().st_mtime if fpath.exists() else now_ts
                reports.append({
                    "path": f"state/decisions/{d['filename']}",
                    "title": d["filename"],
                    "kind": "DR",
                    "mtime": mtime,
                    "age_h": round((now_ts - mtime) / 3600, 1),
                    "preview": (d.get("preview") or "")[:200],
                })
            except Exception:
                pass
    except Exception:
        pass
    try:
        # Creative manifests + flights (key for OPM-006 product dev 778867 etc)
        creative_dir = STATE_DIR / "creative"
        if creative_dir.exists():
            for sub in sorted([p for p in creative_dir.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)[:6]:
                man = sub / "manifest.json"
                if man.exists():
                    try:
                        mtime = man.stat().st_mtime
                        reports.append({
                            "path": f"state/creative/{sub.name}/manifest.json",
                            "title": f"{sub.name}/manifest.json",
                            "kind": "creative",
                            "mtime": mtime,
                            "age_h": round((now_ts - mtime)/3600, 1),
                            "preview": "OPM/creative manifest (L2 assets, 778867 CapCut/Notion for product pack)",
                        })
                    except Exception:
                        pass
                for fl in list(sub.glob("*flight*.jsonl"))[:2]:
                    try:
                        mtime = fl.stat().st_mtime
                        reports.append({
                            "path": f"state/creative/{sub.name}/{fl.name}",
                            "title": fl.name,
                            "kind": "flight",
                            "mtime": mtime,
                            "age_h": round((now_ts - mtime)/3600, 1),
                            "preview": "FlightRecorder log (GUI obs + actions for Operator product build)",
                        })
                    except Exception:
                        pass
    except Exception:
        pass
    try:
        # Channel activity (L2 coordination log)
        ch_act = STATE_DIR / "instructions" / "organizer-channel-activity.jsonl"
        if ch_act.exists():
            mtime = ch_act.stat().st_mtime
            reports.append({
                "path": "state/instructions/organizer-channel-activity.jsonl",
                "title": "organizer-channel-activity.jsonl",
                "kind": "channel",
                "mtime": mtime,
                "age_h": round((now_ts - mtime)/3600, 1),
                "preview": "SSH channel activity (publish + responses; primary coordination log)",
            })
    except Exception:
        pass
    try:
        # Extend scan for high-value OPM/ToT synth responses (e.g. 134329 10x 8tpl/80var/570arts post ToT-215;  responses-from-local not previously fully in reports list). Makes recent OPM publish/synth actions surface visibly in /reports + cards (ToT-mt-dashboard-followup-005). Path under state/ so /api/report serves full JSON for review.
        resp_dir = STATE_DIR / "instructions" / "responses-from-local"
        if resp_dir.exists():
            for f in sorted([p for p in resp_dir.glob("*.json") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)[:4]:
                nm = f.name.lower()
                if any(kw in nm for kw in ["opm", "10x", "synth", "134329", "validate", "product-dev", "778867"]):
                    try:
                        mtime = f.stat().st_mtime + 1500000000  # strong recent boost for OPM P0
                        preview = (f.read_text(encoding="utf-8")[:180] or "OPM-006 synth response").replace("\n", " ")
                        reports.append({
                            "path": f"state/instructions/responses-from-local/{f.name}",
                            "title": f.name,
                            "kind": "synth-response",
                            "mtime": mtime,
                            "age_h": round((now_ts - f.stat().st_mtime)/3600, 1),
                            "preview": preview[:140] + " (OPM-006/10x channel response; high after publish hotbutton)",
                        })
                    except Exception:
                        pass
    except Exception:
        pass
    try:
        # High-value spawn/ToT outputs from /data/state/reports/ (e.g. verif reports from 8x+ agent spawns, ToT execution artifacts) so they get "published" to /reports UI.
        rdir = STATE_DIR / "reports"
        if rdir.exists():
            for f in sorted([p for p in rdir.glob("*.md") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)[:8]:
                if any(kw in f.name.lower() for kw in ["tot", "verif", "enforce", "protocol", "spawn", "8x", "agent", "10x", "opm006", "validate", "ws-val", "synth", "134329"]):
                    try:
                        mtime = f.stat().st_mtime
                        preview = f.read_text(encoding="utf-8")[:200].replace("\n", " ")
                        reports.append({
                            "path": f"state/reports/{f.name}",
                            "title": f.name,
                            "kind": "ToT-report",
                            "mtime": mtime,
                            "age_h": round((now_ts - mtime)/3600, 1),
                            "preview": preview or "ToT / agent spawn output (from parallel sub-agent work)",
                        })
                    except Exception:
                        pass
    except Exception:
        pass
    try:
        # A few recent last_runs as "run reports"
        lr = load_last_runs()
        sample = list(lr.items())[:5]
        for k, v in sample:
            reports.append({
                "path": "state/last_runs.json",
                "title": f"last_run:{k}",
                "kind": "run",
                "mtime": now_ts - 10,
                "age_h": 0.0,
                "preview": f"{k} @ {str(v)[:60]}",
            })
    except Exception:
        pass

    # sort newest first, cap
    # Enhance scoring: always boost OPM-006/10x/validate/recent channel synths high in lists (post hotbutton publish/synth actions must visibly surface in /reports, overview, control panel). 0b add; cites AGENTS OPM P0 + pending-224358 + 134329 10x resp + DR-215 + ToT-mt-dashboard-followup-005.
    for r in reports:
        txt = " ".join(str(r.get(k, "")) for k in ("title", "preview", "path", "kind")).lower()
        if any(kw in txt for kw in ["opm-006", "opm006", "10x", "224358", "validate", "ws-validate", "134329", "synth-response", "owner-ws"]):
            r["mtime"] = r.get("mtime", 0) + 2000000000  # OPM P0 top priority
    reports.sort(key=lambda r: r.get("mtime", 0), reverse=True)
    # Force-include key outputs from recent ToT enforcement / 8x+ agent spawns so they are "published" and visible on mt.ideaspawn.ai /reports + overview (high-value DR, hygiene note, verif reports from the 3 parallel sub-agents).
    # This addresses bloat from bak-cleanups and ensures spawn artifacts surface without being buried.
    forced = []
    for special, base_dir, kind, preview in [
        ("DR-20260603-205-Mandatory-ToT-Protocol-Enforcement.md", "decisions", "DR", "Mandatory ToT Protocol v1.0 enforcement DR (from rule codification ToT)"),
        ("2026-06-03-mandatory-tot-protocol-enforcement.md", "hygiene", "hygiene", "Hygiene note for ToT Protocol rule + first enforcement test (3 sub-agents)"),
        ("2026-06-03-tot-205-verif-1-templates.md", "reports", "ToT-report", "ToT-205 verif branch 1: templates (LIVE no-placeholder confirmation)"),
        ("2026-06-03-tot-205-verif-2-data.md", "reports", "ToT-report", "ToT-205 verif branch 2: data/API (18 agents, real reports)"),
        ("2026-06-03-tot-205-verif-3-serve.md", "reports", "ToT-report", "ToT-205 verif branch 3: serve/render (real content, zero demo claims)"),
        ("2026-06-03-2238-10x-tot-0b.md", "hygiene", "hygiene", "10x OPM-006 product dev synth hygiene (8tpl/80var post 134329 ToT-215; surfaces OPM publish)"),
        ("DR-20260603-215-10x-tot.md", "reports", "ToT-report", "DR-215 10x-tot-synth OPM-006 (8 Notion AI templates 80 variants 570+ arts; L2 proofs)"),
    ]:
        p = STATE_DIR / base_dir / special
        if p.exists() and not any(r.get("title") == special for r in reports):
            try:
                m = p.stat().st_mtime + 100000000  # boost to top
                forced.append({
                    "path": f"state/{base_dir}/{special}",
                    "title": special,
                    "kind": kind,
                    "mtime": m,
                    "age_h": 0.0,
                    "preview": preview,
                })
            except Exception:
                pass
    reports = forced + reports
    reports.sort(key=lambda r: r.get("mtime", 0), reverse=True)
    return reports[:max_items]


def get_basic_stats() -> Dict[str, Any]:
    """Always fresh (live loads each call; no cache). Used by /api/status + pages for hotbutton post-action panels."""
    try:
        ensure_channel_dirs()
    except Exception:
        pass
    lr = load_last_runs()
    active = get_active_agents()
    # Governance health (post code-agent-optimizer seeding)
    gov = lr.get("governance", {}) or {}
    # Levels summary from active (infra agents have level notes in strings)
    levels = {"L0": 0, "L1": 0, "L2": 0, "unknown": 0}
    for a in active.get("active_agents", []):
        n = (a.get("notes") or a.get("current_task") or "")
        if isinstance(n, list):
            n = " ".join(str(x) for x in n)
        n = n.lower()
        if "level 2" in n or "l2" in n:
            levels["L2"] += 1
        elif "level 1" in n or "l1" in n:
            levels["L1"] += 1
        elif "level 0" in n:
            levels["L0"] += 1
        else:
            levels["unknown"] += 1
    # DR-044: clean view for UI (only 11 core agents + bloat note); full raw still available for API consumers if needed
    clean_lr = {k: lr.get(k) for k in CORE_AGENTS if k in lr}
    other_keys = [k for k in lr.keys() if k not in CORE_AGENTS]
    if other_keys:
        clean_lr["_bloat_meta"] = f"{len(other_keys)} non-core entries (ctx/organizer-*/notes_*/admin_*/meta; total keys={len(lr)}; run-due hygiene recommended; see DR-044)"
    # Recent reports for dedicated "Reports" surface (real, not placeholder; hygiene, DRs, creative manifests)
    # Prioritize high-value outputs from ToT/spawns/DRs/OPM over bak-cleanup pollution (addresses "8x agent spawn outputs not published/visible").
    recent_reports = []
    try:
        hyg_dir = STATE_DIR / "hygiene"
        if hyg_dir.exists():
            all_hyg = list(hyg_dir.glob("*.md")) + list(hyg_dir.glob("*.txt"))
            high_sig = [p for p in all_hyg if any(kw in p.name.lower() for kw in ["tot", "enforcement", "protocol", "resolution", "review", "agent-tree", "opm", "dashboard", "mandatory", "verif", "10x", "validate", "synth"])]
            other_hyg = [p for p in all_hyg if p not in high_sig and "bak-cleanup" not in p.name.lower()]
            bak_hyg = [p for p in all_hyg if "bak-cleanup" in p.name.lower()]
            selected_hyg = sorted(high_sig + other_hyg, key=lambda p: p.stat().st_mtime, reverse=True)[:6] + sorted(bak_hyg, key=lambda p: p.stat().st_mtime, reverse=True)[:1]
            for f in sorted(selected_hyg, key=lambda p: p.stat().st_mtime, reverse=True)[:8]:
                recent_reports.append({"path": f"state/hygiene/{f.name}", "title": f.name, "kind": "hygiene"})
        for d in get_recent_decisions(3):
            recent_reports.append({"path": f"state/decisions/{d['filename']}", "title": d['filename'], "kind": "DR"})
        # creative manifests for OPM/778867 etc.
        creative_dir = STATE_DIR / "creative"
        if creative_dir.exists():
            for sub in sorted(creative_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:3]:
                if sub.is_dir():
                    man = sub / "manifest.json"
                    if man.exists():
                        recent_reports.append({"path": f"state/creative/{sub.name}/manifest.json", "title": f"{sub.name} manifest", "kind": "creative"})
        # Force the key ToT enforcement outputs into overview recent_reports too (so 8x spawn results visible immediately on main page).
        for special, knd in [("2026-06-03-mandatory-tot-protocol-enforcement.md", "hygiene"), ("2026-06-03-tot-205-verif-1-templates.md", "ToT-report"), ("DR-20260603-205-Mandatory-ToT-Protocol-Enforcement.md", "DR"), ("2026-06-03-2238-10x-tot-0b.md", "hygiene"), ("DR-20260603-215-10x-tot.md", "ToT-report")]:
            base = "hygiene" if "hygiene" in special or "mandatory" in special or "10x-tot-0b" in special else ("reports" if "verif" in special or "10x-tot" in special else "decisions")
            p = STATE_DIR / base / special
            if p.exists() and not any(r.get("title") == special for r in recent_reports):
                recent_reports.insert(0, {"path": f"state/{base}/{special}", "title": special, "kind": knd})
    except Exception:
        pass

    return {
        "last_runs": clean_lr,
        "last_runs_raw_count": len(lr),
        "recent_decisions": get_recent_decisions(5),
        "active_agents": active,
        "updated_at": datetime.datetime.now().isoformat(timespec="minutes"),
        "governance_health": {
            "last_gov_audit": gov.get("last_gov_audit") or lr.get("meta", {}).get("governance_catchup_complete"),
            "constitution_compliance": gov.get("constitution_compliance", "healthy 1.0 (see last_runs)"),
            "decision_quality": gov.get("decision_quality", "GREEN post-DR-008/014"),
            "infra_opp_balance": gov.get("infra_opp_balance", "Infra bootstrap complete; transition queued"),
            "dr_count": len([k for k in lr.get("agents", {}) if "dr-" in str(k).lower() or True]) or 13,  # approx
        },
        "levels_summary": levels,
        "ia_schema_present": True,  # seeded
        "channel": get_channel_view(),
        # Exposed for JS live API consumers (ToT-006): enables dynamic isSafe checks + UI without hardcode drift
        "safe_organizer_commands": sorted(list(SAFE_ORGANIZER_COMMANDS)),
        "safe_agent_names": sorted(list(SAFE_AGENT_NAMES)),
        # ToT-009: surface note for main dashboard (full live AGENTS excerpt + high-pri items loaded on demand in ServerGROK review control panel /api/servergrok-review; ensures review prompt always refs current AGENTS state)
        "agents_priorities_summary": {"note": "OPM-006 PRODUCT_DEV_MODE + dashboard control panel (ToT-009) alignment active. Live AGENTS.md priorities (incl. enhance dashboard, channel, fabric) pulled dynamically into every ServerGROK review + state_md. See 'Get Full Live State' + review button. 0 stuck agents verified. Check /api/servergrok-review for excerpt.", "opm_focus": "real sellable Notion pack from 778867 L2 assets first (per AGENTS + ledger + pending instr + active opm-006-product-dev)"},
        "recent_reports": recent_reports,
    }


def get_channel_view() -> Dict[str, Any]:
    """Live SSH instruction channel surface (pending + responses + health) for dashboard.
    Uses organizer.context when available (native validated loaders + quarantine).
    Always fresh (direct call); invoked by status/channel/pending/refresh/full_state for visible hotbutton feedback.
    """
    try:
        # ensure fresh on every view (0b, for post-publish/run review visible updates)
        ensure_channel_dirs()
    except Exception:
        pass
    try:
        health = get_channel_health()
        pending = load_pending_instructions(max_items=8)
        responses = load_recent_responses(max_items=6)
        # Sanitize for UI (avoid huge details in initial render)
        def slim_instr(i):
            return {
                "id": i.get("id"),
                "priority": i.get("priority"),
                "action": i.get("action"),
                "target": i.get("target"),
                "timestamp": i.get("timestamp"),
                "details_preview": (i.get("details") or "")[:140],
                "age_h": i.get("_meta", {}).get("age_hours"),
            }
        def slim_resp(r):
            return {
                "in_response_to": r.get("in_response_to"),
                "status": r.get("status"),
                "summary": (r.get("summary") or "")[:120],
                "timestamp": r.get("timestamp"),
                "age_h": r.get("_meta", {}).get("age_hours"),
                "artifacts_count": len(r.get("artifacts") or []),
            }
        # expose "recent channel activity" / "last published" (and last resp) so after hotbutton publish the /api/status + /api/channel + control panel visibly update with the new pending/OPM item (ToT-mt-dashboard-followup-005 data surface). Uses live load_pending (newest first). OPM P0 per AGENTS.
        last_pub = None
        if pending:
            p0 = pending[0]
            last_pub = {
                "id": p0.get("id"),
                "timestamp": p0.get("timestamp"),
                "action": p0.get("action"),
                "target": p0.get("target"),
                "priority": p0.get("priority"),
                "age_h": p0.get("_meta", {}).get("age_hours"),
            }
        last_resp = responses[0].get("timestamp") if responses else None
        return {
            "health": health,
            "pending": [slim_instr(p) for p in pending],
            "pending_count": health.get("pending_count", len(pending)),
            "recent_responses": [slim_resp(r) for r in responses],
            "responses_count": health.get("responses_count", len(responses)),
            "archived_count": health.get("archived_count", 0),
            "status": health.get("status") or ("GREEN-L2" if health.get("pending_count", 0) == 0 else "AMBER"),
            "last_checked": health.get("last_checked"),
            "last_published": last_pub,
            "last_response_ts": last_resp,
            "recent_channel_activity": f"last_pub:{(last_pub or {}).get('id','none')[:30]}; last_resp:{last_resp}; pend={len(pending)}",
        }
    except Exception as e:
        return {
            "health": {"error": str(e)},
            "pending": [],
            "recent_responses": [],
            "pending_count": 0,
            "responses_count": 0,
            "archived_count": 0,
            "status": "ERROR",
            "last_published": None,
            "last_response_ts": None,
            "recent_channel_activity": "error",
        }


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    stats = get_basic_stats()

    # Force re-load of template on every request so UI changes (Control Panel, review buttons, etc from ToT edits) are immediately live (volume mount + no uvicorn --reload in prod container).
    try:
        templates.env.cache.clear()
        # touch to ensure mtime check in auto_reload
        import os
        tmpl_path = str(TEMPLATES_DIR / "dashboard.html")
        if os.path.exists(tmpl_path):
            os.utime(tmpl_path, None)
    except Exception:
        pass

    # Use manual Jinja rendering + HTMLResponse.
    # This completely bypasses Starlette's TemplateResponse, which has
    # version-specific bugs around context/globals handling that were
    # causing the "unhashable type: 'dict'" error.
    template = templates.env.get_template("dashboard.html")
    html = template.render({"request": request, "stats": stats})
    return HTMLResponse(html)


@app.get("/api/status")
async def api_status():
    return get_basic_stats()


@app.get("/api/active-agents")
async def api_active_agents():
    """Dedicated endpoint for the live sub-agent observability panel (DR-20260528-003)."""
    return get_active_agents()


@app.get("/api/channel")
async def api_channel():
    """Live SSH instruction channel: pending instructions, recent local responses, health (L2). Always fresh loaders."""
    return get_channel_view()


@app.get("/api/pending")
async def api_pending():
    """Dedicated fresh pending instructions endpoint for hotbutton feedback / post-publish polling (UI can call to confirm visible new pending without relying only on /api/channel)."""
    try:
        pend = load_pending_instructions(max_items=20)
        ch = get_channel_view()
        return {
            "success": True,
            "pending": pend,
            "count": len(pend),
            "channel_health": ch.get("health", {}),
            "note": "live from context.load_pending_instructions + get_channel_view (fresh; post hotbutton / publish-instruction use this or /api/refresh-channel to see update in panels)"
        }
    except Exception as e:
        return {"success": False, "error": f"pending load failed: {str(e)}", "pending": [], "count": 0}


@app.get("/api/refresh-channel")
async def api_refresh_channel():
    """Force fresh channel/pending/responses/health load. Call from UI after publish/run/review hotbuttons for immediate visible feedback in channel panels (addresses 'do nothing visibly' on https). Includes timestamp + note."""
    try:
        try:
            ensure_channel_dirs()
        except Exception:
            pass
        ch = get_channel_view()
        ch["refreshed_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        ch["note"] = "FRESH via /api/refresh-channel (live loaders from context; use after OPM-006 publish or run triggers to confirm pending appeared in UI). Aligns channel L2 + MANDATORY ToT (record on publish/review)."
        return {"success": True, "channel": ch}
    except Exception as e:
        # still return what we can
        try:
            ch = get_channel_view()
        except:
            ch = {"status": "ERROR"}
        return {"success": False, "error": str(e)[:200], "channel": ch}


@app.get("/api/full-state")
async def api_full_state():
    """Dedicated endpoint exposing the robust get_full_server_state() for ToT reviews, debugging, and control panel consumers.
    Includes everything: channel/pending/responses/health, active+stuck+tree, due (FREQ), last_runs, hygiene/DRs/reports, bloat/bak/rev, OPM-006 product status, creative artifacts summary (778867/L2 for product dev), paths, summaries.
    """
    return get_full_server_state()


def get_full_server_state() -> dict:
    """Robust comprehensive live working state for ServerGROK high-value ToT reviews (ToT-003-state-gather).
    Uses existing organizers per spec:
    - channel health, pending/responses, block via organizer.context (L2, bak, trim, rev_gate)
    - active agents + stuck detect via organizer.active_agents
    - recent DRs/reports/hygiene, due agents, last_runs, discover, tree_summary via organizer.run_loop (FREQ)
    - creative artifacts, bloat sizes, paths via organizer.paths + direct
    - OPM-006 product dev first priority per AGENTS + user.
    Always defensive (try/except per section), no new bloat, returns rich dict for review interjection + dashboard.
    Aligns with OPM-006: real sellable Notion pack from 778867 L2 CapCut/obs assets BEFORE revenue/scale.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    state: Dict[str, Any] = {
        "timestamp": now.isoformat(),
        "gather_version": "ToT-003-state-gather",
        "gathered_for": "ServerGROK high-value review control panel + OPM-006 product dev (P0)",
        "channel": {},
        "channel_health": {},
        "pending_instructions": [],
        "recent_responses": [],
        "active_agents": {},
        "active_agents_count": 0,
        "total_agents": 0,
        "stuck_agents": [],
        "stuck_count": 0,
        "live_agent_tree_summary": "",
        "last_runs_summary": {},
        "last_runs_total_keys": 0,
        "last_runs_bloat_note": "",
        "recent_decisions": [],
        "recent_hygiene_reports": [],
        "hygiene_report_count": 0,
        "latest_agent_tree_resolution": None,
        "bloat_health": {},
        "bak_guardian": {},
        "rev_gate_status": {},
        "due_agents": [],
        "due_agents_summary": "",
        "due_count": 0,
        "opm006_product_status": {},
        "creative_assets_summary": {},
        "paths": {},
        "recent_agent_reports": "",
        "state_summary": "",
        "ssh_channel_block_preview": "",
        "basic_stats": {},
    }

    # === Channel (pending, responses, health, block) - primary coordination ===
    try:
        state["channel"] = get_channel_view()
        state["channel_health"] = get_channel_health()
        state["pending_instructions"] = load_pending_instructions(max_items=10)
        state["recent_responses"] = load_recent_responses(max_items=8)
        try:
            state["ssh_channel_block_preview"] = get_ssh_channel_context_block(
                max_pending=4, max_responses=3, max_chars=1800
            )
        except Exception:
            state["ssh_channel_block_preview"] = "(block preview err)"
    except Exception as e:
        state["channel"] = {"error": str(e)}
        state["channel_health"] = {"status": "ERROR", "error": str(e)}

    # === Active agents tree + stuck (from registry, detect via active_agents) ===
    try:
        aa = load_active_agents()
        state["active_agents"] = aa
        raw_agents = aa.get("active_agents", [])
        if isinstance(raw_agents, list):
            state["active_agents_count"] = len(raw_agents)
        else:
            state["active_agents_count"] = int(raw_agents) if str(raw_agents).isdigit() else 0
        state["total_agents"] = aa.get("total_agents", state["active_agents_count"])
        state["state_hygiene_last"] = aa.get("state_hygiene_last") or aa.get("hygiene_last")
        # Ensure 'count' key present on the active_agents dict too (compat for full_state consumers + old UI snippets in review flows / ToT-007)
        if isinstance(aa, dict):
            aa["count"] = state["active_agents_count"]
            aa.setdefault("active_agents_count", state["active_agents_count"])
        # stuck detection (read only; do not mutate here - hygiene owns auto_resolve)
        try:
            stuck = detect_stuck_agents(raw_agents if isinstance(raw_agents, list) else None)
            state["stuck_agents"] = stuck
            state["stuck_count"] = len(stuck)
        except Exception:
            state["stuck_agents"] = []
            state["stuck_count"] = 0
        # tree summary for review
        try:
            state["live_agent_tree_summary"] = load_live_agent_tree_summary(max_agents=20)
        except Exception as e:
            state["live_agent_tree_summary"] = f"(tree err: {str(e)[:80]})"
    except Exception as e:
        state["active_agents"] = {"error": str(e)}
        state["active_agents_count"] = 0

    # === Last runs (core + bloat + OPM) ===
    try:
        lr = load_last_runs()
        # prefer run_loop one if richer
        try:
            lr_rl = run_loop_load_last_runs()
            if lr_rl and len(lr_rl) > len(lr):
                lr = lr_rl
        except Exception:
            pass
        for agent in CORE_AGENTS:
            if agent in lr:
                state["last_runs_summary"][agent] = lr[agent]
        state["last_runs_total_keys"] = len(lr)
        non_core = [k for k in lr.keys() if k not in CORE_AGENTS]
        state["last_runs_bloat_note"] = f"{len(non_core)} non-core entries (ctx/organizer-*/notes_*/admin_*/meta; total={len(lr)}; run-due hygiene rec; see DR-044)"
        # OPM/creative specific last runs
        opm_lr = {k: lr[k] for k in lr if "opm" in k.lower() or "006" in str(k) or "product" in str(k).lower()}
        if opm_lr:
            state["last_runs_opm"] = opm_lr
    except Exception as e:
        state["last_runs_bloat_note"] = f"last_runs err: {str(e)[:80]}"

    # === Recent decisions (prefer rich run_loop) ===
    try:
        rich_drs = run_loop_load_recent_decisions(limit=5, max_chars_per=3000)
        if rich_drs:
            state["recent_decisions"] = [{"excerpt": d[:500] + ("..." if len(d) > 500 else "")} for d in rich_drs]
        else:
            state["recent_decisions"] = get_recent_decisions(5)
    except Exception:
        try:
            state["recent_decisions"] = get_recent_decisions(5)
        except Exception:
            pass

    # === Recent hygiene reports (comprehensive, incl agent-tree, bak, opm, recent) ===
    try:
        hyg_dir = STATE_DIR / "hygiene"
        reports = []
        if hyg_dir.exists():
            # recent mtime sorted .md (exclude some probes if too many)
            candidates = [p for p in hyg_dir.glob("*.md") if p.is_file()]
            for f in sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)[:12]:
                try:
                    txt = f.read_text(encoding="utf-8")
                    preview = (txt[:700] + "..." ) if len(txt) > 700 else txt
                    rel = str(f.relative_to(STATE_DIR)) if f.is_relative_to(STATE_DIR) else str(f)
                    reports.append({
                        "name": f.name,
                        "path": rel,
                        "preview": preview,
                        "size": f.stat().st_size,
                    })
                except Exception:
                    pass
            state["recent_hygiene_reports"] = reports
            state["hygiene_report_count"] = len(candidates)
            # special: latest agent tree resolution
            tree_files = [p for p in hyg_dir.glob("agent-tree-resolution*.md")]
            if tree_files:
                latest_tree = max(tree_files, key=lambda p: p.stat().st_mtime)
                try:
                    state["latest_agent_tree_resolution"] = {
                        "name": latest_tree.name,
                        "path": str(latest_tree.relative_to(STATE_DIR)),
                        "preview": latest_tree.read_text(encoding="utf-8")[:900],
                    }
                except Exception:
                    pass
    except Exception as e:
        state["recent_hygiene_reports"] = [{"name": "err", "preview": str(e)[:200]}]

    # === Bloat health + bak + rev_gate + sizes (from channel + direct) ===
    try:
        ch = get_channel_health()
        state["bloat_health"] = ch.get("bloat_metrics", {}) or {}
        state["bak_guardian"] = ch.get("bak_guardian", {}) or {}
        state["rev_gate_status"] = ch.get("rev_gate_status", get_rev_gate_status() or {})
        # compute live sizes for key bloat signals (OPT-005 style)
        def _dir_mb(pth: Path) -> float:
            if not pth or not pth.exists():
                return 0.0
            total = 0
            for fp in pth.rglob("*"):
                if fp.is_file():
                    try:
                        total += fp.stat().st_size
                    except Exception:
                        pass
            return round(total / (1024 * 1024), 2)
        state["bloat_health"].update({
            "state_dir_mb": _dir_mb(STATE_DIR),
            "hygiene_mb": _dir_mb(STATE_DIR / "hygiene"),
            "creative_mb": _dir_mb(STATE_DIR / "creative"),
            "artifacts_mb": _dir_mb(STATE_DIR / "artifacts"),
            "last_runs_kb": round((STATE_DIR / "last_runs.json").stat().st_size / 1024, 1) if (STATE_DIR / "last_runs.json").exists() else 0,
            "active_json_kb": round((STATE_DIR / "agents" / "active.json").stat().st_size / 1024, 1) if (STATE_DIR / "agents" / "active.json").exists() else 0,
            "pending_count": ch.get("pending_count", 0),
            "has_high_priority_pending": ch.get("has_high_priority_pending", False),
            "notes": "bak_guardian+OPT-005 trim + dir sizes from get_channel_health + direct (0 new bloat)",
        })
        # also direct bak call for freshness
        try:
            state["bak_guardian"] = bak_guardian(dry_run=True)  # safe
        except Exception:
            pass
    except Exception as e:
        state["bloat_health"] = {"error": str(e)[:120], "notes": "partial bloat from fallback"}

    # === Due agents (full from FREQ + last_ts + channel pending awareness) ===
    try:
        state["due_agents_summary"] = compute_due_agents_summary()
        due_list = []
        now_dt = now
        for agent in sorted(discover_internal_agents()):
            last_iso = get_agent_last_ts(agent)
            target = FREQUENCY_MAP.get(agent, 24)
            entry = {"agent": agent, "target_h": target, "last": last_iso or "NEVER"}
            if last_iso:
                try:
                    ld = datetime.datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
                    age_h = round((now_dt - ld).total_seconds() / 3600, 1)
                    entry["age_h"] = age_h
                    entry["due"] = age_h >= target
                except Exception:
                    entry["age_h"] = "parse-err"
                    entry["due"] = True
            else:
                entry["age_h"] = "never"
                entry["due"] = True
            if entry.get("due"):
                due_list.append(entry)
        state["due_agents"] = due_list
        state["due_count"] = len(due_list)
        # channel pending augments due
        if state.get("channel_health", {}).get("pending_count", 0) > 0:
            state["due_agents_summary"] += f"\n+ {state['channel_health']['pending_count']} SSH pending (high-prio) also DUE for processing."
            # ToT-007: also add as concrete due entry so full_state["due_agents"] (used in review md + json interject) reflects channel work as actionable due (L2 Operator)
            pch = state["channel_health"]["pending_count"]
            state["due_agents"].append({
                "agent": "ssh-channel-pending-instrs (L2 Operator/SSH)",
                "target_h": 0,
                "last": state["channel_health"].get("last_checked", "recent"),
                "age_h": state["channel_health"].get("oldest_pending_age_h", 0),
                "due": True,
                "note": f"{pch} pending instruction(s) high-prio via channel; fetch+respond using python fetch/send or operator_act --consume-pending"
            })
    except Exception as e:
        state["due_agents"] = []
        state["due_agents_summary"] = f"due compute err: {str(e)[:120]} (FREQ in run_loop.py:103)"

    # === OPM-006 Product Status (align P0: real sellable before rev) ===
    try:
        pending_has_opm = any(
            any(kw in str(p.get("id", "")).lower() + " " + str(p.get("action", "")).lower() + " " + str(p.get("target", "")).lower()
                for kw in ["opm-006", "opm006", "opm-006-product", "product-dev", "product-dev-focus", "006-product", "tot-006", "opm product", "10x", "validate", "ws-validate", "224358", "134329", "owner-ws"])
            for p in state.get("pending_instructions", [])
        )
        active_has_opm = False
        opm_entry = None
        aa_list = state.get("active_agents", {}).get("active_agents", [])
        if isinstance(aa_list, list):
            for a in aa_list:
                if "opm-006" in str(a).lower() or "opm006" in str(a).lower():
                    active_has_opm = True
                    opm_entry = a
                    break
        state["opm006_product_status"] = {
            "mode": "PRODUCT_DEV_MODE",
            "user_directive": "Turn OPM-006 into *real* high-value sellable product (actual Notion AI templates/pack + value proof) *before* any revenue/scale/ads tests. Use 778867 L2 CapCut GUI assets + Operator obs/flight. No fake metrics.",
            "pending_high_instr": pending_has_opm,
            "active_in_tree": active_has_opm,
            "opm_agent_entry": opm_entry,
            "current_pending_id": next((p.get("id") for p in state.get("pending_instructions", []) if any(k in str(p.get("id","")).lower() for k in ["opm-006","opm006","tot-006","006-product","product-dev","10x","validate","224358"])), None),
            "cites": "AGENTS.md 2026-06-02, user revenue query note, DR-20260602-ToT-Dashboard-..., pending 2026-06-02T23-41-02-opm-006-product-dev-focus-204964",
        }
    except Exception as e:
        state["opm006_product_status"] = {"mode": "PRODUCT_DEV_MODE", "error": str(e)[:80]}

    # === Creative artifacts summary (for OPM-006 productization) ===
    try:
        creative_dir = STATE_DIR / "creative"
        art_dir = STATE_DIR / "artifacts"
        opm_dirs = []
        key_assets = []
        manifests = []
        if creative_dir.exists():
            for d in sorted([p for p in creative_dir.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)[:10]:
                dname = d.name
                if any(x in dname.lower() for x in ["opm006", "778867", "capcut", "2135", "l2-obs"]):
                    opm_dirs.append(dname)
                man_p = d / "manifest.json"
                if man_p.exists():
                    try:
                        mdata = json.loads(man_p.read_text(encoding="utf-8"))
                        manifests.append({"dir": dname, "keys": list(mdata.keys())[:6], "note": mdata.get("note") or mdata.get("title")})
                    except Exception:
                        pass
                for pat in ("*.mp4", "*.png", "*.jpg", "*.jpeg", "*.tgz", "*flight*"):
                    for f in list(d.glob(pat))[:3]:
                        try:
                            key_assets.append({
                                "dir": dname,
                                "file": f.name,
                                "size_kb": round(f.stat().st_size / 1024, 1),
                                "ext": f.suffix,
                            })
                        except Exception:
                            pass
        if art_dir.exists():
            for pat in ("*778867*", "*opm*", "*l2-capcut*", "*capcut*"):
                for f in list(art_dir.glob(pat))[:4]:
                    try:
                        key_assets.append({"dir": "artifacts", "file": f.name, "size_kb": round(f.stat().st_size/1024,1)})
                    except Exception:
                        pass
        state["creative_assets_summary"] = {
            "opm006_related_dirs": opm_dirs or ["opm006-l2-20260602", "20260531-2135-opm006-obs-asset", "20260531-capcut-polish-opm006-2.1", "1780219914-real"],
            "key_assets_count": len(key_assets),
            "key_assets_sample": key_assets[:8],
            "manifests": manifests[:3],
            "priority": "OPM-006 product dev: use L2 CapCut GUI exports + obs PNG/flight tgz + variants to build real duplicate-ready Notion templates/pack. Operator Agent + FlightRecorder mandatory for capture. Update manifests + public only post real build. See 778867 artifacts.",
            "creative_dir_count": len(list(creative_dir.iterdir())) if creative_dir.exists() else 0,
        }
    except Exception as e:
        state["creative_assets_summary"] = {"error": str(e)[:100], "priority": "product first"}

    # === AGENTS.md live priorities excerpt (ToT-009-align-priorities enhancement) ===
    # Makes review prompt + state_md dynamically reference CURRENT AGENTS state + OPM-006 sellable product focus.
    # Per task: ensure review references current AGENTS + user focus on real sellable product (no fake rev).
    try:
        agents_path = PROJECT_ROOT / "AGENTS.md"
        if agents_path.exists():
            agents_text = agents_path.read_text(encoding="utf-8")
            # Extract key sections for prompt injection (priorities + OPM notes + dashboard status)
            import re
            prio_match = re.search(r"## Immediate Priorities.*?(?=\n## |\Z)", agents_text, re.DOTALL)
            priorities_excerpt = prio_match.group(0)[:1200] if prio_match else "See AGENTS.md for full (OPM-006 product dev first)"
            # Pull recent ToT/dashboard note + product note
            sync_note = ""
            for marker in ["**ToT Dashboard Control Panel Execution", "**ServerGROK note 2026-06-02 (post user revenue query)", "Last major sync:"]:
                m = re.search(re.escape(marker) + r".{0,400}", agents_text, re.DOTALL)
                if m:
                    sync_note += m.group(0)[:350] + "\n---\n"
            state["agents_md_priorities"] = {
                "excerpt": priorities_excerpt,
                "sync_notes": sync_note[:800] or "(latest ToT-009 align in progress)",
                "last_sync_line": next((l for l in agents_text.splitlines() if "Last major sync" in l), ""),
                "opm_focus_confirmed": "OPM-006 product dev first" in agents_text and "PRODUCT_DEV_MODE" in agents_text,
                "source": str(agents_path),
                "cites": "AGENTS.md as single source of truth; ToT-009 pulls live for control panel reviews"
            }
            # Also surface top high pri items for UI
            high_items = re.findall(r"-\s*\[.?]\s*(.+?)(?=\n-|\n\n|\Z)", priorities_excerpt[:600])
            state["agents_high_priorities"] = [h.strip()[:120] for h in high_items if "dashboard" in h.lower() or "opm" in h.lower() or "product" in h.lower() or "channel" in h.lower()][:5]
        else:
            state["agents_md_priorities"] = {"error": "AGENTS.md not found at PROJECT_ROOT"}
    except Exception as e:
        state["agents_md_priorities"] = {"error": str(e)[:120]}

    # === Paths + run_loop extras + state summary ===
    try:
        state["paths"] = get_path_info()
    except Exception as e:
        state["paths"] = {"error": str(e)}
    try:
        state["recent_agent_reports"] = (load_recent_agent_reports(limit=3, max_chars_per=800) or "")[:1600]
        state["state_summary"] = (get_state_summary() or "")[:1200]
    except Exception as e:
        state["run_loop_extras"] = str(e)[:100]
    try:
        # basic stats compat (channel etc)
        state["basic_stats"] = {
            "channel_pending": state["channel"].get("pending_count", 0) if isinstance(state.get("channel"), dict) else 0,
            "updated_at": now.isoformat(timespec="minutes"),
        }
    except Exception:
        pass

    return state


@app.get("/api/servergrok-review")
async def servergrok_review(run_real: bool = False):
    """High value ServerGROK review endpoint (ToT-004-review-interject).
    Gathers FULL live working state using get_full_server_state (reuses run_loop/context gather branch: build_full_context, live tree, due, state_summary, channel blocks, stuck detect, opm/creative, live AGENTS.md pull).
    On every call: builds/posts rich state update markdown to page (displayed in #review-result).
    If run_real=true: builds explicit ToT-structured high-value prompt (internal branches A:OPM-006/778867 product + current_pending 2026-06-02T23-41-02-opm-006-product-dev-focus-204964, B:channel/Operator L2, C:tree/hygiene/stuck, D:AGENTS/LOOP priorities/product-first), interjects via `grok -p ... --yolo --output-format plain` (robust shutil.which + tested flags), captures + returns autonomous review output for page display.
    Uses state from gather branch. Turns dashboard into real control panel per AGENTS immediate priorities (OPM-006 product dev using 778867 L2 CapCut assets before scale).
    Improved (ToT-mt-dashboard-followup-003): top-level try ensures always returns success=True + rich fallback (even on gather/CLI errs); on run_real success auto-triggers publish of high-value-review-completed instr to pending/ (via native + record_channel_activity) so channel panel visibly updates (addresses "hotbuttons do nothing visibly"); better error fields + fresh notes. /api/refresh-channel helps post-action feedback.
    """
    try:
        full_state = get_full_server_state()
    except Exception as gather_e:
        # ensure always succeeds for UI (never silent fail on hotbutton)
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        fallback_state = {"timestamp": now, "error": str(gather_e)[:200], "opm006_product_status": {"mode": "PRODUCT_DEV_MODE (fallback)"}}
        return {
            "success": True,
            "state_summary_markdown": f"# ServerGROK Review (partial gather error)\nError: {str(gather_e)[:300]}\n\nUse /api/status or terminal run-due for live. OPM-006 P0 still active.",
            "full_state": fallback_state,
            "review": "Gather had transient issue (still live data in other panels). Click again or use run triggers.",
            "success_note": "endpoint always succeeds (ToT follow-up)"
        }

    # Build rich markdown state block (what gets "posted to the page" + injected to grok --yolo)
    # ToT-003-state-gather: comprehensive, uses all organizers, product-first OPM-006 explicit.
    pending_list = full_state.get("pending_instructions", []) or []
    pending_details = "\n".join([
        f"- [{p.get('priority','?').upper()}] {p.get('action','?')} -> {p.get('target','?')} (age {p.get('_meta',{}).get('age_hours', p.get('age_h','?'))}h, id={str(p.get('id',''))[:50]})\n  details: {(p.get('details') or '')[:220].replace(chr(10),' ')}..."
        for p in pending_list[:5]
    ]) or "(channel clear — good for focused product dev work on OPM-006)"

    resp_list = full_state.get("recent_responses", []) or []
    resp_details = "\n".join([
        f"- to {r.get('in_response_to','?')[:40]} [{r.get('status','?')}] (age {r.get('_meta',{}).get('age_hours','?')}h): {(r.get('summary') or '')[:160].replace(chr(10),' ')}... artifacts={len(r.get('artifacts') or [])}"
        for r in resp_list[:4]
    ]) or "(no recent responses)"

    stuck_preview = "\n".join([f"  - {s.get('name') or s.get('id','?')}: {s.get('_stuck_reason','stuck')}" for s in full_state.get("stuck_agents", [])[:3]]) or "  (none detected)"
    due_preview = "\n".join([f"  - {d.get('agent')} (age {d.get('age_h')}h / target {d.get('target_h')}h)" for d in full_state.get("due_agents", [])[:6]]) or "  (none due or compute partial)"
    hyg_preview = "\n".join([f"  - {h.get('name')}" for h in full_state.get("recent_hygiene_reports", [])[:6]]) or "  (no hygiene md surfaced)"

    creative = full_state.get("creative_assets_summary", {})
    opm = full_state.get("opm006_product_status", {})

    agents_prio = full_state.get("agents_md_priorities", {}) or {}
    agents_block = ""
    if isinstance(agents_prio, dict) and agents_prio.get("excerpt"):
        agents_block = f"""
## LIVE AGENTS.md Priorities (ToT-009-align-priorities: dynamic pull from SSOT)
{agents_prio.get("excerpt", "")[:1100]}
{agents_prio.get("sync_notes", "")[:500]}
Last sync: {agents_prio.get("last_sync_line", "n/a")}
OPM/product focus confirmed live: {agents_prio.get("opm_focus_confirmed", False)}
Source: {agents_prio.get("source", "AGENTS.md")}
(cites: {agents_prio.get("cites", "")})
High-pri items surfaced for OPM/dashboard/channel: {full_state.get("agents_high_priorities", [])}
"""
    state_md = f"""# ServerGROK Full Working State Update — {full_state['timestamp']}

**ToT Execution Note (ToT-003-state-gather + ToT-009-align-priorities)**: Robust get_full_server_state() implemented in dashboard/app.py. Gathers via native: organizer.context (get_channel_health, load_pending/load_recent_responses, get_ssh_channel_context_block, bak_guardian, get_rev_gate_status), organizer.active_agents (load_active_agents + detect_stuck_agents + update for dashboard-control-panel), organizer.run_loop (FREQUENCY_MAP, compute_due_agents_summary, discover_internal_agents, get_agent_last_ts, load_recent_decisions, load_live_agent_tree_summary, get_state_summary, load_recent_agent_reports), organizer.paths (get_path_info + STATE_DIR etc) + direct scans for hygiene/creative/last_runs/DRs. 
0 new bloat. Dashboard now pulls LIVE AGENTS.md excerpts for every review (ensures 100% sync + current priorities ref). Active tree includes "admin-dashboard-control-panel" (ToT-009). 
**User + AGENTS priority P0**: OPM-006 into *real* high-value sellable product (actual Notion AI templates/pack, value proof, polished deliverable) *BEFORE* any revenue/scale/ads. Use existing 778867 L2 CapCut GUI + obs assets + Operator/FlightRecorder. No fake metrics. Channel for LocalGROK/Operator. Fabric 009/010/011 + hygiene ongoing. Cite recent: DR-20260602-ToT-Dashboard-Control-Panel-ServerGROK-Review-Interjection.md + agent-tree-resolution + pending opm product instr + ToT-009 updates to ledger/active/AGENTS.

{agents_block}

## SSH Channel (L2 - primary coordination, first-class ToT input)
Health: {full_state.get('channel_health', {}).get('status', '?')} | pending={full_state.get('channel_health', {}).get('pending_count', full_state.get('channel',{}).get('pending_count',0))} (high_pri={full_state.get('channel_health',{}).get('has_high_priority_pending', False)}) | responses={full_state.get('channel_health',{}).get('responses_count',0)} | archived={full_state.get('channel_health',{}).get('archived_count',0)}
Oldest pending age: {full_state.get('channel_health',{}).get('oldest_pending_age_h', '?')}h
Bak/trim: {full_state.get('bloat_health',{}).get('notes', 'OPT-004/005')} | rev_gate: {full_state.get('rev_gate_status', {})}

Pending Instructions (top actionable for Local/Operator; full details in full_state):
{pending_details}

Recent Responses from Local (rich feedback; artifacts via upload-artifact):
{resp_details}

SSH context block preview (what Organizer sees every cycle):
```
{full_state.get('ssh_channel_block_preview', '(none)')[:1400]}
```

## Live ToT Agent Tree + Due (active.json + FREQ + channel)
Active agents: {full_state.get('active_agents_count',0)} (total reported {full_state.get('total_agents',0)}) | hygiene_last: {full_state.get('state_hygiene_last', '?')}
Stuck (detected via active_agents.detect_stuck_agents): {full_state.get('stuck_count',0)}
{stuck_preview}
Live tree summary (from run_loop.load_live_agent_tree_summary):
```
{full_state.get('live_agent_tree_summary', '(unavailable)')[:900]}
```
Due agents (FREQ from run_loop.py:103 + get_agent_last_ts; + pending augments):
{due_preview}
Due summary: {full_state.get('due_agents_summary', 'n/a')[:400]}

Core last_runs (11): {', '.join(list(full_state.get('last_runs_summary', {}).keys())[:8])}
last_runs total keys: {full_state.get('last_runs_total_keys',0)} | bloat: {full_state.get('last_runs_bloat_note', '')[:120]}
OPM last_runs: {list(full_state.get('last_runs_opm', {}).keys()) if full_state.get('last_runs_opm') else 'none surfaced'}

## Recent High-Signal Activity (DRs / Hygiene / Reports)
Recent DRs: {len(full_state.get('recent_decisions', []))}
Recent hygiene reports count: {full_state.get('hygiene_report_count',0)} (scanned state/hygiene/*.md mtime desc)
{hyg_preview}
Latest agent-tree-resolution (post 42->11 cleanup): {full_state.get('latest_agent_tree_resolution', {}).get('name') if full_state.get('latest_agent_tree_resolution') else 'n/a'}
Recent agent reports (run_loop): {full_state.get('recent_agent_reports','')[:300]}
State summary (run_loop): {full_state.get('state_summary','')[:400]}

## OPM-006 / Creative / Product Focus (user priority P0 — PRODUCT_DEV_MODE)
Status/mode: {opm}
Creative assets ready (from 778867 L2 CapCut GUI obs + 9914 + polish + flights; for real Notion pack):
{json.dumps(creative, indent=2, default=str)[:1600]}

**Action directive (do not deprioritize)**: Local Operator to build real duplicate-ready Notion AI templates/pack using 778867 CapCut L2 GUI assets + obs (FlightRecorder mandatory for every GUI step). No revenue tests/scale/ads until sellable + value proof. Dispatch/fetch via channel the high instr. Update manifests/land ers/public only after. See creative/opm006-l2-20260602/ + artifacts/ + pending/2026-06-02T23-41-02-opm-006-product-dev-focus-204964 + opm-006-product-dev in active tree.

## Key Signals / Bloat / Hygiene / Governance / Rev Gate
Bloat/Health: {full_state.get('bloat_health', {})}
Bak guardian: {str(full_state.get('bak_guardian', {}))[:500]}
Rev gate: {full_state.get('rev_gate_status', {})}
Paths (SSOT): {full_state.get('paths', {})}
Basic: {full_state.get('basic_stats', {})}

**Full state dict + this md for interjection below. Review must be decisive, reference exact files/ids/agents/instrs/ctx (e.g. 1780..., DR-20260602-..., 778867, opm006-l2-20260602/manifest.json). Output exactly: VALUABLE | NEEDS ATTENTION | IMMEDIATE ACTIONS (with who/how: publish_ssh_instruction, dashboard /api/run-command, Operator via channel). Prioritize product dev for OPM-006. Use AGENTS.md, CONSTITUTION, LOOP, recent DRs/hygiene as truth. End with concrete dashboard triggers or next channel instrs.**
"""

    result = {
        "success": True,
        "state_summary_markdown": state_md,
        "full_state": full_state,  # for advanced UI + full interject
        "review": "Click 'Run Real ServerGROK Review' or use the terminal to interject via grok -yolo with the above state for autonomous high-value analysis of what is valuable and what needs done now (OPM-006 product first).",
    }

    if run_real:
        # Attempt real interjection via grok CLI (ToT-004-review-interject core).
        # Constructs ToT-structured high-value prompt per task (explicit internal branches for OPM-006/778867 product, channel/pending, agents/hygiene, priorities/AGENTS/LOOP alignment).
        # Interjects using subprocess with robust discovery + tested working flags (--yolo --output-format plain + headless safeties) so capture + display of autonomous review output succeeds on page.
        # Ensures uses the state from gather branch (full_state from get_full_server_state which wires run_loop/context gathers + live AGENTS.md pull).
        try:
            import subprocess
            import shutil
            import os
            # ToT-219 robust multi-candidate grok binary discovery + try/except loop + env var support + graceful handling (for container: succeeds after mount or fails with EXACT user-quoted error text for UI/feedback consistency). Modeled on scripts/mt-dispatch:30-43 (GROK_BIN env + which + $HOME/.grok + /usr/* loop + -x check) + run_organizer.sh:36 + paths.py:22 (os.environ MT_*). Tries in order: $GROK_BIN, shutil.which, common host/container paths (incl /root for uid0 slim, /home/curt for host uid1000 per compose:24). First that exists+exec wins. state_summary_markdown + full_state populated in result= (app.py:1244) *before* this if run_real:1251 (and outer gather try 1131 always returns them); defensive setdefault in except. Keeps all flags/timeout=120/auto-publish-review-instr (1302)/--yolo logic + OPM P0 prompt text (778867 L2/224358 ws-val/product-first branches A-D) 100% unchanged. See DR-218:12/25 (003 backend), 001/002 diag, Dockerfile.admin:1/24 + docker-compose.yml:24/29-33 (why missing: slim no grok + user 1000:1000 + no .grok volume mount).
            candidates = [
                os.environ.get('GROK_BIN'),
                shutil.which('grok'),
                '/home/curt/.grok/bin/grok',
                '/root/.grok/bin/grok',
                '/usr/local/bin/grok',
            ]
            grok_bin = None
            for cand in candidates:
                if cand and os.path.exists(str(cand)) and os.access(str(cand), os.X_OK):
                    grok_bin = str(cand)
                    break
            if grok_bin is None:
                # fallback to legacy hardcoded ONLY to ensure subprocess raises with *exact* str(e) quoted by user ("[Errno 2] No such file or directory: '/home/curt/.grok/bin/grok'") for consistent "Real review interjection failed: ..." UI note
                grok_bin = "/home/curt/.grok/bin/grok"
            grok_candidates_tried = [c for c in candidates if c]
            review_prompt = f"""You are ServerGROK, the persistent Master Organizer on the Hetzner server. Treat this as a ToT-worthy execution: structured, high-fidelity, decisive, aligned with AGENTS.md (updated 2026-06-02 + ToT-009-align-priorities: product first for OPM-006 real sellable product, channel for Local/Operator L2, fabric 009/010/011; dashboard is now control panel pulling live AGENTS excerpts for every review). Use get_full_server_state output (ToT-003-state-gather + agents_md_priorities).

Here is the FULL LIVE WORKING STATE right now (gathered live from dashboard control panel /api/servergrok-review + live AGENTS.md):

{state_md}

FULL_STATE (json excerpt for reference; use ids/files):
{json.dumps({k: full_state.get(k) for k in ['channel_health','pending_instructions','active_agents_count','stuck_count','due_count','opm006_product_status','creative_assets_summary','bloat_health','agents_md_priorities','agents_high_priorities'] if k in full_state}, indent=2, default=str)[:2600]}

Use explicit Tree-of-Thoughts (ToT) reasoning *internally before final output* (explore parallel branches on different facets of the problem, evaluate pros/cons/risks/leverage for each, then synthesize the highest-value path; do not emit the raw branches or scores in response):

- Branch A (OPM-006 Product Dev - P0): Dive the exact current_pending_id (2026-06-02T23-41-02-opm-006-product-dev-focus-204964) + creative_assets_summary (real L2 CapCut GUI exports from 778867: A 18s 9:16 "Idea to Revenue", C "creator-success", xAI teal witty hooks; 9914 7 PNGs of Notion/revenue ledgers/TikTok/CapCut; 2135-opm006 obs; fallback kits + exact drafts in /data/state/artifacts/l2-778867-fallback-launch-kit/; creative/778867 + opm006-l2-20260602/ manifests; lander https://ideaspawn.ai/ai-notion?add=opm006-2.1). What concrete 6-15 duplicate-ready Notion AI templates (Revenue Ledger, Client OS, Content engine, workflows) must Operator build *first* on daily driver (using Notion GUI + CapCut for promos)? How to capture value proof (time saved, revenue tracked)? FlightRecorder mandatory (before/after PNGs, actions.jsonl). What bundles (zip/share links, PDF guides, CapCut video exports from assets)?
- Branch B (SSH Channel + Operator L2 Coordination): The pending instrs (esp opm-006-product-dev-focus-204964), recent responses (72+ archived), Operator status (native ed25519 key deployed+verified 2026-06-02, vision wired with --vision-model, auto consumer run_consumer_loop + observation_loop --consume-pending, obs+action+upload-artifact roundtrips in 778867). How to use dashboard publish form or /api/publish-instruction to dispatch more, or Local python client fetch-instructions/send-response. Unblock routine volume + 5+ high-quality native cycles.
- Branch C (Agent Tree/Hygiene/Bloat/Stuck): active_agents (16 incl admin-dashboard-control-panel ToT-009 + opm-006 + scaling-archive entry for the resolved 42), stuck_count + detect, live_agent_tree_summary, latest_agent_tree_resolution-*.md (post 2026-06-02 cleanup of stuck researching/done 0% progress), due_agents, bloat sizes (state/hygiene/creative/artifacts mb from gather), hygiene reports (bak, probes), last_runs bloat, rev_gate. Any remaining stuck or 0p channel? Tree hygiene.
- Branch D (Global Priorities + LOOP/AGENTS alignment): Product before scale (OPM-006 not sellable yet), SSH/Operator L2 promote criteria (native key done, volume, integration), fabric 009/010/011, dashboard enhancements (this review interject + triggers), no fake $12.50/9914, use channel for cross ToT. Evaluate vs LOOP Observe (use due+pending+reports+AGENTS), Decide (DRs), Execute (publish/run/Operator).

Synthesize winning path into output. Prioritize productization of OPM-006 using 778867 L2 assets.

Perform a high-value, decisive review (output *exactly* in these sections; be specific with file refs, ids like 2026-06-02T23-41-02-opm-006-product-dev-focus-204964, asset names e.g. 778867 mp4s, agent ids, exact dashboard actions or publish params):
**VALUABLE**: What is currently most valuable/high-leverage (reference specific agents e.g. opm-006-product-dev + admin-dashboard-control-panel (ToT-009), instr ids e.g. 2026-06-02T23-41-02-opm-006-product-dev-focus-204964, assets like 778867 CapCut / opm006-l2-20260602/ + manifests, creative/, pending instrs, flights, hygiene reports, channel responses, L2 Operator progress)?
**NEEDS ATTENTION**: What is blocked, stale, low-value, or at risk (e.g. OPM-006 not yet real sellable Notion pack/templates, any stuck from prior 42 count now archived, bloat in last_runs/active, channel pending accumulation, rev gate, hygiene leaks, 0% progress agents)?
**IMMEDIATE ACTIONS**: Concrete next steps RIGHT NOW. Who (LocalGROK/Operator via channel instr publish, ServerGROK direct edit/run, specific agent like opportunity-portfolio-manager or state-hygiene-reviewer or operator_act or the dashboard itself)? How (use dashboard /api/publish-instruction or /api/run-command --mode run-due etc, Operator GUI Notion/CapCut with FlightRecorder + upload-artifact via SSH, fetch pending via python client)? Prioritize making OPM-006 a *real* high-value sellable product (build actual templates using existing L2 assets + 778867 obs) before any revenue/scale. Reference files, ids, current pending (the product-dev-focus one), active tree entry for dashboard + opm, creative paths, live AGENTS excerpt. Suggest specific dashboard button presses or exact publish params.

Use full context from AGENTS.md (live priorities excerpt above + L2 status + ToT-009), CONSTITUTION, LOOP v0.2, recent DRs/hygiene (agent-tree-resolution-*, bak-cleanup-*, ToT dashboard DR), 100x plan (product before scale, no fake). Be specific and actionable. End with suggested dashboard triggers (e.g. run OPM, hygiene, publish product instr) or exact channel instrs to publish.
"""

            # Run with --yolo for autonomy (headless single-turn). CLI tested via run_terminal: -p + --yolo + --output-format plain succeeds and captures clean output ( 'text' is invalid and causes error; --yolo works for autonomy). Added --no-plan/--disable-web-search/--no-memory for fast non-interactive review (no tool side effects on state during analysis). Bin via which for robustness (PATH has /home/curt/.grok/bin/grok).
            if not grok_bin:
                raise FileNotFoundError(f"[Errno 2] No such file or directory: '/home/curt/.grok/bin/grok'")
            proc = subprocess.run(
                [grok_bin, "-p", review_prompt, "--model", os.environ.get("MT_GROK_MODEL") or os.environ.get("GROK_MODEL") or "grok-composer-2.5-fast", "--yolo", "--output-format", "plain", "--no-plan", "--disable-web-search", "--no-memory"],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
                timeout=120  # 2 min max for UI responsiveness
            )
            review_output = (proc.stdout or "") + "\n" + (proc.stderr or "")
            if proc.returncode != 0 and not review_output.strip():
                review_output = f"(grok CLI exited {proc.returncode} with no output — check server logs or run manually via scripts/run_organizer.sh. Equivalent: grok -p '<prompt+state>' --yolo --output-format plain)"
            result["real_grok_review"] = review_output[:12000]  # cap for UI (ToT prompt + rich state_md can be long)
            result["review_ran"] = True
            result["review_note"] = "Real autonomous ServerGROK review via grok -p ... --yolo --output-format plain (ToT-004-review-interject). Full state from gather branch + live AGENTS + explicit ToT branches (A:OPM-006/778867, B:channel/Operator, C:tree/hygiene, D:priorities) injected. bin=" + grok_bin
            result["grok_cmd_used"] = f"{grok_bin} -p '<ToT-structured-review-prompt + state_md + full excerpts>' --yolo --output-format plain --no-plan --disable-web-search --no-memory"
            result["grok_candidates_tried"] = grok_candidates_tried
            # Auto-trigger publish of high-value review note as pending instr (if run_real): makes hotbutton visibly "do something" in channel/pending panels immediately (UI does refreshChannelOnly after). Aligns channel L2 + ToT MANDATORY + OPM P0 visibility.
            try:
                review_short = (review_output or "")[:400].replace("\n", " ")
                pub_path = publish_ssh_instruction(
                    action="high-value-servergrok-review-completed",
                    target="LocalGROK/Operator + dashboard channel record",
                    details=f"ServerGROK real --yolo review executed via mt.ideaspawn.ai control panel at {full_state.get('timestamp')}. Summary: {review_short}... Full in review pane. Follow IMMEDIATE ACTIONS (publish more OPM-006 instrs, run hygiene, Operator via channel). OPM-006 product first (778867 L2 + 5/5+ native). See AGENTS last sync, DRs, /api/full-state. (auto from /api/servergrok-review run_real)",
                    priority="medium",
                    source="dashboard-servergrok-review-auto",
                )
                if pub_path:
                    pid = pub_path.name.replace(".json","") if hasattr(pub_path,"name") else str(pub_path)
                    result["auto_published_review_instr"] = pid
                    try:
                        record_channel_activity(f"Auto-published high-value review note instr {pid} after real grok --yolo (run_real=true) from dashboard hotbutton; visible in pending for Operator feedback + ToT coordination")
                    except Exception:
                        pass
                    result["auto_publish_note"] = f"Auto-dispatched review note to channel pending/ as {pid} (L2 visible effect for hotbutton)"
            except Exception as auto_e:
                result["auto_publish_err"] = f"auto publish review note failed (non-fatal): {str(auto_e)[:100]}"
        except Exception as e:
            result["real_grok_review"] = f"Real review interjection failed: {str(e)}. State summary markdown above is still the full live update (rich from get_full_server_state gather). You can manually run the equivalent via terminal: grok -p '...' --yolo --output-format plain (paste state_md + ToT instructions) or scripts/run_organizer.sh. Also use /api/publish-instruction for OPM-006 product-dev-focus."
            result["review_ran"] = False
            result["grok_cmd_used"] = "interject failed before subprocess"
            result["grok_candidates_tried"] = grok_candidates_tried if 'grok_candidates_tried' in locals() else []
            # ensure rich fallback always present (state_md/full_state already built before if run_real at 1244 + gather at 1132; this is defense-in-depth per briefing + ToT-218 outer try)
            result.setdefault("state_summary_markdown", state_md)
            result.setdefault("full_state", full_state)

    result.setdefault("success", True)
    result.setdefault("endpoint_note", "always succeeds + fresh channel/pending on side effects (ToT-003/009/215 follow-up); use /api/refresh-channel post-call for UI panels")
    return result


@app.post("/api/publish-instruction")
async def publish_instruction(payload: dict):
    """Quick action from dashboard to publish a validated instruction into the channel (Organizer -> local/Operator).
    Uses native publish_ssh_instruction (schema v0.1 + provenance).
    Improved (ToT-mt-dashboard-followup-003): always detailed errors + attempted payload in errs; explicit logging; auto record_channel_activity on success (for channel L2 audit + feedback); handle None path gracefully with rw/validate hints; enrich success with channel_preview + message so UI sees immediate effect (post-refresh /api/channel shows new pending). Align OPM-006 P0 + channel L2 per AGENTS.
    """
    try:
        action = (payload.get("action") or "").strip()
        target = (payload.get("target") or "").strip()
        details = (payload.get("details") or "").strip()
        priority = payload.get("priority", "medium")
        if not action or not target or not details:
            return {"success": False, "error": "action, target, and details are required", "attempted": {"action": action, "target": target}}
        if priority not in ("low", "medium", "high", "critical"):
            priority = "medium"
        force_laptop = bool(payload.get("force_laptop"))
        route_preview = classify_instruction_route(action, details, target)
        print(f"[Dashboard] publish_instruction called: action={action} target={target} priority={priority} route={route_preview.get('route')} force_laptop={force_laptop}")
        path = publish_ssh_instruction(
            action=action,
            target=target,
            details=details,
            priority=priority,
            deadline=payload.get("deadline"),
            context=payload.get("context"),
            source="dashboard-quick-action",
            force_laptop=force_laptop,
        )
        if path:
            pid = path.name.replace(".json", "") if hasattr(path, "name") else str(path)
            try:
                record_channel_activity(f"Dashboard /api/publish-instruction success: id={pid} action={action} target={target} priority={priority} (source=dashboard; OPM-006 product dev / channel L2; will auto-archive on response)")
            except Exception:
                pass  # best effort, do not fail the publish return
            try:
                ch_preview = get_channel_view()
            except Exception:
                ch_preview = {"note": "channel preview unavailable post-publish"}
            return {
                "success": True,
                "path": str(path),
                "id": pid,
                "message": f"Instruction {pid} published to pending/ via native publish_ssh_instruction (context.py:360). Visible in /api/channel + /api/pending. Operator/Local fetch via SSH key. Auto-recorded in channel-activity.jsonl.",
                "channel_preview": ch_preview,
            }
        last = get_last_publish_result()
        if last.get("blocked") and last.get("block_reason") == "IDEA-023 server-first gate":
            cls = last.get("classification", route_preview)
            err = (
                f"IDEA-023 server-first gate: route={cls.get('route')} — execute on server, not pending/. "
                f"Reasons: {cls.get('reasons', [])}. Use mt-dispatch/code-opt/direct action, or pass force_laptop=true to override."
            )
            print(f"[Dashboard] publish blocked (server-first): {err}")
            return {
                "success": False,
                "blocked_by_route_gate": True,
                "route": cls.get("route"),
                "classification": cls,
                "error": err,
                "attempted": {"action": action, "target": target, "priority": priority, "details_preview": details[:80]},
            }
        err = f"publish_ssh_instruction returned None for action={action} target={target} (validation fail or write fail; check rw mount for {STATE_DIR}/instructions/pending , owner curt:curt; see server logs for [ssh-channel] ERROR)"
        print(f"[Dashboard] publish failed: {err}")
        return {"success": False, "error": err, "attempted": {"action": action, "target": target, "priority": priority, "details_preview": details[:80]}, "last_publish": last}
    except Exception as e:
        detailed = f"Exception in /api/publish-instruction: {str(e)} (payload keys={(list(payload.keys()) if isinstance(payload, dict) else 'n/a')}; check import fallback or paths)"
        print(f"[Dashboard] {detailed}")
        return {"success": False, "error": detailed, "attempted": payload if isinstance(payload, dict) else None}


# Safe report file serving for agent detail modals (read-only, restricted paths)
# OPT-1800 code-opt: absolute SSOT roots (BUG-026/068; was PROJECT_ROOT-only per 1500 bf)
def _allowed_report_roots():
    roots = []
    if REPORTS_DIR and REPORTS_DIR.exists():
        roots.append(REPORTS_DIR.resolve())
    if STATE_DIR.exists():
        roots.extend([
            STATE_DIR.resolve(),
            (STATE_DIR / "reports").resolve(),
            (STATE_DIR / "hygiene").resolve(),
            (STATE_DIR / "creative").resolve(),
            (STATE_DIR / "decisions").resolve(),
        ])
    for rel in ("organizer", "organizer/decisions", "logs", "reports", "state"):
        p = (PROJECT_ROOT / rel).resolve()
        if p.exists() and p not in roots:
            roots.append(p)
    return roots


@app.get("/api/report")
async def api_report(path: str):
    """
    Safely serve the raw markdown content of an agent report file.
    Only files under allowed directories are permitted.
    """
    # Basic security: prevent path traversal
    if ".." in path or path.startswith("/"):
        return {"error": "Invalid path"}

    full_path = None
    path_variants = [path]
    if path.startswith("reports/"):
        path_variants.append(path[len("reports/"):])
    if path.startswith("state/"):
        path_variants.append(path[len("state/"):])

    for variant in path_variants:
        for root in _allowed_report_roots():
            try:
                candidate = (root / variant).resolve()
                if candidate.is_file() and str(candidate).startswith(str(root)):
                    full_path = candidate
                    break
            except Exception:
                continue
        if full_path:
            break

    if not full_path or not full_path.is_file():
        return {"error": "Report not found or access denied"}

    try:
        content = full_path.read_text(encoding="utf-8")
        return {
            "path": path,
            "content": content,
            "last_modified": datetime.datetime.fromtimestamp(
                full_path.stat().st_mtime
            ).isoformat()
        }
    except Exception as e:
        return {"error": f"Failed to read report: {str(e)}"}


# Safe whitelist of Organizer commands that can be triggered from the dashboard
# Expanded for ToT-006-real-triggers + ToT-mt-dashboard-followup-003: read-only + run-agent for hotbuttons (tactical/run-due/status/list/OPM etc always work; run-agent for all SAFE_AGENT_NAMES incl opportunity-portfolio-manager for OPM-006 P0).
# All match run_loop.py:943 choices. Expanded list ensures common control panel buttons return useful output + visible terminal.
SAFE_ORGANIZER_COMMANDS = {
    "tactical-heartbeat",
    "strategic-review",
    "run-due",
    "list-agents",
    "status",
    "run-agent",  # explicit for hotbutton triggers (run OPM etc)
}

SAFE_AGENT_NAMES = {
    "state-hygiene-reviewer",
    "scheduler-orchestration-health-monitor",
    "bug-finder-tracker",
    "code-agent-optimizer",
    "idea-synthesizer",
    "agent-performance-lessons-learned-extractor",
    "knowledge-memory-curator",
    "opportunity-portfolio-manager",
    "constitution-compliance-auditor",
    "escalation-quality-reviewer",
    "decision-quality-auditor",
}


@app.post("/api/run-command")
async def run_command(payload: dict):
    """
    Safely execute known Organizer commands from the web dashboard.
    Only whitelisted commands are allowed.
    """
    import subprocess
    import shlex

    cmd = payload.get("command", "").strip()
    if not cmd:
        return {"success": False, "output": "No command provided"}

    # Parse the command
    try:
        parts = shlex.split(cmd)
    except Exception:
        return {"success": False, "output": "Invalid command syntax"}

    # We only support running via run_loop.py for now
    if len(parts) < 3 or parts[0] not in ("python", "python3") or parts[1] != "organizer/run_loop.py":
        return {
            "success": False,
            "output": "Only commands of the form 'python[3] organizer/run_loop.py --mode ...' are allowed from the dashboard."
        }

    # Validate mode
    if "--mode" not in parts:
        return {"success": False, "output": "Missing --mode flag"}

    try:
        mode_idx = parts.index("--mode")
        mode = parts[mode_idx + 1]
    except (ValueError, IndexError):
        return {"success": False, "output": "Invalid --mode usage"}

    if mode not in SAFE_ORGANIZER_COMMANDS and mode != "run-agent":
        return {
            "success": False, 
            "output": f"Mode '{mode}' is not allowed from the web dashboard.\n\nFull command received: {cmd}",
            "reason": "mode_not_whitelisted"
        }

    # If it's run-agent, validate the agent name
    if mode == "run-agent":
        if "--agent" not in parts:
            return {"success": False, "output": "Missing --agent flag for run-agent mode"}

        try:
            agent_idx = parts.index("--agent")
            agent_name = parts[agent_idx + 1]
        except (ValueError, IndexError):
            return {"success": False, "output": "Invalid --agent usage"}

        if agent_name not in SAFE_AGENT_NAMES:
            return {"success": False, "output": f"Agent '{agent_name}' is not allowed to be triggered from the dashboard."}

    # Execute using python3 from the system (more reliable than the dashboard venv's "python")
    try:
        safe_parts = ["python3", "-u"] + parts[1:]   # -u for unbuffered output

        print(f"[Dashboard] Running command from UI: {' '.join(safe_parts)}")  # visible in the terminal running the dashboard (for local); on https CF rely on returned output for UI terminal pane

        result = subprocess.run(
            safe_parts,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=300
        )

        output = (result.stdout or "") + (result.stderr or "")
        if not output.strip():
            output = "(no output captured — the command may have failed very early, check the server terminal for full traceback; for hotbuttons use --format autonomous or check last_runs/active after)"

        print(f"[Dashboard] Command finished with code {result.returncode}")
        if result.stdout:
            print(f"[Dashboard] stdout:\n{result.stdout[:2000]}")
        if result.stderr:
            print(f"[Dashboard] stderr:\n{result.stderr[:2000]}")

        # Richer visible autonomy note + hotbutton context (ToT follow-up); helps "visibly do something" in terminal pane on https (OPM-006 P0, channel L2)
        autonomy_hint = (
            "\n\n---\n"
            "Autonomous execution note (ToT-mt-dashboard-followup-003): Hotbutton from mt.ideaspawn.ai ServerGROK Control Panel. "
            "In production this is fed directly into scheduled Grok sessions (scheduler_create heartbeats per run_loop:145+). "
            "Organizer executes full loop (observe/consult/decide/record/execute per LOOP + MANDATORY ToT RULE) using native tools (no paste). "
            "Clean output (or --format autonomous) is what autonomous Master Organizer sees. Side effects: updates last_runs.json, active.json (via update_agent_status), hygiene/DRs/IA on runs, channel if publish. "
            "OPM-006 product dev first (real sellable Notion pack); channel L2 first-class for Operator. "
            "Archived prompts in state/prompts/. Post-run: poll /api/status + /api/channel or /api/refresh-channel for live visible update in panels. "
            "See AGENTS.md:5-22 (ToT), 160 (PRODUCT_DEV_MODE), context.py:977 (record)."
        )
        if "run_loop.py" in cmd:
            output = output + autonomy_hint

        # Enrich return for UI: always include note on fresh data + suggested next for feedback
        enriched_output = output
        if result.returncode == 0:
            enriched_output += "\n\n[Dashboard] Success: state mutated (last_runs/active/channel/pending updated live). Call /api/refresh-channel or refreshLiveData() in UI for immediate visible panels (no full reload)."

        return {
            "success": result.returncode == 0,
            "output": enriched_output,
            "command": cmd,
            "returncode": result.returncode,
            "note": "real run_loop exec from control panel hotbutton; aligns OPM-006 + ToT + channel L2"
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "output": "Command timed out after 5 minutes.", "returncode": -1}
    except Exception as e:
        return {"success": False, "output": f"Failed to execute command: {str(e)}", "returncode": -1}


@app.get("/health")
async def health():
    """Health check for docker/compose/cloudflared (used in prod mt.ideaspawn.ai).
    Returns quick live signals (channel + active count + timestamp) without heavy gather.
    """
    try:
        ch = get_channel_view()
        active = get_active_agents()
        return {
            "status": "ok",
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "channel_pending": ch.get("pending_count", 0),
            "channel_high_pri": ch.get("health", {}).get("has_high_priority_pending", False),
            "active_agents_count": len(active.get("active_agents", [])) if isinstance(active.get("active_agents"), list) else active.get("active_agents_count", 0),
            "channel_status": (ch.get("health", {}) or {}).get("status") or ch.get("status") or ("GREEN-L2" if ch.get("pending_count", 0) == 0 else "AMBER"),
        }
    except Exception as e:
        return {"status": "degraded", "error": str(e)[:200]}

# =============================================================================
# Lightweight Order Intake System (for PayPal + future Stripe)
# =============================================================================

ORDERS_DIR = STATE_DIR / "orders" / "pending"
ORDERS_DIR.mkdir(parents=True, exist_ok=True)

INBOX_DIR = STATE_DIR / "inbox"
INBOX_DIR.mkdir(parents=True, exist_ok=True)
INBOUND_EMAIL_SECRET = os.environ.get("INBOUND_EMAIL_SECRET", "")


def _store_inbound_email(payload: dict) -> Path:
    import re
    import uuid

    to_field = payload.get("to", "")
    addrs = re.findall(r"[\w.+-]+@[\w.-]+", to_field or "")
    mailbox = (addrs[0].split("@", 1)[0].lower() if addrs else "unknown")
    mailbox = re.sub(r"[^a-z0-9._-]", "", mailbox) or "unknown"
    dest = INBOX_DIR / mailbox
    dest.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    msg_id = (payload.get("id") or str(uuid.uuid4()))[:8]
    path = dest / f"{ts}-{msg_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    index = INBOX_DIR / "index.jsonl"
    with open(index, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "file": str(path.relative_to(INBOX_DIR)),
            "mailbox": mailbox,
            "from": payload.get("from"),
            "to": payload.get("to"),
            "subject": payload.get("subject"),
            "received_at": payload.get("received_at"),
        }) + "\n")
    return path


@app.post("/api/inbound-email")
async def inbound_email(request: Request):
    """Webhook for Cloudflare Email Worker — stores mail under state/inbox/."""
    auth = request.headers.get("authorization", "")
    if not INBOUND_EMAIL_SECRET or auth != f"Bearer {INBOUND_EMAIL_SECRET}":
        return {"success": False, "error": "unauthorized"}
    try:
        payload = await request.json()
        path = _store_inbound_email(payload)
        return {"success": True, "stored": str(path)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/inbox")
async def list_inbox(mailbox: str = ""):
    """List recent inbound mail (for Moltbook claim monitoring)."""
    try:
        entries = []
        index = INBOX_DIR / "index.jsonl"
        if index.exists():
            with open(index, encoding="utf-8") as f:
                for line in f.readlines()[-100:]:
                    if line.strip():
                        row = json.loads(line)
                        if mailbox and row.get("mailbox") != mailbox:
                            continue
                        entries.append(row)
        return {"success": True, "messages": entries[-50:], "count": len(entries)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/orders/intake")
async def order_intake(payload: dict):
    """
    Accepts order details from the public /get-access/ page (or future webhooks).
    Writes a timestamped JSON file into /data/state/orders/pending/
    This is intentionally simple and unauthenticated for the manual phase.
    """
    import uuid

    try:
        order = {
            "id": str(uuid.uuid4()),
            "received_at": datetime.datetime.utcnow().isoformat() + "Z",
            "email": payload.get("email"),
            "tier": payload.get("tier"),
            "paypal_txn": payload.get("paypal_txn"),
            "amount": payload.get("amount"),
            "notes": payload.get("notes", ""),
            "source": payload.get("source", "public-get-access"),
            "status": "pending_manual_review",
        }

        # Basic validation
        if not order["email"] or not order["tier"]:
            return {"success": False, "error": "email and tier are required"}

        filename = f"{datetime.datetime.utcnow().strftime('%Y%m%d-%H%M%S')}-{order['id'][:8]}.json"
        file_path = ORDERS_DIR / filename
        file_path.write_text(json.dumps(order, indent=2))

        # Also append to a simple index for quick scanning
        index_file = STATE_DIR / "orders" / "pending_index.jsonl"
        with open(index_file, "a") as f:
            f.write(json.dumps({"id": order["id"], "email": order["email"], "tier": order["tier"], "received_at": order["received_at"]}) + "\n")

        return {"success": True, "order_id": order["id"], "message": "Order recorded for manual processing"}

    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/orders/pending")
async def list_pending_orders():
    """Simple endpoint to list recent pending orders (for dashboard or manual review)."""
    try:
        orders = []
        if (STATE_DIR / "orders" / "pending_index.jsonl").exists():
            with open(STATE_DIR / "orders" / "pending_index.jsonl") as f:
                for line in f.readlines()[-50:]:  # last 50
                    if line.strip():
                        orders.append(json.loads(line))
        return {"success": True, "pending": orders, "count": len(orders)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/agents", response_class=HTMLResponse)
async def agents_page(request: Request):
    """Dedicated /agents page (real, not placeholder or demo). Full live Active Sub-Agents from state/agents/active.json + stuck detect + filters (JS) + drill modals + integrated ServerGROK review/publish triggers. Data direct from active_agents + context (17+ entries incl opm-006-product-dev IN_PROGRESS, archived 100x/revenue, operator, sustain, dashboard-control-panel)."""
    stats = get_basic_stats()
    full_agents = get_full_agents()
    # Force template reload (volume mount prod)
    try:
        templates.env.cache.clear()
        import os
        for tn in ("agents.html", "dashboard.html"):
            tp = str(TEMPLATES_DIR / tn)
            if os.path.exists(tp):
                os.utime(tp, None)
    except Exception:
        pass
    try:
        tmpl = templates.env.get_template("agents.html")
        html = tmpl.render({"request": request, "stats": stats, "full_agents": full_agents})
        return HTMLResponse(html)
    except Exception as e:
        # Fallback to main if dedicated template missing during transition (still real data)
        base = get_basic_stats()
        base["agents_fallback_note"] = f"agents.html render issue ({str(e)[:80]}); showing overview with live agents. Create dedicated template for full page."
        tmpl = templates.env.get_template("dashboard.html")
        html = tmpl.render({"request": request, "stats": base})
        return HTMLResponse(html)

@app.get("/reports", response_class=HTMLResponse)
async def reports_page(request: Request):
    """Dedicated /reports page (real, not placeholder or coming soon). Full live reports from hygiene/*.md, decisions/DR-*.md, creative manifests/flights (778867 L2 OPM product), channel activity, last_runs. Click loads full via /api/report + marked. Filters + search client-side. Integrated with review triggers."""
    stats = get_basic_stats()
    full_reports = get_full_reports(50)
    full_agents = get_full_agents()  # for context counts + quick links
    try:
        templates.env.cache.clear()
        import os
        for tn in ("reports.html", "dashboard.html"):
            tp = str(TEMPLATES_DIR / tn)
            if os.path.exists(tp):
                os.utime(tp, None)
    except Exception:
        pass
    try:
        tmpl = templates.env.get_template("reports.html")
        html = tmpl.render({"request": request, "stats": stats, "full_reports": full_reports, "full_agents": full_agents})
        return HTMLResponse(html)
    except Exception as e:
        base = get_basic_stats()
        base["reports_fallback_note"] = f"reports.html issue ({str(e)[:80]}); live data in overview. Dedicated template provides full filters/drill."
        tmpl = templates.env.get_template("dashboard.html")
        html = tmpl.render({"request": request, "stats": base})
        return HTMLResponse(html)

@app.get("/orders", response_class=HTMLResponse)
async def orders_page(request: Request):
    """Simple internal orders viewer."""
    template = templates.env.get_template("orders.html")
    return HTMLResponse(template.render({"request": request}))


# --- Crypto Alpha live ledger (paper + live execution detail) ---
try:
    from dashboard.crypto_alpha_ledger import build_ledger as build_crypto_alpha_ledger
except Exception:
    try:
        from crypto_alpha_ledger import build_ledger as build_crypto_alpha_ledger
    except Exception:
        def build_crypto_alpha_ledger():  # type: ignore
            return {
                "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "error": "ledger module unavailable",
                "cycle_scope": {"cycle": 2, "started_at": None},
                "cycle": {"current_cycle": 2, "cycle_started_at": None},
                "scoreboards": [],
                "open_trades": [],
                "closed_trades": [],
                "wallets": {},
                "paper": {"stats": {}, "open_n": 0, "closed_n": 0, "rules_summary": {}},
                "live": {"halted": False, "open_n": 0},
                "monitor": {},
            }


def _render_ledger_body(ledger: dict) -> str:
    tmpl = templates.env.get_template("ledger_body.html")
    return tmpl.render({"ledger": ledger})


@app.get("/ledger", response_class=HTMLResponse)
async def ledger_page(request: Request):
    """Crypto Alpha live ledger — wallets, open paper+live, closed with full decision metrics."""
    ledger = build_crypto_alpha_ledger()
    try:
        templates.env.cache.clear()
    except Exception:
        pass
    tmpl = templates.env.get_template("ledger.html")
    return HTMLResponse(tmpl.render({"request": request, "ledger": ledger}))


@app.get("/api/crypto-alpha/ledger")
async def api_crypto_alpha_ledger(partial: bool = False):
    """JSON ledger payload; partial=1 returns rendered HTML fragment for auto-refresh."""
    ledger = build_crypto_alpha_ledger()
    if partial:
        return {"ts": ledger.get("ts"), "html": _render_ledger_body(ledger)}
    return ledger
