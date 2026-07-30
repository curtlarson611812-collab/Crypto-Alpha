#!/usr/bin/env python3
"""Crypto Alpha memory tiers — hot (Redis + file mirror) + warm (SQLite) + unified opp schema.

KEEP
- Tiered hot vs warm (never RAG live prices)
- Redis localhost hot KV (apt redis-server) with file mirror for durability/debug
- Unified cross-chain opportunity JSON (mt-opp-v1)
- Programmatic math tools (CPMM / net yield) — LLM never does pool math
- Context compaction → dense market-state for Composer
- STATIC_BRAIN baseline knowledge file
- failed_trades + self-correction hook
- Warm SQLite FTS — NOT Qdrant/Neo4j day-1

KILL / DEFER
- Neo4j graph DB (deployer edges → sqlite tables)
- Qdrant / BGE-M3 hourly fine-tune theater
- Local Llama block summarizer
- Live Jito/MEV-Share execution (never be the prey without hunter stack)

  python3 /data/moneytree-src/scripts/crypto_alpha_memory.py init|get|put|query|compact|record-fail
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path("/data/state/knowledge/crypto-alpha")
HOT_DIR = ROOT / "hot"
WARM_DB = ROOT / "warm" / "memory.sqlite"
STATIC_BRAIN = ROOT / "STATIC_BRAIN.md"
MARKET_STATE = ROOT / "hot" / "market-state.json"
MARKET_STATE_MD = ROOT / "hot" / "market-state.md"
FAILED = ROOT / "failed_trades"
LESSONS = ROOT / "lessons.jsonl"
REDIS_URL = os.environ.get("MT_REDIS_URL", "redis://127.0.0.1:6379/0")
REDIS_PREFIX = os.environ.get("MT_REDIS_PREFIX", "mt:alpha:")


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redis_client():
    """Lazy Redis — returns None if down (file fallback still works)."""
    try:
        import redis  # type: ignore

        r = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=0.5)
        r.ping()
        return r
    except Exception:
        return None


def atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


# --- Unified opportunity model (chain-agnostic) --------------------------------

def make_opportunity(
    *,
    chain_type: str,
    opportunity_type: str,
    liquidity_metric: Dict[str, Any],
    execution_overhead: Dict[str, Any],
    net_yield_usd: float,
    **extra: Any,
) -> Dict[str, Any]:
    """Single schema Composer reasons over — EVM or Solana."""
    return {
        "schema": "mt-opp-v1",
        "ts": iso(),
        "chain_type": chain_type.upper(),  # EVM | SOLANA
        "opportunity_type": opportunity_type.upper(),  # ARBITRAGE | MEME_SCALP | FAUCET | MEV_OBS
        "liquidity_metric": liquidity_metric,
        "execution_overhead": execution_overhead,
        "net_yield_usd": round(float(net_yield_usd), 6),
        "hunter_safe": bool(extra.pop("hunter_safe", net_yield_usd > 0)),
        "prey_risk": extra.pop("prey_risk", "unknown"),  # none|low|high — never take high live
        **extra,
    }


# --- Math tools (LLM must call these, not invent) -----------------------------

def cpmm_amount_out(amount_in: float, reserve_in: float, reserve_out: float, fee: float = 0.003) -> float:
    """Uniswap-v2 style: Δy = (x·Δx·(1-f)) / (x + Δx·(1-f))."""
    if amount_in <= 0 or reserve_in <= 0 or reserve_out <= 0:
        return 0.0
    a = amount_in * (1.0 - fee)
    return (reserve_out * a) / (reserve_in + a)


def cpmm_roundtrip_net(
    amount_in: float,
    reserve_in_a: float,
    reserve_out_a: float,
    reserve_in_b: float,
    reserve_out_b: float,
    fee_a: float = 0.003,
    fee_b: float = 0.003,
    gas_usd: float = 0.0,
) -> Dict[str, float]:
    """Buy on pool A (token X→Y), sell on pool B (Y→X); return net USD if amount_in is USD-notional proxy."""
    mid = cpmm_amount_out(amount_in, reserve_in_a, reserve_out_a, fee_a)
    back = cpmm_amount_out(mid, reserve_in_b, reserve_out_b, fee_b)
    gross = back - amount_in
    net = gross - gas_usd
    return {
        "amount_in": amount_in,
        "mid_out": mid,
        "amount_back": back,
        "gross": gross,
        "gas_usd": gas_usd,
        "net": net,
        "net_bps": (net / amount_in * 10000.0) if amount_in else 0.0,
    }


def net_spread_bps(buy_px: float, sell_px: float, fee_bps_leg: float = 10.0, slip_bps: float = 5.0) -> float:
    if buy_px <= 0 or sell_px <= 0:
        return -1e9
    gross = (sell_px - buy_px) / buy_px * 10000.0
    return gross - 2 * fee_bps_leg - slip_bps


# --- Hot memory (Redis primary + file mirror) ---------------------------------

class HotStore:
    """Hot KV: Redis (mt:alpha:<ns>:<key>) + file mirror under hot/<ns>/<key>.json."""

    def __init__(self, root: Path = HOT_DIR):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.r = _redis_client()
        self.backend = "redis" if self.r is not None else "file"

    def _rkey(self, ns: str, key: str) -> str:
        return f"{REDIS_PREFIX}{ns}:{key}"

    def _path(self, ns: str, key: str) -> Path:
        safe = key.replace("/", "_")[:180]
        return self.root / ns / f"{safe}.json"

    def put(self, ns: str, key: str, value: Any, ttl_s: Optional[int] = None) -> None:
        payload = {"ts": iso(), "ttl_s": ttl_s, "value": value, "backend": self.backend}
        # Always mirror to disk (debug + cold start)
        atomic_write_json(self._path(ns, key), payload)
        if self.r is not None:
            try:
                blob = json.dumps(value)
                rkey = self._rkey(ns, key)
                if ttl_s:
                    self.r.setex(rkey, int(ttl_s), blob)
                else:
                    self.r.set(rkey, blob)
                # index set for list_ns
                self.r.sadd(f"{REDIS_PREFIX}{ns}:__keys", key)
            except Exception:
                pass

    def get(self, ns: str, key: str, default: Any = None) -> Any:
        if self.r is not None:
            try:
                raw = self.r.get(self._rkey(ns, key))
                if raw is not None:
                    return json.loads(raw)
            except Exception:
                pass
        p = self._path(ns, key)
        if not p.exists():
            return default
        try:
            return json.loads(p.read_text()).get("value", default)
        except Exception:
            return default

    def list_ns(self, ns: str) -> List[str]:
        if self.r is not None:
            try:
                keys = sorted(self.r.smembers(f"{REDIS_PREFIX}{ns}:__keys") or [])
                if keys:
                    return list(keys)
            except Exception:
                pass
        d = self.root / ns
        if not d.exists():
            return []
        return sorted(p.stem for p in d.glob("*.json"))


# --- Warm memory (SQLite: lessons, patterns, failures, FTS) -------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  kind TEXT,
  summary TEXT,
  pattern TEXT,
  chain TEXT,
  pnl_usdc REAL,
  payload TEXT
);
CREATE TABLE IF NOT EXISTS patterns (
  tag TEXT PRIMARY KEY,
  wins INTEGER DEFAULT 0,
  losses INTEGER DEFAULT 0,
  skips INTEGER DEFAULT 0,
  net_pnl_usdc REAL DEFAULT 0,
  notes TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS deployers (
  address TEXT PRIMARY KEY,
  chain TEXT,
  rug_flags INTEGER DEFAULT 0,
  launches INTEGER DEFAULT 0,
  notes TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS failed_trades (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  reason TEXT,
  opportunity TEXT,
  payload TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS lessons_fts USING fts5(
  summary, pattern, kind, content='lessons', content_rowid='id'
);
"""


