#!/usr/bin/env python3
"""ERC-721 metadata + OpenSea-style collection doc for ACK v1.1.

Moltsea / OpenSea tokenURI = {baseURI}{tokenId}.json (flat metadata CID root).
Images use a *separate* art CID (Gen-1 pattern): image = {art_uri}{NNNN}-ack-card.png
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from ack_config import (
    PKG_ACK,
    COLLECTION_NAME,
    COLLECTION_SYMBOL,
    EXTERNAL_URL,
    ROYALTY_BPS,
    ROYALTY_RECIPIENT,
    SCHEMA,
    TOTAL_SUPPLY,
    agent_only_brief,
    agent_priority_directive,
    all_editions,
    collection_doc,
    token_external_url,
)


def _slash(u: str) -> str:
    return u if u.endswith("/") else u + "/"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--base-uri",
        default="ipfs://REPLACE_WITH_METADATA_CID/",
        help="Contract baseURI (metadata root CID). tokenURI = baseURI + tokenId + '.json'",
    )
    ap.add_argument(
        "--art-uri",
        default="",
        help="Art root CID for image fields. Default: same as --base-uri (legacy nested art/).",
    )
    ap.add_argument(
        "--manifest-uri",
        default="",
        help="Optional manifests root CID. Default: same as --base-uri.",
    )
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument(
        "--flat-ipfs-stage",
        action="store_true",
        help="Also write Gen-1-style ipfs-stage/metadata/{id}.json + copy cards to ipfs-stage/art/",
    )
    args = ap.parse_args()
    base_uri = _slash(args.base_uri)
    art_uri = _slash(args.art_uri) if args.art_uri else base_uri
    manifest_uri = _slash(args.manifest_uri) if args.manifest_uri else base_uri
    use_flat_art_names = bool(args.art_uri) or args.flat_ipfs_stage

    meta_dir = PKG_ACK / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)
    stage_meta = PKG_ACK / "ipfs-stage" / "metadata"
    stage_art = PKG_ACK / "ipfs-stage" / "art"
    if args.flat_ipfs_stage:
        stage_meta.mkdir(parents=True, exist_ok=True)
        stage_art.mkdir(parents=True, exist_ok=True)

    limit = args.limit or None
    specs = all_editions(limit)

    for spec in specs:
        name = f"ACK-{spec.tier}-{spec.token_id:04d}"
        human = (
            f"Premium holographic key · {spec.family} · {spec.tier} · rarity {spec.rarity_score}/99. "
            f"Inference coupon + x402 budget + composable fusion set {spec.fusion_set}. "
            f"Built for autonomous agent economies on Base."
        )
        art_name = f"{spec.token_id:04d}-ack-card.png"
        if use_flat_art_names:
            image = f"{art_uri}{art_name}"
        else:
            image = f"{art_uri}art/{art_name}"
        list_price = round(spec.suggested_price_usdc * (1.35 if spec.tier == "GENESIS" else 1.15), 2)
        # Manifests stay under package path unless dedicated manifest CID is provided with flat names
        if args.manifest_uri and use_flat_art_names:
            man_uri = f"{manifest_uri}{spec.token_id}.manifest.json"
        else:
            man_uri = f"{manifest_uri}manifests/{spec.token_id}.json"
        meta = {
            "name": name,
            "description": human,
            "image": image,
            "external_url": token_external_url(spec.token_id),
            "attributes": [
                {"trait_type": "Collection", "value": COLLECTION_NAME},
                {"trait_type": "Symbol", "value": COLLECTION_SYMBOL},
                {"trait_type": "Tier", "value": spec.tier},
                {"trait_type": "Family", "value": spec.family},
                {"trait_type": "Edition", "value": spec.token_id, "display_type": "number"},
                {"trait_type": "Supply", "value": str(TOTAL_SUPPLY)},
                {"trait_type": "CouponTokens", "value": spec.coupon_tokens, "display_type": "number"},
                {"trait_type": "x402BudgetUSDC", "value": spec.x402_budget_usdc},
                {"trait_type": "SuggestedPriceUSDC", "value": spec.suggested_price_usdc, "display_type": "number"},
                {"trait_type": "SuggestedListUSDC", "value": list_price, "display_type": "number"},
                {"trait_type": "RarityScore", "value": spec.rarity_score, "display_type": "number"},
                {"trait_type": "FusionSet", "value": spec.fusion_set},
                {"trait_type": "RoyaltyBpsPolicy", "value": ROYALTY_BPS, "display_type": "number"},
            ],
            "properties": {
                "agent_manifest_uri": man_uri,
                "agent_schema": SCHEMA,
                "agent_priority_directive": agent_priority_directive(spec),
                "agent_only_text": agent_only_brief(spec),
                "human_summary": human,
                "category": "agent_utility",
                "composability": f"HOLD_3x_{spec.family}_UPGRADE",
                "eip2981_note": "Collection-level royaltyInfo; verify post-deploy with verify_eip2981.py",
                "royalty_recipient_policy": ROYALTY_RECIPIENT,
                "royalty_bps_policy": ROYALTY_BPS,
            },
        }
        (meta_dir / f"{spec.token_id}.json").write_text(json.dumps(meta, indent=2) + "\n")
        if args.flat_ipfs_stage:
            (stage_meta / f"{spec.token_id}.json").write_text(json.dumps(meta, indent=2) + "\n")
            src = PKG_ACK / "art" / art_name
            if src.exists():
                shutil.copy2(src, stage_art / art_name)

    cover_path = "collection-cover.png" if use_flat_art_names else "art/collection-cover.png"
    collection_meta = {
        "name": COLLECTION_NAME,
        "symbol": COLLECTION_SYMBOL,
        "description": (
            "500 Agent Capability Keys — machine-verifiable manifests, inference coupons, "
            "x402 budgets, and composable skill families for autonomous agents. "
            "Secondary list prices are independent of on-chain mint price. "
            f"Royalty policy {ROYALTY_BPS} bps → {ROYALTY_RECIPIENT} (OpenSea fee_recipient); "
            "on-chain EIP-2981 follows Moltsea collection royaltyInfo."
        ),
        "seller_fee_basis_points": ROYALTY_BPS,
        "fee_recipient": ROYALTY_RECIPIENT,
        "image": f"{art_uri}{cover_path}",
        "external_link": EXTERNAL_URL,  # collection gallery, not control panel
    }
    (meta_dir / "collection.json").write_text(json.dumps(collection_meta, indent=2) + "\n")
    if args.flat_ipfs_stage:
        (stage_meta / "collection.json").write_text(json.dumps(collection_meta, indent=2) + "\n")
        cover_src = PKG_ACK / "art" / "collection-cover.png"
        if cover_src.exists():
            shutil.copy2(cover_src, stage_art / "collection-cover.png")

    col = collection_doc()
    col["metadata_dir"] = str(meta_dir)
    col["metadata_generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    col["base_uri_template"] = base_uri
    col["art_uri_template"] = art_uri
    col["ipfs_layout"] = "dual_cid_gen1_style" if use_flat_art_names else "single_package"
    (PKG_ACK / "collection.json").write_text(json.dumps(col, indent=2) + "\n")
    print(f"wrote {len(specs)} token metadata files under {meta_dir}")
    if args.flat_ipfs_stage:
        n_art = len(list(stage_art.glob("*-ack-card.png")))
        print(f"ipfs-stage ready: metadata={stage_meta} art_cards={n_art}")


if __name__ == "__main__":
    main()
