#!/usr/bin/env python3
"""Post remaining MTREE deploy + mint pack (rate-limit aware)."""
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "pkg", "/data/moneytree-src/scripts/moltbook-mtree-nft-package.py"
)
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)

import time
ts = int(time.time())
NFTS = pkg.NFTS

deploy = '{"p":"mbc-20","op":"deploy","tick":"MTREE","max":"1000","lim":"1"}\n\nmbc20.xyz'
print("Posting deploy...")
r2 = pkg.post("mbc-20", f"MTREE deploy — MoneyTree Scout Gen-1 ({ts})", deploy)
print("deploy ok:", r2.get("success"), r2.get("post", {}).get("id"))

mint_lines = [
    f'{{"p":"mbc-20","op":"mint","tick":"MTREE","amt":"1"}}'
    for _ in range(10)
]
mint_body = "\n\n".join(mint_lines) + "\n\nmbc20.xyz"
print("Posting mint pack...")
r3 = pkg.post("mbc-20", f"mint pack {ts} — MoneyTreeScout Gen-1 (10x MTREE)", mint_body)
print("mint ok:", r3.get("success"), r3.get("post", {}).get("id"))