#!/usr/bin/env bash
#
# One-time setup for the MoneyTree Dashboard on Pop!_OS / Ubuntu
#
# Run this once:
#   bash dashboard/setup.sh
#
# It will:
# - Install Tailscale via the official method (if not already working)
# - Create a Python virtual environment for the dashboard
# - Install the required Python packages inside the venv

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv-dashboard"

echo "==> MoneyTree Dashboard Setup"
echo

# --- Tailscale ---
if ! command -v tailscale >/dev/null 2>&1; then
    echo "==> Tailscale not found in PATH. Installing via official script..."
    echo "    This will use sudo to set up the apt repository and package."
    curl -fsSL https://tailscale.com/install.sh | sh
else
    echo "==> Tailscale binary found: $(command -v tailscale)"
fi

echo
echo "==> Checking Tailscale status..."
if tailscale status --json >/dev/null 2>&1; then
    echo "    Tailscale appears to be running and connected."
else
    echo "    Tailscale is installed but may not be connected yet."
    echo "    Run: sudo tailscale up"
fi

# --- Python venv + packages ---
echo
echo "==> Setting up Python virtual environment for dashboard..."

if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "    Created venv at $VENV_DIR"
fi

echo "==> Installing Python packages into venv..."
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install fastapi uvicorn jinja2 python-multipart

echo
echo "==> Setup complete!"
echo
echo "To run the dashboard (localhost only):"
echo "    ./dashboard/run_dashboard.sh"
echo
echo "To connect Tailscale (if not already done):"
echo "    sudo tailscale up"
echo
echo "Then access the dashboard securely using Tailscale (see dashboard/README.md)."
