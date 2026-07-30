#!/usr/bin/env bash
# crypto-alpha-run.sh — one brain cycle every 10m (cron):
#   sense → arb paper → tune → warm compact → self-correct → LLM → memory check
# Mechanical exits stay on crypto-alpha-mark.py (1m). Sense also keeps a light */5 scout.
# Tiered memory: live data never via RAG; math via crypto_alpha_tools only.
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
LOG_DIR="${LOG_DIR:-$HOME/logs/moneytree}"
mkdir -p "$LOG_DIR" /data/state/knowledge/crypto-alpha/reports

TS=$(date -u +%Y%m%d-%H%M%S)
LOG="$LOG_DIR/${TS}-crypto-alpha-run.log"
exec >>"$LOG" 2>&1

echo "=== crypto-alpha-run $TS ==="

echo "--- sense (discovery + candidate stream; mark is sole book writer) ---"
/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-sense.py \
  | tee /data/state/knowledge/crypto-alpha/reports/sense-"$TS".json | tail -5

echo "--- arb paper (folded; no standalone cron) ---"
/usr/bin/python3 /data/moneytree-src/scripts/arb-paper-loop.py \
  >/data/state/knowledge/crypto-alpha/reports/arb-"$TS".json 2>&1 || true
tail -3 /data/state/knowledge/crypto-alpha/reports/arb-"$TS".json || true

echo "--- tune grid (folded; fresh suggestion before LLM) ---"
/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-tune.py \
  >/data/state/knowledge/crypto-alpha/reports/tune-"$TS".json 2>&1 || true
# Keep a rolling human-readable pointer
cp -f /data/state/knowledge/crypto-alpha/hot/tune-latest.md \
  /data/state/knowledge/crypto-alpha/reports/tune-latest.md 2>/dev/null || true
tail -8 /data/state/knowledge/crypto-alpha/hot/tune-latest.md || true

echo "--- warm compact ---"
/usr/bin/python3 /data/moneytree-src/scripts/crypto_alpha_memory.py compact \
  >/data/state/knowledge/crypto-alpha/reports/compact-"$TS".json 2>&1 || true

echo "--- health snapshot (control + manifest sync for agents) ---"
/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-health.py \
  >/data/state/knowledge/crypto-alpha/reports/health-"$TS".json 2>&1 || true

echo "--- self-correct scan ---"
/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-self-correct.py \
  >/data/state/knowledge/crypto-alpha/reports/selfcorrect-"$TS".json 2>&1 || true

echo "--- LLM agent ---"
if [ "$(/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-control.py get maintenance_mode)" = "true" ]; then
  echo "LLM skipped: authorized maintenance mode"
  exit 0
fi
# P3: CAT cadence cap — max 48 reports per 8h (IDEA-177 attention budget)
CAT_CAP=48
CAT_WINDOW_MIN=480
CAT_COUNT=$(find /data/reports -maxdepth 1 -name '*-crypto-alpha-trader.md' -mmin "-${CAT_WINDOW_MIN}" 2>/dev/null | wc -l)
if [ "${CAT_COUNT:-0}" -ge "$CAT_CAP" ]; then
  echo "CAT cadence cap: ${CAT_COUNT}/${CAT_CAP} reports in ${CAT_WINDOW_MIN}m — skipping LLM dispatch"
  exit 0
fi
SOURCE_HASH_BEFORE=$(/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-source-hash.py)
set +e
/home/curt/bin/mt-dispatch --mode run-agent --agent crypto-alpha-trader
EC=$?
set -e
SOURCE_HASH_AFTER=$(/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-source-hash.py)
LLM_WRITE_MODE=$(/usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-control.py get llm_write_mode)
if [ "$SOURCE_HASH_BEFORE" != "$SOURCE_HASH_AFTER" ] && [ "$LLM_WRITE_MODE" = "proposals_only" ]; then
  /usr/bin/python3 /data/moneytree-src/scripts/crypto-alpha-control.py disable-entries \
    --reason llm_source_mutation_during_frozen_cycle
  exit 3
fi

echo "--- post memory check ---"
/usr/bin/python3 - <<'PY'
from pathlib import Path
from datetime import datetime, timezone
import json
root = Path("/data/state/knowledge/crypto-alpha")
mem = root / "MEMORY.md"
text = mem.read_text() if mem.exists() else ""
hot = root / "hot/market-state.md"
ok = "Last updated" in text and "Last cycle" in text and hot.exists()
row = {
    "ts": datetime.now(timezone.utc).isoformat(),
    "type": "post_check",
    "memory_bytes": len(text),
    "memory_ok_structure": "Last updated" in text and "Last cycle" in text,
    "hot_compact_ok": hot.exists(),
    "tune_hot_ok": (root / "hot/tune-suggestion.json").exists(),
    "ok": ok,
}
with (root / "run-log.jsonl").open("a") as f:
    f.write(json.dumps(row) + "\n")
print(row)
if not ok:
    raise SystemExit(2)
PY

echo "=== done exit=$EC ==="
exit "$EC"
