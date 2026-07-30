#!/usr/bin/env python3
"""Pin nft-package-ack-v1 to IPFS (Pinata preferred) and write ipfs-base-uri.txt.

Zero-trust: JWT only from env PINATA_JWT or ~/.config/moneytree/ipfs/pinata.json
(chmod 600). Never print the full JWT.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from ack_config import PKG_ACK

PINATA_CFG = Path.home() / ".config" / "moneytree" / "ipfs" / "pinata.json"
LOCAL_URI = Path.home() / ".moneytree" / "nft" / "ack-v1" / "ipfs-base-uri.txt"
PKG_URI = PKG_ACK / "ipfs-base-uri.txt"
SERVER_URI = Path("/data/state/knowledge/moltbook-scout/nft-package-ack-v1/ipfs-base-uri.txt")


def load_jwt() -> str | None:
    env = os.environ.get("PINATA_JWT", "").strip()
    if env:
        return env
    if PINATA_CFG.exists():
        data = json.loads(PINATA_CFG.read_text())
        return (data.get("jwt") or data.get("PINATA_JWT") or "").strip() or None
    return None


def write_uri_files(base_uri: str) -> None:
    if not base_uri.endswith("/"):
        base_uri = base_uri + "/"
    for path in (PKG_URI, LOCAL_URI, SERVER_URI):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(base_uri + "\n")
            print(f"wrote {path}")
        except OSError as e:
            print(f"skip {path}: {e}")


def pin_pinata_folder(pkg: Path, jwt: str) -> str:
    """Pin directory via Pinata pinFileToIPFS (multipart). Returns ipfs://CID/."""
    # Prefer pinata CLI if present
    if subprocess.call(["which", "pinata"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
        out = subprocess.check_output(
            ["pinata", "pin", "file", str(pkg), "--name", "nft-package-ack-v1"],
            text=True,
            env={**os.environ, "PINATA_JWT": jwt},
        )
        print(out)
        for line in out.splitlines():
            if "Qm" in line or "bafy" in line:
                for tok in line.replace(",", " ").split():
                    if tok.startswith("Qm") or tok.startswith("bafy"):
                        return f"ipfs://{tok}/"
        raise RuntimeError("pinata CLI succeeded but no CID parsed")

    # Python multipart for a tarball of the package (Pinata accepts single file or many)
    # Use pin by CID after local ipfs add if available
    if subprocess.call(["which", "ipfs"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
        cid = subprocess.check_output(
            ["ipfs", "add", "-r", "-Q", "--cid-version=1", str(pkg)],
            text=True,
        ).strip().splitlines()[-1]
        # Also try pin remote if pinata configured
        req = urllib.request.Request(
            "https://api.pinata.cloud/pinning/pinByHash",
            data=json.dumps({"hashToPin": cid, "pinataMetadata": {"name": "nft-package-ack-v1"}}).encode(),
            headers={
                "Authorization": f"Bearer {jwt}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = json.loads(resp.read().decode())
                print("pinByHash:", {k: body.get(k) for k in ("IpfsHash", "id", "status") if k in body or True})
        except urllib.error.HTTPError as e:
            print("pinByHash note:", e.read()[:200])
        return f"ipfs://{cid}/"

    # Fallback: pin JSON metadata only via pinJSON (not full art — warn)
    print(
        "ERROR: No pinata CLI and no local ipfs daemon.\n"
        "Install: https://docs.pinata.cloud OR run `ipfs daemon` + `ipfs add -r`.\n"
        "Or owner: Pinata web UI → upload folder → paste CID:\n"
        f"  python3 {Path(__file__).name} --set-cid QmYOUR\n"
    )
    raise SystemExit(2)


def apply_cid_to_package(base_uri: str) -> None:
    """Rewrite manifests + metadata with real base URI (no art regen)."""
    root = Path(__file__).resolve().parent
    subprocess.check_call(
        [sys.executable, str(root / "generate_manifests.py"), "--base-uri", base_uri],
        cwd=str(root),
    )
    subprocess.check_call(
        [sys.executable, str(root / "generate_metadata_ack.py"), "--base-uri", base_uri],
        cwd=str(root),
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Pin ACK package / set IPFS base URI")
    ap.add_argument("--set-cid", default="", help="CID only (Qm… or bafy…) — skip upload")
    ap.add_argument("--set-uri", default="", help="Full ipfs://…/ URI")
    ap.add_argument("--no-regen", action="store_true", help="Do not regenerate manifests/metadata")
    ap.add_argument("--pkg", type=Path, default=PKG_ACK)
    args = ap.parse_args()

    if args.set_uri:
        base = args.set_uri if args.set_uri.endswith("/") else args.set_uri + "/"
    elif args.set_cid:
        cid = args.set_cid.strip().replace("ipfs://", "").strip("/")
        base = f"ipfs://{cid}/"
    else:
        jwt = load_jwt()
        if not jwt:
            print(
                "AUTH-002 still open: no PINATA_JWT.\n"
                "Owner options:\n"
                "  1) export PINATA_JWT=…  (or write ~/.config/moneytree/ipfs/pinata.json "
                '{"jwt":"…"} chmod 600)\n'
                "  2) Pinata UI upload folder:\n"
                f"       {args.pkg}\n"
                "     then: python3 pin_ack_ipfs.py --set-cid YOUR_CID\n"
            )
            return 2
        print(f"pinning {args.pkg} via Pinata (jwt len={len(jwt)})…")
        base = pin_pinata_folder(args.pkg, jwt)

    write_uri_files(base)
    print("base_uri:", base)
    if not args.no_regen:
        apply_cid_to_package(base)
        print("manifests + metadata rewritten with base URI")
    (PKG_ACK / "nft-mint-readiness.json").write_text(
        json.dumps(
            {
                **(
                    json.loads((PKG_ACK / "nft-mint-readiness.json").read_text())
                    if (PKG_ACK / "nft-mint-readiness.json").exists()
                    else {}
                ),
                "ipfs_cid": base,
                "auth_002_blocked": False,
                "ipfs_resolved_at": __import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            indent=2,
        )
        + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
