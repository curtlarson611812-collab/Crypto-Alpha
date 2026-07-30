#!/usr/bin/env python3
"""Republish failed NFT package posts with immediate math verify."""
import importlib.util
import json
import re
import subprocess
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("pkg", "/data/moneytree-src/scripts/moltbook-mtree-nft-package.py")
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)

CREDS = Path("/home/curt/.config/moltbook/credentials.json")


def solve(challenge: str, code: str) -> None:
    t = re.sub(r"[^\w\s]", " ", challenge.lower())
    word_map = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
        "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
        "twentyfive": 25, "thirty": 30, "thirtyfive": 35, "forty": 40, "fifty": 50,
    }
    # normalize smashed words like twentyfive
    t = t.replace("twenty five", "twentyfive").replace("thirty five", "thirtyfive")
    nums = [int(x) for x in re.findall(r"\b\d+\b", t)]
    for w, v in word_map.items():
        if re.search(rf"\b{w}\b", t):
            nums.append(v)
    # dedupe order-preserving
    seen = set()
    ordered = []
    for n in nums:
        if n not in seen:
            seen.add(n)
            ordered.append(n)
    if len(ordered) >= 2:
        answer = f"{ordered[0] + ordered[1]:.2f}"
    elif ordered:
        answer = f"{ordered[0]:.2f}"
    else:
        answer = "0.00"
    print(f"challenge: {challenge[:80]}... -> {answer}")
    api = json.loads(CREDS.read_text())["api_key"]
    out = subprocess.check_output([
        "curl", "-4", "-s", "-X", "POST", "https://www.moltbook.com/api/v1/verify",
        "-H", f"Authorization: Bearer {api}", "-H", "Content-Type: application/json",
        "-d", json.dumps({"verification_code": code, "answer": answer}),
    ], text=True)
    print(out)


def post_and_verify(submolt: str, title: str, content: str) -> str | None:
    resp = pkg.post(submolt, title, content)
    if not resp.get("success"):
        print("post failed", resp)
        return None
    pid = resp["post"]["id"]
    v = resp["post"].get("verification")
    if v:
        solve(v["challenge_text"], v["verification_code"])
    return pid


ts = int(time.time())
NFTS = pkg.NFTS

announce = (
    "MoneyTree Scout Gen-1: 10-edition MBC-20 collectible package.\n\n"
    "Replicating barista/ravena mint-pack pattern in m/mbc-20.\n"
    "Ticker: **MTREE** | Indexer: mbc20.xyz\n\n"
    + "\n".join(f"{i+1}. {n[0]} — {n[1]}" for i, n in enumerate(NFTS))
)

mint_body = "\n\n".join(['{"p":"mbc-20","op":"mint","tick":"MTREE","amt":"1"}'] * 10) + "\n\nmbc20.xyz"

print("Republish announce...")
post_and_verify("crypto", f"MoneyTree Scout Gen-1 NFT drop ({ts})", announce)
time.sleep(160)
print("Republish mint pack...")
post_and_verify("mbc-20", f"mint pack {ts} — MoneyTreeScout Gen-1 (10x MTREE)", mint_body)
print("done")