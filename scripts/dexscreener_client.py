#!/usr/bin/env python3
"""DexScreener HTTP client — TTL cache, pacing, and 429 backoff.

Public API bursts (especially /latest/dex/tokens/{addr} per boost) were
triggering 429s and blocking the meme funnel. This module keeps sense/mark
effective without hammering the API.

Env tuning:
  DEXSCREENER_MIN_INTERVAL_S  — min gap between requests (default 0.35)
  DEXSCREENER_TOKEN_TTL_S     — token lookup cache TTL (default 120)
  DEXSCREENER_PAIR_TTL_S      — pair lookup cache TTL (default 90)
  DEXSCREENER_LIST_TTL_S      — boosts/profiles cache TTL (default 45)
  DEXSCREENER_MAX_RESOLVES    — max token resolves per sense pass hint (default 25)
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
CACHE_PATH = ROOT / "hot" / "dexscreener-cache.json"
STATS_PATH = ROOT / "hot" / "dexscreener-stats.json"

UA = os.environ.get("DEXSCREENER_UA", "MoneyTreeScout-crypto-alpha/1.1")
MIN_INTERVAL_S = float(os.environ.get("DEXSCREENER_MIN_INTERVAL_S", "0.35"))
TOKEN_TTL_S = float(os.environ.get("DEXSCREENER_TOKEN_TTL_S", "120"))
PAIR_TTL_S = float(os.environ.get("DEXSCREENER_PAIR_TTL_S", "90"))
LIST_TTL_S = float(os.environ.get("DEXSCREENER_LIST_TTL_S", "45"))
MAX_RETRIES = int(os.environ.get("DEXSCREENER_MAX_RETRIES", "4"))
MAX_RESOLVES_PER_PASS = int(os.environ.get("DEXSCREENER_MAX_RESOLVES", "25"))

_lock = threading.Lock()
_last_request_at = 0.0
_mem_cache: Dict[str, Tuple[float, Any]] = {}
_stats: Dict[str, int] = {
    "requests": 0,
    "cache_hits": 0,
    "retries_429": 0,
    "errors": 0,
}


def _now() -> float:
    return time.monotonic()


def _load_disk_cache() -> None:
    global _mem_cache
    if not CACHE_PATH.exists():
        return
    try:
        raw = json.loads(CACHE_PATH.read_text())
        if not isinstance(raw, dict):
            return
        loaded: Dict[str, Tuple[float, Any]] = {}
        for key, row in raw.items():
            if not isinstance(row, dict):
                continue
            exp = float(row.get("exp") or 0)
            if exp <= _now():
                continue
            loaded[key] = (exp, row.get("data"))
        _mem_cache.update(loaded)
    except Exception:
        pass


def _persist_cache() -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        out: Dict[str, Any] = {}
        for key, (exp, data) in _mem_cache.items():
            if exp > _now():
                out[key] = {"exp": exp, "data": data}
        CACHE_PATH.write_text(json.dumps(out))
    except Exception:
        pass


def _persist_stats() -> None:
    try:
        STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATS_PATH.write_text(json.dumps({"ts": time.time(), **_stats}, indent=2))
    except Exception:
        pass


def stats_snapshot() -> Dict[str, int]:
    with _lock:
        return dict(_stats)


def _cache_get(key: str) -> Optional[Any]:
    row = _mem_cache.get(key)
    if not row:
        return None
    exp, data = row
    if exp <= _now():
        _mem_cache.pop(key, None)
        return None
    _stats["cache_hits"] += 1
    return data


def _cache_set(key: str, data: Any, ttl_s: float) -> None:
    _mem_cache[key] = (_now() + ttl_s, data)
    # Keep disk cache bounded
    if len(_mem_cache) > 500:
        cutoff = _now()
        stale = [k for k, (exp, _) in _mem_cache.items() if exp <= cutoff]
        for k in stale[:100]:
            _mem_cache.pop(k, None)


def _throttle() -> None:
    global _last_request_at
    gap = MIN_INTERVAL_S - (_now() - _last_request_at)
    if gap > 0:
        time.sleep(gap)
    _last_request_at = _now()


def http_json(url: str, timeout: float = 25.0, cache_ttl: Optional[float] = None) -> Any:
    """GET JSON with optional TTL cache, pacing, and 429 retry."""
    with _lock:
        if not _mem_cache and CACHE_PATH.exists():
            _load_disk_cache()
        if cache_ttl is not None and cache_ttl > 0:
            hit = _cache_get(url)
            if hit is not None:
                return hit

        last_err: Optional[Exception] = None
        for attempt in range(MAX_RETRIES):
            _throttle()
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode())
                _stats["requests"] += 1
                if cache_ttl is not None and cache_ttl > 0:
                    _cache_set(url, data, cache_ttl)
                    if _stats["requests"] % 10 == 0:
                        _persist_cache()
                if _stats["requests"] % 5 == 0:
                    _persist_stats()
                return data
            except urllib.error.HTTPError as e:
                last_err = e
                if e.code == 429:
                    _stats["retries_429"] += 1
                    retry_after = e.headers.get("Retry-After") if e.headers else None
                    wait = float(retry_after) if retry_after and str(retry_after).isdigit() else min(90.0, 2.0 ** attempt)
                    time.sleep(wait)
                    continue
                _stats["errors"] += 1
                raise
            except Exception as e:
                last_err = e
                _stats["errors"] += 1
                if attempt + 1 < MAX_RETRIES:
                    time.sleep(min(30.0, 1.5 ** attempt))
                    continue
                raise
        _stats["errors"] += 1
        if last_err:
            raise last_err
        raise RuntimeError(f"dexscreener fetch failed: {url}")


def token_pairs(token: str, chain: Optional[str] = None, timeout: float = 25.0) -> List[Dict[str, Any]]:
    """Best-effort pairs for a token; returns [] on failure."""
    url = f"https://api.dexscreener.com/latest/dex/tokens/{token}"
    try:
        data = http_json(url, timeout=timeout, cache_ttl=TOKEN_TTL_S)
    except Exception:
        return []
    pairs = data.get("pairs") if isinstance(data, dict) else None
    if not isinstance(pairs, list):
        return []
    if chain:
        chain_l = chain.lower()
        pairs = [p for p in pairs if (p.get("chainId") or "").lower() == chain_l]
    return pairs


def pair_by_address(chain: str, pair_addr: str, timeout: float = 25.0) -> Optional[Dict[str, Any]]:
    url = f"https://api.dexscreener.com/latest/dex/pairs/{chain}/{pair_addr}"
    try:
        data = http_json(url, timeout=timeout, cache_ttl=PAIR_TTL_S)
        pairs = data.get("pairs") if isinstance(data, dict) else None
        if isinstance(pairs, list) and pairs:
            return pairs[0]
    except Exception:
        return None
    return None


def boosts_latest() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for url in (
        "https://api.dexscreener.com/token-boosts/latest/v1",
        "https://api.dexscreener.com/token-boosts/top/v1",
    ):
        try:
            data = http_json(url, cache_ttl=LIST_TTL_S)
            if isinstance(data, list):
                out.extend(data)
            elif isinstance(data, dict) and "pairs" in data:
                out.extend(data["pairs"])
        except Exception:
            continue
    return out


def profiles_latest() -> List[Dict[str, Any]]:
    try:
        data = http_json("https://api.dexscreener.com/token-profiles/latest/v1", cache_ttl=LIST_TTL_S)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def best_pair_for_token(token: str, chain: str) -> Optional[Tuple[float, float, str, Optional[str], Dict[str, Any]]]:
    """Return (liq_usd, price_usd, pair_address, symbol, pair_snap) for best chain pair."""
    pairs = token_pairs(token, chain=chain)
    scored: List[Tuple[float, float, str, Optional[str], Dict[str, Any]]] = []
    for p in pairs:
        try:
            liq_u = float((p.get("liquidity") or {}).get("usd") or 0)
            px = float(p.get("priceUsd") or 0)
        except (TypeError, ValueError):
            continue
        if px <= 0:
            continue
        sym = (p.get("baseToken") or {}).get("symbol")
        addr = p.get("pairAddress") or ""
        scored.append((liq_u, px, addr, sym, p))
    if not scored:
        return None
    scored.sort(key=lambda t: t[0], reverse=True)
    return scored[0]
