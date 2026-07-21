// Diffusion-model explainer animation. Pure function of time t (seconds):
// drawFrame(t) fully determines the frame, so the renderer can capture
// frames out of real-time order/speed with deterministic output.

const W = 1920, H = 1080;
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const FONT = "'WenQuanYi Zen Hei', 'Noto Sans CJK SC', sans-serif";
const TOTAL = window.TIMELINE.total_duration;

// ---------- stage ranges (contiguous, cover the whole timeline) ----------
function buildStageRanges(timeline) {
  const segs = timeline.segments;
  const order = [];
  for (const s of segs) {
    if (order.length === 0 || order[order.length - 1].stage !== s.stage) {
      order.push({ stage: s.stage, start: s.start });
    }
  }
  const ranges = order.map((o, i) => ({
    stage: o.stage,
    start: i === 0 ? 0 : order[i].start,
    end: i === order.length - 1 ? timeline.total_duration : order[i + 1].start,
  }));
  ranges[0].start = 0;
  return ranges;
}
const STAGES = buildStageRanges(window.TIMELINE);
function stageAt(t) {
  for (const r of STAGES) if (t >= r.start && t < r.end) return r;
  return STAGES[STAGES.length - 1];
}
function progressIn(range, t) {
  const span = Math.max(0.0001, range.end - range.start);
  return Math.min(1, Math.max(0, (t - range.start) / span));
}

// ---------- helpers ----------
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (t) => t * t * (3 - 2 * t);
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------- background starfield (deterministic, cheap) ----------
const STARS = (() => {
  const rnd = mulberry32(7);
  const arr = [];
  for (let i = 0; i < 140; i++) {
    arr.push({ x: rnd() * W, y: rnd() * H, r: 0.6 + rnd() * 1.8, phase: rnd() * Math.PI * 2, speed: 0.15 + rnd() * 0.25 });
  }
  return arr;
})();

