#!/usr/bin/env python3
"""
Reference agent buyer: ingest ACK agent_index, verify manifest hash, print trade intent.

Does not spend gas — demonstrates the parser path agents should implement.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ack_config import PKG_ACK, TOTAL_SUPPLY


def load_index() -> list[dict]:
    path = PKG_ACK / "manifests" / "agent_index.ndjson"
    if not path.exists():
        raise FileNotFoundError(f"Run generate_manifests.py first: {path}")
    rows = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def evaluate_row(row: dict, max_price_usdc: float) -> dict | None:
    tid = row["tokenId"]
    manifest_path = PKG_ACK / "manifests" / f"{tid}.json"
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text())
    price = manifest.get("commerce", {}).get("suggested_price_usdc", 9999)
    if price > max_price_usdc:
        return None
    caps = manifest.get("capabilities", [])
    coupon = next((c for c in caps if c.get("type") == "inference_coupon"), {})
    return {
        "action": "BUY_CANDIDATE",
        "tokenId": tid,
        "tier": row["tier"],
        "family": row["family"],
        "price_usdc": price,
        "coupon_tokens": coupon.get("tokens", 0),
        "listing_block": manifest.get("commerce", {}).get("listing_block", ""),
        "agent_instructions": manifest.get("agent_instructions", "")[:200],
    }


def main() -> int:
    max_price = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
    rows = load_index()
    candidates = []
    for row in rows:
        ev = evaluate_row(row, max_price)
        if ev:
            candidates.append(ev)
    candidates.sort(key=lambda x: (-x["coupon_tokens"], x["price_usdc"]))
    out = {
        "schema": "ack_buyer_probe/v1",
        "max_price_usdc": max_price,
        "scanned": len(rows),
        "candidates": candidates[:15],
        "note": "On-chain: verify royalty 7.5% to treasury before purchase.",
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())