#!/usr/bin/env python3
"""MoneyTree paper arbitrage scanner — full setup, no live swaps until proven + funded.

Modes (arb-paper-config.json):
  PAPER          — scan + simulate fills against virtual $2k USDC
  READY_FOR_FUND — proven gate passed; waiting for $2k USDC on scout Base
  LIVE           — real execution (NOT implemented until owner flips + funds)

  python3 /data/moneytree-src/scripts/arb-paper-loop.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import crypto_alpha_arb_credibility as arb_cred
import crypto_alpha_io as caio

CFG_PATH = Path(os.environ.get("MT_ARB_CFG", "/data/state/treasury/arb-paper-config.json"))
ARB_LOCK = Path("/data/state/knowledge/moltbook-scout/locks/arb-process.lock")
UA = "MoneyTreeScout-arb-paper/1.0"


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso() -> str:
    return now().isoformat()


def http_json(url: str, timeout: float = 20.0) -> Any:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def load_cfg() -> Dict[str, Any]:
    return json.loads(CFG_PATH.read_text())


def load_state(path: Path, paper_equity: float) -> Dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text())
    return {
        "started_at": iso(),
        "mode": "PAPER",
        "equity_usdc": paper_equity,
        "cash_usdc": paper_equity,
        "peak_equity": paper_equity,
        "trades": 0,
        "wins": 0,
        "losses": 0,
        "gross_pnl_usdc": 0.0,
        "net_pnl_usdc": 0.0,
        "fees_paid_usdc": 0.0,
        "max_drawdown_pct": 0.0,
        "opportunities_seen": 0,
        "last_prices": {},
    }


def save_json(path: Path, obj: Any) -> None:
    caio.atomic_write_json(path, obj)


def append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row) + "\n")


# --- Price feeds (public, no keys) -------------------------------------------------

def coinbase_spot(pair: str) -> Optional[float]:
    # ETH-USD → ETH-USD
    try:
        d = http_json(f"https://api.coinbase.com/v2/prices/{pair}/spot")
        return float(d["data"]["amount"])
    except Exception:
        return None


def binance_spot(pair: str) -> Optional[float]:
    # ETH-USD → ETHUSDT (approx USD)
    sym = pair.replace("-USD", "USDT").replace("-", "")
    try:
        d = http_json(f"https://api.binance.com/api/v3/ticker/price?symbol={sym}")
        return float(d["price"])
    except Exception:
        return None


def kraken_spot(pair: str) -> Optional[float]:
    # Kraken uses XETHZUSD etc — map common pairs
    m = {
        "ETH-USD": "XETHZUSD",
        "BTC-USD": "XXBTZUSD",
        "SOL-USD": "SOLUSD",
        "NEAR-USD": "NEARUSD",
        "LINK-USD": "LINKUSD",
        "AVAX-USD": "AVAXUSD",
        "DOGE-USD": "XDGUSD",
        "ARB-USD": "ARBUSD",
        "OP-USD": "OPUSD",
        "PEPE-USD": "PEPEUSD",
        "INJ-USD": "INJUSD",
        "SUI-USD": "SUIUSD",
        "WIF-USD": "WIFUSD",
        "BONK-USD": "BONKUSD",
    }
    k = m.get(pair)
    if not k:
        return None
    try:
        d = http_json(f"https://api.kraken.com/0/public/Ticker?pair={k}")
        result = d.get("result") or {}
        # key may be remapped
        for _name, ticker in result.items():
            return float(ticker["c"][0])  # last trade
    except Exception:
        return None
    return None


def log_arb_regime(watch: List[Dict[str, Any]], alert_bps: float) -> Optional[Dict[str, Any]]:
    """H-ARB-1: when best *non-suspect* net approaches viability, stamp hot+lesson."""
    clean = [w for w in watch if not w.get("suspect_stale")]
    if not clean:
        return {"ts": iso(), "regime": "CALM", "best_net_bps": None, "note": "only_suspect_or_empty"}
    best = clean[0]
    net = float(best.get("net_bps") or -1e9)
    regime = "EDGE_WATCH" if net > alert_bps else "CALM"
    row = {
        "ts": iso(),
        "regime": regime,
        "best_net_bps": net,
        "best": best,
        "alert_bps": alert_bps,
        "suspect_filtered": len(watch) - len(clean),
    }
    try:
        import importlib.util
        from pathlib import Path as _P

        mem_path = _P("/data/moneytree-src/scripts/crypto_alpha_memory.py")
        spec = importlib.util.spec_from_file_location("crypto_alpha_memory", mem_path)
        cam = importlib.util.module_from_spec(spec)
        assert spec.loader
        spec.loader.exec_module(cam)
        cam.HotStore().put("arb", "regime", row, ttl_s=1800)
        if regime == "EDGE_WATCH":
            cam.WarmStore().add_lesson(
                kind="arb_regime",
                summary=f"EDGE_WATCH net_bps={net} {best.get('pair')} {best.get('buy_venue')}→{best.get('sell_venue')}",
                pattern="arb_dislocation",
                payload=row,
            )
    except Exception:
        pass
    return row


def dexscreener_base_weth_usdc() -> Optional[float]:
    """Best Base WETH/USDC pool mid from DexScreener."""
    try:
        # WETH on Base
        d = http_json(
            "https://api.dexscreener.com/latest/dex/tokens/"
            "0x4200000000000000000000000000000000000006"
        )
        pairs = d.get("pairs") or []
        best = None
        for p in pairs:
            if (p.get("chainId") or "").lower() != "base":
                continue
            quote = (p.get("quoteToken") or {}).get("symbol", "").upper()
            base = (p.get("baseToken") or {}).get("symbol", "").upper()
            if quote not in ("USDC", "USDBC", "USD+") and base not in ("USDC", "USDBC"):
                # want WETH priced in USDC
                if "USDC" not in quote and "USDC" not in base:
                    continue
            try:
                price = float(p.get("priceUsd") or 0)
            except Exception:
                continue
            liq = float((p.get("liquidity") or {}).get("usd") or 0)
            if price <= 0:
                continue
            if best is None or liq > best[0]:
                best = (liq, price, p.get("dexId"), p.get("pairAddress"))
        if best:
            return best[1]
    except Exception:
        return None
    return None


def collect_prices(pairs: List[str], want_dex: bool) -> Dict[str, Dict[str, Optional[float]]]:
    out: Dict[str, Dict[str, Optional[float]]] = {}
    for pair in pairs:
        out[pair] = {
            "coinbase": coinbase_spot(pair),
            "binance": binance_spot(pair),
            "kraken": kraken_spot(pair),
        }
    if want_dex:
        out.setdefault("ETH-USD", {})
        out["ETH-USD"]["base_dex"] = dexscreener_base_weth_usdc()
    return out


# --- Opportunity math --------------------------------------------------------------

def net_spread_bps(buy: float, sell: float, fee_bps_leg: float, slip_bps: float) -> float:
    """Buy low / sell high; return net bps after 2 fee legs + slippage."""
    if buy <= 0 or sell <= 0:
        return -1e9
    gross_bps = (sell - buy) / buy * 10000.0
    return gross_bps - (2 * fee_bps_leg) - slip_bps


def find_opportunities(
    prices: Dict[str, Dict[str, Optional[float]]],
    min_gross_bps: float,
    fee_bps: float,
    slip_bps: float,
    max_gross_bps: float = 80.0,
) -> List[Dict[str, Any]]:
    opps: List[Dict[str, Any]] = []
    for pair, venues in prices.items():
        # filter None
        quotes = [(v, px) for v, px in venues.items() if px is not None and px > 0]
        if len(quotes) < 2:
            continue
        for i, (v_buy, px_buy) in enumerate(quotes):
            for j, (v_sell, px_sell) in enumerate(quotes):
                if i == j:
                    continue
                gross_bps = (px_sell - px_buy) / px_buy * 10000.0
                if gross_bps < min_gross_bps:
                    continue
                # Microcap venue mismatches often look like 100bps+ "free money" — mark suspect
                suspect = gross_bps > max_gross_bps
                net_bps = net_spread_bps(px_buy, px_sell, fee_bps, slip_bps)
                if suspect:
                    # Don't treat as tradeable; keep for watch with flag
                    net_bps = min(net_bps, -1.0)
                opps.append(
                    {
                        "pair": pair,
                        "buy_venue": v_buy,
                        "sell_venue": v_sell,
                        "buy_px": px_buy,
                        "sell_px": px_sell,
                        "gross_bps": round(gross_bps, 2),
                        "net_bps": round(net_bps, 2),
                        "suspect_stale": suspect,
                    }
                )
    opps.sort(key=lambda o: o["net_bps"], reverse=True)
    return opps


def paper_fill(
    state: Dict[str, Any],
    opp: Dict[str, Any],
    max_notional: float,
    max_pct: float,
) -> Optional[Dict[str, Any]]:
    """Simulate round-trip arb: buy on cheap venue, sell on rich venue."""
    if opp["net_bps"] <= 0:
        return None
    equity = float(state["equity_usdc"])
    notional = min(max_notional, equity * (max_pct / 100.0), float(state["cash_usdc"]))
    if notional < 10:
        return None
    # Net PnL ≈ notional * net_bps / 10000
    net = notional * (opp["net_bps"] / 10000.0)
    # Approximate fees as the difference between gross and net
    gross = notional * (opp["gross_bps"] / 10000.0)
    fees = max(0.0, gross - net)

    state["cash_usdc"] = float(state["cash_usdc"]) + net
    state["equity_usdc"] = float(state["cash_usdc"])
    state["gross_pnl_usdc"] = float(state["gross_pnl_usdc"]) + gross
    state["net_pnl_usdc"] = float(state["net_pnl_usdc"]) + net
    state["fees_paid_usdc"] = float(state["fees_paid_usdc"]) + fees
    state["trades"] = int(state["trades"]) + 1
    if net >= 0:
        state["wins"] = int(state["wins"]) + 1
    else:
        state["losses"] = int(state["losses"]) + 1

    peak = max(float(state["peak_equity"]), float(state["equity_usdc"]))
    state["peak_equity"] = peak
    dd = (peak - float(state["equity_usdc"])) / peak * 100.0 if peak > 0 else 0.0
    state["max_drawdown_pct"] = max(float(state["max_drawdown_pct"]), dd)

    return {
        "ts": iso(),
        "type": "paper_fill",
        "pair": opp["pair"],
        "buy_venue": opp["buy_venue"],
        "sell_venue": opp["sell_venue"],
        "notional_usdc": round(notional, 2),
        "gross_bps": opp["gross_bps"],
        "net_bps": opp["net_bps"],
        "gross_pnl_usdc": round(gross, 4),
        "net_pnl_usdc": round(net, 4),
        "fees_usdc": round(fees, 4),
        "equity_after": round(state["equity_usdc"], 4),
    }


def runtime_h(started_at: str) -> float:
    dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
    return (now() - dt).total_seconds() / 3600.0


def reset_due(paper_cycle: Dict[str, Any]) -> bool:
    """True when owner 48h boundary reached (independent of arb proven gate)."""
    manifest_path = Path("/data/state/knowledge/crypto-alpha/paper/cycle-manifest.json")
    manifest_target = None
    if manifest_path.exists():
        try:
            manifest_target = json.loads(manifest_path.read_text()).get("target_reset_at")
        except Exception:
            manifest_target = None
    # U-052: manifest wins over stale arb config target_reset_utc.
    target = manifest_target or paper_cycle.get("target_reset_at") or paper_cycle.get("target_reset_utc")
    if not target:
        return False
    try:
        due = datetime.fromisoformat(str(target).replace("Z", "+00:00"))
        return now() >= due
    except Exception:
        return False


def proven(state: Dict[str, Any], gate: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
    trades = int(state.get("trades") or 0)
    wins = int(state.get("wins") or 0)
    win_rate = (wins / trades) if trades else 0.0
    checks = {
        "runtime_h": round(runtime_h(state["started_at"]), 2),
        "runtime_ok": runtime_h(state["started_at"]) >= float(gate["min_runtime_h"]),
        "trades": trades,
        "trades_ok": trades >= int(gate["min_paper_trades"]),
        "net_pnl_usdc": round(float(state.get("net_pnl_usdc") or 0), 4),
        "pnl_ok": float(state.get("net_pnl_usdc") or 0) >= float(gate["min_net_pnl_usdc"]),
        "max_drawdown_pct": round(float(state.get("max_drawdown_pct") or 0), 3),
        "dd_ok": float(state.get("max_drawdown_pct") or 0) <= float(gate["max_drawdown_pct"]),
        "win_rate": round(win_rate, 3),
        "win_rate_ok": win_rate >= float(gate["min_win_rate"]) if trades else False,
    }
    ok = all(
        [
            checks["runtime_ok"],
            checks["trades_ok"],
            checks["pnl_ok"],
            checks["dd_ok"],
            checks["win_rate_ok"],
        ]
    )
    return ok, checks


def main() -> int:
    ARB_LOCK.parent.mkdir(parents=True, exist_ok=True)

    def _cycle() -> int:
        return _main_body()

    try:
        return caio.with_file_lock(ARB_LOCK, _cycle, timeout_s=90.0)
    except TimeoutError:
        print(json.dumps({"ts": iso(), "skipped": True, "reason": "already_running"}))
        return 0


def _main_body() -> int:
    cfg = load_cfg()
    mode = cfg.get("mode", "PAPER")
    paths = cfg["paths"]
    state_path = Path(paths["state"])
    latest_path = Path(paths["latest"])
    ledger_path = Path(paths["ledger"])
    opp_path = Path(paths["opportunities"])

    state = load_state(state_path, float(cfg["paper_equity_usdc"]))
    state["mode"] = mode

    scan = cfg["scan"]
    prices = collect_prices(list(scan["pairs"]), bool(scan.get("base_dex", {}).get("enabled")))
    state["last_prices"] = {
        p: {k: v for k, v in venues.items() if v is not None} for p, venues in prices.items()
    }

    opps = find_opportunities(
        prices,
        float(scan["min_gross_spread_bps"]),
        float(scan["assumed_fee_bps_per_leg"]),
        float(scan["slippage_bps"]),
    )
    # Also compute all pairwise nets for watchlist (even if below trade threshold)
    watch = find_opportunities(
        prices,
        0.0,  # any positive gross
        float(scan["assumed_fee_bps_per_leg"]),
        float(scan["slippage_bps"]),
    )
    regime = log_arb_regime(watch, float(scan.get("regime_alert_net_bps", -5)))
    state["opportunities_seen"] = int(state.get("opportunities_seen") or 0) + len(opps)

    fills: List[Dict[str, Any]] = []
    cred = {**arb_cred.default_credibility_cfg(), **(cfg.get("credibility") or {})}
    obs_mode = cred.get("mode") == "markout_observation"
    fund_from_proven = cred.get("proven_gate_is_fund_trigger", True)
    # Always append cycle watch row (proves scanner alive even when markets are efficient)
    append_jsonl(
        opp_path,
        {
            "ts": iso(),
            "type": "scan_cycle",
            "tradeable_n": len(opps),
            "best_watch": watch[:5],
            "prices": state["last_prices"],
        },
    )
    # Paper: credibility markouts and/or legacy sim fills
    if mode == "PAPER":
        tradeable = [o for o in opps if o["net_bps"] > 0 and not o.get("suspect_stale")]
        if obs_mode:
            added = arb_cred.record_pending_signals(state, tradeable, cfg)
            for sig in added:
                append_jsonl(
                    opp_path,
                    {
                        "ts": iso(),
                        "type": "signal_pending",
                        "signal_id": sig.get("signal_id"),
                        "opp": sig.get("opp"),
                    },
                )
            markouts = arb_cred.process_pending_markouts(
                state,
                cfg,
                lambda: collect_prices(
                    list(scan["pairs"]), bool(scan.get("base_dex", {}).get("enabled"))
                ),
                fee_bps=float(scan["assumed_fee_bps_per_leg"]),
                slip_bps=float(scan["slippage_bps"]),
            )
            for row in markouts:
                append_jsonl(ledger_path, row)
        else:
            seen_pairs = set()
            for opp in tradeable:
                if opp["pair"] in seen_pairs:
                    continue
                fill = paper_fill(
                    state,
                    opp,
                    float(scan["max_notional_usdc"]),
                    float(scan["max_notional_pct_equity"]),
                )
                if fill:
                    fills.append(fill)
                    append_jsonl(ledger_path, fill)
                    seen_pairs.add(opp["pair"])
        for opp in opps:
            append_jsonl(opp_path, {"ts": iso(), "type": "tradeable", **opp})

    save_json(state_path, state)

    paper_cycle = cfg.get("paper_cycle") or {}
    reset_policy = paper_cycle.get("policy") == "reset_at_48h"
    allow_fund_promote = paper_cycle.get("promote_to_ready_for_fund", True)
    reset_script = Path(__file__).resolve().parent / "crypto-alpha-paper-reset.py"
    reset_requested = mode == "PAPER" and reset_policy and reset_due(paper_cycle)

    is_proven, proven_checks = proven(state, cfg["proven_gate"])

    # At proven gate: observation only; reset is time-based via cycle manifest.
    mode_note = None

    if reset_requested:
        import subprocess

        proc = subprocess.run(
            [sys.executable, str(reset_script), "--reason", "paper_cycle_48h_due"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode == 0:
            mode_note = "PAPER_CYCLE_RESET — archived cycle; fresh books; warm memory kept"
            append_jsonl(
                ledger_path,
                {"ts": iso(), "type": "paper_cycle_reset", "trigger": "due_time", "stdout": proc.stdout[:2000]},
            )
            state = load_state(state_path, float(cfg["paper_equity_usdc"]))
            is_proven, proven_checks = proven(state, cfg["proven_gate"])
        else:
            mode_note = f"PAPER_CYCLE_RESET_FAILED rc={proc.returncode}: {proc.stderr[:500]}"
            append_jsonl(
                ledger_path,
                {"ts": iso(), "type": "paper_cycle_reset_failed", "stderr": proc.stderr[:2000]},
            )

    elif mode == "PAPER" and is_proven and reset_policy and not allow_fund_promote:
        # Legacy path disabled — do not tie reset to proven gate.
        mode_note = "RESET_SKIPPED_LEGACY_PROVEN_TRIGGER"
    elif mode == "PAPER" and is_proven and allow_fund_promote and paper_cycle.get("promote_to_ready_for_fund", True) and fund_from_proven:
        # Auto-promote PAPER → READY_FOR_FUND when proven (never auto-LIVE)
        cfg["mode"] = "READY_FOR_FUND"
        mode = "READY_FOR_FUND"
        state["mode"] = mode
        CFG_PATH.write_text(json.dumps(cfg, indent=2) + "\n")
        mode_note = "PROMOTED_TO_READY_FOR_FUND — fund $2k USDC on Base scout, then set mode=LIVE"
        append_jsonl(
            ledger_path,
            {"ts": iso(), "type": "mode_promote", "to": "READY_FOR_FUND", "checks": proven_checks},
        )

    if mode == "LIVE":
        # Hard refuse live execution in this script until a dedicated live executor lands
        mode_note = (
            "LIVE requested but live executor not armed in arb-paper-loop.py — "
            "keeping paper books; use READY_FOR_FUND + separate live module after fund."
        )

    summary = {
        "ts": iso(),
        "mode": mode,
        "authorization": cfg.get("authorization"),
        "prices": state["last_prices"],
        "opportunities_n": len(opps),
        "top_opportunities": opps[:8],
        "best_watch": watch[:8],
        "regime": regime,
        "fills_this_cycle": fills,
        "state": {
            "equity_usdc": round(float(state["equity_usdc"]), 4),
            "cash_usdc": round(float(state["cash_usdc"]), 4),
            "trades": state["trades"],
            "wins": state["wins"],
            "losses": state["losses"],
            "net_pnl_usdc": round(float(state["net_pnl_usdc"]), 4),
            "gross_pnl_usdc": round(float(state["gross_pnl_usdc"]), 4),
            "fees_paid_usdc": round(float(state["fees_paid_usdc"]), 4),
            "max_drawdown_pct": round(float(state["max_drawdown_pct"]), 3),
            "opportunities_seen": state["opportunities_seen"],
            "started_at": state["started_at"],
            "runtime_h": round(runtime_h(state["started_at"]), 3),
        },
        "proven": is_proven,
        "proven_checks": proven_checks,
        "planned_fund_usdc": cfg.get("planned_fund_usdc"),
        "mode_note": mode_note,
        "live_execution": False,
    }

    save_json(state_path, state)
    save_json(latest_path, summary)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:
        print(json.dumps({"ts": iso(), "error": str(e)}), file=sys.stderr)
        raise
