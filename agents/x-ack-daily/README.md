# x-ack-daily

Deterministic daily X poster for ACK Genesis GTM.

- **Prompt:** [PROMPT.md](./PROMPT.md)
- **Runner:** `/data/moneytree-src/scripts/x-ack-daily.py`
- **Quota:** 5 URL + 45 plain / UTC day ≈ **$1.67–$1.69** API
- **Cron:** `15 13 * * *` → log `/home/curt/logs/moneytree/x-ack-daily.log`

```bash
# dry
X_DAILY_DRY=1 python3 /data/moneytree-src/scripts/x-ack-daily.py

# force re-run same UTC day (careful — burns daily post cap)
X_DAILY_FORCE=1 python3 /data/moneytree-src/scripts/x-ack-daily.py
```
