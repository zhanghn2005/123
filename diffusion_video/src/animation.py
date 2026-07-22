"""Procedural, dependency-free animation for the diffusion explainer.

Everything is generated at runtime with PIL/numpy (an original flat-design
illustration + noise fields) so no external image/video assets are needed.
Each render_* function yields (H, W, 3) uint8 numpy frames.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
BG_TOP = (18, 22, 42)
BG_BOTTOM = (40, 30, 70)
ACCENT = (255, 189, 89)
ACCENT2 = (99, 179, 237)
WHITE = (245, 245, 250)


def font(size):
    return ImageFont.truetype(FONT_PATH, size)


# ---------------------------------------------------------------- utilities
def vertical_gradient(width, height, top, bottom):
    t = np.linspace(0, 1, height, dtype=np.float32).reshape(height, 1, 1)
    top = np.array(top, dtype=np.float32)
    bottom = np.array(bottom, dtype=np.float32)
    grad = top * (1 - t) + bottom * t
    return np.broadcast_to(grad, (height, width, 3)).astype(np.uint8)


def img_to_arr(img):
    return np.array(img.convert("RGB"), dtype=np.uint8)


def arr_to_img(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def draw_text_centered(draw, xy, text, size, fill=WHITE, anchor="mm"):
    for i, line in enumerate(text.split("\n")):
        y = xy[1] + i * int(size * 125 / 1000)
        draw.text((xy[0], y), line, font=font(size), fill=fill, anchor=anchor)


def fade_alpha(frame_idx, n_frames, fade_in=12, fade_out=12):
    a = 1.0
    if frame_idx < fade_in:
        a = min(a, frame_idx / fade_in)
    if frame_idx > n_frames - fade_out:
        a = min(a, max(0.0, (n_frames - frame_idx) / fade_out))
    return a


def apply_alpha(frame, base, alpha):
    if alpha >= 1.0:
        return frame
    return (frame.astype(np.float32) * alpha + base.astype(np.float32) * (1 - alpha)).astype(np.uint8)


# --------------------------------------------------------- original artwork
def clean_illustration(width, height):
    """An original, simple flat-design landscape used as the 'generated
    image' the diffusion animation converges to."""
    img = Image.fromarray(vertical_gradient(width, height, (255, 214, 140), (255, 140, 130)))
    d = ImageDraw.Draw(img)

    sun_r = int(height * 0.16)
    sun_c = (int(width * 0.72), int(height * 0.32))
    d.ellipse([sun_c[0] - sun_r, sun_c[1] - sun_r, sun_c[0] + sun_r, sun_c[1] + sun_r], fill=(255, 244, 200))

    # soft clouds
    for cx, cy, s in [(0.18, 0.22, 1.0), (0.32, 0.16, 0.7), (0.55, 0.12, 0.5)]:
        cx, cy = int(width * cx), int(height * cy)
        r = int(height * 0.05 * s)
        for dx, dy, rr in [(-r, 0, r), (0, -int(r * 0.4), int(r * 1.1)), (r, 0, r)]:
            d.ellipse([cx + dx - rr, cy + dy - rr, cx + dx + rr, cy + dy + rr], fill=(255, 255, 255))

    # back mountains
    d.polygon([(0, height * 0.62), (width * 0.28, height * 0.38), (width * 0.55, height * 0.62)], fill=(120, 90, 130))
    d.polygon([(width * 0.35, height * 0.62), (width * 0.68, height * 0.34), (width, height * 0.60)], fill=(95, 70, 115))

    # front mountains
    d.polygon([(0, height * 0.68), (width * 0.22, height * 0.46), (width * 0.5, height * 0.68)], fill=(70, 110, 95))
    d.polygon([(width * 0.42, height * 0.7), (width * 0.75, height * 0.42), (width, height * 0.68)], fill=(55, 90, 80))

    # ground + water reflection band
    d.rectangle([0, height * 0.68, width, height], fill=(52, 132, 132))
    for i in range(6):
        y = height * 0.72 + i * height * 0.045
        d.line([(0, y), (width, y)], fill=(70, 155, 155), width=2)

    # a couple of simple flowers in the foreground
    for fx in (0.14, 0.24, 0.85):
        cx, cy = int(width * fx), int(height * 0.92)
        for k in range(6):
            ang = k * math.pi / 3
            px, py = cx + int(14 * math.cos(ang)), cy + int(14 * math.sin(ang))
            d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(255, 240, 250))
        d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=ACCENT)

    return img_to_arr(img)


