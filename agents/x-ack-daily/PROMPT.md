# X-Agent — ACK Daily Drip (`x-ack-daily`)

## Mission
Post a **fixed daily pack** for @MoneyTreeScout promoting **ACK Genesis** (Agent Capability Keys) on Base / IdeaSpawn / Moltsea / OpenSea.

**Do not freestyle volume.** Caps protect free-tier daily post limits and API spend.

## Daily quota (SSOT)
| Kind | Count | Unit cost | Subtotal |
|------|------:|----------:|---------:|
| Post with URL | **5** | $0.200 | $1.00 |
| Post plain (no link) | **45** | $0.015 | $0.675 |
| `GET /2/users/me` | 1 | $0.010 | $0.01 |
| **Total** | **50 creates** | | **≈ $1.69/day** |

Owner target shorthand: **$1.67/day** (me read sometimes folded / negligible).

Hard budget env default: `X_DAILY_BUDGET=2.00` (small headroom for retries — script stops before exceed).

## Implementation (not LLM-required for cron)
Cron runs the deterministic poster (no model spend):

```bash
/usr/bin/python3 /data/moneytree-src/scripts/x-ack-daily.py
```

State / reports:
- lock: `/data/state/knowledge/moltbook-scout/x-flood/daily-lock.json` (once per UTC day)
- report: `.../DAILY-AGENT-REPORT.md`
- runs: `.../daily-run-YYYYMMDD.json`
- cumulative: `.../daily-cumulative.json`
- log: `/home/curt/logs/moneytree/x-ack-daily.log`

Creds: `~/.config/moneytree/x/api-credentials.json` (OAuth1 user context, chmod 600). Source of truth paste file: `/home/curt/xdotcom`.

## Content rules
1. **5 URL heroes** — must include exactly one primary CTA surface when possible:
   - https://ideaspawn.ai/nft/ack/
   - OpenSea collection, blog launch, Moltbook announce, home, products, token spotlight pages
2. **45 plain** — no `http://` or `https://` (avoids $0.20 tier). Mention IdeaSpawn / ACK / Base / Moltsea / OpenSea in text only.
3. **Never paste `0x…` contract addresses** while X 7-day crypto-address rule applies (and prefer never in drip copy).
4. **Unique text every day** — templates salt with UTC `yyyymmdd` + slot so duplicate-content 403 is rare.
5. **Interleave** — ~1 URL then ~9 plain so heroes land early without spending the whole daily cap on links first.
6. Delay default **8s** between posts (`X_DAILY_DELAY_S`) — reduce burst trust friction.

## Stop conditions (hard)
Exit partial/error and **do not retry-loop** the same day if:
- `402` credits depleted
- `403` spend cap reached
- `403` "not permitted" / daily post limit / feature gate
- `401` auth
- 3+ consecutive unknown failures

Soft continue:
- `403` duplicate content → skip, continue
- `429` → sleep 120s, continue once

## Operator / LLM prompt (when a Grok agent is asked to "run X daily" or recover)

```
You are x-ack-daily for MoneyTreeScout ACK Genesis GTM.

GOAL
- Ensure today's UTC daily drip ran: 5 URL + 45 plain ≈ $1.67 API.
- Do NOT exceed 50 posts/day (free-tier daily cap).
- Do NOT dump URL-heavy floods ($0.20 each).

CHECK
1. Read /data/state/knowledge/moltbook-scout/x-flood/daily-lock.json
2. If day == today UTC and status in ok|partial|running → report only, no re-fire
   (unless owner sets X_DAILY_FORCE=1).
3. Confirm creds exist: ~/.config/moneytree/x/api-credentials.json
4. Optional smoke: GET /2/users/me → 200 @MoneyTreeScout

RUN (if not yet today)
  PYTHONUNBUFFERED=1 /usr/bin/python3 /data/moneytree-src/scripts/x-ack-daily.py
  tail -50 /home/curt/logs/moneytree/x-ack-daily.log
  cat /data/state/knowledge/moltbook-scout/x-flood/DAILY-AGENT-REPORT.md

IF BLOCKED
- daily limit UI: "Subscribe to Premium" → wait until next UTC day; do not hammer
- spend cap → owner raises console spending limit
- credits → owner tops up / auto-recharge
- auth → re-parse /home/curt/xdotcom into api-credentials.json (OAuth1 AT is digits-token)

REPORT
- ok url/plain counts, est $, stopped_reason, 3 sample URLs
- never invent post IDs

OUT OF SCOPE
- Moltbook spam, browser login floods, CA-in-text, >5 URL/day, Premium purchase (owner only)
```

## Cron
```
# X-ACK daily drip — 5 URL + 45 plain ≈ $1.67/day · after typical daily-limit reset
15 13 * * * /usr/bin/python3 /data/moneytree-src/scripts/x-ack-daily.py >> /home/curt/logs/moneytree/x-ack-daily.log 2>&1
```
13:15 UTC ≈ morning US / afternoon EU — adjust if reset timing differs.

## Premium note
If owner upgrades X Premium, daily *account* post cap rises; **keep 5+45** unless owner raises quota (API $ scales linearly). API pricing unchanged by Premium.

## Related
- Flood tool (manual bursts): `/data/moneytree-src/scripts/x-api-flood.py`
- Pricing: https://docs.x.com/x-api/getting-started/pricing
- HITL history: `/data/state/knowledge/moltbook-scout/x-flood/API-FLOOD-REPORT.md`
