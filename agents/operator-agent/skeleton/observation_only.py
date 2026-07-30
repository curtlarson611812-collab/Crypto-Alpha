#!/usr/bin/env python3
"""
MoneyTree Operator Agent - Phase 1: Observation Only (No Actions)

This is the absolute safest starting point for the Operator Agent.

It can:
- Take screenshots of the local desktop (or specific windows)
- Send it to a strong vision model (Claude 3.5 Sonnet or GPT-4o recommended)
- Return a structured description + any text it can read (OCR)

It CANNOT:
- Move the mouse
- Click or type anything
- Interact with the system in any way

This lets us prove the observation + reporting loop safely before adding any control capabilities.

Run this when tasked by the central Organizer via the SSH instruction channel.
"""

import os
import sys
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
import json

# Optional deps (graceful degrade for laptop envs without full stack)
try:
    from mss import mss  # cross-platform screenshots
    HAS_MSS = True
except ImportError:
    HAS_MSS = False

try:
    import pytesseract
    from PIL import Image
    HAS_TESSERACT = True
except ImportError:
    HAS_TESSERACT = False

try:
    import anthropic
    HAS_ANTHROPIC = bool(os.environ.get("ANTHROPIC_API_KEY"))
except ImportError:
    HAS_ANTHROPIC = False

try:
    import openai
    HAS_OPENAI = bool(os.environ.get("OPENAI_API_KEY"))
except ImportError:
    HAS_OPENAI = False


def ensure_deps():
    """Print helpful install commands if key deps missing (for first run on laptop)."""
    missing = []
    if not HAS_MSS:
        missing.append("mss")
    if not HAS_TESSERACT:
        missing.append("pytesseract pillow")
    if not (HAS_ANTHROPIC or HAS_OPENAI):
        missing.append("anthropic or openai (for vision) + API key in env")
    if missing:
        print("Missing optional deps for full fidelity (will degrade gracefully):")
        print(f"  pip install --user {' '.join(missing)}")
        if not HAS_MSS:
            print("  # or use system scrot/gnome-screenshot + PIL fallback")
        print()


