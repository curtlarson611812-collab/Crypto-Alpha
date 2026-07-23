#!/usr/bin/env python3
"""Fast mark loop — sole writer for meme paper book (exits + entries).

Runs every minute. Must run even when book.open is empty (Cycle-2 watchlist/K3).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod
import crypto_alpha_state as cast

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
PENDING_BOOSTS = ROOT / "hot" / "pending-boosts.json"
BOOK_PATH = ROOT / "paper" / "meme-book.json"
WATCHLIST_PATH = ROOT / "paper" / "watchlist.json"
ENGINE_PATH = ROOT / "paper" / "engine-state.json"
JOURNAL_PATH = ROOT / "paper" / "entry-journal.json"
CANDIDATE_STREAM = ROOT / "paper" / "candidate-decisions.jsonl"
MARK_LOCK = caio.locks_dir(ROOT) / "mark-process.lock"
BOOK_LOCK = caio.locks_dir(ROOT) / "state-commit.lock"
STREAM_LOCK = caio.locks_dir(ROOT) / "candidate-stream.lock"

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


def _load_state() -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    book = sense.load_meme_book()
    wl = caio.read_json(WATCHLIST_PATH, cast.empty_watchlist())
    eng = caio.read_json(ENGINE_PATH, cast.empty_engine_state())
    journal = caio.read_json(JOURNAL_PATH, cast.empty_entry_journal())
    if not isinstance(wl, dict):
        wl = cast.empty_watchlist()
    if not isinstance(eng, dict):
        eng = cast.empty_engine_state()
    if not isinstance(journal, dict):
        journal = cast.empty_entry_journal()
    return book, wl, eng, journal


def _ingest_candidate_stream(
    engine: Dict[str, Any],
    watchlist: Dict[str, Any],
    policy: rules_mod.ActivePolicy,
) -> List[Dict[str, Any]]:
    """Read new candidate-decisions.jsonl rows into watchlist."""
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


def _fetch_watchlist_snapshots(
    watchlist: Dict[str, Any], rules: Dict[str, Any], max_calls: int
) -> List[cast.MarketSnapshot]:
    snaps: List[cast.MarketSnapshot] = []
    n = 0
    for item in watchlist.get("items") or []:
        if n >= max_calls:
            break
        chain = item.get("chain")
        pair = item.get("pair_address")
        if not chain or not pair:
            continue
        try:
            snap = sense.pair_snapshot(chain, pair)
            vel = sense.velocity_from_snap(snap) if snap else {}
            px = float(snap.get("priceUsd") or 0) if snap else None
            liq = float((snap.get("liquidity") or {}).get("usd") or 0) if snap else None
            snaps.append(
                cast.MarketSnapshot(
                    chain=str(chain),
                    pair_address=str(pair),
                    observed_at=sense.iso(),
                    price_usd=px,
                    liq_usd=liq,
                    velocity=vel or {},
                    degraded=False,
                )
            )
        except Exception:
            snaps.append(
                cast.MarketSnapshot(
                    chain=str(chain),
                    pair_address=str(pair),
                    observed_at=sense.iso(),
                    price_usd=None,
                    liq_usd=None,
                    velocity={},
                    degraded=True,
                )
            )
        n += 1
    return snaps


def _commit_state(
    book: Dict[str, Any],
    watchlist: Dict[str, Any],
    engine: Dict[str, Any],
    journal: Dict[str, Any],
) -> None:
    def _write() -> None:
        caio.atomic_write_json(BOOK_PATH, book)
        caio.atomic_write_json(WATCHLIST_PATH, watchlist)
        caio.atomic_write_json(ENGINE_PATH, engine)
        caio.atomic_write_json(JOURNAL_PATH, journal)

    caio.with_file_lock(BOOK_LOCK, _write, timeout_s=5.0)


def main() -> int:
    try:
        out = caio.with_file_lock(MARK_LOCK, _run_mark_cycle, timeout_s=120.0)
        print(json.dumps(out, indent=2))
        return 0
    except TimeoutError:
        print(json.dumps({"ts": sense.iso(), "skipped": True, "reason": "already_running"}))
        return 0


def _run_mark_cycle() -> Dict[str, Any]:
    policy = rules_mod.load_active_policy()
    rules = policy.rules
    book, watchlist, engine, journal = _load_state()
    pending = load_pending_boosts()
    stream_logs = _ingest_candidate_stream(engine, watchlist, policy)
    cast.reconcile_entry_commits(book, watchlist, journal)

    events: List[Dict[str, Any]] = []
    if book.get("open"):
        events = list(sense.mark_open_positions(book))

    persist = int(rules.get("persistence_marks_required") or 1)
    entries_ok, entries_reason = rules_mod.entries_enabled()
    max_calls = int(rules.get("max_pair_calls_per_mark") or 30)

    if entries_ok and persist <= 1 and pending:
        events += sense.maybe_open_from_boosts(book, pending, mark_events=events)
    elif entries_ok and persist > 1 and pending:
        # Enrich watchlist from scored candidates without immediate open.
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

    snapshots = _fetch_watchlist_snapshots(watchlist, rules, max_calls)
    wl_logs = cast.apply_market_snapshots(book, watchlist, snapshots, rules)
    policy_meta = {"policy_hash": policy.policy_hash, "policy_id": policy.policy_id}
    if entries_ok:
        max_new = int(rules.get("max_new_per_cycle") or 1)
        events += cast.process_watchlist_opens(
            book, watchlist, snapshots, rules, policy_meta, max_new=max_new
        )

    adapt_summary = None
    try:
        import crypto_alpha_adapt as adapt

        adapt_summary = adapt.adapt_after_closes(book, events)
    except Exception as ex:
        adapt_summary = {"error": str(ex)}

    _commit_state(book, watchlist, engine, journal)
    sense.append_mark_history(book, events)

    sense_blob: Dict[str, Any] = {}
    if sense.SENSE.exists():
        try:
            sense_blob = json.loads(sense.SENSE.read_text())
        except Exception:
            pass
    funnel = {
        "queued": len(stream_logs),
        "watchlist_n": len(watchlist.get("items") or []),
        "skipped": sum(1 for x in stream_logs if x.get("decision") == "SKIP"),
    }
    sense_blob["meme"] = {
        "open_n": len(book.get("open") or []),
        "cash": book.get("cash_usdc"),
        "net_pnl": (book.get("stats") or {}).get("net_pnl_usdc"),
        "trades": (book.get("stats") or {}).get("trades"),
        "events_n": len(events),
    }
    sense.write_learning_scoreboard(sense_blob, book, funnel=funnel)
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
            }
            for p in (book.get("open") or [])
        ]
        cam_mod.HotStore().put(
            "velocity", "open_phases", {"ts": sense.iso(), "positions": phases}, ttl_s=120
        )
    except Exception:
        pass
    return {
        "ts": sense.iso(),
        "policy_hash": policy.policy_hash[:12],
        "entries_enabled": entries_ok,
        "entries_reason": entries_reason,
        "persistence_marks_required": persist,
        "watchlist_n": len(watchlist.get("items") or []),
        "events_n": len(events),
        "events": [
            {
                "type": e.get("type"),
                "symbol": e.get("symbol"),
                "reason": e.get("exit_reason"),
                "pnl": e.get("pnl_usdc"),
            }
            for e in events
        ],
        "adapt": adapt_summary,
        "open_n": len(book.get("open") or []),
        "funnel": funnel,
    }


if __name__ == "__main__":
    raise SystemExit(main())
