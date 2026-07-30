#!/usr/bin/env python3
"""ACK premium imagine batch: queue, composite, status."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from ack_config import PKG_ACK, TOTAL_SUPPLY
from ack_imagine_prompts import imagine_prompt, write_queue

ROOT = Path(__file__).resolve().parent
RAW_DIR = PKG_ACK / "art" / "imagine-raw"
PROGRESS = PKG_ACK / "imagine-progress.json"


def load_progress() -> dict:
    if PROGRESS.exists():
        return json.loads(PROGRESS.read_text())
    return {"completed_raw": [], "completed_final": []}


def save_progress(data: dict) -> None:
    PROGRESS.write_text(json.dumps(data, indent=2) + "\n")


def composite_all_pending() -> int:
    prog = load_progress()
    done = 0
    if not RAW_DIR.exists():
        return 0
    for raw in sorted(RAW_DIR.glob("*-premium.png")):
        tid = int(raw.stem.split("-")[0])
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "composite_ack_overlay.py"),
                "--token-id",
                str(tid),
                "--raw",
                str(raw),
            ],
        )
        if tid not in prog["completed_final"]:
            prog["completed_final"].append(tid)
        done += 1
    save_progress(prog)
    print(f"composited {done} finals")
    return done


def status() -> None:
    raw_n = len(list(RAW_DIR.glob("*-premium.png"))) if RAW_DIR.exists() else 0
    final_n = len(list((PKG_ACK / "art").glob("*-ack-card.png")))
    print(f"raw imagine: {raw_n}/{TOTAL_SUPPLY}")
    print(f"final cards: {final_n}/{TOTAL_SUPPLY}")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init-queue")
    p.add_argument("--limit", type=int, default=0)
    sub.add_parser("composite")
    sub.add_parser("status")
    args = ap.parse_args()
    if args.cmd == "init-queue":
        write_queue(args.limit or None)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        print(f"queue written; raw dir {RAW_DIR}")
        return 0
    if args.cmd == "composite":
        composite_all_pending()
        return 0
    if args.cmd == "status":
        status()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())