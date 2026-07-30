"""Aggregate crypto-alpha paper + live state for dashboard live ledger."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Allow importing live module for fresh wallet balances when dashboard runs on host
_SCRIPTS = Path("/data/moneytree-src/scripts")
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

KNOWLEDGE = Path("/data/state/knowledge/crypto-alpha")
PAPER_BOOK = KNOWLEDGE / "paper" / "meme-book.json"
LIVE_BOOK = KNOWLEDGE / "live" / "meme-book.json"
LIVE_CONFIG = KNOWLEDGE / "live" / "config.json"
LIVE_MONITOR = KNOWLEDGE / "live" / "monitor.json"
TRADE_LOG = KNOWLEDGE / "live" / "trade-log.jsonl"
CYCLE_MANIFEST = KNOWLEDGE / "paper" / "cycle-manifest.json"
PILOTS_MANIFEST = KNOWLEDGE / "paper" / "pilots" / "manifest.json"
FUNNEL_TELEMETRY = KNOWLEDGE / "paper" / "pilots" / "funnel-telemetry.jsonl"
CANDIDATE_STREAM = KNOWLEDGE / "paper" / "candidate-decisions.jsonl"
SENSE_FUNNEL = KNOWLEDGE / "hot" / "sense-funnel.json"
WALLET_MANIFEST = Path("/data/state/treasury/wallet-manifest.json")
WALLET_BASELINES = KNOWLEDGE / "live" / "wallet-baselines.json"
WALLET_SNAPSHOTS = KNOWLEDGE / "live" / "wallet-snapshots.jsonl"
WALLET_CACHE = KNOWLEDGE / "live" / "wallet-cache.json"
VELOCITY_DIR = KNOWLEDGE / "hot" / "velocity"


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default if default is not None else {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default if default is not None else {}


def _tail_jsonl(path: Path, n: int = 50) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    out: List[Dict[str, Any]] = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def _fmt_val(v: Any) -> str:
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        if abs(v) >= 1000 or (abs(v) < 0.0001 and v != 0):
            return f"{v:.6g}"
        return f"{v:.4f}".rstrip("0").rstrip(".") or "0"
    if isinstance(v, dict):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) if v else "—"
    return str(v)


def _field_group(title: str, fields: List[Tuple[str, Any]]) -> Dict[str, Any]:
    """One framed text group: label → value rows."""
    rows = [{"key": k, "value": _fmt_val(v)} for k, v in fields if v is not None]
    return {"title": title, "rows": rows}


def _velocity_fields(prefix: str, vel: Optional[Dict[str, Any]]) -> List[Tuple[str, Any]]:
    if not vel:
        return []
    return [
        (f"{prefix} phase", vel.get("phase")),
        (f"{prefix} m5_pct", vel.get("m5_pct")),
        (f"{prefix} h1_pct", vel.get("h1_pct")),
        (f"{prefix} vol_m5", vel.get("vol_m5")),
        (f"{prefix} vol_h1", vel.get("vol_h1")),
        (f"{prefix} buys_m5", vel.get("buys_m5")),
        (f"{prefix} sells_m5", vel.get("sells_m5")),
        (f"{prefix} buy_sell_m5", vel.get("buy_sell_m5")),
        (f"{prefix} pair_age_min", vel.get("pair_age_min")),
    ]


def _velocity_snapshot(symbol: str, token: str) -> Optional[Dict[str, Any]]:
    """Hot velocity cache file keyed by SYMBOL-tokenSuffix."""
    suffix = (token or "")[-6:] if token else ""
    if not suffix:
        return None
    path = VELOCITY_DIR / f"{symbol}-{suffix}.json"
    doc = _load_json(path, None)
    if not doc:
        return None
    return doc.get("value") or doc


def _live_by_paper_id(live_book: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for pos in (live_book.get("open") or []) + (live_book.get("closed") or []):
        pid = str(pos.get("paper_id") or "")
        if pid:
            out[pid] = pos
    return out


def _trade_log_by_paper(trade_log: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for ev in trade_log:
        pid = str(ev.get("paper_id") or "")
        if pid:
            out.setdefault(pid, []).append(ev)
    return out


def _build_trade_card(
    paper: Dict[str, Any],
    *,
    live_map: Dict[str, Dict[str, Any]],
    log_map: Dict[str, List[Dict[str, Any]]],
    status: str,
) -> Dict[str, Any]:
    pid = str(paper.get("id") or "")
    symbol = str(paper.get("symbol") or "?")
    live = live_map.get(pid)
    snap = _velocity_snapshot(symbol, str(paper.get("token") or ""))
    logs = log_map.get(pid) or []

    groups: List[Dict[str, Any]] = []

    groups.append(_field_group("Identity", [
        ("paper_id", pid),
        ("symbol", symbol),
        ("chain", paper.get("chain")),
        ("token", paper.get("token")),
        ("pair_address", paper.get("pair_address")),
        ("status", status),
    ]))

    groups.append(_field_group("Entry trigger", [
        ("opened_at", paper.get("opened_at")),
        ("entry_px", paper.get("entry_px")),
        ("size_usdc", paper.get("size_usdc")),
        ("pattern", paper.get("pattern")),
        ("entry_pattern", paper.get("entry_pattern")),
        ("path_events", paper.get("path_events")),
        ("entry_phase", paper.get("entry_phase")),
        ("entry_score", paper.get("entry_score")),
        ("liq_usd_at_entry", paper.get("liq_usd_at_entry")),
        ("entry_policy_id", paper.get("entry_policy_id")),
        ("entry_policy_hash", (paper.get("entry_policy_hash") or "")[:16] + "…"),
        ("entry_event_id", (paper.get("entry_event_id") or "")[:16] + "…"),
    ]))

    feat = paper.get("entry_features") or {}
    groups.append(_field_group("Entry features", [
        ("boost_amount", feat.get("boost_amount")),
        ("phase", feat.get("phase")),
        ("entry_score", feat.get("entry_score")),
        ("liq_usd", feat.get("liq_usd")),
    ] + _velocity_fields("feat_vel", feat.get("velocity"))))

    groups.append(_field_group("Entry velocity (at open)", _velocity_fields("entry", paper.get("entry_velocity"))))

    if status == "open":
        groups.append(_field_group("Live mark (paper book)", [
            ("mark_px", paper.get("mark_px")),
            ("mult", paper.get("mult")),
            ("peak_mult", paper.get("peak_mult")),
            ("unrealized_pct", paper.get("unrealized_pct")),
            ("phase", paper.get("phase")),
            ("liq_usd", paper.get("liq_usd")),
            ("scaled_out", paper.get("scaled_out")),
            ("quote_failure_streak", paper.get("quote_failure_streak")),
            ("age_h", paper.get("age_h")),
        ] + _velocity_fields("mark", paper.get("velocity"))))

        if snap:
            groups.append(_field_group("Hot velocity snapshot", [
                ("snapshot_ts", snap.get("ts")),
                ("mult", snap.get("mult")),
            ] + _velocity_fields("hot", snap)))
    else:
        groups.append(_field_group("Exit / close", [
            ("closed_at", paper.get("closed_at")),
            ("exit_px", paper.get("exit_px")),
            ("exit_reason", paper.get("exit_reason")),
            ("pnl_usdc", paper.get("pnl_usdc")),
            ("toxicity_class", paper.get("toxicity_class")),
            ("peak_mult", paper.get("peak_mult")),
            ("mult_at_close", paper.get("mult")),
            ("scaled_out", paper.get("scaled_out")),
        ] + _velocity_fields("exit", paper.get("velocity"))))

    if live:
        groups.append(_field_group("Live execution mirror", [
            ("mirrored", "yes"),
            ("live_opened_at", live.get("opened_at")),
            ("live_closed_at", live.get("closed_at")),
            ("entry_tx", live.get("entry_tx")),
            ("exit_tx", live.get("exit_tx")),
            ("spend_pct", live.get("spend_pct")),
            ("entry_spend", live.get("entry_spend")),
            ("exit_reason (paper)", live.get("exit_reason")),
            ("pnl (live)", live.get("pnl")),
        ]))
    else:
        groups.append(_field_group("Live execution mirror", [
            ("mirrored", "no"),
        ]))

    if logs:
        for i, ev in enumerate(logs):
            groups.append(_field_group(f"Live trade log #{i + 1}", [
                ("ts", ev.get("ts")),
                ("type", ev.get("type")),
                ("status", ev.get("status")),
                ("tx_hash", ev.get("tx_hash")),
                ("confirmed", ev.get("confirmed")),
                ("pnl_sol", ev.get("pnl_sol")),
                ("error", ev.get("error")),
            ]))

    return {
        "paper_id": pid,
        "symbol": symbol,
        "status": status,
        "chain": paper.get("chain"),
        "pattern": paper.get("pattern"),
        "entry_phase": paper.get("entry_phase"),
        "opened_at": paper.get("opened_at"),
        "closed_at": paper.get("closed_at"),
        "mult": paper.get("mult"),
        "pnl_usdc": paper.get("pnl_usdc"),
        "exit_reason": paper.get("exit_reason"),
        "live_mirrored": live is not None,
        "groups": groups,
        "raw_paper": paper,
        "raw_live": live,
    }


def _parse_ts(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None


def _cycle_cutoff(cycle: Dict[str, Any], paper_book: Dict[str, Any]) -> Optional[datetime]:
    """Current paper cycle window start."""
    raw = cycle.get("cycle_started_at") or paper_book.get("started_at")
    return _parse_ts(raw)


def _live_pilot_cutoff(monitor: Dict[str, Any], live_book: Dict[str, Any]) -> Optional[datetime]:
    """Live pilot eval window — earliest of monitor vs live book start."""
    candidates = [_parse_ts(monitor.get("started_at")), _parse_ts(live_book.get("started_at"))]
    valid = [d for d in candidates if d is not None]
    return min(valid) if valid else None


def _in_cycle(pos: Dict[str, Any], cutoff: Optional[datetime]) -> bool:
    if cutoff is None:
        return True
    opened = _parse_ts(pos.get("opened_at"))
    if opened is None:
        return False
    return opened >= cutoff


def _recompute_paper_stats(closed: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Round-trip W/L (one per paper id); net PnL sums every close event (partials included)."""
    by_id: Dict[str, Dict[str, Any]] = {}
    net = 0.0
    for pos in closed:
        pnl = float(pos.get("pnl_usdc") or 0)
        net += pnl
        pid = str(pos.get("id") or "")
        if not pid:
            continue
        cur = by_id.get(pid)
        if cur is None or str(pos.get("closed_at") or "") > str(cur.get("closed_at") or ""):
            by_id[pid] = pos
    wins = losses = 0
    for pos in by_id.values():
        pnl = float(pos.get("pnl_usdc") or 0)
        if pnl >= 0:
            wins += 1
        else:
            losses += 1
    return {"trades": len(by_id), "wins": wins, "losses": losses, "net_pnl_usdc": round(net, 4)}


