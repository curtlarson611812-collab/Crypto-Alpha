#!/usr/bin/env bash
# Provision moneytreescout@ideaspawn.ai on Cloudflare Email Routing + inbox monitoring.
#
# Requires CF_API_TOKEN (Zone:Read, DNS:Edit, Email Routing:Edit, Workers Scripts:Edit).
# Optional: INBOUND_EMAIL_SECRET (auto-generated), INBOX_WEBHOOK_URL (default mt.ideaspawn.ai).
#
# Usage:
#   CF_API_TOKEN=xxx ./setup-ideaspawn-email.sh
#   CF_API_TOKEN=xxx DESTINATION_EMAIL=you@gmail.com ./setup-ideaspawn-email.sh --forward
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CF_ACCOUNT_ID="${CF_ACCOUNT_ID:-a700488835c9cfaf0c2c72adf9a50ac6}"
CF_TUNNEL_ID="${CF_TUNNEL_ID:-02c9e808-0fbc-4641-9926-fd9d4bd548cd}"
DOMAIN="ideaspawn.ai"
MAILBOX="moneytreescout"
WORKER_NAME="ideaspawn-email-inbox"
ENV_FILE="${ENV_FILE:-/data/compose/moneytree/.env}"
MODE="${1:-worker}"

: "${CF_API_TOKEN:?Set CF_API_TOKEN — create at https://dash.cloudflare.com/profile/api-tokens (Email Routing + Workers + Zone DNS)}"

cf_api() {
  curl -4 -sS "$@" -H "Authorization: Bearer $CF_API_TOKEN"
}

ensure_secret() {
  if grep -q '^INBOUND_EMAIL_SECRET=' "$ENV_FILE" 2>/dev/null; then
    INBOUND_EMAIL_SECRET="$(grep '^INBOUND_EMAIL_SECRET=' "$ENV_FILE" | cut -d= -f2-)"
  else
    INBOUND_EMAIL_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    echo "INBOUND_EMAIL_SECRET=$INBOUND_EMAIL_SECRET" >> "$ENV_FILE"
    echo "Wrote INBOUND_EMAIL_SECRET to $ENV_FILE"
  fi
  export INBOUND_EMAIL_SECRET
}

zone_id() {
  cf_api "https://api.cloudflare.com/client/v4/zones?name=$DOMAIN" | python3 -c "
import sys, json
d = json.load(sys.stdin)
if not d.get('success') or not d.get('result'):
    raise SystemExit('Zone lookup failed: ' + str(d))
print(d['result'][0]['id'])
"
}

enable_email_routing() {
  local zid="$1"
  echo "==> Enabling Email Routing on $DOMAIN"
  cf_api -X POST "https://api.cloudflare.com/client/v4/zones/$zid/email/routing/enable" | python3 -m json.tool
}

deploy_worker() {
  # Direct host webhook avoids tunnel path rule (dashboard image lacks /api/inbound-email until rebuilt)
  local webhook_url="${INBOX_WEBHOOK_URL:-http://178.105.214.186:8788/api/inbound-email}"
  echo "==> Deploying worker $WORKER_NAME"
  local worker_js="$SRC_ROOT/cloudflare/ideaspawn-email-inbox/src/index.js"
  local metadata_file="/tmp/ideaspawn-worker-metadata.json"
  WEBHOOK_URL="$webhook_url" INBOUND_EMAIL_SECRET="$INBOUND_EMAIL_SECRET" python3 -c "
import json, os
print(json.dumps({
  'main_module': 'index.js',
  'bindings': [
    {'type': 'plain_text', 'name': 'INBOX_WEBHOOK_URL', 'text': os.environ['WEBHOOK_URL']},
    {'type': 'plain_text', 'name': 'INBOX_WEBHOOK_SECRET', 'text': os.environ['INBOUND_EMAIL_SECRET']},
  ],
}))" > "$metadata_file"
  cf_api -X PUT "https://api.cloudflare.com/client/v4/accounts/$CF_ACCOUNT_ID/workers/scripts/$WORKER_NAME" \
    -F "metadata=<$metadata_file;type=application/json" \
    -F "index.js=@$worker_js;type=application/javascript+module" | python3 -m json.tool
}

