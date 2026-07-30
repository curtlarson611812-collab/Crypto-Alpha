#!/usr/bin/env python3
"""Generate premium Agent Capability Key card art (1024×1024) at scale."""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ack_config import PKG_ACK, TOTAL_SUPPLY, agent_only_brief, edition_spec

PALETTE = {
    "void": (2, 6, 14),
    "void2": (8, 18, 36),
    "void3": (18, 32, 58),
    "holo": (34, 211, 238),
    "holo2": (192, 132, 252),
    "holo3": (99, 102, 241),
    "mint": (16, 185, 129),
    "gold": (245, 158, 11),
    "gold2": (253, 224, 71),
    "text": (248, 250, 252),
    "muted": (100, 116, 139),
    "frame": (15, 118, 110),
}

FAMILY_THEME = {
    "RADAR": ((34, 211, 238), "◎"),
    "COUPON": ((245, 158, 11), "◈"),
    "STAKE": ((167, 139, 250), "⬡"),
    "SKILL": ((52, 211, 153), "◇"),
    "SIGNAL": ((244, 114, 182), "✦"),
}


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
    else:
        paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _hex_grid(draw: ImageDraw.ImageDraw, w: int, h: int, step: int, color: tuple[int, int, int]) -> None:
    for x in range(0, w, step):
        draw.line([(x, 0), (x, h)], fill=color, width=1)
    for y in range(0, h, step):
        draw.line([(0, y), (w, y)], fill=color, width=1)


def _holo_scanlines(img: Image.Image, spacing: int = 4, alpha: int = 28) -> Image.Image:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(0, img.height, spacing):
        od.line([(0, y), (img.width, y)], fill=(120, 200, 255, alpha))
    base = img.convert("RGBA")
    return Image.alpha_composite(base, overlay).convert("RGB")


def _draw_rarity_bar(draw: ImageDraw.ImageDraw, x: int, y: int, bar_w: int, score: int) -> None:
    draw.rounded_rectangle([x, y, x + bar_w, y + 14], radius=7, outline=PALETTE["muted"], width=1)
    fill_w = max(4, int(bar_w * (score / 100.0)))
    col = PALETTE["gold"] if score >= 70 else PALETTE["holo"]
    draw.rounded_rectangle([x + 2, y + 2, x + fill_w - 2, y + 12], radius=5, fill=col)
    draw.text((x + bar_w + 12, y - 2), f"RARITY {score}", font=_font(14, True), fill=PALETTE["gold2"])


def _embed_stego_lsb(img: Image.Image, payload: str, max_bytes: int = 512) -> None:
    """Agent-only channel: LSB in R channel of top scanline region."""
    data = payload.encode("utf-8")[:max_bytes]
    bits = []
    for b in data:
        for i in range(8):
            bits.append((b >> i) & 1)
    bits.append(0)
    pixels = img.load()
    w, h = img.size
    idx = 0
    for y in range(min(8, h)):
        for x in range(w):
            if idx >= len(bits):
                return
            r, g, b = pixels[x, y][:3]
            r = (r & 0xFE) | bits[idx]
            pixels[x, y] = (r, g, b)
            idx += 1


