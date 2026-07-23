#!/usr/bin/env python3
"""Safety helpers: toxicity classification, quote failures, shadow candidates."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional


def classify_toxicity(
    *,
    exit_reason: str,
    pnl_usdc: float,
    entry_phase: Optional[str],
    peak_mult: float,
    prey_veto: bool = False,
) -> str:
    """Deterministic toxicity bucket on full close (paper audit)."""
    if prey_veto:
        return "prey_structure"
    if exit_reason in ("stop_loss", "weak_faucet_exit", "thesis_expired"):
        return "stop_class"
    if exit_reason in ("liq_rug_abort", "unpriceable_rug", "unpriceable_degraded", "thin_liq_abort"):
        return "rug_class"
    if exit_reason in ("drip_exit", "scale_out", "take_profit", "trail_stop", "weak_cup_protect"):
        if pnl_usdc >= 0:
            return "clean_win"
        return "giveback"
    if exit_reason == "time_stop":
        return "time_decay"
    if pnl_usdc >= 0:
        return "clean_win"
    return "other_loss"


def bump_quote_failure_streak(pos: Dict[str, Any], had_snapshot: bool) -> int:
    """Track consecutive mark ticks without a usable pair snapshot."""
    if had_snapshot:
        pos["quote_failure_streak"] = 0
        return 0
    streak = int(pos.get("quote_failure_streak") or 0) + 1
    pos["quote_failure_streak"] = streak
    return streak


def append_path_event(pos: Dict[str, Any], tag: str) -> None:
    """Immutable path tag list (pattern string may still carry +drip for legacy)."""
    events: List[str] = list(pos.get("path_events") or [])
    if tag not in events:
        events.append(tag)
    pos["path_events"] = events


def empty_shadow_store() -> Dict[str, Any]:
    return {"schema_version": "1.0", "items": [], "shadow_only": True}


def upsert_shadow_candidate(
    store: Dict[str, Any],
    *,
    asset_key: str,
    symbol: str,
    chain: str,
    token: str,
    score: float,
    veto: str,
    ts: str,
    ttl_h: float = 6.0,
    limit: int = 20,
) -> None:
    """Bounded shadow set for missed-upside diagnostics (never opens)."""
    now = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    cutoff = now - timedelta(hours=ttl_h)
    items = []
    for it in store.get("items") or []:
        try:
            if datetime.fromisoformat(str(it.get("ts")).replace("Z", "+00:00")) >= cutoff:
                items.append(it)
        except Exception:
            continue
    items = [it for it in items if it.get("asset_key") != asset_key]
    items.append(
        {
            "ts": ts,
            "asset_key": asset_key,
            "symbol": symbol,
            "chain": chain,
            "token": token,
            "score": score,
            "veto": veto,
            "shadow_only": True,
        }
    )
    items.sort(key=lambda x: (-float(x.get("score") or 0), str(x.get("ts"))))
    store["items"] = items[:limit]
