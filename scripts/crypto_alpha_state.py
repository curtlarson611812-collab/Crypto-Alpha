#!/usr/bin/env python3
"""Pure/idempotent transitions for book, watchlist, candidate cursor, and journal."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, MutableMapping, Optional, Sequence, Tuple

import crypto_alpha_rules as rules_mod


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def canonical_asset_key(chain: str, token: str, pair_address: str) -> str:
    """Lowercase EVM hex; preserve Solana base58."""
    c = (chain or "").lower()
    if c in ("base", "ethereum", "bsc", "polygon", "arbitrum", "optimism"):
        return f"{c}:{(token or '').lower()}:{(pair_address or '').lower()}"
    return f"{c}:{token}:{pair_address}"


def candidate_event_id(chain: str, token: str, pair_address: str, sense_bucket: str) -> str:
    """Deterministic id for sense-emitted candidate rows (5m bucket dedupe)."""
    raw = f"candidate|{canonical_asset_key(chain, token, pair_address)}|{sense_bucket}"
    return hashlib.sha256(raw.encode()).hexdigest()


def lifecycle_event_id(parent_event_id: str, decision: str, evidence_seq: int) -> str:
    raw = f"{parent_event_id}|{decision}|{evidence_seq}"
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass(frozen=True)
class CandidateEvent:
    event_id: str
    ts: str
    chain: str
    token: str
    pair_address: str
    entry_pattern: str
    features: Mapping[str, Any]
    rules_hash: str
    decision: str = "QUEUE_FOR_WATCH"


def empty_watchlist() -> Dict[str, Any]:
    return {"schema_version": "1.0", "items": []}


def empty_engine_state() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "candidate_stream_offset": 0,
        "processed_event_ids": [],
        "processed_event_ids_max": 5000,
    }


def empty_entry_journal() -> Dict[str, Any]:
    return {"schema_version": "1.0", "records": []}


def _trim_processed(engine: MutableMapping[str, Any]) -> None:
    ids = list(engine.get("processed_event_ids") or [])
    cap = int(engine.get("processed_event_ids_max") or 5000)
    if len(ids) > cap:
        engine["processed_event_ids"] = ids[-cap:]


def apply_candidate_events(
    engine: Dict[str, Any],
    watchlist: Dict[str, Any],
    rows: Sequence[CandidateEvent],
    rules: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    """Upsert unseen eligible candidates; event_id makes replay idempotent."""
    logs: List[Dict[str, Any]] = []
    processed = set(engine.get("processed_event_ids") or [])
    items: List[Dict[str, Any]] = list(watchlist.get("items") or [])
    by_key = {it.get("asset_key"): it for it in items if it.get("asset_key")}
    ttl_min = int(rules.get("watchlist_ttl_min") or 15)
    required = int(rules.get("persistence_marks_required") or 3)
    max_items = int(rules.get("max_watchlist_items") or 20)
    allowed_phases = set(rules.get("hard_entry_phases_allowed") or ["FAUCET_ON"])

    for row in rows:
        if row.event_id in processed:
            continue
        phase = str(row.features.get("phase") or row.features.get("entry_phase") or "")
        vel_feat = row.features.get("velocity") if isinstance(row.features.get("velocity"), dict) else row.features
        gate = rules_mod.faucet_hard_gate_veto(vel_feat, rules)
        if row.entry_pattern == "boost_faucet" and phase == "FAUCET_ON" and gate:
            logs.append(
                {
                    "event_id": row.event_id,
                    "decision": "SKIP",
                    "vetoes": [gate],
                }
            )
            processed.add(row.event_id)
            continue
        uq = rules_mod.faucet_entry_quality_veto(
            vel_feat,
            entry_score=float(row.features.get("entry_score") or 0),
            boost_amount=row.features.get("boost_amount"),
            entry_pattern=row.entry_pattern,
        )
        if uq:
            logs.append({"event_id": row.event_id, "decision": "SKIP", "vetoes": [uq]})
            processed.add(row.event_id)
            continue
        if phase and phase not in allowed_phases and row.decision == "QUEUE_FOR_WATCH":
            logs.append(
                {
                    "event_id": row.event_id,
                    "decision": "SKIP",
                    "vetoes": ["HARD_PHASE_VETO"],
                    "phase": phase,
                }
            )
            processed.add(row.event_id)
            continue
        asset_key = canonical_asset_key(row.chain, row.token, row.pair_address)
        expires = (_parse_ts(row.ts) + timedelta(minutes=ttl_min)).isoformat()
        wl_id = f"WL-{row.event_id[:16]}"
        existing = by_key.get(asset_key)
        if existing and existing.get("rules_hash") != row.rules_hash:
            logs.append({"event_id": row.event_id, "decision": "SKIP", "vetoes": ["POLICY_HASH_MISMATCH"]})
            processed.add(row.event_id)
            continue
        if not existing:
            if len(items) >= max_items:
                logs.append({"event_id": row.event_id, "decision": "SKIP", "vetoes": ["WATCHLIST_FULL"]})
                processed.add(row.event_id)
                continue
            existing = {
                "id": wl_id,
                "parent_event_id": row.event_id,
                "asset_key": asset_key,
                "token": row.token,
                "symbol": row.features.get("symbol") or "?",
                "chain": row.chain,
                "pair_address": row.pair_address,
                "entry_pattern": row.entry_pattern,
                "entry_score": float(row.features.get("entry_score") or 0),
                "entry_features": dict(row.features),
                "first_seen_at": row.ts,
                "last_mark_at": row.ts,
                "evidence": [],
                "consecutive_faucet_marks": 0,
                "required_marks": required,
                "valid_failure_streak": 0,
                "expires_at": expires,
                "rules_hash": row.rules_hash,
            }
            items.append(existing)
            by_key[asset_key] = existing
        else:
            existing["entry_features"].update(dict(row.features))
            existing["last_mark_at"] = row.ts
            if _parse_ts(expires) > _parse_ts(existing.get("expires_at") or row.ts):
                existing["expires_at"] = expires
        logs.append({"event_id": row.event_id, "decision": "WATCHLIST_UPSERT", "watchlist_id": existing["id"]})
        processed.add(row.event_id)

    watchlist["items"] = items
    engine["processed_event_ids"] = sorted(processed)
    _trim_processed(engine)
    return logs


def _evidence_accepted(
    sample: Dict[str, Any],
    prev_accepted: Optional[Dict[str, Any]],
    rules: Mapping[str, Any],
) -> Tuple[bool, str]:
    """Mark-loop persistence sample (not sense discovery)."""
    if sample.get("degraded"):
        return False, "API_DEGRADED"
    phase = str(sample.get("phase") or "")
    if phase != "FAUCET_ON":
        return False, "NOT_FAUCET"
    try:
        m5 = float(sample.get("m5_pct") or 0)
        bs = float(sample.get("buy_sell_m5") or 0)
        buys = float(sample.get("buys_m5") or 0)
    except (TypeError, ValueError):
        return False, "BAD_METRICS"
    if m5 < 1.0 or bs < 1.1 or buys < 3:
        return False, "FLOW_FLOOR"
    gate = rules_mod.faucet_hard_gate_veto(sample, rules)
    if gate:
        return False, gate
    if prev_accepted:
        try:
            t0 = _parse_ts(prev_accepted["observed_at"])
            t1 = _parse_ts(sample["observed_at"])
            if (t1 - t0).total_seconds() < 45:
                return False, "TOO_SOON"
            prev_buys = float(prev_accepted.get("buys_m5") or 0)
            prev_vol = float(prev_accepted.get("vol_m5") or 0)
            cur_buys = float(sample.get("buys_m5") or 0)
            cur_vol = float(sample.get("vol_m5") or 0)
            if prev_buys > 0 and cur_buys < prev_buys * 0.5:
                return False, "FLOW_COLLAPSE"
            if prev_vol > 0 and cur_vol < prev_vol * 0.5:
                return False, "VOL_COLLAPSE"
        except Exception:
            return False, "TS_PARSE"
    return True, "OK"


@dataclass(frozen=True)
class MarketSnapshot:
    chain: str
    pair_address: str
    observed_at: str
    price_usd: Optional[float]
    liq_usd: Optional[float]
    velocity: Mapping[str, Any]
    source_age_ms: Optional[int] = None
    degraded: bool = False


def apply_market_snapshots(
    book: Dict[str, Any],
    watchlist: Dict[str, Any],
    snapshots: Sequence[MarketSnapshot],
    rules: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    """Update watchlist persistence from fresh snapshots; no book opens here."""
    logs: List[Dict[str, Any]] = []
    now = _iso_now()
    snap_by_pair = {(s.chain, s.pair_address): s for s in snapshots}
    items: List[Dict[str, Any]] = []
    for item in watchlist.get("items") or []:
        exp = item.get("expires_at")
        if exp and _parse_ts(exp) < _parse_ts(now):
            logs.append({"watchlist_id": item.get("id"), "decision": "WATCHLIST_EXPIRED"})
            continue
        key = (item.get("chain"), item.get("pair_address"))
        snap = snap_by_pair.get(key)
        if not snap:
            items.append(item)
            continue
        vel = snap.velocity or {}
        sample = {
            "observed_at": snap.observed_at,
            "sample_kind": "mark",
            "phase": vel.get("phase"),
            "m5_pct": vel.get("m5_pct"),
            "h1_pct": vel.get("h1_pct"),
            "pair_age_min": vel.get("pair_age_min"),
            "buy_sell_m5": vel.get("buy_sell_m5"),
            "buys_m5": vel.get("buys_m5"),
            "vol_m5": vel.get("vol_m5"),
            "accepted": False,
            "degraded": snap.degraded,
        }
        evidence: List[Dict[str, Any]] = list(item.get("evidence") or [])
        prev_acc = next((e for e in reversed(evidence) if e.get("accepted")), None)
        ok, reason = _evidence_accepted(sample, prev_acc, rules)
        if ok:
            sample["accepted"] = True
            item["consecutive_faucet_marks"] = int(item.get("consecutive_faucet_marks") or 0) + 1
            item["valid_failure_streak"] = 0
        elif reason not in ("API_DEGRADED", "TOO_SOON"):
            item["consecutive_faucet_marks"] = 0
            item["valid_failure_streak"] = int(item.get("valid_failure_streak") or 0) + 1
        evidence.append(sample)
        item["evidence"] = evidence[-10:]
        item["last_mark_at"] = snap.observed_at
        item["last_price_usd"] = snap.price_usd
        item["last_liq_usd"] = snap.liq_usd
        item["last_velocity"] = dict(vel)
        if int(item.get("valid_failure_streak") or 0) >= 2:
            logs.append({"watchlist_id": item.get("id"), "decision": "WATCHLIST_DECAY", "reason": reason})
            continue
        items.append(item)
    watchlist["items"] = items
    return logs


def open_position_from_watch(
    book: Dict[str, Any],
    item: Dict[str, Any],
    snap: MarketSnapshot,
    rules: Mapping[str, Any],
    policy_meta: Mapping[str, Any],
) -> Optional[Dict[str, Any]]:
    """Debit cash and append open position (pure; caller holds lock)."""
    max_pos = int(book.get("max_positions") or rules.get("max_positions") or 5)
    max_size = float(book.get("max_per_position_usdc") or rules.get("max_per_position_usdc") or 50)
    min_liq = float(rules.get("min_liq_usd") or 5000)
    if len(book.get("open") or []) >= max_pos:
        return None
    cash = float(book.get("cash_usdc") or 0)
    if cash < 10:
        return None
    px = float(snap.price_usd or 0)
    liq = float(snap.liq_usd or 0)
    if px <= 0 or liq < min_liq:
        return None
    sc = float(item.get("entry_score") or 0)
    frac = min(1.0, max(0.4, (sc - 3.5) / 3.0))
    size = round(min(max_size, cash * 0.25, max_size * frac), 2)
    if size < 10:
        return None
    vel = dict(snap.velocity or {})
    gate = rules_mod.faucet_hard_gate_veto(vel, rules)
    if gate and str(item.get("entry_pattern") or "") == "boost_faucet":
        return None
    feat = item.get("entry_features") if isinstance(item.get("entry_features"), dict) else {}
    uq = rules_mod.faucet_entry_quality_veto(
        vel,
        entry_score=sc,
        boost_amount=feat.get("boost_amount"),
        entry_pattern=str(item.get("entry_pattern") or "boost_faucet"),
    )
    if uq:
        return None
    can_open, _ = rules_mod.paper_cycle_can_open(book, rules)
    if not can_open:
        return None
    pattern = str(item.get("entry_pattern") or "boost_scored")
    parent = str(item.get("parent_event_id") or "")
    pos = {
        "id": f"MEME-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{item.get('token', '')[:6]}",
        "chain": item.get("chain"),
        "token": item.get("token"),
        "pair_address": item.get("pair_address"),
        "symbol": item.get("symbol") or "?",
        "entry_px": px,
        "size_usdc": size,
        "opened_at": snap.observed_at,
        "pilot_id": book.get("pilot_id"),
        "pattern": pattern,
        "entry_pattern": pattern,
        "path_events": [],
        "liq_usd_at_entry": liq,
        "entry_score": sc,
        "entry_phase": vel.get("phase"),
        "entry_velocity": vel,
        "entry_features": dict(item.get("entry_features") or {}),
        "entry_event_id": parent,
        "entry_policy_hash": policy_meta.get("policy_hash"),
        "entry_policy_id": policy_meta.get("policy_id"),
        "peak_mult": 1.0,
        "scaled_out": False,
        "mid_scaled_out": False,
        "entry_size_usdc": size,
    }
    book["cash_usdc"] = cash - size
    book.setdefault("open", []).append(pos)
    rules_mod.record_cycle_open(book)
    return {"type": "open", **pos}


def process_watchlist_opens(
    book: Dict[str, Any],
    watchlist: Dict[str, Any],
    snapshots: Sequence[MarketSnapshot],
    rules: Mapping[str, Any],
    policy_meta: Mapping[str, Any],
    *,
    max_new: int,
) -> List[Dict[str, Any]]:
    """Open from items meeting K persistence; remove item on success."""
    events: List[Dict[str, Any]] = []
    snap_by_pair = {(s.chain, s.pair_address): s for s in snapshots}
    opened = 0
    can_cycle, _cycle_reason = rules_mod.paper_cycle_can_open(book, rules)
    if not can_cycle:
        return events
    max_cycle = int(rules.get("max_new_per_cycle") or 1)
    # Per-mark cap still applies but cannot exceed remaining 48h-cycle budget.
    max_new = min(max_new, max(0, max_cycle - rules_mod.cycle_new_opens(book)))
    if max_new <= 0:
        return events
    required_default = int(rules.get("persistence_marks_required") or 3)
    kept: List[Dict[str, Any]] = []
    for item in sorted(
        watchlist.get("items") or [],
        key=lambda it: (-float(it.get("entry_score") or 0), str(it.get("first_seen_at") or "")),
    ):
        req = int(item.get("required_marks") or required_default)
        if int(item.get("consecutive_faucet_marks") or 0) < req:
            kept.append(item)
            continue
        if opened >= max_new:
            kept.append(item)
            continue
        key = (item.get("chain"), item.get("pair_address"))
        snap = snap_by_pair.get(key)
        if not snap:
            kept.append(item)
            continue
        vel = dict(snap.velocity or {})
        gate = rules_mod.faucet_hard_gate_veto(vel, rules)
        if gate and str(item.get("entry_pattern") or "") == "boost_faucet":
            events.append(
                {
                    "type": "watchlist_veto",
                    "watchlist_id": item.get("id"),
                    "symbol": item.get("symbol"),
                    "reason": gate,
                }
            )
            continue
        feat = item.get("entry_features") if isinstance(item.get("entry_features"), dict) else {}
        uq = rules_mod.faucet_entry_quality_veto(
            vel,
            entry_score=float(item.get("entry_score") or 0),
            boost_amount=feat.get("boost_amount"),
            entry_pattern=str(item.get("entry_pattern") or "boost_faucet"),
        )
        if uq:
            events.append(
                {
                    "type": "watchlist_veto",
                    "watchlist_id": item.get("id"),
                    "symbol": item.get("symbol"),
                    "reason": uq,
                }
            )
            continue
        ev = open_position_from_watch(book, item, snap, rules, policy_meta)
        if ev:
            events.append(ev)
            opened += 1
        else:
            kept.append(item)
    watchlist["items"] = kept
    return events


def reconcile_entry_commits(
    book: Dict[str, Any],
    watchlist: Dict[str, Any],
    journal: Dict[str, Any],
) -> List[str]:
    """Repair crash between book commit and watchlist removal."""
    notes: List[str] = []
    records = list(journal.get("records") or [])
    open_ids = {p.get("entry_event_id") for p in book.get("open") or []}
    for rec in records:
        if rec.get("status") != "prepared":
            continue
        eid = rec.get("entry_event_id")
        if eid in open_ids:
            rec["status"] = "committed"
            notes.append(f"promoted_prepared:{eid}")
        else:
            # Stale prepare — restore cash if double-debit suspected
            notes.append(f"stale_prepared:{eid}")
            rec["status"] = "aborted"
    journal["records"] = records
    # Drop watchlist rows whose parent already opened
    wl_items = []
    for it in watchlist.get("items") or []:
        if it.get("parent_event_id") in open_ids:
            notes.append(f"watchlist_cleanup:{it.get('id')}")
            continue
        wl_items.append(it)
    watchlist["items"] = wl_items
    return notes


def stage_entry_journal_prepare(
    journal: Dict[str, Any],
    entry_event_id: str,
    before_cash: float,
    size: float,
) -> None:
    journal.setdefault("records", []).append(
        {
            "entry_event_id": entry_event_id,
            "status": "prepared",
            "before_cash": before_cash,
            "size": size,
            "ts": _iso_now(),
        }
    )


def decision_row_from_candidate(
    *,
    event_id: str,
    ts: str,
    chain: str,
    token: str,
    pair_address: str,
    symbol: str,
    entry_pattern: str,
    entry_score: float,
    phase: str,
    liq_usd: float,
    rules_hash: str,
    decision: str,
    vetoes: Optional[List[str]] = None,
    features: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    feat = dict(features or {})
    feat.update(
        {
            "symbol": symbol,
            "phase": phase,
            "entry_score": entry_score,
            "liq_usd": liq_usd,
        }
    )
    return {
        "schema_version": "1.0",
        "event_id": event_id,
        "ts": ts,
        "chain": chain,
        "token": token,
        "pair_address": pair_address,
        "entry_pattern": entry_pattern,
        "decision": decision,
        "vetoes": vetoes or [],
        "features": feat,
        "rules_hash": rules_hash,
    }
