#!/usr/bin/env python3
"""Arb paper credibility: pending signals and T+1/5/10 markouts (observation only)."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def deterministic_signal_id(opp: Dict[str, Any]) -> str:
    raw = json.dumps(
        {
            "pair": opp.get("pair"),
            "buy": opp.get("buy_venue"),
            "sell": opp.get("sell_venue"),
            "net_bps": opp.get("net_bps"),
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def default_credibility_cfg() -> Dict[str, Any]:
    return {
        "mode": "markout_observation",
        "persistence_polls_s": [1, 5, 10],
        "max_signals_per_cycle": 3,
        "max_poll_runtime_s": 15,
        "max_snapshot_skew_ms": 2000,
        "min_persist_net_bps": 0.0,
        "proven_gate_is_fund_trigger": False,
    }


def record_pending_signals(
    state: Dict[str, Any],
    opps: List[Dict[str, Any]],
    cfg: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Append observation signals instead of guaranteed paper fills."""
    cred = {**default_credibility_cfg(), **(cfg.get("credibility") or {})}
    if cred.get("mode") != "markout_observation":
        return []
    cap = int(cred.get("max_signals_per_cycle") or 3)
    pending = list(state.get("pending_signals") or [])
    seen = {p.get("signal_id") for p in pending}
    added: List[Dict[str, Any]] = []
    for opp in opps:
        if len(added) >= cap:
            break
        if float(opp.get("net_bps") or 0) <= float(cred.get("min_persist_net_bps") or 0):
            continue
        sid = deterministic_signal_id(opp)
        if sid in seen:
            continue
        row = {
            "signal_id": sid,
            "ts": iso(),
            "mono_ns": time.monotonic_ns(),
            "opp": opp,
            "polls_done": 0,
            "quote_kind": "spot_last",
            "net_bps_t0": float(opp.get("net_bps") or 0),
        }
        pending.append(row)
        added.append(row)
        seen.add(sid)
    state["pending_signals"] = pending[-50:]
    return added


def _net_from_prices(
    opp: Dict[str, Any],
    prices: Dict[str, Dict[str, Optional[float]]],
    fee_bps: float,
    slip_bps: float,
) -> Optional[float]:
    pair = opp.get("pair")
    buy_v = opp.get("buy_venue")
    sell_v = opp.get("sell_venue")
    if not pair or not buy_v or not sell_v:
        return None
    venues = prices.get(pair) or {}
    buy_px = venues.get(buy_v)
    sell_px = venues.get(sell_v)
    if not buy_px or not sell_px or buy_px <= 0:
        return None
    gross_bps = (sell_px / buy_px - 1.0) * 10000.0
    return gross_bps - 2 * fee_bps - 2 * slip_bps


def process_pending_markouts(
    state: Dict[str, Any],
    cfg: Dict[str, Any],
    prices_fn: Callable[[], Dict[str, Dict[str, Optional[float]]]],
    *,
    fee_bps: float,
    slip_bps: float,
) -> List[Dict[str, Any]]:
    """Poll pending signals at configured offsets; emit ledger rows."""
    cred = {**default_credibility_cfg(), **(cfg.get("credibility") or {})}
    if cred.get("mode") != "markout_observation":
        return []
    polls = list(cred.get("persistence_polls_s") or [1, 5, 10])
    deadline = time.monotonic() + float(cred.get("max_poll_runtime_s") or 15)
    pending = list(state.get("pending_signals") or [])
    if not pending:
        return []
    work = pending[: int(cred.get("max_signals_per_cycle") or 3)]
    rows: List[Dict[str, Any]] = []
    for sig in work:
        opp = sig.get("opp") or {}
        t0 = time.monotonic()
        nets: Dict[str, Optional[float]] = {"t0": sig.get("net_bps_t0")}
        for sec in polls:
            sleep_for = max(0.0, sec - (time.monotonic() - t0))
            if time.monotonic() + sleep_for > deadline:
                break
            if sleep_for > 0:
                time.sleep(sleep_for)
            prices = prices_fn()
            nets[f"t{sec}"] = _net_from_prices(opp, prices, fee_bps, slip_bps)
        t1 = nets.get("t1")
        t0n = float(nets.get("t0") or 0)
        markout = None
        if t1 is not None:
            markout = t1 - t0n
        persisted = t1 is not None and t1 > 0
        rows.append(
            {
                "ts": iso(),
                "type": "arb_markout",
                "signal_id": sig.get("signal_id"),
                "pair": opp.get("pair"),
                "net_bps_t0": t0n,
                "net_bps_t1": nets.get("t1"),
                "net_bps_t5": nets.get("t5"),
                "net_bps_t10": nets.get("t10"),
                "markout_bps": markout,
                "persisted": persisted,
                "reject_reason": None if persisted else "edge_decay_or_missing_quote",
                "quote_kind": sig.get("quote_kind"),
            }
        )
    # Drop processed head
    state["pending_signals"] = pending[len(work) :]
    return rows
