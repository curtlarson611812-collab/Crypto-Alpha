#!/usr/bin/env python3
"""One-shot ACK v1 package build: manifests → metadata → art."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(script: str, *extra: str) -> None:
    cmd = [sys.executable, str(ROOT / script), *extra]
    print("$", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--base-uri", default="ipfs://REPLACE_WITH_CID/")
    ap.add_argument("--limit", type=int, default=0, help="0 = full 500 editions")
    args = ap.parse_args()
    lim = ["--limit", str(args.limit)] if args.limit else []
    base = ["--base-uri", args.base_uri]

    run("generate_manifests.py", *base, *lim)
    run("generate_metadata_ack.py", *base, *lim)
    run("generate_art_ack.py", *lim)
    run("build_gallery_ack.py")
    print("ACK build complete. Next: IPFS pin nft-package-ack-v1 → ipfs-base-uri.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())