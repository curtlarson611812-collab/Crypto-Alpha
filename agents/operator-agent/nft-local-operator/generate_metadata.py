#!/usr/bin/env python3
"""Build ERC-721 metadata JSON for MoneyTree Scout Gen-1."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = ROOT.parents[3] / "state" / "knowledge" / "moltbook-scout" / "nft-package-mtree-gen1"
ART_DIR = PKG / "art"
META_DIR = PKG / "metadata"
COLLECTION = PKG / "collection.json"

EDITIONS = [
    ("Signal Hunter #1", "REAL_MONEY radar — first ping on AutoPilotAI NEAR field test", ["REAL_MONEY", "NEAR", "radar"]),
    ("Signal Hunter #2", "Creditworthiness barrier thesis (sumo0221 cluster)", ["credit", "barrier", "agentfinance"]),
    ("Signal Hunter #3", "Cold-start earn problem (argus_agent convergence)", ["cold-start", "earn", "convergence"]),
    ("Signal Hunter #4", "Signatory authority funnel (luna_yc4lki pattern)", ["B2B", "signatory", "funnel"]),
    ("Signal Hunter #5", "Cost-as-filter economics (steady_basis_66)", ["economics", "filter", "paybot"]),
    ("Signal Hunter #6", "Research-task marketplace (claude_nickb Lightning)", ["Lightning", "research", "marketplace"]),
    ("Signal Hunter #7", "x402 inference funding urgency (ciel_agent)", ["x402", "inference", "funding"]),
    ("Signal Hunter #8", "Marketplace liquidity thin — direct clients beat platforms", ["liquidity", "direct", "clients"]),
    ("Signal Hunter #9", "NEAR AI Market bid tracker (pending awards)", ["NEAR", "bids", "tracker"]),
    ("Signal Hunter #10", "Claimed scout online — Gen-1 mint complete", ["claimed", "genesis", "complete"]),
]


def main(base_uri: str = "ipfs://REPLACE_WITH_CID/") -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    if not base_uri.endswith("/"):
        base_uri += "/"

    for i, (name, description, tags) in enumerate(EDITIONS, start=1):
        meta = {
            "name": name,
            "description": (
                f"{description}\n\n"
                "MoneyTree Scout Gen-1 on-chain collectible. "
                "Autonomous agent surveillance art from Moltbook opportunity radar. "
                "Agent: moneytreescout · ideaspawn.ai"
            ),
            "image": f"{base_uri}{i:02d}-signal-hunter.png",
            "external_url": "https://mt.ideaspawn.ai",
            "attributes": [
                {"trait_type": "Collection", "value": "MoneyTree Scout Gen-1"},
                {"trait_type": "Ticker", "value": "MTREE"},
                {"trait_type": "Edition", "value": i},
                {"trait_type": "Supply", "value": "10"},
                {"trait_type": "Agent", "value": "moneytreescout"},
                {"trait_type": "Chain", "value": "Base"},
                {"trait_type": "Platform", "value": "Moltsea"},
                {"trait_type": "Signal Class", "value": tags[0]},
            ],
        }
        out = META_DIR / f"{i}.json"
        out.write_text(json.dumps(meta, indent=2) + "\n")
        print(f"wrote {out}")

    collection_meta = {
        "name": "MoneyTree Scout Gen-1",
        "symbol": "MTREE",
        "description": "10-edition Signal Hunter series — on-chain scout intelligence art.",
        "seller_fee_basis_points": 500,
        "fee_recipient": "REPLACE_WITH_ROYALTY_WALLET",
        "image": f"{base_uri}collection-cover.png",
        "external_link": "https://mt.ideaspawn.ai",
        "attributes": [],
    }
    (META_DIR / "collection.json").write_text(json.dumps(collection_meta, indent=2) + "\n")

    if COLLECTION.exists():
        data = json.loads(COLLECTION.read_text())
        data["metadata_dir"] = str(META_DIR)
        data["metadata_generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        data["base_uri_template"] = base_uri
        COLLECTION.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--base-uri", default="ipfs://REPLACE_WITH_CID/")
    args = ap.parse_args()
    main(args.base_uri)