#!/usr/bin/env python3
"""Deterministic SHA-256 over hot-path source files."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Tuple

SCRIPTS = Path("/data/moneytree-src/scripts")
AGENT = Path("/data/moneytree-src/agents/templates/internal_improvement/Crypto_Alpha_Trader.md")

ALLOWLIST = [
    SCRIPTS / "crypto-alpha-sense.py",
    SCRIPTS / "crypto-alpha-mark.py",
    SCRIPTS / "crypto_alpha_state.py",
    SCRIPTS / "crypto_alpha_rules.py",
    SCRIPTS / "crypto_alpha_io.py",
    SCRIPTS / "crypto_alpha_adapt.py",
    SCRIPTS / "crypto_alpha_safety.py",
    SCRIPTS / "crypto_alpha_arb_credibility.py",
    SCRIPTS / "crypto-alpha-tune.py",
    SCRIPTS / "crypto-alpha-paper-reset.py",
    SCRIPTS / "crypto-alpha-run.sh",
    SCRIPTS / "crypto-alpha-control.py",
    SCRIPTS / "crypto-alpha-source-hash.py",
    SCRIPTS / "crypto-alpha-health.py",
    SCRIPTS / "crypto-alpha-self-correct.py",
    SCRIPTS / "arb-paper-loop.py",
    AGENT,
]


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def combined_hash() -> Tuple[str, Dict[str, str]]:
    parts: List[str] = []
    components: Dict[str, str] = {}
    for path in sorted(ALLOWLIST, key=lambda p: str(p)):
        if not path.exists():
            raise FileNotFoundError(path)
        digest = file_sha256(path)
        components[str(path)] = digest
        parts.append(f"{path}:{digest}")
    combined = hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()
    return combined, components


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    combined, components = combined_hash()
    if args.json:
        print(json.dumps({"source_hash": combined, "components": components}, indent=2))
    else:
        print(combined)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
