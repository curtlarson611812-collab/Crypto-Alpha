#!/bin/bash
# MoneyTree SSH Agent - Upload binary artifact to server via controlled upload-artifact command
# Replaces fragile direct scp for binaries (screenshots, exports, videos, CapCut etc.)
# Usage:
#   ./upload-artifact.sh localfile.png [remote-filename]
#   cat localfile.png | ./upload-artifact.sh - remote-filename.png
#   ./upload-artifact.sh localfile.png --server curt@ssh.ideaspawn.ai
#
# The file lands in /data/state/artifacts/<name> with <name>.meta sidecar (received_at, source_host, size, via).
# Size limit ~100MB. Atomic write on server.

set -euo pipefail

LOCAL_FILE="${1:-}"
REMOTE_NAME=""
SERVER="curt@ssh.ideaspawn.ai"
AGENT_KEY="${SSH_AGENT_KEY:-$HOME/.ssh/moneytree_ssh_agent}"

# Parse remaining args (simple, supports positional + flags)
shift || true
while [[ $# -gt 0 ]]; do
    case "$1" in
        --server=*) SERVER="${1#--server=}"; shift ;;
        --server) SERVER="$2"; shift 2 ;;
        --key=*) AGENT_KEY="${1#--key=}"; shift ;;
        --key) AGENT_KEY="$2"; shift 2 ;;
        --name=*) REMOTE_NAME="${1#--name=}"; shift ;;
        --name) REMOTE_NAME="$2"; shift 2 ;;
        *) 
            if [ -z "$REMOTE_NAME" ]; then
                REMOTE_NAME="$1"
            fi
            shift ;;
    esac
done

if [ "$LOCAL_FILE" = "-" ]; then
    # stdin mode - must have remote name
    if [ -z "$REMOTE_NAME" ]; then
        echo "ERROR: remote-filename required when piping from stdin (cat file | $0 - remote-name.ext)"
        exit 1
    fi
    TMP=$(mktemp --suffix=.bin)
    cat > "$TMP"
    LOCAL_FILE="$TMP"
    CLEANUP=1
else
    CLEANUP=0
    if [ -z "$LOCAL_FILE" ] || [ ! -f "$LOCAL_FILE" ]; then
        echo "Usage: $0 <local-file> [remote-filename] [--server user@host] [--key /path]"
        echo "   or: cat file.bin | $0 - remote-filename.bin"
        [ "${CLEANUP:-0}" = "1" ] && rm -f "$TMP" || true
        exit 1
    fi
    if [ -z "$REMOTE_NAME" ]; then
        REMOTE_NAME=$(basename "$LOCAL_FILE")
    fi
fi

if [ ! -f "$AGENT_KEY" ]; then
    echo "Error: SSH key not found at $AGENT_KEY"
    [ "${CLEANUP:-0}" = "1" ] && rm -f "$TMP" || true
    exit 1
fi

# Basic size check (client side, 100MB)
size=$(stat -c%s "$LOCAL_FILE" 2>/dev/null || stat -f%z "$LOCAL_FILE" 2>/dev/null || echo 0)
max=$((100 * 1024 * 1024))
if [ "$size" -gt "$max" ]; then
    echo "ERROR: File too large ($size bytes > 100MB limit)"
    [ "${CLEANUP:-0}" = "1" ] && rm -f "$TMP" || true
    exit 1
fi

echo "Uploading $LOCAL_FILE as $REMOTE_NAME to $SERVER via upload-artifact..."

# Retry wrapper (binary safe via pipe)
ssh_retry() {
    local attempts=3 delay=2
    for i in $(seq 1 $attempts); do
        if cat "$LOCAL_FILE" | ssh -i "$AGENT_KEY" -o StrictHostKeyChecking=no -o ConnectTimeout=30 "$SERVER" "upload-artifact:$REMOTE_NAME"; then
            [ "${CLEANUP:-0}" = "1" ] && rm -f "$TMP" || true
            echo "SUCCESS: Artifact uploaded."
            echo "Server: /data/state/artifacts/$REMOTE_NAME (+ .meta)"
            return 0
        fi
        echo "  Upload attempt $i failed, retrying in ${delay}s..." >&2
        sleep $delay
        delay=$((delay * 2))
    done
    [ "${CLEANUP:-0}" = "1" ] && rm -f "$TMP" || true
    echo "ERROR: Upload failed after retries. Check server handler logs or connectivity."
    return 1
}

ssh_retry

