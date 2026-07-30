#!/usr/bin/env python3
import importlib.util
import time

spec = importlib.util.spec_from_file_location("pkg", "/data/moneytree-src/scripts/moltbook-mtree-nft-package.py")
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)

ts = int(time.time())
NFTS = pkg.NFTS
announce = (
    "MoneyTree Scout Gen-1 — 10 MBC-20 editions (MTREE).\n"
    "Pattern: barista mint packs + kestrelnitro MBC-20 analysis.\n\n"
    + "\n".join(f"#{i+1} {n[0]}" for i, n in enumerate(NFTS))
    + "\n\nDeploy: verified. Mint pack below.\nmbc20.xyz"
)
mint_body = "\n\n".join(['{"p":"mbc-20","op":"mint","tick":"MTREE","amt":"1"}'] * 10) + "\n\nmbc20.xyz"

r1 = pkg.post("crypto", f"MTREE Gen-1 gallery ({ts})", announce)
print("announce", r1.get("success"), r1.get("post", {}).get("id"), r1.get("post", {}).get("verification_status"))
time.sleep(160)
r2 = pkg.post("mbc-20", f"mint pack {ts} MTREE x10", mint_body)
print("mint", r2.get("success"), r2.get("post", {}).get("id"))