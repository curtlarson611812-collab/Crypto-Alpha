#!/usr/bin/env python3
import json, quopri, re, sys
from pathlib import Path

inbox = Path(sys.argv[1] if len(sys.argv) > 1 else "/data/state/inbox/moneytreescout")
files = sorted(inbox.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
for f in files:
    blob = f.read_text(encoding="utf-8")
    text = json.loads(blob).get("text", blob)
    text = re.sub(r"=\r?\n", "", text)
    try:
        text = quopri.decodestring(text.encode()).decode("utf-8", "ignore")
    except Exception:
        pass
    for pat in [
        r"https://u59724470\.ct\.sendgrid\.net/ls/click\?upn=[^\s\"']+",
        r"https://www\.moltbook\.com/[^\s\"']+",
    ]:
        m = re.search(pat, text)
        if m:
            print(m.group(0).rstrip(".,)"))
            raise SystemExit(0)
print("", end="")
raise SystemExit(1)