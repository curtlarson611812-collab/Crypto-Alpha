#!/usr/bin/env python3
"""Scan failed_trades/; append warm lessons + MEMORY next-actions hint. No live trading."""
from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime, timezone
import sys
sys.path.insert(0, "/data/moneytree-src/scripts")
from crypto_alpha_memory import WarmStore, FAILED, ROOT

def main() -> int:
    warm = WarmStore()
    fails = sorted(FAILED.glob("*.json"))[-20:]
    if not fails:
        print(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "failed_n": 0}))
        return 0
    notes = []
    for p in fails:
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        reason = d.get("reason") or "unknown"
        warm.add_lesson(
            kind="fail_review",
            summary=f"review {p.name}: {reason}",
            pattern=reason,
            payload=d,
        )
        notes.append(reason)
    # Hint file for next Composer run
    hint = ROOT / "hot" / "self-correct-hint.md"
    hint.write_text(
        "# Self-correct hint\n\n"
        f"Failed trades reviewed: {len(fails)}\n"
        f"Reasons: {', '.join(sorted(set(notes))[:12])}\n\n"
        "Next Composer run: adjust sense filters / playbook; do not retry high prey_risk live.\n"
    )
    print(json.dumps({"failed_n": len(fails), "reasons": notes[:10], "hint": str(hint)}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
