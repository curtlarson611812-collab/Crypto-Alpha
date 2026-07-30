#!/usr/bin/env python3
"""Build Gen-1 dual-CID layout for ACK under nft-package-ack-v1/ipfs-stage/.

On server (Kubo):
  export IPFS_PATH=/data/ipfs PATH=$HOME/bin:$PATH
  ART=$(ipfs add -r -Q --cid-version=1 ipfs-stage/art)
  # rewrite metadata with --art-uri ipfs://$ART/ then:
  META=$(ipfs add -r -Q --cid-version=1 ipfs-stage/metadata)
  echo "ipfs://$META/" > ipfs-base-uri.txt
  # contract baseURI = metadata CID; images = art CID (already inside JSON)
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from ack_config import PKG_ACK

ROOT = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--art-uri", default="ipfs://REPLACE_WITH_ART_CID/")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    cmd = [
        sys.executable,
        str(ROOT / "generate_metadata_ack.py"),
        "--base-uri",
        "ipfs://REPLACE_WITH_METADATA_CID/",
        "--art-uri",
        args.art_uri,
        "--flat-ipfs-stage",
    ]
    if args.limit:
        cmd += ["--limit", str(args.limit)]
    print("$", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))
    stage = PKG_ACK / "ipfs-stage"
    print(
        f"""
Next on server (Kubo already running):

  export PATH=$HOME/bin:$PATH IPFS_PATH=/data/ipfs
  cd /data/state/knowledge/moltbook-scout/nft-package-ack-v1   # after rsync
  ART=$(ipfs add -r -Q --cid-version=1 ipfs-stage/art)
  echo art=$ART
  # re-run metadata with real art CID:
  cd /data/moneytree-src/agents/operator-agent/nft-local-operator
  python3 generate_metadata_ack.py --art-uri "ipfs://$ART/" --flat-ipfs-stage
  # re-copy stage from package if generator writes relative PKG_ACK
  META=$(ipfs add -r -Q --cid-version=1 /data/state/knowledge/moltbook-scout/nft-package-ack-v1/ipfs-stage/metadata)
  echo "ipfs://$META/" | tee \\
    ~/.moneytree/nft/ack-v1/ipfs-base-uri.txt \\
    /data/state/knowledge/moltbook-scout/nft-package-ack-v1/ipfs-base-uri.txt \\
    /data/state/treasury/ack-v1-ipfs-base-uri.txt
  curl -sS -o /dev/null -w '%{{http_code}}\\n' "http://127.0.0.1:8080/ipfs/$META/1.json"

Deploy base-uri = contents of ipfs-base-uri.txt (metadata CID).
"""
    )
    print("stage:", stage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
