#!/usr/bin/env python3
"""
MoneyTree SSH Agent - Local Fetch Client (Python version)
More robust than the shell script. Can be called by Local Grok or Operator Agent.
Supports: fetch+validate+ack, binary upload-artifact, send-response (stdin-pipe, schema pre-validate).

Usage:
    python fetch_instructions.py [--ack] [--server user@host]
    python fetch_instructions.py --upload /path/to/screenshot.png [--name optional-remote.png]
    python fetch_instructions.py --send-response /path/to/response.json [--name custom.json]
    cat resp.json | python fetch_instructions.py --send-response -
"""

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DEFAULT_SERVER = "curt@ssh.ideaspawn.ai"
DEFAULT_KEY = Path.home() / ".ssh" / "moneytree_ssh_agent"
REMOTE_HANDLER = "/home/curt/moneytree-agents/ssh-agent/server-instruction-handler.sh"

INCOMING_DIR = Path.home() / ".moneytree" / "instructions" / "incoming"
INCOMING_DIR.mkdir(parents=True, exist_ok=True)

# Minimal Instruction Schema v0.1 required fields (from /data/moneytree-src/agents/reviews/INSTRUCTION_SCHEMA.md)
INSTRUCTION_REQUIRED_FIELDS = ["id", "timestamp", "source", "priority", "action", "target", "details"]
ALLOWED_PRIORITIES = {"low", "medium", "high", "critical"}


def validate_instruction(data: dict) -> tuple[bool, str]:
    """Validate fetched instruction against minimal schema v0.1."""
    if not isinstance(data, dict):
        return False, "Not a JSON object"
    missing = [f for f in INSTRUCTION_REQUIRED_FIELDS if f not in data or not data[f]]
    if missing:
        return False, f"Missing required fields: {missing}"
    if data.get("priority") not in ALLOWED_PRIORITIES:
        return False, f"Invalid priority: {data.get('priority')}"
    # Basic timestamp parse check
    try:
        # Accept common ISO forms
        ts = data["timestamp"].replace("Z", "+00:00")
        datetime.fromisoformat(ts)
    except Exception:
        return False, f"Invalid timestamp format: {data.get('timestamp')}"
    return True, "valid"


def run_with_retry(cmd: list, max_attempts: int = 4, base_delay: float = 1.0) -> subprocess.CompletedProcess:
    """Run subprocess with exponential backoff retry for transient SSH/net issues."""
    last_err = None
    for attempt in range(1, max_attempts + 1):
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            return result
        last_err = result
        if attempt < max_attempts:
            delay = base_delay * (2 ** (attempt - 1))
            print(f"  SSH attempt {attempt} failed (code {result.returncode}), retrying in {delay:.1f}s...")
            time.sleep(delay)
    return last_err


def run_ssh_command(server: str, key: Path, subcommand: str) -> str:
    cmd = [
        "ssh",
        "-i", str(key),
        "-o", "StrictHostKeyChecking=no",
        "-o", "ConnectTimeout=10",
        server,
        subcommand
    ]
    result = run_with_retry(cmd)
    if result.returncode != 0:
        print(f"SSH error after retries: {result.stderr.strip() or result.stdout.strip()}", file=sys.stderr)
        # Do not hard exit here; let caller handle (enables partial progress)
        raise RuntimeError(f"SSH failed: {result.stderr.strip()}")
    return result.stdout.strip()


def fetch_latest(server: str, key: Path, auto_ack: bool = False):
    print(f"Fetching pending instructions from {server}...")

    try:
        pending = run_ssh_command(server, key, "list-pending")
    except RuntimeError as e:
        print(f"Failed to list pending after retries: {e}")
        return None

    if not pending or "No pending" in pending:
        print("No pending instructions.")
        return None

    print("Pending:")
    print(pending)

    lines = [l.strip() for l in pending.strip().split("\n") if l.strip() and not l.startswith("ERROR")]
    if not lines:
        print("No valid pending entries.")
        return None

    latest = lines[-1]
    print(f"\nFetching latest: {latest}")

    try:
        content = run_ssh_command(server, key, f"fetch:{latest}")
    except RuntimeError as e:
        print(f"Failed to fetch after retries: {e}")
        return None

    # Schema validation on receipt (L2 hardening per pending 01-36 / LEVEL-1-REVIEW)
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as e:
        print(f"ERROR: Fetched content is not valid JSON: {e}")
        # Still save raw for inspection but do not process
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_name = latest.replace(".json", f"-{timestamp}-INVALID-JSON.json")
        out_path = INCOMING_DIR / safe_name
        with open(out_path, "w") as f:
            f.write(content)
        print(f"Saved raw invalid to: {out_path}")
        return None

    ok, reason = validate_instruction(parsed)
    if not ok:
        print(f"ERROR: Instruction failed schema validation: {reason}")
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_name = latest.replace(".json", f"-{timestamp}-INVALID-SCHEMA.json")
        out_path = INCOMING_DIR / safe_name
        with open(out_path, "w") as f:
            json.dump(parsed, f, indent=2)
        print(f"Saved invalid to: {out_path} (quarantine recommended on server too)")
        return None

    # Add local receipt provenance (L2)
    parsed["received_at"] = datetime.now(timezone.utc).isoformat()
    parsed["source_host"] = "local"  # Will be overridden by real hostname if wanted
    try:
        import socket
        parsed["source_host"] = socket.gethostname()
    except Exception:
        pass

    # Save with timestamp + validated
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_name = latest.replace(".json", f"-{timestamp}.json")
    out_path = INCOMING_DIR / safe_name

    with open(out_path, "w") as f:
        json.dump(parsed, f, indent=2)

    print(f"\nSaved (validated + provenance stamped) to: {out_path}")
    print("\n--- Content ---")
    print(json.dumps(parsed, indent=2))

    if auto_ack:
        try:
            print("\nAuto-acking...")
            ack_output = run_ssh_command(server, key, f"ack:{latest}")
            print(ack_output)
        except RuntimeError as e:
            print(f"Auto-ack failed (non-fatal): {e}")
    else:
        print(f"\nTo acknowledge this instruction, run:")
        print(f"  ssh -i {key} {server} ack:{latest}")

    return out_path


