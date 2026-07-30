#!/bin/bash
# SSH Agent - Server-side restricted command handler
set -euo pipefail

BASE_DIR="/data/state/instructions"
PENDING_DIR="$BASE_DIR/pending"
ARCHIVE_DIR="$BASE_DIR/archive"
RESPONSES_DIR="$BASE_DIR/responses-from-local"
ARTIFACTS_DIR="/data/state/artifacts"

mkdir -p "$PENDING_DIR" "$ARCHIVE_DIR" "$RESPONSES_DIR" "$ARTIFACTS_DIR"

cmd="${SSH_ORIGINAL_COMMAND:-}"

case "$cmd" in
    "list-pending")
        ls -1 "$PENDING_DIR" 2>/dev/null | sort || echo "No pending instructions"
        ;;
    fetch:*)
        filename="${cmd#fetch:}"
        if [[ "$filename" =~ ^[a-zA-Z0-9._-]+$ ]]; then
            filepath="$PENDING_DIR/$filename"
            if [ -f "$filepath" ]; then
                cat "$filepath"
            else
                echo "ERROR: File not found: $filename" >&2
                exit 1
            fi
        else
            echo "ERROR: Invalid filename" >&2
            exit 1
        fi
        ;;
    ack:*)
        filename="${cmd#ack:}"
        if [[ "$filename" =~ ^[a-zA-Z0-9._-]+$ ]]; then
            src="$PENDING_DIR/$filename"
            dst="$ARCHIVE_DIR/$filename"
            if [ -f "$src" ]; then
                mv "$src" "$dst"
                echo "ACK: $filename moved to archive"
            else
                echo "ERROR: Cannot ack - file not found: $filename" >&2
                exit 1
            fi
        else
            echo "ERROR: Invalid filename for ack" >&2
            exit 1
        fi
        ;;
    "list-responses")
        ls -1 "$RESPONSES_DIR" 2>/dev/null | sort || echo "No responses yet"
        ;;
    publish-response:*)
        # Allows local side to push a response JSON (L2: validated + provenance stamped)
        # Usage: publish-response:<filename> ; content via stdin (scp follows in client)
        filename="${cmd#publish-response:}"
        if [[ "$filename" =~ ^[a-zA-Z0-9._-]+$ ]]; then
            dest="$RESPONSES_DIR/$filename"
            cat > "$dest"
            size=$(stat -c%s "$dest" 2>/dev/null || echo 0)
            if [ "$size" -ge 1048576 ]; then
                echo "RESPONSE-QUARANTINED-TOO-LARGE: $filename (size $size)" >&2
                mkdir -p "$RESPONSES_DIR/invalid"
                mv "$dest" "$RESPONSES_DIR/invalid/${filename}.too-large.json" 2>/dev/null || rm -f "$dest"
                echo "RESPONSE-RECEIVED-BUT-INVALID: $filename"
                exit 0
            fi
            # Basic schema validation (per INSTRUCTION_SCHEMA.md + pending L2 instr)
            # jq fast path if present; python fallback (no external deps; enables full L2 validation/stamping on minimal hosts without jq)
            validated=0
            if command -v jq >/dev/null 2>&1; then
                if jq -e '.in_response_to and .timestamp and .source and .status and .summary' "$dest" >/dev/null 2>&1; then
                    validated=1
                fi
            else
                if python3 -c "
import json, sys
try:
    d = json.load(open('$dest'))
    req = ['in_response_to', 'timestamp', 'source', 'status', 'summary']
    if all(k in d and d[k] for k in req):
        sys.exit(0)
except Exception:
    pass
sys.exit(1)
" 2>/dev/null; then
                    validated=1
                fi
            fi
            if [ "$validated" -eq 0 ]; then
                mkdir -p "$RESPONSES_DIR/invalid"
                mv "$dest" "$RESPONSES_DIR/invalid/${filename}.invalid.json"
                echo "RESPONSE-QUARANTINED-INVALID: $filename (missing required per schema v0.1)" >&2
                echo "RESPONSE-RECEIVED-BUT-INVALID: $filename"
                exit 0
            fi
            # Provenance stamp (L2)
            if command -v jq >/dev/null 2>&1; then
                tmp=$(mktemp)
                jq --arg received_at "$(date -Iseconds)" --arg source_host "$(hostname)" \
                   '. + {received_at: $received_at, source_host: $source_host}' "$dest" > "$tmp" && mv "$tmp" "$dest" || true
            else
                python3 -c "
import json, sys, datetime
try:
    with open('$dest') as f: d = json.load(f)
    d['received_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    d['source_host'] = '$(hostname)'
    with open('$dest', 'w') as f: json.dump(d, f, indent=2)
except Exception as e:
    print('stamp warn:', e, file=sys.stderr)
" 2>/dev/null || true
            fi
            echo "RESPONSE-RECEIVED: $filename"
        else
            echo "ERROR: Invalid filename for publish-response" >&2
            exit 1
        fi
        ;;
    upload-artifact:*)
        # Allows local Operator to push binary creative artifacts (screenshots, exports, videos, etc.)
        # Usage: upload-artifact:<filename> ; binary content via stdin
        # This is the controlled path that replaces direct scp (which hits forced-command).
        filename="${cmd#upload-artifact:}"
        if [[ "$filename" =~ ^[a-zA-Z0-9._-]+$ ]]; then
            dest="$ARTIFACTS_DIR/$filename"
            tmp="$dest.tmp.$$"

            # Stream to temp file first
            cat > "$tmp"

            size=$(stat -c%s "$tmp" 2>/dev/null || echo 0)
            max_size=$((100 * 1024 * 1024))  # 100 MB limit for now

            if [ "$size" -gt "$max_size" ]; then
                echo "ARTIFACT-QUARANTINED-TOO-LARGE: $filename ($size bytes)" >&2
                rm -f "$tmp"
                exit 1
            fi

            # Atomic move
            mv "$tmp" "$dest"

            # Provenance sidecar (lightweight)
            cat > "$dest.meta" <<EOF
{
  "filename": "$filename",
  "received_at": "$(date -Iseconds)",
  "source_host": "$(hostname)",
  "size_bytes": $size,
  "via": "upload-artifact"
}
EOF

            echo "ARTIFACT-RECEIVED: $filename ($size bytes)"
        else
            echo "ERROR: Invalid filename for upload-artifact" >&2
            exit 1
        fi
        ;;
    "ping")
        echo "SSH Agent alive on $(hostname) at $(date -Iseconds)"
        ;;
    *)
        echo "ERROR: Unknown or disallowed command: $cmd" >&2
        echo "Allowed: list-pending, fetch:<name>, ack:<name>, list-responses, publish-response:<name>, upload-artifact:<name>, ping" >&2
        exit 1
        ;;
esac
