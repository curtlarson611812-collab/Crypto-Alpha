#!/usr/bin/env python3
"""Minimal inbox webhook receiver — stores mail to /data/state/inbox/."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

INBOX_ROOT = Path(os.environ.get("INBOX_ROOT", "/data/state/inbox"))
SECRET = os.environ.get("INBOUND_EMAIL_SECRET", "")
PORT = int(os.environ.get("INBOX_RECEIVER_PORT", "8787"))
HOST = os.environ.get("INBOX_RECEIVER_HOST", "0.0.0.0")


def _mailbox_for(to_field: str) -> str:
    addrs = re.findall(r"[\w.+-]+@[\w.-]+", to_field or "")
    if not addrs:
        return "unknown"
    local = addrs[0].split("@", 1)[0].lower()
    return re.sub(r"[^a-z0-9._-]", "", local) or "unknown"


def store_message(payload: dict) -> Path:
    mailbox = _mailbox_for(payload.get("to", ""))
    dest = INBOX_ROOT / mailbox
    dest.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    msg_id = (payload.get("id") or "msg")[:8]
    path = dest / f"{ts}-{msg_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    index = INBOX_ROOT / "index.jsonl"
    with index.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "file": str(path.relative_to(INBOX_ROOT)),
                    "mailbox": mailbox,
                    "from": payload.get("from"),
                    "to": payload.get("to"),
                    "subject": payload.get("subject"),
                    "received_at": payload.get("received_at"),
                }
            )
            + "\n"
        )
    return path


class Handler(BaseHTTPRequestHandler):
    def _auth_ok(self) -> bool:
        if not SECRET:
            return False
        auth = self.headers.get("Authorization", "")
        return auth == f"Bearer {SECRET}"

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._json(200, {"status": "ok", "inbox_root": str(INBOX_ROOT)})
            return
        if parsed.path == "/api/inbox":
            entries = []
            index = INBOX_ROOT / "index.jsonl"
            if index.exists():
                for line in index.read_text(encoding="utf-8").splitlines()[-50:]:
                    if line.strip():
                        entries.append(json.loads(line))
            self._json(200, {"messages": entries, "count": len(entries)})
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/inbound-email":
            self._json(404, {"error": "not found"})
            return
        if not self._auth_ok():
            self._json(401, {"error": "unauthorized"})
            return
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid json"})
            return
        path = store_message(payload)
        self._json(200, {"success": True, "stored": str(path)})

    def _json(self, code: int, obj: dict):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print(f"[inbox] {self.address_string()} {fmt % args}")


def main():
    INBOX_ROOT.mkdir(parents=True, exist_ok=True)
    server = HTTPServer((HOST, PORT), Handler)
    print(f"Inbox receiver on {HOST}:{PORT} -> {INBOX_ROOT}")
    server.serve_forever()


if __name__ == "__main__":
    main()