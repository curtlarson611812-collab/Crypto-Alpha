"""Shippable age-format seed stubs for ACK Genesis 1–100 (v1.1).

Stubs are machine-readable envelopes on disk at manifests/seeds/NNNN.age.
Production mint can replace inner scout blob with real age encryption without
changing manifest URIs.
"""
from __future__ import annotations

from pathlib import Path

from ack_config import FAMILY_UTILITY, GENESIS_COUNT, PKG_ACK, edition_spec, sha256_hex

STUB_VERSION = "ack-age-stub-v1.1"
STUB_HEADER = "age-encryption.org/v1"
STUB_RECIPIENT_PLACEHOLDER = "age1ackgenesisstub0000000000000000000000000000000000000000000000"


def genesis_seed_body(token_id: int) -> str:
    if token_id < 1 or token_id > GENESIS_COUNT:
        raise ValueError(f"genesis seed only for 1..{GENESIS_COUNT}, got {token_id}")
    inner = genesis_inner_payload(token_id)
    integrity = sha256_hex(inner)
    lines = [
        STUB_HEADER,
        f"-> {STUB_RECIPIENT_PLACEHOLDER}",
        "",
        f"# {STUB_VERSION}",
        f"# token_id: {token_id:04d}",
        f"# integrity: sha256:{integrity}",
        "---",
        inner,
        "---",
        f"# decrypt_note: owner_wallet_wrap_before_mainnet_unlock",
        f"# manifest_schema: ack/v1.1",
    ]
    return "\n".join(lines) + "\n"


def write_genesis_seeds(manifests_dir: Path | None = None) -> int:
    root = manifests_dir or (PKG_ACK / "manifests")
    seeds = root / "seeds"
    seeds.mkdir(parents=True, exist_ok=True)
    for tid in range(1, GENESIS_COUNT + 1):
        path = seeds / f"{tid:04d}.age"
        path.write_text(genesis_seed_body(tid), encoding="utf-8")
    readme = seeds / "README-AGE-STUBS.md"
    readme.write_text(
        "# ACK Genesis age seed stubs (v1.1)\n\n"
        f"Files `0001.age` … `{GENESIS_COUNT:04d}.age` are **shippable stubs** referenced by "
        "`encrypted_payload` on Genesis manifests. Format mimics age envelope headers; "
        "inner `ACK_SEED|…` is integrity-hashed. Replace with real `age` encryption "
        "before unlocking production scout payloads.\n\n"
        f"- stub_version: `{STUB_VERSION}`\n"
        f"- non-Genesis tokens (101–500): no on-disk seed; `encrypted_payload.alg` = `age-n/a-standard`\n",
        encoding="utf-8",
    )
    return GENESIS_COUNT


def genesis_inner_payload(token_id: int) -> str:
    spec = edition_spec(token_id)
    util = FAMILY_UTILITY[spec.family]
    return (
        f"ACK_SEED|token={token_id}|tier=GENESIS|family={spec.family}|"
        f"fusion={spec.fusion_set}|coupon={spec.coupon_tokens}|"
        f"x402={spec.x402_budget_usdc}|utility={util['priority_boost']:.2f}|"
        f"scout_signal=encrypted_placeholder_v1.1"
    )