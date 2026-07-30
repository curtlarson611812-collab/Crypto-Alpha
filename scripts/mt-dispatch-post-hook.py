#!/usr/bin/env python3
"""mt-dispatch post-hook — authoritative last_runs stamps (DR-071, IDEA-058, ISSUE-049).

Stamps on successful (exit 0) dispatch for:
  - run-agent <agent>
  - tactical-heartbeat  (also last_tactical_heartbeat; IDEA-058)
  - watchdog            (IDEA-054 early-exit path — was missing pre-2026-07-20)
  - run-due             (IDEA-060 fast-path + full path — was missing pre-2026-07-20)

Hardening (phase1-dispatch-health-001):
  - flock + reload-under-lock before write (closes TOCTOU clobber)
  - coerce agents list → dict (live last_runs often has agents: [])
  - never drop unknown sibling keys
"""
from __future__ import annotations

import datetime
import fcntl
import json
import os
import sys
from pathlib import Path


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _load_last_runs(path: Path) -> dict:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"schema_version": "1.4"}


def _ensure_agents_dict(data: dict) -> dict:
    """Return a mutable agents dict; coerce list/None/other → fresh dict."""
    agents = data.get("agents")
    if isinstance(agents, dict):
        return agents
    agents = {}
    data["agents"] = agents
    return agents


def _stamp(data: dict, key: str, now_iso: str) -> None:
    """Write top-level + agents[key] ISO stamp."""
    data[key] = now_iso
    agents = _ensure_agents_dict(data)
    agents[key] = now_iso


def _save_last_runs(path: Path, mutator) -> dict:
    """Lock, reload, apply mutator(data), write. Returns final data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.parent / ".last_runs.json.lock"
    with open(lock_path, "w", encoding="utf-8") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            data = _load_last_runs(path)
            mutator(data)
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            return data
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: mt-dispatch-post-hook.py <state_dir> <mode> [agent]", file=sys.stderr)
        return 2

    state_dir = Path(sys.argv[1])
    mode = sys.argv[2]
    agent = sys.argv[3] if len(sys.argv) > 3 else ""
    exit_code = int(os.environ.get("MT_DISPATCH_EXIT_CODE", "0"))

    lr = state_dir / "last_runs.json"
    now_iso = _now_iso()

    # OPT-162: failure receipts + success clears DFR counters (IDEA-162 / BUG-073).
    if mode == "run-agent" and agent:
        if exit_code != 0:
            try:
                sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
                from organizer.context import write_dispatch_failure_receipt_v1

                log_path = os.environ.get("MT_DISPATCH_LOG_PATH")
                path = write_dispatch_failure_receipt_v1(
                    agent,
                    exit_code,
                    mode=mode,
                    log_path=log_path,
                )
                print(f"[mt-dispatch post-hook OPT-162] DFR written {path}")
            except Exception as e:
                print(f"[mt-dispatch post-hook OPT-162] DFR error: {e}", file=sys.stderr)
            return 0

    if exit_code != 0:
        return 0

    if mode == "run-agent" and agent:
        def _mut(data: dict) -> None:
            _stamp(data, agent, now_iso)

        _save_last_runs(lr, _mut)
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            from organizer.context import clear_dispatch_failure_on_success

            clear_dispatch_failure_on_success(agent)
        except Exception:
            pass
        print(f"[mt-dispatch post-hook] last_runs recorded {agent} @ {now_iso}")
        return 0

    if mode == "tactical-heartbeat":
        def _mut(data: dict) -> None:
            data["last_tactical_heartbeat"] = now_iso
            _stamp(data, "tactical-heartbeat", now_iso)

        _save_last_runs(lr, _mut)
        print(f"[mt-dispatch post-hook IDEA-058] last_tactical_heartbeat @ {now_iso}")
        return 0

    if mode == "watchdog":
        def _mut(data: dict) -> None:
            _stamp(data, "watchdog", now_iso)

        _save_last_runs(lr, _mut)
        print(f"[mt-dispatch post-hook IDEA-054] last_runs recorded watchdog @ {now_iso}")
        return 0

    if mode == "run-due":
        def _mut(data: dict) -> None:
            _stamp(data, "run-due", now_iso)
            # alias used by some consumers
            data["run_due"] = now_iso

        _save_last_runs(lr, _mut)
        print(f"[mt-dispatch post-hook IDEA-060] last_runs recorded run-due @ {now_iso}")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
