#!/usr/bin/env bash
set -euo pipefail
OP=/data/Projects/MoneyTree/agents/operator-agent/nft-local-operator
cd "$OP"
source "$OP/load-xai-api-key.sh" 2>/dev/null || true
export ACK_IMAGINE_MODEL="${ACK_IMAGINE_MODEL:-grok-4.5}"
python3 batch_imagine_ack.py init-queue
exec python3 run_ack_imagine_yolo.py --from-id "${1:-1}" --to-id "${2:-100}" --concurrency "${3:-3}"