def take_screenshot(output_path: Path, mode: str = "full") -> Path:
    """Take screenshot. Prefers mss; falls back to system tools if available."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if HAS_MSS:
        with mss() as sct:
            sct.shot(output=str(output_path))
        return output_path

    # Fallbacks for systems without mss (e.g. some minimal or X11)
    if subprocess.run(["which", "scrot"], capture_output=True).returncode == 0:
        subprocess.check_call(["scrot", "-z", str(output_path)])
        return output_path
    if subprocess.run(["which", "import"], capture_output=True).returncode == 0:  # ImageMagick
        subprocess.check_call(["import", "-window", "root", str(output_path)])
        return output_path
    if subprocess.run(["which", "gnome-screenshot"], capture_output=True).returncode == 0:
        subprocess.check_call(["gnome-screenshot", "-f", str(output_path)])
        return output_path

    raise RuntimeError("No screenshot method available (install mss or scrot/imagemagick)")


def ocr_image(image_path: Path) -> str:
    """Run OCR if tesseract + pytesseract available; else empty + note."""
    if not HAS_TESSERACT:
        return ""
    try:
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img)
        return text.strip()
    except Exception as e:
        return f"[OCR error: {e}]"


def describe_with_vision(image_path: Path, model_pref: str = "claude-3-5-sonnet-20241022") -> dict:
    """
    Real vision call if API key+lib present; else structured fallback using OCR + file metadata.
    Enforces observation-only: no action suggestions in output.
    """
    img_size = image_path.stat().st_size if image_path.exists() else 0
    ocr_text = ocr_image(image_path)
    base = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_path": str(image_path),
        "image_size_bytes": img_size,
        "model_used": "fallback-ocr",
        "description": "Desktop screenshot captured (observation-only mode).",
        "visible_windows": ["(vision model not available - see notes)"],
        "any_text_read": ocr_text[:2000] if ocr_text else "(no OCR available or empty)",
        "risk_notes": "Observation only - no mouse/keyboard actions performed. Review for sensitive content before sharing.",
        "notes": "Phase 1 observation-only. Install vision deps + set ANTHROPIC_API_KEY or OPENAI_API_KEY for full LLM description."
    }

    if HAS_ANTHROPIC and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
            # Read image as base64 for API
            import base64
            b64 = base64.b64encode(image_path.read_bytes()).decode()
            msg = client.messages.create(
                model=model_pref,
                max_tokens=1024,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Describe this desktop screenshot in detail for an autonomous agent. List visible apps/windows, key UI elements, any readable text/data (do not invent), overall scene, and any potential sensitive/risky visible items. Output as structured JSON-ish text."},
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}}
                    ]
                }]
            )
            desc = msg.content[0].text if msg.content else "No response"
            base.update({
                "model_used": model_pref,
                "description": desc[:3000],
                "notes": "Real vision via Anthropic Claude (observation-only)."
            })
        except Exception as e:
            base["notes"] = f"Vision call failed: {e}. Used OCR fallback."
    elif HAS_OPENAI and os.environ.get("OPENAI_API_KEY"):
        try:
            client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
            import base64
            b64 = base64.b64encode(image_path.read_bytes()).decode()
            resp = client.chat.completions.create(
                model="gpt-4o",
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Provide a detailed structured description of this full desktop screenshot for an AI operator agent. Include apps, text, UI state, risks. Be factual."},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
                    ]
                }],
                max_tokens=1024
            )
            desc = resp.choices[0].message.content or ""
            base.update({"model_used": "gpt-4o", "description": desc[:3000], "notes": "Real vision via OpenAI GPT-4o (obs-only)."})
        except Exception as e:
            base["notes"] = f"OpenAI vision failed: {e}. OCR fallback used."

    return base


def main():
    ensure_deps()

    output_dir = Path.home() / ".moneytree" / "operator" / "screenshots"
    obs_dir = Path.home() / ".moneytree" / "operator" / "observations"
    output_dir.mkdir(parents=True, exist_ok=True)
    obs_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    screenshot_path = output_dir / f"screenshot-{ts}.png"

    print(f"[Operator L1] Taking screenshot (observation-only, NO actions) → {screenshot_path}")
    try:
        take_screenshot(screenshot_path)
    except Exception as e:
        print(f"ERROR taking screenshot: {e}")
        sys.exit(1)

    print("Analyzing with vision/OCR (real if API key present, else OCR+fallback)...")
    result = describe_with_vision(screenshot_path)

    # Always enrich with operator metadata for channel
    result["agent"] = "operator-agent-level1"
    result["mode"] = "observation_only"
    result["enforce_no_actions"] = True
    result["in_response_to"] = os.environ.get("MT_INSTRUCTION_ID", "manual-run")
    result["source"] = "local-operator-grok"
    result["status"] = "success"
    result["summary"] = f"Observation captured at {result['timestamp'][:19]}; model={result.get('model_used')}; ocr_len={len(result.get('any_text_read',''))}"

    # Save artifacts
    obs_file = obs_dir / f"observation-{ts}.json"
    obs_file.write_text(json.dumps(result, indent=2))

    print(f"\n[Operator L1] Observation saved to {obs_file}")
    print(f"Screenshot: {screenshot_path}")
    print("\n=== Structured Observation (send via send-response.sh to responses-from-local/) ===")
    print(json.dumps(result, indent=2))

    # Hint for wiring to channel (per 01-35 instr)
    print("\nTo transmit via SSH channel (after review):")
    print(f"  ./send-response.sh {obs_file}   # or cat {obs_file} | ./send-response.sh -")
    print("Then move the original instruction to archive on server side.")


if __name__ == "__main__":
    main()
