#!/usr/bin/env python3
"""Blend unique imagine art with ACK serial frame + agent strip (keeps each NFT distinct)."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ack_config import PKG_ACK, agent_only_brief, edition_spec

ROOT = Path(__file__).resolve().parent


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    else:
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if Path(p).exists():
        return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def composite(token_id: int, raw_path: Path, out_path: Path) -> None:
    spec = edition_spec(token_id)
    base = Image.open(raw_path).convert("RGB")
    base = base.resize((1024, 1024), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(base)

    w, h = base.size
    draw.rounded_rectangle([32, 32, w - 32, h - 32], radius=28, outline=(15, 118, 110), width=4)
    draw.rounded_rectangle([44, 44, w - 44, h - 44], radius=22, outline=(245, 158, 11), width=2)

    badge_h = 88
    draw.rectangle([48, 48, 520, 48 + badge_h], fill=(0, 0, 0))
    draw.text((64, 58), f"ACK-{token_id:04d}", font=_font(36, True), fill=(253, 224, 71))
    draw.text((64, 100), f"{spec.tier} · {spec.family} · R{spec.rarity_score}", font=_font(20), fill=(248, 250, 252))

    agent_line = agent_only_brief(spec)
    strip_y = h - 120
    draw.rectangle([0, strip_y, w, h], fill=(0, 0, 0))
    draw.text((16, strip_y + 8), "AGENT_CHANNEL:", font=_font(12, True), fill=(52, 211, 153))
    mono = _font(10, mono=True)
    draw.text((16, strip_y + 28), agent_line[:140], font=mono, fill=(180, 220, 200))
    draw.text((16, h - 28), "IMAGINE_PREMIUM · unique AI motif · 7.5% royalty", font=_font(14), fill=(148, 163, 184))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    base.save(out_path, "PNG", optimize=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token-id", type=int, required=True)
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    out = args.out or (PKG_ACK / "art" / f"{args.token_id:04d}-ack-card.png")
    composite(args.token_id, args.raw, out)
    print(f"composited -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())