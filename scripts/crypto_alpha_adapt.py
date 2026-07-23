#!/usr/bin/env python3
"""Online paper adapt — trade with current rules, evaluate closes, nudge for next trade.

Policy (owner):
  - Execute with current logic (no look-ahead).
  - On each full close, grade the trade and adjust rules slightly for the *next* entry/exit.
  - After enough loops, rolling outcomes should trend positive.
  - Hard clamps prevent wild jumps / overfitting one faucet.
  - Paper only; other crypto opportunities stay independent.

  Called from crypto-alpha-mark.py / crypto-alpha-sense.py after closes.
"""
from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path("/data/state/knowledge/crypto-alpha")
ADAPT_LOG = ROOT / "paper/adapt-log.jsonl"
ADAPT_HOT = ROOT / "hot/adapt-latest.json"

# Soft step sizes (one close → one small step)
STEPS = {
    "drip_exit_min_mult": 0.01,
    "trail_activate_mult": 0.05,
    "trail_giveback_pct": 2.0,
    "scale_out_mult": 0.05,
    "stop_loss_pct": 2.0,
    "time_stop_h": 0.25,
    "min_entry_score": 0.1,
    "min_liq_usd": 250.0,
}

# Absolute clamps — stay in sane paper bands
CLAMPS = {
    "drip_exit_min_mult": (1.03, 1.30),
    "trail_activate_mult": (1.20, 2.20),
    "trail_giveback_pct": (10.0, 40.0),
    "scale_out_mult": (1.20, 2.00),
    "stop_loss_pct": (-45.0, -20.0),
    "time_stop_h": (2.0, 12.0),
    "min_entry_score": (3.5, 7.0),
    "min_liq_usd": (3000.0, 15000.0),
}

# Partial closes don't count as full trade grades
SKIP_REASONS = frozenset({"scale_out"})


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp(key: str, val: float) -> float:
    lo, hi = CLAMPS[key]
    return max(lo, min(hi, val))


def _nudge(rules: Dict[str, Any], key: str, direction: int, note: str, changes: List[Dict[str, Any]]) -> None:
    """direction: +1 raise param, -1 lower. Records delta if value moves."""
    if key not in STEPS or key not in CLAMPS:
        return
    before = float(rules.get(key) if rules.get(key) is not None else _mid(key))
    after = _clamp(key, before + direction * STEPS[key])
    if abs(after - before) < 1e-12:
        return
    rules[key] = round(after, 4) if key != "min_liq_usd" else round(after, 1)
    changes.append({"key": key, "from": before, "to": rules[key], "why": note})


def _mid(key: str) -> float:
    lo, hi = CLAMPS[key]
    return (lo + hi) / 2.0


