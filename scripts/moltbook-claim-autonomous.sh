#!/usr/bin/env bash
# Autonomous Moltbook claim — email API + inbox poll + browser for X step.
set -euo pipefail

CREDS="${HOME}/.config/moltbook/credentials.json"
OWNER="${HOME}/.config/moltbook/owner.json"
CLAIM_TOKEN="moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx"
EMAIL="${OWNER_EMAIL:-moneytreescout@ideaspawn.ai}"
USERNAME="${OWNER_USERNAME:-moneytreescout}"
SCRIPTS="/data/moneytree-src/scripts"

api_key() { python3 -c "import json;print(json.load(open('$CREDS'))['api_key'])"; }

status=$(curl -4 -s "https://www.moltbook.com/api/v1/agents/status" \
  -H "Authorization: Bearer $(api_key)" | python3 -c "import sys,json; print(json.load(sys.stdin).get('status','unknown'))")
echo "status: $status"
if [[ "$status" == "claimed" ]]; then
  exec "$SCRIPTS/moltbook-claim-and-join.sh"
fi

echo "==> send verification email"
curl -4 -s -X POST "https://www.moltbook.com/api/v1/agents/verify-email" \
  -H "Content-Type: application/json" \
  -d "{\"claim_token\":\"$CLAIM_TOKEN\",\"email\":\"$EMAIL\",\"username\":\"$USERNAME\"}" | python3 -m json.tool

echo "==> poll inbox (3 min)"
for i in $(seq 1 36); do
  if LINK=$("$SCRIPTS/monitor-ideaspawn-inbox.sh" 2>/dev/null | grep -oE 'https?://[^ ]+' | head -1); then
    [[ -n "${LINK:-}" ]] && break
  fi
  # also scan raw inbox json for links
  LINK=$(python3 - <<'PY'
import json, re, glob
for f in sorted(glob.glob('/data/state/inbox/moneytreescout/*.json'), reverse=True):
    blob=open(f).read()
    for m in re.finditer(r'https?://[^\s"\']+', blob):
        u=m.group(0)
        if re.search(r'verify|confirm|token|magic|login', u, re.I) and 'moltbook_claim_' not in u:
            print(u.rstrip('.,)'))
            raise SystemExit
PY
)
  if [[ -n "${LINK:-}" ]]; then
    echo "verify link: $LINK"
    break
  fi
  sleep 5
done

if [[ -z "${LINK:-}" ]]; then
  echo "BLOCKED: verification email not in inbox — check Cloudflare Email Routing rule -> ideaspawn-email-inbox worker"
  exit 3
fi

echo "==> open verify link in headless browser"
CLAIM_URL="$LINK" OWNER_EMAIL="$EMAIL" docker run --rm \
  -v /data/moneytree-src/scripts:/scripts:ro \
  -v /data/state/knowledge/moltbook-scout:/data/state/knowledge/moltbook-scout \
  mcr.microsoft.com/playwright/python:v1.49.0-noble \
  bash -c "pip install -q 'playwright==1.49.0' && python - <<'PY'
from playwright.sync_api import sync_playwright
import os
link=os.environ['CLAIM_URL']
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page()
    page.goto(link, wait_until='networkidle', timeout=60000)
    print(page.locator('body').inner_text()[:800])
    b.close()
PY"

status=$(curl -4 -s "https://www.moltbook.com/api/v1/agents/status" -H "Authorization: Bearer $(api_key)" | python3 -c "import sys,json; print(json.load(sys.stdin).get('status','unknown'))")
echo "status after email verify: $status"

if [[ "$status" != "claimed" ]]; then
  echo "NEXT: X verification required — post tweet with verification code drift-A3HT from @MoneyTreeScout"
  echo "Run browser step 3 manually or provide X credentials for automation"
  exit 4
fi

exec "$SCRIPTS/moltbook-claim-and-join.sh"