def _live_closed_pnl_sol(pos: Dict[str, Any]) -> float:
    """Round-trip on-chain PnL including scale-out partials."""
    pnl = pos.get("pnl") or {}
    total = float(pnl.get("sol") or 0) if isinstance(pnl, dict) else 0.0
    partial = pos.get("partial_pnl") or {}
    if isinstance(partial, dict):
        total += float(partial.get("sol") or 0)
    return total


def _live_final_pnl_sol(pos: Dict[str, Any]) -> float:
    """Final sell-leg PnL only — matches live monitor round-trip W/L."""
    pnl = pos.get("pnl") or {}
    return float(pnl.get("sol") or 0) if isinstance(pnl, dict) else 0.0


def _live_entry_spend_sol(pos: Dict[str, Any]) -> float:
    spend = (pos.get("entry_spend") or {}).get("sol")
    if spend is not None:
        return float(spend)
    return float(pos.get("spend_estimate") or 0)


def _recompute_live_stats(closed: List[Dict[str, Any]], *, chain: Optional[str] = None) -> Dict[str, Any]:
    """On-chain W/L and net SOL for displayed live positions."""
    rows = closed
    if chain:
        rows = [p for p in closed if str(p.get("chain") or "") == chain]
    wins = losses = 0
    eval_wins = eval_losses = 0
    net = 0.0
    for pos in rows:
        if str(pos.get("chain") or "") == "solana":
            pnl_amt = _live_final_pnl_sol(pos)
        else:
            pnl = pos.get("pnl") or {}
            pnl_amt = float(pnl.get("eth") or 0) if isinstance(pnl, dict) else 0.0
            partial = pos.get("partial_pnl") or {}
            if isinstance(partial, dict):
                pnl_amt += float(partial.get("eth") or 0)
        net += pnl_amt
        chain_r = "W" if pnl_amt >= 0 else "L"
        if chain_r == "W":
            wins += 1
        else:
            losses += 1
        if pos.get("eval_result") == "win" or pos.get("loss_class") in (
            "fee_noise",
            "bug_amplified_no_scale_mirror",
        ):
            eval_wins += 1
        elif pos.get("eval_result") == "loss":
            eval_losses += 1
    open_eval = 0  # filled by caller if needed
    return {
        "trades": wins + losses,
        "wins": wins,
        "losses": losses,
        "net_pnl_sol": round(net, 6),
        "eval_wins": eval_wins,
        "eval_losses": eval_losses,
        "eval_open_winners": open_eval,
    }


