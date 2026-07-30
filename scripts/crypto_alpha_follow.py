#!/usr/bin/env python3
"""Post-exit trade follow — shadow marks after close for A/B/velocity tune data.

Does not reopen positions or affect paper PnL. Every full close gets followed
for trade_follow_hours (default 6h) so we can compare exit vs post-exit path
offline and perfect the cup-scale ladder without chasing hypothetical moons live.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import crypto_alpha_io as caio

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
QUEUE_PATH = ROOT / "paper" / "trade-follow-queue.json"
HISTORY_PATH = ROOT / "paper" / "trade-follow.jsonl"
LOCK = caio.locks_dir(ROOT) / "trade-follow.lock"


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))


def default_queue() -> Dict[str, Any]:
    return {"schema_version": "1.0", "follow_hours": 6.0, "items": []}


def load_queue() -> Dict[str, Any]:
    q = caio.read_json(QUEUE_PATH)
    if not isinstance(q, dict):
        return default_queue()
    q.setdefault("schema_version", "1.0")
    q.setdefault("items", [])
    return q


def save_queue(q: Dict[str, Any]) -> None:
    caio.atomic_write_json(QUEUE_PATH, q)


def follow_hours(rules: Optional[Dict[str, Any]] = None) -> float:
    if rules and rules.get("trade_follow_hours") is not None:
        return float(rules["trade_follow_hours"])
    env = os.environ.get("MT_FOLLOW_HOURS")
    if env:
        return float(env)
    return 6.0


def _exit_mult(entry_px: float, exit_px: Optional[float]) -> float:
    if not entry_px or not exit_px:
        return 1.0
    return float(exit_px) / float(entry_px)


def register_from_close(
    close_event: Dict[str, Any],
    rules: Optional[Dict[str, Any]] = None,
) -> bool:
    """Enqueue a completed trade for post-exit follow (idempotent per paper id)."""
    pid = str(close_event.get("id") or "")
    if not pid or not close_event.get("pair_address"):
        return False

    def _mut() -> bool:
        q = load_queue()
        hours = follow_hours(rules)
        q["follow_hours"] = hours
        existing = {str(it.get("id")) for it in q.get("items") or []}
        if pid in existing:
            return False
        closed_at = str(close_event.get("closed_at") or iso())
        try:
            until = parse_iso(closed_at) + timedelta(hours=hours)
        except Exception:
            until = datetime.now(timezone.utc) + timedelta(hours=hours)
        entry_px = float(close_event.get("entry_px") or 0)
        exit_px = close_event.get("exit_px")
        item = {
            "id": pid,
            "symbol": close_event.get("symbol"),
            "chain": close_event.get("chain"),
            "token": close_event.get("token"),
            "pair_address": close_event.get("pair_address"),
            "entry_px": entry_px,
            "exit_px": exit_px,
            "exit_mult": round(_exit_mult(entry_px, exit_px), 4),
            "peak_mult_at_exit": float(close_event.get("peak_mult") or 1.0),
            "exit_reason": close_event.get("exit_reason"),
            "pnl_usdc": float(close_event.get("pnl_usdc") or 0),
            "size_usdc": float(close_event.get("size_usdc") or 0),
            "closed_at": closed_at,
            "follow_until": until.isoformat(),
            "entry_phase": close_event.get("entry_phase")
            or (close_event.get("entry_velocity") or {}).get("phase"),
            "pattern": close_event.get("entry_pattern") or close_event.get("pattern"),
            "marks_n": 0,
            "post_exit_peak_mult": float(close_event.get("peak_mult") or 1.0),
        }
        q.setdefault("items", []).append(item)
        save_queue(q)
        _append_history(
            {
                "kind": "follow_start",
                "ts": iso(),
                **{k: item[k] for k in item if k != "marks_n"},
            }
        )
        return True

    return caio.with_file_lock(LOCK, _mut, timeout_s=5.0)


def _append_history(row: Dict[str, Any]) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, ensure_ascii=False) + "\n"
    with HISTORY_PATH.open("a") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())


def register_closes_from_events(
    events: List[Dict[str, Any]],
    open_ids: set,
    rules: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Register full closes only (skip scale_out partials still in book.open)."""
    registered: List[str] = []
    for ev in events or []:
        if ev.get("type") != "close":
            continue
        pid = str(ev.get("id") or "")
        if not pid or pid in open_ids:
            continue
        if register_from_close(ev, rules):
            registered.append(pid)
    return registered


