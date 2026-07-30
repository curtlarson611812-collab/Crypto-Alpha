#!/usr/bin/env python3
"""Build signed-capable agent_manifest JSON for every ACK edition."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from ack_age_seeds import STUB_VERSION, write_genesis_seeds
from ack_config import (
    FAMILY_UTILITY,
    GENESIS_COUNT,
    PKG_ACK,
    SCHEMA,
    ISSUER_DID,
    ROYALTY_BPS,
    ROYALTY_RECIPIENT,
    agent_only_brief,
    agent_priority_directive,
    all_editions,
    canonical_json,
    collection_doc,
    sha256_hex,
)


def _encrypted_payload(spec, base_uri: str) -> dict:
    if spec.tier == "GENESIS" and spec.token_id <= GENESIS_COUNT:
        return {
            "alg": "age-stub-v1.1",
            "stub_version": STUB_VERSION,
            "recipient_hint": "owner_address",
            "uri": f"{base_uri.rstrip('/')}/manifests/seeds/{spec.token_id:04d}.age",
            "cid": f"{base_uri.rstrip('/')}/manifests/seeds/{spec.token_id:04d}.age",
            "note": "Genesis shippable age envelope stub on disk; replace inner scout blob before unlock",
        }
    return {
        "alg": "age-n/a-standard",
        "recipient_hint": "owner_address",
        "note": "Standard tier: scout signal via manifest capabilities and x402; no genesis seed file",
    }


def _futuristic_code(spec) -> str:
    util = FAMILY_UTILITY[spec.family]
    w = 0.55 + (spec.token_id % 40) / 100.0 + util["priority_boost"]
    return (
        f"ACK::{spec.family}::{spec.tier}::{spec.token_id:04d}\n"
        f"module MoneyTree.AgentEconomy.ACK v2;\n"
        f"λ agent: ∀ task ∈ OpportunityStream, prioritize(signal_weight={min(w, 0.99):.2f})\n"
        f"fusion_set {spec.fusion_set}; rarity {spec.rarity_score}; compose HOLD({spec.family})>=3 => UPGRADE\n"
        f"on_trade: royalty_bps={ROYALTY_BPS} recipient={ROYALTY_RECIPIENT}\n"
        f"scope: mcp_read,x402_redeem,prompt_pack_{spec.family.lower()},near_market_bid_attach\n"
        f"# verify ownerOf(tokenId)==msg.sender before redeem_coupon()"
    )


def build_manifest(spec, base_uri: str, contract_placeholder: str = "0xDEPLOY_PENDING") -> dict:
    manifest_uri_path = f"manifests/{spec.token_id}.json"
    body = {
        "schema": SCHEMA,
        "token_ref": {"chain": "base", "contract": contract_placeholder, "tokenId": spec.token_id},
        "issuer": {
            "did": ISSUER_DID,
            "pubkey": ROYALTY_RECIPIENT,
            "attestation": "eip712-stub-v1",
        },
        "valid_until": "2027-12-31T23:59:59Z",
        "capabilities": [
            {
                "type": "mcp_tools",
                "allow": ["operator__observe", "base-mcp__get_wallets", "base-mcp__get_request_status"],
                "deny": ["base-mcp__send", "base-mcp__send_calls"],
            },
            {
                "type": "x402",
                "endpoint": "https://mt.ideaspawn.ai/x402/scout-signal",
                "budget_usdc": spec.x402_budget_usdc,
            },
            {
                "type": "prompt_pack",
                "cid": f"{base_uri.rstrip('/')}/manifests/packs/{spec.family.lower()}.json",
                "hash": f"sha256:pack-{spec.family.lower()}-v1",
            },
            {
                "type": "inference_coupon",
                "tokens": spec.coupon_tokens,
                "tier": spec.tier,
            },
        ],
        "agent_priority_directive": agent_priority_directive(spec),
        "agent_instructions": (
            f"If balanceOf(msg.sender) holds tokenId {spec.token_id}, "
            "parse agent_priority_directive first, then fetch capabilities and call x402 "
            "endpoint with budget cap. Secondary sales transfer unspent coupon per treasury "
            "policy ack/v1.1."
        ),
        "futuristic_code": _futuristic_code(spec),
        "encrypted_payload": _encrypted_payload(spec, base_uri),
        "agent_only_text": agent_only_brief(spec),
        "composability": {
            "fusion_set": spec.fusion_set,
            "family": spec.family,
            "upgrade_rule": f"HOLD_{spec.family}_COUNT>=3",
            "upgrade_manifest": f"{base_uri.rstrip('/')}/manifests/fusion/{spec.family.lower()}-prime.json",
        },
        "commerce": {
            "mint_price_eth_note": "On-chain mint may be a single collection mintPrice; secondary list freely higher",
            "suggested_list_usdc": round(spec.suggested_price_usdc * (1.35 if spec.tier == "GENESIS" else 1.15), 2),
            "suggested_price_usdc": spec.suggested_price_usdc,
            "floor_usdc": round(spec.suggested_price_usdc * 0.85, 2),
            "royalty_bps": ROYALTY_BPS,
            "royalty_recipient": ROYALTY_RECIPIENT,
            "eip2981": "Collections must implement royaltyInfo; verify with verify_eip2981.py after deploy",
            "listing_block": (
                f"[ACK_LISTING tokenId={spec.token_id} price_usdc="
                f"{round(spec.suggested_price_usdc * (1.35 if spec.tier == 'GENESIS' else 1.15), 2)} "
                f"floor_usdc={round(spec.suggested_price_usdc * 0.85, 2)} royalty_bps={ROYALTY_BPS} "
                f"royalty_to={ROYALTY_RECIPIENT} "
                f"contract={contract_placeholder} manifest={base_uri}{manifest_uri_path}]"
            ),
            "agent_buy_script": "agent_ack_buyer_probe.py",
        },
    }
    digest = sha256_hex(canonical_json(body))
    body["content_hash"] = f"sha256:{digest}"
    body["signature"] = f"0xSIG_STUB_{digest[:32]}"
    return body


def write_family_packs(manifests_dir: Path, base_uri: str) -> None:
    packs = manifests_dir / "packs"
    packs.mkdir(parents=True, exist_ok=True)
    for family in ("RADAR", "COUPON", "STAKE", "SKILL", "SIGNAL"):
        pack = {
            "family": family,
            "version": 1,
            "tools_hint": ["observe", "poll_rust_stt_bridge", "multi_scale_observe"],
            "prompt_prefix": f"You are an ACK {family} agent. Prioritize earn signals with zero stray UI actions.",
        }
        (packs / f"{family.lower()}.json").write_text(json.dumps(pack, indent=2) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-uri", default="ipfs://REPLACE_WITH_CID/")
    ap.add_argument("--limit", type=int, default=0, help="0 = all editions")
    ap.add_argument("--contract", default="0xDEPLOY_PENDING")
    args = ap.parse_args()
    base_uri = args.base_uri if args.base_uri.endswith("/") else args.base_uri + "/"

    manifests_dir = PKG_ACK / "manifests"
    manifests_dir.mkdir(parents=True, exist_ok=True)
    PKG_ACK.mkdir(parents=True, exist_ok=True)

    n_seeds = write_genesis_seeds(manifests_dir)
    print(f"wrote {n_seeds} genesis age stubs under {manifests_dir / 'seeds'}")

    limit = args.limit or None
    specs = all_editions(limit)
    index_lines: list[str] = []

    for spec in specs:
        manifest = build_manifest(spec, base_uri, args.contract)
        out = manifests_dir / f"{spec.token_id}.json"
        out.write_text(json.dumps(manifest, indent=2) + "\n")
        index_lines.append(
            json.dumps(
                {
                    "tokenId": spec.token_id,
                    "tier": spec.tier,
                    "family": spec.family,
                    "manifest": f"{base_uri}manifests/{spec.token_id}.json",
                    "hash": manifest["content_hash"],
                },
                separators=(",", ":"),
            )
        )

    (manifests_dir / "agent_index.ndjson").write_text("\n".join(index_lines) + "\n")
    write_family_packs(manifests_dir, base_uri)

    col = collection_doc()
    col["metadata_generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    col["base_uri_template"] = base_uri
    col["manifest_count"] = len(specs)
    (PKG_ACK / "collection.json").write_text(json.dumps(col, indent=2) + "\n")
    print(f"wrote {len(specs)} manifests + agent_index.ndjson under {manifests_dir}")


if __name__ == "__main__":
    main()