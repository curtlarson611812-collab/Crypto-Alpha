#!/usr/bin/env python3
"""
Quick helper the Organizer can call to get a compact SSH Channel health + pending summary.
"""

from pathlib import Path
import json
from datetime import datetime, timezone

try:
    from organizer.paths import INSTRUCTIONS_ROOT
    PENDING = INSTRUCTIONS_ROOT / "pending"
    RESPONSES = INSTRUCTIONS_ROOT / "responses-from-local"
except ImportError:
    PENDING = Path("/data/state/instructions/pending")
    RESPONSES = Path("/data/state/instructions/responses-from-local")

def get_channel_summary() -> str:
    pending = sorted(PENDING.glob("*.json"))
    responses = sorted(RESPONSES.glob("*.json"), reverse=True)[:5]

    lines = []
    lines.append("## SSH Channel Health Snapshot")
    lines.append(f"- Pending instructions: {len(pending)}")
    lines.append(f"- Total responses received: {len(list(RESPONSES.glob('*.json')))}")

    if pending:
        lines.append("\n**Top pending:**")
        for p in pending[:3]:
            try:
                d = json.loads(p.read_text())
                lines.append(f"- {d.get('id', p.name)} | {d.get('action','?')} → {d.get('target','?')}")
            except:
                lines.append(f"- {p.name} (unreadable)")

    if responses:
        lines.append("\n**Recent responses:**")
        for r in responses:
            try:
                d = json.loads(r.read_text())
                lines.append(f"- {d.get('in_response_to', r.name)} | {d.get('status','?')}")
            except:
                lines.append(f"- {r.name} (unreadable)")

    return "\n".join(lines)

if __name__ == "__main__":
    print(get_channel_summary())
