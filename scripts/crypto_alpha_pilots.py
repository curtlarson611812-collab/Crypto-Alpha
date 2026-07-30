#!/usr/bin/env python3
"""Parallel paper pilot books — shared sense, independent entry rules (Phase 1).

Pilot A (control) uses legacy paths (meme-book.json) for live mirror + health SSOT.
Pilots B–F live under paper/pilots/<slug>/ with isolated watchlist/engine/journal.
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
PAPER = ROOT / "paper"
MANIFEST_PATH = PAPER / "pilots" / "manifest.json"
PILOTS_DIR = PAPER / "pilots"
FUNNEL_TELEMETRY_PATH = PILOTS_DIR / "funnel-telemetry.jsonl"
CANDIDATE_STREAM = PAPER / "candidate-decisions.jsonl"

# Entry-only overrides per pilot; exits + prey gates inherit from active policy.
PILOT_SPECS: List[Dict[str, Any]] = [
    {
        "id": "A",
        "slug": "control",
        "label": "Control K3/15",
        "role": "Baseline (cycle 5)",
        "primary": True,
        "rule_overrides": {},
    },
    {
        "id": "B",
        "slug": "k2-fast",
        "label": "K2-fast",
        "role": "duky-class recovery",
        "primary": False,
        "rule_overrides": {"persistence_marks_required": 2},
    },
    {
        "id": "C",
        "slug": "k3-wide",
        "label": "K3-wide",
        "role": "phase-flicker tolerance",
        "primary": False,
        "rule_overrides": {"watchlist_ttl_min": 30},
    },
    {
        "id": "D",
        "slug": "k2-wide",
        "label": "K2-wide",
        "role": "B+C combined",
        "primary": False,
        "rule_overrides": {"persistence_marks_required": 2, "watchlist_ttl_min": 30},
    },
    {
        "id": "E",
        "slug": "score8",
        "label": "Score8",
        "role": "higher bar",
        "primary": False,
        "rule_overrides": {"min_entry_score": 8.0},
    },
    {
        "id": "F",
        "slug": "flow-strict",
        "label": "Flow-strict",
        "role": "tighter buy pressure (bs≥1.6)",
        "primary": False,
        "rule_overrides": {"faucet_entry_min_buy_sell_m5": 1.6},
    },
]


@dataclass(frozen=True)
class PilotPaths:
    pilot_id: str
    slug: str
    book: Path
    watchlist: Path
    engine: Path
    journal: Path
    mark_history: Path


@dataclass(frozen=True)
class PilotSpec:
    pilot_id: str
    slug: str
    label: str
    role: str
    primary: bool
    rule_overrides: Mapping[str, Any]
    paths: PilotPaths

    def policy(self, base: Optional[rules_mod.ActivePolicy] = None) -> rules_mod.ActivePolicy:
        return build_pilot_policy(self, base=base)


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _legacy_paths(pilot_id: str, slug: str) -> PilotPaths:
    return PilotPaths(
        pilot_id=pilot_id,
        slug=slug,
        book=PAPER / "meme-book.json",
        watchlist=PAPER / "watchlist.json",
        engine=PAPER / "engine-state.json",
        journal=PAPER / "entry-journal.json",
        mark_history=PAPER / "mark-history.jsonl",
    )


def _pilot_dir_paths(pilot_id: str, slug: str) -> PilotPaths:
    d = PILOTS_DIR / f"{pilot_id}-{slug}"
    return PilotPaths(
        pilot_id=pilot_id,
        slug=slug,
        book=d / "meme-book.json",
        watchlist=d / "watchlist.json",
        engine=d / "engine-state.json",
        journal=d / "entry-journal.json",
        mark_history=d / "mark-history.jsonl",
    )


def paths_for_spec(spec: Mapping[str, Any]) -> PilotPaths:
    pid = str(spec["id"])
    slug = str(spec["slug"])
    if spec.get("primary"):
        return _legacy_paths(pid, slug)
    return _pilot_dir_paths(pid, slug)


def load_specs() -> List[PilotSpec]:
    out: List[PilotSpec] = []
    manifest = load_manifest()
    entries = manifest.get("pilots") if manifest else None
    raw_list = entries if isinstance(entries, list) and entries else PILOT_SPECS
    for raw in raw_list:
        if not isinstance(raw, dict):
            continue
        paths = paths_for_spec(raw)
        out.append(
            PilotSpec(
                pilot_id=str(raw["id"]),
                slug=str(raw["slug"]),
                label=str(raw.get("label") or raw["slug"]),
                role=str(raw.get("role") or ""),
                primary=bool(raw.get("primary")),
                rule_overrides=dict(raw.get("rule_overrides") or {}),
                paths=paths,
            )
        )
    return out


def primary_pilot() -> PilotSpec:
    for p in load_specs():
        if p.primary:
            return p
    specs = load_specs()
    if not specs:
        raise RuntimeError("no pilots configured")
    return specs[0]


def load_manifest() -> Dict[str, Any]:
    if not MANIFEST_PATH.is_file():
        return {}
    try:
        return json.loads(MANIFEST_PATH.read_text())
    except Exception:
        return {}


def save_manifest(manifest: Dict[str, Any]) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    caio.atomic_write_json(MANIFEST_PATH, manifest)


def build_pilot_policy(
    spec: PilotSpec,
    *,
    base: Optional[rules_mod.ActivePolicy] = None,
) -> rules_mod.ActivePolicy:
    """Merge active policy rules with pilot entry overrides; distinct policy_hash per pilot."""
    base = base or rules_mod.load_active_policy()
    # Control / no-override pilots share canonical hash with sense candidate stream.
    if not spec.rule_overrides:
        return base
    rules: Dict[str, Any] = dict(base.rules)
    rules.update(dict(spec.rule_overrides))
    rules_mod.assert_rules_complete(rules)
    document: Dict[str, Any] = {
        "schema_version": base.document.get("schema_version", "2.0.0"),
        "policy_id": f"{base.policy_id}_PILOT_{spec.pilot_id}",
        "paper_cycle": base.paper_cycle,
        "pilot_id": spec.pilot_id,
        "pilot_slug": spec.slug,
        "pilot_label": spec.label,
        "base_policy_hash": base.policy_hash,
        "rule_overrides": dict(spec.rule_overrides),
        "rules": rules,
    }
    ph = rules_mod.policy_hash_of(document)
    return rules_mod.ActivePolicy(
        document=document,
        rules=rules,
        policy_hash=ph,
        policy_id=str(document["policy_id"]),
        paper_cycle=int(document["paper_cycle"]),
    )


def fresh_pilot_book(
    spec: PilotSpec,
    rules: Mapping[str, Any],
    *,
    paper_equity: float = 500.0,
    cycle: Optional[int] = None,
) -> Dict[str, Any]:
    book_rules = dict(rules)
    if cycle is not None:
        book_rules["paper_cycle"] = cycle
    max_pos = int(book_rules.get("max_positions") or 5)
    max_per = float(book_rules.get("max_per_position_usdc") or 50.0)
    return {
        "schema_version": "1.1",
        "pilot_id": spec.pilot_id,
        "pilot_slug": spec.slug,
        "pilot_label": spec.label,
        "started_at": iso(),
        "paper_equity_usdc": paper_equity,
        "cash_usdc": paper_equity,
        "max_positions": max_pos,
        "max_per_position_usdc": max_per,
        "cycle_new_opens": 0,
        "rules": book_rules,
        "open": [],
        "closed": [],
        "stats": {"trades": 0, "wins": 0, "losses": 0, "net_pnl_usdc": 0.0},
    }


def empty_sidecar(cleared_at: Optional[str] = None) -> Dict[str, Any]:
    ts = cleared_at or iso()
    return {"schema_version": "1.0", "cleared_at": ts, "items": []}


def empty_engine(cleared_at: Optional[str] = None) -> Dict[str, Any]:
    ts = cleared_at or iso()
    return {
        "schema_version": "1.0",
        "cleared_at": ts,
        "items": [],
        "cursor": {},
        "processed_event_ids": [],
        "candidate_stream_offset": 0,
    }


def empty_journal() -> Dict[str, Any]:
    return {"schema_version": "1.0", "records": []}


def stamp_book_meta(book: Dict[str, Any], spec: PilotSpec) -> None:
    book["pilot_id"] = spec.pilot_id
    book["pilot_slug"] = spec.slug
    book["pilot_label"] = spec.label


def reset_parallel_pilots(
    *,
    cycle: int,
    base_rules: Mapping[str, Any],
    paper_equity: float = 500.0,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    """Fresh B–F books on cycle reset (control book handled by paper-reset)."""
    results: List[Dict[str, Any]] = []
    for raw in PILOT_SPECS:
        if raw.get("primary"):
            continue
        spec = PilotSpec(
            pilot_id=str(raw["id"]),
            slug=str(raw["slug"]),
            label=str(raw.get("label") or raw["slug"]),
            role=str(raw.get("role") or ""),
            primary=False,
            rule_overrides=dict(raw.get("rule_overrides") or {}),
            paths=paths_for_spec(raw),
        )
        policy = build_pilot_policy(spec, base=rules_mod.load_active_policy(force=True))
        rules = dict(policy.rules)
        rules["paper_cycle"] = cycle
        book = fresh_pilot_book(spec, rules, paper_equity=paper_equity, cycle=cycle)
        if dry_run:
            results.append({"pilot_id": spec.pilot_id, "dry_run": True})
            continue
        spec.paths.book.parent.mkdir(parents=True, exist_ok=True)
        caio.atomic_write_json(spec.paths.book, book)
        caio.atomic_write_json(spec.paths.watchlist, empty_sidecar())
        caio.atomic_write_json(spec.paths.engine, empty_engine())
        caio.atomic_write_json(spec.paths.journal, empty_journal())
        if spec.paths.mark_history.exists():
            spec.paths.mark_history.write_text("")
        results.append({"pilot_id": spec.pilot_id, "book": str(spec.paths.book)})
    if not dry_run:
        FUNNEL_TELEMETRY_PATH.parent.mkdir(parents=True, exist_ok=True)
        FUNNEL_TELEMETRY_PATH.write_text("")
    return results


def init_pilot_dirs(spec: PilotSpec, *, dry_run: bool = False) -> Dict[str, Any]:
    """Create or refresh non-primary pilot book + sidecars (does not reset control book)."""
    if spec.primary:
        return {"pilot_id": spec.pilot_id, "skipped": "primary_use_legacy"}

    policy = spec.policy()
    cycle = policy.paper_cycle
    book = fresh_pilot_book(spec, policy.rules, cycle=cycle)
    paths = spec.paths
    result = {
        "pilot_id": spec.pilot_id,
        "slug": spec.slug,
        "book": str(paths.book),
        "policy_hash12": policy.policy_hash[:12],
        "rule_overrides": dict(spec.rule_overrides),
    }
    if dry_run:
        return result

    paths.book.parent.mkdir(parents=True, exist_ok=True)
    caio.atomic_write_json(paths.book, book)
    caio.atomic_write_json(paths.watchlist, empty_sidecar())
    caio.atomic_write_json(paths.engine, empty_engine())
    caio.atomic_write_json(paths.journal, empty_journal())
    if paths.mark_history.exists():
        paths.mark_history.write_text("")
    return result


def init_all(*, dry_run: bool = False, include_primary_meta: bool = True) -> Dict[str, Any]:
    """Bootstrap manifest + pilot dirs; stamp pilot_id on control book."""
    base = rules_mod.load_active_policy()
    manifest: Dict[str, Any] = {
        "schema_version": "1.0",
        "started_at": iso(),
        "paper_equity_usdc": 500.0,
        "pilots": PILOT_SPECS,
        "notes": "Phase 1 parallel paper — shared exits, entry overrides per pilot",
    }
    results: List[Dict[str, Any]] = []

    if include_primary_meta and not dry_run:
        spec_a = PilotSpec(
            pilot_id="A",
            slug="control",
            label="Control K3/15",
            role="Baseline",
            primary=True,
            rule_overrides={},
            paths=_legacy_paths("A", "control"),
        )
        if spec_a.paths.book.is_file():
            book = json.loads(spec_a.paths.book.read_text())
            stamp_book_meta(book, spec_a)
            rules_mod.sync_book_rules_from_policy(book, base.rules)
            caio.atomic_write_json(spec_a.paths.book, book)

    for raw in PILOT_SPECS:
        spec = PilotSpec(
            pilot_id=str(raw["id"]),
            slug=str(raw["slug"]),
            label=str(raw.get("label") or raw["slug"]),
            role=str(raw.get("role") or ""),
            primary=bool(raw.get("primary")),
            rule_overrides=dict(raw.get("rule_overrides") or {}),
            paths=paths_for_spec(raw),
        )
        if spec.primary:
            results.append({"pilot_id": spec.pilot_id, "primary": True, "book": str(spec.paths.book)})
            continue
        results.append(init_pilot_dirs(spec, dry_run=dry_run))

    if not dry_run:
        save_manifest(manifest)
    return {"ok": True, "dry_run": dry_run, "pilots": results, "manifest": str(MANIFEST_PATH)}


def _count_vetoes(logs: List[Dict[str, Any]], decision: str) -> Dict[str, int]:
    """Tally skip/decay reasons from mark-cycle stream or persist logs."""
    out: Dict[str, int] = {}
    for row in logs:
        if row.get("decision") != decision:
            continue
        if decision == "SKIP":
            for v in row.get("vetoes") or []:
                out[str(v)] = out.get(str(v), 0) + 1
        if row.get("phase"):
            vetoes_list = row.get("vetoes") or []
            if "HARD_PHASE_VETO" not in vetoes_list:
                out[f"phase:{row['phase']}"] = out.get(f"phase:{row['phase']}", 0) + 1
        elif decision == "WATCHLIST_DECAY" and row.get("reason"):
            key = str(row["reason"])
            out[key] = out.get(key, 0) + 1
    return out


def append_funnel_telemetry(
    pilot_id: str,
    *,
    stream_logs: List[Dict[str, Any]],
    persist_logs: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    watchlist_n: int,
    watchlist_items: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Append one mark-cycle funnel row for dashboard aggregation."""
    skip_reasons = _count_vetoes(stream_logs, "SKIP")
    decay_reasons = _count_vetoes(persist_logs, "WATCHLIST_DECAY")
    row: Dict[str, Any] = {
        "ts": iso(),
        "pilot_id": pilot_id,
        "watchlist_n": watchlist_n,
        "ingest_upsert": sum(1 for x in stream_logs if x.get("decision") == "WATCHLIST_UPSERT"),
        "ingest_skip": sum(1 for x in stream_logs if x.get("decision") == "SKIP"),
        "ingest_skip_reasons": skip_reasons,
        "persist_decay": sum(1 for x in persist_logs if x.get("decision") == "WATCHLIST_DECAY"),
        "persist_expired": sum(1 for x in persist_logs if x.get("decision") == "WATCHLIST_EXPIRED"),
        "persist_decay_reasons": decay_reasons,
        "opens": sum(1 for e in events if e.get("type") == "open"),
        "open_vetoes": sum(1 for e in events if e.get("type") == "watchlist_veto"),
    }
    if watchlist_items:
        row["watchlist"] = [
            {
                "symbol": it.get("symbol"),
                "marks": int(it.get("consecutive_faucet_marks") or 0),
                "required": int(it.get("required_marks") or 0),
                "phase": (it.get("last_velocity") or {}).get("phase"),
                "failure_streak": int(it.get("valid_failure_streak") or 0),
            }
            for it in watchlist_items[:5]
        ]
    FUNNEL_TELEMETRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FUNNEL_TELEMETRY_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def aggregate_funnel_telemetry(
    *,
    since_ts: Optional[str] = None,
    pilot_ids: Optional[List[str]] = None,
    tail_lines: int = 50000,
) -> Dict[str, Any]:
    """Sum funnel telemetry jsonl per pilot (since timestamp if set)."""
    ids = pilot_ids or [s["id"] for s in PILOT_SPECS]
    totals: Dict[str, Dict[str, Any]] = {
        pid: {
            "ingest_upsert": 0,
            "ingest_skip": 0,
            "ingest_skip_reasons": {},
            "persist_decay": 0,
            "persist_expired": 0,
            "persist_decay_reasons": {},
            "opens": 0,
            "open_vetoes": 0,
            "cycles": 0,
        }
        for pid in ids
    }
    if not FUNNEL_TELEMETRY_PATH.is_file():
        return {"since": since_ts, "pilots": totals, "rows": 0}

    lines = FUNNEL_TELEMETRY_PATH.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    rows_n = 0
    for line in lines[-tail_lines:]:
        try:
            r = json.loads(line)
        except Exception:
            continue
        ts = str(r.get("ts") or "")
        if since_ts and ts and ts < since_ts:
            continue
        pid = str(r.get("pilot_id") or "")
        if pid not in totals:
            continue
        rows_n += 1
        t = totals[pid]
        t["cycles"] += 1
        for key in ("ingest_upsert", "ingest_skip", "persist_decay", "persist_expired", "opens", "open_vetoes"):
            t[key] += int(r.get(key) or 0)
        for bucket, field in (
            ("ingest_skip_reasons", "ingest_skip_reasons"),
            ("persist_decay_reasons", "persist_decay_reasons"),
        ):
            for reason, cnt in (r.get(field) or {}).items():
                t[bucket][reason] = t[bucket].get(reason, 0) + int(cnt)
    return {"since": since_ts, "pilots": totals, "rows": rows_n}