def _mark_item(
    item: Dict[str, Any],
    pair_snapshot: Callable[[str, str], Optional[Dict[str, Any]]],
    velocity_from_snap: Callable[[Dict[str, Any]], Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    chain = str(item.get("chain") or "")
    pair = str(item.get("pair_address") or "")
    entry = float(item.get("entry_px") or 0)
    if not chain or not pair or entry <= 0:
        return None
    snap = pair_snapshot(chain, pair)
    if not snap:
        return None
    px = float(snap.get("priceUsd") or 0)
    if px <= 0:
        return None
    mult = px / entry
    vel = velocity_from_snap(snap)
    now = datetime.now(timezone.utc)
    try:
        closed = parse_iso(str(item.get("closed_at")))
        min_since = (now - closed).total_seconds() / 60.0
    except Exception:
        min_since = None
    size = float(item.get("size_usdc") or 0)
    pnl_at_exit = float(item.get("pnl_usdc") or 0)
    hypo = round(size * (mult - 1.0), 4)
    post_peak = max(float(item.get("post_exit_peak_mult") or 1.0), mult)
    hypo_at_peak = round(size * (post_peak - 1.0), 4)
    return {
        "kind": "follow_mark",
        "ts": iso(),
        "id": item.get("id"),
        "symbol": item.get("symbol"),
        "min_since_exit": round(min_since, 2) if min_since is not None else None,
        "mult": round(mult, 4),
        "mark_px": px,
        "phase": vel.get("phase"),
        "velocity": vel,
        "post_exit_peak_mult": round(post_peak, 4),
        "hypo_pnl_usdc": hypo,
        "pnl_at_exit_usdc": pnl_at_exit,
        "missed_vs_exit_usdc": round(max(0.0, hypo - pnl_at_exit), 4),
        "missed_vs_peak_usdc": round(max(0.0, hypo_at_peak - pnl_at_exit), 4),
    }


def mark_follow_queue(
    pair_snapshot: Callable[[str, str], Optional[Dict[str, Any]]],
    velocity_from_snap: Callable[[Dict[str, Any]], Dict[str, Any]],
    rules: Optional[Dict[str, Any]] = None,
    max_calls: Optional[int] = None,
) -> Dict[str, Any]:
    """Snapshot active follow queue; append history; expire completed follows."""
    cap = max_calls
    if cap is None:
        cap = int((rules or {}).get("max_follow_calls_per_mark") or 15)

    summary: Dict[str, Any] = {"marked": 0, "expired": 0, "active": 0, "errors": 0}

    def _run() -> Dict[str, Any]:
        q = load_queue()
        now = datetime.now(timezone.utc)
        kept: List[Dict[str, Any]] = []
        calls = 0
        for item in q.get("items") or []:
            try:
                until = parse_iso(str(item.get("follow_until")))
            except Exception:
                until = now
            if now >= until:
                _finalize_item(item)
                summary["expired"] += 1
                continue
            if calls >= cap:
                kept.append(item)
                continue
            row = _mark_item(item, pair_snapshot, velocity_from_snap)
            if row:
                item["marks_n"] = int(item.get("marks_n") or 0) + 1
                item["post_exit_peak_mult"] = row["post_exit_peak_mult"]
                item["last_mult"] = row["mult"]
                item["last_phase"] = row.get("phase")
                _append_history(row)
                summary["marked"] += 1
                calls += 1
            else:
                summary["errors"] += 1
            kept.append(item)
        q["items"] = kept
        q["follow_hours"] = follow_hours(rules)
        save_queue(q)
        summary["active"] = len(kept)
        summary["ts"] = iso()
        return summary

    return caio.with_file_lock(LOCK, _run, timeout_s=30.0)


def _finalize_item(item: Dict[str, Any]) -> None:
    entry = float(item.get("entry_px") or 0)
    size = float(item.get("size_usdc") or 0)
    pnl_exit = float(item.get("pnl_usdc") or 0)
    peak = float(item.get("post_exit_peak_mult") or item.get("peak_mult_at_exit") or 1.0)
    final_mult = float(item.get("last_mult") or item.get("exit_mult") or 1.0)
    _append_history(
        {
            "kind": "follow_end",
            "ts": iso(),
            "id": item.get("id"),
            "symbol": item.get("symbol"),
            "exit_reason": item.get("exit_reason"),
            "exit_mult": item.get("exit_mult"),
            "peak_mult_at_exit": item.get("peak_mult_at_exit"),
            "post_exit_peak_mult": round(peak, 4),
            "final_mult": round(final_mult, 4),
            "pnl_at_exit_usdc": pnl_exit,
            "hypo_peak_pnl_usdc": round(size * (peak - 1.0), 4) if entry else 0,
            "hypo_final_pnl_usdc": round(size * (final_mult - 1.0), 4) if entry else 0,
            "missed_peak_usdc": round(max(0.0, size * (peak - 1.0) - pnl_exit), 4),
            "marks_n": int(item.get("marks_n") or 0),
            "follow_hours": follow_hours(),
            "pattern": item.get("pattern"),
            "entry_phase": item.get("entry_phase"),
        }
    )
