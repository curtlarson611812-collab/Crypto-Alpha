#!/usr/bin/env bash
# Verify or document Cloudflare API token for server-side DNS management (Hetzner).
#
# Usage:
#   CF_API_TOKEN=xxx ./setup-cloudflare-dns-token.sh verify
#   CF_API_TOKEN=xxx ./setup-cloudflare-dns-token.sh audit-dns
#   CF_API_TOKEN=xxx DKIM_TXT='p=...' ./setup-cloudflare-dns-token.sh ensure-resend-dkim
#
# Create token: https://dash.cloudflare.com/profile/api-tokens
#   Template: "Edit zone DNS"
#   Zone Resources: ideaspawn.ai
#   Client IP Filter: include 178.105.214.186 (this server) OR leave unrestricted
#   Also allow your laptop IP if you use CF tools from home
#
set -euo pipefail

DOMAIN="${DOMAIN:-ideaspawn.ai}"
ENV_FILE="${ENV_FILE:-/data/compose/moneytree/.env}"
SERVER_IPV4="${SERVER_IPV4:-178.105.214.186}"
MODE="${1:-verify}"

: "${CF_API_TOKEN:?Set CF_API_TOKEN}"

cf_api() {
  curl -4 -sS "$@" -H "Authorization: Bearer $CF_API_TOKEN"
}

zone_id() {
  cf_api "https://api.cloudflare.com/client/v4/zones?name=$DOMAIN" | python3 -c "
import json,sys
d=json.load(sys.stdin)
if not d.get('success'):
    raise SystemExit('Zone lookup failed: ' + json.dumps(d.get('errors')))
print(d['result'][0]['id'])
"
}

cmd_verify() {
  echo "==> Verifying token from $(curl -4 -s ifconfig.me) (server)"
  cf_api "https://api.cloudflare.com/client/v4/user/tokens/verify" | python3 -m json.tool
  echo "==> Zone lookup: $DOMAIN"
  ZID="$(zone_id)"
  echo "Zone ID: $ZID"
  if grep -q '^CF_API_TOKEN=' "$ENV_FILE" 2>/dev/null; then
    sed -i "s|^CF_API_TOKEN=.*|CF_API_TOKEN=$CF_API_TOKEN|" "$ENV_FILE"
  else
    echo "CF_API_TOKEN=$CF_API_TOKEN" >> "$ENV_FILE"
  fi
  echo "Saved CF_API_TOKEN to $ENV_FILE"
}

cmd_audit_dns() {
  ZID="$(zone_id)"
  echo "==> DNS records relevant to Resend + email ($DOMAIN)"
  cf_api "https://api.cloudflare.com/client/v4/zones/$ZID/dns_records?per_page=100" | python3 -c "
import json,sys
d=json.load(sys.stdin)
want=('resend','_domainkey','send','spf','dmarc','mx')
for r in d.get('result',[]):
    name=r['name'].lower()
    if any(w in name or w in r['type'].lower() for w in want) or r['type']=='TXT' and 'spf' in str(r.get('content','')).lower():
        print(f\"{r['type']:6} {r['name']:35} {str(r['content'])[:80]}\")
"
  echo ""
  echo "==> Public DNS check"
  for q in resend._domainkey send.ideaspawn.ai _dmarc.ideaspawn.ai; do
    host="$q"
    [[ "$q" != *.* ]] && host="$q.$DOMAIN"
    echo -n "$host TXT/MX: "
    dig +short TXT "$host" 2>/dev/null | head -1
    dig +short MX "$host" 2>/dev/null | head -1
  done
}

cmd_ensure_resend_dkim() {
  ZID="$(zone_id)"
  NAME="resend._domainkey.${DOMAIN}"
  EXISTING="$(cf_api "https://api.cloudflare.com/client/v4/zones/$ZID/dns_records?type=TXT&name=$NAME" | python3 -c "
import json,sys
d=json.load(sys.stdin)
r=d.get('result',[])
print(r[0]['id'] if r else '')
")"
  if [[ -n "$EXISTING" ]]; then
    echo "DKIM record already exists: $NAME (id $EXISTING)"
    exit 0
  fi
  : "${DKIM_TXT:?Set DKIM_TXT from Resend dashboard → Domains → ideaspawn.ai}"
  echo "==> Creating TXT $NAME"
  cf_api -X POST "https://api.cloudflare.com/client/v4/zones/$ZID/dns_records" \
    -H "Content-Type: application/json" \
    -d "$(python3 -c "
import json,os
print(json.dumps({
  'type':'TXT','name':'resend._domainkey','content':os.environ['DKIM_TXT'],
  'ttl':1,'proxied':False
}))
")" | python3 -m json.tool
}

cmd_ensure_dmarc() {
  ZID="$(zone_id)"
  NAME="_dmarc.${DOMAIN}"
  CONTENT="${DMARC_CONTENT:-v=DMARC1; p=none; rua=mailto:moneytreescout@ideaspawn.ai}"
  EXISTING="$(cf_api "https://api.cloudflare.com/client/v4/zones/$ZID/dns_records?type=TXT&name=$NAME" | python3 -c "
import json,sys
d=json.load(sys.stdin)
print(d[0]['id'] if (d:=d.get('result',[])) else '')
" 2>/dev/null || echo "")"
  if [[ -n "$EXISTING" ]]; then
    echo "DMARC already exists (id $EXISTING)"
    exit 0
  fi
  cf_api -X POST "https://api.cloudflare.com/client/v4/zones/$ZID/dns_records" \
    -H "Content-Type: application/json" \
    -d "$(python3 -c "
import json,os
print(json.dumps({'type':'TXT','name':'_dmarc','content':os.environ['DMARC_CONTENT'],'ttl':1,'proxied':False}))
")" | python3 -m json.tool
}

case "$MODE" in
  verify) cmd_verify ;;
  audit-dns) cmd_audit_dns ;;
  ensure-resend-dkim) DKIM_TXT="${DKIM_TXT:-}" cmd_ensure_resend_dkim ;;
  ensure-dmarc) DMARC_CONTENT="${DMARC_CONTENT:-v=DMARC1; p=none; rua=mailto:moneytreescout@ideaspawn.ai}" cmd_ensure_dmarc ;;
  *)
    echo "Usage: CF_API_TOKEN=xxx $0 {verify|audit-dns|ensure-resend-dkim|ensure-dmarc}"
    exit 1
    ;;
esac