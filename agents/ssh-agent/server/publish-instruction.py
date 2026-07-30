#!/usr/bin/env python3
"""
Helper for the Server Organizer (or human) to easily publish new instructions
into the pending queue so the local side (Local Grok / Operator Agent) can pick them up.

Usage (on the server):
    python publish-instruction.py --action research --target "peptides-china" \
        --details "Deep research on current export controls..." --priority high
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import uuid

PENDING_DIR = Path("/data/state/instructions/pending")
PENDING_DIR.mkdir(parents=True, exist_ok=True)

# Mirror of client-side minimal schema for consistency (server publish enforcement)
INSTRUCTION_REQUIRED = ["id", "timestamp", "source", "priority", "action", "target", "details"]
ALLOWED_PRIORITIES = {"low", "medium", "high", "critical"}


def _validate_instruction(d: dict) -> tuple[bool, str]:
    missing = [f for f in INSTRUCTION_REQUIRED if f not in d or not d.get(f)]
    if missing:
        return False, f"missing: {missing}"
    if d.get("priority") not in ALLOWED_PRIORITIES:
        return False, f"bad priority: {d.get('priority')}"
    return True, "ok"


def publish_instruction(action: str, target: str, details: str, priority: str = "medium",
                        deadline: str | None = None, context: str | None = None):
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    short_id = uuid.uuid4().hex[:8]
    filename = f"{timestamp}-{action}-{short_id}.json"

    instruction = {
        "id": f"{timestamp}-{action}-{short_id}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "server-organizer",
        "priority": priority,
        "action": action,
        "target": target,
        "details": details,
        "deadline": deadline,
        "context": context or "",
        "requires_response": True,
        "response_format": "structured-report"
    }

    ok, reason = _validate_instruction(instruction)
    if not ok:
        print(f"ERROR: Refusing to publish invalid instruction: {reason}", file=sys.stderr)
        sys.exit(2)

    filepath = PENDING_DIR / filename
    filepath.write_text(json.dumps(instruction, indent=2))

    print(f"Published instruction: {filename}")
    print(f"Location: {filepath}")
    return filepath


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish a new instruction for the local side")
    parser.add_argument("--action", required=True, help="Action type (research, implement, review, operator-task, etc.)")
    parser.add_argument("--target", required=True, help="What or who this is for")
    parser.add_argument("--details", required=True, help="Full details/instructions")
    parser.add_argument("--priority", default="medium", choices=["low", "medium", "high", "critical"])
    parser.add_argument("--deadline", default=None)
    parser.add_argument("--context", default=None)

    args = parser.parse_args()

    publish_instruction(
        action=args.action,
        target=args.target,
        details=args.details,
        priority=args.priority,
        deadline=args.deadline,
        context=args.context
    )
