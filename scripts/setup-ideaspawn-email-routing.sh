#!/usr/bin/env bash
# Setup moneytreescout@ideaspawn.ai via Cloudflare Email Routing API.
# Requires: CF_API_TOKEN with Zone.DNS + Email Routing edit perms.
# Usage: CF_API_TOKEN=xxx DESTINATION_EMAIL=you@personal.com ./setup-ideaspawn-email-routing.sh
set -euo pipefail

: "${CF_API_TOKEN:?Set CF_API_TOKEN (not the tunnel token)}"
: "${DESTINATION_EMAIL:?Set DESTINATION_EMAIL where forwards land}"

ZONE=$(curl -s "https://api.cloudflare.com/client/v4/zones?name=ideaspawn.ai" \
  -H "Authorization: Bearer $CF_API_TOKEN" | python3 -c "
import sys,json
d=json.load(sys.stdin)
if not d.get('success') or not d.get('result'):
    raise SystemExit('Zone lookup failed: '+str(d))
print(d['result'][0]['id'])
")

echo "Zone ID: $ZONE"

# Enable email routing (idempotent)
curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE/email/routing/enable" \
  -H "Authorization: Bearer $CF_API_TOKEN" | python3 -m json.tool

# Create custom address moneytreescout@ideaspawn.ai -> DESTINATION_EMAIL
curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE/email/routing/addresses" \
  -H "Authorization: Bearer $CF_API_TOKEN" -H "Content-Type: application/json" \
  -d "{\"email\":\"moneytreescout@ideaspawn.ai\",\"forwarding\":[{\"type\":\"email\",\"value\":\"$DESTINATION_EMAIL\"}]}" \
  | python3 -m json.tool

echo "Done. Test: send mail to moneytreescout@ideaspawn.ai"