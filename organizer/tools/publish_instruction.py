#!/usr/bin/env python3
"""
Simple helper for the Organizer (or manual use) to publish well-formed instructions
into the SSH channel pending queue.

Usage:
    python3 publish_instruction.py --id "2026-05-31T04-30-00-foo" \
        --priority high \
        --action research \
        --target "some-topic" \
        --details "..." \
        --deadline "2026-06-02"
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

try:
    from organizer.paths import INSTRUCTIONS_ROOT
    PENDING = INSTRUCTIONS_ROOT / "pending"
except ImportError:
    PENDING = Path("/data/state/instructions/pending")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--priority", default="medium", choices=["low", "medium", "high", "critical"])
    parser.add_argument("--action", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--details", required=True)
    parser.add_argument("--deadline", required=True)
    parser.add_argument("--context", default="")
    args = parser.parse_args()

    instr = {
        "id": args.id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds") + "Z",
        "source": "server-organizer",
        "priority": args.priority,
        "action": args.action,
        "target": args.target,
        "details": args.details,
        "deadline": args.deadline,
        "context": args.context,
    }

    path = PENDING / f"{args.id}.json"
    path.write_text(json.dumps(instr, indent=2), encoding="utf-8")
    print(f"Published: {path}")

if __name__ == "__main__":
    main()
