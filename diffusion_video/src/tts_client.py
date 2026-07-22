"""Client for a local dots.tts server (OpenAI /v1/audio/speech compatible).

Also provides a silent-placeholder fallback so the rest of the pipeline
(timing, subtitles, animation sync) can be built and previewed even when
the real TTS endpoint isn't reachable from the current machine.
"""
import json
import subprocess
import wave

import requests


class TTSError(RuntimeError):
    pass


def synthesize(text, out_path, base_url, voice="default", model="dots-tts",
                response_format="wav", api_key=None, timeout=60):
    """Call a local OpenAI-compatible TTS endpoint and write audio to out_path.

    POST {base_url}/v1/audio/speech
    body: {"model": model, "input": text, "voice": voice, "response_format": response_format}
    Expects raw audio bytes in the response body.

    If your dots.tts server uses a different contract (different path,
    field names, or a JSON/base64 response instead of raw bytes), adjust
    this function accordingly -- it's the only place that talks to the TTS
    server.
    """
    url = base_url.rstrip("/") + "/v1/audio/speech"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "input": text,
        "voice": voice,
        "response_format": response_format,
    }
    try:
        resp = requests.post(url, headers=headers, data=json.dumps(payload), timeout=timeout)
    except requests.exceptions.ConnectionError as e:
        raise TTSError(
            f"无法连接到本地 dots.tts 服务 ({url})。\n"
            f"请确认 dots.tts 已在本机启动，并通过 --tts-url 指向正确地址。\n"
            f"原始错误: {e}"
        ) from e
    if resp.status_code != 200:
        raise TTSError(f"dots.tts 返回错误 {resp.status_code}: {resp.text[:300]}")

    content_type = resp.headers.get("content-type", "")
    if "application/json" in content_type:
        # Some servers wrap audio as {"audio_base64": "..."} instead of raw bytes.
        import base64
        data = resp.json()
        b64 = data.get("audio_base64") or data.get("audio") or data.get("data")
        if not b64:
            raise TTSError(f"无法从 JSON 响应中解析音频数据: {list(data.keys())}")
        audio_bytes = base64.b64decode(b64)
    else:
        audio_bytes = resp.content

    with open(out_path, "wb") as f:
        f.write(audio_bytes)


def synthesize_silence(duration, out_path, sample_rate=24000):
    """Generate a silent placeholder wav of the given duration (seconds)."""
    n_samples = int(duration * sample_rate)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_samples)


def estimate_duration_from_text(text, rate_cps=4.3, min_seconds=0.6):
    """Rough duration estimate (seconds) used only for the silent placeholder."""
    return max(min_seconds, len(text) / rate_cps)


def get_audio_duration(path):
    """Return duration in seconds via ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())