def grade_close(closed: Dict[str, Any]) -> Tuple[str, List[Tuple[str, int, str]]]:
    """Return (grade_tag, list of (param, direction, why)).

    Grades what went wrong/right so next trade's logic is slightly better.
    """
    reason = str(closed.get("exit_reason") or "")
    pnl = float(closed.get("pnl_usdc") or 0)
    mult = float(closed.get("mult") or 0)
    if mult <= 0 and closed.get("exit_px") and closed.get("entry_px"):
        try:
            mult = float(closed["exit_px"]) / float(closed["entry_px"])
        except Exception:
            mult = 1.0
    peak = float(closed.get("peak_mult") or mult or 1.0)
    giveback = (peak - mult) / peak * 100.0 if peak > 0 else 0.0
    nudges: List[Tuple[str, int, str]] = []

    if reason in SKIP_REASONS:
        return ("skip_partial", nudges)

    if reason == "thin_liq_abort":
        nudges.append(("min_liq_usd", +1, "thin_liq — demand more depth next entry"))
        nudges.append(("min_entry_score", +1, "thin_liq — raise entry bar"))
        return ("thin_liq", nudges)

    if reason == "stop_loss":
        if peak >= 1.20:
            # Had a runner, gave it all back → exit faucet-death sooner / trail tighter
            nudges.append(("trail_giveback_pct", -1, "stop after peak — trail tighter"))
            nudges.append(("drip_exit_min_mult", -1, "stop after peak — drip sooner once green"))
            return ("gave_back_winner", nudges)
        if peak < 1.05:
            # Never ran — entry quality / size of stop
            nudges.append(("min_entry_score", +1, "never ran — pickier entries"))
            nudges.append(("stop_loss_pct", +1, "never ran — cut dead sooner (less negative stop)"))
            return ("never_ran", nudges)
        nudges.append(("stop_loss_pct", +1, "stop_loss — slightly tighter stop"))
        return ("stop_loss", nudges)

    if reason == "drip_exit":
        if pnl >= 0 and peak >= mult * 1.15 and giveback >= 12:
            # Locked green but left a chunk vs peak → hold drip a bit longer / looser trail
            nudges.append(("drip_exit_min_mult", +1, "drip left peak on table — wait for fuller cup"))
            nudges.append(("trail_giveback_pct", +1, "drip left peak — allow slightly more giveback"))
            return ("left_value", nudges)
        if pnl >= 0:
            # Clean leave-the-drips — mild reinforce (slightly earlier drip ok)
            nudges.append(("drip_exit_min_mult", -1, "clean drip win — reinforce leave-drips"))
            return ("drip_win", nudges)
        nudges.append(("drip_exit_min_mult", +1, "drip while red-ish — need fuller cup first"))
        return ("drip_weak", nudges)

    if reason == "trail_stop":
        if pnl >= 0 and giveback >= 20:
            nudges.append(("trail_giveback_pct", -1, "trail win but fat giveback — tighten"))
            return ("trail_loose", nudges)
        if pnl < 0:
            nudges.append(("trail_activate_mult", -1, "trail red — activate trail earlier"))
            nudges.append(("trail_giveback_pct", -1, "trail red — less giveback"))
            return ("trail_loss", nudges)
        return ("trail_ok", nudges)

    if reason == "time_stop":
        if pnl < 0:
            nudges.append(("time_stop_h", -1, "time_stop loss — don't babysit dead tape"))
            nudges.append(("min_entry_score", +1, "time_stop loss — pickier entries"))
            return ("time_decay", nudges)
        return ("time_ok", nudges)

    if reason == "take_profit":
        # Hit TP — slight stretch so we don't bank too early next time if peaking hard
        if peak >= float(closed.get("take_profit_hint") or 2.5) * 1.1:
            nudges.append(("take_profit_mult", 0, "tp hit — no take_profit clamp in STEPS yet"))
        return ("tp_hit", nudges)

    if pnl < 0:
        nudges.append(("min_entry_score", +1, f"{reason} loss — raise entry bar"))
        return ("loss_generic", nudges)

    return ("ok", nudges)


