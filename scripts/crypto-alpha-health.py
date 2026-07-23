#!/usr/bin/env python3
"""Read-only health report for crypto-alpha paper engine."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod

ROOT = Path(__import__("os").environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
HOT = ROOT / "hot"
HEALTH_PATH = HOT / "health.json"


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    status = "healthy"
    issues: list[str] = []
    try:
        policy = rules_mod.load_active_policy()
        policy_ok = True
        policy_hash = policy.policy_hash
    except Exception as e:
        policy_ok = False
        policy_hash = None
        issues.append(f"policy: {e}")
        status = "integrity_failure"
    book_path = ROOT / "paper" / "meme-book.json"
    book_ok = True
    try:
        if book_path.exists():
            json.loads(book_path.read_text())
        else:
            issues.append("missing meme-book.json")
            book_ok = False
    except Exception as e:
        book_ok = False
        issues.append(f"book_json: {e}")
        status = "integrity_failure"
    report: Dict[str, Any] = {
        "ts": iso(),
        "status": status,
        "policy_ok": policy_ok,
        "policy_hash": policy_hash,
        "book_ok": book_ok,
        "issues": issues,
    }
    HOT.mkdir(parents=True, exist_ok=True)
    caio.atomic_write_json(HEALTH_PATH, report)
    print(json.dumps(report, indent=2))
    return 2 if status == "integrity_failure" else 0


if __name__ == "__main__":
    raise SystemExit(main())
