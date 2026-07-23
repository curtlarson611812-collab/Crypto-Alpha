#!/usr/bin/env python3
"""Pre-reset checklist for Phase E (no book mutation unless --write-checklist only)."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod

ROOT = Path(__import__("os").environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
CHECKLIST = ROOT / "hot" / "phase-e-checklist.json"
RESET = Path("/data/moneytree-src/scripts/crypto-alpha-paper-reset.py")


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    issues = []
    manifest = {}
    mp = ROOT / "paper" / "cycle-manifest.json"
    if mp.exists():
        manifest = json.loads(mp.read_text())
    try:
        policy = rules_mod.load_active_policy()
        policy_hash = policy.policy_hash
        policy_id = policy.policy_id
    except Exception as e:
        policy_hash = None
        policy_id = None
        issues.append(str(e))
    dry = subprocess.run(
        [sys.executable, str(RESET), "--dry-run", "--force"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    dry_out: Dict[str, Any] = {}
    if dry.returncode == 0:
        try:
            dry_out = json.loads(dry.stdout)
        except Exception:
            issues.append("dry_run_json_parse_failed")
    else:
        issues.append(f"dry_run_rc={dry.returncode}")
    ut = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "/data/moneytree-src/tests/crypto_alpha",
            "-q",
        ],
        capture_output=True,
        text=True,
        timeout=120,
        env={**__import__("os").environ, "PYTHONPATH": "/data/moneytree-src/scripts"},
    )
    sh = subprocess.run(
        [sys.executable, "/data/moneytree-src/scripts/crypto-alpha-source-hash.py"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    entries_ok, entries_reason = rules_mod.entries_enabled()
    checklist = {
        "ts": iso(),
        "phase": "E_prep",
        "target_reset_at": manifest.get("target_reset_at"),
        "current_cycle": manifest.get("current_cycle"),
        "entries_enabled": entries_ok,
        "entries_reason": entries_reason,
        "active_policy_id": policy_id,
        "active_policy_hash": policy_hash,
        "cycle2_dry_run": dry_out,
        "source_hash": (sh.stdout or "").strip(),
        "unittest_ok": ut.returncode == 0,
        "unittest_summary": (ut.stderr or ut.stdout or "")[-500:],
        "issues": issues,
        "ready_for_reset": ut.returncode == 0 and dry.returncode == 0 and policy_hash is not None,
        "post_reset_steps": [
            "python3 crypto-alpha-paper-reset.py --reason cycle_1_complete",
            "python3 crypto-alpha-control.py enable-entries --reason cycle2_canary --expected-policy-hash <cycle2_hash>",
            "one sense + one mark; verify funnel and K=3",
        ],
    }
    CHECKLIST.parent.mkdir(parents=True, exist_ok=True)
    caio.atomic_write_json(CHECKLIST, checklist)
    print(json.dumps(checklist, indent=2))
    return 0 if checklist["ready_for_reset"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