# ---------------------------------------------------------------- noise gen
class SmoothNoise:
    """Time-smoothed random noise field: crossfades between random
    keyframes so the static never strobes harshly frame-to-frame."""

    def __init__(self, width, height, seed, keyframe_every=5):
        self.rng = np.random.default_rng(seed)
        self.width, self.height = width, height
        self.keyframe_every = keyframe_every
        self._a = self._new_field()
        self._b = self._new_field()
        self._since = 0

    def _new_field(self):
        return self.rng.integers(0, 256, size=(self.height, self.width, 3), dtype=np.uint16).astype(np.float32)

    def next(self):
        if self._since >= self.keyframe_every:
            self._a = self._b
            self._b = self._new_field()
            self._since = 0
        t = self._since / self.keyframe_every
        self._since += 1
        return self._a * (1 - t) + self._b * t


# ------------------------------------------------------------- blend pyramid
def build_blur_pyramid(clean_arr, levels=48):
    img = arr_to_img(clean_arr)
    w, h = img.size
    pyramid = {}
    for bs in range(1, levels + 1):
        sw, sh = max(1, w // bs), max(1, h // bs)
        small = img.resize((sw, sh), Image.BILINEAR)
        pyramid[bs] = img_to_arr(small.resize((w, h), Image.BILINEAR)).astype(np.float32)
    return pyramid


def denoise_blend(pyramid, noise_field, t, max_block=48):
    """t: 0 = pure noise, 1 = fully clean image."""
    t = min(max(t, 0.0), 1.0)
    block = max(1, round((1 - t) * (max_block - 1)) + 1)
    blurred = pyramid[block]
    noise_alpha = (1 - t) ** 1.3
    out = blurred * (1 - noise_alpha) + noise_field * noise_alpha
    return out


# ------------------------------------------------------------------ scenes
def render_intro(scene, n_frames, width, height, assets):
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    noise = SmoothNoise(width, height, seed=1)
    for i in range(n_frames):
        n = noise.next()
        frame = (bg.astype(np.float32) * 0.88 + n * 0.12).astype(np.uint8)
        img = arr_to_img(frame)
        d = ImageDraw.Draw(img)
        pulse = 1.0 + 0.015 * math.sin(i / n_frames * 2 * math.pi * 2)
        draw_text_centered(d, (width * 0.5, height * 0.44), "扩散模型", int(88 * pulse), fill=ACCENT)
        draw_text_centered(d, (width * 0.5, height * 0.58), "从一团噪声，到一张图片", 40, fill=WHITE)
        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames, fade_in=15, fade_out=10)
        yield apply_alpha(out, bg, alpha)


