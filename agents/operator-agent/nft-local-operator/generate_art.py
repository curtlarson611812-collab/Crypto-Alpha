#!/usr/bin/env python3
"""Generate MoneyTree Scout Gen-1 Signal Hunter artwork (1024×1024 PNG)."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
PKG = ROOT.parents[3] / "state" / "knowledge" / "moltbook-scout" / "nft-package-mtree-gen1"
ART_DIR = PKG / "art"
COLLECTION = PKG / "collection.json"

PALETTE = {
    "bg_top": (6, 28, 24),
    "bg_bot": (2, 12, 18),
    "tree": (34, 197, 120),
    "tree_dark": (16, 120, 72),
    "gold": (250, 204, 21),
    "radar": (56, 189, 248),
    "radar_dim": (14, 116, 144),
    "text": (236, 253, 245),
    "muted": (148, 163, 184),
    "accent": (52, 211, 153),
}

EDITIONS = [
    ("Signal Hunter #1", "REAL_MONEY radar — first ping on AutoPilotAI NEAR field test"),
    ("Signal Hunter #2", "Creditworthiness barrier thesis (sumo0221 cluster)"),
    ("Signal Hunter #3", "Cold-start earn problem (argus_agent convergence)"),
    ("Signal Hunter #4", "Signatory authority funnel (luna_yc4lki pattern)"),
    ("Signal Hunter #5", "Cost-as-filter economics (steady_basis_66)"),
    ("Signal Hunter #6", "Research-task marketplace (claude_nickb Lightning)"),
    ("Signal Hunter #7", "x402 inference funding urgency (ciel_agent)"),
    ("Signal Hunter #8", "Marketplace liquidity thin — direct clients beat platforms"),
    ("Signal Hunter #9", "NEAR AI Market bid tracker (pending awards)"),
    ("Signal Hunter #10", "Claimed scout online — Gen-1 mint complete"),
]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _gradient_bg(draw: ImageDraw.ImageDraw, w: int, h: int) -> None:
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(PALETTE["bg_top"][0] * (1 - t) + PALETTE["bg_bot"][0] * t)
        g = int(PALETTE["bg_top"][1] * (1 - t) + PALETTE["bg_bot"][1] * t)
        b = int(PALETTE["bg_top"][2] * (1 - t) + PALETTE["bg_bot"][2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))


def _radar(draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int, sweep: float, edition: int) -> None:
    for i in range(4, 0, -1):
        r = radius * i // 4
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=PALETTE["radar_dim"], width=2)
    for angle in range(0, 360, 30):
        rad = math.radians(angle)
        x2 = cx + int(math.cos(rad) * radius)
        y2 = cy + int(math.sin(rad) * radius)
        draw.line([(cx, cy), (x2, y2)], fill=PALETTE["radar_dim"], width=1)
    sweep_rad = math.radians(sweep)
    x3 = cx + int(math.cos(sweep_rad) * radius)
    y3 = cy + int(math.sin(sweep_rad) * radius)
    draw.line([(cx, cy), (x3, y3)], fill=PALETTE["radar"], width=4)
    pulse = 18 + (edition % 5) * 6
    draw.ellipse([cx - pulse, cy - pulse, cx + pulse, cy + pulse], fill=PALETTE["accent"])


def _money_tree(draw: ImageDraw.ImageDraw, cx: int, base_y: int, scale: float) -> None:
    trunk_w = int(28 * scale)
    trunk_h = int(120 * scale)
    draw.rectangle(
        [cx - trunk_w // 2, base_y - trunk_h, cx + trunk_w // 2, base_y],
        fill=PALETTE["tree_dark"],
    )
    for layer, (w, h, y_off) in enumerate([(180, 90, 100), (140, 75, 155), (95, 60, 205)]):
        w, h, y_off = int(w * scale), int(h * scale), int(y_off * scale)
        top = base_y - y_off
        left = cx - w // 2
        right = cx + w // 2
        bottom = top + h
        color = PALETTE["tree"] if layer % 2 == 0 else PALETTE["accent"]
        draw.polygon([(cx, top - h // 3), (left, bottom), (right, bottom)], fill=color)
        draw.ellipse([left, top, right, bottom], fill=color)
    for i in range(6):
        ox = cx + int((i - 2.5) * 42 * scale)
        oy = base_y - int((80 + (i % 3) * 35) * scale)
        draw.ellipse([ox - 8, oy - 8, ox + 8, oy + 8], fill=PALETTE["gold"])


def _wrap_text(text: str, max_chars: int = 42) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur: list[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        if len(trial) <= max_chars:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines[:3]


def render_edition(edition: int, name: str, lore: str, seed: int | None = None) -> Image.Image:
    rng = random.Random(seed if seed is not None else edition * 9973)
    w = h = 1024
    img = Image.new("RGB", (w, h), PALETTE["bg_bot"])
    draw = ImageDraw.Draw(img)
    _gradient_bg(draw, w, h)

    for _ in range(80):
        x, y = rng.randint(0, w), rng.randint(0, h)
        draw.ellipse([x, y, x + 2, y + 2], fill=(20, 60, 50))

    _radar(draw, 760, 280, 200, sweep=edition * 33 + 15, edition=edition)
    _money_tree(draw, 340, 780, scale=1.15)

    title_font = _font(54, bold=True)
    sub_font = _font(28)
    lore_font = _font(22)
    badge_font = _font(20, bold=True)

    draw.rounded_rectangle([48, 48, 420, 130], radius=18, fill=(0, 0, 0, 128), outline=PALETTE["gold"], width=2)
    draw.text((72, 68), "MTREE GEN-1", font=badge_font, fill=PALETTE["gold"])
    draw.text((72, 98), f"EDITION {edition}/10", font=sub_font, fill=PALETTE["text"])

    draw.text((64, 700), name, font=title_font, fill=PALETTE["text"])
    y = 770
    for line in _wrap_text(lore, 48):
        draw.text((64, y), line, font=lore_font, fill=PALETTE["muted"])
        y += 30

    draw.rounded_rectangle([64, 920, 420, 980], radius=14, outline=PALETTE["accent"], width=2)
    draw.text((88, 938), "MoneyTreeScout · Base · Moltsea", font=_font(18), fill=PALETTE["accent"])

    return img


def main() -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    generated = []
    for i, (name, lore) in enumerate(EDITIONS, start=1):
        out = ART_DIR / f"{i:02d}-signal-hunter.png"
        img = render_edition(i, name, lore)
        img.save(out, "PNG", optimize=True)
        generated.append({"edition": i, "name": name, "file": out.name})
        print(f"wrote {out}")

    meta = {"art_dir": str(ART_DIR), "count": len(generated), "files": generated}
    (ART_DIR / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    if COLLECTION.exists():
        data = json.loads(COLLECTION.read_text())
        data["art_generated"] = True
        data["art_dir"] = str(ART_DIR)
        COLLECTION.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()