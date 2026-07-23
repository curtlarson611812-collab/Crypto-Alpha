#!/usr/bin/env python3
"""Extended health checks for crypto-alpha paper engine."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod

ROOT = Path(__import__("os").environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
HOT = ROOT / "hot"
HEALTH_PATH = HOT / "health.json"
SCRIPTS = Path("/data/moneytree-src/scripts")


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    status = "healthy"
    issues: List[str] = []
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
    for rel in (
        "paper/watchlist.json",
        "paper/engine-state.json",
        "paper/entry-journal.json",
        "hot/runtime-manifest.json",
    ):
        p = ROOT / rel
        if not p.exists():
            issues.append(f"missing {rel}")
            if status == "healthy":
                status = "degraded"
    manifest_path = ROOT / "paper" / "cycle-manifest.json"
    target_reset = None
    if manifest_path.exists():
        try:
            target_reset = json.loads(manifest_path.read_text()).get("target_reset_at")
        except Exception:
            issues.append("cycle-manifest unreadable")
    entries_ok, entries_reason = rules_mod.entries_enabled()
    report: Dict[str, Any] = {
        "ts": iso(),
        "status": status,
        "policy_ok": policy_ok,
        "policy_hash": policy_hash,
        "book_ok": book_ok,
        "entries_enabled": entries_ok,
        "entries_reason": entries_reason,
        "target_reset_at": target_reset,
        "issues": issues,
    }
    HOT.mkdir(parents=True, exist_ok=True)
    caio.atomic_write_json(HEALTH_PATH, report)
    print(json.dumps(report, indent=2))
    return 2 if status == "integrity_failure" else 0


if __name__ == "__main__":
    raise SystemExit(main())
