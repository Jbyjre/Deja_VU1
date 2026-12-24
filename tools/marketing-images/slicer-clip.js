#!/usr/bin/env node
/* Records the product page's short slicer clip (frontend/media/slicer.webm and .mp4): the online demo's Slicer turning a Benchy, painting it, slicing it and
 * drawing it layer by layer. Every frame is a real picture of the app, taken one after another, so a slow computer makes the same clip as a fast one.
 *
 *   node tools/marketing-images/slicer-clip.js            the clip (about two minutes)
 *   node tools/marketing-images/slicer-clip.js --test     six frames, to look at first */
const fs = require('fs'),
  http = require('http'),
  os = require('os'),
  path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright');
const FRONT = path.resolve(__dirname, '../../frontend'),
  test = process.argv.includes('--test'),
  FPS = 25,
  OUT = fs.mkdtempSync(path.join(os.tmpdir(), 'slicer-clip-'));
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.jpg': 'image/jpeg'
};
const server = http.createServer((req, res) => {
  const file = path.join(
    FRONT,
    decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/\/$/, '/index.html')
  );
  if (!file.startsWith(FRONT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.writeHead(404).end();
    return;
  }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});
const wait = ms => new Promise(done => setTimeout(done, ms)),
  ease = u => (u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2);
const HIDE = '#link-orb, .orb-dock, .strip, .toast, #sl-engine-btn { display: none !important }'; // no demo label in the clip

(async () => {
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const browser = await chromium.launch({
    args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--ignore-gpu-blocklist']
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 810 } });

  page.on('pageerror', e => console.error('page:', e.message));
  await page.goto(`http://127.0.0.1:${server.address().port}/?demo&only=slicer&nointro#/slice`);
  await page.addStyleTag({ content: HIDE });
  await page.waitForFunction(
    () => window.SL && SL.state && SL.state.model && SL.state.model.objects.length && SL.state.view,
    null,
    { timeout: 30000 }
  );
  await wait(3500);
  await page.mouse.move(720, 790);
  let n = 0;

  const frame = async () => {
    await page.screenshot({
      path: path.join(OUT, `${String(n++).padStart(4, '0')}.jpg`),
      type: 'jpeg',
      quality: 92
    });
  };

  /* seconds of frames, `move(u)` runs in the page before each one */
  const run = async (seconds, move, arg) => {
    const count = Math.round(seconds * FPS),
      list = test ? [count - 1] : [...Array(count).keys()];
    for (const i of list) {
      await page.evaluate(move, { u: ease((i + 1) / count), arg });
      await frame();
    }
  };

  // Turn the boat.
  const from = await page.evaluate(() => {
    const v = SL.state.view;
    return { yaw: v.yaw, pitch: v.pitch, dist: v.dist };
  });

  await run(
    2.2,
    ({ u, arg }) => {
      const v = SL.state.view;
      v.yaw = arg.yaw + u * 1.15;
      v.pitch = arg.pitch - u * 0.22;
      v.dist = arg.dist * (1 - 0.3 * u);
      v.draw();
    },
    from
  );

  // Slice it: the app's own button and its own preview.
  await page.evaluate(() => {
    SL.preview.slicePlate();
  });
  await page.waitForFunction(() => SL.state.slice.state === 'done', null, { timeout: 60000 });
  await wait(2500);
  const at = await page.evaluate(() => {
    const v = SL.state.view;
    v.cancelAnimation && v.cancelAnimation();
    return { yaw: v.yaw, pitch: v.pitch, dist: v.dist, layers: SL.path.state.data.layers.length };
  });

  await run(
    4.6,
    ({ u, arg }) => {
      const v = SL.state.view;
      v.yaw = arg.yaw + u * 0.8;
      v.dist = arg.dist * (1 - 0.28 * u);
      SL.path.state.setLayers(1, Math.max(2, Math.round(arg.layers * u)));
      v.draw();
    },
    at
  );
  await run(0.8, ({ u }) => {
    SL.state.view.yaw += 0.004 * (1 - u);
    SL.state.view.draw();
  });
  await browser.close();
  server.close();
  console.log(n, 'frames in', OUT);
  if (test) return;

  const to = path.join(FRONT, 'media'),
    ff = args =>
      execFileSync('ffmpeg', [
        '-v',
        'error',
        '-y',
        '-framerate',
        String(FPS),
        '-i',
        path.join(OUT, '%04d.jpg'),
        ...args
      ]);

  ff([
    '-vf',
    'scale=1280:-2:flags=lanczos',
    '-c:v',
    'libx264',
    '-preset',
    'slow',
    '-crf',
    '25',
    '-pix_fmt',
    'yuv420p',
    '-movflags',
    '+faststart',
    path.join(to, 'slicer.mp4')
  ]);

  ff([
    '-vf',
    'scale=1280:-2:flags=lanczos',
    '-c:v',
    'libvpx-vp9',
    '-crf',
    '36',
    '-b:v',
    '0',
    '-row-mt',
    '1',
    path.join(to, 'slicer.webm')
  ]);

  ff([
    '-frames:v',
    '1',
    '-vf',
    'scale=1280:-2:flags=lanczos',
    '-quality',
    '82',
    path.join(to, 'slicer.webp')
  ]); // the clip's first frame, shown before it plays
  for (const f of ['slicer.mp4', 'slicer.webm', 'slicer.webp'])
    console.log(f, Math.round(fs.statSync(path.join(to, f)).size / 1024), 'KB');
  fs.rmSync(OUT, { recursive: true });
})().catch(e => {
  console.error(e);
  process.exit(1);
});
