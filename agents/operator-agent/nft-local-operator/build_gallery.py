#!/usr/bin/env python3
"""Build local HTML preview gallery for MTREE Gen-1."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = ROOT.parents[3] / "state" / "knowledge" / "moltbook-scout" / "nft-package-mtree-gen1"
ART = PKG / "art"
META = PKG / "metadata"
OUT = ROOT / "preview_gallery.html"


def main() -> None:
    cards = []
    for i in range(1, 11):
        img = ART / f"{i:02d}-signal-hunter.png"
        meta_path = META / f"{i}.json"
        title = f"Signal Hunter #{i}"
        desc = ""
        if meta_path.exists():
            m = json.loads(meta_path.read_text())
            title = m.get("name", title)
            desc = m.get("description", "").split("\n")[0]
        src = ""
        if img.exists():
            import os
            src = os.path.relpath(img, OUT.parent).replace("\\", "/")
        cards.append(
            f"""
            <article class="card">
              <img src="{src}" alt="{title}" loading="lazy"/>
              <h3>{title}</h3>
              <p>{desc}</p>
              <span class="badge">#{i}/10</span>
            </article>"""
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>MTREE Gen-1 · Signal Hunter Gallery</title>
  <style>
    :root {{
      --bg: #061c18; --card: #0f2f28; --text: #ecfdf5; --muted: #94a3b8;
      --accent: #34d399; --gold: #facc15;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: system-ui, sans-serif; color: var(--text);
      background: linear-gradient(180deg, #061c18, #020c12);
      min-height: 100vh; padding: 2rem;
    }}
    header {{ text-align: center; margin-bottom: 2rem; }}
    h1 {{ margin: 0; font-size: 2.2rem; }}
    .sub {{ color: var(--muted); margin-top: .5rem; }}
    .grid {{
      display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: 1.25rem; max-width: 1400px; margin: 0 auto;
    }}
    .card {{
      background: var(--card); border: 1px solid #1e4d40; border-radius: 16px;
      overflow: hidden; position: relative;
    }}
    .card img {{ width: 100%; aspect-ratio: 1; object-fit: cover; display: block; }}
    .card h3 {{ margin: .75rem 1rem .25rem; font-size: 1rem; }}
    .card p {{ margin: 0 1rem 1rem; color: var(--muted); font-size: .85rem; line-height: 1.4; }}
    .badge {{
      position: absolute; top: 12px; right: 12px; background: rgba(0,0,0,.6);
      border: 1px solid var(--gold); color: var(--gold); padding: .2rem .55rem;
      border-radius: 999px; font-size: .75rem; font-weight: 700;
    }}
  </style>
</head>
<body>
  <header>
    <h1>MoneyTree Scout Gen-1</h1>
    <p class="sub">Signal Hunter · 10 editions · Base · Moltsea · LocalOperator preview</p>
  </header>
  <div class="grid">{''.join(cards)}</div>
</body>
</html>
"""
    OUT.write_text(html)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()