def upload_artifact(
    server: str,
    key: Path,
    local_path: Path,
    remote_name: Optional[str] = None,
    timeout: int = 60,
) -> dict:
    """
    Upload a binary artifact (screenshot, export, video, etc.) using the new
    controlled upload-artifact:<name> command over the restricted SSH key.
    Pipes file content via stdin; server handler does atomic write + .meta sidecar
    to /data/state/artifacts/.

    Returns dict with status, remote_path, size, message, etc.
    Raises on hard failure after retries.
    """
    if remote_name is None:
        remote_name = local_path.name

    # Basic client-side validation (mirror handler)
    if not local_path.exists():
        raise FileNotFoundError(f"Local artifact not found: {local_path}")
    size = local_path.stat().st_size
    max_size = 100 * 1024 * 1024
    if size > max_size:
        raise ValueError(f"File too large: {size} bytes (limit 100MB)")

    # Sanitize remote_name (same rules as handler)
    if not re.match(r"^[a-zA-Z0-9._-]+$", remote_name):
        # Fallback to safe name
        remote_name = re.sub(r"[^a-zA-Z0-9._-]", "_", remote_name) or "artifact.bin"

    cmd = [
        "ssh",
        "-i",
        str(key),
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "ConnectTimeout=30",
        server,
        f"upload-artifact:{remote_name}",
    ]

    last_err = None
    for attempt in range(1, 4):
        try:
            with open(local_path, "rb") as f:
                result = subprocess.run(
                    cmd,
                    stdin=f,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
            if result.returncode == 0:
                out = (result.stdout or "").strip()
                err = (result.stderr or "").strip()
                remote_path = f"/data/state/artifacts/{remote_name}"
                return {
                    "status": "uploaded",
                    "remote_path": remote_path,
                    "remote_name": remote_name,
                    "size_bytes": size,
                    "message": out or "ARTIFACT-RECEIVED",
                    "stderr": err,
                    "attempts": attempt,
                }
            last_err = RuntimeError(
                f"upload failed (code {result.returncode}): {result.stderr.strip() or result.stdout.strip()}"
            )
        except subprocess.TimeoutExpired as e:
            last_err = e
        except Exception as e:
            last_err = e
        if attempt < 3:
            delay = 2 ** (attempt - 1)
            print(f"  Upload attempt {attempt} failed, retrying in {delay}s...")
            time.sleep(delay)

    raise RuntimeError(f"Upload artifact failed after retries: {last_err}") from last_err


def send_response(
    server: str,
    key: Path,
    response_path: Optional[Path] = None,
    response_obj: Optional[dict] = None,
    filename: Optional[str] = None,
    timeout: int = 30,
) -> dict:
    """
    Send a structured response (per RESPONSE_SCHEMA v0.1) back over the channel.
    Preferred for Operator / local agents: no manual send-response.sh.

    Supports:
    - response_path: local JSON file (will be validated + sent)
    - response_obj: dict (will be written to temp + sent)
    Uses direct `publish-response:<name>` + stdin pipe (handler cats it; does server-side schema + provenance stamp).
    No scp needed for text responses. Retries + local pre-validate.

    Returns status dict. Raises on hard failure.
    """
    if not response_path and not response_obj:
        raise ValueError("provide response_path or response_obj")

    if response_obj and not isinstance(response_obj, dict):
        raise ValueError("response_obj must be dict")

    # Prepare local content
    tmp_path = None
    if response_path:
        src = Path(response_path).expanduser().resolve()
        if not src.exists():
            raise FileNotFoundError(f"Response file not found: {src}")
        content_path = src
        if filename is None:
            filename = src.name
    else:
        # dump obj to temp
        import tempfile
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(response_obj, tmp, indent=2)
        tmp.close()
        content_path = Path(tmp.name)
        tmp_path = content_path
        if filename is None:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            filename = f"response-{ts}.json"

    # Sanitize filename (mirror handler)
    if not re.match(r"^[a-zA-Z0-9._-]+$", filename):
        filename = re.sub(r"[^a-zA-Z0-9._-]", "_", filename) or "response.json"

    # Local pre-validate (same required as server)
    try:
        data = json.loads(content_path.read_text(encoding="utf-8"))
    except Exception as e:
        if tmp_path: tmp_path.unlink(missing_ok=True)
        raise ValueError(f"Response not valid JSON: {e}")

    req = ["in_response_to", "timestamp", "source", "status", "summary"]
    missing = [k for k in req if k not in data or not data.get(k)]
    if missing:
        if tmp_path: tmp_path.unlink(missing_ok=True)
        raise ValueError(f"Response missing required schema fields: {missing} (see INSTRUCTION_SCHEMA.md)")

    # Build ssh command for publish-response (handler reads stdin)
    cmd = [
        "ssh",
        "-i", str(key),
        "-o", "StrictHostKeyChecking=no",
        "-o", "ConnectTimeout=15",
        server,
        f"publish-response:{filename}",
    ]

    last_err = None
    for attempt in range(1, 4):
        try:
            with open(content_path, "rb") as f:  # binary ok for json text
                result = subprocess.run(
                    cmd,
                    stdin=f,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
            if result.returncode == 0:
                out = (result.stdout or "").strip()
                if tmp_path: tmp_path.unlink(missing_ok=True)
                return {
                    "status": "sent",
                    "filename": filename,
                    "server_msg": out or "RESPONSE-RECEIVED",
                    "attempts": attempt,
                }
            last_err = RuntimeError(f"publish-response failed (code {result.returncode}): {(result.stderr or result.stdout or '').strip()}")
        except subprocess.TimeoutExpired as e:
            last_err = e
        except Exception as e:
            last_err = e
        if attempt < 3:
            delay = 2 ** (attempt - 1)
            print(f"  send-response attempt {attempt} failed, retrying in {delay}s...")
            time.sleep(delay)

    if tmp_path: tmp_path.unlink(missing_ok=True)
    raise RuntimeError(f"send_response failed after retries: {last_err}") from last_err


def main():
    parser = argparse.ArgumentParser(description="MoneyTree SSH Agent local fetch client (hardened L2: retry + schema validation + artifact upload)")
    parser.add_argument("--server", default=DEFAULT_SERVER)
    parser.add_argument("--key", default=str(DEFAULT_KEY))
    parser.add_argument("--ack", action="store_true", help="Auto-ack after successful validated fetch")
    parser.add_argument("--validate-only", action="store_true", help="Only validate schema on a local JSON file (debug)")
    parser.add_argument("--file", help="Path to local JSON for --validate-only")
    parser.add_argument("--upload", help="Path to local binary file to upload via upload-artifact (new binary support)")
    parser.add_argument("--name", help="Optional remote filename for --upload (default: basename)")
    parser.add_argument("--send-response", help="Path to local response.json (or - for stdin) to publish back via channel (L2 native; no sh needed)")
    args = parser.parse_args()

    if args.validate_only:
        if not args.file:
            print("--file required with --validate-only")
            sys.exit(2)
        with open(args.file) as f:
            data = json.load(f)
        ok, reason = validate_instruction(data)
        print("VALID" if ok else f"INVALID: {reason}")
        sys.exit(0 if ok else 1)

    key_path = Path(args.key)
    if not key_path.exists():
        print(f"Error: SSH key not found at {key_path}")
        sys.exit(1)

    if args.upload:
        local_p = Path(args.upload).expanduser().resolve()
        remote_n = args.name or local_p.name
        print(f"Uploading artifact {local_p} as {remote_n} ...")
        try:
            res = upload_artifact(args.server, key_path, local_p, remote_n)
            print(f"UPLOAD SUCCESS: {res['status']} -> {res['remote_path']} ({res['size_bytes']} bytes)")
            print(f"  Server msg: {res.get('message')}")
            sys.exit(0)
        except Exception as e:
            print(f"UPLOAD FAILED: {e}", file=sys.stderr)
            sys.exit(1)

    if args.send_response:
        if args.send_response == "-":
            # Read stdin to temp for validation/send
            import tempfile, sys as _sys
            tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
            tmp.write(_sys.stdin.read())
            tmp.close()
            resp_p = Path(tmp.name)
            cleanup = True
        else:
            resp_p = Path(args.send_response).expanduser().resolve()
            cleanup = False
        print(f"Sending response {resp_p} ...")
        try:
            res = send_response(args.server, key_path, response_path=resp_p, filename=args.name)
            print(f"SEND-RESPONSE SUCCESS: {res}")
            if cleanup: resp_p.unlink(missing_ok=True)
            sys.exit(0)
        except Exception as e:
            print(f"SEND-RESPONSE FAILED: {e}", file=sys.stderr)
            if cleanup: resp_p.unlink(missing_ok=True)
            sys.exit(1)

    result = fetch_latest(args.server, key_path, auto_ack=args.ack)
    if result is None:
        # Exit non-zero only on hard failure to fetch when pending existed; soft no-pending is 0
        sys.exit(0)


if __name__ == "__main__":
    main()