def aggregate_candidate_stream(*, since_ts: Optional[str] = None) -> Dict[str, Any]:
    """Backfill funnel stats from control candidate-decisions.jsonl."""
    out: Dict[str, Any] = {
        "total": 0,
        "faucet_on": 0,
        "mixed": 0,
        "slowing": 0,
        "other_phase": 0,
        "faucet_symbols": [],
    }
    if not CANDIDATE_STREAM.is_file():
        return out
    sym_seen: set = set()
    for line in CANDIDATE_STREAM.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        ts = str(r.get("ts") or "")
        if since_ts and ts and ts < since_ts:
            continue
        out["total"] += 1
        phase = str((r.get("features") or {}).get("phase") or "?").upper()
        if phase == "FAUCET_ON":
            out["faucet_on"] += 1
            sym = (r.get("features") or {}).get("symbol")
            if sym and sym not in sym_seen:
                sym_seen.add(sym)
                out["faucet_symbols"].append(str(sym))
        elif phase == "MIXED":
            out["mixed"] += 1
        elif phase == "SLOWING":
            out["slowing"] += 1
        else:
            out["other_phase"] += 1
    return out


def pilot_scoreboard() -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for spec in load_specs():
        p = spec.paths.book
        if not p.is_file():
            rows.append({"pilot_id": spec.pilot_id, "missing": True})
            continue
        book = json.loads(p.read_text())
        st = book.get("stats") or {}
        rules = book.get("rules") or {}
        rows.append(
            {
                "pilot_id": spec.pilot_id,
                "label": spec.label,
                "open": len(book.get("open") or []),
                "cash": book.get("cash_usdc"),
                "net_pnl": st.get("net_pnl_usdc"),
                "trades": st.get("trades"),
                "wins": st.get("wins"),
                "losses": st.get("losses"),
                "cycle_new_opens": book.get("cycle_new_opens"),
                "persistence_marks": rules.get("persistence_marks_required"),
                "watchlist_ttl_min": rules.get("watchlist_ttl_min"),
                "min_entry_score": rules.get("min_entry_score"),
            }
        )
    return {"ts": iso(), "pilots": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description="Parallel paper pilot books")
    ap.add_argument("cmd", choices=["init", "scoreboard"], help="init pilots or print scoreboard")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.cmd == "init":
        out = init_all(dry_run=args.dry_run)
    else:
        out = pilot_scoreboard()
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
