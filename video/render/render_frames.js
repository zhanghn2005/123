// Renders web/anim.html to a PNG frame sequence by deterministically calling
// drawFrame(t) for each frame time and screenshotting the canvas. Frame
// generation is time-decoupled from real-time animation playback, so output
// is identical no matter how fast/slow this machine renders.
const path = require('path');
const fs = require('fs');
const http = require('http');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const WEB_DIR = path.join(ROOT, 'web');
const FRAMES_DIR = path.join(ROOT, 'frames');
const TIMELINE = JSON.parse(fs.readFileSync(path.join(ROOT, 'script', 'timeline.json'), 'utf8'));

const FPS = 25;
const TOTAL = TIMELINE.total_duration;
const FRAME_COUNT = Math.round(TOTAL * FPS);

const MIME = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css' };

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const reqPath = req.url === '/' ? '/anim.html' : req.url;
      const filePath = path.join(WEB_DIR, reqPath);
      fs.readFile(filePath, (err, data) => {
        if (err) { res.writeHead(404); res.end('not found'); return; }
        const ext = path.extname(filePath);
        res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
        res.end(data);
      });
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

async function main() {
  fs.mkdirSync(FRAMES_DIR, { recursive: true });
  for (const f of fs.readdirSync(FRAMES_DIR)) fs.unlinkSync(path.join(FRAMES_DIR, f));

  const server = await startServer();
  const port = server.address().port;

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await page.goto(`http://127.0.0.1:${port}/anim.html`, { waitUntil: 'load' });
  await page.waitForFunction('window.__ready === true');

  console.log(`rendering ${FRAME_COUNT} frames @ ${FPS}fps (${TOTAL}s)`);
  const t0 = Date.now();
  for (let i = 0; i < FRAME_COUNT; i++) {
    const t = i / FPS;
    await page.evaluate((tt) => window.drawFrame(tt), t);
    const buf = await page.screenshot({ type: 'png' });
    fs.writeFileSync(path.join(FRAMES_DIR, `frame_${String(i).padStart(5, '0')}.png`), buf);
    if (i % 100 === 0 || i === FRAME_COUNT - 1) {
      const elapsed = (Date.now() - t0) / 1000;
      console.log(`  frame ${i}/${FRAME_COUNT}  (${elapsed.toFixed(1)}s elapsed)`);
    }
  }

  await browser.close();
  server.close();
  console.log(`done. frames in ${FRAMES_DIR}`);
  console.log(`FPS=${FPS} FRAME_COUNT=${FRAME_COUNT}`);
}

main().catch((e) => { console.error(e); process.exit(1); });
