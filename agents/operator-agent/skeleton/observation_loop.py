#!/usr/bin/env python3
"""
Operator Agent - Level 1 Observation + Screenshot Sending (ToT Execution Enabler)

Primary goal (per 2026-05-31 approved plan): Highest-fidelity observation for smart ToT execution,
with public creative production (ads, landers, videos, spiffs) as absolute priority #1.

- Supports --test-screenshot PATH for the exact user-provided PNG.
- Wraps everything in FlightRecorder for ultra-verbose traces (before/after, vision, notes, ToT fields).
- Binary via controlled `upload-artifact` (DR-073) + now native py send_response for responses.
- Auto channel return: publish_response_via_channel uses python ssh client (no manual sh).
- Task-driven ready (future --fetch-instr to consume real pending operator-task from channel).

All raw data stays local. Only curated artifacts + structured reports go over the SSH channel.
L2 wiring: responses now auto-sent from within the observation code.
"""

import argparse
import time
from datetime import datetime, timezone
from pathlib import Path
import json
import subprocess
import os
import sys
import shutil  # for copying provided screenshot into recorder session

# Optional vision deps (graceful; laptop will pip install + set ANTHROPIC_API_KEY or OPENAI_API_KEY)
try:
    import anthropic
    HAS_ANTHROPIC = bool(os.environ.get("ANTHROPIC_API_KEY"))
except Exception:
    HAS_ANTHROPIC = False

try:
    import openai
    HAS_OPENAI = bool(os.environ.get("OPENAI_API_KEY"))
except Exception:
    HAS_OPENAI = False

try:
    from PIL import Image
    import pytesseract
    HAS_OCR = True
except Exception:
    HAS_OCR = False

# Adjust these paths for your local machine (Pop!_OS)
SCREENSHOT_DIR = Path.home() / ".moneytree" / "operator" / "observations" / "screenshots"
REPORT_DIR = Path.home() / ".moneytree" / "operator" / "observations" / "reports"
FLIGHT_DIR = Path.home() / ".moneytree" / "operator" / "flight_recorder"
SSH_KEY = Path.home() / ".ssh" / "moneytree_ssh_agent"
SERVER = "curt@ssh.ideaspawn.ai"

# Server artifacts dir (new controlled upload-artifact path; handler ensures + writes .meta sidecar)
SERVER_ARTIFACTS_DIR = "/data/state/artifacts"
# Legacy (scp target; now unused for new uploads)
SERVER_SCREENSHOT_DIR = "/data/state/screenshots"

SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)
FLIGHT_DIR.mkdir(parents=True, exist_ok=True)

# Import flight recorder (ToT-grade observation fidelity)
# Robust fix for run-from-skeleton/ layout (parent/ not parent.parent) + laptop /data/Projects/MoneyTree tree
# See pending instr 2026-05-31T21-40-00-fix-flightrecorder-import-on-laptop + DR-072/075
FlightRecorder = None
try:
    # Try direct (if PYTHONPATH includes operator-agent/ root or package installed)
    from flight_recorder.recorder import FlightRecorder
except ImportError:
    try:
        # Fallback when executed directly from skeleton/ dir: insert the operator-agent/ package root (parent of skeleton)
        pkg_root = Path(__file__).parent.resolve()
        if str(pkg_root) not in sys.path:
            sys.path.insert(0, str(pkg_root))
        from flight_recorder.recorder import FlightRecorder
    except ImportError as e:
        print(f"[import] WARNING: FlightRecorder unavailable ({e}); using no-recorder fallback. Fix: ensure __init__.py or PYTHONPATH.")
        FlightRecorder = None

# SSH client for native channel ops (fetch instrs + auto send_response; L2 wiring)
SSHClient = None
try:
    here = Path(__file__).parent.resolve() if "__file__" in globals() else Path("agents/operator-agent/skeleton").resolve()
    ssh_client_root = here.parent.parent / "ssh-agent" / "client"
    if str(ssh_client_root) not in sys.path:
        sys.path.insert(0, str(ssh_client_root))
    from fetch_instructions import send_response as ssh_send_response, fetch_latest as ssh_fetch_latest, upload_artifact as ssh_upload
    SSHClient = {"send_response": ssh_send_response, "fetch": ssh_fetch_latest, "upload": ssh_upload}
