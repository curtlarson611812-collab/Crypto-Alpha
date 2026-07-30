#!/bin/bash
# OWNER KILLED 2026-07-22 — Gen-1 dead. Exit immediately.
echo "Gen-1 KILLED — use ACK LocalOperator instead" >&2
exit 2

#!/bin/bash
# Server-side prep for MTREE Gen-1 LocalOperator (run before laptop picks up channel instr)
set -euo pipefail
HARNESS="/data/moneytree-src/agents/operator-agent/nft-local-operator"
PKG="/data/state/knowledge/moltbook-scout/nft-package-mtree-gen1"

cd "$HARNESS"
python3 generate_art.py
python3 generate_metadata.py
python3 build_gallery.py
python3 mtree_nft_operator.py status

echo ""
echo "LocalOperator: fetch pending instr on laptop:"
echo "  python3 agents/ssh-agent/client/fetch_instructions.py --ack"
echo "  python3 agents/operator-agent/nft-local-operator/mtree_nft_operator.py wizard"
echo "Package: $PKG"