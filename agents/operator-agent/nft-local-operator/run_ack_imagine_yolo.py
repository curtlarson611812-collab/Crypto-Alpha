#!/usr/bin/env python3
"""Headless grok yolo imagine for ACK — grok-4.5 + image_gen per token."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
PKG = REPO / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1"
RAW_DIR = PKG / "art" / "imagine-raw"
QUEUE = PKG / "imagine-queue.jsonl"
PROGRESS = PKG / "imagine-yolo-progress.jsonl"
GROK = os.environ.get("GROK_BIN") or str(Path.home() / ".local/bin/grok")
PYTHON = sys.executable
MODEL = os.environ.get("ACK_IMAGINE_MODEL", "grok-4.5")
SLEEP_S = float(os.environ.get("ACK_IMAGINE_SLEEP", "45"))
MAX_RETRIES = int(os.environ.get("ACK_IMAGINE_RETRIES", "3"))


def load_queue_entries(from_id: int, to_id: int) -> list[dict]:
    if not QUEUE.exists():
        subprocess.check_call([PYTHON, str(ROOT / "batch_imagine_ack.py"), "init-queue"], cwd=str(ROOT))
    rows = []
    for line in QUEUE.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        tid = int(row["token_id"])
        if from_id <= tid <= to_id:
            rows.append(row)
    return sorted(rows, key=lambda r: r["token_id"])


def build_yolo_prompt(row: dict) -> str:
    tid = row["token_id"]
    raw = RAW_DIR / f"{tid:04d}-premium.png"
    final = PKG / "art" / f"{tid:04d}-ack-card.png"
    prompt = row["prompt"]
    return (
        f"ACK NFT imagine job token {tid}. YOLO execute fully.\n"
        f"1) image_gen once: prompt={json.dumps(prompt)} aspect_ratio=1:1\n"
        f"2) cp saved image to {raw}\n"
        f"3) cd {ROOT} && {PYTHON} composite_ack_overlay.py --token-id {tid} --raw {raw}\n"
        f"4) Reply JSON: {{\"token_id\":{tid},\"ok\":true}}\n"
        f"Unique art only; never reuse another token file."
    )


def run_one_yolo(row: dict, log_dir: Path) -> dict:
    tid = row["token_id"]
    final = PKG / "art" / f"{tid:04d}-ack-card.png"
    raw = RAW_DIR / f"{tid:04d}-premium.png"
    if raw.exists() and final.exists():
        return {"token_id": tid, "skipped": True, "ok": True}

    prompt = build_yolo_prompt(row)
    log_path = log_dir / f"ack-yolo-{tid:04d}.log"
    cmd = [
        GROK, "--cwd", str(REPO), "--model", MODEL,
        "--always-approve", "--permission-mode", "bypassPermissions",
        "--no-memory", "--max-turns", "8", "-p", prompt,
    ]
    env = os.environ.copy()
    load_key = ROOT / "load-xai-api-key.sh"
    if load_key.is_file():
        subprocess.run(["bash", str(load_key)], check=False, capture_output=True, env=env)

    start = time.time()
    proc = None
    for attempt in range(MAX_RETRIES):
        with open(log_path, "a" if attempt else "w", encoding="utf-8") as lf:
            if attempt:
                lf.write(f"\n--- retry {attempt + 1} after {SLEEP_S}s ---\n")
            proc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, cwd=str(REPO), env=env, timeout=600)
        log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        if "429" not in log_text and "rate" not in log_text.lower():
            break
        if attempt + 1 < MAX_RETRIES:
            time.sleep(SLEEP_S * (attempt + 1))
    if raw.exists() and not final.exists():
        subprocess.run(
            [PYTHON, str(ROOT / "composite_ack_overlay.py"), "--token-id", str(tid), "--raw", str(raw)],
            check=False, cwd=str(ROOT),
        )
    ok = final.exists()
    result = {"token_id": tid, "ok": ok, "rc": proc.returncode, "elapsed_s": round(time.time() - start, 1), "log": str(log_path), "model": MODEL}
    with open(PROGRESS, "a", encoding="utf-8") as pf:
        pf.write(json.dumps(result) + "\n")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-id", type=int, default=1)
    ap.add_argument("--to-id", type=int, default=100)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_queue_entries(args.from_id, args.to_id)
    if args.dry_run:
        print(build_yolo_prompt(rows[0]))
        return 0
    log_dir = Path(f"/tmp/ack-imagine-yolo-{uuid.uuid4().hex[:8]}")
    log_dir.mkdir(parents=True, exist_ok=True)
    print(f"yolo {args.from_id}-{args.to_id} model={MODEL} conc={args.concurrency}")
    results = []
    def _run_with_gap(row: dict) -> dict:
        r = run_one_yolo(row, log_dir)
        if args.concurrency == 1 and SLEEP_S > 0:
            time.sleep(SLEEP_S)
        return r

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futs = {pool.submit(_run_with_gap, row): row for row in rows}
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            print(f"  {'OK' if r.get('ok') else 'FAIL'} token {r['token_id']}")
    ok_n = sum(1 for r in results if r.get("ok"))
    return 0 if ok_n == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
