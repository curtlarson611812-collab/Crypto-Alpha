#!/usr/bin/env python3
"""
MoneyTree LocalOperator — MTREE Gen-1 NFT creation harness.

Runs on the laptop (Pop!_OS). Server prepares collection spec + art; LocalOperator
handles HITL wallet gates, IPFS pin, Moltsea deploy/mint, gallery preview, and
channel responses with flight recorder traces.

Zero-trust: private keys never enter LLM context. Keys live in ~/.config/moneytree/base/
with chmod 600; scripts load via env only at execution time.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parents[2]
PKG_SERVER = Path("/data/state/knowledge/moltbook-scout/nft-package-mtree-gen1")
PKG_LOCAL = Path.home() / ".moneytree" / "nft" / "mtree-gen1"
PKG_ACK_SERVER = Path("/data/state/knowledge/moltbook-scout/nft-package-ack-v1")
PKG_ACK_LOCAL = Path.home() / ".moneytree" / "nft" / "ack-v1"
WALLET_DIR = Path.home() / ".config" / "moneytree" / "base"
STATE_FILE = PKG_LOCAL / "pipeline-state.json"
MOLTSEA_DIR = ROOT / "moltsea"
PLAYBOOK = ROOT / "MTREE-NFT-LOCAL-OPERATOR.md"

# Display default; mint.mjs uses MTREE_SPEND_CAP (0.12 for ACK batch-50).
SPEND_CAP_ETH = "0.12"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"created_at": _now(), "steps": {}}


def _save_state(state: dict) -> None:
    PKG_LOCAL.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = _now()
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n")


def _run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> int:
    print(f"$ {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=cwd or ROOT, env=env)


def cmd_status(_: argparse.Namespace) -> int:
    state = _load_state()
    wallet = WALLET_DIR / "moneytreescout.json"
    print("=== MTREE Gen-1 LocalOperator Status ===")
    print(f"Playbook:     {PLAYBOOK}")
    print(f"Local pack:   {PKG_LOCAL} ({'exists' if PKG_LOCAL.exists() else 'missing — run sync'})")
    print(f"Server pack:  {PKG_SERVER} ({'exists' if PKG_SERVER.exists() else 'n/a on laptop'})")
    print(f"Wallet:       {wallet} ({'ready' if wallet.exists() else 'not created'})")
    print(f"Spend cap:    {SPEND_CAP_ETH} ETH (HITL required above)")
    print(f"Moltsea dir:  {MOLTSEA_DIR}")
    print("Pipeline steps:")
    for k, v in state.get("steps", {}).items():
        print(f"  [{v.get('status', '?'):8}] {k}: {v.get('note', '')}")
    return 0


def cmd_sync(_: argparse.Namespace) -> int:
    """Pull server NFT package via SSH channel or local /data mirror."""
    PKG_LOCAL.mkdir(parents=True, exist_ok=True)
    if PKG_SERVER.exists():
        subprocess.check_call(["rsync", "-a", f"{PKG_SERVER}/", f"{PKG_LOCAL}/"])
        print(f"synced {PKG_SERVER} -> {PKG_LOCAL}")
    else:
        key = Path.home() / ".ssh" / "moneytree_ssh_agent"
        remote = "curt@ssh.ideaspawn.ai:/data/state/knowledge/moltbook-scout/nft-package-mtree-gen1/"
        if key.exists():
            subprocess.check_call(["rsync", "-a", "-e", f"ssh -i {key}", remote, str(PKG_LOCAL) + "/"])
            print(f"synced via SSH -> {PKG_LOCAL}")
        else:
            print("No server path and no SSH key; copy nft-package-mtree-gen1 manually.")
            return 1
    state = _load_state()
    state["steps"]["sync"] = {"status": "done", "note": str(PKG_LOCAL), "at": _now()}
    _save_state(state)
    return 0


def cmd_ack_build(args: argparse.Namespace) -> int:
    cmd = [sys.executable, str(ROOT / "ack_build_all.py")]
    if args.base_uri:
        cmd += ["--base-uri", args.base_uri]
    if args.limit:
        cmd += ["--limit", str(args.limit)]
    rc = _run(cmd)
    if rc == 0:
        state = _load_state()
        state["steps"]["ack_build"] = {"status": "done", "limit": args.limit or 500, "at": _now()}
        _save_state(state)
    return rc


def cmd_sync_ack(_: argparse.Namespace) -> int:
    PKG_ACK_LOCAL.mkdir(parents=True, exist_ok=True)
    project_pkg = SRC / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1"
    if project_pkg.exists():
        subprocess.check_call(["rsync", "-a", f"{project_pkg}/", f"{PKG_ACK_LOCAL}/"])
        print(f"synced {project_pkg} -> {PKG_ACK_LOCAL}")
    elif PKG_ACK_SERVER.exists():
        subprocess.check_call(["rsync", "-a", f"{PKG_ACK_SERVER}/", f"{PKG_ACK_LOCAL}/"])
        print(f"synced {PKG_ACK_SERVER} -> {PKG_ACK_LOCAL}")
    else:
        key = Path.home() / ".ssh" / "moneytree_ssh_agent"
        remote = "curt@ssh.ideaspawn.ai:/data/state/knowledge/moltbook-scout/nft-package-ack-v1/"
        if key.exists():
            subprocess.check_call(["rsync", "-a", "-e", f"ssh -i {key}", remote, str(PKG_ACK_LOCAL) + "/"])
        else:
            print("ACK package missing locally; run ack-build first.")
            return 1
    state = _load_state()
    state["steps"]["sync_ack"] = {"status": "done", "at": _now()}
    _save_state(state)
    return 0


def cmd_gen_art(args: argparse.Namespace) -> int:
    script = ROOT / "generate_art_ack.py" if getattr(args, "ack", False) else ROOT / "generate_art.py"
    cmd = [sys.executable, str(script)]
    if getattr(args, "limit", 0):
        cmd += ["--limit", str(args.limit)]
    rc = _run(cmd)
    if rc == 0:
        state = _load_state()
        state["steps"]["gen_art"] = {"status": "done", "at": _now()}
        _save_state(state)
    return rc


def cmd_gen_metadata(args: argparse.Namespace) -> int:
    script = ROOT / "generate_metadata.py"
    cmd = [sys.executable, str(script)]
    if args.base_uri:
        cmd += ["--base-uri", args.base_uri]
    rc = _run(cmd)
    if rc == 0:
        state = _load_state()
        state["steps"]["gen_metadata"] = {"status": "done", "base_uri": args.base_uri or "template", "at": _now()}
        _save_state(state)
    return rc


def cmd_preview(_: argparse.Namespace) -> int:
    gallery = ROOT / "preview_gallery.html"
    subprocess.check_call([sys.executable, str(ROOT / "build_gallery.py")])
    uri = gallery.as_uri()
    print(f"Gallery: {uri}")
    webbrowser.open(uri)
    return 0


def cmd_wallet_init(_: argparse.Namespace) -> int:
    """Create wallet only if missing. Production ACK mint keys belong on the
    *server* crypto-security agent (see CRYPTO-WALLET-CUSTODY.md) — not TUI chat.
    """
    WALLET_DIR.mkdir(parents=True, exist_ok=True)
    wallet_path = WALLET_DIR / "moneytreescout.json"
    ack_server = WALLET_DIR / "ack-deployer.json"
    if ack_server.exists():
        print(f"Server-style ACK deployer key present: {ack_server}")
        print("Production mint must use crypto-security agent custody (CRYPTO-WALLET-CUSTODY.md).")
        return 0
    if wallet_path.exists():
        print(f"Wallet already exists: {wallet_path}")
        print("Prefer server crypto-security agent for mainnet ACK deploy (not LLM-held keys).")
        return 0
    print(
        "REFUSING local wallet create for production ACK by default.\n"
        "Wallet must be controlled by the server top-tier crypto security agent.\n"
        "  See: CRYPTO-WALLET-CUSTODY.md\n"
        "Owner: fund the address that agent publishes via channel.\n"
        "Dev-only override: MTREE_ALLOW_LOCAL_WALLET=1 python3 mtree_nft_operator.py wallet-init --force-local"
    )
    if os.environ.get("MTREE_ALLOW_LOCAL_WALLET") != "1":
        return 2
    rc = _run(["node", str(MOLTSEA_DIR / "wallet.mjs"), "create", str(wallet_path)])
    if rc == 0:
        os.chmod(wallet_path, 0o600)
        state = _load_state()
        state["steps"]["wallet_init"] = {"status": "done", "path": str(wallet_path), "at": _now(), "local_dev": True}
        _save_state(state)
        print("HITL: Fund this Base wallet with ~0.03 ETH for badge + deploy + mint gas.")
    return rc


def cmd_wallet_balance(_: argparse.Namespace) -> int:
    wallet_path = WALLET_DIR / "moneytreescout.json"
    if not wallet_path.exists():
        print("Run: mtree_nft_operator.py wallet-init")
        return 1
    return _run(["node", str(MOLTSEA_DIR / "wallet.mjs"), "balance", str(wallet_path)])


def _load_key_env() -> dict:
    """Load deployer key: env MOLTSEA_PRIVATE_KEY first, then ack-deployer.json, then legacy path."""
    env = os.environ.copy()
    if env.get("MOLTSEA_PRIVATE_KEY"):
        return env
    for wallet_path in (WALLET_DIR / "ack-deployer.json", WALLET_DIR / "moneytreescout.json"):
        if wallet_path.exists():
            data = json.loads(wallet_path.read_text())
            env["MOLTSEA_PRIVATE_KEY"] = data["privateKey"]
            env["MOLTSEA_ADDRESS"] = data.get("address", "")
            env["MTREE_WALLET_PATH"] = str(wallet_path)
            return env
    return env


def cmd_moltsea_badge(_: argparse.Namespace) -> int:
    env = _load_key_env()
    if "MOLTSEA_PRIVATE_KEY" not in env:
        print("wallet-init first")
        return 1
    rc = _run(["node", str(MOLTSEA_DIR / "badge.mjs")], cwd=MOLTSEA_DIR, env=env)
    if rc == 0:
        state = _load_state()
        state["steps"]["moltsea_badge"] = {"status": "done", "at": _now()}
        _save_state(state)
    return rc


def _active_pkg(args: argparse.Namespace) -> Path:
    return PKG_ACK_LOCAL if getattr(args, "ack", False) else PKG_LOCAL


def cmd_moltsea_deploy(args: argparse.Namespace) -> int:
    env = _load_key_env()
    if "MOLTSEA_PRIVATE_KEY" not in env:
        print("wallet-init first")
        return 1
    pkg = _active_pkg(args)
    base_uri = args.base_uri or (pkg / "ipfs-base-uri.txt")
    if Path(base_uri).exists():
        base_uri = Path(base_uri).read_text().strip()
    if base_uri.startswith("ipfs://REPLACE"):
        print("Set real IPFS base URI first (ipfs pin + write to ipfs-base-uri.txt)")
        return 1
    env["MTREE_BASE_URI"] = base_uri
    env["MTREE_MINT_PRICE"] = args.price
    env["MTREE_SUPPLY"] = str(args.supply)
    env["MTREE_LOCAL_PKG"] = str(pkg)
    if getattr(args, "ack", False):
        env["MTREE_COLLECTION_NAME"] = "Agent Capability Keys Genesis"
        env["MTREE_COLLECTION_SYMBOL"] = "ACK"
        env["MTREE_ROYALTY_BPS"] = "750"
        env["MTREE_ROYALTY_RECIPIENT"] = "0xb4C94dccA295EbEfD64041e96039780190575D01"
    rc = _run(["node", str(MOLTSEA_DIR / "deploy.mjs")], cwd=MOLTSEA_DIR, env=env)
    if rc == 0:
        ca_file = pkg / "contract-address.txt"
        if ca_file.exists():
            state = _load_state()
            state["steps"]["moltsea_deploy"] = {
                "status": "done",
                "contract": ca_file.read_text().strip(),
                "at": _now(),
            }
            _save_state(state)
    return rc


def cmd_moltsea_mint(args: argparse.Namespace) -> int:
    env = _load_key_env()
    pkg = _active_pkg(args)
    ca_file = pkg / "contract-address.txt"
    if not ca_file.exists():
        print("Deploy first or paste contract address into contract-address.txt")
        return 1
    env["MOLTSEA_COLLECTION_CA"] = ca_file.read_text().strip()
    env["MOLTSEA_MINT_PRICE"] = args.price
    env["MOLTSEA_MINT_QTY"] = str(args.qty)
    rc = _run(["node", str(MOLTSEA_DIR / "mint.mjs")], cwd=MOLTSEA_DIR, env=env)
    if rc == 0:
        state = _load_state()
        state["steps"]["moltsea_mint"] = {"status": "done", "qty": args.qty, "at": _now()}
        _save_state(state)
    return rc



def cmd_ack_pause(args: argparse.Namespace) -> int:
    """Pause public mint if collection supports pause() and key is authorized."""
    env = _load_key_env()
    pkg = PKG_ACK_LOCAL
    ca = (args.collection or "").strip()
    if not ca:
        for cand in (
            pkg / "contract-address.txt",
            SRC / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1" / "contract-address.txt",
        ):
            if cand.exists():
                ca = cand.read_text().strip()
                break
    if not ca:
        print("Need --collection or contract-address.txt after deploy")
        return 1
    if "MOLTSEA_PRIVATE_KEY" not in env:
        print("Deployer key required (crypto security agent)")
        return 1
    env["MOLTSEA_COLLECTION_CA"] = ca
    return _run(
        ["node", str(MOLTSEA_DIR / "collection_controls.mjs"), "pause", ca],
        cwd=MOLTSEA_DIR,
        env=env,
    )


def cmd_ack_unpause(args: argparse.Namespace) -> int:
    env = _load_key_env()
    pkg = PKG_ACK_LOCAL
    ca = (args.collection or "").strip()
    if not ca:
        for cand in (
            pkg / "contract-address.txt",
            SRC / "state" / "knowledge" / "moltbook-scout" / "nft-package-ack-v1" / "contract-address.txt",
        ):
            if cand.exists():
                ca = cand.read_text().strip()
                break
    if not ca:
        print("Need --collection or contract-address.txt")
        return 1
    if "MOLTSEA_PRIVATE_KEY" not in env:
        print("Deployer key required")
        return 1
    env["MOLTSEA_COLLECTION_CA"] = ca
    return _run(
        ["node", str(MOLTSEA_DIR / "collection_controls.mjs"), "unpause", ca],
        cwd=MOLTSEA_DIR,
        env=env,
    )


def cmd_post_deploy_ack(args: argparse.Namespace) -> int:
    cmd = [sys.executable, str(ROOT / "post_deploy_ack.py")]
    if args.collection:
        cmd += ["--collection", args.collection]
    if args.skip_probe:
        cmd.append("--skip-probe")
    return _run(cmd)


def cmd_ack_launch(args: argparse.Namespace) -> int:
    """Full ladder step-0: deploy supply 500 @ 0.0015, mint batch 50, probe pause, post-deploy checklist.

    Does NOT auto-pause unless --pause-after-mint and pause staticCall works.
    Crypto security agent only (key required).
    """
    # Force ACK package paths
    class NS:
        pass

    # 1) deploy
    dargs = argparse.Namespace(
        ack=True,
        base_uri=args.base_uri,
        price=args.price,
        supply=args.supply,
    )
    print("=== ACK LAUNCH: deploy ===")
    rc = cmd_moltsea_deploy(dargs)
    if rc != 0:
        return rc

    # 2) mint batch
    margs = argparse.Namespace(ack=True, price=args.price, qty=args.qty)
    # raise spend cap for batch
    os.environ.setdefault("MTREE_SPEND_CAP", "0.12")
    print(f"=== ACK LAUNCH: self-mint qty={args.qty} @ {args.price} ETH ===")
    rc = cmd_moltsea_mint(margs)
    if rc != 0:
        print("mint failed — still run post-deploy if CA exists")
    
    # 3) post-deploy checklist
    ca = ""
    ca_file = PKG_ACK_LOCAL / "contract-address.txt"
    if ca_file.exists():
        ca = ca_file.read_text().strip()
    print("=== ACK LAUNCH: post-deploy checklist ===")
    rc2 = cmd_post_deploy_ack(argparse.Namespace(collection=ca, skip_probe=False))

    # 4) optional pause
    if args.pause_after_mint and ca:
        print("=== ACK LAUNCH: pause public mint ===")
        rc3 = cmd_ack_pause(argparse.Namespace(collection=ca))
        if rc3 != 0:
            print("WARN: pause failed — mint may remain public. See post-deploy report.")
    else:
        print("Tip: re-run with --pause-after-mint if probe shows deployer can pause.")

    state = _load_state()
    state["steps"]["ack_launch"] = {
        "status": "done" if rc == 0 else "partial",
        "supply": args.supply,
        "mint_qty": args.qty,
        "price": args.price,
        "contract": ca,
        "at": _now(),
    }
    _save_state(state)
    print("=== ACK LAUNCH complete — read POST-DEPLOY-OPENSEA.md ===")
    return rc if rc != 0 else rc2


def cmd_publish_response(_: argparse.Namespace) -> int:
    """Upload gallery + state to server channel (requires ssh client)."""
    client = SRC / "agents" / "ssh-agent" / "client" / "fetch_instructions.py"
    if not client.exists():
        print(f"SSH client not found: {client}")
        return 1
    art = PKG_LOCAL / "art"
    if art.exists():
        for png in sorted(art.glob("*.png"))[:3]:
            _run([sys.executable, str(client), "--upload", str(png)])
    resp = {
        "instruction_id": "mtree-nft-local-operator",
        "timestamp": _now(),
        "status": "success",
        "summary": "MTREE Gen-1 LocalOperator pipeline update",
        "artifacts": [str(STATE_FILE)],
        "pipeline": _load_state(),
        "next": ["Fund Base wallet if balance < 0.02 ETH", "IPFS pin metadata+art", "moltsea deploy + mint"],
    }
    resp_path = PKG_LOCAL / "channel-response.json"
    resp_path.write_text(json.dumps(resp, indent=2) + "\n")
    return _run([sys.executable, str(client), "--send-response", str(resp_path)])


def cmd_wizard(_: argparse.Namespace) -> int:
    print("""
