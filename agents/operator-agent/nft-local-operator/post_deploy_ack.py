#!/usr/bin/env python3
"""Post-deploy ACK checklist: EIP-2981 verify + OpenSea steps + mint-gate probe.

Writes:
  ~/.moneytree/nft/ack-v1/post-deploy-report.json
  package eip2981-verify.json (via verify_eip2981)
  package POST-DEPLOY-OPENSEA.md (human checklist with live CA)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parents[2]
PKG_ACK = SRC / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1"
PKG_LOCAL = Path.home() / ".moneytree" / "nft" / "ack-v1"
MOLTSEA = ROOT / "moltsea"
TREASURY = "0xb4C94dccA295EbEfD64041e96039780190575D01"
POLICY_BPS = 750


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_key_env() -> dict:
    env = os.environ.copy()
    if env.get("MOLTSEA_PRIVATE_KEY"):
        return env
    for name in ("ack-deployer.json", "moneytreescout.json"):
        p = Path.home() / ".config" / "moneytree" / "base" / name
        if p.exists():
            data = json.loads(p.read_text())
            env["MOLTSEA_PRIVATE_KEY"] = data["privateKey"]
            env["MOLTSEA_ADDRESS"] = data.get("address", "")
            break
    return env


def resolve_ca(explicit: str) -> str:
    if explicit:
        return explicit.strip()
    for p in (
        PKG_LOCAL / "contract-address.txt",
        PKG_ACK / "contract-address.txt",
        Path("/data/state/knowledge/moltbook-scout/nft-package-ack-v1/contract-address.txt"),
    ):
        if p.exists():
            return p.read_text().strip()
    raise SystemExit("No collection address — pass --collection or deploy first")


def run_verify(ca: str) -> dict:
    # --write so live CA lands in package eip2981-verify.json
    proc = subprocess.run(
        [sys.executable, str(ROOT / "verify_eip2981.py"), "--collection", ca, "--write"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    for path in (
        PKG_LOCAL / "eip2981-verify.json",
        PKG_ACK / "eip2981-verify.json",
    ):
        if path.exists():
            try:
                data = json.loads(path.read_text())
                if (data.get("collection") or "").lower() == ca.lower() or data.get("status"):
                    return data
            except json.JSONDecodeError:
                pass
    return {"status": "UNKNOWN", "raw_rc": proc.returncode, "collection": ca}


def run_controls_probe(ca: str) -> dict:
    env = _load_key_env()
    env["MOLTSEA_COLLECTION_CA"] = ca
    out_path = PKG_LOCAL / "mint-controls-probe.json"
    PKG_LOCAL.mkdir(parents=True, exist_ok=True)
    env["MTREE_CONTROLS_OUT"] = str(out_path)
    last: dict = {}
    for attempt in range(3):
        if out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        proc = subprocess.run(
            ["node", str(MOLTSEA / "collection_controls.mjs"), "probe", ca],
            cwd=str(MOLTSEA),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        print(proc.stdout)
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
        data = None
        if out_path.exists():
            try:
                data = json.loads(out_path.read_text())
            except json.JSONDecodeError:
                data = None
        if data is None:
            try:
                lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip().startswith("{")]
                data = json.loads(lines[-1]) if lines else {}
            except json.JSONDecodeError:
                data = {"error": proc.stderr or proc.stdout, "rc": proc.returncode}
        last = data or {}
        # Success if we got a name or a definitive has_pause bool
        ctr = last.get("controls") or {}
        if last.get("name") or ctr.get("has_pause") is True or ctr.get("paused") is not None:
            return last
        import time

        time.sleep(0.8 * (attempt + 1))
    return last


def write_opensea_md(ca: str, eip: dict, controls: dict) -> Path:
    eip_probe = eip.get("probe") or {}
    ctl = controls.get("controls") or {}
    roy = controls.get("royalty") or {}
    gate = controls.get("mint_gate") or {}
    recv = eip_probe.get("receiver") or roy.get("receiver")
    bps = eip_probe.get("implied_bps") or roy.get("bps_implied")
    supports = eip_probe.get("supports_2981")
    if supports is None:
        supports = roy.get("supports_eip2981")
    paused = ctl.get("paused")
    can_pause = gate.get("signer_can_pause_static")
    has_pause = ctl.get("has_pause")
    base_uri = ""
    for p in (PKG_LOCAL / "ipfs-base-uri.txt", PKG_ACK / "ipfs-base-uri.txt"):
        if p.exists():
            base_uri = p.read_text().strip()
            break

    md = f"""# ACK post-deploy — OpenSea + royalty + mint gate

**Generated:** {_now()}  
**Collection (Base):** `{ca}`  
**Basescan:** https://basescan.org/address/{ca}  
**OpenSea (Base):** https://opensea.io/assets/base/{ca}/1  
**Stream:** REV-CRYPTO-ACK-MOLTSEA-001  
**Policy treasury:** `{TREASURY}` @ **{POLICY_BPS} bps (7.5%)**

## On-chain EIP-2981 (automatic signal)

