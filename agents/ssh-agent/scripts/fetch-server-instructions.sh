#!/bin/bash
# Local SSH Agent client - Fetch instructions from the server (improved version)
# Usage: ./fetch-server-instructions.sh [server-host] [--ack]

set -euo pipefail

SERVER="${1:-curt@ssh.ideaspawn.ai}"
AUTO_ACK=false

# Shift if first arg is the server
if [[ "$1" == *"@*" ]]; then
    SERVER="$1"
    shift
fi

if [[ "${1:-}" == "--ack" ]]; then
    AUTO_ACK=true
fi

AGENT_KEY="${SSH_AGENT_KEY:-$HOME/.ssh/moneytree_ssh_agent}"
REMOTE_HANDLER="/home/curt/moneytree-agents/ssh-agent/server-instruction-handler.sh"
SAVE_DIR="$HOME/.moneytree/instructions/incoming"
mkdir -p "$SAVE_DIR"

if [ ! -f "$AGENT_KEY" ]; then
    echo "Error: Dedicated SSH key not found at $AGENT_KEY"
    exit 1
fi

echo "=== Fetching pending instructions from $SERVER (L2 hardened client) ==="

# Simple retry wrapper for transient issues (3 attempts, exp backoff)
ssh_retry() {
    local attempts=3
    local delay=1
    for i in $(seq 1 $attempts); do
        if ssh -i "$AGENT_KEY" -o StrictHostKeyChecking=no -o ConnectTimeout=10 "$SERVER" "$@" 2>/dev/null; then
            return 0
        fi
        echo "  SSH attempt $i failed, retrying in ${delay}s..." >&2
        sleep $delay
        delay=$((delay * 2))
    done
    return 1
}

PENDING=$(ssh_retry list-pending || true)

if [ -z "$PENDING" ] || [ "$PENDING" == "No pending directory" ]; then
    echo "No pending instructions."
    exit 0
fi

echo "Pending files:"
echo "$PENDING"
echo ""

LATEST=$(echo "$PENDING" | tail -n 1)

echo "Fetching latest: $LATEST"
CONTENT=$(ssh_retry "fetch:$LATEST" || true)
if [ -z "$CONTENT" ]; then
    echo "ERROR: Failed to fetch content after retries" >&2
    exit 1
fi

# Save nicely
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
SAVE_FILE="$SAVE_DIR/${LATEST%.json}-$TIMESTAMP.json"
echo "$CONTENT" > "$SAVE_FILE"

echo ""
echo "Saved to: $SAVE_FILE"
echo ""
echo "=== Instruction Content ==="
echo "$CONTENT" | jq . 2>/dev/null || echo "$CONTENT"
echo ""

if [ "$AUTO_ACK" = true ]; then
    ssh -i "$AGENT_KEY" -o StrictHostKeyChecking=no "$SERVER" "ack:$LATEST"
    echo "Auto-acked $LATEST"
else
    echo "To acknowledge this instruction (move it to archive), run:"
    echo "  ssh -i ~/.ssh/moneytree_ssh_agent curt@ssh.ideaspawn.ai ack:$LATEST"
fi
