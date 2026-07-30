#!/usr/bin/env python3
"""Crypto-alpha sense layer — market snapshot + meme paper marks + memory hooks.

Runs before (and can run without) the LLM agent. Always appends structured facts
so learning continues even if the LLM run fails.

  python3 /data/moneytree-src/scripts/crypto-alpha-sense.py
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import dexscreener_client as ds

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
SENSE = ROOT / "sense-latest.json"
LESSONS = ROOT / "lessons.jsonl"
RUN_LOG = ROOT / "run-log.jsonl"
MEME_BOOK = ROOT / "paper/meme-book.json"
MARK_HISTORY = ROOT / "paper/mark-history.jsonl"
ARB_LATEST = Path("/data/state/knowledge/moltbook-scout/arb-paper-latest.json")
MEMORY = ROOT / "MEMORY.md"
TRIED = ROOT / "tried-untried.json"
UA = "MoneyTreeScout-crypto-alpha-sense/1.0"


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso() -> str:
    return now().isoformat()


def http_json(url: str, timeout: float = 25.0) -> Any:
    """Legacy wrapper — prefer dexscreener_client for DexScreener URLs."""
    if "dexscreener.com" in url:
        return ds.http_json(url, timeout=timeout)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row) + "\n")


def lesson(kind: str, summary: str, **extra: Any) -> None:
    append_jsonl(
        LESSONS,
        {"ts": iso(), "kind": kind, "summary": summary, **extra},
    )


def dexscreener_boosts() -> List[Dict[str, Any]]:
    return ds.boosts_latest()


def dexscreener_profiles() -> List[Dict[str, Any]]:
    return ds.profiles_latest()


def pair_snapshot(chain: str, pair_addr: str) -> Optional[Dict[str, Any]]:
    return ds.pair_by_address(chain, pair_addr)


def velocity_from_snap(snap: Dict[str, Any]) -> Dict[str, Any]:
    """Timing/velocity features from DexScreener pair — faucet vs drip.

    Fill the cup while m5 momentum + buy pressure are on; leave when they die
    so you don't give winnings back on the drips.
    """
    pc = snap.get("priceChange") or {}
    vol = snap.get("volume") or {}
    tx = snap.get("txns") or {}
    m5 = tx.get("m5") or {}
    buys = float(m5.get("buys") or 0)
    sells = float(m5.get("sells") or 0)
    buy_sell = (buys / sells) if sells > 0 else (buys if buys > 0 else 0.0)
    m5_pct = float(pc.get("m5") or 0)
    h1_pct = float(pc.get("h1") or 0)
    vol_m5 = float(vol.get("m5") or 0)
    vol_h1 = float(vol.get("h1") or 0)
    # Pair age minutes (if createdAt present)
    age_min = None
    created = snap.get("pairCreatedAt")
    if created:
        try:
            # ms epoch
            age_min = round((now().timestamp() * 1000 - float(created)) / 60000.0, 1)
        except Exception:
            age_min = None
    # Phase heuristic
    if m5_pct >= 2.0 and buy_sell >= 1.2 and vol_m5 > 0:
        phase = "FAUCET_ON"  # fill the cup
    elif m5_pct < 0 and buy_sell < 1.0:
        phase = "DRIP"  # leave
    elif m5_pct < 1.0 and buy_sell < 1.1:
        phase = "SLOWING"
    else:
        phase = "MIXED"
    return {
        "m5_pct": round(m5_pct, 3),
        "h1_pct": round(h1_pct, 3),
        "vol_m5": round(vol_m5, 2),
        "vol_h1": round(vol_h1, 2),
        "buys_m5": buys,
        "sells_m5": sells,
        "buy_sell_m5": round(buy_sell, 3),
        "pair_age_min": age_min,
        "phase": phase,
    }


def normalize_boost(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    chain = (row.get("chainId") or row.get("chain") or "").lower()
    if chain not in ("base", "solana", "bsc", "ethereum"):
        # still keep solana/base preference but allow others as watch
        pass
    token = row.get("tokenAddress") or row.get("address")
    if not token:
        return None
    return {
        "chain": chain or "unknown",
        "token": token,
        "url": row.get("url") or row.get("description") or "",
        "amount": row.get("amount"),
        "totalAmount": row.get("totalAmount"),
        "icon": row.get("icon"),
        "header": row.get("header") or row.get("description"),
        "raw_keys": sorted(row.keys())[:20],
    }


def load_meme_book() -> Dict[str, Any]:
    if MEME_BOOK.exists():
        return json.loads(MEME_BOOK.read_text())
    return {
        "paper_equity_usdc": 500.0,
        "cash_usdc": 500.0,
        "open": [],
        "closed": [],
        "stats": {"trades": 0, "wins": 0, "losses": 0, "net_pnl_usdc": 0.0},
        "rules": {},
    }


def save_meme_book(book: Dict[str, Any]) -> None:
    MEME_BOOK.parent.mkdir(parents=True, exist_ok=True)
    MEME_BOOK.write_text(json.dumps(book, indent=2) + "\n")


def append_mark_history(
    book: Dict[str, Any],
    events: Optional[List[Dict[str, Any]]] = None,
    *,
    history_path: Optional[Path] = None,
) -> None:
    """Append per-position mark snapshots for offline tune/replay (params are provisional)."""
    path = history_path or MARK_HISTORY
    path.parent.mkdir(parents=True, exist_ok=True)
    ts = iso()
    pilot_id = book.get("pilot_id")
    rows = []
    for p in book.get("open") or []:
        rows.append(
            {
                "ts": ts,
                "pilot_id": pilot_id or p.get("pilot_id"),
                "status": "open",
                "id": p.get("id"),
                "symbol": p.get("symbol"),
                "chain": p.get("chain"),
                "token": p.get("token"),
                "entry_px": p.get("entry_px"),
                "size_usdc": p.get("size_usdc"),
                "mult": p.get("mult"),
                "peak_mult": p.get("peak_mult"),
                "mark_px": p.get("mark_px"),
                "phase": p.get("phase"),
                "velocity": p.get("velocity"),
                "scaled_out": p.get("scaled_out"),
                "age_h": p.get("age_h"),
            }
        )
    for e in events or []:
        if e.get("type") != "close":
            continue
        rows.append(
            {
                "ts": ts,
                "pilot_id": pilot_id or e.get("pilot_id"),
                "status": "closed",
                "id": e.get("id"),
                "symbol": e.get("symbol"),
                "chain": e.get("chain"),
                "token": e.get("token"),
                "entry_px": e.get("entry_px"),
                "size_usdc": e.get("size_usdc"),
                "mult": e.get("mult"),
                "peak_mult": e.get("peak_mult"),
                "mark_px": e.get("exit_px") or e.get("mark_px"),
                "phase": (e.get("velocity") or {}).get("phase") if isinstance(e.get("velocity"), dict) else e.get("phase"),
                "velocity": e.get("velocity"),
                "exit_reason": e.get("exit_reason"),
                "pnl_usdc": e.get("pnl_usdc"),
            }
        )
    if not rows:
        return
    with path.open("a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def close_position(
    book: Dict[str, Any],
    pos: Dict[str, Any],
    reason: str,
    px: Optional[float],
    size: Optional[float] = None,
) -> Dict[str, Any]:
    """Close full or partial paper position; update cash/stats/lessons."""
    import crypto_alpha_safety as safe

    entry = float(pos.get("entry_px") or 0)
    use_size = float(size if size is not None else pos.get("size_usdc") or 0)
    pnl = 0.0
    if px and entry > 0:
        pnl = use_size * (px / entry - 1.0)
    book["cash_usdc"] = float(book.get("cash_usdc") or 0) + use_size + pnl
    closed = {
        **{k: v for k, v in pos.items() if k != "remaining_usdc"},
        "size_usdc": round(use_size, 2),
        "closed_at": iso(),
        "exit_px": px,
        "exit_reason": reason,
        "pnl_usdc": round(pnl, 4),
        "peak_mult": pos.get("peak_mult"),
        "entry_pattern": pos.get("entry_pattern") or pos.get("pattern"),
        "path_events": list(pos.get("path_events") or []),
    }
    full_close = size is None or abs(use_size - float(pos.get("size_usdc") or 0)) < 1e-9
    if full_close:
        closed["toxicity_class"] = safe.classify_toxicity(
            exit_reason=reason,
            pnl_usdc=pnl,
            entry_phase=pos.get("entry_phase")
            or (pos.get("entry_velocity") or {}).get("phase"),
            peak_mult=float(pos.get("peak_mult") or 1.0),
        )
    book.setdefault("closed", []).append(closed)
    st = book.setdefault("stats", {})
    # Only count full closes (or last slice) as trades for win-rate clarity
    if size is None or abs(use_size - float(pos.get("size_usdc") or 0)) < 1e-9:
        st["trades"] = int(st.get("trades") or 0) + 1
        if pnl >= 0:
            st["wins"] = int(st.get("wins") or 0) + 1
        else:
            st["losses"] = int(st.get("losses") or 0) + 1
    st["net_pnl_usdc"] = round(float(st.get("net_pnl_usdc") or 0) + pnl, 4)
    pilot_id = book.get("pilot_id") or pos.get("pilot_id")
    if pilot_id:
        closed["pilot_id"] = pilot_id
    lesson(
        "meme_close",
        f"{pos.get('symbol')} {reason} pnl={pnl:.2f} size={use_size:.1f}",
        pattern=closed.get("entry_pattern") or pos.get("pattern"),
        pnl_usdc=pnl,
        mult=pos.get("mult"),
        exit_reason=reason,
        pilot_id=pilot_id,
    )
    return {"type": "close", **closed}


def mark_open_positions(book: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Mark-to-market; time/stop/TP + trail + scale-out + velocity drip-exit."""
    import crypto_alpha_rules as rules_mod
    import crypto_alpha_safety as safe

    events: List[Dict[str, Any]] = []
    rules = book.get("rules") or {}
    time_stop_h = float(rules.get("time_stop_h", 6))
    tp = float(rules.get("take_profit_mult", 2.0))
    sl = float(rules.get("stop_loss_pct", -35.0))
    trail_on = float(rules.get("trail_activate_mult", 1.5))
    trail_give = float(rules.get("trail_giveback_pct", 25.0))  # % giveback from peak mult
    scale_mult = float(rules.get("scale_out_mult", 1.5))
    scale_frac = float(rules.get("scale_out_frac", 0.5))
    # U-015 / T-CODE-032: partial scale on FAUCET_ON while peak in [1.04, 1.15) — before 1.5× band
    early_scale_min = float(rules.get("early_scale_out_min", 1.04))
    early_scale_max = float(rules.get("early_scale_out_max", 1.15))
    early_scale_frac = float(rules.get("early_scale_out_frac", 0.5))
    # U-055: mid-cup scale fills 1.15–scale_out_mult gap (SIRIUS-class skips early band).
    mid_cup_enabled = bool(rules.get("mid_cup_scale_enabled", True))
    mid_cup_min = float(rules.get("mid_cup_scale_min", 1.15))
    mid_cup_max = float(rules.get("mid_cup_scale_max", scale_mult))
    mid_cup_frac = float(rules.get("mid_cup_scale_frac", 0.5))
    early_abort_liq = float(rules.get("early_abort_liq_usd", 500))
    # Faucet/drip timing
    drip_min_mult = float(rules.get("drip_exit_min_mult", 1.08))  # only leave drips if ahead
    drip_m5_max = float(rules.get("drip_exit_m5_pct_max", 0.0))  # m5_pct below this = dead faucet
    drip_bs_max = float(rules.get("drip_exit_buy_sell_max", 0.95))
    quote_grace = int(rules.get("quote_failure_grace_marks") or 3)
    still_open: List[Dict[str, Any]] = []

    for pos in book.get("open") or []:
        chain = pos.get("chain")
        pair = pos.get("pair_address")
        entry = float(pos.get("entry_px") or 0)
        px = None
        vel: Dict[str, Any] = {}
        snap = None
        if chain and pair:
            try:
                snap = pair_snapshot(chain, pair)
            except Exception:
                snap = None
            if snap:
                safe.bump_quote_failure_streak(pos, True)
                try:
                    px = float(snap.get("priceUsd") or 0) or None
                    pos["liq_usd"] = float((snap.get("liquidity") or {}).get("usd") or 0)
                    pos["symbol"] = (snap.get("baseToken") or {}).get("symbol") or pos.get("symbol")
                    vel = velocity_from_snap(snap)
                    pos["velocity"] = vel
                    pos["phase"] = vel.get("phase")
                    # Hot redis time-series point (best-effort)
                    try:
                        import importlib.util
                        from pathlib import Path as _P

                        mem_path = _P("/data/moneytree-src/scripts/crypto_alpha_memory.py")
                        spec = importlib.util.spec_from_file_location("crypto_alpha_memory", mem_path)
                        cam = importlib.util.module_from_spec(spec)
                        assert spec.loader
                        spec.loader.exec_module(cam)
                        cam.HotStore().put(
                            "velocity",
                            f"{pos.get('symbol')}-{str(pos.get('token') or '')[:6]}",
                            {
                                "ts": iso(),
                                "symbol": pos.get("symbol"),
                                "mult": pos.get("mult"),
                                **vel,
                            },
                            ttl_s=900,
                        )
                    except Exception:
                        pass
                except Exception:
                    pass
            else:
                streak = safe.bump_quote_failure_streak(pos, False)
                if streak >= quote_grace:
                    pos["executable_status"] = "unpriceable_degraded"
        else:
            safe.bump_quote_failure_streak(pos, False)
        mult = None
        if px and entry > 0:
            mult = px / entry
            pos["mark_px"] = px
            pos["mult"] = round(mult, 4)
            pos["unrealized_pct"] = round((mult - 1) * 100, 2)
            peak = float(pos.get("peak_mult") or 1.0)
            if mult > peak:
                pos["peak_mult"] = round(mult, 4)
                peak = mult
            else:
                pos["peak_mult"] = round(peak, 4)

        opened = datetime.fromisoformat(pos["opened_at"].replace("Z", "+00:00"))
        age_h = (now() - opened).total_seconds() / 3600.0
        pos["age_h"] = round(age_h, 2)
        reason = None

        # Thin-liq abort (rug bait)
        liq_at_entry = float(pos.get("liq_usd_at_entry") or 0)
        liq_now = float(pos.get("liq_usd") or 0)
        if reason is None and snap and px is not None and liq_now <= 0:
            reason = "unpriceable_rug"
            safe.append_path_event(pos, "unpriceable_rug")
        if reason is None and int(pos.get("quote_failure_streak") or 0) >= quote_grace:
            reason = "unpriceable_degraded"
            safe.append_path_event(pos, "unpriceable_degraded")
        # CS-5: current pool liq below abort floor (not entry-time only)
        if reason is None and liq_now > 0 and liq_now < early_abort_liq:
            reason = "thin_liq_abort"
            pos["pattern"] = pos.get("pattern") or "boost_entry_thin_liq"
        if liq_at_entry > 0 and liq_at_entry < early_abort_liq and reason is None:
            reason = "thin_liq_abort"
            pos["pattern"] = pos.get("pattern") or "boost_entry_thin_liq"
        # T-CODE-020: scaled remainder — exit earlier on liq bleed (U-025 / USWR @1150)
        if (
            reason is None
            and pos.get("scaled_out")
            and liq_at_entry >= early_abort_liq
            and liq_now > 0
            and liq_now < liq_at_entry * 0.35
        ):
            reason = "liq_rug_abort"
            pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+liq_rug"
        # T-CODE-012b: pool liq collapse while holding (USOH migration -50 @ CAT-0844)
        if (
            reason is None
            and liq_at_entry >= early_abort_liq
            and liq_now > 0
            and liq_now < liq_at_entry * 0.25
        ):
            reason = "liq_rug_abort"
            pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+liq_rug"

        # U-015 / T-CODE-032: optional FAUCET_ON partial scale before main scale_out_mult band
        if (
            reason is None
            and rules.get("early_scale_enabled", True)
            and mult is not None
            and vel
            and not pos.get("scaled_out")
            and vel.get("phase") == "FAUCET_ON"
            and mult >= early_scale_min
            and mult < early_scale_max
            and mult < scale_mult
        ):
            remaining = float(pos.get("size_usdc") or 0)
            take = rules_mod.scale_slice_usdc(pos, early_scale_frac)
            if rules_mod.can_partial_scale(remaining, take):
                events.append(close_position(book, pos, "scale_out", px, size=take))
                pos["size_usdc"] = round(remaining - take, 2)
                pos["scaled_out"] = True
                pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+scaled"
                safe.append_path_event(pos, "scaled")
                lesson(
                    "meme_early_scale",
                    f"{pos.get('symbol')} early_scale {take} @ {mult:.3f}x FAUCET_ON U-015",
                )

        # U-055: mid-cup scale — 50% @ 1.15–1.45× (may follow early A; uses entry_size_usdc).
        if (
            reason is None
            and mid_cup_enabled
            and mult is not None
            and not pos.get("mid_scaled_out")
            and mult >= mid_cup_min
            and mult < mid_cup_max
        ):
            remaining = float(pos.get("size_usdc") or 0)
            take = rules_mod.scale_slice_usdc(pos, mid_cup_frac)
            if rules_mod.can_partial_scale(remaining, take):
                events.append(close_position(book, pos, "scale_out", px, size=take))
                pos["size_usdc"] = round(remaining - take, 2)
                pos["mid_scaled_out"] = True
                pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+mid_cup"
                safe.append_path_event(pos, "mid_cup")
                lesson(
                    "meme_mid_cup_scale",
                    f"{pos.get('symbol')} mid_cup {take} @ {mult:.3f}x U-055",
                )

        # Scale-out once at scale_mult (bank on remainder; entry-size fraction cap).
        if reason is None and mult is not None and mult >= scale_mult:
            remaining = float(pos.get("size_usdc") or 0)
            take = rules_mod.scale_slice_usdc(pos, scale_frac)
            if rules_mod.can_partial_scale(remaining, take):
                events.append(close_position(book, pos, "scale_out", px, size=take))
                pos["size_usdc"] = round(remaining - take, 2)
                pos["scaled_out"] = True
                pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+scaled"
                safe.append_path_event(pos, "scaled")
                lesson("meme_scale", f"{pos.get('symbol')} scaled {take} @ {mult:.3f}x")

        # DRIP EXIT — faucet off after cup filled; leave drips (protect peak, not require still ≥1.08)
        if reason is None and mult is not None and vel:
            phase = vel.get("phase")
            m5_pct = float(vel.get("m5_pct") or 0)
            bs = float(vel.get("buy_sell_m5") or 0)
            peak = float(pos.get("peak_mult") or 1.0)
            cup_filled = peak >= drip_min_mult or bool(
                pos.get("scaled_out") or pos.get("mid_scaled_out")
            )
            still_green = mult >= 1.0  # if red, let stop_loss handle; drip is about locking greens
            faucet_off = phase == "DRIP" or (m5_pct <= drip_m5_max and bs <= drip_bs_max)
            if cup_filled and still_green and faucet_off:
                reason = "drip_exit"
                pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+drip"
                safe.append_path_event(pos, "drip")

        # CS-3 optional exit levers (policy flags; default off in cycle 1)
        if reason is None and mult is not None and vel and rules.get("thesis_expired_enabled"):
            entry_phase = pos.get("entry_phase") or (pos.get("entry_velocity") or {}).get("phase")
            peak = float(pos.get("peak_mult") or 1.0)
            if (
                entry_phase == "FAUCET_ON"
                and age_h >= 0.5
                and peak < drip_min_mult
                and vel.get("phase") in ("DRIP", "SLOWING")
                and float(vel.get("buy_sell_m5") or 0) < 0.8
            ):
                reason = "thesis_expired"
                safe.append_path_event(pos, "thesis_expired")
        if reason is None and mult is not None and vel and rules.get("weak_cup_protect_enabled"):
            peak = float(pos.get("peak_mult") or 1.0)
            if (
                drip_min_mult <= peak < scale_mult
                and vel.get("phase") in ("DRIP", "SLOWING")
                and mult >= 1.0
            ):
                reason = "weak_cup_protect"
                safe.append_path_event(pos, "weak_cup_protect")

        # Trail: after peak >= trail_on, exit if giveback from peak exceeds trail_give %
        if reason is None and mult is not None:
            peak = float(pos.get("peak_mult") or 1.0)
            if peak >= trail_on:
                drop_pct = (peak - mult) / peak * 100.0 if peak > 0 else 0.0
                pos["trail_drop_pct"] = round(drop_pct, 2)
                if drop_pct >= trail_give:
                    reason = "trail_stop"

        # U-008 / T-CODE-004: never filled cup + weak faucet → cut before full stop
        # U-043 / T-CODE-034: FAUCET_ON entries that never cup — tighter mult<0.90 (BABYJIMOTHY class)
        if reason is None and mult is not None and vel:
            peak = float(pos.get("peak_mult") or 1.0)
            bs = float(vel.get("buy_sell_m5") or 0)
            entry_phase = pos.get("entry_phase") or (pos.get("entry_velocity") or {}).get(
                "phase"
            )
            never_cup = peak < drip_min_mult
            on_faucet_entry = entry_phase == "FAUCET_ON"
            weak_non_faucet = (
                not on_faucet_entry and mult < 0.95 and bs < 0.75
            )
            weak_faucet_on = on_faucet_entry and mult < 0.90 and bs < 0.75
            if never_cup and age_h >= 1.0 and (weak_non_faucet or weak_faucet_on):
                reason = "weak_faucet_exit"
                pos["pattern"] = (pos.get("pattern") or "boost_entry") + "+weak_faucet"

        if reason is None and mult is not None:
            if mult >= tp:
                reason = "take_profit"
            elif (mult - 1) * 100 <= sl:
                reason = "stop_loss"
        if reason is None and age_h >= time_stop_h:
            reason = "time_stop"

        if reason:
            events.append(close_position(book, pos, reason, px))
        else:
            still_open.append(pos)

    book["open"] = still_open
    return events


