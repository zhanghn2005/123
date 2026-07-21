#!/usr/bin/env python3
"""
Placeholder narration generator + timeline builder.

Synthesizes each segment in script/segments.json with a local TTS engine,
measures the *actual* rendered duration of every clip, concatenates them
with fixed gaps into one narration track, and writes a timeline.json that
the animation renderer and the subtitle builder both read from.

Swap in dots.tts: replace synth_segment() (or pre-populate audio/seg_XX.wav
yourself before running) — everything downstream re-times itself off the
real audio durations, no hardcoded timestamps anywhere.
"""
import json
import subprocess
import wave
import contextlib
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEGMENTS_PATH = os.path.join(ROOT, "script", "segments.json")
AUDIO_DIR = os.path.join(ROOT, "audio")
TIMELINE_PATH = os.path.join(ROOT, "script", "timeline.json")
NARRATION_OUT = os.path.join(AUDIO_DIR, "narration.wav")

ESPEAK_VOICE = "cmn"
ESPEAK_SPEED = 280  # words/min-equivalent; tuned so full script ~= 62s of speech
GAP = 0.75          # seconds of silence between segments
LEAD_IN = 0.6        # silence before the first line (title card beat)
TRAIL = 1.6           # silence after the last line (outro card lingers)


def synth_segment(text: str, out_wav: str):
    """Placeholder engine (espeak-ng, fully offline). Replace with a call to
    your local dots.tts HTTP API and write the returned audio to out_wav
    (any format ffprobe/ffmpeg can read) to get production narration."""
    subprocess.run(
        ["espeak-ng", "-v", ESPEAK_VOICE, "-s", str(ESPEAK_SPEED), "-w", out_wav, text],
        check=True,
        capture_output=True,
    )


def wav_duration(path: str) -> float:
    with contextlib.closing(wave.open(path, "rb")) as f:
        return f.getnframes() / float(f.getframerate())


def make_silence(path: str, seconds: float, rate=22050):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r={rate}:cl=mono",
         "-t", str(seconds), path],
        check=True, capture_output=True,
    )


def main():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    segments = json.load(open(SEGMENTS_PATH, encoding="utf-8"))

    concat_list = []
    timeline = []
    t = 0.0

    lead_path = os.path.join(AUDIO_DIR, "_lead.wav")
    make_silence(lead_path, LEAD_IN)
    concat_list.append(lead_path)
    t += LEAD_IN

    gap_path = os.path.join(AUDIO_DIR, "_gap.wav")
    make_silence(gap_path, GAP)

    for i, seg in enumerate(segments):
        seg_wav = os.path.join(AUDIO_DIR, f"seg_{seg['id']}.wav")
        synth_segment(seg["text"], seg_wav)
        dur = wav_duration(seg_wav)

        timeline.append({
            "id": seg["id"],
            "stage": seg["stage"],
            "text": seg["text"],
            "start": round(t, 3),
            "end": round(t + dur, 3),
        })
        concat_list.append(seg_wav)
        t += dur

        if i != len(segments) - 1:
            concat_list.append(gap_path)
            t += GAP

    trail_path = os.path.join(AUDIO_DIR, "_trail.wav")
    make_silence(trail_path, TRAIL)
    concat_list.append(trail_path)
    t += TRAIL

    total_duration = round(t, 3)

    list_file = os.path.join(AUDIO_DIR, "concat_list.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        for p in concat_list:
            f.write(f"file '{os.path.abspath(p)}'\n")

    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file,
         "-ar", "44100", "-ac", "1", NARRATION_OUT],
        check=True, capture_output=True,
    )

    json.dump(
        {"total_duration": total_duration, "segments": timeline},
        open(TIMELINE_PATH, "w", encoding="utf-8"),
        ensure_ascii=False, indent=2,
    )

    print(f"narration: {NARRATION_OUT}")
    print(f"total_duration: {total_duration}s")
    print(f"timeline: {TIMELINE_PATH}")


if __name__ == "__main__":
    main()