def adapt_after_closes(book: Dict[str, Any], events: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluate full closes in this cycle; nudge book['rules'] for subsequent trades.

    Returns a summary dict (also written to hot + jsonl).
    """
    rules = book.setdefault("rules", {})
    adapt_mode = str(rules.get("adapt_mode") or "")
    if not adapt_mode:
        try:
            from crypto_alpha_rules import load_active_policy

            adapt_mode = load_active_policy().rules.get("adapt_mode", "on")
        except Exception:
            adapt_mode = "on" if rules.get("online_adapt", True) is not False else "off"
    if adapt_mode == "off" or rules.get("online_adapt") is False:
        return {"ts": iso(), "skipped": True, "reason": "adapt_mode_off"}

    closes = [
        e
        for e in events
        if e.get("type") == "close" and e.get("exit_reason") not in SKIP_REASONS
    ]
    if not closes:
        return {"ts": iso(), "skipped": True, "reason": "no_full_closes"}

    before = {k: rules.get(k) for k in CLAMPS}
    applied: List[Dict[str, Any]] = []
    would_have: List[Dict[str, Any]] = []

    for c in closes:
        grade, nudges = grade_close(c)
        changes: List[Dict[str, Any]] = []
        rules_shadow = deepcopy(rules)
        for key, direction, why in nudges:
            if direction == 0:
                continue
            if adapt_mode == "log_only":
                _nudge(rules_shadow, key, direction, why, changes)
            else:
                _nudge(rules, key, direction, why, changes)
        row = {
            "ts": iso(),
            "id": c.get("id"),
            "symbol": c.get("symbol"),
            "exit_reason": c.get("exit_reason"),
            "pnl_usdc": c.get("pnl_usdc"),
            "mult": c.get("mult"),
            "peak_mult": c.get("peak_mult"),
            "grade": grade,
            "changes": changes,
            "applied": adapt_mode != "log_only",
        }
        applied.append(row)
        if adapt_mode == "log_only":
            would_have.append({"id": c.get("id"), "grade": grade, "would_have_nudged": changes})
            row["would_have_nudged"] = changes
        _append_log(row)

    if adapt_mode == "log_only":
        closed = [x for x in (book.get("closed") or []) if x.get("exit_reason") not in SKIP_REASONS]
        tail = closed[-20:]
        roll_pnl = round(sum(float(x.get("pnl_usdc") or 0) for x in tail), 4)
        wins = sum(1 for x in tail if float(x.get("pnl_usdc") or 0) >= 0)
        roll_wr = round(wins / len(tail), 3) if tail else 0.0
        summary = {
            "ts": iso(),
            "skipped": False,
            "adapt_mode": "log_only",
            "closes_graded": len(closes),
            "rolling_20_pnl": roll_pnl,
            "rolling_20_wr": roll_wr,
            "would_have": would_have,
        }
        ADAPT_HOT.parent.mkdir(parents=True, exist_ok=True)
        ADAPT_HOT.write_text(json.dumps(summary, indent=2) + "\n")
        return summary

    rules["provisional"] = True
    rules["online_adapt"] = True
    rules["last_adapted_at"] = iso()
    rules["adapt_loops"] = int(rules.get("adapt_loops") or 0) + len(closes)
    after = {k: rules.get(k) for k in CLAMPS}

    # Rolling paper health (last 20 full closes)
    closed = [x for x in (book.get("closed") or []) if x.get("exit_reason") not in SKIP_REASONS]
    tail = closed[-20:]
    roll_pnl = round(sum(float(x.get("pnl_usdc") or 0) for x in tail), 4)
    wins = sum(1 for x in tail if float(x.get("pnl_usdc") or 0) >= 0)
    roll_wr = round(wins / len(tail), 3) if tail else 0.0
    rules["rolling_20_pnl"] = roll_pnl
    rules["rolling_20_wr"] = roll_wr

    summary = {
        "ts": iso(),
        "closes_graded": len(closes),
        "adapt_loops": rules["adapt_loops"],
        "rolling_20_pnl": roll_pnl,
        "rolling_20_wr": roll_wr,
        "rules_before": before,
        "rules_after": after,
        "events": applied,
        "note": "Next open/mark uses nudged rules. Paper only — converge over loops.",
    }
    ADAPT_HOT.parent.mkdir(parents=True, exist_ok=True)
    ADAPT_HOT.write_text(json.dumps(summary, indent=2) + "\n")

    try:
        import sys

        sys.path.insert(0, "/data/moneytree-src/scripts")
        from crypto_alpha_memory import HotStore, WarmStore

        HotStore().put("adapt", "latest", summary, ttl_s=3600)
        WarmStore().add_lesson(
            kind="adapt",
            summary=(
                f"adapt n={len(closes)} loops={rules['adapt_loops']} "
                f"roll20_pnl={roll_pnl} wr={roll_wr}"
            ),
            pattern="online_adapt",
            payload={"grades": [e.get("grade") for e in applied]},
        )
    except Exception:
        pass

    return summary


def _append_log(row: Dict[str, Any]) -> None:
    ADAPT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with ADAPT_LOG.open("a") as f:
        f.write(json.dumps(row) + "\n")


def freeze_rules(book: Dict[str, Any]) -> None:
    """Optional: stop online nudges (grid tune can still suggest)."""
    book.setdefault("rules", {})["online_adapt"] = False
