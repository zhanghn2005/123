# 扩散模型科普视频生成器

生成一条 75 秒左右、16:9、中文旁白 + 中文字幕的科普动画视频，讲解扩散模型如何从一团噪声生成图片。

整条流水线（脚本、动画、字幕、合成）都是本仓库里的代码，全部在本地/本机运行，不依赖任何外部图库或视频素材：
- 动画：`src/animation.py` 用 PIL/numpy 实时生成原创插画和噪声动效
- 字幕：`src/subtitles.py` 生成标准 `.srt`（整句字幕，不是逐字/卡拉OK效果）
- 旁白：`src/tts_client.py` 调用本机的 dots.tts 接口
- 合成：`src/assemble.py` 用 ffmpeg 把视频、旁白、字幕合成最终 mp4

## 为什么现在这个会话没法直接产出带真人声的最终视频

本次开发是在一个隔离的云端容器里进行的，无法访问你电脑上 `localhost` 跑的 dots.tts 服务。所以这里只能用**占位静音音频**跑通全流程、验证时长/动画/字幕是否同步（见 `output/` 目录下的预览视频）。你需要在**能访问 dots.tts 的机器**上（通常就是你本机）重新跑一遍，才能拿到带真人声旁白的最终成片。

## 快速开始（在你本机运行）

```bash
cd diffusion_video
pip install -r requirements.txt
# 需要系统装有 ffmpeg，以及一个支持中文的字体（Noto Sans CJK / 文泉驿等）

python3 main.py --tts-url http://127.0.0.1:8000
# 输出: output/diffusion_explainer.mp4
```

不想等 TTS，只想先看动画/字幕效果：

```bash
python3 main.py --placeholder
```

## dots.tts 接口约定

`src/tts_client.py` 默认按照 **OpenAI 兼容风格**调用：

```
POST {base_url}/v1/audio/speech
Content-Type: application/json

{
  "model": "dots-tts",
  "input": "要合成的文本",
  "voice": "default",
  "response_format": "wav"
}
```

期望响应体是**音频二进制数据**（wav/mp3 均可，ffprobe 能识别即可）；如果你的服务返回的是 JSON（如 `{"audio_base64": "..."}`），代码里也做了兼容判断（`content-type: application/json` 时会尝试解出 `audio_base64` / `audio` / `data` 字段）。

**如果你的 dots.tts 实际接口不是这个格式**（路径不同、字段名不同、返回方式不同），只需要改 `src/tts_client.py` 里的 `synthesize()` 函数，其余模块都不需要改动。可以通过命令行参数调整：

| 参数 | 说明 | 环境变量 |
|---|---|---|
| `--tts-url` | dots.tts 服务地址 | `DOTS_TTS_URL` |
| `--tts-voice` | 音色 | `DOTS_TTS_VOICE` |
| `--tts-model` | 模型名 | `DOTS_TTS_MODEL` |
| `--tts-response-format` | 返回音频格式 | `DOTS_TTS_FORMAT` |
| `--tts-api-key` | 如果服务需要鉴权 | `DOTS_TTS_API_KEY` |

## 时长与画幅

- 画幅：16:9，默认 1280x720（`content/script.json` 里的 `width`/`height` 可改，比如改成 1920x1080）
- 时长：由每段旁白的**真实合成时长**驱动（不是写死的），动画和字幕会自动对齐；`content/script.json` 里的文案总长度按正常语速估算约 75 秒，实际时长以你 dots.tts 输出的真实语速为准
- 字幕：整句字幕（非逐字），按标点自动换行，最多两行

## 修改文案 / 分镜

编辑 `content/script.json`：每个 scene 有 `text`（旁白文案，也是字幕来源）、`type`（决定用哪个动画渲染函数，见 `src/animation.py` 里的 `RENDERERS`）、`label`（画面上的场景标题文字）。`denoise_progress` / `reveal_result` 类型的场景还有 `t_start` / `t_end`，表示"去噪进度"从多少到多少（0=纯噪声，1=清晰图片），用来让去噪动画在多个场景之间连续、不跳变。

## 目录结构

```
diffusion_video/
  content/script.json   # 文案 + 分镜 + 时长参数
  src/
    animation.py         # PIL/numpy 动画渲染（原创插画 + 噪声动效）
    tts_client.py         # dots.tts 客户端 + 静音占位
    subtitles.py          # .srt 字幕生成
    assemble.py            # ffmpeg 合成
  main.py                # 编排入口
  output/                # 生成的视频
```
