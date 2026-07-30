#!/usr/bin/env bash
# ACK imagine batch alias (Prompt 24.3): unique queue prompts → raw → composite.
set -euo pipefail
OP=/data/Projects/MoneyTree/agents/operator-agent/nft-local-operator
cd "$OP"
FROM_ID="${1:?usage: spawn-mint-from-queue.sh FROM_ID TO_ID [CONCURRENCY]}"
TO_ID="${2:?usage: spawn-mint-from-queue.sh FROM_ID TO_ID [CONCURRENCY]}"
CONC="${3:-3}"
exec ./run-ack-imagine-yolo.sh "$FROM_ID" "$TO_ID" "$CONC"