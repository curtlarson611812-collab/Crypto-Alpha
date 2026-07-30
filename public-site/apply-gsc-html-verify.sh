#!/usr/bin/env bash
# Apply Google Search Console HTML-file verification to public-site root.
# Usage:
#   ./apply-gsc-html-verify.sh googleXXXXXXXXXXXXXXXX.html
#   ./apply-gsc-html-verify.sh googleXXXXXXXXXXXXXXXX.html --content 'google-site-verification: TOKEN'
#   ./apply-gsc-html-verify.sh TOKEN
#     (writes googleTOKEN.html with body google-site-verification: TOKEN)
# Does NOT invent tokens. Owner must paste the exact filename/token from GSC.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <googleXXXX.html|TOKEN> [--content 'google-site-verification: TOKEN']" >&2
  exit 2
fi
ARG="$1"; shift || true
CONTENT=""
if [[ "${1:-}" == "--content" ]]; then
  CONTENT="${2:-}"; shift 2 || true
fi
if [[ "$ARG" == *.html ]]; then
  FNAME="$ARG"
  # derive token from googleTOKEN.html
  BASE="${FNAME%.html}"
  TOKEN_GUESS="${BASE#google}"
else
  TOKEN_GUESS="$ARG"
  FNAME="google${TOKEN_GUESS}.html"
fi
# sanitize filename
if [[ ! "$FNAME" =~ ^google[A-Za-z0-9_-]+\.html$ ]]; then
  echo "Refusing unsafe filename: $FNAME (expected googleXXXX.html)" >&2
  exit 3
fi
if [[ -z "$CONTENT" ]]; then
  CONTENT="google-site-verification: ${TOKEN_GUESS}"
fi
OUT="${ROOT}/${FNAME}"
printf '%s\n' "$CONTENT" > "$OUT"
echo "WROTE $OUT"
echo "NEXT: deploy public-site, then confirm:"
echo "  curl -sS https://ideaspawn.ai/${FNAME}"
echo "Then click Verify in GSC."
