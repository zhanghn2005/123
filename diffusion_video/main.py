#!/usr/bin/env python3
"""Build the 75-second Chinese diffusion-model explainer video.

Usage (with your local dots.tts running, e.g. on http://127.0.0.1:8000):
    python3 main.py --tts-url http://127.0.0.1:8000

Usage without a reachable TTS server (silent placeholder narration, useful
to preview timing/animation/subtitles):
    python3 main.py --placeholder
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import animation
import assemble
import subtitles
import tts_client


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tts-url", default=os.environ.get("DOTS_TTS_URL"),
                   help="Base URL of local dots.tts server, e.g. http://127.0.0.1:8000 "
                        "(env DOTS_TTS_URL). Omit or use --placeholder to skip TTS.")
    p.add_argument("--tts-voice", default=os.environ.get("DOTS_TTS_VOICE", "default"))
    p.add_argument("--tts-model", default=os.environ.get("DOTS_TTS_MODEL", "dots-tts"))
    p.add_argument("--tts-response-format", default=os.environ.get("DOTS_TTS_FORMAT", "wav"))
    p.add_argument("--tts-api-key", default=os.environ.get("DOTS_TTS_API_KEY"))
    p.add_argument("--placeholder", action="store_true",
                   help="Force silent placeholder narration even if --tts-url is set.")
    p.add_argument("--script", default=os.path.join(os.path.dirname(__file__), "content", "script.json"))
    p.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "output", "diffusion_explainer.mp4"))
    p.add_argument("--keep-temp", action="store_true", help="Keep intermediate audio/video files for debugging.")
    p.add_argument("--temp-dir", default=None)
    return p.parse_args()


def synth_scene_audio(text, idx, args, tmp_dir):
    speech_path = os.path.join(tmp_dir, f"scene_{idx:02d}_speech.wav")
    use_placeholder = args.placeholder or not args.tts_url
    if not use_placeholder:
        try:
            tts_client.synthesize(
                text, speech_path, base_url=args.tts_url, voice=args.tts_voice,
                model=args.tts_model, response_format=args.tts_response_format,
                api_key=args.tts_api_key,
            )
        except tts_client.TTSError as e:
            print(f"[警告] 场景 {idx} 调用 dots.tts 失败，改用占位静音：\n{e}", file=sys.stderr)
            use_placeholder = True
    if use_placeholder:
        dur = tts_client.estimate_duration_from_text(text)
        tts_client.synthesize_silence(dur, speech_path)
    duration = tts_client.get_audio_duration(speech_path)
    return speech_path, duration


def main():
    args = parse_args()
    with open(args.script, encoding="utf-8") as f:
        script = json.load(f)

    fps = script["fps"]
    width, height = script["width"], script["height"]
    scenes = script["scenes"]
    scene_gap = script["scene_gap_seconds"]
    outro_tail = script["outro_tail_seconds"]

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    tmp_dir = args.temp_dir or tempfile.mkdtemp(prefix="diffusion_video_")
    os.makedirs(tmp_dir, exist_ok=True)
    print(f"临时目录: {tmp_dir}")

    audio_clips = []
    cues = []
    scene_frame_counts = []
    cursor = 0.0

    for i, scene in enumerate(scenes):
        print(f"[{i+1}/{len(scenes)}] 合成语音: {scene['id']} ...")
        speech_path, speech_dur = synth_scene_audio(scene["text"], i, args, tmp_dir)
        gap_dur = outro_tail if i == len(scenes) - 1 else scene_gap
        gap_path = os.path.join(tmp_dir, f"scene_{i:02d}_gap.wav")
        tts_client.synthesize_silence(gap_dur, gap_path)

        audio_clips.append(speech_path)
        audio_clips.append(gap_path)

        cues.append((cursor, cursor + speech_dur, scene["text"]))
        visual_dur = speech_dur + gap_dur
        scene_frame_counts.append(max(1, round(visual_dur * fps)))
        cursor += visual_dur
        print(f"    语音时长 {speech_dur:.2f}s, 场景总时长(含停顿) {visual_dur:.2f}s")

    total_duration = cursor
    print(f"预计总时长: {total_duration:.2f}s")

    print("拼接旁白音轨 ...")
    narration_path = os.path.join(tmp_dir, "narration.wav")
    assemble.concat_audio_clips(audio_clips, narration_path)

    print("生成字幕 ...")
    srt_path = os.path.join(tmp_dir, "subtitles.srt")
    subtitles.build_srt(cues, srt_path)

    print("准备动画素材 ...")
    clean_arr = animation.clean_illustration(width, height)
    pyramid = animation.build_blur_pyramid(clean_arr, levels=48)
    assets = {"pyramid": pyramid}

    def all_frames():
        for scene, n_frames in zip(scenes, scene_frame_counts):
            print(f"  渲染场景 {scene['id']}: {n_frames} 帧")
            yield from animation.render_scene(scene, n_frames, width, height, assets)

    print("编码视频（无声） ...")
    video_only_path = os.path.join(tmp_dir, "video_only.mp4")
    assemble.encode_video_from_frames(all_frames(), width, height, fps, video_only_path)

    print("混流音视频并烧录字幕 ...")
    assemble.mux_and_burn_subtitles(video_only_path, narration_path, srt_path, args.out)

    print(f"完成: {args.out}")
    if not args.keep_temp:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    else:
        print(f"中间文件保留在: {tmp_dir}")


if __name__ == "__main__":
    main()
