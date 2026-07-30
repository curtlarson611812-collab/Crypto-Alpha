#!/usr/bin/env bash
#
# MoneyTree Dashboard Launcher (secure localhost-only)
#
# Usage:
#   ./dashboard/run_dashboard.sh
#
# This script starts the dashboard bound ONLY to localhost (127.0.0.1).
# This is the safest way to run it.
#
# Access methods (in order of recommendation):
# 1. Via Tailscale: From any Tailscale machine, SSH in and use port forwarding,
#    or use `tailscale serve` to expose it cleanly over Tailscale.
# 2. Direct Tailscale IP (if you bind uvicorn to the Tailscale interface instead).
#
# Recommended secure access:
#   - Keep this bound to localhost.
#   - Use Tailscale + `tailscale serve` or SSH local port forward.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv-dashboard"

cd "$PROJECT_ROOT"

echo "==> Starting MoneyTree Dashboard (bound to 127.0.0.1:8765 only; PROD uses compose 8080 moneytree-admin healthy per 20:30)"

# Enforce non-root + prod paths (P0 per INCIDENT-001 / 0000/0015 hygiene + 00:30 tactical DR-216; dashboard must write state as curt)
if [ "$(id -u)" -eq 0 ]; then
    echo "ERROR: do not run as root. Use: sudo -u curt env PYTHONPATH=\"$PROJECT_ROOT\" MT_SRC=\"$PROJECT_ROOT\" MT_STATE=\"/data/state\" $0"
    echo "Or after cd: PYTHONPATH=... MT_... sudo -u curt ./dashboard/run_dashboard.sh"
    exit 1
fi

# Prod env for paths.py resolve (MT_* take precedence; PYTHONPATH for organizer.* imports so primary active_agents succeeds, fallback uses AGENTS_ACTIVE)
export PYTHONPATH="$PROJECT_ROOT:${PYTHONPATH:-}"
export MT_SRC="$PROJECT_ROOT"
export MT_STATE="/data/state"

# Prefer venv if it exists
if [ -x "$VENV_DIR/bin/python" ]; then
    echo "==> Using virtual environment at $VENV_DIR"
    PYTHON="$VENV_DIR/bin/python"
    UVICORN="$VENV_DIR/bin/uvicorn"
else
    echo "==> No venv found at $VENV_DIR"
    echo "==> Using system Python (consider running setup_venv.sh first)"
    PYTHON="python3"
    UVICORN="uvicorn"
fi

# Ensure uvicorn is available
if ! command -v "$UVICORN" >/dev/null 2>&1; then
    echo "ERROR: uvicorn not found. Please run the setup commands first."
    echo "See dashboard/README.md for the recommended one-liner setup."
    exit 1
fi

echo "==> Dashboard will be available at http://127.0.0.1:8765 (dev) or via socat 8080->8000 (prod)"
echo "==> MT_SRC=$MT_SRC MT_STATE=$MT_STATE PYTHONPATH includes $PROJECT_ROOT"
echo "==> Access it via Tailscale (recommended) or SSH tunnel."
echo ""

exec "$UVICORN" dashboard.app:app \
    --host 127.0.0.1 \
    --port 8765
