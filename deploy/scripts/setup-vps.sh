#!/bin/bash
#
# VPS Bootstrap Script for ideaspawn.ai
# Run this on a fresh Ubuntu 22.04 or 24.04 server
#

set -e

echo "=== MoneyTree / ideaspawn.ai VPS Setup ==="

# Update system
echo "Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install essential packages
echo "Installing dependencies..."
sudo apt install -y \
    curl \
    git \
    ufw \
    fail2ban \
    docker.io \
    docker-compose-plugin \
    ca-certificates \
    gnupg \
    lsb-release

# Add current user to docker group
sudo usermod -aG docker $USER

# Setup firewall
echo "Configuring firewall..."
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable

# Install Cloudflare Tunnel (cloudflared)
echo "Installing Cloudflare Tunnel..."
curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb -o /tmp/cloudflared.deb
sudo dpkg -i /tmp/cloudflared.deb

echo ""
echo "=== Basic setup complete ==="
echo ""
echo "Next steps:"
echo "1. Log out and back in so docker group takes effect"
echo "2. Clone or copy your MoneyTree project to /opt/moneytree (recommended)"
echo "3. Copy your docker-compose.yml and configs into the project"
echo "4. Create a Cloudflare Tunnel and get the token"
echo "5. Run: docker compose up -d"
echo ""
echo "Recommended VPS: Hetzner Cloud CX22 or CPX11 (very cheap and fast)"
echo ""
echo "After setup, point ideaspawn.ai and any subdomains to this server."