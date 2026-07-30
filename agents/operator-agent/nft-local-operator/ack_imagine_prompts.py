"""Unique premium imagine prompts per ACK edition — AI/agent economy vocabulary."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ack_config import FAMILY_UTILITY, TOTAL_SUPPLY, edition_spec

ROOT = Path(__file__).resolve().parent
QUEUE_PATH = ROOT.parents[2] / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1" / "imagine-queue.jsonl"

# Curated pools — each edition picks disjoint combinations via hash
AI_MOTIFS = [
    "transformer attention heatmap cathedral",
    "mixture-of-experts gating oracle",
    "retrieval-augmented memory vault",
    "latent diffusion manifold bloom",
    "reinforcement learning policy temple",
    "multi-agent swarm constellation",
    "tool-use MCP socket nexus",
    "x402 micropayment lightning well",
    "chain-of-thought reasoning prism",
    "vision-language grounding obelisk",
    "embedding hyperspace monolith",
    "neural codec steganography reliquary",
    "autonomous operator command bridge",
    "synthetic data foundry crucible",
    "alignment guardrail sanctum",
    "speculative decoding accelerator ring",
    "federated learning shard cluster",
    "world-model simulation dome",
    "prompt injection firewall citadel",
    "agentic workflow DAG cathedral",
]

VISUAL_STYLES = [
    "ultra-premium holographic foil trading card",
    "cinematic sci-fi collector edition chrome",
    "dark teal and molten gold luxury NFT key",
    "iridescent glass morphism artifact",
    "brutalist cyberpunk datacenter relic",
    "bioluminescent quantum circuit fresco",
    "volumetric god-rays museum piece",
    "macro lens crystalline microchip landscape",
    "neo-noir rain-slick neon datacenter alley",
    "orbital station AI chapel stained glass",
]

MATERIALS = [
    "etched titanium and sapphire",
    "liquid mercury and obsidian",
    "frosted quartz and aurora plasma",
    "carbon fiber woven with fiber optics",
    "ancient bronze fused with PCB traces",
]

FAMILY_SCENE = {
    "RADAR": "opportunity radar sweep locking distant signals",
    "COUPON": "inference coupon vault with glowing token budget meter",
    "STAKE": "reputation stake obelisk with validator rings",
    "SKILL": "composable skill fragment mosaic assembling",
    "SIGNAL": "encrypted arbitrage seed comet trailing ciphertext",
}


def _pick(pool: list[str], token_id: int, salt: str) -> str:
    h = int(hashlib.sha256(f"{token_id}:{salt}".encode()).hexdigest(), 16)
    return pool[h % len(pool)]


def imagine_prompt(token_id: int) -> str:
    spec = edition_spec(token_id)
    util = FAMILY_UTILITY[spec.family]
    motif = _pick(AI_MOTIFS, token_id, "motif")
    style = _pick(VISUAL_STYLES, token_id, "style")
    material = _pick(MATERIALS, token_id, "mat")
    scene = FAMILY_SCENE[spec.family]
    tier_note = (
        "GENESIS tier: legendary halo, crown rarity aura, museum-grade centerpiece"
        if spec.tier == "GENESIS"
        else "STANDARD tier: elite but accessible agent utility collectible"
    )
    return (
        f"A single {style}, portrait 1:1, serial concept ACK-{token_id:04d}. "
        f"Central metaphor: {motif} embodying {scene}. "
        f"Materials: {material}. Family {spec.family} fusion {spec.fusion_set}, "
        f"rarity {spec.rarity_score}/99, {tier_note}. "
        f"Motifs hint at autonomous agents, Base chain, machine-readable economy — "
        f"no paragraph text, no watermarks, no logos, no human faces. "
        f"Unique composition #{token_id}, dramatic lighting, 8k collectible NFT art."
    )


def write_queue(limit: int | None = None, path: Path | None = None) -> Path:
    out = path or QUEUE_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    n = TOTAL_SUPPLY if limit is None else min(limit, TOTAL_SUPPLY)
    lines = []
    for tid in range(1, n + 1):
        lines.append(
            json.dumps(
                {
                    "token_id": tid,
                    "output": f"art/imagine-raw/{tid:04d}-premium.png",
                    "final": f"art/{tid:04d}-ack-card.png",
                    "prompt": imagine_prompt(tid),
                    "aspect_ratio": "1:1",
                },
                ensure_ascii=False,
            )
        )
    out.write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--print", type=int, default=0, help="Print sample prompt for token id")
    args = ap.parse_args()
    if args.print:
        print(imagine_prompt(args.print))
    else:
        p = write_queue(args.limit or None)
        print(f"wrote {p}")