class WarmStore:
    def __init__(self, path: Path = WARM_DB):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def add_lesson(
        self,
        kind: str,
        summary: str,
        pattern: str = "",
        chain: str = "",
        pnl_usdc: float = 0.0,
        payload: Optional[Dict] = None,
    ) -> int:
        cur = self.conn.execute(
            "INSERT INTO lessons(ts,kind,summary,pattern,chain,pnl_usdc,payload) VALUES(?,?,?,?,?,?,?)",
            (iso(), kind, summary, pattern, chain, pnl_usdc, json.dumps(payload or {})),
        )
        rid = cur.lastrowid
        self.conn.execute(
            "INSERT INTO lessons_fts(rowid,summary,pattern,kind) VALUES(?,?,?,?)",
            (rid, summary, pattern, kind),
        )
        # Cycle 2: pattern stats use immutable entry_pattern when present (no path leakage).
        stat_tag = pattern
        if payload and payload.get("entry_pattern"):
            stat_tag = str(payload["entry_pattern"])
        if stat_tag:
            self._bump_pattern(stat_tag, kind, pnl_usdc)
        self.conn.commit()
        return int(rid or 0)

    def _bump_pattern(self, tag: str, kind: str, pnl: float) -> None:
        row = self.conn.execute("SELECT * FROM patterns WHERE tag=?", (tag,)).fetchone()
        wins = losses = skips = 0
        net = 0.0
        if row:
            wins, losses, skips, net = row["wins"], row["losses"], row["skips"], row["net_pnl_usdc"]
        if kind in ("meme_close", "success") and pnl >= 0:
            wins += 1
        elif kind in ("meme_close", "fail") and pnl < 0:
            losses += 1
        elif kind in ("skip", "thin_liq_abort"):
            skips += 1
        net += pnl
        self.conn.execute(
            """INSERT INTO patterns(tag,wins,losses,skips,net_pnl_usdc,notes,updated_at)
               VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(tag) DO UPDATE SET
                 wins=excluded.wins, losses=excluded.losses, skips=excluded.skips,
                 net_pnl_usdc=excluded.net_pnl_usdc, updated_at=excluded.updated_at""",
            (tag, wins, losses, skips, net, "", iso()),
        )

    def record_failure(self, reason: str, opportunity: Dict[str, Any], payload: Optional[Dict] = None) -> Path:
        FAILED.mkdir(parents=True, exist_ok=True)
        body = {"ts": iso(), "reason": reason, "opportunity": opportunity, "payload": payload or {}}
        self.conn.execute(
            "INSERT INTO failed_trades(ts,reason,opportunity,payload) VALUES(?,?,?,?)",
            (body["ts"], reason, json.dumps(opportunity), json.dumps(payload or {})),
        )
        self.conn.commit()
        name = f"{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{reason[:40].replace(' ', '_')}.json"
        path = FAILED / name
        atomic_write_json(path, body)
        return path

    def query_lessons(self, q: str, limit: int = 12) -> List[Dict[str, Any]]:
        if not q.strip():
            rows = self.conn.execute(
                "SELECT ts,kind,summary,pattern,chain,pnl_usdc FROM lessons ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            try:
                rows = self.conn.execute(
                    """SELECT l.ts,l.kind,l.summary,l.pattern,l.chain,l.pnl_usdc
                       FROM lessons_fts f JOIN lessons l ON l.id=f.rowid
                       WHERE lessons_fts MATCH ? ORDER BY l.id DESC LIMIT ?""",
                    (q, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = self.conn.execute(
                    """SELECT ts,kind,summary,pattern,chain,pnl_usdc FROM lessons
                       WHERE summary LIKE ? OR pattern LIKE ? ORDER BY id DESC LIMIT ?""",
                    (f"%{q}%", f"%{q}%", limit),
                ).fetchall()
        return [dict(r) for r in rows]

    def pattern_stats(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT tag,wins,losses,skips,net_pnl_usdc,updated_at FROM patterns ORDER BY (wins+losses) DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def ingest_lessons_jsonl(self, path: Path = LESSONS) -> int:
        if not path.exists():
            return 0
        n = 0
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            # dedupe by hash of ts+summary
            h = hashlib.sha1(f"{row.get('ts')}|{row.get('summary')}".encode()).hexdigest()
            exists = self.conn.execute(
                "SELECT 1 FROM lessons WHERE payload LIKE ? LIMIT 1", (f'%"{h}"%',)
            ).fetchone()
            if exists:
                continue
            payload = {**(row if isinstance(row, dict) else {}), "_hash": h}
            self.add_lesson(
                kind=str(row.get("kind") or "note"),
                summary=str(row.get("summary") or ""),
                pattern=str(row.get("pattern") or ""),
                chain=str(row.get("chain") or ""),
                pnl_usdc=float(row.get("pnl_usdc") or 0),
                payload=payload,
            )
            n += 1
        return n


# --- Compaction ---------------------------------------------------------------

REGIME_PATH = ROOT / "hot" / "arb" / "regime.json"


def _best_arb_from_regime() -> Dict[str, Any]:
    """U-048: prefer fresh arb regime over stale sense cache."""
    if not REGIME_PATH.exists():
        return {}
    try:
        doc = json.loads(REGIME_PATH.read_text())
    except Exception:
        return {}
    val = doc.get("value") if isinstance(doc.get("value"), dict) else doc
    if not isinstance(val, dict):
        return {}
    best = val.get("best") or {}
    out: Dict[str, Any] = {}
    if val.get("best_net_bps") is not None:
        out["best_net_bps"] = val["best_net_bps"]
    if val.get("regime"):
        out["regime"] = val["regime"]
    if best.get("pair"):
        out["head_pair"] = best.get("pair")
        out["head_route"] = f"{best.get('buy_venue')}→{best.get('sell_venue')}"
    out["regime_ts"] = val.get("ts") or doc.get("ts")
    return out


def _merge_arb_with_regime(arb: Dict[str, Any]) -> Dict[str, Any]:
    """Overlay regime.json best_net_bps when present (compact SSOT)."""
    merged = dict(arb or {})
    regime = _best_arb_from_regime()
    if regime.get("best_net_bps") is not None:
        merged["best_net_bps"] = regime["best_net_bps"]
    if regime.get("regime"):
        merged["regime"] = regime["regime"]
    if regime.get("head_pair"):
        merged["head_pair"] = regime["head_pair"]
    if regime.get("head_route"):
        merged["head_route"] = regime["head_route"]
    if regime.get("regime_ts"):
        merged["regime_ts"] = regime["regime_ts"]
    return merged


def compact_market_state(
    sense: Optional[Dict[str, Any]] = None,
    arb: Optional[Dict[str, Any]] = None,
    warm: Optional[WarmStore] = None,
) -> Dict[str, Any]:
    sense = sense or {}
    if not sense:
        p = ROOT / "sense-latest.json"
        if p.exists():
            sense = json.loads(p.read_text())
    arb = arb or sense.get("arb") or {}
    if not arb:
        ap = Path("/data/state/knowledge/moltbook-scout/arb-paper-latest.json")
        if ap.exists():
            try:
                a = json.loads(ap.read_text())
                watch = a.get("best_watch") or []
                arb = {
                    "mode": a.get("mode"),
                    "equity": (a.get("state") or {}).get("equity_usdc"),
                    "best_net_bps": watch[0]["net_bps"] if watch else None,
                    "tradeable_n": a.get("opportunities_n"),
                }
            except Exception:
                pass
    arb = _merge_arb_with_regime(arb)
    meme = sense.get("meme") or {}
    patterns = warm.pattern_stats()[:8] if warm else []
    recent = warm.query_lessons("", limit=8) if warm else []

    state = {
        "ts": iso(),
        "tier": "hot_compact",
        "arb": arb,
        "meme": {
            "open_n": meme.get("open_n"),
            "cash": meme.get("cash"),
            "net_pnl": meme.get("net_pnl"),
            "trades": meme.get("trades"),
        },
        "boosts_n": sense.get("boosts_n"),
        "top_candidates": sense.get("top_candidates") or [],
        "pattern_leaderboard": patterns,
        "recent_lessons": recent,
        "policy": {
            "never_be_prey": True,
            "live_mev": False,
            "paper_first": True,
            "high_prey_risk_blocks_live": True,
        },
    }
    atomic_write_json(MARKET_STATE, state)

    lines = [
        f"# Market state (compact) — {state['ts']}",
        "",
        f"- Arb: mode={arb.get('mode')} equity={arb.get('equity')} best_net_bps={arb.get('best_net_bps')} tradeable={arb.get('tradeable_n')}",
        f"- Meme paper: open={meme.get('open_n')} cash={meme.get('cash')} net_pnl={meme.get('net_pnl')} trades={meme.get('trades')}",
        f"- Boosts seen: {sense.get('boosts_n')} | top: {', '.join((sense.get('top_candidates') or [])[:5]) or '—'}",
        "- Policy: NEVER BE THE PREY · paper first · no live MEV without hunter stack",
        "",
        "## Pattern leaderboard",
    ]
    for p in patterns:
        lines.append(
            f"- `{p['tag']}` W{p['wins']}/L{p['losses']}/S{p['skips']} net={p['net_pnl_usdc']:.2f}"
        )
    if not patterns:
        lines.append("- (empty)")
    lines.append("")
    lines.append("## Recent lessons")
    for r in recent:
        lines.append(f"- [{r.get('kind')}] {r.get('summary')}")
    MARKET_STATE_MD.write_text("\n".join(lines) + "\n")
    HotStore().put("telemetry", "market_state", state)
    return state


def ensure_static_brain() -> None:
    if STATIC_BRAIN.exists():
        return
    STATIC_BRAIN.write_text(
        """# STATIC_BRAIN — baseline cache for Composer (structural knowledge)

## Stance
- **Never be the prey.** High prey_risk → paper/skip only.
- LLM does not compute CPMM/MEV math — call `crypto_alpha_tools` / `crypto_alpha_memory` math helpers.
- Live prices → Hot tier only (no vector RAG on ticks).

## Chains
- EVM focus: **Base** (scout EOA). Solana: scout pubkey for meme paper / ClawGig later.
- NEAR market custody = job bids, not meme bankroll.

## Routers / programs (reference — verify before live)
- Base WETH: `0x4200000000000000000000000000000000000006`
- Uniswap v2-style fee default: 0.30% (0.003); always confirm pool fee tier.
- Solana: Raydium/Orca via DexScreener pair addresses until native RPC wired.

## Rug / scam heuristics (warm memory seeds)
- Liq << $5k on boost entry → thin_liq / bait
- Deployer multi-launch + serial rugs → deployer.rug_flags++
- Honeypot: buy ok / sell revert — simulate before live
- Mint authority retained + stealth launch → elevated prey_risk

## Opportunity schema (mt-opp-v1)
```json
{
  "chain_type": "SOLANA|EVM",
  "opportunity_type": "ARBITRAGE|MEME_SCALP|FAUCET|MEV_OBS",
  "liquidity_metric": {},
  "execution_overhead": {},
  "net_yield_usd": 0,
  "hunter_safe": true,
  "prey_risk": "none|low|high"
}
```

## Paths
- Hot: `/data/state/knowledge/crypto-alpha/hot/`
- Warm DB: `/data/state/knowledge/crypto-alpha/warm/memory.sqlite`
- Compact: `hot/market-state.md` (load every cron)
- Executive: `MEMORY.md`
- Failures: `failed_trades/`
"""
    )


def init_all() -> Dict[str, Any]:
    ensure_static_brain()
    HOT_DIR.mkdir(parents=True, exist_ok=True)
    FAILED.mkdir(parents=True, exist_ok=True)
    warm = WarmStore()
    n = warm.ingest_lessons_jsonl()
    hot = HotStore()
    state = compact_market_state(warm=warm)
    return {
        "ingested_lessons": n,
        "market_state_ts": state["ts"],
        "warm_db": str(WARM_DB),
        "hot_backend": hot.backend,
        "redis_url": REDIS_URL if hot.backend == "redis" else None,
    }


# --- CLI ----------------------------------------------------------------------

def main(argv: List[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(
            "usage: crypto_alpha_memory.py init|compact|query <q>|patterns|"
            "math-cpmm <in> <rin> <rout> [fee]|math-spread <buy> <sell>|"
            "record-fail <reason> <opp.json>|put <ns> <key> <json>|get <ns> <key>"
        )
        return 0
    cmd = argv[0]
    if cmd == "init":
        print(json.dumps(init_all(), indent=2))
        return 0
    if cmd == "compact":
        warm = WarmStore()
        print(json.dumps(compact_market_state(warm=warm), indent=2))
        return 0
    if cmd == "query":
        q = " ".join(argv[1:]) if len(argv) > 1 else ""
        print(json.dumps(WarmStore().query_lessons(q), indent=2))
        return 0
    if cmd == "patterns":
        print(json.dumps(WarmStore().pattern_stats(), indent=2))
        return 0
    if cmd == "math-cpmm":
        # amount_in reserve_in reserve_out [fee]
        ain, rin, rout = map(float, argv[1:4])
        fee = float(argv[4]) if len(argv) > 4 else 0.003
        out = cpmm_amount_out(ain, rin, rout, fee)
        print(json.dumps({"amount_out": out, "fee": fee}, indent=2))
        return 0
    if cmd == "math-spread":
        buy, sell = map(float, argv[1:3])
        print(json.dumps({"net_bps": net_spread_bps(buy, sell)}, indent=2))
        return 0
    if cmd == "math-roundtrip":
        # in rinA routA rinB routB [gas]
        vals = list(map(float, argv[1:6]))
        gas = float(argv[6]) if len(argv) > 6 else 0.0
        print(json.dumps(cpmm_roundtrip_net(*vals, gas_usd=gas), indent=2))
        return 0
    if cmd == "record-fail":
        reason = argv[1]
        opp = json.loads(Path(argv[2]).read_text()) if len(argv) > 2 else {}
        path = WarmStore().record_failure(reason, opp)
        print(json.dumps({"saved": str(path)}, indent=2))
        return 0
    if cmd == "put":
        ns, key = argv[1], argv[2]
        val = json.loads(argv[3])
        HotStore().put(ns, key, val)
        print("ok")
        return 0
    if cmd == "get":
        print(json.dumps(HotStore().get(argv[1], argv[2]), indent=2))
        return 0
    print("unknown command", cmd, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