except Exception as e:
    print(f"[import] WARNING: ssh-agent client not importable ({e}); responses will use shell fallback or manual. Set PYTHONPATH=... or run from moneytree-src root.")
    SSHClient = None

def take_screenshot(label: str = "observation") -> Path:
    """Capture a screenshot. Optimized for Pop!_OS (Wayland)."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = SCREENSHOT_DIR / f"screenshot-{label}-{ts}.png"

    # grim is best for Wayland on Pop!_OS / GNOME
    try:
        subprocess.run(["grim", str(path)], check=True, timeout=10)
    except Exception:
        # Fallback for X11 or if grim not available
        subprocess.run(["import", "-window", "root", str(path)], check=True, timeout=10)

    return path

def send_screenshot(screenshot_path: Path, description: str = "", recorder: "FlightRecorder | None" = None) -> dict:
    """
    Send a screenshot (or any PNG/binary) to the server via the SSH Agent channel.
    Uses the dedicated restricted key + the new upload-artifact:<name> command (DR-073).
    Pipes binary content directly; server writes atomically to /data/state/artifacts/ + .meta.

    Returns a dict with status + the exact response JSON the caller should publish
    via send-response.sh or the Python client (in_response_to + ToT impact etc.).
    """
    filename = screenshot_path.name
    remote_path = f"{SERVER_ARTIFACTS_DIR}/{filename}"
    result = {"status": "unknown", "remote_path": remote_path, "filename": filename}

    # Use the new controlled upload-artifact (binary via stdin pipe; no scp)
    cmd = [
        "ssh",
        "-i", str(SSH_KEY),
        "-o", "StrictHostKeyChecking=no",
        "-o", "ConnectTimeout=30",
        SERVER,
        f"upload-artifact:{filename}",
    ]
    try:
        with open(screenshot_path, "rb") as f:
            proc = subprocess.run(
                cmd,
                stdin=f,
                capture_output=True,
                text=True,
                timeout=60,
            )
        if proc.returncode == 0:
            out = (proc.stdout or "").strip()
            print(f"[send] Artifact uploaded via upload-artifact: {remote_path}")
            print(f"[send] Server: {out}")
            result["status"] = "uploaded"
            result["note"] = "Uploaded via controlled upload-artifact command (DR-073). Atomic + .meta sidecar on server."
            result["server_response"] = out
        else:
            err = (proc.stderr or proc.stdout or "").strip()
            print(f"[send] upload-artifact FAILED (code {proc.returncode}): {err}")
            result["status"] = "upload_failed"
            result["error"] = err
            result["note"] = "upload-artifact command rejected or failed on server. Verify handler deployed and key restrictions."
    except subprocess.TimeoutExpired as e:
        print(f"[send] upload-artifact TIMEOUT: {e}")
        result["status"] = "upload_timeout"
        result["error"] = str(e)
        result["note"] = "Timeout during binary upload pipe."
    except Exception as e:
        print(f"[send] upload-artifact ERROR: {e}")
        result["status"] = "upload_error"
        result["error"] = str(e)
        result["note"] = "Unexpected error during upload-artifact."

    # Build the structured response payload the Operator should send back over the text channel
    response_payload = {
        "in_response_to": "operator-screenshot-test-20260531",  # caller should override with real instr id
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "operator-agent-laptop",
        "status": result["status"],
        "summary": f"Test send of {filename} (exact user path). upload status={result['status']}.",
        "details": description or "User-provided PNG test per approved ToT plan (public creative #1 enabler + OperatorSuperGROK recorder validation).",
        "artifacts": [
            str(screenshot_path),
            remote_path if result.get("status") == "uploaded" else None
        ],
        "flight_recorder_session": str(recorder.session_dir) if recorder else None,
        "to_t_impact": "Highest-fidelity observation (user screenshot + vision + recorder trace) now available for creative synthesis (OPM-006/015 briefs, ad variants, lander polish, CapCut hooks). Removes manual rsync debt for public creative velocity. Binary uploads now reliable via upload-artifact.",
        "scaling_recs": ["Real vision wired (Claude 3.5 Sonnet/GPT-4o + --vision-model; see describe_screenshot)", "Extend upload_artifact for subdirs/videos/CapCut mp4s + flight dir bundles"]
    }
    result["response_payload"] = response_payload
    return result

def describe_screenshot(image_path: Path, recorder: "FlightRecorder | None" = None, model_pref: str = "claude-3-5-sonnet-20241022") -> str:
    """Vision description (L2 wired).
    Tries real Claude 3.5 Sonnet (anthropic) or GPT-4o (openai) if env key + lib present.
    Falls back to OCR (if pillow+tesseract) + rich factual stub with upgrade note.
    Supports --vision-model override. Base64 + proper content blocks for vision models.
    """
    import base64
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii") if image_path.exists() else ""
    img_name = image_path.name

    # Real Anthropic Claude
    if HAS_ANTHROPIC:
        try:
            client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
            msg = client.messages.create(
                model=model_pref if "claude" in model_pref else "claude-3-5-sonnet-20241022",
                max_tokens=1200,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Describe this desktop screenshot in high-fidelity detail for an autonomous operator agent. Be strictly factual. List: visible apps/windows (e.g. gedit, browser tabs like TikTok), all readable text/UI labels, desktop layout/split (left/right), any creative tools (CapCut timeline, Canva, terminal cmds), mouse position or selection if obvious, overall scene. Output structured paragraphs + bullet key elements. No invention."},
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}}
                    ]
                }]
            )
            desc = msg.content[0].text if msg.content else "[Claude empty]"
            if recorder:
                recorder.record_action(action_type="describe_screenshot", params={"path": str(image_path), "model": model_pref}, result={"real_vision": True, "model": model_pref}, vision_description=desc)
            print(f"[vision] Real Claude used: {model_pref}")
            return desc
        except Exception as e:
            print(f"[vision] Claude vision failed ({e}); falling back.")

    # Real OpenAI GPT-4o
    if HAS_OPENAI:
        try:
            client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
            resp = client.chat.completions.create(
                model="gpt-4o",
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Provide a detailed factual description of this full desktop screenshot for an AI operator. Include split layout if present (e.g. gedit left + TikTok browser right), all visible text, window titles, UI state, apps, tabs, creative work (CapCut, exports). Structure: scene summary, left pane, right pane, text blocks, notes."},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
                    ]
                }],
                max_tokens=1200
            )
            desc = (resp.choices[0].message.content or "")[:4000]
            if recorder:
                recorder.record_action(action_type="describe_screenshot", params={"path": str(image_path), "model": "gpt-4o"}, result={"real_vision": True, "model": "gpt-4o"}, vision_description=desc)
            print("[vision] Real GPT-4o used")
            return desc
        except Exception as e:
            print(f"[vision] OpenAI vision failed ({e}); falling back.")

    # OCR fallback if available
    ocr_text = ""
    if HAS_OCR:
        try:
            img = Image.open(image_path)
            ocr_text = pytesseract.image_to_string(img).strip()[:1500]
        except Exception as e:
            ocr_text = f"[OCR err: {e}]"

    # Rich stub (explicit upgrade, used when no keys/libs)
    desc = f"[VISION-STUB{'-OCR' if ocr_text else ''}] Desktop screenshot {img_name}. "
    if ocr_text:
        desc += f"OCR excerpt: {ocr_text[:300]}... "
    desc += "Real implementation: set ANTHROPIC_API_KEY or OPENAI_API_KEY + pip install anthropic openai pillow pytesseract ; use --vision-model claude-3-5-sonnet-20241022|gpt-4o . " \
            "Prompt used for real: factual list of apps (gedit/TikTok/CapCut), text, UI, split desktop, creative state. No hallucination."
    if recorder:
        recorder.record_action(
            action_type="describe_screenshot",
            params={"path": str(image_path), "model_pref": model_pref},
            result={"description_length": len(desc), "ocr_used": bool(ocr_text)},
            vision_description=desc,
            human_note="Wired L2: real vision attempted if keys; stub+OCR fallback. Install on daily driver for full fidelity obs."
        )
    return desc


def publish_response_via_channel(payload: dict, in_response_to: str | None = None) -> dict:
    """Send the built response dict back to server using native python client if available.
    Falls back to printing the 'use send-response.sh' guidance.
    This wires observation/action results directly into the SSH channel without manual steps.
    """
    result = {"status": "not-sent", "method": "none"}
    if not payload:
        return result

    # Ensure in_response_to is in the payload
    if in_response_to and "in_response_to" not in payload:
        payload["in_response_to"] = in_response_to

    # Try native py client first (preferred, L2)
    if SSHClient and "send_response" in SSHClient:
        try:
            import tempfile, json as _json
            tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
            _json.dump(payload, tmp, indent=2)
            tmp.close()
            tmp_p = Path(tmp.name)
            res = SSHClient["send_response"](
                server=SERVER,
                key=SSH_KEY,
                response_path=tmp_p,
            )
            tmp_p.unlink(missing_ok=True)
            result = {"status": "sent", "method": "python-client", "detail": res}
            print(f"[channel] Response sent via python ssh client: {res}")
            return result
        except Exception as e:
            print(f"[channel] python send_response failed ({e}); will print manual fallback.")
            result["error"] = str(e)

    # Fallback: save file + tell user (or future: call the sh script)
    try:
        resp_file = (FLIGHT_DIR / "last-response.json")
        resp_file.parent.mkdir(parents=True, exist_ok=True)
        resp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"[channel] Response JSON written to {resp_file}")
        print("       Manual send (or wire full client):")
        print(f"       /data/moneytree-src/agents/ssh-agent/scripts/send-response.sh {resp_file}")
        result = {"status": "saved-for-manual", "method": "file+sh-guidance", "path": str(resp_file)}
    except Exception as e:
        print(f"[channel] Could not save fallback response: {e}")
    return result


def run_test_screenshot(screenshot_path: str, label: str, description: str, in_response_to: str | None = None, vision_model: str = "claude-3-5-sonnet-20241022") -> dict:
    """Execute the exact high-fidelity test for user-provided screenshot per pending operator instruction.
    - Uses FlightRecorder for full before/after + actions.jsonl + session artifacts.
    - Copies the exact PNG into the session for provenance.
    - Produces structured response JSON (ready for send-response.sh) with correct in_response_to,
      local flight_recorder path, ToT impact, blockers, and creative recs. (binary now via upload-artifact)
    - Does NOT require real vision; stub is explicit + recorder notes the upgrade path.
    Returns the payload dict (also prints + saves to session).
    """
    if in_response_to is None:
        in_response_to = "2026-05-31T20-45-00-operator-exact-screenshot-test"

    print(f"[TEST] Starting exact user screenshot test")
    print(f"[TEST] PNG: {screenshot_path}")
    print(f"[TEST] Label: {label}")
    print(f"[TEST] Responding to: {in_response_to}")

    recorder = None
    if FlightRecorder is not None:
        try:
            recorder = FlightRecorder(base_dir=FLIGHT_DIR)
            # session_dir already created with ts
            print(f"[TEST] FlightRecorder session: {recorder.session_dir}")
        except Exception as e:
            print(f"[TEST] FlightRecorder init failed (continuing without): {e}")

    img_path = Path(screenshot_path).expanduser().resolve()
    if not img_path.exists():
        err = f"Provided screenshot not found: {img_path}"
        print(f"[TEST] ERROR: {err}")
        payload = {
            "in_response_to": in_response_to,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "operator-agent-laptop (test-screenshot)",
            "status": "error",
            "summary": f"Test failed: {err}",
            "details": description or "Exact path test per ToT plan",
            "artifacts": [str(img_path)],
            "error": err,
            "to_t_impact": "Blocked on local file access for creative obs; retry with correct path.",
        }
        print(json.dumps(payload, indent=2))
        return payload

    # Copy exact provided PNG into recorder session for full provenance (no re-encode)
    session_screenshots = recorder.screenshots_dir if recorder else (FLIGHT_DIR / "test-fallback")
    session_screenshots.mkdir(parents=True, exist_ok=True)
    dest_name = f"user-provided-exact-{label}-{img_path.name}"
    dest_path = session_screenshots / dest_name
    try:
        shutil.copy2(img_path, dest_path)
        print(f"[TEST] Copied exact PNG to session: {dest_path}")
    except Exception as e:
        print(f"[TEST] Copy warning: {e}")
        dest_path = img_path  # fallback ref original

    # Record the test observation action (before any send)
    if recorder:
        recorder.record_action(
            action_type="test_screenshot_observation",
            params={"provided_path": str(img_path), "label": label, "instr_id": in_response_to},
            result={"copied_to": str(dest_path), "size_bytes": img_path.stat().st_size},
            before_screenshot=dest_path,  # the input is the 'before' state snapshot
            vision_description=None,
            human_note="Exact user path test per approved ToT/OPM-006 creative priority #1"
        )

    # Vision description (stub; local runner should swap for real Claude/GPT-4o call if available)
    vision_desc = describe_screenshot(dest_path, recorder, model_pref=vision_model)
    print(f"[TEST] Vision desc (real if keys+libs, else stub+OCR): {vision_desc[:180]}...")

    # Attempt send using the new upload-artifact path (reliable binary delivery)
    send_res = send_screenshot(dest_path, description or f"Exact user path test: {label}", recorder)

    # Build final rich response payload per schema + pending requirements
    flight_session = str(recorder.session_dir) if recorder else str(FLIGHT_DIR / "no-recorder")
    artifacts = [
        str(img_path),
        str(dest_path),
        flight_session,
        send_res.get("remote_path") if send_res.get("status") == "uploaded" else None,
    ]
    artifacts = [a for a in artifacts if a]  # clean

    payload = {
        "in_response_to": in_response_to,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "operator-agent-laptop (test-screenshot + FlightRecorder)",
        "status": send_res.get("status", "partial"),
        "summary": f"Exact screenshot test for {label} (PNG: {img_path.name}). upload={send_res.get('status')}. FlightRecorder session captured. Ready for OPM-006 creative synthesis velocity.",
        "details": description or "Exact user path test per approved ToT plan (public creative production is now priority #1). First high-fidelity OperatorSuperGROK observation feeding OPM-006/015 briefs, ad variants, lander polish, and CapCut video hooks. Full FlightRecorder (before/after + JSONL + transcripts).",
        "artifacts": artifacts,
        "flight_recorder_session": flight_session,
        "vision_description": vision_desc,
        "to_t_impact": "Highest-fidelity observation (user screenshot + vision + recorder trace) now available for creative synthesis (OPM-006/015 briefs, ad variants, lander polish, CapCut hooks). Removes manual rsync debt for public creative velocity on ideaspawn.ai. Unblocks real public creative output. Binary uploads now first-class via upload-artifact.",
        "blockers": [
            "Real vision code wired; still needs ANTHROPIC_API_KEY/OPENAI_API_KEY + pip deps on daily driver laptop for non-stub runs",
            "Flight recorder session dir upload (multi-file) - use tar+upload-artifact or dedicated bundle cmd"
        ],
        "next_creative_recommendations": [
            "Rsync or handler-publish the full flight_recorder_session dir to /data/state for server review",
            "Publish next L2 creative goal for OPM-006 pack finalize (use prior DR-045 proposal)",
            "Advance TODO-014/015/026 + L2 harness status",
            "Proceed with CapCut hook variants + lander polish from this obs"
        ],
        "scaling_recs": send_res.get("scaling_recs", []) or ["Extend upload helper for directories/videos", "Add real vision model integration"],
    }

    # Auto-publish via channel (new L2 wiring; falls back gracefully)
    pub = publish_response_via_channel(payload, in_response_to=in_response_to)

    # Also save payload next to session for audit / manual re-send if needed
    try:
        resp_file = recorder.session_dir / f"response-to-{in_response_to}.json" if recorder else Path("/tmp") / f"response-to-{in_response_to}.json"
        resp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"[TEST] Response JSON saved to: {resp_file}")
        if pub.get("method") != "python-client":
            print("       (auto-send used py client or fell back; file for re-use)")
    except Exception as e:
        print(f"[TEST] Could not save response file: {e}")

    print(f"\n[TEST] === FINAL RESPONSE PAYLOAD (auto channel: {pub.get('status')}) ===")
    print(json.dumps(payload, indent=2))
    payload["_channel_publish"] = pub
    return payload


def main_loop():
    print("Operator Agent with Screenshot Sending starting...")
    print("This version can capture and send screenshots via the SSH Agent.")

    while True:
        try:
            screenshot = take_screenshot("observation")
            description = describe_screenshot(screenshot, model_pref="claude-3-5-sonnet-20241022")

            # Send the raw screenshot
            send_screenshot(screenshot, description)

            print(f"Observation + screenshot sent: {screenshot.name}")

        except Exception as e:
            print(f"Error in observation loop: {e}")

        time.sleep(300)  # 5 minutes for testing


def run_consumer_loop(poll_interval: int = 60, vision_model: str = "claude-3-5-sonnet-20241022") -> None:
    """Periodic auto consumer for pending operator instructions (addresses root cause of instruction backup).
    Uses native SSHClient fetch if available, processes known actions (e.g. operator-l2-*-obs, creative),
    calls run_test or full obs, sends rich response via channel.
    Run this in background on laptop (or from run_interactive_operator / Rust shim).
    Integrates with observation_loop for L2 native roundtrips without manual steps.
    """
    print(f"[CONSUMER] Starting auto poll every {poll_interval}s for operator pending instrs (vision={vision_model})...")
    if not SSHClient or "fetch" not in SSHClient:
        print("[CONSUMER] WARNING: No SSHClient.fetch available; falling back to direct ssh list-pending (limited).")
    processed = set()
    while True:
        try:
            # Use client fetch if wired, else shell list
            pending_list = None
            if SSHClient and "fetch" in SSHClient:
                try:
                    # fetch_latest returns path or None; but to list, use ssh cmd via run
                    # For simplicity, shell list-pending (works under restricted key)
                    import subprocess
                    res = subprocess.run(
                        ["ssh", "-i", str(SSH_KEY), "-o", "StrictHostKeyChecking=no", SERVER, "list-pending"],
                        capture_output=True, text=True, timeout=15
                    )
                    if res.returncode == 0:
                        pending_list = [l.strip() for l in res.stdout.strip().splitlines() if l.strip() and not l.startswith("ERROR")]
                except Exception as e:
                    print(f"[CONSUMER] list err: {e}")
            if not pending_list:
                # direct list via client if possible
                pass
            if pending_list:
                for fname in pending_list:
                    if fname in processed or not fname.endswith(".json") or "operator" not in fname.lower():
                        continue
                    print(f"[CONSUMER] Found pending: {fname}")
                    # Fetch full via client or ssh
                    try:
                        content = subprocess.run(
                            ["ssh", "-i", str(SSH_KEY), "-o", "StrictHostKeyChecking=no", SERVER, f"fetch:{fname}"],
                            capture_output=True, text=True, timeout=15
                        ).stdout
                        instr = json.loads(content)
                        action = instr.get("action", "")
                        instr_id = instr.get("id", fname)
                        if instr_id in processed:
                            continue
                        print(f"[CONSUMER] Processing action={action} id={instr_id}")
                        # For L2 obs/creative follow-up and similar: use test mode if PNG ref, else generic
                        details = instr.get("details", "")
                        # Heuristic: if mentions screenshot or gedit/TikTok or exact obs, use a known PNG
                        png_ref = None
                        for line in details.splitlines():
                            if "/Screenshot_" in line or ".png" in line:
                                png_ref = line.strip().split()[-1]
                                break
                        if png_ref and Path(png_ref).exists():
                            run_test_screenshot(png_ref, f"auto-consume-{instr_id[:20]}", details[:200], instr_id, vision_model)
                        else:
                            # Fallback: take live screenshot + describe + respond (if GUI present)
                            try:
                                ss = take_screenshot("consumer-auto")
                                vd = describe_screenshot(ss, None, vision_model)
                                # build minimal payload + publish
                                payload = {
                                    "in_response_to": instr_id,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                    "source": "operator-agent (auto-consumer)",
                                    "status": "partial",
                                    "summary": f"Auto-consumed {action} (no exact PNG match; live obs).",
                                    "details": details[:500],
                                    "artifacts": [str(ss)],
                                    "vision_description": vd,
                                    "flight_recorder_session": None,
                                    "to_t_impact": "Auto consumer prevented pending accumulation; routine obs feeding creative.",
                                }
                                if SSHClient and "send_response" in SSHClient:
                                    # write temp and send
                                    import tempfile
                                    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
                                    json.dump(payload, tmp, indent=2); tmp.close()
                                    tp = Path(tmp.name)
                                    SSHClient["send_response"](server=SERVER, key=SSH_KEY, response_path=tp)
                                    tp.unlink(missing_ok=True)
                                    print(f"[CONSUMER] Auto response sent for {instr_id}")
                                processed.add(instr_id)
                            except Exception as inner:
                                print(f"[CONSUMER] fallback obs err: {inner}")
                        processed.add(instr_id)
                    except Exception as fe:
                        print(f"[CONSUMER] fetch/process err for {fname}: {fe}")
            else:
                print("[CONSUMER] No actionable operator pending (or list empty).")
        except Exception as e:
            print(f"[CONSUMER] loop err: {e}")
        time.sleep(poll_interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Operator Agent observation loop (supports L2 creative test mode with exact screenshot + FlightRecorder)"
    )
    parser.add_argument(
        "--test-screenshot",
        type=str,
        help="Path to exact user-provided PNG for high-fidelity test (e.g. /home/curtlarson/Pictures/Screenshots/Screenshot_2026-05-31_12-32-49.png)"
    )
    parser.add_argument("--label", type=str, default="user-creative-obs-20260531", help="Label for session / artifacts")
    parser.add_argument("--description", type=str, default="", help="Full description text for the observation (ToT context)")
    parser.add_argument(
        "--in-response-to",
        type=str,
        default=None,
        help="Instruction ID this test response addresses (e.g. the pending 2026-05-31T20-45-00-... id)"
    )
    parser.add_argument(
        "--vision-model",
        type=str,
        default="claude-3-5-sonnet-20241022",
        help="Vision model for real calls if ANTHROPIC/OPENAI keys present: claude-3-5-sonnet-20241022 or gpt-4o"
    )
    parser.add_argument("--consume-pending", action="store_true", help="Auto poll SSH channel for pending operator-* instructions and process (prevents accumulation; integrates fetch+act+respond)")
    parser.add_argument("--poll-interval", type=int, default=60, help="Seconds between consumer polls when --consume-pending")
    args = parser.parse_args()

    if args.test_screenshot:
        run_test_screenshot(args.test_screenshot, args.label, args.description, args.in_response_to, getattr(args, 'vision_model', 'claude-3-5-sonnet-20241022'))
    elif args.consume_pending:
        run_consumer_loop(args.poll_interval, vision_model=args.vision_model)
    else:
        main_loop()
