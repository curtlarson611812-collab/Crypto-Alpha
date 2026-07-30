#!/usr/bin/env python3
"""Paper parameter tune loop — thresholds are provisional; prove via replay.

Hardcoded drip/trail/scale/stop values leave edge on the table in some regimes and
cut winners early in others. This script:

  1. Replays mark-history.jsonl under a grid of rule variants
  2. Scores net PnL, win rate, max giveback-from-peak
  3. Writes hot/tune-suggestion.json (+ warm lesson)
  4. NEVER auto-applies to meme-book unless MT_AUTO_TUNE=1 AND sample gate passes

  python3 /data/moneytree-src/scripts/crypto-alpha-tune.py
  MT_AUTO_TUNE=1 python3 ...   # optional soft-apply within bands
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path("/data/state/knowledge/crypto-alpha")
HISTORY = ROOT / "paper/mark-history.jsonl"
BOOK = ROOT / "paper/meme-book.json"
OUT = ROOT / "hot" / "tune-suggestion.json"
REPORT = ROOT / "hot" / "tune-latest.md"
AUTO = os.environ.get("MT_AUTO_TUNE", "0") == "1"
MIN_CLOSED_FOR_APPLY = int(os.environ.get("MT_TUNE_MIN_CLOSED", "15"))


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_history() -> List[Dict[str, Any]]:
    if not HISTORY.exists():
        return []
    rows = []
    for line in HISTORY.read_text().splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows


def group_by_id(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    g: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        pid = r.get("id") or f"{r.get('symbol')}:{r.get('token')}"
        if not pid:
            continue
        g[str(pid)].append(r)
    for k in g:
        g[k].sort(key=lambda x: x.get("ts") or "")
    return g


def would_exit(mark: Dict[str, Any], rules: Dict[str, Any], state: Dict[str, Any]) -> Optional[str]:
    """Mirror live priority: thin(skip in replay) → scale → drip → trail → tp → sl → time."""
    mult = mark.get("mult")
    if mult is None:
        return None
    mult = float(mult)
    peak = float(state.get("peak") or mark.get("peak_mult") or mult)
    if mult > peak:
        peak = mult
    state["peak"] = peak
    vel = mark.get("velocity") or {}
    phase = mark.get("phase") or vel.get("phase")
    m5 = float(vel.get("m5_pct") or 0)
    bs = float(vel.get("buy_sell_m5") or 0)
    age_h = float(mark.get("age_h") or 0)

    # scale-out tracked but doesn't end position in this simplified replay
    scale_mult = float(rules.get("scale_out_mult", 1.5))
    if not state.get("scaled") and mult >= scale_mult:
        state["scaled"] = True
        # continue — partial bank; still may drip/trail later

    drip_min = float(rules.get("drip_exit_min_mult", 1.08))
    drip_m5 = float(rules.get("drip_exit_m5_pct_max", 0.0))
    drip_bs = float(rules.get("drip_exit_buy_sell_max", 0.95))
    cup = peak >= drip_min or state.get("scaled")
    faucet_off = phase == "DRIP" or (m5 <= drip_m5 and bs <= drip_bs)
    if cup and mult >= 1.0 and faucet_off:
        return "drip_exit"

    trail_on = float(rules.get("trail_activate_mult", 1.5))
    trail_give = float(rules.get("trail_giveback_pct", 25.0))
    if peak >= trail_on:
        drop = (peak - mult) / peak * 100.0 if peak else 0
        if drop >= trail_give:
            return "trail_stop"

    tp = float(rules.get("take_profit_mult", 2.5))
    sl = float(rules.get("stop_loss_pct", -30.0))
    if mult >= tp:
        return "take_profit"
    if (mult - 1) * 100 <= sl:
        return "stop_loss"
    if age_h >= float(rules.get("time_stop_h", 6)):
        return "time_stop"
    return None


def replay_position(marks: List[Dict[str, Any]], rules: Dict[str, Any]) -> Dict[str, Any]:
    """Return simulated exit pnl using first size seen."""
    if not marks:
        return {"pnl": 0.0, "reason": "empty", "marks_n": 0}
    size = float(marks[0].get("size_usdc") or 50)
    state: Dict[str, Any] = {"peak": float(marks[0].get("peak_mult") or marks[0].get("mult") or 1), "scaled": False}
    last = marks[0]
    for m in marks:
        last = m
        if m.get("status") == "closed" and m.get("exit_reason") and m.get("pnl_usdc") is not None:
            # Actual close recorded — still evaluate when rules would have exited earlier
            pass
        reason = would_exit(m, rules, state)
        if reason:
            mult = float(m.get("mult") or 1)
            # If scaled, approximate half at scale + half at exit (rough)
            if state.get("scaled") and reason != "scale_out":
                sm = float(rules.get("scale_out_mult", 1.5))
                frac = float(rules.get("scale_out_frac", 0.5))
                pnl = size * frac * (sm - 1) + size * (1 - frac) * (mult - 1)
            else:
                pnl = size * (mult - 1)
            return {
                "pnl": round(pnl, 4),
                "reason": reason,
                "exit_mult": mult,
                "peak": state["peak"],
                "marks_n": len(marks),
                "symbol": m.get("symbol"),
            }
    # Never triggered — use last mark mark-to-market (unrealized as forced flat)
    mult = float(last.get("mult") or 1)
    return {
        "pnl": round(size * (mult - 1), 4),
        "reason": "force_flat_last",
        "exit_mult": mult,
        "peak": state["peak"],
        "marks_n": len(marks),
        "symbol": last.get("symbol"),
    }


def baseline_actual(marks: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for m in reversed(marks):
        if m.get("status") == "closed" and m.get("pnl_usdc") is not None:
            return {
                "pnl": float(m["pnl_usdc"]),
                "reason": m.get("exit_reason"),
                "symbol": m.get("symbol"),
            }
    return None


def grid() -> List[Dict[str, Any]]:
    """Small grid around current defaults — expand as history grows."""
    drip_mins = [1.05, 1.08, 1.12, 1.20]
    trail_ons = [1.3, 1.5, 1.8]
    trail_gives = [15.0, 25.0, 35.0]
    scale_mults = [1.3, 1.5, 1.8]
    stops = [-25.0, -30.0, -40.0]
    # Cap combinations
    out = []
    for dm, to, tg, sm, sl in itertools.product(drip_mins, trail_ons, trail_gives, scale_mults, stops):
        out.append(
            {
                "drip_exit_min_mult": dm,
                "trail_activate_mult": to,
                "trail_giveback_pct": tg,
                "scale_out_mult": sm,
                "scale_out_frac": 0.5,
                "stop_loss_pct": sl,
                "take_profit_mult": 2.5,
                "time_stop_h": 6,
                "drip_exit_m5_pct_max": 0.0,
                "drip_exit_buy_sell_max": 0.95,
            }
        )
    return out


def score_rules(groups: Dict[str, List[Dict[str, Any]]], rules: Dict[str, Any]) -> Dict[str, Any]:
    pnls = []
    reasons = defaultdict(int)
    for _pid, marks in groups.items():
        # Prefer positions with ≥3 marks (enough path)
        if len(marks) < 2:
            continue
        r = replay_position(marks, rules)
        pnls.append(r["pnl"])
        reasons[r["reason"]] += 1
    if not pnls:
        return {"net": 0.0, "n": 0, "win_rate": 0.0, "avg": 0.0, "reasons": {}}
    wins = sum(1 for p in pnls if p >= 0)
    return {
        "net": round(sum(pnls), 4),
        "n": len(pnls),
        "win_rate": round(wins / len(pnls), 3),
        "avg": round(sum(pnls) / len(pnls), 4),
        "reasons": dict(reasons),
    }


def current_rules() -> Dict[str, Any]:
    if BOOK.exists():
        return json.loads(BOOK.read_text()).get("rules") or {}
    return {}


def within_bands(cur: Dict[str, Any], sug: Dict[str, Any]) -> bool:
    """Soft-apply only if suggestion stays near current (no wild jumps)."""
    bands = {
        "drip_exit_min_mult": 0.15,
        "trail_activate_mult": 0.4,
        "trail_giveback_pct": 15.0,
        "scale_out_mult": 0.4,
        "stop_loss_pct": 15.0,
    }
    for k, max_delta in bands.items():
        if k not in sug or k not in cur:
            continue
        if abs(float(sug[k]) - float(cur[k])) > max_delta + 1e-9:
            return False
    return True


def main() -> int:
    rows = load_history()
    groups = group_by_id(rows)
    cur = current_rules()
    baseline = score_rules(groups, cur) if cur else {"net": 0, "n": 0}

    # Actual closed PnL from book (truth)
    actual_net = None
    closed_n = 0
    if BOOK.exists():
        book = json.loads(BOOK.read_text())
        closed = book.get("closed") or []
        closed_n = len(closed)
        actual_net = round(sum(float(c.get("pnl_usdc") or 0) for c in closed), 4)

    best = None
    best_score = None
    tested = 0
    for rules in grid():
        # merge non-tuned keys from current
        merged = deepcopy(cur)
        merged.update(rules)
        sc = score_rules(groups, merged)
        tested += 1
        if sc["n"] < 1:
            continue
        # Rank: net PnL primary, then win_rate
        key = (sc["net"], sc["win_rate"], -abs(sc["avg"]))
        if best_score is None or key > best_score:
            best_score = key
            best = {"rules": merged, "score": sc}

    suggestion = {
        "ts": iso(),
        "provisional": True,
        "auto_apply": False,
        "history_rows": len(rows),
        "positions_replayed": baseline.get("n"),
        "closed_trades_book": closed_n,
        "actual_book_net_pnl": actual_net,
        "baseline_replay": baseline,
        "best": best,
        "tested_variants": tested,
        "gate": {
            "min_closed_for_apply": MIN_CLOSED_FOR_APPLY,
            "closed_ok": closed_n >= MIN_CLOSED_FOR_APPLY,
            "history_ok": len(rows) >= 50,
            "auto_tune_env": AUTO,
        },
        "note": (
            "Thresholds stay provisional. Loop-test until perfected. "
            "Auto-apply only with MT_AUTO_TUNE=1 + sample gate + within_bands."
        ),
    }

    applied = False
    if (
        AUTO
        and best
        and closed_n >= MIN_CLOSED_FOR_APPLY
        and len(rows) >= 50
        and best["score"]["net"] > baseline.get("net", 0)
        and within_bands(cur, best["rules"])
    ):
        book = json.loads(BOOK.read_text())
        # Only overwrite tunable keys
        for k in (
            "drip_exit_min_mult",
            "trail_activate_mult",
            "trail_giveback_pct",
            "scale_out_mult",
            "stop_loss_pct",
        ):
            if k in best["rules"]:
                book.setdefault("rules", {})[k] = best["rules"][k]
        book["rules"]["last_tuned_at"] = iso()
        book["rules"]["last_tune_net"] = best["score"]["net"]
        book["rules"]["provisional"] = True
        BOOK.write_text(json.dumps(book, indent=2) + "\n")
        suggestion["auto_apply"] = True
        applied = True

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(suggestion, indent=2) + "\n")

    lines = [
        f"# Tune suggestion — {suggestion['ts']}",
        "",
        f"- History rows: {len(rows)} | replayed positions: {baseline.get('n')} | book closes: {closed_n}",
        f"- Actual book net PnL: {actual_net}",
        f"- Baseline replay net: {baseline.get('net')} wr={baseline.get('win_rate')}",
        f"- Variants tested: {tested}",
        f"- Auto-applied: {applied} (MT_AUTO_TUNE={AUTO})",
        "",
        "## Best candidate (provisional — do not treat as live gospel)",
    ]
    if best:
        lines.append(f"- Replay net={best['score']['net']} wr={best['score']['win_rate']} n={best['score']['n']}")
        lines.append(f"- Reasons: {best['score']['reasons']}")
        for k in (
            "drip_exit_min_mult",
            "trail_activate_mult",
            "trail_giveback_pct",
            "scale_out_mult",
            "stop_loss_pct",
        ):
            lines.append(f"- `{k}`: current={cur.get(k)} → suggested={best['rules'].get(k)}")
    else:
        lines.append("- Insufficient mark history — keep logging via crypto-alpha-mark.py")
    lines += [
        "",
        "## Policy",
        "- Live path: trade current rules → on close `crypto_alpha_adapt` nudges for next trade.",
        "- This grid is offline validation; auto-apply still gated (MT_AUTO_TUNE + sample).",
        "- Paper only; leave drips, don't overfit one regime.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n")

    # Warm lesson + redis
    try:
        sys.path.insert(0, "/data/moneytree-src/scripts")
        from crypto_alpha_memory import HotStore, WarmStore

        HotStore().put("tune", "suggestion", suggestion, ttl_s=7200)
        WarmStore().add_lesson(
            kind="tune",
            summary=(
                f"tune tested={tested} baseline_net={baseline.get('net')} "
                f"best_net={(best or {}).get('score', {}).get('net')} applied={applied}"
            ),
            pattern="param_tune",
            payload={"closed_n": closed_n, "applied": applied},
        )
    except Exception:
        pass

    print(json.dumps(suggestion, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
