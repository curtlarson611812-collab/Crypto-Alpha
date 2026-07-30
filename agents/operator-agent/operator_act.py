#!/usr/bin/env python3
"""
MoneyTree Operator Act / Consumer entrypoint (L2 integration).
Provides run_consumer, run_interactive_operator hooks so pending instructions
do not accumulate (root cause noted in 2026-06-02 follow-up instr + responses).

Usage:
  python operator_act.py --consume
  (or from interactive / Rust: call consume_once() or start poll thread)

Wires to observation_loop for obs/creative actions, and ssh client for fetch/respond.
Also placeholder for creative dispatch (CapCut/OPM hooks/landers).
"""

import os
import sys
import time
import argparse
from pathlib import Path

# Make sibling skeleton importable
here = Path(__file__).parent.resolve()
if str(here / "skeleton") not in sys.path:
    sys.path.insert(0, str(here / "skeleton"))

try:
    from observation_loop import run_consumer_loop, run_test_screenshot, describe_screenshot
except Exception as e:
    print(f"[act] import from skeleton failed: {e}")
    run_consumer_loop = None

DEFAULT_POLL = int(os.environ.get("MT_OPERATOR_POLL", "45"))


def consume_once(vision_model: str = "claude-3-5-sonnet-20241022") -> int:
    """Single poll + process cycle. Returns num processed."""
    if run_consumer_loop is None:
        print("[act] no consumer impl")
        return 0
    # run_consumer_loop is while; for once, we can call internal but for simplicity invoke short
    # Hack: temporarily override sleep by monkey? Instead just exec one iteration logic duplicated minimal
    print("[act] consume_once (delegating to loop for 1 cycle; use --consume-pending for continuous)")
    # For real, the loop func has the logic; to keep DRY we just note + recommend using observation_loop --consume-pending
    # Here do a direct fetch+print for demo (full in skeleton)
    try:
        import subprocess, json
        SERVER = "curt@ssh.ideaspawn.ai"
        KEY = Path.home() / ".ssh" / "moneytree_ssh_agent"
        res = subprocess.run(["ssh", "-i", str(KEY), "-o", "StrictHostKeyChecking=no", SERVER, "list-pending"],
                             capture_output=True, text=True, timeout=10)
        lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip() and "operator" in l.lower()]
        print(f"[act] pending operator-ish: {lines}")
        return len(lines)
    except Exception as e:
        print(f"[act] once err: {e}")
        return 0


def run_interactive_operator():
    """Stub for the interactive / GUI creative driver (CapCut split etc).
    In full: starts vision/proprio loop + consumer thread + action surface.
    For now: starts the consumer poll + hints at creative.
    """
    print("[interactive] Starting interactive operator (consumer + creative hooks).")
    print("  (Rust entry or full act.py would thread the poll here alongside screencast/split demo)")
    if run_consumer_loop:
        # fire the poll in bg conceptually; here blocking for demo
        print("Delegating to consumer loop (Ctrl-C to stop). Set MT_OPERATOR_POLL=30 etc.")
        run_consumer_loop(poll_interval=DEFAULT_POLL)
    else:
        print("Consumer not wired; manual fetch via python ssh client recommended.")


def dispatch_creative_opm(instr: dict) -> dict:
    """Placeholder: given obs instr (with vision of gedit+TikTok or CapCut), generate OPM pack hooks/landers/exports.
    In prod: calls into OPM creative generator, CapCut automation, then upload-artifact + channel response.
    """
    print("[creative] Dispatch OPM-006/015 from obs + prior 778867 CapCut (stub; real uses vision+templates).")
    # Would use flight obs to drive variants here.
    return {"status": "dispatched-stub", "recs": ["gen hooks for TikTok creative success", "lander variants A/B", "CapCut re-export"]}


def dispatch_mtree_nft(instr: dict) -> dict:
    """LocalOperator MTREE Gen-1 NFT pipeline — art, metadata, Moltsea, channel response."""
    harness = here / "nft-local-operator" / "mtree_nft_operator.py"
    target = (instr.get("target") or "").lower()
    details = instr.get("details") or ""
    print(f"[mtree-nft] LocalOperator dispatch target={target}")
    steps = []
    if harness.exists():
        steps.append(f"python3 {harness} status")
        if "sync" in details.lower() or "sync" in target:
            steps.append(f"python3 {harness} sync")
        if "art" in details.lower() or "imagine" in details.lower():
            steps.append(f"python3 {harness} gen-art")
            steps.append("(optional) upgrade art via Grok imagine per playbook")
        if "metadata" in details.lower() or "ipfs" in details.lower():
            steps.append(f"python3 {harness} gen-metadata")
        if "preview" in details.lower() or "gallery" in details.lower():
            steps.append(f"python3 {harness} preview")
        if "mint" in details.lower() or "moltsea" in details.lower():
            steps.append(f"python3 {harness} moltsea-badge")
            steps.append(f"python3 {harness} moltsea-deploy")
            steps.append(f"python3 {harness} moltsea-mint --qty 10")
        steps.append(f"python3 {harness} publish-response")
    else:
        steps.append("sync nft-local-operator harness from server")
    print("[mtree-nft] Run on laptop:")
    for s in steps:
        print(f"  {s}")
    return {"status": "dispatched", "agent": "mtree-nft-local-operator", "steps": steps}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Operator Act/Consumer (auto poll + creative dispatch to unblock pending instrs)")
    ap.add_argument("--consume", action="store_true", help="Run continuous consumer poll")
    ap.add_argument("--once", action="store_true", help="Single consume cycle")
    ap.add_argument("--interactive", action="store_true", help="Run interactive operator (consumer+creative)")
    ap.add_argument("--vision-model", default="claude-3-5-sonnet-20241022")
    ap.add_argument("--poll-interval", type=int, default=DEFAULT_POLL)
    args = ap.parse_args()

    if args.once:
        n = consume_once(args.vision_model)
        print(f"once: saw ~{n} pending")
    elif args.consume:
        if run_consumer_loop:
            run_consumer_loop(args.poll_interval, args.vision_model)
        else:
            print("loop not available")
    elif args.interactive:
        run_interactive_operator()
    else:
        print("Use --consume | --once | --interactive")
