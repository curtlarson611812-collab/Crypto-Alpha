#!/bin/bash
# Send a response or new instruction back to the server via the restricted SSH Agent (L2 hardened)
# Usage: ./send-response.sh <local-json-file> [server-host]
#        cat resp.json | ./send-response.sh - [server-host]
#        ./send-response.sh resp.json --name custom-name.json

set -euo pipefail

LOCAL_FILE="${1:-}"
SERVER="${2:-curt@ssh.ideaspawn.ai}"
AGENT_KEY="${SSH_AGENT_KEY:-$HOME/.ssh/moneytree_ssh_agent}"
REMOTE_HANDLER="/home/curt/moneytree-agents/ssh-agent/server-instruction-handler.sh"
REMOTE_RESPONSES_DIR="/data/state/instructions/responses-from-local"

if [ "$LOCAL_FILE" = "-" ]; then
    # Read from stdin, write temp file
    TMP=$(mktemp --suffix=.json)
    cat > "$TMP"
    LOCAL_FILE="$TMP"
    CLEANUP=1
else
    CLEANUP=0
fi

if [ -z "$LOCAL_FILE" ] || [ ! -f "$LOCAL_FILE" ]; then
    echo "Usage: $0 <path-to-response.json | -> [server-host]"
    echo "   or: cat resp.json | $0 - [server-host]"
    [ "${CLEANUP:-0}" = "1" ] && rm -f "$TMP" || true
    exit 1
fi

# Optional custom name via --name after server? simplistic parse
FILENAME=$(basename "$LOCAL_FILE")
for arg in "$@"; do
    if [[ "$arg" == --name=* ]]; then
        FILENAME="${arg#--name=}"
    fi
done

echo "Sending $FILENAME to server ($SERVER) ..."

# Local pre-validate against response schema (required fields) if jq or python available
VALIDATED=0
if command -v jq >/dev/null 2>&1; then
    if jq -e '.in_response_to and .timestamp and .source and .status and .summary' "$LOCAL_FILE" >/dev/null 2>&1; then
        VALIDATED=1
    fi
else
    if python3 -c '
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    req = ["in_response_to", "timestamp", "source", "status", "summary"]
    if all(k in d and d[k] for k in req):
        sys.exit(0)
except Exception:
    pass
sys.exit(1)
' "$LOCAL_FILE" 2>/dev/null; then
        VALIDATED=1
    fi
fi
if [ "$VALIDATED" -eq 0 ]; then
    echo "WARNING: Local response JSON missing required schema fields (in_response_to, timestamp, source, status, summary). Server will quarantine."
fi

# Retry publish cmd + scp (simple backoff)
ssh_retry() {
    local attempts=3 delay=1
    for i in $(seq 1 $attempts); do
        if "$@"; then return 0; fi
        echo "  SSH attempt $i failed, retrying in ${delay}s..." >&2
        sleep $delay
        delay=$((delay*2))
    done
    return 1
}

# Signal intent (handler prepares)
if ! ssh_retry ssh -i "$AGENT_KEY" -o StrictHostKeyChecking=no -o ConnectTimeout=10 "$SERVER" "publish-response:$FILENAME" > /dev/null; then
    echo "ERROR: Failed to publish-response signal after retries"
    [ $CLEANUP -eq 1 ] && rm -f "$LOCAL_FILE" || true
    exit 1
fi

# Transfer
if ! ssh_retry scp -i "$AGENT_KEY" -o StrictHostKeyChecking=no -o ConnectTimeout=15 "$LOCAL_FILE" "$SERVER:$REMOTE_RESPONSES_DIR/$FILENAME"; then
    echo "ERROR: scp failed after retries"
    [ $CLEANUP -eq 1 ] && rm -f "$LOCAL_FILE" || true
    exit 1
fi

[ $CLEANUP -eq 1 ] && rm -f "$LOCAL_FILE" || true

echo "Response sent: $FILENAME"
echo "Server path: $REMOTE_RESPONSES_DIR/$FILENAME"
echo "Note: Server handler performs final schema validation + provenance stamping (received_at, source_host)."
