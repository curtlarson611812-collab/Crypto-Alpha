#!/usr/bin/env python3
"""
Ultra-verbose Flight Recorder for the Operator Agent.

Records:
- Before/after screenshots
- Structured action logs (JSONL)
- Optional human transcripts
- Vision descriptions

All data stays local by default. Only curated artifacts are sent via the SSH channel.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

class FlightRecorder:
    def __init__(self, base_dir: Optional[Path] = None):
        if base_dir is None:
            base_dir = Path.home() / ".moneytree" / "operator" / "flight_recorder"
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.session_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        self.session_dir = self.base_dir / self.session_id
        self.session_dir.mkdir(parents=True, exist_ok=True)

        self.log_file = self.session_dir / "actions.jsonl"
        self.screenshots_dir = self.session_dir / "screenshots"
        self.screenshots_dir.mkdir(exist_ok=True)

        self.metadata = {
            "session_id": self.session_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "agent": "operator-agent",
            "version": "0.1-action"
        }

    def record_action(
        self,
        action_type: str,
        params: Dict[str, Any],
        result: Dict[str, Any],
        before_screenshot: Optional[Path] = None,
        after_screenshot: Optional[Path] = None,
        vision_description: Optional[str] = None,
        human_note: Optional[str] = None
    ) -> Dict[str, Any]:
        """Record a single action with full context."""
        timestamp = datetime.now(timezone.utc).isoformat()

        entry = {
            "timestamp": timestamp,
            "action_type": action_type,
            "params": params,
            "result": result,
            "vision_description": vision_description,
            "human_note": human_note,
            "before_screenshot": str(before_screenshot) if before_screenshot else None,
            "after_screenshot": str(after_screenshot) if after_screenshot else None,
        }

        with open(self.log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

        return entry

    def save_screenshot(self, image_bytes: bytes, label: str = "screenshot") -> Path:
        """Save a screenshot to the session folder."""
        ts = datetime.now(timezone.utc).strftime("%H%M%S-%f")
        filename = f"{label}-{ts}.png"
        path = self.screenshots_dir / filename
        path.write_bytes(image_bytes)
        return path

    def get_session_summary(self) -> Dict[str, Any]:
        """Return basic stats about the current session."""
        action_count = 0
        if self.log_file.exists():
            with open(self.log_file) as f:
                action_count = sum(1 for _ in f)

        return {
            "session_id": self.session_id,
            "started_at": self.metadata["started_at"],
            "action_count": action_count,
            "screenshots_dir": str(self.screenshots_dir),
            "log_file": str(self.log_file)
        }
