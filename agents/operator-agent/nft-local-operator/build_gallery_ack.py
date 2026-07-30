#!/usr/bin/env python3
"""HTML preview gallery for ACK v1 (paginated)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from ack_config import PKG_ACK, TOTAL_SUPPLY

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "preview_gallery_ack.html"
SAMPLE = 24


def main() -> None:
    art = PKG_ACK / "art"
    meta = PKG_ACK / "metadata"
    cards = []
    for tid in list(range(1, min(SAMPLE, TOTAL_SUPPLY) + 1)):
        img = art / f"{tid:04d}-ack-card.png"
        meta_path = meta / f"{tid}.json"
        title = f"ACK #{tid}"
        desc = ""
        if meta_path.exists():
            m = json.loads(meta_path.read_text())
            title = m.get("name", title)
            desc = m.get("properties", {}).get("human_summary", "")[:120]
        src = os.path.relpath(img, OUT.parent).replace("\\", "/") if img.exists() else ""
        cards.append(
            f'<article class="card"><img src="{src}" alt="{title}"/><h3>{title}</h3><p>{desc}</p></article>'
        )

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>ACK Genesis · Agent Capability Keys</title>
<style>
body{{margin:0;font-family:system-ui;background:#040812;color:#f1f5f9;padding:2rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:1rem;max-width:1400px;margin:auto}}
.card{{background:#0f172a;border:1px solid #334155;border-radius:12px;overflow:hidden}}
.card img{{width:100%;aspect-ratio:1;object-fit:cover}}
h1{{text-align:center}}
</style></head><body>
<h1>Agent Capability Keys</h1>
<p style="text-align:center;color:#94a3b8">Preview {SAMPLE} of {TOTAL_SUPPLY} · full package on IPFS</p>
<div class="grid">{''.join(cards)}</div></body></html>"""
    OUT.write_text(html)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()