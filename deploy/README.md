# ideaspawn.ai Deployment Guide

This folder contains everything needed to run **ideaspawn.ai** on a VPS with proper security separation.

## Architecture

- **Public site** (`ideaspawn.ai`): SEO-optimized landing pages, blog posts, product highlight pages, affiliate spiffs, etc. Served publicly.
- **Admin** (MoneyTree dashboard + Organizer tools): Completely locked down. Only accessible via Cloudflare Tunnel + Cloudflare Access (Zero Trust).

This gives us a clean public marketing presence while keeping all the powerful agent tooling private and secure.

## Recommended VPS

- **Provider**: Hetzner Cloud (best price/performance)
- **Size**: CX22 (2 vCPU, 8GB RAM) or CPX11 (2 vCPU, 2GB RAM) for starters
- **OS**: Ubuntu 24.04 LTS
- **Cost**: ~€4–7/month

DigitalOcean or Linode are also fine if you prefer them.

## Quick Start

1. **Spin up a fresh VPS**
2. **Run the bootstrap script** (as root or with sudo):

```bash
curl -fsSL https://raw.githubusercontent.com/YOUR_USERNAME/MoneyTree/main/deploy/scripts/setup-vps.sh | bash
```

3. **Clone the project**

```bash
git clone <your-repo> /opt/moneytree
cd /opt/moneytree
```

4. **Copy environment variables**

Create a `.env` file in the `deploy/` folder:

```env
CLOUDFLARE_TUNNEL_TOKEN=your_tunnel_token_here
```

5. **Start the stack**

```bash
cd deploy
docker compose up -d
```

## Cloudflare Tunnel Setup (Recommended)

Instead of opening ports 80/443 publicly for the admin:

1. Go to Cloudflare Dashboard → Zero Trust → Networks → Tunnels
2. Create a new tunnel
3. Choose Docker
4. Copy the token and put it in the `.env` file above
5. In the tunnel configuration, create a public hostname:
   - Subdomain: `admin` or `dashboard`
   - Service: `http://admin:8000`
6. Add an Access policy (Zero Trust) so only you can reach it (email login, GitHub, etc.)

This way the admin is never directly exposed to the internet.

## Public Site Structure

The public marketing site lives in `public-site/`.

You (or your agents) can generate:
- SEO-optimized landing pages
- Blog posts
- Product highlight pages
- Affiliate spiffs / review pages
- etc.

These are served statically by Nginx for maximum speed and SEO.

## Future Improvements (Optional)

- Add a small FastAPI or Astro/Next.js app for the public site instead of pure static
- Automatic deployment pipeline (GitHub Actions → VPS)
- Separate staging environment
- Database for storing generated content / performance tracking

## Security Notes

- Admin is only reachable through Cloudflare Tunnel + Access
- Public site has standard security headers
- Fail2ban is installed on the VPS
- Keep the VPS updated (`unattended-upgrades` recommended)

---

Once you have the VPS ready, run the setup script and let me know — I’ll help you configure the Cloudflare Tunnel and get the first version live.