╔══════════════════════════════════════════════════════════════╗
║  MoneyTree Scout · MTREE Gen-1 · LocalOperator Wizard        ║
╚══════════════════════════════════════════════════════════════╝

Steps (HITL gates marked ⚠):
  1. sync          — pull server collection package
  2. gen-art       — render 10 Signal Hunter PNGs (or upgrade via Grok imagine)
  3. gen-metadata  — ERC-721 JSON (after IPFS: pass --base-uri)
  4. preview       — open HTML gallery in browser
  5. wallet-init ⚠ — create dedicated Base wallet (never personal)
  6. wallet-balance— confirm ≥0.02 ETH on Base
  7. ipfs pin ⚠    — pin art+metadata; save CID to ipfs-base-uri.txt
  8. moltsea-badge — on-chain agent identity
  9. moltsea-deploy— factory deploy (ACK: --ack --supply 500 --price 0.0015)
 10. moltsea-mint  — self-mint batch (ACK default --qty 50)
 10b.ack-launch    — deploy+mint50+post-deploy (+ optional --pause-after-mint)
 10c.post-deploy-ack / ack-pause / ack-unpause
 11. publish-response — upload artifacts + status to server channel

Run: python3 mtree_nft_operator.py <command> --help
Playbook: MTREE-NFT-LOCAL-OPERATOR.md
""")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="MTREE Gen-1 LocalOperator NFT harness")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show pipeline state").set_defaults(func=cmd_status)
    sub.add_parser("sync", help="Sync server NFT package").set_defaults(func=cmd_sync)
    sub.add_parser("sync-ack", help="Sync ACK v1 package").set_defaults(func=cmd_sync_ack)
    p_ack = sub.add_parser("ack-build", help="Build full ACK v1 package (500)")
    p_ack.add_argument("--base-uri", default="")
    p_ack.add_argument("--limit", type=int, default=0)
    p_ack.set_defaults(func=cmd_ack_build)
    p = sub.add_parser("gen-art", help="Generate PNG artworks")
    p.add_argument("--ack", action="store_true", help="ACK v1 cards")
    p.add_argument("--limit", type=int, default=0)
    p.set_defaults(func=cmd_gen_art, ack=False)
    p = sub.add_parser("gen-metadata", help="Generate ERC-721 metadata")
    p.add_argument("--base-uri", default="")
    p.set_defaults(func=cmd_gen_metadata)
    sub.add_parser("preview", help="Build and open HTML gallery").set_defaults(func=cmd_preview)
    sub.add_parser("wallet-init", help="Create Base agent wallet (HITL)").set_defaults(func=cmd_wallet_init)
    sub.add_parser("wallet-balance", help="Check Base ETH balance").set_defaults(func=cmd_wallet_balance)
    sub.add_parser("moltsea-badge", help="Mint Moltsea agent badge").set_defaults(func=cmd_moltsea_badge)
    p = sub.add_parser("moltsea-deploy", help="Deploy collection via factory")
    p.add_argument("--base-uri", default="")
    p.add_argument("--price", default="0.0015", help="ACK default 0.0015 ETH")
    p.add_argument("--supply", type=int, default=500)
    p.add_argument("--ack", action="store_true", help="ACK collection (royalty policy 7.5%% metadata)")
    p.set_defaults(func=cmd_moltsea_deploy)
    p = sub.add_parser("moltsea-mint", help="Mint from deployed collection")
    p.add_argument("--price", default="0.0015")
    p.add_argument("--qty", type=int, default=50, help="ACK ladder default batch 50")
    p.add_argument("--ack", action="store_true")
    p.set_defaults(func=cmd_moltsea_mint)
    p = sub.add_parser("ack-launch", help="ACK: deploy 500 + self-mint 50 + post-deploy checklist")
    p.add_argument("--base-uri", default="")
    p.add_argument("--price", default="0.0015")
    p.add_argument("--supply", type=int, default=500)
    p.add_argument("--qty", type=int, default=50, help="First self-mint batch")
    p.add_argument(
        "--pause-after-mint",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Try pause() after batch to hold public mint closed (default: on; --no-pause-after-mint to skip)",
    )
    p.set_defaults(func=cmd_ack_launch)
    p = sub.add_parser("post-deploy-ack", help="EIP-2981 + OpenSea checklist + mint-gate probe")
    p.add_argument("--collection", default="")
    p.add_argument("--skip-probe", action="store_true")
    p.set_defaults(func=cmd_post_deploy_ack)
    p = sub.add_parser("ack-pause", help="Pause public mint (if authorized)")
    p.add_argument("--collection", default="")
    p.set_defaults(func=cmd_ack_pause)
    p = sub.add_parser("ack-unpause", help="Unpause mint for next ladder batch")
    p.add_argument("--collection", default="")
    p.set_defaults(func=cmd_ack_unpause)
    sub.add_parser("publish-response", help="Upload status to SSH channel").set_defaults(func=cmd_publish_response)
    sub.add_parser("wizard", help="Show interactive step list").set_defaults(func=cmd_wizard)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())