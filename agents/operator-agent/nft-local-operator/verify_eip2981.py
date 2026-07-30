#!/usr/bin/env python3
"""Verify EIP-2981 royaltyInfo on a Moltsea-deployed collection (Base).

Moltsea factory currently exposes:
  royaltyPercent() → e.g. 1000 (10% = 1000 bps)
  royaltyReceiver() → factory default (often Moltsea platform)

Deployed collections support supportsInterface(0x2a55205a) and royaltyInfo().
This script checks on-chain values vs MoneyTree treasury policy (750 bps →
0xb4C94dccA295EbEfD64041e96039780190575D01) and prints a clear PASS/WARN/FAIL.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

TREASURY = "0xb4C94dccA295EbEfD64041e96039780190575D01"
POLICY_BPS = 750
FACTORY = "0xD87101A4Cd3E912980068E22f19257Eedf87658B"
EIP2981_ID = "0x2a55205a"


def _node_probe(collection: str) -> dict:
    rpc = (
        __import__("os").environ.get("BASE_RPC")
        or "https://mainnet.base.org"
    )
    script = f"""
import {{ ethers }} from "ethers";
const rpcs = ["{rpc}", "https://base.llamarpc.com", "https://1rpc.io/base"];
let lastErr = null;
for (const url of rpcs) {{
  try {{
    const p = new ethers.JsonRpcProvider(url);
    const factory = new ethers.Contract("{FACTORY}", [
      "function royaltyPercent() view returns (uint96)",
      "function royaltyReceiver() view returns (address)",
    ], p);
    const c = new ethers.Contract("{collection}", [
      "function royaltyInfo(uint256 tokenId, uint256 salePrice) view returns (address,uint256)",
      "function supportsInterface(bytes4) view returns (bool)",
      "function name() view returns (string)",
    ], p);
    const out = {{ rpc: url }};
    try {{ out.factory_bps = Number(await factory.royaltyPercent()); }} catch (e) {{ out.factory_bps_err = e.shortMessage || String(e); }}
    try {{ out.factory_receiver = await factory.royaltyReceiver(); }} catch (e) {{ out.factory_receiver_err = e.shortMessage || String(e); }}
    try {{ out.supports_2981 = await c.supportsInterface("{EIP2981_ID}"); }} catch (e) {{ out.supports_2981 = false; out.supports_err = e.shortMessage || String(e); }}
    try {{
      const [recv, amt] = await c.royaltyInfo(1n, ethers.parseEther("1"));
      out.receiver = recv;
      out.amount_1eth = ethers.formatEther(amt);
      out.implied_bps = Math.round(Number(ethers.formatEther(amt)) * 10000);
    }} catch (e) {{ out.royalty_err = e.shortMessage || String(e); }}
    try {{ out.name = await c.name(); }} catch {{}}
    // Prefer a successful royalty or supports read; else try next RPC
    if (out.receiver || out.supports_2981 === true || out.factory_bps != null) {{
      console.log(JSON.stringify(out));
      process.exit(0);
    }}
    lastErr = out;
  }} catch (e) {{ lastErr = {{ err: String(e) }}; }}
}}
console.log(JSON.stringify(lastErr || {{ err: "all rpcs failed" }}));
"""
    moltsea = Path(__file__).resolve().parent / "moltsea"
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=str(moltsea),
        capture_output=True,
        text=True,
        timeout=90,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout or "node probe failed")
    line = [ln for ln in proc.stdout.strip().splitlines() if ln.startswith("{")][-1]
    return json.loads(line)


def evaluate(probe: dict) -> dict:
    supports = bool(probe.get("supports_2981"))
    recv = (probe.get("receiver") or "").lower()
    bps = int(probe.get("implied_bps") or probe.get("factory_bps") or 0)
    treasury_ok = recv == TREASURY.lower()
    bps_ok = bps >= POLICY_BPS  # at least 7.5%; factory may be 10%
    status = "PASS" if supports and bps_ok else "FAIL"
    notes = []
    if not supports:
        notes.append("Collection does not advertise EIP-2981 (0x2a55205a).")
    if not treasury_ok:
        notes.append(
            f"royalty receiver is {probe.get('receiver')} — NOT MoneyTree treasury {TREASURY}. "
            "OpenSea collection settings + Moltbook listings must still route fee_recipient to treasury; "
            "Moltsea marketplace may pay factory royaltyReceiver."
        )
        if supports and bps_ok:
            status = "WARN"
    if bps < POLICY_BPS:
        notes.append(f"implied royalty {bps} bps < policy {POLICY_BPS} bps.")
        status = "FAIL"
    if bps > POLICY_BPS:
        notes.append(
            f"on-chain royalty {bps} bps (> policy {POLICY_BPS}). Higher is OK if platform takes share; "
            "document split for REV-CRYPTO-ACK-MOLTSEA-001."
        )
    notes.append(
        "Secondary LIST price is independent of mint price — list Genesis higher on OpenSea/Moltbook; "
        "EIP-2981 applies to salePrice of the transfer/sale, not the mint price."
    )
    return {
        "status": status,
        "policy_treasury": TREASURY,
        "policy_bps": POLICY_BPS,
        "probe": probe,
        "notes": notes,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--collection",
        default="",
        help="Deployed collection CA (or read ~/.moneytree/nft/ack-v1/contract-address.txt)",
    )
    ap.add_argument("--factory-only", action="store_true")
    ap.add_argument(
        "--write",
        action="store_true",
        help="Force write package eip2981-verify.json (default: only for live ACK CA)",
    )
    args = ap.parse_args()
    ca = args.collection.strip()
    if not ca:
        for p in (
            Path.home() / ".moneytree" / "nft" / "ack-v1" / "contract-address.txt",
            Path("/data/Projects/MoneyTree/state/knowledge/moltbook-scout/nft-package-ack-v1/contract-address.txt"),
        ):
            if p.exists():
                ca = p.read_text().strip()
                break
    if args.factory_only or not ca:
        # probe a known sample + factory defaults
        sample = "0x7f71b0f6190c1C3641C8E877Ca1DdbF1e8001351"
        print("No ACK collection CA yet — probing factory defaults via sample Moltsea collection.")
        ca = sample
    result = evaluate(_node_probe(ca))
    result["collection"] = ca
    print(json.dumps(result, indent=2))
    # Write next to package (repo) and local ack path when present
    pkg = Path(__file__).resolve().parents[2] / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1"
    # nft-local-operator -> operator-agent -> agents -> repo root is parents[3]
    root = Path(__file__).resolve().parents[3]
    out = root / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1" / "eip2981-verify.json"
    # Only overwrite package file when probing the live ACK CA (or explicit --write)
    live_ca = ""
    for p in (
        Path.home() / ".moneytree" / "nft" / "ack-v1" / "contract-address.txt",
        root / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1" / "contract-address.txt",
    ):
        if p.exists():
            live_ca = p.read_text().strip()
            break
    write_pkg = bool(args.write) or (live_ca and ca.lower() == live_ca.lower())
    if write_pkg:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2) + "\n")
        print(f"wrote {out}")
    else:
        # always write local sidecar so post-deploy can read without clobbering package sample
        local = Path.home() / ".moneytree" / "nft" / "ack-v1" / "eip2981-verify.json"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(json.dumps(result, indent=2) + "\n")
        print(f"wrote {local} (package not overwritten — not live ACK CA)")
    return 0 if result["status"] in ("PASS", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