def render_forward_diffusion(scene, n_frames, width, height, assets):
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    pyramid = assets["pyramid"]
    noise = SmoothNoise(width, height, seed=2, keyframe_every=6)
    thumb_w, thumb_h = int(width * 0.15), int(height * 0.15 * (height / width) * (width / height))
    thumb_h = int(thumb_w * height / width)
    n_thumbs = 5
    gap = int(width * 0.02)
    total_w = n_thumbs * thumb_w + (n_thumbs - 1) * gap
    start_x = (width - total_w) // 2
    y = int(height * 0.34)

    static_noise_rng = np.random.default_rng(20)
    static_noise = static_noise_rng.integers(0, 256, size=(height, width, 3), dtype=np.uint16).astype(np.float32)
    thumb_imgs = []
    for k in range(n_thumbs):
        t = 1 - k / (n_thumbs - 1)  # 1=clean .. 0=full noise
        blended = denoise_blend(pyramid, static_noise, t)
        thumb_imgs.append(arr_to_img(blended).resize((thumb_w, thumb_h)))

    for i in range(n_frames):
        n = noise.next()
        frame = (bg.astype(np.float32) * 0.94 + n * 0.06).astype(np.uint8)
        img = arr_to_img(frame)
        d = ImageDraw.Draw(img)
        draw_text_centered(d, (width * 0.5, height * 0.16), scene["label"], 46, fill=ACCENT)

        for k in range(n_thumbs):
            x = start_x + k * (thumb_w + gap)
            img.paste(thumb_imgs[k], (x, y))
            d.rectangle([x, y, x + thumb_w, y + thumb_h], outline=WHITE, width=2)
            if k < n_thumbs - 1:
                ax = x + thumb_w + gap // 2
                d.line([(ax - 8, y + thumb_h // 2), (ax + 8, y + thumb_h // 2)], fill=WHITE, width=3)
                d.polygon([(ax + 8, y + thumb_h // 2 - 6), (ax + 14, y + thumb_h // 2), (ax + 8, y + thumb_h // 2 + 6)], fill=WHITE)

        sweep = int(start_x + (i / max(1, n_frames - 1)) * total_w)
        d.rectangle([sweep - 3, y - 10, sweep + 3, y + thumb_h + 10], fill=ACCENT)

        draw_text_centered(d, (width * 0.5, y + thumb_h + 55), "清晰图片  →  逐步加噪  →  纯噪声", 30, fill=(210, 210, 220))
        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames)
        yield apply_alpha(out, bg, alpha)


def render_learn_denoise(scene, n_frames, width, height, assets):
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    pyramid = assets["pyramid"]
    noise = SmoothNoise(width, height, seed=3, keyframe_every=5)
    noisy_thumb_size = (int(width * 0.30), int(height * 0.30 * height / width))
    noisy_thumb_size = (noisy_thumb_size[0], int(noisy_thumb_size[0] * height / width))

    net_center = (int(width * 0.72), int(height * 0.5))
    node_layers = [3, 4, 4, 2]
    layer_x = [net_center[0] - 150 + j * 100 for j in range(len(node_layers))]

    for i in range(n_frames):
        n = noise.next()
        frame = (bg.astype(np.float32) * 0.94 + n * 0.06).astype(np.uint8)
        img = arr_to_img(frame)
        d = ImageDraw.Draw(img)
        draw_text_centered(d, (width * 0.5, height * 0.14), scene["label"], 42, fill=ACCENT)

        noisy = denoise_blend(pyramid, n, 0.15)
        thumb = arr_to_img(noisy).resize(noisy_thumb_size)
        tx, ty = int(width * 0.14), int(height * 0.4)
        img.paste(thumb, (tx, ty))
        d.rectangle([tx, ty, tx + noisy_thumb_size[0], ty + noisy_thumb_size[1]], outline=WHITE, width=2)

        glow = 6 + 3 * math.sin(i / 8)
        gx, gy = tx + noisy_thumb_size[0] - 20, ty + noisy_thumb_size[1] - 20
        d.ellipse([gx - 30, gy - 30, gx + 30, gy + 30], outline=ACCENT2, width=int(4 + glow))

        node_pos = []
        for lx, count in zip(layer_x, node_layers):
            ys = np.linspace(net_center[1] - 90, net_center[1] + 90, count)
            node_pos.append([(lx, int(y)) for y in ys])
        for l in range(len(node_pos) - 1):
            for p1 in node_pos[l]:
                for p2 in node_pos[l + 1]:
                    d.line([p1, p2], fill=(90, 100, 140), width=1)
        pulse_layer = int(i / 6) % len(node_pos)
        for l, layer in enumerate(node_pos):
            for p in layer:
                color = ACCENT if l == pulse_layer else ACCENT2
                d.ellipse([p[0] - 8, p[1] - 8, p[0] + 8, p[1] + 8], fill=color)

        arrow_y = ty + noisy_thumb_size[1] // 2
        ax1, ax2 = tx + noisy_thumb_size[0] + 20, layer_x[0] - 20
        d.line([(ax1, arrow_y), (ax2, arrow_y)], fill=WHITE, width=3)
        d.polygon([(ax2, arrow_y - 6), (ax2 + 10, arrow_y), (ax2, arrow_y + 6)], fill=WHITE)

        draw_text_centered(d, (width * 0.5, height * 0.86), "输入带噪图片 → 网络预测噪声 → 一点点减去", 30, fill=(210, 210, 220))
        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames)
        yield apply_alpha(out, bg, alpha)


def render_pure_noise(scene, n_frames, width, height, assets):
    noise = SmoothNoise(width, height, seed=4, keyframe_every=3)
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    for i in range(n_frames):
        frame = noise.next()
        img = arr_to_img(frame)
        d = ImageDraw.Draw(img)
        d.rectangle([0, height * 0.82, width, height], fill=(0, 0, 0))
        draw_text_centered(d, (width * 0.5, height * 0.9), scene["label"], 40, fill=ACCENT)
        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames)
        yield apply_alpha(out, bg, alpha)


def render_denoise_progress(scene, n_frames, width, height, assets):
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    pyramid = assets["pyramid"]
    noise = SmoothNoise(width, height, seed=5, keyframe_every=4)
    t0, t1 = scene.get("t_start", 0.0), scene.get("t_end", 1.0)
    is_fast = scene.get("fast", False)

    for i in range(n_frames):
        t = t0 + (t1 - t0) * (i / max(1, n_frames - 1))
        n = noise.next()
        blended = denoise_blend(pyramid, n, t)
        img = arr_to_img(blended)
        d = ImageDraw.Draw(img)

        bar_x0, bar_x1 = int(width * 0.12), int(width * 0.88)
        bar_y = int(height * 0.08)
        d.line([(bar_x0, bar_y), (bar_x1, bar_y)], fill=(255, 255, 255, 120), width=6)
        prog_x = bar_x0 + int((bar_x1 - bar_x0) * t)
        d.line([(bar_x0, bar_y), (prog_x, bar_y)], fill=ACCENT, width=6)
        d.ellipse([prog_x - 8, bar_y - 8, prog_x + 8, bar_y + 8], fill=ACCENT)

        step_no = int(t * 1000)
        label = f"步数 {1000 - step_no} → 0" if not is_fast else f"步数 {1000 - step_no} → 0  （快进）"
        panel = Image.new("RGBA", (width, 60), (10, 10, 20, 140))
        img.paste(Image.alpha_composite(Image.new("RGBA", (width, 60), (0, 0, 0, 0)), panel), (0, height - 70), panel)
        d = ImageDraw.Draw(img)
        draw_text_centered(d, (width * 0.5, height - 40), label, 30, fill=WHITE)
        draw_text_centered(d, (width * 0.5, height * 0.14), scene["label"], 36, fill=ACCENT)

        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames)
        yield apply_alpha(out, bg, alpha)


def render_reveal_result(scene, n_frames, width, height, assets):
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    pyramid = assets["pyramid"]
    noise = SmoothNoise(width, height, seed=6, keyframe_every=4)
    t0, t1 = scene.get("t_start", 0.9), scene.get("t_end", 1.0)
    hold_frames = max(1, int(n_frames * 0.35))
    ramp_frames = n_frames - hold_frames

    for i in range(n_frames):
        if i < ramp_frames:
            t = t0 + (t1 - t0) * (i / max(1, ramp_frames - 1))
        else:
            t = 1.0
        n = noise.next()
        blended = denoise_blend(pyramid, n, t)
        scale = 1.0 + 0.04 * min(1.0, max(0.0, (i - ramp_frames) / max(1, hold_frames)))
        if scale > 1.0:
            img = arr_to_img(blended)
            w2, h2 = int(width * scale), int(height * scale)
            img = img.resize((w2, h2))
            left, top = (w2 - width) // 2, (h2 - height) // 2
            img = img.crop((left, top, left + width, top + height))
        else:
            img = arr_to_img(blended)
        d = ImageDraw.Draw(img)
        if i >= ramp_frames:
            draw_text_centered(d, (width * 0.5, height * 0.12), scene["label"], 44, fill=ACCENT)
        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames)
        yield apply_alpha(out, bg, alpha)


def render_outro(scene, n_frames, width, height, assets):
    bg = vertical_gradient(width, height, BG_TOP, BG_BOTTOM)
    pyramid = assets["pyramid"]
    noise = SmoothNoise(width, height, seed=7, keyframe_every=5)
    half_w = width // 2

    for i in range(n_frames):
        n = noise.next()
        img = arr_to_img(bg)
        d = ImageDraw.Draw(img)

        noisy_half = arr_to_img(n).crop((0, 0, half_w, height))
        clean_half = arr_to_img(pyramid[1]).crop((half_w, 0, width, height))
        img.paste(noisy_half, (0, 0))
        img.paste(clean_half, (half_w, 0))
        d.line([(half_w, 0), (half_w, height)], fill=WHITE, width=3)

        ax = half_w
        ay = int(height * 0.5)
        d.polygon([(ax - 22, ay - 16), (ax + 22, ay), (ax - 22, ay + 16)], fill=ACCENT, outline=WHITE)

        panel = Image.new("RGBA", (width, 130), (10, 10, 20, 170))
        img.paste(panel, (0, height - 140), panel)
        d = ImageDraw.Draw(img)
        draw_text_centered(d, (width * 0.5, height - 95), scene["label"], 42, fill=ACCENT)
        draw_text_centered(d, (width * 0.5, height - 45), "先学会“毁掉”图片，再学会“复原”图片", 28, fill=WHITE)

        out = img_to_arr(img)
        alpha = fade_alpha(i, n_frames, fade_in=12, fade_out=20)
        yield apply_alpha(out, bg, alpha)


RENDERERS = {
    "intro": render_intro,
    "forward_diffusion": render_forward_diffusion,
    "learn_denoise": render_learn_denoise,
    "pure_noise": render_pure_noise,
    "denoise_progress": render_denoise_progress,
    "reveal_result": render_reveal_result,
    "outro": render_outro,
}


def render_scene(scene, n_frames, width, height, assets):
    fn = RENDERERS[scene["type"]]
    yield from fn(scene, n_frames, width, height, assets)
