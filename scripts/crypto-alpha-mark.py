#!/usr/bin/env python3
"""Fast mark loop — sole writer for meme paper books (exits + entries).

Runs every minute. Pilot A (control) uses legacy paths + live mirror.
Pilots B–F run in parallel with entry-only rule overrides (Phase 1).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import crypto_alpha_follow as follow_mod
import crypto_alpha_io as caio
import crypto_alpha_pilots as pilots_mod
import crypto_alpha_rules as rules_mod
import crypto_alpha_state as cast

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
PENDING_BOOSTS = ROOT / "hot" / "pending-boosts.json"
CANDIDATE_STREAM = ROOT / "paper" / "candidate-decisions.jsonl"
MARK_LOCK = caio.locks_dir(ROOT) / "mark-process.lock"
BOOK_LOCK = caio.locks_dir(ROOT) / "state-commit.lock"

sys.path.insert(0, "/data/moneytree-src/scripts")
spec = importlib.util.spec_from_file_location(
    "crypto_alpha_sense",
    "/data/moneytree-src/scripts/crypto-alpha-sense.py",
)
sense = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(sense)


def load_pending_boosts() -> List[Dict[str, Any]]:
    if not PENDING_BOOSTS.exists():
        return []
    try:
        data = json.loads(PENDING_BOOSTS.read_text())
        rows = data.get("boosts") or data.get("boosts_raw") or []
        return rows if isinstance(rows, list) else []
    except Exception:
        return []


def _load_pilot_state(
    spec: pilots_mod.PilotSpec,
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    paths = spec.paths
    if spec.primary:
        book = sense.load_meme_book()
    else:
        book = caio.read_json(paths.book, {
            "paper_equity_usdc": 500.0,
            "cash_usdc": 500.0,
            "open": [],
            "closed": [],
            "stats": {"trades": 0, "wins": 0, "losses": 0, "net_pnl_usdc": 0.0},
            "rules": {},
        })
    wl = caio.read_json(paths.watchlist, cast.empty_watchlist())
    eng = caio.read_json(paths.engine, cast.empty_engine_state())
    journal = caio.read_json(paths.journal, cast.empty_entry_journal())
    if not isinstance(wl, dict):
        wl = cast.empty_watchlist()
    if not isinstance(eng, dict):
        eng = cast.empty_engine_state()
    if not isinstance(journal, dict):
        journal = cast.empty_entry_journal()
    pilots_mod.stamp_book_meta(book, spec)
    return book, wl, eng, journal


def _commit_pilot_state(
    spec: pilots_mod.PilotSpec,
    book: Dict[str, Any],
    watchlist: Dict[str, Any],
    engine: Dict[str, Any],
    journal: Dict[str, Any],
) -> None:
    paths = spec.paths

    def _write() -> None:
        caio.atomic_write_json(paths.book, book)
        caio.atomic_write_json(paths.watchlist, watchlist)
        caio.atomic_write_json(paths.engine, engine)
        caio.atomic_write_json(paths.journal, journal)

    caio.with_file_lock(BOOK_LOCK, _write, timeout_s=5.0)


def _ingest_candidate_stream(
    engine: Dict[str, Any],
    watchlist: Dict[str, Any],
    policy: rules_mod.ActivePolicy,
) -> List[Dict[str, Any]]:
    """Read new candidate-decisions.jsonl rows into watchlist (control pilot only)."""
    logs: List[Dict[str, Any]] = []
    offset = int(engine.get("candidate_stream_offset") or 0)
    events: List[cast.CandidateEvent] = []
    new_offset = offset
    for pos, row in caio.iter_jsonl_from_offset(CANDIDATE_STREAM, offset):
        line = (json.dumps(row, ensure_ascii=False) + "\n").encode()
        new_offset = pos + len(line)
        if row.get("decision") not in ("QUEUE_FOR_WATCH", "DISCOVERED"):
            continue
        if not row.get("pair_address"):
            continue
        events.append(
            cast.CandidateEvent(
                event_id=str(row["event_id"]),
                ts=str(row.get("ts") or sense.iso()),
                chain=str(row["chain"]),
                token=str(row["token"]),
                pair_address=str(row["pair_address"]),
                entry_pattern=str(row.get("entry_pattern") or "boost_scored"),
                features=dict(row.get("features") or {}),
                rules_hash=str(row.get("rules_hash") or policy.policy_hash),
                decision="QUEUE_FOR_WATCH",
            )
        )
    if events:
        logs.extend(cast.apply_candidate_events(engine, watchlist, events, policy.rules))
    engine["candidate_stream_offset"] = new_offset
    return logs


def _snapshot_from_pair(chain: str, pair: str) -> cast.MarketSnapshot:
    try:
        snap = sense.pair_snapshot(chain, pair)
        vel = sense.velocity_from_snap(snap) if snap else {}
        px = float(snap.get("priceUsd") or 0) if snap else None
        liq = float((snap.get("liquidity") or {}).get("usd") or 0) if snap else None
        return cast.MarketSnapshot(
            chain=str(chain),
            pair_address=str(pair),
            observed_at=sense.iso(),
            price_usd=px,
            liq_usd=liq,
            velocity=vel or {},
            degraded=False,
        )
    except Exception:
        return cast.MarketSnapshot(
            chain=str(chain),
            pair_address=str(pair),
            observed_at=sense.iso(),
            price_usd=None,
            liq_usd=None,
            velocity={},
            degraded=True,
        )


def _build_snapshot_cache(
    watchlists: List[Dict[str, Any]],
    max_calls: int,
) -> Dict[Tuple[str, str], cast.MarketSnapshot]:
    """Fetch pair snapshots once for all pilots (shared DexScreener budget)."""
    keys: List[Tuple[str, str]] = []
    seen: Set[Tuple[str, str]] = set()
    for wl in watchlists:
        for item in wl.get("items") or []:
            chain = item.get("chain")
            pair = item.get("pair_address")
            if not chain or not pair:
                continue
            key = (str(chain), str(pair))
            if key in seen:
                continue
            seen.add(key)
            keys.append(key)
    cache: Dict[Tuple[str, str], cast.MarketSnapshot] = {}
    for key in keys[:max_calls]:
        cache[key] = _snapshot_from_pair(key[0], key[1])
    return cache


def _snapshots_for_watchlist(
    watchlist: Dict[str, Any],
    cache: Dict[Tuple[str, str], cast.MarketSnapshot],
) -> List[cast.MarketSnapshot]:
    out: List[cast.MarketSnapshot] = []
    for item in watchlist.get("items") or []:
        key = (str(item.get("chain") or ""), str(item.get("pair_address") or ""))
        if key in cache:
            out.append(cache[key])
    return out


def _run_pilot_cycle(
    spec: pilots_mod.PilotSpec,
    pending: List[Dict[str, Any]],
    entries_ok: bool,
    snapshot_cache: Dict[Tuple[str, str], cast.MarketSnapshot],
) -> Dict[str, Any]:
    policy = spec.policy()
    rules = policy.rules
    book, watchlist, engine, journal = _load_pilot_state(spec)
    rules_mod.ensure_cycle_open_counter(book)
    rules_mod.sync_book_rules_from_policy(book, rules)
    # Re-apply pilot entry overrides after policy sync (control has none).
    for k, v in spec.rule_overrides.items():
        book.setdefault("rules", {})[k] = v

    stream_logs: List[Dict[str, Any]] = []
    if spec.primary:
        stream_logs = _ingest_candidate_stream(engine, watchlist, policy)
    cast.reconcile_entry_commits(book, watchlist, journal)

    events: List[Dict[str, Any]] = []
    if book.get("open"):
        events = list(sense.mark_open_positions(book))

    persist = int(rules.get("persistence_marks_required") or 1)
    if entries_ok and persist <= 1 and pending:
        events += sense.maybe_open_from_boosts(book, pending, mark_events=events)
    elif entries_ok and persist > 1 and pending:
        scored = sense.maybe_open_from_boosts(
            book,
            pending,
            mark_events=events,
            decisions_only=True,
            rules_hash=policy.policy_hash,
        )
        cevents = [
            cast.CandidateEvent(
                event_id=str(r["event_id"]),
                ts=str(r["ts"]),
                chain=str(r["chain"]),
                token=str(r["token"]),
                pair_address=str(r["pair_address"]),
                entry_pattern=str(r.get("entry_pattern") or "boost_scored"),
                features=dict(r.get("features") or {}),
                rules_hash=str(r.get("rules_hash") or policy.policy_hash),
            )
            for r in scored
        ]
        stream_logs.extend(cast.apply_candidate_events(engine, watchlist, cevents, rules))

    snapshots = _snapshots_for_watchlist(watchlist, snapshot_cache)
    persist_logs = cast.apply_market_snapshots(book, watchlist, snapshots, rules)
    policy_meta = {
        "policy_hash": policy.policy_hash,
        "policy_id": policy.policy_id,
        "pilot_id": spec.pilot_id,
    }
    if entries_ok:
        max_new = int(rules.get("max_new_per_cycle") or 1)
        events += cast.process_watchlist_opens(
            book, watchlist, snapshots, rules, policy_meta, max_new=max_new
        )

    adapt_summary = None
    if spec.primary:
        try:
            import crypto_alpha_adapt as adapt

            adapt_summary = adapt.adapt_after_closes(book, events)
        except Exception as ex:
            adapt_summary = {"error": str(ex)}

    wl_items = list(watchlist.get("items") or [])
    _commit_pilot_state(spec, book, watchlist, engine, journal)
    sense.append_mark_history(book, events, history_path=spec.paths.mark_history)

    pilots_mod.append_funnel_telemetry(
        spec.pilot_id,
        stream_logs=stream_logs,
        persist_logs=persist_logs,
        events=events,
        watchlist_n=len(wl_items),
        watchlist_items=wl_items if wl_items else None,
    )

    follow_registered: List[Any] = []
    follow_summary = None
    if spec.primary:
        open_ids = {str(p.get("id") or "") for p in (book.get("open") or [])}
        follow_registered = follow_mod.register_closes_from_events(events, open_ids, rules)
        follow_summary = follow_mod.mark_follow_queue(
            sense.pair_snapshot, sense.velocity_from_snap, rules
        )

    return {
        "pilot_id": spec.pilot_id,
        "slug": spec.slug,
        "label": spec.label,
        "policy_hash": policy.policy_hash[:12],
        "persistence_marks_required": persist,
        "watchlist_n": len(watchlist.get("items") or []),
        "events_n": len(events),
        "events": [
            {
                "type": e.get("type"),
                "symbol": e.get("symbol"),
                "reason": e.get("exit_reason"),
                "pnl": e.get("pnl_usdc"),
                "pilot_id": spec.pilot_id,
                "pattern": e.get("entry_pattern") or e.get("pattern"),
            }
            for e in events
        ],
        "open_n": len(book.get("open") or []),
        "cash": book.get("cash_usdc"),
        "net_pnl": (book.get("stats") or {}).get("net_pnl_usdc"),
        "trades": (book.get("stats") or {}).get("trades"),
        "funnel": {
            "queued": len(stream_logs),
            "skipped": sum(1 for x in stream_logs if x.get("decision") == "SKIP"),
        },
        "adapt": adapt_summary,
        "follow": follow_summary,
        "follow_registered": follow_registered,
        "book": book,
        "watchlist": watchlist,
    }


def main() -> int:
    try:
        out = caio.with_file_lock(MARK_LOCK, _run_mark_cycle, timeout_s=180.0)
        print(json.dumps(out, indent=2))
        return 0
    except TimeoutError:
        print(json.dumps({"ts": sense.iso(), "skipped": True, "reason": "already_running"}))
        return 0


def _run_mark_cycle() -> Dict[str, Any]:
    entries_ok, entries_reason = rules_mod.entries_enabled()
    pending = load_pending_boosts()
    pilot_specs = pilots_mod.load_specs()
    if not pilot_specs:
        pilot_specs = [
            pilots_mod.PilotSpec(
                pilot_id="A",
                slug="control",
                label="Control",
                role="fallback",
                primary=True,
                rule_overrides={},
                paths=pilots_mod._legacy_paths("A", "control"),
            )
        ]

    # Pre-load watchlists to batch-fetch snapshots across pilots.
    loaded_wls: List[Dict[str, Any]] = []
    max_calls = 30
    for spec in pilot_specs:
        _, wl, _, _ = _load_pilot_state(spec)
        loaded_wls.append(wl)
        max_calls = max(max_calls, int((spec.policy().rules.get("max_pair_calls_per_mark") or 30)))

    snapshot_cache = _build_snapshot_cache(loaded_wls, max_calls)

    pilot_out: List[Dict[str, Any]] = []
    control_book: Optional[Dict[str, Any]] = None
    for spec in pilot_specs:
        result = _run_pilot_cycle(spec, pending, entries_ok, snapshot_cache)
        control_book = result.pop("book") if spec.primary else control_book
        result.pop("watchlist", None)
        pilot_out.append(result)

    primary = pilots_mod.primary_pilot()
    book = control_book or sense.load_meme_book()
    funnel_agg = {
        "queued": sum(int(p.get("funnel", {}).get("queued") or 0) for p in pilot_out),
        "watchlist_n": sum(int(p.get("watchlist_n") or 0) for p in pilot_out),
        "skipped": sum(int(p.get("funnel", {}).get("skipped") or 0) for p in pilot_out),
    }

    live_summary = None
    if primary.primary:
        try:
            import crypto_alpha_live as live_mod

            if live_mod.load_config().get("enabled"):
                live_summary = live_mod.sync_live_from_paper()
        except Exception as ex:
            live_summary = {"error": str(ex)}

    sense_blob: Dict[str, Any] = {}
    if sense.SENSE.exists():
        try:
            sense_blob = json.loads(sense.SENSE.read_text())
        except Exception:
            pass
    sense_blob["meme"] = {
        "open_n": len(book.get("open") or []),
        "cash": book.get("cash_usdc"),
        "net_pnl": (book.get("stats") or {}).get("net_pnl_usdc"),
        "trades": (book.get("stats") or {}).get("trades"),
        "events_n": sum(int(p.get("events_n") or 0) for p in pilot_out),
        "pilots_n": len(pilot_out),
    }
    sense_blob["pilots"] = [
        {
            "pilot_id": p.get("pilot_id"),
            "open_n": p.get("open_n"),
            "cash": p.get("cash"),
            "net_pnl": p.get("net_pnl"),
            "trades": p.get("trades"),
        }
        for p in pilot_out
    ]
    sense.write_learning_scoreboard(sense_blob, book, funnel=funnel_agg)
    try:
        import crypto_alpha_memory as cam_mod

        phases = [
            {
                "symbol": p.get("symbol"),
                "phase": p.get("phase"),
                "mult": p.get("mult"),
                "peak": p.get("peak_mult"),
                "m5": (p.get("velocity") or {}).get("m5_pct"),
                "bs": (p.get("velocity") or {}).get("buy_sell_m5"),
                "pilot_id": book.get("pilot_id"),
            }
            for p in (book.get("open") or [])
        ]
        cam_mod.HotStore().put(
            "velocity", "open_phases", {"ts": sense.iso(), "positions": phases}, ttl_s=120
        )
    except Exception:
        pass

    control_result = next((p for p in pilot_out if p.get("pilot_id") == "A"), pilot_out[0])
    return {
        "ts": sense.iso(),
        "entries_enabled": entries_ok,
        "entries_reason": entries_reason,
        "pilots": pilot_out,
        "pilot_scoreboard": pilots_mod.pilot_scoreboard(),
        "open_n": control_result.get("open_n"),
        "funnel": funnel_agg,
        "live": live_summary,
        **{k: control_result.get(k) for k in ("policy_hash", "persistence_marks_required", "watchlist_n", "events_n", "events", "adapt", "follow", "follow_registered") if k in control_result},
    }


if __name__ == "__main__":
    raise SystemExit(main())