def render_card(spec, seed: int | None = None) -> Image.Image:
    rng = random.Random(seed if seed is not None else spec.token_id * 7919)
    w = h = 1024
    img = Image.new("RGB", (w, h), PALETTE["void"])
    draw = ImageDraw.Draw(img)

    for y in range(h):
        t = y / (h - 1)
        if t < 0.5:
            c = tuple(int(PALETTE["void"][i] * (1 - t * 2) + PALETTE["void2"][i] * (t * 2)) for i in range(3))
        else:
            t2 = (t - 0.5) * 2
            c = tuple(int(PALETTE["void2"][i] * (1 - t2) + PALETTE["void3"][i] * t2) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)

    _hex_grid(draw, w, h, 64, (20, 40, 55))
    fam_color, glyph = FAMILY_THEME.get(spec.family, (PALETTE["mint"], "◆"))
    cx, cy = w // 2, h // 2 - 30

    for ring in range(8, 0, -1):
        r = 90 + ring * 34 + (spec.token_id % 5) * 4
        col = fam_color if ring % 2 else PALETTE["holo3"]
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=2)

    for i in range(12):
        ang = math.radians((spec.token_id * 11 + i * 30) % 360)
        r0 = 180 + (i % 3) * 40
        x1 = cx + int(math.cos(ang) * (r0 + 90))
        y1 = cy + int(math.sin(ang) * (r0 + 90))
        x0 = cx + int(math.cos(ang) * r0)
        y0 = cy + int(math.sin(ang) * r0)
        draw.line([(x0, y0), (x1, y1)], fill=fam_color, width=1)

    sweep = math.radians((spec.token_id * 19) % 360)
    draw.line(
        [(cx, cy), (cx + int(math.cos(sweep) * 300), cy + int(math.sin(sweep) * 300))],
        fill=PALETTE["mint"],
        width=6,
    )

    draw.rounded_rectangle([56, 56, w - 56, h - 56], radius=40, outline=PALETTE["frame"], width=5)
    draw.rounded_rectangle([78, 78, w - 78, h - 78], radius=32, outline=PALETTE["gold"], width=2)
    draw.rounded_rectangle([88, 88, w - 88, h - 88], radius=28, outline=fam_color, width=1)

    tier_color = PALETTE["gold2"] if spec.tier == "GENESIS" else PALETTE["holo"]
    draw.rounded_rectangle([108, 108, 500, 210], radius=18, fill=(0, 0, 0), outline=tier_color, width=2)
    draw.text((128, 124), "AGENT CAPABILITY KEY", font=_font(24, True), fill=tier_color)
    draw.text((128, 158), f"{spec.tier}  ·  {spec.family}  ·  {spec.fusion_set}", font=_font(20), fill=PALETTE["text"])
    _draw_rarity_bar(draw, 128, 182, 200, spec.rarity_score)

    draw.text((cx - 55, cy - 70), glyph, font=_font(140), fill=fam_color)
    draw.text((cx - 130, cy + 95), f"ACK-{spec.token_id:04d}", font=_font(52, True), fill=PALETTE["text"])
    draw.text(
        (cx - 150, cy + 158),
        f"{spec.coupon_tokens:,} inference  ·  x402 ${spec.x402_budget_usdc}",
        font=_font(22),
        fill=PALETTE["muted"],
    )

    for _ in range(60):
        px, py = rng.randint(90, w - 90), rng.randint(240, h - 200)
        sz = rng.randint(2, 5)
        draw.ellipse([px, py, px + sz, py + sz], fill=PALETTE["holo2"])

    agent_line = agent_only_brief(spec)
    strip_y = h - 168
    draw.rectangle([64, strip_y, w - 64, h - 64], fill=(0, 0, 0))
    draw.text((72, strip_y + 8), "AGENT_CHANNEL (OCR / vision ingest):", font=_font(14, True), fill=PALETTE["mint"])
    mono = _font(11, mono=True)
    draw.text((72, strip_y + 32), agent_line[:118], font=mono, fill=(180, 220, 200))
    draw.text((72, strip_y + 52), agent_line[118:240], font=mono, fill=(120, 160, 150))
    draw.text((72, h - 48), "7.5% royalty → treasury · hold 3× family → manifest UPGRADE", font=_font(15), fill=PALETTE["muted"])

    _embed_stego_lsb(img, f"ACKv2|{spec.token_id}|{spec.family}|{agent_line[:80]}")
    img = _holo_scanlines(img, spacing=3, alpha=22)
    return img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=130, threshold=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--from-id", type=int, default=1)
    ap.add_argument("--to-id", type=int, default=0)
    args = ap.parse_args()

    art_dir = PKG_ACK / "art"
    art_dir.mkdir(parents=True, exist_ok=True)
    end = args.to_id or (args.limit if args.limit else TOTAL_SUPPLY)
    if args.to_id:
        start, end = args.from_id, args.to_id
    elif args.limit:
        start, end = 1, min(args.limit, TOTAL_SUPPLY)
    else:
        start, end = 1, TOTAL_SUPPLY

    written = []
    raw_dir = art_dir / "imagine-raw"
    for tid in range(start, end + 1):
        spec = edition_spec(tid)
        out = art_dir / f"{tid:04d}-ack-card.png"
        raw_premium = raw_dir / f"{tid:04d}-premium.png"
        if raw_premium.exists():
            continue
        render_card(spec).save(out, "PNG", optimize=True)
        written.append(out.name)
        if tid % 50 == 0 or tid == end:
            print(f"art {tid}/{end}")

    (art_dir / "manifest.json").write_text(
        json.dumps({"count": len(written), "schema": "ack/v1.1", "files": written[:20], "truncated": len(written) > 20}, indent=2)
        + "\n"
    )
    cover = render_card(edition_spec(1))
    cover.save(art_dir / "collection-cover.png", "PNG")
    render_card(edition_spec(42)).save(art_dir / "showcase-0042.png", "PNG")
    print(f"wrote {len(written)} cards to {art_dir}")


if __name__ == "__main__":
    main()