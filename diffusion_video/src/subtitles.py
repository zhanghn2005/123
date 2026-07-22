"""Plain (non-word-by-word) Chinese subtitle generation: one caption per
narration sentence/scene, timed to the scene's actual audio duration."""

import re

_PUNCT_BREAK = re.compile(r"(?<=[，,])")


def wrap_text_for_subtitle(text, max_chars_per_line=20):
    """Split a sentence into at most two readable lines, breaking on a
    comma near the middle if the line would otherwise be too long. This
    keeps captions as normal whole-phrase subtitles, not per-character/
    per-word karaoke."""
    text = text.strip()
    if len(text) <= max_chars_per_line:
        return text

    parts = [p for p in _PUNCT_BREAK.split(text) if p]
    if len(parts) <= 1:
        mid = len(text) // 2
        return text[:mid] + "\n" + text[mid:]

    lines, current = [], ""
    for part in parts:
        if current and len(current) + len(part) > max_chars_per_line:
            lines.append(current)
            current = part
        else:
            current += part
    if current:
        lines.append(current)

    if len(lines) > 2:
        half = (len(lines) + 1) // 2
        lines = ["".join(lines[:half]), "".join(lines[half:])]
    return "\n".join(lines)


def _format_timestamp(seconds):
    ms_total = round(seconds * 1000)
    hh, rem = divmod(ms_total, 3_600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def build_srt(cues, out_path, max_chars_per_line=20):
    """cues: list of (start_seconds, end_seconds, text). Writes a standard
    .srt file with one whole-sentence caption per cue."""
    lines = []
    for i, (start, end, text) in enumerate(cues, start=1):
        if not text:
            continue
        lines.append(str(i))
        lines.append(f"{_format_timestamp(start)} --> {_format_timestamp(end)}")
        lines.append(wrap_text_for_subtitle(text, max_chars_per_line))
        lines.append("")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
