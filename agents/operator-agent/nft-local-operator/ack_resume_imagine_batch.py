#!/usr/bin/env python3
"""List missing imagine-raw tokens and composite after manual image_gen drops."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from ack_config import PKG_ACK

ROOT = Path(__file__).resolve().parent
QUEUE = PKG_ACK / "imagine-queue.jsonl"
RAW_DIR = PKG_ACK / "art" / "imagine-raw"


def missing_raw(start: int, end: int) -> list[int]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    return [i for i in range(start, end + 1) if not (RAW_DIR / f"{i:04d}-premium.png").exists()]


def load_queue_slice(start: int, end: int) -> dict[int, dict]:
    out: dict[int, dict] = {}
    if not QUEUE.exists():
        return out
    for line in QUEUE.read_text().splitlines():
        if not line.strip():
            continue
        o = json.loads(line)
        tid = int(o["token_id"])
        if start <= tid <= end:
            out[tid] = o
    return out


def composite_range(start: int, end: int) -> int:
    done = 0
    for tid in range(start, end + 1):
        raw = RAW_DIR / f"{tid:04d}-premium.png"
        if not raw.exists():
            continue
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "composite_ack_overlay.py"),
                "--token-id",
                str(tid),
                "--raw",
                str(raw),
            ]
        )
        done += 1
    print(f"composited {done} cards")
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description="ACK imagine batch resume helper")
    ap.add_argument("--from-id", type=int, default=401)
    ap.add_argument("--to-id", type=int, default=500)
    ap.add_argument("--composite-pending", action="store_true")
    ap.add_argument("--print-next", type=int, default=5)
    args = ap.parse_args()

    miss = missing_raw(args.from_id, args.to_id)
    q = load_queue_slice(args.from_id, args.to_id)
    print(f"missing imagine-raw [{args.from_id}..{args.to_id}]: {len(miss)}")
    if args.composite_pending:
        composite_range(args.from_id, args.to_id)
        return 0
    for tid in miss[: args.print_next]:
        row = q.get(tid)
        if row:
            print(f"\n### TOKEN {tid}\nOUTPUT: {PKG_ACK / row['output']}\nPROMPT:\n{row['prompt']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())