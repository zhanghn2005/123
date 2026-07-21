#!/usr/bin/env python3
"""
Template client for your local dots.tts HTTP API.

This machine (the agent's cloud sandbox) cannot reach your local network, so
this script is meant to be run ON YOUR OWN COMPUTER, where dots.tts is
actually listening. It reads the same script/segments.json used to build the
placeholder narration, calls your dots.tts endpoint once per segment, and
writes audio/seg_XX.wav in the exact naming convention script/gen_audio.py
expects -- so after running this you can re-run gen_audio.py's downstream
steps (or just build_srt.py + the ffmpeg mux) and the whole pipeline
re-times itself off the real audio durations. No timestamps to hand-edit.

Usage:
    1. Edit DOTS_TTS_URL / build_request() / extract_audio_bytes() below to
       match your actual dots.tts API contract (path, payload shape, voice
       id, response format).
    2. python3 dots_tts_client.py
    3. Copy the produced audio/seg_XX.wav files back into video/audio/ on
       this side (or just re-run the whole video/ pipeline locally -- it's
       plain ffmpeg + a Node/Playwright renderer, nothing cloud-specific).
"""
import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEGMENTS_PATH = os.path.join(ROOT, "script", "segments.json")
AUDIO_DIR = os.path.join(ROOT, "audio")

# --- adjust to your local dots.tts deployment ---
DOTS_TTS_URL = "http://127.0.0.1:8000/tts"   # <-- your local endpoint
VOICE = "default"                             # <-- your voice/speaker id


def build_request(text: str) -> urllib.request.Request:
    payload = json.dumps({"text": text, "voice": VOICE}).encode("utf-8")
    req = urllib.request.Request(
        DOTS_TTS_URL, data=payload,
        headers={"Content-Type": "application/json"},
    )
    return req


def extract_audio_bytes(resp_body: bytes) -> bytes:
    # If your API returns raw audio bytes directly, just: return resp_body
    # If it returns JSON with base64 audio, decode it here instead, e.g.:
    #   import base64
    #   return base64.b64decode(json.loads(resp_body)["audio_base64"])
    return resp_body


def main():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    segments = json.load(open(SEGMENTS_PATH, encoding="utf-8"))
    for seg in segments:
        out_path = os.path.join(AUDIO_DIR, f"seg_{seg['id']}.wav")
        req = build_request(seg["text"])
        with urllib.request.urlopen(req, timeout=30) as resp:
            audio = extract_audio_bytes(resp.read())
        with open(out_path, "wb") as f:
            f.write(audio)
        print(f"wrote {out_path}  ({seg['text']})")


if __name__ == "__main__":
    main()