def entry_score(liq: float, boost_amount: Any, chain: str, vel: Optional[Dict[str, Any]] = None) -> float:
    """Rank candidates — liq + boost + live velocity (prefer FAUCET_ON, skip DRIP)."""
    try:
        b = float(boost_amount or 0)
    except Exception:
        b = 0.0
    if chain not in ("solana", "base"):
        return -1.0
    if liq < 1:
        return -1.0
    # T-CODE-027 / U-034: mega-boost (>=200) any phase = paid bait (Himothy boost500 MIXED -12.8% @ CAT-1550; extends T-CODE-022)
    if b >= 200.0:
        return -1.0
    # U-007 / T-CODE-003: boost≤10 on shallow liq → Jumbo-class grinder losses
    if b <= 10 and liq < 25000:
        return -1.0
    # U-008: low boost + dead buy pressure → Meowpin-class drift to stop
    if vel and b <= 10:
        bs = float(vel.get("buy_sell_m5") or 0)
        if bs < 0.75:
            return -1.0
    import math

    score = math.log10(liq + 10) * (1.0 + min(b, 200) / 50.0)
    if vel:
        h1_all = float(vel.get("h1_pct") or 0)
        # U-021 / T-CODE-016: distribution refill on negative h1 — naked boost_scored prey (ALIVE h1 -23% @ CAT-1050)
        if h1_all < -15.0:
            return -1.0
        phase = vel.get("phase")
        if phase == "DRIP":
            return -1.0  # faucet already off — don't fill
        if phase == "FAUCET_ON":
            score += 1.5
            # U-013 / T-CODE-009: parabolic FAUCET_ON = naked boost_faucet stop prey (Danko h1 306% @ ~20m)
            # U-038 extends: HOODLESS h1 46.5%; SUNCOON m5 +28.8% young FAUCET distribution @ CAT-0250
            h1 = float(vel.get("h1_pct") or 0)
            age = float(vel.get("pair_age_min") or 0)
            m5_f = float(vel.get("m5_pct") or 0)
            if (
                h1 > 100.0
                or (h1 > 45.0 and age < 60.0)
                or (h1 > 45.0 and 60.0 <= age < 2880.0)  # U-049 mid-aged parabolic
                or (age < 60.0 and m5_f > 25.0)
                or (60.0 <= age < 2880.0 and m5_f > 30.0)  # U-049 CatWifAura-class
            ):
                return -1.0
            # T-CODE-022 / U-027: mega FAUCET bait — now covered by T-CODE-027 global mega gate @ CAT-1550
        elif phase == "SLOWING":
            score -= 0.5
            age = float(vel.get("pair_age_min") or 0)
            # T-CODE-015 / U-019: ancient ticker + inflated display liq on SLOWING = rug bait (ANTFUN 17k min @ CAT-1000)
            if age > 10080.0 and liq > 1_000_000.0:
                return -1.0
            # U-009 / T-CODE-006: graveyard re-list with zero m5 buys → prey (TOESCOIN-class)
            if float(vel.get("buys_m5") or 0) < 1:
                return -1.0
            # T-CODE-013 / H-MEME-11: SLOWING + weak buy pressure → weak_faucet prey (ANTFUN bs~0.816 @ CAT-0940)
            if float(vel.get("buy_sell_m5") or 0) < 0.85:
                return -1.0
        # Buy pressure bonus
        bs = float(vel.get("buy_sell_m5") or 0)
        if bs >= 1.5:
            score += 0.75
        m5 = float(vel.get("m5_pct") or 0)
        # U-011 / T-CODE-007: extreme m5 = distribution pump or dump-chase prey (BABYJIMOTHY +55%, RAT -50%)
        if abs(m5) > 40.0:
            return -1.0
        # T-CODE-018 / U-022: young pair + negative m5 on non-FAUCET = dump prey (SAMECAT age 107m m5 -2.9% stop -22% @ CAT-1110)
        age_young = float(vel.get("pair_age_min") or 0)
        if age_young < 180.0 and m5 < -2.0 and phase != "FAUCET_ON":
            return -1.0
        # T-CODE-023 / U-028: older MIXED/SLOWING + m5 below -5% on non-FAUCET scored = chase prey (fomo r4 m5 -5.18% @ CAT-1330)
        if phase != "FAUCET_ON" and m5 < -5.0:
            return -1.0
        # T-CODE-024 / U-029: low boost + negative m5 on non-FAUCET = slow bleed prey (KIM r3 m5 -2.44% @ CAT-1400)
        if phase != "FAUCET_ON" and b <= 10 and m5 < 0:
            return -1.0
        if m5 >= 5:
            score += 0.5
        # U-020 / T-CODE-017: marginal score on mildly negative h1 → weak refill (POB score 5.74 h1 -5% @ CAT-1020)
        if h1_all < -3.0 and score < 6.0:
            return -1.0
    return round(score, 3)


