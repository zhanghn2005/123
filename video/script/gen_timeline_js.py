#!/usr/bin/env python3
"""Embeds script/timeline.json into web/timeline.js as a global, so the
Playwright-driven renderer can load the page over http:// (avoids file://
fetch/CORS issues) with the timeline already available synchronously."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMELINE_PATH = os.path.join(ROOT, "script", "timeline.json")
OUT = os.path.join(ROOT, "web", "timeline.js")

data = json.load(open(TIMELINE_PATH, encoding="utf-8"))
with open(OUT, "w", encoding="utf-8") as f:
    f.write("window.TIMELINE = ")
    json.dump(data, f, ensure_ascii=False)
    f.write(";\n")
print(f"wrote {OUT}")
