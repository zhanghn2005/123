# 扩散模型科普视频（75秒 / 16:9）

一条讲解"扩散模型如何从一团噪声生成图片"的中文科普动画，纯代码可复现流水线：
文案 → TTS 旁白 → 时间轴 → HTML5 Canvas 动画逐帧渲染 → ffmpeg 合成 + 烧录字幕。

## 目录结构

```
script/segments.json     旁白文案，按分句拆分，每句带一个动画阶段(stage)标签
script/gen_audio.py      调用 TTS 合成每句音频，测出真实时长，拼出 narration.wav + timeline.json
script/build_srt.py      按 timeline.json 生成普通字幕(逐句，不是逐字)的 output/subtitles.srt
script/gen_timeline_js.py 把 timeline.json 注入 web/timeline.js，给浏览器动画用
web/anim.html, anim.js   动画本体：Canvas 纯函数 drawFrame(t)，噪声/去噪/文字引导三段式
render/render_frames.js  用 Playwright 无头浏览器，按 25fps 对 drawFrame(t) 逐帧截图
tools/dots_tts_client.py 本地 dots.tts 调用模板（在你自己电脑上跑，见下文）
build.sh                 一键跑完整个流水线，输出 output/diffusion_model_75s.mp4
```

## 当前状态

旁白音频用的是离线占位引擎 **espeak-ng**（本沙箱环境连不到你电脑上的 dots.tts
局域网服务，也连不通 edge-tts 等云端 TTS，只能先用完全离线的引擎把全流程跑通）。
时长、字幕、动画节奏都已经按这版占位音频对齐好了。

## 换成正式的 dots.tts 旁白

1. 在你本机运行 `tools/dots_tts_client.py`（先按你 dots.tts 的真实接口改一下
   `DOTS_TTS_URL` / 请求体 / 响应解析），会生成 `audio/seg_01.wav` ... `seg_16.wav`。
2. 把这些 wav 放回本项目的 `audio/` 目录，替换掉 espeak 生成的同名文件。
3. 执行：
   ```bash
   SKIP_AUDIO=1 ./build.sh   # 跳过 TTS 合成这一步，直接用你放进去的 wav 重建时间轴+视频
   ```
   注意：`SKIP_AUDIO=1` 只跳过"合成"，`build.sh` 内部仍会用这些 wav 的真实
   时长重新算 timeline / 字幕 / 动画节奏，不需要手改任何时间戳。
   如果想连音频拼接（narration.wav）也重新走一遍标准流程，把
   `script/gen_audio.py` 里 `synth_segment()` 换成直接调用 dots.tts 而不是
   espeak-ng，再整个跑 `./build.sh` 即可。

## 从零重新生成

```bash
./build.sh
```

依赖：`ffmpeg`、`espeak-ng`、Node `playwright`（已装在
`/opt/node22/lib/node_modules`，本仓库脚本已内置 `NODE_PATH`）。
