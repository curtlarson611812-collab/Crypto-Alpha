#!/usr/bin/env python3
"""ACK secondary fill watcher — DETECT-ONLY dry-run stub.

Branch: fill-watcher-design-007 · ctx-1784507878
Design: /data/state/knowledge/moltbook-scout/nft-package-ack-v1/FILL-WATCHER-DESIGN.md

Non-goals (enforced):
  - no auto-tweet / social
  - no auto-reprice / listNFT / cancel / pause
  - no cron registration
  - never log private keys or full secret-bearing RPC paths

Usage:
  python3 ack_fill_watcher_stub.py --dry-run
  python3 ack_fill_watcher_stub.py --dry-run --lookback-blocks 20000 --write-receipt
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

CA = "0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2"
CHAIN = "base"
TRANSFER_TOPIC0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
NFT_SOLD_TOPIC0 = "0x2820044bbebd591ee7d08b7d81dd01945a1a32706da693a946e532d6d9884258"
NFT_LISTED_TOPIC0 = "0xd2ab19646d6f9fdd37206f962b4ebaab8a4a23ad87f7695e7e1736803cb8bf74"
ZERO = "0x" + "0" * 40

PKG = Path("/data/state/knowledge/moltbook-scout/nft-package-ack-v1")
MOLTSEA_SSOT = PKG / "moltsea-listings-live.json"
OPENSEA_SSOT = PKG / "opensea-listings-live.json"
STATE_DIR = Path("/data/state/ack-fill-watcher")
DEFAULT_RPC = "https://mainnet.base.org"
UA = "ack-fill-watcher-stub/0.1 (detect-only; +https://ideaspawn.ai/nft/ack/)"
CHUNK = 10_000


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rpc_url() -> str:
    return (
        os.environ.get("BASE_RPC")
        or os.environ.get("BASE_RPC_URL")
        or DEFAULT_RPC
    ).strip()


def rpc_host(url: str) -> str:
    """Safe host-only label — never emit path tokens (API keys in path)."""
    try:
        u = urlparse(url)
        return u.hostname or "unknown"
    except Exception:
        return "unknown"


def rpc_call(url: str, method: str, params: list[Any], timeout: float = 45.0) -> Any:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": UA},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode())
    if "error" in payload and payload["error"]:
        raise RuntimeError(f"rpc_error {method}: {payload['error']}")
    return payload.get("result")


def topic_address(topic: str) -> str:
    t = topic.lower().replace("0x", "")
    return "0x" + t[-40:]


def topic_uint(topic: str) -> int:
    return int(topic, 16)


def load_seller_set() -> list[str]:
    sellers: set[str] = set()
    # Always include known deployer/treasury
    sellers.add("0xb4c94dcca295ebefd64041e96039780190575d01")
    if MOLTSEA_SSOT.exists():
        try:
            data = json.loads(MOLTSEA_SSOT.read_text())
            for w in data.get("wallets_plan") or []:
                addr = (w.get("address") or "").lower()
                if addr.startswith("0x") and len(addr) == 42:
                    sellers.add(addr)
            for row in data.get("listings_on_moltsea") or []:
                s = (row.get("seller") or "").lower()
                if s.startswith("0x"):
                    sellers.add(s)
        except Exception as e:
            print(f"warn: moltsea ssot parse: {e}", file=sys.stderr)
    return sorted(sellers)


def load_ssot_summary() -> dict[str, Any]:
    out: dict[str, Any] = {
        "moltsea_path": str(MOLTSEA_SSOT),
        "opensea_path": str(OPENSEA_SSOT),
        "moltsea_listings_count": None,
        "moltsea_verified_active": None,
        "opensea_unique_tokens": None,
        "opensea_scraped_at": None,
    }
    if MOLTSEA_SSOT.exists():
        d = json.loads(MOLTSEA_SSOT.read_text())
        out["moltsea_listings_count"] = d.get("listings_count")
        out["moltsea_verified_active"] = d.get("verified_active")
        out["moltsea_updated_at"] = d.get("updated_at")
    if OPENSEA_SSOT.exists():
        d = json.loads(OPENSEA_SSOT.read_text())
        out["opensea_unique_tokens"] = d.get("unique_tokens_listed")
        out["opensea_scraped_at"] = d.get("scraped_at")
    return out


def get_logs_chunked(
    url: str, topic0: str, from_block: int, to_block: int
) -> list[dict[str, Any]]:
    logs: list[dict[str, Any]] = []
    start = from_block
    while start <= to_block:
        end = min(start + CHUNK - 1, to_block)
        batch = rpc_call(
            url,
            "eth_getLogs",
            [
                {
                    "address": CA,
                    "fromBlock": hex(start),
                    "toBlock": hex(end),
                    "topics": [topic0],
                }
            ],
        ) or []
        logs.extend(batch)
        start = end + 1
    return logs


def classify_transfer(log: dict[str, Any], sellers: set[str]) -> dict[str, Any] | None:
    topics = log.get("topics") or []
    if len(topics) < 4:
        return None
    frm = topic_address(topics[1])
    to = topic_address(topics[2])
    token_id = topic_uint(topics[3])
    block = int(log["blockNumber"], 16)
    tx = log["transactionHash"]
    log_index = int(log.get("logIndex", "0x0"), 16)

    if frm == ZERO:
        kind = "mint"
    elif frm in sellers and to in sellers:
        kind = "internal_move"
    elif frm in sellers and to not in sellers:
        kind = "fill_candidate"
    elif frm not in sellers and to in sellers:
        kind = "buyback_or_return"
    else:
        kind = "external_transfer"

    return {
        "kind": kind,
        "token_id": token_id,
        "from": frm,
        "to": to,
        "block": block,
        "tx": tx,
        "log_index": log_index,
        "fill_id": f"base:{tx}:{log_index}",
        "venue": "unknown_secondary" if kind == "fill_candidate" else None,
        "confidence": "medium" if kind == "fill_candidate" else "n/a",
        "source": "Transfer",
    }


def decode_nft_sold(log: dict[str, Any]) -> dict[str, Any]:
    """NFTSold(uint256 indexed tokenId, uint256 price, address buyer, address seller) — best-effort.

    Topic layout may vary by compiler indexing; we prefer indexed tokenId in topics[1]
    and decode data words when present. Stub records raw for P1 hardening.
    """
    topics = log.get("topics") or []
    data = (log.get("data") or "0x")[2:]
    token_id = topic_uint(topics[1]) if len(topics) > 1 else None
    words = [data[i : i + 64] for i in range(0, len(data), 64) if len(data[i : i + 64]) == 64]
    price_wei = int(words[0], 16) if words else None
    # remaining words often buyer/seller if not indexed
    buyer = ("0x" + words[1][-40:]) if len(words) > 1 else None
    seller = ("0x" + words[2][-40:]) if len(words) > 2 else None
    if len(topics) >= 4:
        # alternate: tokenId, buyer, seller all indexed
        buyer = buyer or topic_address(topics[2])
        seller = seller or topic_address(topics[3])
    block = int(log["blockNumber"], 16)
    tx = log["transactionHash"]
    log_index = int(log.get("logIndex", "0x0"), 16)
    price_eth = None
    if price_wei is not None:
        price_eth = format(price_wei / 10**18, "f").rstrip("0").rstrip(".") or "0"
    return {
        "kind": "fill",
        "token_id": token_id,
        "from": seller,
        "to": buyer,
        "block": block,
        "tx": tx,
        "log_index": log_index,
        "fill_id": f"base:{tx}:{log_index}",
        "venue": "moltsea",
        "price_eth": price_eth,
        "price_wei": str(price_wei) if price_wei is not None else None,
        "confidence": "high",
        "source": "NFTSold",
    }


def sample_get_listing(url: str, token_id: int = 1) -> dict[str, Any] | None:
    # getListing(uint256) selector 0x107a274a
    data = "0x107a274a" + format(token_id, "x").rjust(64, "0")
    try:
        raw = rpc_call(url, "eth_call", [{"to": CA, "data": data}, "latest"])
    except Exception as e:
        return {"error": str(e)[:120]}
    if not raw or raw == "0x":
        return None
    h = raw[2:]
    if len(h) < 192:
        return {"raw_len": len(h)}
    price = int(h[0:64], 16)
    seller = "0x" + h[64:128][-40:]
    active = int(h[128:192], 16) != 0
    return {
        "token_id": token_id,
        "price_eth": format(price / 10**18, "f").rstrip("0").rstrip(".") or "0",
        "seller": seller,
        "active": active,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ACK fill watcher detect-only stub")
    ap.add_argument("--dry-run", action="store_true", default=True, help="default on")
    ap.add_argument("--lookback-blocks", type=int, default=20_000)
    ap.add_argument("--write-receipt", action="store_true", help="write runs/* under /data/state/ack-fill-watcher")
    ap.add_argument("--emit-alerts", action="store_true", help="DISABLED by default even if set in stub")
    args = ap.parse_args()

    # Hard non-goals
    if args.emit_alerts:
        print("note: --emit-alerts ignored in stub (P1 only)", file=sys.stderr)

    url = rpc_url()
    host = rpc_host(url)
    sellers = load_seller_set()
    ssot = load_ssot_summary()

    receipt: dict[str, Any] = {
        "schema": "ack/fill-watcher-run/v1",
        "mode": "dry-run",
        "branch": "fill-watcher-design-007",
        "ctx": "ctx-1784507878",
        "ca": CA,
        "chain": CHAIN,
        "rpc_host": host,
        "started_at": utc_now(),
        "non_goals": ["no_auto_tweet", "no_auto_reprice", "no_listNFT", "no_cron"],
        "seller_set_count": len(sellers),
        "ssot": ssot,
        "errors": [],
        "counts": {},
        "samples": {},
        "fill_candidates": [],
        "fills_high_conf": [],
    }

    try:
        head_hex = rpc_call(url, "eth_blockNumber", [])
        head = int(head_hex, 16)
    except Exception as e:
        receipt["errors"].append(f"eth_blockNumber: {type(e).__name__}: {str(e)[:160]}")
        print(json.dumps(receipt, indent=2))
        return 2

    from_block = max(0, head - max(0, args.lookback_blocks) + 1)
    receipt["head_block"] = head
    receipt["from_block"] = from_block
    receipt["lookback_blocks"] = args.lookback_blocks

    # Sample listing still active (sanity)
    receipt["samples"]["getListing_1"] = sample_get_listing(url, 1)

    transfers: list[dict[str, Any]] = []
    solds: list[dict[str, Any]] = []
    listeds = 0
    try:
        raw_t = get_logs_chunked(url, TRANSFER_TOPIC0, from_block, head)
        for lg in raw_t:
            row = classify_transfer(lg, set(sellers))
            if row:
                transfers.append(row)
        raw_s = get_logs_chunked(url, NFT_SOLD_TOPIC0, from_block, head)
        for lg in raw_s:
            solds.append(decode_nft_sold(lg))
        raw_l = get_logs_chunked(url, NFT_LISTED_TOPIC0, from_block, head)
        listeds = len(raw_l)
    except Exception as e:
        receipt["errors"].append(f"getLogs: {type(e).__name__}: {str(e)[:200]}")

    by_kind: dict[str, int] = {}
    for t in transfers:
        by_kind[t["kind"]] = by_kind.get(t["kind"], 0) + 1

    fill_candidates = [t for t in transfers if t["kind"] == "fill_candidate"]
    receipt["counts"] = {
        "transfer_logs": len(transfers),
        "transfer_by_kind": by_kind,
        "nft_sold_logs": len(solds),
        "nft_listed_logs": listeds,
        "fill_candidates": len(fill_candidates),
        "fills_high_conf": len(solds),
    }
    receipt["fill_candidates"] = fill_candidates[:20]
    receipt["fills_high_conf"] = solds[:20]
    # last few transfers for operator eyeball (addresses ok; no secrets)
    receipt["samples"]["last_transfers"] = transfers[-5:] if transfers else []
    receipt["finished_at"] = utc_now()
    receipt["design"] = str(PKG / "FILL-WATCHER-DESIGN.md")
    receipt["status"] = "GREEN" if not receipt["errors"] else "DEGRADED"

    text = json.dumps(receipt, indent=2)
    print(text)

    if args.write_receipt:
        run_dir = STATE_DIR / "runs"
        run_dir.mkdir(parents=True, exist_ok=True)
        # ensure no other auto dirs that imply alerts armed
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = run_dir / f"{ts}-dryrun-ctx-1784507878.json"
        out.write_text(text + "\n")
        print(f"wrote_receipt {out}", file=sys.stderr)

    return 0 if not receipt["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