def _slice_cycle_paper(
    paper_book: Dict[str, Any],
    cycle: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Paper book restricted to current manifest cycle."""
    cutoff = _cycle_cutoff(cycle, paper_book)
    paper_open = [p for p in (paper_book.get("open") or []) if _in_cycle(p, cutoff)]
    paper_closed = [p for p in (paper_book.get("closed") or []) if _in_cycle(p, cutoff)]
    paper_slice = {
        **paper_book,
        "open": paper_open,
        "closed": paper_closed,
        "stats": _recompute_paper_stats(paper_closed),
    }
    scope = {
        "cycle": cycle.get("current_cycle"),
        "started_at": cycle.get("cycle_started_at") or paper_book.get("started_at"),
        "experiment_id": cycle.get("experiment_id"),
        "filtered_open": len(paper_open),
        "filtered_closed": len(paper_closed),
    }
    return paper_slice, scope


def _slice_live_pilot(
    live_book: Dict[str, Any],
    monitor: Dict[str, Any],
) -> Dict[str, Any]:
    """Full live pilot book — not tied to paper cycle IDs."""
    cutoff = _live_pilot_cutoff(monitor, live_book)
    live_open = [p for p in (live_book.get("open") or []) if _in_cycle(p, cutoff)]
    live_closed = [p for p in (live_book.get("closed") or []) if _in_cycle(p, cutoff)]
    stats = _recompute_live_stats(live_closed)
    stats["eval_open_winners"] = sum(
        1 for p in live_open if p.get("eval_result") == "win" or p.get("scaled_out")
    )
    stats["eval_wins"] = int(stats.get("eval_wins") or 0) + int(stats.get("eval_open_winners") or 0)
    return {**live_book, "open": live_open, "closed": live_closed, "stats": stats}


def _slice_live_for_paper_cycle(
    live_book: Dict[str, Any],
    paper_ids: set,
) -> Dict[str, Any]:
    """Live mirror rows matching current paper cycle (trade cards only)."""
    live_open = [p for p in (live_book.get("open") or []) if str(p.get("paper_id") or "") in paper_ids]
    live_closed = [p for p in (live_book.get("closed") or []) if str(p.get("paper_id") or "") in paper_ids]
    return {**live_book, "open": live_open, "closed": live_closed}


def _slice_cycle2(
    paper_book: Dict[str, Any],
    live_book: Dict[str, Any],
    cycle: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Return paper + live books restricted to current cycle (legacy helper)."""
    paper_slice, scope = _slice_cycle_paper(paper_book, cycle)
    cycle_ids = {
        str(p.get("id"))
        for p in (paper_slice.get("open") or []) + (paper_slice.get("closed") or [])
        if p.get("id")
    }
    live_slice = _slice_live_for_paper_cycle(live_book, cycle_ids)
    return paper_slice, live_slice, scope


def _paper_position_pct(pos: Dict[str, Any], *, closed: bool) -> Optional[float]:
    if closed:
        pnl = pos.get("pnl_usdc")
        size = pos.get("size_usdc")
        if pnl is not None and size:
            return round(float(pnl) / float(size) * 100.0, 2)
        return None
    u = pos.get("unrealized_pct")
    return round(float(u), 2) if u is not None else None


def _live_position_pct(
    live_pos: Dict[str, Any],
    paper_pos: Optional[Dict[str, Any]],
    *,
    closed: bool,
    cfg: Optional[Dict[str, Any]] = None,
    live_mod: Any = None,
) -> Optional[float]:
    if closed:
        chain = str(live_pos.get("chain") or "")
        if chain == "solana":
            pnl_amt = _live_closed_pnl_sol(live_pos)
            spend = _live_entry_spend_sol(live_pos)
        else:
            pnl = live_pos.get("pnl") or {}
            pnl_amt = float(pnl.get("eth") or 0) if isinstance(pnl, dict) else 0.0
            partial = live_pos.get("partial_pnl") or {}
            if isinstance(partial, dict):
                pnl_amt += float(partial.get("eth") or 0)
            spend = float((live_pos.get("entry_spend") or {}).get("eth") or 0)
        if spend:
            return round(float(pnl_amt) / float(spend) * 100.0, 2)
        return None
    if live_mod and cfg and str(live_pos.get("chain")) == "solana":
        live_pct = _live_open_position_pct(live_pos, cfg, live_mod)
        if live_pct is not None:
            return live_pct
    if paper_pos is not None:
        return _paper_position_pct(paper_pos, closed=False)
    return None


def _fmt_currency_amt(
    v: Optional[float],
    currency: str = "",
    *,
    decimals: int = 4,
    signed: bool = True,
) -> str:
    if v is None:
        return "—"
    body = f"{float(v):.{decimals}f}".rstrip("0").rstrip(".") or "0"
    suffix = f" {currency}".strip() if currency else ""
    if not signed:
        return f"{body}{suffix}"
    sign = "+" if float(v) >= 0 else ""
    return f"{sign}{body}{suffix}"


def _scoreboard_row(
    symbol: str,
    *,
    status: str,
    result: str,
    pct: Optional[float],
    extra: str = "",
    pnl_abs: Optional[float] = None,
    size_abs: Optional[float] = None,
    eval_result: Optional[str] = None,
    currency: str = "",
) -> Dict[str, Any]:
    er = eval_result if eval_result is not None else result
    return {
        "symbol": symbol,
        "status": status,
        "result": result,
        "eval_result": er,
        "pct": pct,
        "pct_fmt": f"{pct:+.2f}%" if pct is not None else "—",
        "extra": extra,
        "pnl_abs": pnl_abs,
        "size_abs": size_abs,
        "pnl_fmt": _fmt_currency_amt(pnl_abs, currency, decimals=4),
        "size_fmt": _fmt_currency_amt(size_abs, currency, decimals=3, signed=False) if size_abs is not None else "—",
    }


def _finalize_scoreboard(
    label: str,
    currency: str,
    rows: List[Dict[str, Any]],
    *,
    eval_wins: Optional[int] = None,
    eval_losses: Optional[int] = None,
) -> Dict[str, Any]:
    closed = [r for r in rows if r.get("status") == "closed"]
    wins = sum(1 for r in closed if r.get("result") == "W")
    losses = sum(1 for r in closed if r.get("result") == "L")
    open_n = sum(1 for r in rows if r.get("status") == "open")
    if eval_wins is None:
        eval_wins = sum(1 for r in rows if r.get("eval_result") == "W")
    if eval_losses is None:
        eval_losses = sum(1 for r in rows if r.get("eval_result") == "L")
    eval_open_w = sum(1 for r in rows if r.get("status") == "open" and r.get("eval_result") == "W")
    pnl_sum = sum(float(r["pnl_abs"]) for r in closed if r.get("pnl_abs") is not None)
    size_sum = sum(float(r["size_abs"]) for r in closed if r.get("size_abs") is not None)
    total_pct = round(pnl_sum / size_sum * 100.0, 2) if size_sum else 0.0
    return {
        "label": label,
        "currency": currency,
        "is_chain_board": currency in ("SOL", "ETH"),
        "wins": wins,
        "losses": losses,
        "eval_wins": eval_wins,
        "eval_losses": eval_losses,
        "eval_open_winners": eval_open_w,
        "open_n": open_n,
        "trades_closed": len(closed),
        "total_pct": total_pct,
        "pnl_sum": round(pnl_sum, 4),
        "rows": rows,
    }


def _build_paper_scoreboard(paper_book: Dict[str, Any]) -> Dict[str, Any]:
    cycle_n = (paper_book.get("rules") or {}).get("paper_cycle") or "?"
    rows: List[Dict[str, Any]] = []
    for pos in paper_book.get("open") or []:
        pct = _paper_position_pct(pos, closed=False)
        rows.append(_scoreboard_row(
            str(pos.get("symbol") or "?"),
            status="open",
            result="—",
            pct=pct,
            extra=str(pos.get("pattern") or ""),
            size_abs=float(pos.get("size_usdc") or 0) or None,
            currency="USDC",
        ))
    closed = list(paper_book.get("closed") or [])
    closed.sort(key=lambda x: str(x.get("closed_at") or ""), reverse=True)
    for pos in closed:
        pnl = float(pos.get("pnl_usdc") or 0)
        size = float(pos.get("size_usdc") or 0)
        pct = _paper_position_pct(pos, closed=True)
        rows.append(_scoreboard_row(
            str(pos.get("symbol") or "?"),
            status="closed",
            result="W" if pnl >= 0 else "L",
            pct=pct,
            extra=str(pos.get("exit_reason") or ""),
            pnl_abs=pnl,
            size_abs=size or None,
            currency="USDC",
        ))
    return _finalize_scoreboard(f"Paper · cycle {cycle_n}", "USDC", rows)


def _build_live_chain_scoreboard(
    label: str,
    chain: str,
    currency: str,
    live_book: Dict[str, Any],
    paper_by_id: Dict[str, Dict[str, Any]],
    *,
    cfg: Optional[Dict[str, Any]] = None,
    live_mod: Any = None,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for pos in live_book.get("open") or []:
        if str(pos.get("chain")) != chain:
            continue
        pid = str(pos.get("paper_id") or "")
        paper = paper_by_id.get(pid)
        pct = _live_position_pct(pos, paper, closed=False, cfg=cfg, live_mod=live_mod)
        eval_r = "W" if pos.get("eval_result") == "win" else ("—" if not pos.get("eval_result") else "L")
        rows.append(_scoreboard_row(
            str(pos.get("symbol") or "?"),
            status="open",
            result="—",
            eval_result=eval_r,
            pct=pct,
            extra="scaled" if pos.get("scaled_out") else "live",
            size_abs=_live_entry_spend_sol(pos) if chain == "solana" else None,
            currency=currency,
        ))
    closed = list(live_book.get("closed") or [])
    closed.sort(key=lambda x: str(x.get("closed_at") or ""), reverse=True)
    for pos in closed:
        if str(pos.get("chain")) != chain:
            continue
        pid = str(pos.get("paper_id") or "")
        paper = paper_by_id.get(pid)
        pct = _live_position_pct(pos, paper, closed=True, cfg=cfg, live_mod=live_mod)
        if chain == "solana":
            spend = _live_entry_spend_sol(pos)
            pnl_rt = _live_closed_pnl_sol(pos)
        else:
            pnl = pos.get("pnl") or {}
            pnl_rt = float(pnl.get("eth") or 0) if isinstance(pnl, dict) else 0.0
            partial = pos.get("partial_pnl") or {}
            if isinstance(partial, dict):
                pnl_rt += float(partial.get("eth") or 0)
            spend = float((pos.get("entry_spend") or {}).get("eth") or 0)
        chain_r = "W" if pnl_rt >= 0 else "L"
        if pos.get("eval_result") == "win":
            eval_r = "W"
        elif pos.get("eval_result") == "loss":
            eval_r = "L"
        elif pos.get("loss_class") in ("fee_noise", "bug_amplified_no_scale_mirror"):
            eval_r = "W"
        else:
            eval_r = chain_r
        live_exit = str(pos.get("exit_reason") or "live")
        paper_exit = str((paper or {}).get("exit_reason") or "")
        if paper_exit and paper_exit != live_exit:
            extra = f"{live_exit} · paper:{paper_exit}"
        elif pos.get("loss_class"):
            extra = str(pos.get("loss_class"))
        else:
            extra = live_exit
        if pos.get("scaled_out") and chain == "solana":
            extra = f"{extra} · scaled" if extra else "scaled"
        rows.append(_scoreboard_row(
            str(pos.get("symbol") or "?"),
            status="closed",
            result=chain_r,
            eval_result=eval_r,
            pct=pct,
            extra=extra,
            pnl_abs=pnl_rt,
            size_abs=spend or None,
            currency=currency,
        ))
    return _finalize_scoreboard(label, currency, rows)


def _build_wallet_scoreboards(
    paper_book: Dict[str, Any],
    live_pilot_book: Dict[str, Any],
    paper_by_id: Dict[str, Dict[str, Any]],
    *,
    cfg: Optional[Dict[str, Any]] = None,
    live_mod: Any = None,
) -> List[Dict[str, Any]]:
    """Paper = current cycle; live chain boards = full pilot window (monitor.started_at)."""
    sb_kw = {"cfg": cfg, "live_mod": live_mod}
    return [
        _build_paper_scoreboard(paper_book),
        _build_live_chain_scoreboard("Solana scout", "solana", "SOL", live_pilot_book, paper_by_id, **sb_kw),
        _build_live_chain_scoreboard("Base scout", "base", "ETH", live_pilot_book, paper_by_id, **sb_kw),
    ]


def _fmt_pilot_key_diff(overrides: Dict[str, Any]) -> str:
    """Human-readable entry override summary for parallel pilot table."""
    if not overrides:
        return "baseline K3/15"
    parts: List[str] = []
    if "persistence_marks_required" in overrides:
        parts.append(f"K{overrides['persistence_marks_required']}")
    if "watchlist_ttl_min" in overrides:
        parts.append(f"TTL {overrides['watchlist_ttl_min']}m")
    if "min_entry_score" in overrides:
        parts.append(f"score≥{overrides['min_entry_score']}")
    if "faucet_entry_min_buy_sell_m5" in overrides:
        parts.append(f"bs≥{overrides['faucet_entry_min_buy_sell_m5']}")
    return " · ".join(parts) if parts else "—"


def _fmt_pilot_gates(rules: Dict[str, Any]) -> str:
    """Compact gate string: persistence · TTL · min score (+ flow if non-default)."""
    k = rules.get("persistence_marks_required", 3)
    ttl = rules.get("watchlist_ttl_min", 15)
    score = rules.get("min_entry_score", 7.0)
    parts = [f"K{k}", f"{ttl}m", f"≥{score}"]
    bs = rules.get("faucet_entry_min_buy_sell_m5")
    if bs is not None and float(bs) != 1.4:
        parts.append(f"bs≥{bs}")
    return " · ".join(parts)


def _pilot_deployed_usdc(book: Dict[str, Any]) -> float:
    total = 0.0
    for pos in book.get("open") or []:
        try:
            total += float(pos.get("size_usdc") or pos.get("cost_usdc") or 0)
        except (TypeError, ValueError):
            pass
    return round(total, 2)


def _recent_pilot_closes(book: Dict[str, Any], *, limit: int = 3) -> List[Dict[str, Any]]:
    closed = list(book.get("closed") or [])
    closed.sort(key=lambda x: str(x.get("closed_at") or ""), reverse=True)
    out: List[Dict[str, Any]] = []
    for pos in closed[:limit]:
        try:
            pnl = float(pos.get("pnl_usdc") or 0)
        except (TypeError, ValueError):
            pnl = 0.0
        out.append(
            {
                "symbol": str(pos.get("symbol") or "?"),
                "pattern": str(pos.get("pattern") or "—"),
                "pnl_usdc": pnl,
                "pnl_fmt": f"{pnl:+.2f}",
                "exit_reason": str(pos.get("exit_reason") or "—"),
                "closed_at": pos.get("closed_at"),
            }
        )
    return out


def _build_parallel_pilots_panel() -> Dict[str, Any]:
    """Phase 1 parallel paper books — compare entry variants; live mirrors A only."""
    try:
        import crypto_alpha_pilots as pilots_mod  # noqa: WPS433

        specs = {s.pilot_id: s for s in pilots_mod.load_specs()}
        sb = pilots_mod.pilot_scoreboard()
    except Exception as ex:
        return {"enabled": False, "error": str(ex), "pilots": []}

    manifest = _load_json(PILOTS_MANIFEST, {})
    rows: List[Dict[str, Any]] = []

    for p in sb.get("pilots") or []:
        pid = str(p.get("pilot_id") or "")
        spec = specs.get(pid)
        if p.get("missing") or spec is None:
            rows.append({"pilot_id": pid, "missing": True, "label": pid})
            continue

        book = _load_json(spec.paths.book, {"open": [], "closed": [], "stats": {}, "rules": {}})
        rules = book.get("rules") or {}
        stats = book.get("stats") or {}
        cash = float(book.get("cash_usdc") or p.get("cash") or 0)
        deployed = _pilot_deployed_usdc(book)
        equity = round(cash + deployed, 2)
        net = float(stats.get("net_pnl_usdc") or p.get("net_pnl") or 0)
        overrides = dict(spec.rule_overrides)

        rows.append(
            {
                "pilot_id": pid,
                "slug": spec.slug,
                "label": spec.label,
                "role": spec.role,
                "primary": spec.primary,
                "live_mirror": spec.primary,
                "key_diff": _fmt_pilot_key_diff(overrides),
                "gates": _fmt_pilot_gates(rules),
                "open": len(book.get("open") or []),
                "cash": cash,
                "cash_fmt": _fmt_amt(cash, 2),
                "deployed_fmt": _fmt_amt(deployed, 2),
                "equity": equity,
                "equity_fmt": _fmt_amt(equity, 2),
                "net_pnl": net,
                "net_pnl_fmt": f"{net:+.2f}",
                "wins": int(stats.get("wins") or p.get("wins") or 0),
                "losses": int(stats.get("losses") or p.get("losses") or 0),
                "trades": int(stats.get("trades") or p.get("trades") or 0),
                "cycle_new_opens": int(book.get("cycle_new_opens") or p.get("cycle_new_opens") or 0),
                "max_new_per_cycle": int(rules.get("max_new_per_cycle") or 5),
                "recent_closed": _recent_pilot_closes(book),
            }
        )

    rows.sort(key=lambda r: str(r.get("pilot_id") or ""))

    leader = None
    traded = [r for r in rows if not r.get("missing") and int(r.get("trades") or 0) > 0]
    if traded:
        leader = max(traded, key=lambda r: float(r.get("net_pnl") or 0))

    return {
        "enabled": True,
        "experiment_id": "EXP-PILOT-PARALLEL-001",
        "started_at": manifest.get("started_at"),
        "paper_equity_usdc": manifest.get("paper_equity_usdc") or 500,
        "pilots_n": len([r for r in rows if not r.get("missing")]),
        "leader_pilot_id": leader.get("pilot_id") if leader else None,
        "pilots": rows,
    }


def _top_reasons(reason_map: Dict[str, int], *, limit: int = 4) -> List[str]:
    """Format top veto/decay reasons for display."""
    if not reason_map:
        return []
    ranked = sorted(reason_map.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [f"{k} ({v})" for k, v in ranked]


def _build_funnel_telemetry_panel(*, cycle_started_at: Optional[str] = None) -> Dict[str, Any]:
    """Entry funnel: sense live + candidate stream + per-pilot watchlist persistence."""
    try:
        import crypto_alpha_pilots as pilots_mod  # noqa: WPS433

        specs = pilots_mod.load_specs()
    except Exception as ex:
        return {"enabled": False, "error": str(ex)}

    manifest = _load_json(PILOTS_MANIFEST, {})
    since = manifest.get("started_at") or cycle_started_at
    sense_live = _load_json(SENSE_FUNNEL, {})
    candidates = pilots_mod.aggregate_candidate_stream(since_ts=since)
    telemetry = pilots_mod.aggregate_funnel_telemetry(since_ts=since)

    pilot_rows: List[Dict[str, Any]] = []
    for spec in specs:
        wl = _load_json(spec.paths.watchlist, {"items": []})
        items = list(wl.get("items") or [])
        t = (telemetry.get("pilots") or {}).get(spec.pilot_id) or {}
        skip_reasons = dict(t.get("ingest_skip_reasons") or {})
        decay_reasons = dict(t.get("persist_decay_reasons") or {})
        phase_skips = int(skip_reasons.get("HARD_PHASE_VETO") or 0)

        pilot_rows.append(
            {
                "pilot_id": spec.pilot_id,
                "label": spec.label,
                "watchlist_n": len(items),
                "ingest_upsert": int(t.get("ingest_upsert") or 0),
                "ingest_skip": int(t.get("ingest_skip") or 0),
                "phase_skip": phase_skips,
                "persist_decay": int(t.get("persist_decay") or 0),
                "persist_expired": int(t.get("persist_expired") or 0),
                "opens": int(t.get("opens") or 0),
                "open_vetoes": int(t.get("open_vetoes") or 0),
                "top_decay": _top_reasons(decay_reasons),
                "top_skip": _top_reasons({k: v for k, v in skip_reasons.items() if k != "HARD_PHASE_VETO"}),
                "watchlist_items": [
                    {
                        "symbol": it.get("symbol"),
                        "marks": int(it.get("consecutive_faucet_marks") or 0),
                        "required": int(it.get("required_marks") or (spec.rule_overrides.get("persistence_marks_required") or 3)),
                        "phase": (it.get("last_velocity") or {}).get("phase") or "?",
                        "fail_streak": int(it.get("valid_failure_streak") or 0),
                    }
                    for it in items[:4]
                ],
            }
        )

    non_faucet = int(candidates.get("mixed") or 0) + int(candidates.get("slowing") or 0) + int(candidates.get("other_phase") or 0)
    return {
        "enabled": True,
        "since": since,
        "telemetry_rows": int(telemetry.get("rows") or 0),
        "sense_live": {
            "ts": sense_live.get("ts"),
            "boosts_n": sense_live.get("boosts_n"),
            "candidates_queued": sense_live.get("candidates_queued") or sense_live.get("queued"),
            "watchlist_n": sense_live.get("watchlist_n"),
            "book_open_n": sense_live.get("book_open_n"),
        },
        "candidates": {
            **candidates,
            "non_faucet": non_faucet,
            "faucet_symbols_fmt": ", ".join(candidates.get("faucet_symbols") or []) or "—",
        },
        "pilots": pilot_rows,
        "note": "Phase veto = MIXED/SLOWING blocked at ingest. Decay = failed K persistence (NOT_FAUCET, flow floor, etc.).",
    }


def _fmt_pct(pct: Optional[float]) -> str:
    if pct is None:
        return "—"
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.2f}%"


def _fmt_amt(v: Optional[float], decimals: int = 4) -> str:
    if v is None:
        return "—"
    return f"{v:.{decimals}f}".rstrip("0").rstrip(".") or "0"


def _pct_change(current: float, baseline: float) -> Optional[float]:
    if baseline <= 0:
        return None
    return round((current - baseline) / baseline * 100.0, 2)


def _load_wallet_baselines() -> Dict[str, Any]:
    return _load_json(WALLET_BASELINES, {})


def _load_wallet_snapshots(limit: int = 5000) -> List[Dict[str, Any]]:
    if not WALLET_SNAPSHOTS.is_file():
        return []
    lines = WALLET_SNAPSHOTS.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    out: List[Dict[str, Any]] = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def _record_wallet_snapshots(rows: List[Dict[str, Any]]) -> None:
    """Append equity snapshots (~30m throttle) for daily/weekly return lines."""
    if not rows:
        return
    existing = _load_wallet_snapshots()
    last_by_wallet: Dict[str, Dict[str, Any]] = {}
    for snap in existing:
        w = str(snap.get("wallet") or "")
        if w:
            last_by_wallet[w] = snap
    now = datetime.now(timezone.utc)
    to_append: List[Dict[str, Any]] = []
    for row in rows:
        wallet = str(row.get("wallet") or "")
        equity = row.get("equity")
        balance = row.get("balance")
        pos_val = float(row.get("position_value") or 0)
        if not wallet or equity is None or balance is None:
            continue
        # Reject stale manifest balance (treasury refresh lags RPC by hours)
        if wallet == "solana_scout" and float(balance) > 2.3 and pos_val < 0.5:
            continue
        eq_f = float(equity)
        bal_f = float(balance)
        if eq_f > bal_f + pos_val * 1.05 + 0.01:
            continue
        prev = last_by_wallet.get(wallet)
        append = False
        if prev is None:
            append = True
        else:
            prev_ts = _parse_ts(prev.get("ts"))
            prev_eq = float(prev.get("equity") or 0)
            if prev_ts and (now - prev_ts).total_seconds() >= 1800:
                append = True
            elif abs(eq_f - prev_eq) >= max(0.0001, prev_eq * 0.002):
                append = True
        if append:
            snap = {"ts": _iso(), "wallet": wallet, **row}
            to_append.append(snap)
            last_by_wallet[wallet] = snap
    if not to_append:
        return
    WALLET_SNAPSHOTS.parent.mkdir(parents=True, exist_ok=True)
    with WALLET_SNAPSHOTS.open("a", encoding="utf-8") as f:
        for snap in to_append:
            f.write(json.dumps(snap, ensure_ascii=False) + "\n")


def _snapshot_equity_near(
    snapshots: List[Dict[str, Any]],
    wallet: str,
    *,
    hours_ago: float,
) -> Optional[float]:
    """Equity at or before target time (closest snapshot not newer than cutoff)."""
    target = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    best: Optional[Tuple[datetime, float]] = None
    for snap in snapshots:
        if str(snap.get("wallet") or "") != wallet:
            continue
        ts = _parse_ts(snap.get("ts"))
        if ts is None or ts > target:
            continue
        eq = snap.get("equity")
        if eq is None:
            continue
        if best is None or ts > best[0]:
            best = (ts, float(eq))
    return best[1] if best else None


def _return_windows(
    wallet_key: str,
    equity: float,
    baselines: Dict[str, Any],
    snapshots: List[Dict[str, Any]],
) -> Dict[str, Any]:
    base_doc = baselines.get(wallet_key) or {}
    all_time_base = base_doc.get("equity_sol") or base_doc.get("equity_eth") or base_doc.get("equity_usdc")
    all_time_base_f = float(all_time_base) if all_time_base is not None else None

    daily_base = _snapshot_equity_near(snapshots, wallet_key, hours_ago=24.0)
    weekly_base = _snapshot_equity_near(snapshots, wallet_key, hours_ago=24.0 * 7)

    def _window(label: str, base: Optional[float], note: str = "") -> Dict[str, Any]:
        if base is None or base <= 0:
            return {"label": label, "pct": None, "pct_fmt": "—", "available": False, "note": note}
        pct = _pct_change(equity, base)
        return {"label": label, "pct": pct, "pct_fmt": _fmt_pct(pct), "available": True, "note": note}

    return {
        "daily": _window("24h", daily_base, "vs snapshot ~24h ago"),
        "weekly": _window("7d", weekly_base, "vs snapshot ~7d ago"),
        "all_time": _window(
            "all",
            all_time_base_f,
            f"since {base_doc.get('started_at', 'pilot')[:10]}" if base_doc.get("started_at") else "pilot start",
        ),
    }


def _live_entry_cost(pos: Dict[str, Any]) -> float:
    """Cost basis still deployed in an open live position."""
    if pos.get("scaled_out"):
        rem = (pos.get("remaining_entry_spend") or {}).get("sol")
        if rem is not None:
            return float(rem)
        es = (pos.get("entry_spend") or {}).get("sol")
        if es is not None:
            frac = float(pos.get("scale_out_frac") or 0.5)
            return float(es) * (1.0 - frac)
    es = (pos.get("entry_spend") or {}).get("sol") or pos.get("spend_estimate")
    return float(es or 0)


def _live_open_position_pct(
    live_pos: Dict[str, Any],
    cfg: Dict[str, Any],
    live_mod: Any,
) -> Optional[float]:
    """Open-position % from Jupiter executable mark (not paper DexScreener)."""
    if not live_mod or str(live_pos.get("chain")) != "solana":
        return None
    mark = live_mod._live_roundtrip_mark(cfg, live_pos)
    if not mark:
        return None
    return round(float(mark["unrealized_pct"]), 2)


def _live_open_metrics(
    live_book: Dict[str, Any],
    chain: str,
    cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Deployed cost + mark value for open live positions on a chain."""
    deployed = 0.0
    mark_value = 0.0
    positions: List[Dict[str, Any]] = []
    try:
        import crypto_alpha_live as live_mod  # noqa: WPS433
    except Exception:
        live_mod = None

    for pos in live_book.get("open") or []:
        if str(pos.get("chain")) != chain:
            continue
        cost = _live_entry_cost(pos)
        deployed += cost
        pos_mark = 0.0
        if live_mod and chain == "solana":
            m = live_mod._live_roundtrip_mark(cfg, pos)
            if m:
                pos_mark = float(m.get("remainder_sol") or 0)
            else:
                # Never substitute cost for mark in equity — understates is ok, cost overstates
                pos_mark = 0.0
        else:
            pos_mark = 0.0
        mark_value += max(0.0, pos_mark)
        positions.append({
            "symbol": pos.get("symbol"),
            "deployed": round(cost, 6),
            "mark_value": round(pos_mark, 6),
            "scaled": bool(pos.get("scaled_out")),
        })

    return {
        "deployed": round(deployed, 6),
        "position_mark_value": round(mark_value, 6),
        "open_n": len(positions),
        "positions": positions,
    }


def _paper_open_metrics(paper_book: Dict[str, Any]) -> Dict[str, Any]:
    deployed = 0.0
    mark_value = 0.0
    positions: List[Dict[str, Any]] = []
    for pos in paper_book.get("open") or []:
        size = float(pos.get("size_usdc") or 0)
        deployed += size
        mult = float(pos.get("mult") or 1.0)
        mark_value += size * mult
        positions.append({
            "symbol": pos.get("symbol"),
            "deployed_usdc": round(size, 2),
            "mark_value_usdc": round(size * mult, 2),
            "unrealized_pct": pos.get("unrealized_pct"),
        })
    return {
        "deployed_usdc": round(deployed, 2),
        "position_mark_value_usdc": round(mark_value, 2),
        "open_n": len(positions),
        "positions": positions,
    }


def _wallet_panel(
    *,
    live_book: Optional[Dict[str, Any]] = None,
    paper_book: Optional[Dict[str, Any]] = None,
    live_cfg: Optional[Dict[str, Any]] = None,
    monitor: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    live_book = live_book or {"open": [], "closed": []}
    paper_book = paper_book or {"open": [], "closed": []}
    live_cfg = live_cfg or {}
    monitor = monitor or {}
    baselines = _load_wallet_baselines()
    snapshots = _load_wallet_snapshots()

    manifest = _load_json(WALLET_MANIFEST, {})
    wallets = manifest.get("wallets") or {}
    base = wallets.get("evm_base_scout") or {}
    sol = wallets.get("solana_scout") or {}

    live_mod_ref: Any = None
    live_bal: Dict[str, Any] = {}
    wallet_cache = _load_json(WALLET_CACHE, {})
    cache_sol = wallet_cache.get("solana_scout") or {}
    try:
        import crypto_alpha_live as live_mod  # noqa: WPS433

        live_mod_ref = live_mod
        cfg = live_mod.load_config()
        live_bal = live_mod.sizing_preview(cfg)
        if live_cfg:
            cfg = {**cfg, **live_cfg}
    except Exception as exc:
        live_bal = {"error": str(exc)}
        cfg = live_cfg

    # RPC in dashboard container often unavailable (no requests) — use mark-loop cache
    if live_bal.get("sol_balance") is not None:
        sol_balance = float(live_bal["sol_balance"])
        balance_source = "rpc"
    elif cache_sol.get("balance_sol") is not None:
        sol_balance = float(cache_sol["balance_sol"])
        balance_source = "cache"
    else:
        sol_balance = float(sol.get("balance_sol") or 0)
        balance_source = "manifest_stale" if sol_balance > 0 else "unavailable"

    if live_bal.get("eth_balance") is not None:
        eth_balance = float(live_bal["eth_balance"])
    elif (wallet_cache.get("evm_base_scout") or {}).get("balance_eth") is not None:
        eth_balance = float(wallet_cache["evm_base_scout"]["balance_eth"])
    else:
        eth_balance = float(base.get("balance_eth") or 0)

    sol_open = _live_open_metrics(live_book, "solana", cfg)
    eth_open = _live_open_metrics(live_book, "base", cfg)

    # When Jupiter RPC unavailable in container, use cached marks from mark loop
    if balance_source == "cache" and cache_sol.get("total_equity_sol") is not None:
        sol_open = {
            "deployed": float(cache_sol.get("deployed_sol") or 0),
            "position_mark_value": float(cache_sol.get("position_mark_sol") or 0),
            "open_n": int(cache_sol.get("open_n") or 0),
            "positions": cache_sol.get("open_positions") or [],
        }
        sol_equity = float(cache_sol["total_equity_sol"])
    else:
        sol_equity = sol_balance + sol_open["position_mark_value"]
    eth_equity = eth_balance + eth_open["position_mark_value"]
    paper_open = _paper_open_metrics(paper_book)
    paper_cash = float(paper_book.get("cash_usdc") or 0)
    paper_equity = round(paper_cash + paper_open["position_mark_value_usdc"], 2)

    if balance_source == "cache":
        sol_gross_entry_open = float(cache_sol.get("gross_entry_open_sol") or 0)
        sol_scaled_back = float(cache_sol.get("scaled_back_sol") or 0)
    else:
        sol_gross_entry_open = sum(
            float((p.get("entry_spend") or {}).get("sol") or p.get("spend_estimate") or 0)
            for p in live_book.get("open") or []
            if str(p.get("chain")) == "solana"
        )
        sol_scaled_back = sum(
            float((p.get("partial_proceeds") or {}).get("sol") or 0)
            for p in live_book.get("open") or []
            if str(p.get("chain")) == "solana" and p.get("scaled_out")
        )

    sol_unrealized = None
    if sol_open["deployed"] > 0:
        sol_unrealized = round(
            (sol_open["position_mark_value"] - sol_open["deployed"]) / sol_open["deployed"] * 100.0,
            2,
        )

    snapshot_rows = [
        {
            "wallet": "solana_scout",
            "balance": sol_balance,
            "deployed": sol_open["deployed"],
            "position_value": sol_open["position_mark_value"],
            "equity": sol_equity,
        },
        {
            "wallet": "evm_base_scout",
            "balance": eth_balance,
            "deployed": eth_open["deployed"],
            "position_value": eth_open["position_mark_value"],
            "equity": eth_equity,
        },
        {
            "wallet": "paper_cycle2",
            "balance": paper_cash,
            "deployed": paper_open["deployed_usdc"],
            "position_value": paper_open["position_mark_value_usdc"],
            "equity": paper_equity,
        },
    ]
    _record_wallet_snapshots(snapshot_rows)
    snapshots = _load_wallet_snapshots()

    net_pnl_sol = float(
        monitor.get("net_pnl_sol")
        or (live_book.get("stats") or {}).get("net_pnl_sol")
        or cache_sol.get("realized_pnl_sol")
        or 0
    )

    return {
        "refreshed_at": manifest.get("last_refresh"),
        "solana_scout": {
            "label": "Solana scout",
            "currency": "SOL",
            "address": sol.get("public_key"),
            "address_short": (sol.get("public_key") or "")[:8] + "…" if sol.get("public_key") else None,
            "balance": round(sol_balance, 6),
            "balance_fmt": _fmt_amt(sol_balance, 4),
            "deployed": sol_open["deployed"],
            "deployed_fmt": _fmt_amt(sol_open["deployed"], 4),
            "position_value": sol_open["position_mark_value"],
            "position_value_fmt": _fmt_amt(sol_open["position_mark_value"], 4),
            "total_equity": round(sol_equity, 6),
            "total_equity_fmt": _fmt_amt(sol_equity, 4),
            "equity_note": "free SOL + token mark (sell-now); scale proceeds already in free SOL",
            "equity_parts": {
                "liquid_sol": round(sol_balance, 6),
                "liquid_fmt": _fmt_amt(sol_balance, 4),
                "token_mark_sol": sol_open["position_mark_value"],
                "token_mark_fmt": _fmt_amt(sol_open["position_mark_value"], 4),
                "sum_fmt": _fmt_amt(sol_equity, 4),
            },
            "not_double_count": {
                "original_entry_open": round(sol_gross_entry_open, 6),
                "scaled_back_in_balance": round(sol_scaled_back, 6),
                "naive_sum_liquid_plus_entry": round(sol_balance + sol_gross_entry_open, 4),
            },
            "open_n": sol_open["open_n"],
            "open_positions": sol_open["positions"],
            "unrealized_on_deployed_pct": sol_unrealized,
            "unrealized_fmt": _fmt_pct(sol_unrealized),
            "realized_pnl": round(net_pnl_sol, 6),
            "realized_pnl_fmt": _fmt_amt(net_pnl_sol, 4),
            "returns": _return_windows("solana_scout", sol_equity, baselines, snapshots),
            "status": sol.get("status"),
            "purpose": sol.get("purpose"),
            "spend_estimate": live_bal.get("sol_spend_estimate"),
            "balance_source": balance_source,
            "balance_stale_warning": balance_source not in ("rpc", "cache"),
            "cache_ts": wallet_cache.get("ts"),
        },
        "base_scout": {
            "label": "Base scout (EVM)",
            "currency": "ETH",
            "address": base.get("address"),
            "address_short": (base.get("address") or "")[:10] + "…" if base.get("address") else None,
            "balance": round(eth_balance, 6),
            "balance_fmt": _fmt_amt(eth_balance, 4),
            "deployed": eth_open["deployed"],
            "deployed_fmt": _fmt_amt(eth_open["deployed"], 4),
            "position_value": eth_open["position_mark_value"],
            "position_value_fmt": _fmt_amt(eth_open["position_mark_value"], 4),
            "total_equity": round(eth_equity, 6),
            "total_equity_fmt": _fmt_amt(eth_equity, 4),
            "open_n": eth_open["open_n"],
            "open_positions": eth_open["positions"],
            "returns": _return_windows("evm_base_scout", eth_equity, baselines, snapshots),
            "status": base.get("status"),
            "purpose": base.get("purpose"),
            "spend_estimate": live_bal.get("eth_spend_estimate"),
        },
        "paper": {
            "label": f"Paper book (cycle {(paper_book.get('rules') or {}).get('paper_cycle', '?')})",
            "currency": "USDC",
            "balance": round(paper_cash, 2),
            "balance_fmt": _fmt_amt(paper_cash, 2),
            "deployed": paper_open["deployed_usdc"],
            "deployed_fmt": _fmt_amt(paper_open["deployed_usdc"], 2),
            "position_value": paper_open["position_mark_value_usdc"],
            "position_value_fmt": _fmt_amt(paper_open["position_mark_value_usdc"], 2),
            "total_equity": round(paper_equity, 2),
            "total_equity_fmt": _fmt_amt(paper_equity, 2),
            "open_n": paper_open["open_n"],
            "open_positions": paper_open["positions"],
            "returns": _return_windows("paper_cycle2", paper_equity, baselines, snapshots),
            "stats": paper_book.get("stats") or {},
        },
    }


def build_ledger() -> Dict[str, Any]:
    paper_book_raw = _load_json(PAPER_BOOK, {"open": [], "closed": [], "stats": {}})
    live_book_raw = _load_json(LIVE_BOOK, {"open": [], "closed": [], "stats": {}})
    live_cfg = _load_json(LIVE_CONFIG, {})
    monitor = _load_json(LIVE_MONITOR, {})
    cycle = _load_json(CYCLE_MANIFEST, {})
    trade_log = _tail_jsonl(TRADE_LOG, 100)

    paper_book, cycle_scope = _slice_cycle_paper(paper_book_raw, cycle)
    cycle_ids = {
        str(p.get("id"))
        for p in (paper_book.get("open") or []) + (paper_book.get("closed") or [])
        if p.get("id")
    }
    live_book = _slice_live_for_paper_cycle(live_book_raw, cycle_ids)
    live_pilot = _slice_live_pilot(live_book_raw, monitor)

    paper_by_id_all: Dict[str, Dict[str, Any]] = {}
    for pos in (paper_book_raw.get("open") or []) + (paper_book_raw.get("closed") or []):
        pid = str(pos.get("id") or "")
        if pid:
            paper_by_id_all[pid] = pos

    trade_log = [e for e in trade_log if str(e.get("paper_id") or "") in cycle_ids]

    live_map = _live_by_paper_id(live_book)
    log_map = _trade_log_by_paper(trade_log)

    open_cards = [
        _build_trade_card(p, live_map=live_map, log_map=log_map, status="open")
        for p in (paper_book.get("open") or [])
    ]
    closed_raw = list(paper_book.get("closed") or [])
    closed_raw.sort(key=lambda x: str(x.get("closed_at") or ""), reverse=True)
    closed_cards = [
        _build_trade_card(p, live_map=live_map, log_map=log_map, status="closed")
        for p in closed_raw
    ]

    sb_cfg: Optional[Dict[str, Any]] = None
    sb_live_mod: Any = None
    try:
        import crypto_alpha_live as live_mod  # noqa: WPS433

        sb_live_mod = live_mod
        sb_cfg = live_mod.load_config()
        if live_cfg:
            sb_cfg = {**sb_cfg, **live_cfg}
    except Exception:
        sb_cfg = live_cfg or None

    scoreboards = _build_wallet_scoreboards(
        paper_book, live_pilot, paper_by_id_all, cfg=sb_cfg, live_mod=sb_live_mod
    )
    for sb in scoreboards:
        if sb.get("label") == "Solana scout":
            sb["monitor_net_sol"] = monitor.get("net_pnl_sol")
            sb["monitor_wins"] = monitor.get("wins")
            sb["monitor_losses"] = monitor.get("losses")

    return {
        "ts": _iso(),
        "wallets": _wallet_panel(
            live_book=live_pilot,
            paper_book=paper_book,
            live_cfg=live_cfg,
            monitor=monitor,
        ),
        "scoreboards": scoreboards,
        "parallel_pilots": _build_parallel_pilots_panel(),
        "funnel_telemetry": _build_funnel_telemetry_panel(
            cycle_started_at=cycle.get("cycle_started_at") or (cycle_scope or {}).get("started_at"),
        ),
        "cycle_scope": cycle_scope,
        "live_pilot_scope": {
            "started_at": monitor.get("started_at") or live_book_raw.get("started_at"),
            "closed_n": len(live_pilot.get("closed") or []),
            "stats": live_pilot.get("stats") or {},
        },
        "paper": {
            "started_at": paper_book.get("started_at"),
            "cash_usdc": paper_book.get("cash_usdc"),
            "paper_equity_usdc": paper_book.get("paper_equity_usdc"),
            "open_n": len(paper_book.get("open") or []),
            "closed_n": len(closed_raw),
            "stats": paper_book.get("stats") or {},
            "rules_summary": {
                "entry_mandate": (paper_book.get("rules") or {}).get("entry_mandate"),
                "hard_entry_phases": (paper_book.get("rules") or {}).get("hard_entry_phases_allowed"),
                "paper_cycle": (paper_book.get("rules") or {}).get("paper_cycle"),
                "drip_exit_min_mult": (paper_book.get("rules") or {}).get("drip_exit_min_mult"),
                "scale_out_mult": (paper_book.get("rules") or {}).get("scale_out_mult"),
                "stop_loss_pct": (paper_book.get("rules") or {}).get("stop_loss_pct"),
            },
        },
        "live": {
            "enabled": live_cfg.get("enabled"),
            "execute_swaps": live_cfg.get("execute_swaps"),
            "halted": live_cfg.get("halted"),
            "halt_reason": live_cfg.get("halt_reason"),
            "halt_on_loss": live_cfg.get("halt_on_loss"),
            "max_open_positions": live_cfg.get("max_open_positions"),
            "position_size_pct": live_cfg.get("position_size_pct"),
            "open_n": len(live_book.get("open") or []),
            "closed_n": len(live_book.get("closed") or []),
            "stats": live_book.get("stats") or {},
            "mirrored_ids": live_book.get("mirrored_paper_ids") or [],
        },
        "monitor": monitor,
        "cycle": {
            "current_cycle": cycle.get("current_cycle"),
            "experiment_id": cycle.get("experiment_id"),
            "cycle_started_at": cycle.get("cycle_started_at"),
            "target_reset_at": cycle.get("target_reset_at"),
        },
        "open_trades": open_cards,
        "closed_trades": closed_cards,
    }