function drawBackground(t) {
  const g = ctx.createLinearGradient(0, 0, W, H);
  g.addColorStop(0, '#0b1020');
  g.addColorStop(0.55, '#121a33');
  g.addColorStop(1, '#1a1030');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  ctx.save();
  for (const s of STARS) {
    const a = 0.25 + 0.35 * (0.5 + 0.5 * Math.sin(t * s.speed * 2 + s.phase));
    ctx.globalAlpha = a;
    ctx.fillStyle = '#bcd0ff';
    ctx.beginPath();
    ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

// ---------- procedural target scenes (rendered once, cached as ImageData) ----------
const sceneCache = {};
function getSceneImageData(id, w, h) {
  const key = id + '_' + w + 'x' + h;
  if (sceneCache[key]) return sceneCache[key];
  const off = document.createElement('canvas');
  off.width = w; off.height = h;
  const c = off.getContext('2d');
  if (id === 'mountain') drawSceneMountain(c, w, h);
  else drawSceneCat(c, w, h);
  const data = c.getImageData(0, 0, w, h);
  sceneCache[key] = data;
  return data;
}

function drawSceneMountain(c, w, h) {
  const sky = c.createLinearGradient(0, 0, 0, h);
  sky.addColorStop(0, '#ffd9a0');
  sky.addColorStop(0.45, '#ff9d76');
  sky.addColorStop(1, '#3a6ea8');
  c.fillStyle = sky; c.fillRect(0, 0, w, h);

  c.fillStyle = 'rgba(255,244,214,0.95)';
  c.beginPath(); c.arc(w * 0.76, h * 0.30, h * 0.11, 0, Math.PI * 2); c.fill();

  c.fillStyle = '#2c4270';
  c.beginPath();
  c.moveTo(0, h * 0.72); c.lineTo(w * 0.28, h * 0.40); c.lineTo(w * 0.52, h * 0.72); c.closePath(); c.fill();

  c.fillStyle = '#233457';
  c.beginPath();
  c.moveTo(w * 0.30, h * 0.72); c.lineTo(w * 0.62, h * 0.32); c.lineTo(w * 1.0, h * 0.72); c.closePath(); c.fill();

  c.fillStyle = '#4c7a4a';
  c.fillRect(0, h * 0.72, w, h * 0.28);

  function flower(fx, fy, s, hue) {
    c.fillStyle = `hsl(${hue},70%,60%)`;
    for (let i = 0; i < 5; i++) {
      const ang = (i / 5) * Math.PI * 2;
      c.beginPath();
      c.ellipse(fx + Math.cos(ang) * s, fy + Math.sin(ang) * s, s * 0.9, s * 0.55, ang, 0, Math.PI * 2);
      c.fill();
    }
    c.fillStyle = '#ffe28a';
    c.beginPath(); c.arc(fx, fy, s * 0.55, 0, Math.PI * 2); c.fill();
  }
  flower(w * 0.14, h * 0.86, h * 0.045, 340);
  flower(w * 0.22, h * 0.90, h * 0.035, 20);
  flower(w * 0.08, h * 0.92, h * 0.03, 300);
}

function drawSceneCat(c, w, h) {
  const bg = c.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, '#fbe6c8');
  bg.addColorStop(1, '#f3c98f');
  c.fillStyle = bg; c.fillRect(0, 0, w, h);
  c.fillStyle = 'rgba(255,255,255,0.55)';
  c.fillRect(0, h * 0.78, w, h * 0.22);

  const cx = w * 0.5, groundY = h * 0.86;
  const orange = '#e8853a', darkOrange = '#c56423';

  // tail
  c.strokeStyle = orange; c.lineWidth = h * 0.09; c.lineCap = 'round';
  c.beginPath();
  c.moveTo(cx + w * 0.16, groundY - h * 0.02);
  c.quadraticCurveTo(cx + w * 0.34, groundY - h * 0.05, cx + w * 0.30, groundY - h * 0.32);
  c.stroke();

  // body
  c.fillStyle = orange;
  c.beginPath();
  c.ellipse(cx, groundY - h * 0.18, w * 0.17, h * 0.24, 0, 0, Math.PI * 2);
  c.fill();

  // head
  c.beginPath();
  c.arc(cx, groundY - h * 0.42, h * 0.145, 0, Math.PI * 2);
  c.fill();

  // ears
  c.fillStyle = orange;
  c.beginPath(); c.moveTo(cx - h * 0.13, groundY - h * 0.50); c.lineTo(cx - h * 0.02, groundY - h * 0.56); c.lineTo(cx - h * 0.02, groundY - h * 0.44); c.closePath(); c.fill();
  c.beginPath(); c.moveTo(cx + h * 0.13, groundY - h * 0.50); c.lineTo(cx + h * 0.02, groundY - h * 0.56); c.lineTo(cx + h * 0.02, groundY - h * 0.44); c.closePath(); c.fill();
  c.fillStyle = '#ffd7bd';
  c.beginPath(); c.moveTo(cx - h * 0.10, groundY - h * 0.50); c.lineTo(cx - h * 0.035, groundY - h * 0.535); c.lineTo(cx - h * 0.035, groundY - h * 0.465); c.closePath(); c.fill();
  c.beginPath(); c.moveTo(cx + h * 0.10, groundY - h * 0.50); c.lineTo(cx + h * 0.035, groundY - h * 0.535); c.lineTo(cx + h * 0.035, groundY - h * 0.465); c.closePath(); c.fill();

  // stripes
  c.strokeStyle = darkOrange; c.lineWidth = h * 0.012;
  for (const dx of [-0.03, 0.0, 0.03]) {
    c.beginPath(); c.moveTo(cx + w * dx, groundY - h * 0.53); c.lineTo(cx + w * dx, groundY - h * 0.47); c.stroke();
  }

  // eyes
  c.fillStyle = '#28211a';
  c.beginPath(); c.ellipse(cx - h * 0.05, groundY - h * 0.415, h * 0.014, h * 0.02, 0, 0, Math.PI * 2); c.fill();
  c.beginPath(); c.ellipse(cx + h * 0.05, groundY - h * 0.415, h * 0.014, h * 0.02, 0, 0, Math.PI * 2); c.fill();

  // nose + mouth
  c.fillStyle = '#d97a55';
  c.beginPath(); c.moveTo(cx - h * 0.008, groundY - h * 0.39); c.lineTo(cx + h * 0.008, groundY - h * 0.39); c.lineTo(cx, groundY - h * 0.383); c.closePath(); c.fill();
  c.strokeStyle = '#7a4a2d'; c.lineWidth = h * 0.006;
  c.beginPath(); c.moveTo(cx, groundY - h * 0.383); c.quadraticCurveTo(cx - h * 0.02, groundY - h * 0.365, cx - h * 0.035, groundY - h * 0.375); c.stroke();
  c.beginPath(); c.moveTo(cx, groundY - h * 0.383); c.quadraticCurveTo(cx + h * 0.02, groundY - h * 0.365, cx + h * 0.035, groundY - h * 0.375); c.stroke();

  // whiskers
  c.strokeStyle = 'rgba(255,255,255,0.85)'; c.lineWidth = h * 0.004;
  for (const dy of [-0.005, 0.01, 0.025]) {
    c.beginPath(); c.moveTo(cx - h * 0.06, groundY - h * 0.40 + h * dy); c.lineTo(cx - h * 0.16, groundY - h * 0.395 + h * dy); c.stroke();
    c.beginPath(); c.moveTo(cx + h * 0.06, groundY - h * 0.40 + h * dy); c.lineTo(cx + h * 0.16, groundY - h * 0.395 + h * dy); c.stroke();
  }

  // paws
  c.fillStyle = orange;
  c.beginPath(); c.ellipse(cx - h * 0.07, groundY, h * 0.045, h * 0.03, 0, 0, Math.PI * 2); c.fill();
  c.beginPath(); c.ellipse(cx + h * 0.07, groundY, h * 0.045, h * 0.03, 0, 0, Math.PI * 2); c.fill();
}

// ---------- noise fields (deterministic per discrete step) ----------
const noiseCache = {};
function getNoiseImageData(w, h, seed) {
  const key = w + 'x' + h + '_' + seed;
  if (noiseCache[key]) return noiseCache[key];
  const rnd = mulberry32(seed * 2654435761 % 2147483647);
  const img = ctx.createImageData(w, h);
  const d = img.data;
  for (let i = 0; i < d.length; i += 4) {
    const base = 90 + rnd() * 140;
    const tint = (rnd() - 0.5) * 60;
    d[i] = clamp(base + tint * 0.6, 0, 255);
    d[i + 1] = clamp(base + tint * 0.3, 0, 255);
    d[i + 2] = clamp(base + tint, 0, 255);
    d[i + 3] = 255;
  }
  noiseCache[key] = img;
  return img;
}

const PANEL_W = 320, PANEL_H = 180; // internal render resolution (16:9)
const composeCanvas = document.createElement('canvas');
composeCanvas.width = PANEL_W; composeCanvas.height = PANEL_H;
const composeCtx = composeCanvas.getContext('2d');
const blendCache = {};
function composePanel(sceneId, noiseAmount, stepIndex) {
  const key = sceneId + '_' + stepIndex + '_' + Math.round(noiseAmount * 200);
  if (blendCache[key]) return blendCache[key];
  const target = getSceneImageData(sceneId, PANEL_W, PANEL_H);
  const noise = getNoiseImageData(PANEL_W, PANEL_H, stepIndex);
  const out = composeCtx.createImageData(PANEL_W, PANEL_H);
  const td = target.data, nd = noise.data, od = out.data;
  const a = noiseAmount;
  for (let i = 0; i < od.length; i += 4) {
    od[i] = td[i] * (1 - a) + nd[i] * a;
    od[i + 1] = td[i + 1] * (1 - a) + nd[i + 1] * a;
    od[i + 2] = td[i + 2] * (1 - a) + nd[i + 2] * a;
    od[i + 3] = 255;
  }
  blendCache[key] = out;
  return out;
}

// ---------- panel chrome ----------
const PANEL = { x: 400, y: 300, w: 1120, h: 630 };
function drawPanelFrame() {
  ctx.save();
  ctx.shadowColor = 'rgba(120,150,255,0.35)';
  ctx.shadowBlur = 40;
  ctx.fillStyle = '#05070f';
  roundRect(PANEL.x - 10, PANEL.y - 10, PANEL.w + 20, PANEL.h + 20, 22);
  ctx.fill();
  ctx.restore();

  ctx.save();
  ctx.strokeStyle = 'rgba(140,170,255,0.55)';
  ctx.lineWidth = 2;
  roundRect(PANEL.x - 10, PANEL.y - 10, PANEL.w + 20, PANEL.h + 20, 22);
  ctx.stroke();
  ctx.restore();
}
function roundRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function drawPanelImage(sceneId, noiseAmount, stepIndex, opacity) {
  const img = composePanel(sceneId, noiseAmount, stepIndex);
  composeCtx.putImageData(img, 0, 0);
  ctx.save();
  ctx.globalAlpha = opacity;
  roundRect(PANEL.x, PANEL.y, PANEL.w, PANEL.h, 14);
  ctx.clip();
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(composeCanvas, PANEL.x, PANEL.y, PANEL.w, PANEL.h);
  ctx.restore();
}

// ---------- text helpers ----------
function centerText(text, x, y, size, weight, color, alpha = 1, spacing = 0) {
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.fillStyle = color;
  ctx.font = `${weight} ${size}px ${FONT}`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  if (spacing) {
    let total = 0;
    for (const ch of text) total += ctx.measureText(ch).width + spacing;
    total -= spacing;
    let cx = x - total / 2;
    for (const ch of text) {
      const w = ctx.measureText(ch).width;
      ctx.fillText(ch, cx + w / 2, y);
      cx += w + spacing;
    }
  } else {
    ctx.fillText(text, x, y);
  }
  ctx.restore();
}

// ---------- stage header chrome (step chips + title) ----------
const STEP_LABELS = ['① 加噪声', '② 去噪生成', '③ 文字引导'];
function stageStepIndex(stage) {
  if (stage === 'intro') return -1;
  if (stage === 'forward') return 0;
  if (stage === 'reverse' || stage === 'reverse2') return 1;
  if (stage === 'condition') return 2;
  return -1;
}
function drawStepChips(activeIdx, alpha) {
  const cx = W / 2, y = 110;
  const gap = 60;
  const widths = STEP_LABELS.map(() => 300);
  const totalW = widths.reduce((a, b) => a + b, 0) + gap * (STEP_LABELS.length - 1);
  let x = cx - totalW / 2;
  ctx.save();
  ctx.globalAlpha = alpha;
  for (let i = 0; i < STEP_LABELS.length; i++) {
    const w = widths[i];
    const active = i === activeIdx;
    ctx.fillStyle = active ? 'rgba(120,150,255,0.22)' : 'rgba(255,255,255,0.05)';
    ctx.strokeStyle = active ? 'rgba(150,180,255,0.9)' : 'rgba(255,255,255,0.15)';
    ctx.lineWidth = 2;
    roundRect(x, y - 30, w, 60, 30);
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = active ? '#dfe8ff' : 'rgba(255,255,255,0.45)';
    ctx.font = `600 30px ${FONT}`;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(STEP_LABELS[i], x + w / 2, y + 2);
    x += w + gap;
  }
  ctx.restore();
}

// ---------- network icon (reverse stages) ----------
function drawNetworkIcon(x, y, s, t, alpha) {
  ctx.save();
  ctx.globalAlpha = alpha;
  const nodes = [
    [x, y - s * 0.55], [x - s * 0.5, y], [x + s * 0.5, y], [x, y + s * 0.55],
  ];
  ctx.strokeStyle = 'rgba(150,180,255,0.6)';
  ctx.lineWidth = 3;
  for (let i = 0; i < nodes.length; i++)
    for (let j = i + 1; j < nodes.length; j++) {
      ctx.beginPath(); ctx.moveTo(...nodes[i]); ctx.lineTo(...nodes[j]); ctx.stroke();
    }
  const pulse = 0.5 + 0.5 * Math.sin(t * 4);
  for (const [nx, ny] of nodes) {
    ctx.fillStyle = `rgba(150,190,255,${0.7 + 0.3 * pulse})`;
    ctx.beginPath(); ctx.arc(nx, ny, 10 + 4 * pulse, 0, Math.PI * 2); ctx.fill();
  }
  ctx.fillStyle = '#cfe0ff';
  ctx.font = `600 26px ${FONT}`;
  ctx.textAlign = 'center';
  ctx.fillText('AI', x, y + s * 0.95);
  ctx.restore();
}

function drawArrow(x1, y1, x2, y2, alpha, color = 'rgba(180,200,255,0.75)') {
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  const ang = Math.atan2(y2 - y1, x2 - x1);
  ctx.beginPath();
  ctx.moveTo(x2, y2);
  ctx.lineTo(x2 - 16 * Math.cos(ang - 0.4), y2 - 16 * Math.sin(ang - 0.4));
  ctx.lineTo(x2 - 16 * Math.cos(ang + 0.4), y2 - 16 * Math.sin(ang + 0.4));
  ctx.closePath(); ctx.fill();
  ctx.restore();
}

// ---------- main draw ----------
function drawFrame(t) {
  t = clamp(t, 0, TOTAL);
  drawBackground(t);
  const range = stageAt(t);
  const p = progressIn(range, t);
  const stepIdx = stageStepIndex(range.stage);

  if (range.stage !== 'intro' && range.stage !== 'outro') {
    drawStepChips(stepIdx, 1);
  }

  if (range.stage === 'intro') {
    const introP = clamp(t / 2.0, 0, 1);
    centerText('扩散模型', W / 2, H * 0.14, 100, 800, '#f2f5ff', smooth(introP), 14);
    const sub2P = clamp((t - 0.9) / 1.4, 0, 1);
    centerText('从一团噪声，到一张图片', W / 2, H * 0.225, 42, 500, '#a9bdff', smooth(sub2P));

    // preview panel fades in showing the clean target scene
    drawPanelFrame();
    const panelAlpha = smooth(clamp((t - 1.2) / 1.6, 0, 1));
    const scale = lerp(0.94, 1, smooth(clamp((t - 1.2) / 1.6, 0, 1)));
    ctx.save();
    ctx.translate(PANEL.x + PANEL.w / 2, PANEL.y + PANEL.h / 2);
    ctx.scale(scale, scale);
    ctx.translate(-(PANEL.x + PANEL.w / 2), -(PANEL.y + PANEL.h / 2));
    drawPanelImage('mountain', 0, 0, panelAlpha);
    ctx.restore();
    centerText('AI 最终要生成的画面', PANEL.x + PANEL.w / 2, PANEL.y + PANEL.h + 60, 32, 500, 'rgba(220,228,255,0.75)', panelAlpha);
  }

  else if (range.stage === 'forward') {
    drawPanelFrame();
    const noiseAmount = smooth(p);
    const stepIdx2 = Math.floor(p * 24);
    drawPanelImage('mountain', noiseAmount, stepIdx2, 1);
    centerText('前向扩散：给清晰图片逐步加噪声', W / 2, PANEL.y - 100, 40, 600, '#e6ecff', 1);
    centerText(`噪声强度 ${Math.round(noiseAmount * 100)}%`, PANEL.x + PANEL.w / 2, PANEL.y + PANEL.h + 60, 32, 500, 'rgba(220,228,255,0.75)', 1);
    drawNoiseBar(PANEL.x, PANEL.y + PANEL.h + 90, PANEL.w, noiseAmount);
  }

  else if (range.stage === 'reverse' || range.stage === 'reverse2') {
    // continuous denoise across reverse + reverse2
    const r1 = STAGES.find(s => s.stage === 'reverse');
    const r2 = STAGES.find(s => s.stage === 'reverse2');
    const combinedStart = r1.start, combinedEnd = r2.end;
    const cp = clamp((t - combinedStart) / (combinedEnd - combinedStart), 0, 1);
    const noiseAmount = 1 - smooth(cp);
    const totalSteps = 50;
    const stepIdx2 = Math.floor(cp * totalSteps);

    drawPanelFrame();
    drawPanelImage('mountain', noiseAmount, stepIdx2, 1);

    const title = range.stage === 'reverse'
      ? '反向去噪：从纯噪声开始生成'
      : '如同雕刻家，一点点去掉多余的部分';
    centerText(title, W / 2, PANEL.y - 100, 38, 600, '#e6ecff', 1);

    drawNetworkIcon(210, PANEL.y + PANEL.h / 2, 90, t, 1);
    drawArrow(300, PANEL.y + PANEL.h / 2, PANEL.x - 20, PANEL.y + PANEL.h / 2, 1);
    centerText('预测噪声', 210, PANEL.y + PANEL.h / 2 - 130, 26, 500, 'rgba(210,220,255,0.85)', 1);
    centerText('再减去它', 210, PANEL.y + PANEL.h + 110, 26, 500, 'rgba(210,220,255,0.85)', 1);

    centerText(`第 ${Math.min(stepIdx2 + 1, totalSteps)} / ${totalSteps} 步`, PANEL.x + PANEL.w / 2, PANEL.y + PANEL.h + 60, 32, 500, 'rgba(220,228,255,0.75)', 1);
    drawNoiseBar(PANEL.x, PANEL.y + PANEL.h + 90, PANEL.w, noiseAmount);
  }

  else if (range.stage === 'condition') {
    const noiseAmount = 1 - smooth(p);
    const totalSteps = 30;
    const stepIdx2 = Math.floor(p * totalSteps) + 200;
    drawPanelFrame();
    drawPanelImage('cat', noiseAmount, stepIdx2, 1);
    centerText('给一句文字描述，画面就朝它生成', W / 2, PANEL.y - 130, 36, 600, '#e6ecff', 1);

    const chipAlpha = smooth(clamp(p / 0.25, 0, 1));
    const chipY = PANEL.y - 65;
    ctx.save();
    ctx.globalAlpha = chipAlpha;
    ctx.fillStyle = 'rgba(232,133,58,0.18)';
    ctx.strokeStyle = 'rgba(232,133,58,0.9)';
    ctx.lineWidth = 2;
    const chipW = 420, chipH = 56;
    roundRect(W / 2 - chipW / 2, chipY - chipH / 2, chipW, chipH, 28);
    ctx.fill(); ctx.stroke();
    ctx.restore();
    centerText('提示词：一只坐着的橘猫', W / 2, chipY, 28, 600, '#ffd9ad', chipAlpha);
    drawArrow(W / 2, chipY + 30, W / 2, PANEL.y - 4, chipAlpha, 'rgba(232,133,58,0.85)');

    centerText(`噪声强度 ${Math.round(noiseAmount * 100)}%`, PANEL.x + PANEL.w / 2, PANEL.y + PANEL.h + 60, 32, 500, 'rgba(220,228,255,0.75)', 1);
    drawNoiseBar(PANEL.x, PANEL.y + PANEL.h + 90, PANEL.w, noiseAmount);
  }

  else if (range.stage === 'outro') {
    drawPanelFrame();
    const shrink = smooth(clamp((p - 0.55) / 0.35, 0, 1));
    const scale = lerp(1, 0.78, shrink);
    const alpha = lerp(1, 0.55, shrink);
    ctx.save();
    ctx.translate(PANEL.x + PANEL.w / 2, PANEL.y + PANEL.h / 2);
    ctx.scale(scale, scale);
    ctx.translate(-(PANEL.x + PANEL.w / 2), -(PANEL.y + PANEL.h / 2));
    drawPanelImage('cat', 0, 0, alpha);
    ctx.restore();

    const titleP = smooth(clamp((p - 0.45) / 0.4, 0, 1));
    centerText('扩散模型', W / 2, H * 0.135, 72, 800, '#f2f5ff', titleP, 10);
    centerText('由噪声，创造图像', W / 2, H * 0.205, 32, 500, '#a9bdff', titleP);

    const tagP = smooth(clamp((p - 0.75) / 0.25, 0, 1));
    centerText('科普动画 · 75s', W / 2, H * 0.90, 26, 500, 'rgba(220,228,255,0.6)', tagP, 2);
  }

  drawProgressBar(t / TOTAL);
}

function drawNoiseBar(x, y, w, amount) {
  ctx.save();
  roundRect(x, y, w, 14, 7);
  ctx.fillStyle = 'rgba(255,255,255,0.12)'; ctx.fill();
  roundRect(x, y, w * amount, 14, 7);
  const g = ctx.createLinearGradient(x, 0, x + w, 0);
  g.addColorStop(0, '#6c8cff'); g.addColorStop(1, '#c86cff');
  ctx.fillStyle = g; ctx.fill();
  ctx.restore();
}

function drawProgressBar(frac) {
  ctx.save();
  ctx.fillStyle = 'rgba(255,255,255,0.08)';
  ctx.fillRect(0, H - 6, W, 6);
  ctx.fillStyle = 'rgba(150,180,255,0.85)';
  ctx.fillRect(0, H - 6, W * clamp(frac, 0, 1), 6);
  ctx.restore();
}

window.drawFrame = drawFrame;
window.__ready = true;
