#!/usr/bin/env bash
# Scan ideaspawn.ai inbox for Moltbook (or other) verification mail.
set -euo pipefail

INBOX="${INBOX_ROOT:-/data/state/inbox}/moneytreescout"
OWNER_JSON="${HOME}/.config/moltbook/owner.json"

if [[ ! -d "$INBOX" ]]; then
  echo "No mailbox yet: $INBOX"
  exit 0
fi

shopt -s nullglob
files=("$INBOX"/*.json)
if [[ ${#files[@]} -eq 0 ]]; then
  echo "Mailbox empty — waiting for mail to moneytreescout@ideaspawn.ai"
  exit 0
fi

python3 - "$INBOX" "$OWNER_JSON" <<'PY'
import json, re, sys
from pathlib import Path

inbox = Path(sys.argv[1])
owner_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None

patterns = [
    (r"https://u59724470\.ct\.sendgrid\.net/ls/click\?upn=[^\s\"']+", "sendgrid_verify_link"),
    (r"moltbook\.com/claim[^\s\"']+", "moltbook_claim_link"),
    (r"verification[:\s]+([a-z]+-[A-Z0-9]+)", "verification_code"),
    (r"verify[^\s\"']*moltbook[^\s\"']*", "verify_link"),
]

hits = []
for f in sorted(inbox.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
    data = json.loads(f.read_text())
    blob = json.dumps(data)
    for pat, kind in patterns:
        for m in re.finditer(pat, blob, re.I):
            hits.append({"file": f.name, "kind": kind, "match": m.group(0)})

if not hits:
    latest = max(inbox.glob("*.json"), key=lambda p: p.stat().st_mtime)
    data = json.loads(latest.read_text())
    print("Latest mail (no Moltbook pattern matched):")
    print(f"  from: {data.get('from')}")
    print(f"  subject: {data.get('subject')}")
    sys.exit(0)

print("Moltbook-related mail found:")
for h in hits[:5]:
    print(f"  [{h['kind']}] {h['match']}  ({h['file']})")

if owner_path and owner_path.exists():
    owner = json.loads(owner_path.read_text())
    owner["email_status"] = "mail_received"
    owner["last_inbox_scan"] = hits[0]["file"]
    owner_path.write_text(json.dumps(owner, indent=2) + "\n")
    print(f"Updated {owner_path}")
PY