# Exits that mean "this name failed us recently" — block immediate re-entry (same as stop churn).
_RECENT_EXIT_COOLDOWN = ("stop_loss", "trail_stop", "weak_faucet_exit")
# U-012 / T-CODE-008: after drip_exit, block same-symbol re-buy when m5 is still pumping (MEMIPEDE r2).
_DRIP_REENTRY_LOOKBACK_MIN = 15.0
_DRIP_REENTRY_M5_CAP = 15.0
# U-033 / T-CODE-026: post-drip graveyard re-list when T-CODE-021 window expired (LOA r4 @ CAT-1510)
_POST_DRIP_SLOWING_LOOKBACK_MIN = 30.0
_POST_DRIP_SLOWING_VOL_M5_MIN = 100.0
# U-032 / T-CODE-028: same-mint naked re-entry after drip (any non-FAUCET phase); 021 is 15m symbol-only
_POST_DRIP_MINT_NAKED_LOOKBACK_MIN = 30.0
# U-014 / T-CODE-010: after scale+drip win, block violent m5 re-chase (ANSEMOTHY r3 entry m5=-25%).
_SCALE_DRIP_WIN_LOOKBACK_MIN = 120.0
_SCALE_DRIP_REENTRY_M5_ABS = 20.0


def recent_scale_drip_win_symbols(
    book: Dict[str, Any], lookback_min: float = _SCALE_DRIP_WIN_LOOKBACK_MIN
) -> set:
    """Symbols that banked scale-out / +scaled pattern recently — prey if re-entry |m5|>20."""
    out: set = set()
    cutoff = now().timestamp() - lookback_min * 60.0
    for c in book.get("closed") or []:
        if float(c.get("pnl_usdc") or 0) <= 0:
            continue
        pat = str(c.get("pattern") or "")
        if "+scaled" not in pat and not c.get("scaled_out"):
            continue
        try:
            ts = datetime.fromisoformat(c["closed_at"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts >= cutoff:
            sym = c.get("symbol")
            if sym:
                out.add(sym)
            out.add((c.get("chain"), c.get("token")))
    return out


def recent_drip_exit_symbols(book: Dict[str, Any], lookback_min: float = _DRIP_REENTRY_LOOKBACK_MIN) -> set:
    """Symbols that drip-exited recently — pair with m5 cap at entry to avoid post-drip chase."""
    out = set()
    cutoff = now().timestamp() - lookback_min * 60.0
    for c in book.get("closed") or []:
        if c.get("exit_reason") != "drip_exit":
            continue
        try:
            ts = datetime.fromisoformat(c["closed_at"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts >= cutoff:
            out.add(c.get("symbol"))
            out.add((c.get("chain"), c.get("token")))
    return out


def recent_drip_exit_mints(book: Dict[str, Any], lookback_min: float) -> set:
    """Mint keys (chain, token) with drip_exit inside lookback — U-032 mint-specific gate."""
    out: set = set()
    cutoff = now().timestamp() - lookback_min * 60.0
    for c in book.get("closed") or []:
        if c.get("exit_reason") != "drip_exit":
            continue
        try:
            ts = datetime.fromisoformat(c["closed_at"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts >= cutoff:
            ch, tok = c.get("chain"), c.get("token")
            if ch and tok:
                out.add((ch, tok))
    return out


# U-018 / T-CODE-012a: same ticker, different mint after a win = migration bait (USOH r2).
_SYMBOL_MIGRATION_LOOKBACK_H = 24.0


def profitable_symbol_mints(book: Dict[str, Any], lookback_h: float = _SYMBOL_MIGRATION_LOOKBACK_H) -> Dict[str, set]:
    """Map symbol → mint addresses we already banked profit on (block other mints)."""
    out: Dict[str, set] = {}
    cutoff = now().timestamp() - lookback_h * 3600
    for c in book.get("closed") or []:
        if float(c.get("pnl_usdc") or 0) <= 0:
            continue
        try:
            ts = datetime.fromisoformat(c["closed_at"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts < cutoff:
            continue
        sym = c.get("symbol")
        tok = c.get("token")
        if sym and tok:
            out.setdefault(str(sym), set()).add(tok)
    return out


# U-016 / T-CODE-014: same-symbol round-trip churn prey (GMEBULL r4 class @ CAT-0935)
_SYMBOL_CHURN_LOOKBACK_H = 6.0
_SYMBOL_CHURN_MAX_CLOSES = 4
# U-030 / T-CODE-025: many score skips then a pass on naked boost_faucet = chase prey ($LOLA @1410)
_SCORE_SKIP_SESSION_H = 12.0
_SCORE_SKIP_CHASE_MAX = 12
# U-037 / T-CODE-030: block naked MIXED boost_scored when book rolling20 deeply red (RACOONI -24.99 @ CAT-1920)
_ROLLING20_MIXED_SCORED_PNL_FLOOR = -80.0
_SCORE_SKIP_RE = re.compile(r"boost skip (\S+) score=")


def symbol_score_skip_counts(lookback_h: float = _SCORE_SKIP_SESSION_H) -> Dict[str, int]:
    """Rolling count of sub-min_score skip lessons per ticker (from lessons.jsonl)."""
    out: Dict[str, int] = {}
    if not LESSONS.is_file():
        return out
    cutoff = now().timestamp() - lookback_h * 3600
    try:
        lines = LESSONS.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lines[-8000:]:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("kind") != "skip":
            continue
        summary = row.get("summary") or ""
        if " score=" not in summary or " < " not in summary:
            continue
        try:
            ts = datetime.fromisoformat(str(row.get("ts", "")).replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts < cutoff:
            continue
        m = _SCORE_SKIP_RE.search(summary)
        if not m:
            continue
        sym = m.group(1)
        out[sym] = out.get(sym, 0) + 1
    return out


def symbol_close_count(book: Dict[str, Any], symbol: str, lookback_h: float = _SYMBOL_CHURN_LOOKBACK_H) -> int:
    """Closed paper trades on this ticker within lookback — blocks spray re-entry."""
    if not symbol:
        return 0
    cutoff = now().timestamp() - lookback_h * 3600
    n = 0
    for c in book.get("closed") or []:
        if c.get("symbol") != symbol:
            continue
        try:
            ts = datetime.fromisoformat(c["closed_at"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts >= cutoff:
            n += 1
    return n


def recent_stop_symbols(book: Dict[str, Any], lookback_h: float = 24.0) -> set:
    """Cooldown after stop / weak-faucet exits so we don't re-buy the same bag immediately."""
    out = set()
    cutoff = now().timestamp() - lookback_h * 3600
    for c in book.get("closed") or []:
        if c.get("exit_reason") not in _RECENT_EXIT_COOLDOWN:
            continue
        try:
            ts = datetime.fromisoformat(c["closed_at"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if ts >= cutoff:
            out.add((c.get("chain"), c.get("token")))
            out.add(c.get("symbol"))
    return out


def maybe_open_from_boosts(
    book: Dict[str, Any],
    boosts: List[Dict[str, Any]],
    mark_events: Optional[List[Dict[str, Any]]] = None,
    *,
    decisions_only: bool = False,
    rules_hash: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Open paper positions on scored boosts, or emit candidate decisions only."""
    events: List[Dict[str, Any]] = []
    rules = book.get("rules") or {}
    max_pos = int(book.get("max_positions") or 5)
    max_size = float(book.get("max_per_position_usdc") or 50)
    max_new = int(rules.get("max_new_per_cycle", 1))  # don't spray-fill slots
    min_score = float(rules.get("min_entry_score", 4.5))
    min_liq = float(rules.get("min_liq_usd", 5000))
    allow = set(rules.get("allow_chains") or ["solana", "base"])
    # Align sense queue with mark ingest — skip non-FAUCET dead letters early.
    allowed_phases = set(rules.get("hard_entry_phases_allowed") or ["FAUCET_ON"])
    open_tokens = {(p.get("chain"), p.get("token")) for p in book.get("open") or []}
    cooldown = recent_stop_symbols(book)
    recent_drip = recent_drip_exit_symbols(book)
    recent_drip_slow = recent_drip_exit_symbols(book, _POST_DRIP_SLOWING_LOOKBACK_MIN)
    recent_drip_mint_naked = recent_drip_exit_mints(book, _POST_DRIP_MINT_NAKED_LOOKBACK_MIN)
    recent_scale_wins = recent_scale_drip_win_symbols(book)
    profit_mints = profitable_symbol_mints(book)
    # Same pass: mark may have appended stop_loss before we open (book updated, but belt+suspenders).
    for ev in mark_events or []:
        if ev.get("type") != "close" or ev.get("exit_reason") not in _RECENT_EXIT_COOLDOWN:
            continue
        cooldown.add((ev.get("chain"), ev.get("token")))
        if ev.get("symbol"):
            cooldown.add(ev.get("symbol"))

    def _blocked(key: tuple, symbol: Optional[str]) -> bool:
        if key in open_tokens or key in cooldown:
            return True
        if symbol and symbol in cooldown:
            return True
        tok = key[1] if len(key) > 1 else None
        if tok and tok in cooldown:
            return True
        return False

    # Score allowlisted boosts — resolve tokens with cache + cap to avoid 429 bursts.
    prefiltered: List[tuple] = []
    for row in boosts:
        norm = normalize_boost(row)
        if not norm:
            continue
        chain = norm["chain"]
        if chain not in allow:
            continue
        key = (chain, norm["token"])
        sym = norm.get("symbol") or norm.get("name")
        if _blocked(key, sym):
            continue
        boost_amt = float(norm.get("amount") or norm.get("totalAmount") or 0)
        prefiltered.append((boost_amt, row, norm))

    prefiltered.sort(key=lambda t: t[0], reverse=True)
    resolve_budget = ds.MAX_RESOLVES_PER_PASS

    candidates: List[tuple] = []
    for _boost_amt, row, norm in prefiltered:
        if resolve_budget <= 0:
            break
        chain = norm["chain"]
        key = (chain, norm["token"])
        sym = norm.get("symbol") or norm.get("name")
        if _blocked(key, sym):
            continue
        resolve_budget -= 1
        best = ds.best_pair_for_token(norm["token"], chain)
        if not best:
            continue
        liq, entry_px, pair_addr, symbol, snap = best
        vel = velocity_from_snap(snap) if snap else None
        if liq < min_liq:
            lesson("skip", f"boost skip {symbol or '?'} liq={liq:.0f} < min_liq", chain=chain)
            continue
        if symbol in cooldown:
            continue
        if _blocked((chain, norm["token"]), symbol):
            continue
        churn_n = symbol_close_count(book, symbol or "")
        if churn_n >= _SYMBOL_CHURN_MAX_CLOSES:
            lesson(
                "skip",
                f"boost skip {symbol} symbol_churn closes={churn_n}>={_SYMBOL_CHURN_MAX_CLOSES}"
                f" in {_SYMBOL_CHURN_LOOKBACK_H}h",
                chain=chain,
            )
            continue
        # T-CODE-012a: do not chase same symbol on a new mint after we already won on another
        if symbol and symbol in profit_mints:
            known = profit_mints[symbol]
            if norm["token"] not in known:
                lesson(
                    "skip",
                    f"boost skip {symbol} symbol_migration mint!=prior_winner",
                    chain=chain,
                )
                continue
        # U-012 / U-026: post drip_exit — block hot m5 chase (T-CODE-008) and naked scored (T-CODE-021)
        m5 = float((vel or {}).get("m5_pct") or 0)
        phase_drip = (vel or {}).get("phase")
        if symbol in recent_drip or (chain, norm["token"]) in recent_drip:
            # T-CODE-021: KIM r2 drip +6.93 then naked boost_scored @1240 underwater — m5 cap alone insufficient
            if phase_drip != "FAUCET_ON":
                lesson(
                    "skip",
                    f"boost skip {symbol} post_drip_naked_scored phase={phase_drip} (T-CODE-021)",
                    chain=chain,
                )
                continue
            if m5 > _DRIP_REENTRY_M5_CAP:
                lesson(
                    "skip",
                    f"boost skip {symbol} post_drip_reentry m5={m5:.1f}>{_DRIP_REENTRY_M5_CAP}",
                    chain=chain,
                )
                continue
            # T-CODE-031 / U-041: post-drip FAUCET_ON round-trip while rolling20 bleed (SHARK r2 @2100)
            roll20_drip = float(rules.get("rolling_20_pnl") or 0)
            if roll20_drip < _ROLLING20_MIXED_SCORED_PNL_FLOOR:
                lesson(
                    "skip",
                    f"boost skip {symbol} post_drip_faucet rolling20={roll20_drip:.1f}"
                    f"<{_ROLLING20_MIXED_SCORED_PNL_FLOOR} (T-CODE-031)",
                    chain=chain,
                )
                continue
        # T-CODE-028 / U-032: same mint within 30m after drip — block non-FAUCET (LOA r5 MIXED evaded 026)
        if (chain, norm["token"]) in recent_drip_mint_naked and phase_drip != "FAUCET_ON":
            lesson(
                "skip",
                f"boost skip {symbol} post_drip_mint_naked phase={phase_drip} (T-CODE-028)",
                chain=chain,
            )
            continue
        # T-CODE-026 / U-033: SLOWING + low m5 vol within 30m after drip_exit (LOA r4 score 14.13 vol 38)
        if symbol in recent_drip_slow or (chain, norm["token"]) in recent_drip_slow:
            vol_m5 = float((vel or {}).get("vol_m5") or 0)
            if phase_drip == "SLOWING" and vol_m5 < _POST_DRIP_SLOWING_VOL_M5_MIN:
                lesson(
                    "skip",
                    f"boost skip {symbol} post_drip_SLOWING vol_m5={vol_m5:.0f}"
                    f"<{_POST_DRIP_SLOWING_VOL_M5_MIN} (T-CODE-026)",
                    chain=chain,
                )
                continue
        # U-014: no underwater / violent re-buy after we already scaled a winner on this symbol
        if symbol in recent_scale_wins or (chain, norm["token"]) in recent_scale_wins:
            if abs(m5) > _SCALE_DRIP_REENTRY_M5_ABS:
                lesson(
                    "skip",
                    f"boost skip {symbol} post_scale_win_reentry abs(m5)={abs(m5):.1f}"
                    f">{_SCALE_DRIP_REENTRY_M5_ABS}",
                    chain=chain,
                )
                continue
            # U-017 / T-CODE-011: modest-m5 FAUCET_ON still prey after scale+drip bank (ROKO r8 -15 @ CAT-0840)
            if vel and vel.get("phase") == "FAUCET_ON":
                lesson(
                    "skip",
                    f"boost skip {symbol} post_scale_win_naked_faucet m5={m5:.1f}",
                    chain=chain,
                )
                continue
        sc = entry_score(liq, norm.get("amount") or norm.get("totalAmount"), chain, vel)
        if sc < min_score:
            lesson(
                "skip",
                f"boost skip {symbol} score={sc} < {min_score} phase={(vel or {}).get('phase')}",
                chain=chain,
            )
            continue
        phase_pre = (vel or {}).get("phase")
        if phase_pre and str(phase_pre) not in allowed_phases:
            lesson(
                "skip",
                f"boost skip {symbol} HARD_PHASE phase={phase_pre} allowed={sorted(allowed_phases)}",
                chain=chain,
            )
            continue
        # T-CODE-025 / U-030: late score pass on ticker we rejected all session → boost_faucet chase prey
        # T-CODE-029 / U-036: same skip budget on MIXED naked boost_scored (RACC liq_rug -49.54 @ CAT-1900)
        if phase_pre in ("FAUCET_ON", "MIXED") and symbol:
            chase_skips = symbol_score_skip_counts().get(symbol, 0)
            if chase_skips > _SCORE_SKIP_CHASE_MAX:
                code = "T-CODE-029" if phase_pre == "MIXED" else "T-CODE-025"
                lesson(
                    "skip",
                    f"boost skip {symbol} score_chase skips={chase_skips}>{_SCORE_SKIP_CHASE_MAX}"
                    f" session ({code})",
                    chain=chain,
                )
                continue
        # T-CODE-030 / U-037: no MIXED/SLOWING naked scored while rolling20 bleed (IF r4 SLOWING @ CAT-0300)
        roll20 = float(rules.get("rolling_20_pnl") or 0)
        if phase_pre in ("MIXED", "SLOWING") and roll20 < _ROLLING20_MIXED_SCORED_PNL_FLOOR:
            lesson(
                "skip",
                f"boost skip {symbol} rolling20_pnl={roll20:.1f}<{_ROLLING20_MIXED_SCORED_PNL_FLOOR}"
                f" {phase_pre} scored (T-CODE-030)",
                chain=chain,
            )
            continue
        # T-CODE-033 / U-041: no fresh FAUCET_ON boost_faucet while rolling20 bleed (LOA @0535 vs agent flat)
        if phase_pre == "FAUCET_ON" and roll20 < _ROLLING20_MIXED_SCORED_PNL_FLOOR:
            lesson(
                "skip",
                f"boost skip {symbol} rolling20_pnl={roll20:.1f}<{_ROLLING20_MIXED_SCORED_PNL_FLOOR}"
                f" FAUCET_ON faucet (T-CODE-033)",
                chain=chain,
            )
            continue
        # U-023 / T-CODE-019: parabolic h1 on non-FAUCET = late chase on naked boost_scored (FRED h1 +35% @ CAT-1120)
        h1_pre = float((vel or {}).get("h1_pct") or 0)
        if phase_pre != "FAUCET_ON" and h1_pre > 30.0:
            lesson(
                "skip",
                f"boost skip {symbol} parabolic_h1={h1_pre:.1f}>30 non-FAUCET (U-023)",
                chain=chain,
            )
            continue
        # T-CODE-039 / cycle-2: hard FAUCET_ON gate (h1>0, bs>=1.45, age>=15m) — blocks ASPCA/CUBEMAN class
        if phase_pre == "FAUCET_ON":
            import crypto_alpha_rules as _cr

            gate = _cr.faucet_hard_gate_veto(vel, rules)
            if gate:
                lesson(
                    "skip",
                    f"boost skip {symbol} {gate} (T-CODE-039)",
                    chain=chain,
                )
                continue
            boost_amt = norm.get("amount") or norm.get("totalAmount")
            uq = _cr.faucet_entry_quality_veto(
                vel,
                entry_score=sc,
                boost_amount=boost_amt,
                entry_pattern="boost_faucet",
            )
            if uq:
                lesson("skip", f"boost skip {symbol} {uq}", chain=chain)
                continue
        candidates.append((sc, liq, entry_px, pair_addr, symbol, norm, vel))

    candidates.sort(key=lambda t: t[0], reverse=True)
    import crypto_alpha_rules as _cr_open

    can_cycle, cycle_reason = _cr_open.paper_cycle_can_open(book, rules)
    if not can_cycle:
        if candidates:
            lesson("skip", f"boost skip cycle budget {cycle_reason}", chain="multi")
        return events
    max_cycle_left = max(0, max_new - _cr_open.cycle_new_opens(book))
    opened = 0
    for row in candidates:
        sc, liq, entry_px, pair_addr, symbol, norm = row[:6]
        vel = row[6] if len(row) > 6 else None
        if decisions_only:
            import crypto_alpha_state as cast

            phase = (vel or {}).get("phase") or ""
            pattern = "boost_faucet" if phase == "FAUCET_ON" else "boost_scored"
            bucket = now().strftime("%Y%m%d%H") + str(now().minute // 5)
            eid = cast.candidate_event_id(norm["chain"], norm["token"], pair_addr or "", bucket)
            rh = rules_hash or ""
            events.append(
                cast.decision_row_from_candidate(
                    event_id=eid,
                    ts=iso(),
                    chain=norm["chain"],
                    token=norm["token"],
                    pair_address=pair_addr or "",
                    symbol=symbol or "?",
                    entry_pattern=pattern,
                    entry_score=sc,
                    phase=phase,
                    liq_usd=liq,
                    rules_hash=rh,
                    decision="QUEUE_FOR_WATCH",
                    features={"boost_amount": norm.get("amount") or norm.get("totalAmount"), "velocity": vel},
                )
            )
            continue
        if opened >= max_cycle_left or len(book.get("open") or []) >= max_pos:
            break
        cash = float(book.get("cash_usdc") or 0)
        if cash < 10:
            break
        # Size by score: 4.5→~30, 6+→max
        frac = min(1.0, max(0.4, (sc - 3.5) / 3.0))
        size = round(min(max_size, cash * 0.25, max_size * frac), 2)
        if size < 10:
            continue
        pattern = "boost_scored"
        if vel and vel.get("phase") == "FAUCET_ON":
            pattern = "boost_faucet"
        pos = {
            "id": f"MEME-{now().strftime('%Y%m%d%H%M%S')}-{norm['token'][:6]}",
            "chain": norm["chain"],
            "token": norm["token"],
            "pair_address": pair_addr,
            "symbol": symbol or "?",
            "entry_px": entry_px,
            "size_usdc": size,
            "opened_at": iso(),
            "pilot_id": book.get("pilot_id"),
            "pattern": pattern,
            "entry_pattern": pattern,
            "path_events": [],
            "liq_usd_at_entry": liq,
            "boost_amount": norm.get("amount") or norm.get("totalAmount"),
            "entry_score": sc,
            "entry_phase": (vel or {}).get("phase"),
            "entry_velocity": vel,
            "peak_mult": 1.0,
            "scaled_out": False,
            "mid_scaled_out": False,
            "entry_size_usdc": size,
        }
        book["cash_usdc"] = cash - size
        book.setdefault("open", []).append(pos)
        open_tokens.add((norm["chain"], norm["token"]))
        import crypto_alpha_rules as _cr_rec

        _cr_rec.record_cycle_open(book)
        events.append({"type": "open", **pos})
        lesson(
            "meme_open",
            f"paper open {pos['symbol']} score={sc} liq={liq:.0f} size={size}",
            pattern=pattern,
            liq=liq,
            entry_score=sc,
            pilot_id=book.get("pilot_id"),
        )
        opened += 1

    # Update tried/untried once if we opened
    if opened:
        try:
            tu = json.loads(TRIED.read_text()) if TRIED.exists() else {"tried": [], "untried": []}
            for u in tu.get("untried") or []:
                if u.get("id") in ("U-001", "U-006") and u.get("status") != "done":
                    u["status"] = "active" if u.get("id") == "U-001" else "done"
            if not any(t.get("id") == "T-ENTRY-SCORE" for t in tu.get("tried") or []):
                tu.setdefault("tried", []).append(
                    {
                        "id": "T-ENTRY-SCORE",
                        "approach": "Scored boost entry + trail/scale exits",
                        "status": "active",
                        "result": "running",
                        "lesson": "quality over slot-fill",
                    }
                )
            TRIED.write_text(json.dumps(tu, indent=2) + "\n")
        except Exception:
            pass
    return events


def write_learning_scoreboard(
    sense: Dict[str, Any], book: Dict[str, Any], funnel: Optional[Dict[str, Any]] = None
) -> None:
    """Compact reevaluation surface — what worked, what's open, arb regime."""
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / "hot" / "learning-scoreboard.md"
    st = book.get("stats") or {}
    trades = int(st.get("trades") or 0)
    wins = int(st.get("wins") or 0)
    wr = (wins / trades * 100) if trades else 0.0
    arb = dict(sense.get("arb") or {})
    # U-048: prefer fresh regime.json over stale sense/mark embed
    try:
        regime_path = ROOT / "hot" / "arb" / "regime.json"
        if regime_path.exists():
            rdoc = json.loads(regime_path.read_text())
            val = rdoc.get("value") if isinstance(rdoc.get("value"), dict) else rdoc
            if isinstance(val, dict) and val.get("best_net_bps") is not None:
                arb["best_net_bps"] = val["best_net_bps"]
                arb["regime"] = val.get("regime") or arb.get("regime")
                best = val.get("best") or {}
                if best.get("pair"):
                    arb["head_pair"] = best.get("pair")
                    arb["head_route"] = f"{best.get('buy_venue')}→{best.get('sell_venue')}"
    except Exception:
        pass
    lines = [
        f"# Learning scoreboard — {iso()}",
        "",
        "## Meme paper",
        f"- Equity cash={book.get('cash_usdc')} open={len(book.get('open') or [])} "
        f"net_pnl={st.get('net_pnl_usdc')} trades={trades} win_rate={wr:.0f}%",
        "",
        "### Open",
    ]
    for p in book.get("open") or []:
        lines.append(
            f"- {p.get('symbol')} {p.get('chain')} phase={p.get('phase')} mult={p.get('mult')} peak={p.get('peak_mult')} "
            f"m5={(p.get('velocity') or {}).get('m5_pct')} bs={(p.get('velocity') or {}).get('buy_sell_m5')} "
            f"age={p.get('age_h')}h score={p.get('entry_score')}"
        )
    if not book.get("open"):
        lines.append("- (none)")
    lines += ["", "### Recent closes"]
    for c in (book.get("closed") or [])[-8:]:
        lines.append(
            f"- {c.get('symbol')} {c.get('exit_reason')} pnl={c.get('pnl_usdc')} "
            f"peak={c.get('peak_mult')} pattern={c.get('pattern')}"
        )
    lines += [
        "",
        "## Arb regime",
        f"- best_net_bps={arb.get('best_net_bps')} tradeable={arb.get('tradeable_n')} "
        f"mode={arb.get('mode')} equity={arb.get('equity')}",
        f"- Dislocation if best_net_bps > -5 (H-ARB-1) — current: "
        f"{'WATCH_EDGE' if (arb.get('best_net_bps') is not None and arb['best_net_bps'] > -5) else 'CALM'}",
    ]
    if funnel:
        lines += [
            "",
            "## Funnel (candidate stream)",
            f"- queued={funnel.get('queued', 0)} skipped={funnel.get('skipped', 0)} "
            f"watchlist_n={funnel.get('watchlist_n', 0)}",
        ]
    lines += [
        "",
        "## Next reevaluation asks",
        "- Are trail/scale exits improving peak capture vs raw stop_loss?",
        "- Is entry_score correlating with positive closes?",
        "- Any long-tail arb net_bps > 0 this window?",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    # Also hot KV
    try:
        import importlib.util

        mem_path = Path("/data/moneytree-src/scripts/crypto_alpha_memory.py")
        spec = importlib.util.spec_from_file_location("crypto_alpha_memory", mem_path)
        cam = importlib.util.module_from_spec(spec)
        assert spec.loader
        spec.loader.exec_module(cam)
        cam.HotStore().put(
            "learning",
            "scoreboard",
            {
                "ts": iso(),
                "meme_net": st.get("net_pnl_usdc"),
                "trades": trades,
                "win_rate": wr,
                "arb_best_net": arb.get("best_net_bps"),
                "open_n": len(book.get("open") or []),
            },
            ttl_s=3600,
        )
    except Exception:
        pass


def patch_memory_last_cycle(sense: Dict[str, Any]) -> None:
    """Update MEMORY.md Last cycle + SSOT reconcile + timestamp."""
    if not MEMORY.exists():
        return
    text = MEMORY.read_text()
    ts = iso()
    arb = sense.get("arb") or {}
    meme = sense.get("meme") or {}

    # SSOT reconcile block — prevents narrative drift ("NOT SHIPPED" when code shipped)
    control_path = ROOT / "control.json"
    health_path = ROOT / "hot" / "health.json"
    manifest_path = Path("/data/state/treasury/wallet-manifest.json")
    live_cfg_path = ROOT / "live" / "config.json"
    reconcile_lines = ["## SSOT reconcile (auto — sense layer)", "", f"- **Synced at**: {ts}"]
    try:
        import crypto_alpha_rules as cr

        policy = cr.load_active_policy(force=True)
        reconcile_lines.append(f"- **Policy hash**: `{cr.policy_hash_short(policy.document, 12)}`")
        reconcile_lines.append("- **U-050/U-051/U-054**: SHIPPED in `crypto_alpha_rules.py` (code gates active)")
    except Exception as e:
        reconcile_lines.append(f"- **Policy**: read error ({e})")
    try:
        if control_path.is_file():
            c = json.loads(control_path.read_text())
            reconcile_lines.append(
                f"- **control.json**: entries={c.get('entries_enabled')} reason=`{c.get('reason')}` "
                f"@ `{control_path}`"
            )
    except Exception:
        pass
    try:
        if health_path.is_file():
            h = json.loads(health_path.read_text())
            reconcile_lines.append(
                f"- **health.json** @ `{health_path}` ts={h.get('ts')} "
                f"entries={h.get('entries_enabled')} target_reset={h.get('target_reset_at')}"
            )
    except Exception:
        pass
    try:
        if live_cfg_path.is_file():
            lc = json.loads(live_cfg_path.read_text())
            reconcile_lines.append(
                f"- **live/config.json**: mode={lc.get('mode')} halted={lc.get('halted')} "
                f"@ `{live_cfg_path}`"
            )
    except Exception:
        pass
    try:
        if manifest_path.is_file():
            m = json.loads(manifest_path.read_text())
            sol = (m.get("wallets") or {}).get("solana_scout") or {}
            reconcile_lines.append(
                f"- **Solana manifest**: {sol.get('balance_sol')} SOL refreshed={sol.get('refreshed_at')} "
                f"@ `{manifest_path}`"
            )
    except Exception:
        pass
    reconcile_block = "\n".join(reconcile_lines) + "\n"

    block = (
        f"## Last cycle\n\n"
        f"- **Sense at**: {ts}\n"
        f"- **Arb mode**: {arb.get('mode')} equity={arb.get('equity')} "
        f"tradeable={arb.get('tradeable_n')} best_net_bps={arb.get('best_net_bps')}\n"
        f"- **Meme paper**: open={meme.get('open_n')} cash={meme.get('cash')} "
        f"net_pnl={meme.get('net_pnl')} events={meme.get('events_n')}\n"
        f"- **Boosts seen**: {sense.get('boosts_n')} | profiles={sense.get('profiles_n')}\n"
        f"- **Top meme candidates**: {', '.join(sense.get('top_candidates') or []) or '—'}\n"
        f"- **Auto note**: sense layer updated structured memory; LLM agent must refine lessons + next actions.\n"
    )
    if "## SSOT reconcile" in text:
        text = re.sub(
            r"## SSOT reconcile \(auto — sense layer\)\n.*?(?=\n## Last cycle|\n## Next actions|\Z)",
            reconcile_block + "\n",
            text,
            count=1,
            flags=re.S,
        )
    else:
        # Insert reconcile before Last cycle
        if "## Last cycle" in text:
            text = text.replace("## Last cycle", reconcile_block + "\n## Last cycle", 1)
        else:
            text += "\n" + reconcile_block
    if "## Last cycle" in text:
        text = re.sub(
            r"## Last cycle\n.*?(?=\n## Next actions|\n## Capital|\Z)",
            block + "\n",
            text,
            count=1,
            flags=re.S,
        )
    else:
        text += "\n" + block
    # bump header timestamp
    text = re.sub(
        r"\*\*Last updated\*\*:.*",
        f"**Last updated**: {ts} (sense)",
        text,
        count=1,
    )
    # prune soft: if > 160 lines, keep head structure — agent does harder prune
    lines = text.splitlines()
    if len(lines) > 160:
        text = "\n".join(lines[:160]) + "\n\n_…truncated for length; full history in lessons.jsonl / run-log.jsonl_\n"
    MEMORY.write_text(text if text.endswith("\n") else text + "\n")


def main() -> int:
    ROOT.mkdir(parents=True, exist_ok=True)
    boosts_raw = dexscreener_boosts()
    profiles = dexscreener_profiles()

    arb_summary: Dict[str, Any] = {}
    if ARB_LATEST.exists():
        try:
            a = json.loads(ARB_LATEST.read_text())
            watch = [w for w in (a.get("best_watch") or a.get("top_opportunities") or []) if not w.get("suspect_stale")]
            best_net = watch[0]["net_bps"] if watch else None
            regime = a.get("regime") or {}
            # Prefer fresh arb report regime over stale Redis mirror (was showing -2.6 while OP +37.57 @1000)
            report_best = regime.get("best_net_bps")
            if report_best is not None:
                best_net = report_best
            arb_summary = {
                "mode": a.get("mode"),
                "equity": (a.get("state") or {}).get("equity_usdc"),
                "tradeable_n": a.get("opportunities_n"),
                "best_net_bps": best_net if best_net is not None else regime.get("best_net_bps"),
                "proven": a.get("proven"),
                "regime": regime.get("regime"),
            }
        except Exception as e:
            arb_summary = {"error": str(e)}
    # Prefer live Redis regime if present
    try:
        import importlib.util
        from pathlib import Path as _P

        mem_path = _P("/data/moneytree-src/scripts/crypto_alpha_memory.py")
        spec = importlib.util.spec_from_file_location("crypto_alpha_memory", mem_path)
        cam = importlib.util.module_from_spec(spec)
        assert spec.loader
        spec.loader.exec_module(cam)
        rr = cam.HotStore().get("arb", "regime")
        if isinstance(rr, dict) and rr.get("best_net_bps") is not None:
            if arb_summary.get("best_net_bps") is None:
                arb_summary["best_net_bps"] = rr["best_net_bps"]
                arb_summary["regime"] = rr.get("regime")
    except Exception:
        pass
    # U-048: regime.json wins over stale sense/Redis mirror for compact head
    try:
        regime_path = ROOT / "hot" / "arb" / "regime.json"
        if regime_path.exists():
            rdoc = json.loads(regime_path.read_text())
            val = rdoc.get("value") if isinstance(rdoc.get("value"), dict) else rdoc
            if isinstance(val, dict) and val.get("best_net_bps") is not None:
                arb_summary["best_net_bps"] = val["best_net_bps"]
                arb_summary["regime"] = val.get("regime") or arb_summary.get("regime")
                best = val.get("best") or {}
                if best.get("pair"):
                    arb_summary["head_pair"] = best.get("pair")
                    arb_summary["head_route"] = (
                        f"{best.get('buy_venue')}→{best.get('sell_venue')}"
                    )
    except Exception:
        pass

    book = load_meme_book()
    book_snapshot = json.loads(json.dumps(book))
    events: List[Dict[str, Any]] = []
    seen = set()
    boosts_norm = []
    for b in boosts_raw:
        n = normalize_boost(b)
        if not n:
            continue
        k = (n["chain"], n["token"])
        if k in seen:
            continue
        seen.add(k)
        boosts_norm.append(n)
    # Discovery only — entries/exits run in crypto-alpha-mark.py (sole writer).
    PENDING = ROOT / "hot" / "pending-boosts.json"
    funnel_stats = {"queued": 0, "skipped": 0, "watchlist_n": 0}
    candidate_rows: List[Dict[str, Any]] = []
    try:
        import crypto_alpha_io as caio
        import crypto_alpha_rules as cr

        policy = cr.load_active_policy()
        candidate_rows = maybe_open_from_boosts(
            book_snapshot,
            boosts_raw,
            [],
            decisions_only=True,
            rules_hash=policy.policy_hash,
        )
        funnel_stats["queued"] = len(candidate_rows)
        wl_path = ROOT / "paper" / "watchlist.json"
        if wl_path.exists():
            try:
                wl = json.loads(wl_path.read_text())
                funnel_stats["watchlist_n"] = len(wl.get("items") or [])
            except Exception:
                pass
        stream = ROOT / "paper" / "candidate-decisions.jsonl"
        stream_lock = caio.locks_dir(ROOT) / "candidate-stream.lock"
        for row in candidate_rows:
            caio.append_jsonl_locked(stream, row, stream_lock)
        caio.atomic_write_json(
            PENDING,
            {"ts": iso(), "boosts_raw": boosts_raw, "boosts_n": len(boosts_norm)},
        )
    except Exception as ex:
        PENDING.parent.mkdir(parents=True, exist_ok=True)
        PENDING.write_text(
            json.dumps(
                {"ts": iso(), "boosts_raw": boosts_raw, "boosts_n": len(boosts_norm), "error": str(ex)},
                indent=2,
            )
            + "\n"
        )
    runtime = {
        "ts": iso(),
        "sense_bucket": now().strftime("%Y%m%d%H") + str(now().minute // 5),
        "boosts_n": len(boosts_norm),
        "candidates_queued": funnel_stats["queued"],
        "book_open_n": len(book_snapshot.get("open") or []),
    }
    try:
        import crypto_alpha_io as caio

        caio.atomic_write_json(ROOT / "hot" / "runtime-manifest.json", runtime)
        caio.atomic_write_json(ROOT / "hot" / "sense-funnel.json", {**runtime, **funnel_stats})
    except Exception:
        pass
    # Do not mutate book, adapt, or save here.

    top_candidates = []
    for b in boosts_norm[:8]:
        top_candidates.append(f"{b['chain']}:{b['token'][:8]}")

    sense = {
        "ts": iso(),
        "boosts_n": len(boosts_norm),
        "profiles_n": len(profiles),
        "top_candidates": top_candidates,
        "boosts_sample": boosts_norm[:12],
        "arb": arb_summary,
        "meme": {
            "open_n": len(book_snapshot.get("open") or []),
            "cash": book_snapshot.get("cash_usdc"),
            "net_pnl": (book_snapshot.get("stats") or {}).get("net_pnl_usdc"),
            "trades": (book_snapshot.get("stats") or {}).get("trades"),
            "events_n": len(events),
            "events": events[:10],
            "open": book_snapshot.get("open") or [],
        },
        "paths": {
            "memory": str(MEMORY),
            "lessons": str(LESSONS),
            "meme_book": str(MEME_BOOK),
            "tried_untried": str(TRIED),
        },
    }
    SENSE.write_text(json.dumps(sense, indent=2) + "\n")
    write_learning_scoreboard(sense, book_snapshot, funnel=funnel_stats)
    # Tiered memory: hot KV + warm sqlite + compact market-state for Composer
    try:
        import importlib.util
        mem_path = Path("/data/moneytree-src/scripts/crypto_alpha_memory.py")
        spec = importlib.util.spec_from_file_location("crypto_alpha_memory", mem_path)
        cam = importlib.util.module_from_spec(spec)
        assert spec.loader
        spec.loader.exec_module(cam)
        warm = cam.WarmStore()
        for ev in events:
            kind = "meme_open" if ev.get("type") == "open" else ("meme_close" if ev.get("type") == "close" else "sense")
            warm.add_lesson(
                kind=kind,
                summary=f"{ev.get('type')} {ev.get('symbol')} {ev.get('pattern') or ev.get('exit_reason')}",
                pattern=str(ev.get("pattern") or ev.get("exit_reason") or ""),
                chain=str(ev.get("chain") or ""),
                pnl_usdc=float(ev.get("pnl_usdc") or 0),
                payload=ev,
            )
            if ev.get("type") == "close" and float(ev.get("pnl_usdc") or 0) < 0:
                opp = cam.make_opportunity(
                    chain_type="SOLANA" if (ev.get("chain") or "").startswith("sol") else "EVM",
                    opportunity_type="MEME_SCALP",
                    liquidity_metric={"liq_usd": ev.get("liq_usd") or ev.get("liq_usd_at_entry")},
                    execution_overhead={},
                    net_yield_usd=float(ev.get("pnl_usdc") or 0),
                    hunter_safe=False,
                    prey_risk="high" if "thin" in str(ev.get("pattern") or "") else "low",
                    symbol=ev.get("symbol"),
                )
                warm.record_failure(str(ev.get("exit_reason") or "loss"), opp, ev)
        # Hot: latest opportunities sample
        hot = cam.HotStore()
        hot.put("sense", "latest", sense)
        hot.put("meme", "book_meta", {"open_n": sense["meme"]["open_n"], "cash": sense["meme"]["cash"]})
        cam.compact_market_state(sense=sense, warm=warm)
    except Exception as e:
        lesson("memory_tier_error", str(e))

    append_jsonl(RUN_LOG, {"ts": iso(), "type": "sense", "summary": {
        "boosts_n": sense["boosts_n"],
        "meme_open": sense["meme"]["open_n"],
        "arb_best_net": arb_summary.get("best_net_bps"),
        "events_n": len(events),
    }})
    patch_memory_last_cycle(sense)
    print(json.dumps(sense, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
