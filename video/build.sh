#!/usr/bin/env bash
# Rebuilds the whole video end-to-end. Re-run this after replacing the
# placeholder narration with real dots.tts audio (see tools/dots_tts_client.py)
# -- everything re-times itself off the actual audio/seg_*.wav durations.
set -euo pipefail
cd "$(dirname "$0")"

SKIP_AUDIO="${SKIP_AUDIO:-0}"
SKIP_FRAMES="${SKIP_FRAMES:-0}"

if [ "$SKIP_AUDIO" != "1" ]; then
  echo "== synthesizing narration + building timeline =="
  python3 script/gen_audio.py
fi

echo "== building subtitles =="
python3 script/build_srt.py

echo "== embedding timeline for the browser renderer =="
python3 script/gen_timeline_js.py

if [ "$SKIP_FRAMES" != "1" ]; then
  echo "== rendering animation frames (Playwright) =="
  NODE_PATH=/opt/node22/lib/node_modules node render/render_frames.js
fi

FPS=25
echo "== encoding final video =="
ffmpeg -y \
  -framerate "$FPS" -i frames/frame_%05d.png \
  -i audio/narration.wav \
  -vf "subtitles=output/subtitles.srt:force_style='FontName=WenQuanYi Zen Hei,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BorderStyle=1,Outline=2,Shadow=0,MarginV=60,Alignment=2'" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -preset medium \
  -c:a aac -b:a 160k \
  -shortest \
  output/diffusion_model_75s.mp4

echo "== done: output/diffusion_model_75s.mp4 =="
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1 output/diffusion_model_75s.mp4
