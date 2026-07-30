# Hetzner Cloud Setup Guide for ideaspawn.ai

**Important Distinction**:
Hetzner has two completely different products:
- **Hetzner Cloud**: Virtual servers (like high-end VPS). No crazy setup fees. You can attach cheap, fast block storage "Volumes" up to multiple TB.
- **Hetzner Dedicated**: Physical bare metal servers. These often have one-time setup fees (sometimes €99–€199, occasionally higher on certain models).

You were probably looking at the **Dedicated** section when you saw the £500 setup fee. We want the **Cloud** section.

---

## Recommended Configuration (as of late May 2026)

For your workload (mostly web UIs, storage of research outputs/reports/generated content, light automation, public marketing site):

**Best current sweet spot**:
- **Server type**: AX51 or AX61 (or the current equivalent in the "Dedicated vCPU" / AX series)
  - These are modern AMD EPYC-based instances with very good price/performance.
- **RAM**: 64 GB or 96 GB minimum (128 GB is nice if budget allows).
- **Boot disk**: Whatever is included (usually 160–320 GB NVMe).
- **Storage**: Attach 1–2 × 2 TB or 3 TB **Volumes** (block storage).
  - Volumes are extremely fast NVMe-backed storage.
  - You can add, resize, or delete them independently of the server.
  - Pricing is roughly €0.05–0.06 per GB per month (very reasonable).

**Example realistic config in your budget**:
- AX51 or AX61 instance (~€70–110/month depending on exact specs and location)
- 2 TB Volume (~€100–120/month)
- Total: Usually lands in the $140–190 range, sometimes lower.

You get modern hardware, easy high storage, no setup fee drama, and excellent network.

---

## How to Find These Options in the Console (Step by Step)

1. Go to https://console.hetzner.cloud/
2. Create a new Project (or use an existing one).
3. Click **Servers** → **Add Server**.
4. Choose a **Location**:
   - Nuremberg (NBG) or Falkenstein (FSN) are usually the cheapest and very reliable.
   - Helsinki (HEL) is also good.
   - They have a US location (Ashburn) now — check pricing there too if you prefer US-based hardware.
5. Under **Server type**, look in these categories:
   - **Dedicated vCPU** (this is where the good AX series live)
   - CPX series (cheaper shared vCPU option if you want to save money)
6. Pick an AX51, AX61, or similar high-core AMD instance.
7. On the right side of the screen, you will see an option to **Add Volume(s)**.
   - This is how you get the 1–3+ TB of storage.
   - You can add multiple volumes and mount them as needed.
8. Choose your SSH key, enable backups if you want (extra cost), and create the server.

**Pro tip**: Prices can vary slightly by location. Check a couple of locations before deciding.

---

## Why This Beats the Older Dedicated Boxes You're Looking At

The Sharktech and Server Mania options you mentioned are running very old 2016-era Intel Xeon E5 CPUs. They give you lots of old cores and some storage, but:
- Poor single-thread performance
- Higher power draw / worse efficiency
- Older platform overall

A modern Hetzner Cloud AX-series instance will feel significantly snappier for running your automation, multiple services, Docker containers, web servers, etc., while giving you easy, fast storage expansion.

---

## Suggested Architecture on the Server

Once the Hetzner Cloud server is running:

- Use **Cloudflare Tunnel** (cloudflared) to expose only the admin dashboard securely (no public ports needed for admin).
- Serve the public marketing site (SEO pages, blogs, product highlights, affiliate content) publicly, preferably with Cloudflare in front (Pages + R2 for assets is excellent and cheap).
- Use Docker Compose to run:
  - The MoneyTree admin (FastAPI dashboard + tools) — only reachable via the tunnel.
  - Any light backend services or automation glue.
- Store large/cold data (old research outputs, generated images/videos, archives) in **Cloudflare R2** (zero egress fees) instead of filling up the server's volumes.

This gives you:
- Excellent global performance for public content.
- Proper security isolation for admin tools.
- Cheap, flexible high storage.

---

## Next Steps I Recommend

1. Go into the Hetzner Cloud console right now and look at the AX51/AX61 (or current equivalent) prices + what 2 TB and 3 TB volumes cost in a couple of locations.
2. Share the exact specs + monthly prices you see for 1–2 configurations you're considering.
3. I can then give you a precise recommendation (instance size + volume strategy + rough monthly cost).

Would you like me to also prepare a sample `docker-compose.yml` + nginx + cloudflared setup tailored for this architecture once you pick a server?

Just paste the configs/pricing you see in the Hetzner console and I'll help you narrow it down immediately.