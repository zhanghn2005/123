"""ffmpeg-based assembly: raw frames -> video, scene clips -> narration
track, then mux + burn-in subtitles into the final 16:9 mp4."""
import subprocess


def encode_video_from_frames(frame_iter, width, height, fps, out_path):
    """frame_iter yields (H, W, 3) uint8 numpy arrays. Streams raw RGB24
    bytes directly into ffmpeg over a pipe (no PNG intermediates)."""
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-pix_fmt", "yuv420p", out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in frame_iter:
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg video encode failed (exit {ret})")


def concat_audio_clips(clip_paths, out_path):
    """Concatenate wav/mp3 clips (re-encoding, so mixed formats are fine)
    into a single audio track using ffmpeg's concat filter."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for p in clip_paths:
        cmd += ["-i", p]
    n = len(clip_paths)
    filter_inputs = "".join(f"[{i}:a]" for i in range(n))
    filter_complex = f"{filter_inputs}concat=n={n}:v=0:a=1[aout]"
    cmd += ["-filter_complex", filter_complex, "-map", "[aout]", out_path]
    subprocess.run(cmd, check=True)


def mux_and_burn_subtitles(video_path, audio_path, srt_path, out_path, font_name="WenQuanYi Zen Hei"):
    vf = f"subtitles={_escape_path(srt_path)}:force_style='FontName={font_name},FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00202020,BorderStyle=1,Outline=2,Shadow=0,MarginV=170'"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", video_path, "-i", audio_path,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest",
        out_path,
    ]
    subprocess.run(cmd, check=True)


def _escape_path(path):
    # ffmpeg filter graphs need ':' and '\' escaped in file paths.
    return path.replace("\\", "\\\\").replace(":", "\\:")