| Field | Value |
|-------|--------|
| verify status | **{eip.get("status", "?")}** |
| royalty receiver | `{recv}` |
| implied bps | **{bps}** |
| supports 0x2a55205a | {supports} |

### Interpretation

- If receiver is **not** `{TREASURY}`, Moltsea/platform is capturing on-chain royaltyInfo (common: 1000 bps → platform).
- EIP-2981 does **not** tax wallet-to-wallet transfers; only marketplaces that read `royaltyInfo` or their own fee settings.
- **You cannot change factory-wide royalty** unless you are factory owner.

## OpenSea creator earnings (do this manually — required for 7.5% path)

1. Open https://opensea.io/assets/base/{ca}/1 (any token) → **Collection** page.
2. **Edit collection** (connected wallet should be deployer / collection admin if OS allows).
3. **Creator earnings / Royalties:**
   - Enable creator earnings
   - **Percentage: 7.5%** (750 bps)
   - **Payout address: `{TREASURY}`**
4. Save. Wait for indexing.
5. Spot-check: list one token at a known price; confirm fee line shows 7.5% to treasury (test listing OK).
6. Optional: collection banner/description from metadata `collection.json`; baseURI `{base_uri or "ipfs://…"}`.

### If OpenSea will not let you edit earnings

- Some factory collections lock earnings to on-chain 2981 only.
- Then OS may follow **on-chain receiver** (platform) — document under stream; focus upside on **inventory sales** of self-minted 1–50.

## Mint gate (hold closed / owner-only)

| Field | Value |
|-------|--------|
| has pause() | {has_pause} |
| currently paused | **{paused}** |
| deployer can pause (static) | **{can_pause}** |
| owner() | `{ctl.get("owner")}` |

### If `signer_can_pause_static` is true

```bash
# After self-mint batch 1-50 — close public mint:
python3 mtree_nft_operator.py ack-pause --collection {ca}

# Before next ladder batch:
python3 mtree_nft_operator.py ack-unpause --collection {ca}
python3 mtree_nft_operator.py moltsea-mint --ack --qty 50 --price 0.0015
python3 mtree_nft_operator.py ack-pause --collection {ca}
```

### If pause is NOT callable by deployer

- Mint is **public** at mintPrice for anyone.
- Sequential IDs: mint your batches **quickly** or accept others taking middle IDs.
- There is typically **no** `ownerMint(tokenId)` to reserve specific numbers.

## Ladder defaults (MoneyTree ACK)

| Param | Value |
|-------|--------|
| maxSupply | 500 |
| mint price | 0.0015 ETH |
| batch | **50** self-mint |
| list | higher than mint (Genesis list >> Standard) |
| fund batch 1 | ~0.075 ETH + gas (~0.08 ETH safe) |

## Commands already run / to run

```bash
python3 verify_eip2981.py --collection {ca}
python3 post_deploy_ack.py --collection {ca}
# mint controls only:
node moltsea/collection_controls.mjs probe {ca}
```

## Controls probe notes

{(chr(10).join("- " + x for x in (controls.get("recommendation") or [])) or "- (see mint-controls-probe.json)")}
"""
    PKG_LOCAL.mkdir(parents=True, exist_ok=True)
    for dest in (
        PKG_LOCAL / "POST-DEPLOY-OPENSEA.md",
        PKG_ACK / "POST-DEPLOY-OPENSEA.md",
    ):
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(md)
            print(f"wrote {dest}")
        except OSError as e:
            print(f"skip {dest}: {e}")
    return PKG_ACK / "POST-DEPLOY-OPENSEA.md"


def main() -> int:
    ap = argparse.ArgumentParser(description="ACK post-deploy royalty + OpenSea + mint gate")
    ap.add_argument("--collection", default="")
    ap.add_argument("--skip-probe", action="store_true")
    args = ap.parse_args()
    ca = resolve_ca(args.collection)
    print(f"=== post_deploy_ack CA={ca} ===")
    eip = run_verify(ca)
    controls: dict = {}
    if not args.skip_probe:
        controls = run_controls_probe(ca)
    md = write_opensea_md(ca, eip, controls)
    report = {
        "at": _now(),
        "collection": ca,
        "eip2981": eip,
        "mint_controls": controls,
        "opensea_checklist": str(md),
        "treasury_policy": {"address": TREASURY, "bps": POLICY_BPS},
        "ladder": {"supply": 500, "mint_price_eth": "0.0015", "batch_qty": 50},
    }
    out = PKG_LOCAL / "post-deploy-report.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"wrote {out}")
    # Console summary
    print("\n======== OPENSEA / ROYALTY SUMMARY ========")
    print(f"CA:        {ca}")
    print(f"EIP2981:   {eip.get('status')}")
    print(f"Receiver:  {(eip.get('probe') or {}).get('receiver')}")
    print(f"Pause?:    {(controls.get('controls') or {}).get('has_pause')} paused={(controls.get('controls') or {}).get('paused')}")
    print(f"Can pause: {(controls.get('mint_gate') or {}).get('signer_can_pause_static')}")
    print(f"Checklist: {md}")
    print("==========================================\n")
    return 0 if eip.get("status") in ("PASS", "WARN", "UNKNOWN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
