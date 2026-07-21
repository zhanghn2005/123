#!/usr/bin/env python3
"""Builds a normal (sentence/clause-level) SRT from timeline.json.
Each cue = one segment's full clause, timed to its actual audio span.
No word-by-word/karaoke timing."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMELINE_PATH = os.path.join(ROOT, "script", "timeline.json")
OUT_SRT = os.path.join(ROOT, "output", "subtitles.srt")


def fmt(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        ms = 0
        s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    os.makedirs(os.path.dirname(OUT_SRT), exist_ok=True)
    data = json.load(open(TIMELINE_PATH, encoding="utf-8"))
    lines = []
    for i, seg in enumerate(data["segments"], start=1):
        lines.append(str(i))
        lines.append(f"{fmt(seg['start'])} --> {fmt(seg['end'])}")
        lines.append(seg["text"])
        lines.append("")
    with open(OUT_SRT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"wrote {OUT_SRT} ({len(data['segments'])} cues)")


if __name__ == "__main__":
    main()
