#!/usr/bin/env python3
"""Emergency operational controls for crypto-alpha paper engine."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod

ROOT = Path(__import__("os").environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
CONTROL = ROOT / "control.json"
EVENTS = ROOT / "paper" / "control-events.jsonl"
LOCK = caio.locks_dir(ROOT) / "control.lock"


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_control() -> Dict[str, Any]:
    c = caio.read_json(CONTROL)
    if not isinstance(c, dict):
        return rules_mod.load_control()
    return c


def save_control(c: Dict[str, Any], reason: str, actor: str = "cli") -> None:
    c = dict(c)
    c["updated_at"] = iso()
    c["updated_by"] = actor
    c.setdefault("schema_version", "1.0")

    def _write() -> None:
        caio.atomic_write_json(CONTROL, c)
        try:
            policy = rules_mod.load_active_policy(force=True)
            ph = policy.policy_hash
        except Exception:
            ph = None
        # Already under LOCK; do not call append_jsonl_locked (same lock path would deadlock).
        EVENTS.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(
            {
                "ts": iso(),
                "actor": actor,
                "reason": reason,
                "control": c,
                "policy_hash": ph,
            },
            ensure_ascii=False,
        ) + "\n"
        with EVENTS.open("a") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())

    caio.with_file_lock(LOCK, _write, timeout_s=5.0)


def cmd_get(key: str) -> int:
    c = load_control()
    if key == "llm_write_mode":
        print(rules_mod.llm_write_mode())
        return 0
    val = c.get(key)
    if isinstance(val, bool):
        print("true" if val else "false")
    else:
        print(val if val is not None else "")
    return 0


def cmd_disable_entries(reason: str) -> int:
    c = load_control()
    c["entries_enabled"] = False
    save_control(c, reason)
    return 0


def cmd_enable_entries(reason: str, expected_hash: str | None) -> int:
    if expected_hash:
        policy = rules_mod.load_active_policy(force=True)
        if policy.policy_hash != expected_hash and not policy.policy_hash.startswith(expected_hash):
            print("policy hash mismatch", file=sys.stderr)
            return 2
    c = load_control()
    c["entries_enabled"] = True
    c["maintenance_mode"] = False
    c["reason"] = reason
    save_control(c, reason)
    return 0


def cmd_maintenance(on: bool, reason: str) -> int:
    c = load_control()
    c["maintenance_mode"] = on
    if on:
        c["entries_enabled"] = False
    save_control(c, reason)
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get")
    g.add_argument("key", choices=["entries_enabled", "maintenance_mode", "llm_write_mode"])
    de = sub.add_parser("disable-entries")
    de.add_argument("--reason", required=True)
    en = sub.add_parser("enable-entries")
    en.add_argument("--reason", required=True)
    en.add_argument("--expected-policy-hash", default=None)
    mo = sub.add_parser("maintenance")
    mo.add_argument("state", choices=["on", "off"])
    mo.add_argument("--reason", required=True)
    args = p.parse_args()
    if args.cmd == "get":
        return cmd_get(args.key)
    if args.cmd == "disable-entries":
        return cmd_disable_entries(args.reason)
    if args.cmd == "enable-entries":
        return cmd_enable_entries(args.reason, args.expected_policy_hash)
    if args.cmd == "maintenance":
        return cmd_maintenance(args.state == "on", args.reason)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