create_worker_route() {
  local zid="$1"
  local email="${MAILBOX}@${DOMAIN}"
  echo "==> Routing $email -> worker $WORKER_NAME"
  local resp
  resp="$(cf_api -X POST "https://api.cloudflare.com/client/v4/zones/$zid/email/routing/rules" \
    -H "Content-Type: application/json" \
    -d "$(python3 -c "
import json
print(json.dumps({
  'name': '$MAILBOX',
  'enabled': True,
  'matchers': [{'type': 'literal', 'field': 'to', 'value': '$email'}],
  'actions': [{'type': 'worker', 'value': ['$WORKER_NAME']}],
}))
")")"
  echo "$resp" | python3 -m json.tool || true
  if ! echo "$resp" | python3 -c "import sys,json; sys.exit(0 if json.load(sys.stdin).get('success') else 1)"; then
    echo ""
    echo "MANUAL STEP (Account API tokens cannot call Email Routing API):"
    echo "  Cloudflare Dashboard → Email → Email Routing → Routing rules → Create"
    echo "  Custom address: $MAILBOX"
    echo "  Action: Send to Worker → $WORKER_NAME"
  fi
}

create_forward_route() {
  local zid="$1"
  : "${DESTINATION_EMAIL:?Set DESTINATION_EMAIL for --forward mode}"
  local email="${MAILBOX}@${DOMAIN}"
  echo "==> Forwarding $email -> $DESTINATION_EMAIL"
  cf_api -X POST "https://api.cloudflare.com/client/v4/zones/$zid/email/routing/addresses" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$email\",\"forwarding\":[{\"type\":\"email\",\"value\":\"$DESTINATION_EMAIL\"}]}" | python3 -m json.tool
}

start_inbox_receiver() {
  echo "==> Starting inbox receiver"
  if docker ps --format '{{.Names}}' | grep -q '^ideaspawn-inbox-receiver$'; then
    docker restart ideaspawn-inbox-receiver >/dev/null
  else
    (cd /data/compose/moneytree && docker compose up -d inbox-receiver)
  fi
  # cloudflared runs in deploy stack; inbox-receiver in moneytree stack — bridge networks
  if docker ps --format '{{.Names}}' | grep -q '^ideaspawn-cloudflared$'; then
    docker network connect moneytree_moneytree ideaspawn-cloudflared 2>/dev/null || true
  fi
  sleep 1
  curl -sf "http://127.0.0.1:8788/health" | python3 -m json.tool || echo "WARN: inbox receiver not reachable on :8788 yet"
}

update_tunnel_ingress() {
  echo "==> Routing mt.ideaspawn.ai/api/inbound-email -> inbox-receiver:8787"
  local ingress_file="$SRC_ROOT/cloudflare/tunnel-ingress.json"
  cf_api -X PUT "https://api.cloudflare.com/client/v4/accounts/$CF_ACCOUNT_ID/cfd_tunnel/$CF_TUNNEL_ID/configurations" \
    -H "Content-Type: application/json" \
    -d @"$ingress_file" | python3 -m json.tool || echo "WARN: tunnel ingress update failed (set path rule manually in Zero Trust)"
}

verify_mx() {
  echo "==> Checking MX (may take 1-2 min to propagate)"
  dig +short MX "$DOMAIN" || true
}

ensure_secret
ZID="$(zone_id)"
echo "Zone ID: $ZID"

enable_email_routing "$ZID"

if [[ "$MODE" == "--forward" ]]; then
  create_forward_route "$ZID"
else
  deploy_worker
  create_worker_route "$ZID"
  start_inbox_receiver
  update_tunnel_ingress || true
fi

verify_mx

python3 - <<PY
import json
from pathlib import Path
owner = Path.home() / ".config/moltbook/owner.json"
if owner.exists():
    d = json.loads(owner.read_text())
    d["email_status"] = "routing_configured"
    d["email_setup"] = "cloudflare_email_routing"
    d.pop("note", None)
    owner.write_text(json.dumps(d, indent=2) + "\n")
    print(f"Updated {owner}")
PY

echo ""
echo "Done. Address: ${MAILBOX}@${DOMAIN}"
echo "Monitor: $SCRIPT_DIR/monitor-ideaspawn-inbox.sh"
echo "Test: send mail to ${MAILBOX}@${DOMAIN} then run monitor script"