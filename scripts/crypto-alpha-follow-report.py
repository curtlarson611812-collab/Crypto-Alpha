#!/usr/bin/env python3
"""Summarize post-exit follow tape for A/B/velocity tune review."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__import__("os").environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
HISTORY = ROOT / "paper" / "trade-follow.jsonl"
QUEUE = ROOT / "paper" / "trade-follow-queue.json"
BOOK = ROOT / "paper" / "meme-book.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crypto_alpha_follow as follow_mod  # noqa: E402


def load_rows() -> List[Dict[str, Any]]:
    if not HISTORY.is_file():
        return []
    out = []
    for line in HISTORY.read_text(errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ends = [r for r in rows if r.get("kind") == "follow_end"]
    active_q = 0
    if QUEUE.is_file():
        try:
            active_q = len(json.loads(QUEUE.read_text()).get("items") or [])
        except Exception:
            pass
    by_sym: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in ends:
        by_sym[str(r.get("symbol") or "?")].append(r)
    total_exit = sum(float(r.get("pnl_at_exit_usdc") or 0) for r in ends)
    total_peak_hypo = sum(float(r.get("hypo_peak_pnl_usdc") or 0) for r in ends)
    return {
        "follow_end_n": len(ends),
        "active_queue_n": active_q,
        "total_pnl_at_exit": round(total_exit, 4),
        "total_hypo_peak_pnl": round(total_peak_hypo, 4),
        "total_missed_peak": round(total_peak_hypo - total_exit, 4),
        "by_symbol": {
            sym: {
                "n": len(rs),
                "exit_pnl": round(sum(float(x.get("pnl_at_exit_usdc") or 0) for x in rs), 4),
                "missed_peak": round(
                    sum(float(x.get("missed_peak_usdc") or 0) for x in rs), 4
                ),
                "max_post_exit_peak": max(
                    (float(x.get("post_exit_peak_mult") or 1) for x in rs), default=1.0
                ),
            }
            for sym, rs in sorted(by_sym.items())
        },
        "recent_ends": ends[-10:],
    }


def backfill_from_book(limit: int = 20) -> List[str]:
    """Register recent closed trades still inside follow window (one-time / catch-up)."""
    if not BOOK.is_file():
        return []
    book = json.loads(BOOK.read_text())
    rules = book.get("rules") or {}
    hours = follow_mod.follow_hours(rules)
    registered: List[str] = []
    closed = list(book.get("closed") or [])
    # Dedupe by id — keep last close row per id (scale partials may appear twice).
    by_id: Dict[str, Dict[str, Any]] = {}
    for row in closed:
        pid = str(row.get("id") or "")
        if pid:
            by_id[pid] = row
    for row in reversed(list(by_id.values())):
        if len(registered) >= limit:
            break
        ev = {"type": "close", **row}
        if follow_mod.register_from_close(ev, rules):
            registered.append(str(row.get("symbol")))
    return registered


def main() -> int:
    ap = argparse.ArgumentParser(description="Post-exit follow summary")
    ap.add_argument("--json", action="store_true", help="Print JSON only")
    ap.add_argument(
        "--backfill",
        type=int,
        metavar="N",
        help="Register up to N recent closed trades into follow queue",
    )
    args = ap.parse_args()
    if args.backfill is not None:
        reg = backfill_from_book(args.backfill)
        print(json.dumps({"backfilled": reg, "n": len(reg)}, indent=2))
        if not args.json:
            print(f"Registered {len(reg)} trade(s) for follow")
        return 0
    rows = load_rows()
    rep = summarize(rows)
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0
    print(json.dumps(rep, indent=2))
    print("\n--- Recent follow_end (exit vs post-exit peak) ---")
    for r in rep.get("recent_ends") or []:
        print(
            f"  {r.get('symbol'):10} exit={r.get('exit_mult')} peak_post={r.get('post_exit_peak_mult')} "
            f"pnl=${r.get('pnl_at_exit_usdc'):+.2f} missed_peak=${r.get('missed_peak_usdc'):+.2f} "
            f"({r.get('exit_reason')})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
