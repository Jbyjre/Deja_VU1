#!/usr/bin/env node
/* Records the four card animations at the top of the product page (frontend/welcome-reel.js) as looping pictures for the README, where
 * nothing can be pressed: docs/img/readme/<card>.avif. The page's own clock is stepped frame by frame, so a slow computer makes the same
 * pictures as a fast one. It also takes the README's still of the finished phone stand (docs/img/readme/part.jpg). It needs Node with
 * Playwright, a Chromium and ffmpeg.
 *
 *   node tools/marketing-images/readme-loops.js              everything (about five minutes)
 *   node tools/marketing-images/readme-loops.js ai part      only these
 *   node tools/marketing-images/readme-loops.js --test       three frames of each as PNGs, to look at first */
const fs = require('fs'),
  http = require('http'),
  os = require('os'),
  path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '../..'),
  FRONT = path.join(ROOT, 'frontend'),
  OUT = path.join(ROOT, 'docs/img/readme');
const FPS = 12,
  WIDTH = 720,
  HOLD = 1.5; // seconds the last picture stays before it starts again
const SECONDS = { checker: 10.4, ai: 11.4, screen: 11.6, slicer: 11.2 }; // the lengths in welcome-reel.js
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm'
};

const args = process.argv.slice(2),
  test = args.includes('--test'),
  wanted = args.filter(a => !a.startsWith('--'));
const NAMES = [...Object.keys(SECONDS), 'part'];
const unknown = wanted.filter(id => !NAMES.includes(id));

if (unknown.length) {
  console.error(`Nothing is called ${unknown.join(', ')}. Names: ${NAMES.join(', ')}`);
  process.exit(1);
}

// Videos are read in pieces, so the server answers a Range header.
const server = http.createServer((req, res) => {
  const file = path.join(
    FRONT,
    decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/\/$/, '/welcome.html')
  );
  if (!file.startsWith(FRONT + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory())
    return void res.writeHead(404).end();
  const size = fs.statSync(file).size,
    range = /bytes=(\d+)-(\d*)/.exec(req.headers.range || '');
  const from = range ? +range[1] : 0,
    to = range && range[2] ? +range[2] : size - 1;

  res.writeHead(range ? 206 : 200, {
    'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream',
    'Accept-Ranges': 'bytes',
    'Content-Length': to - from + 1,
    ...(range ? { 'Content-Range': `bytes ${from}-${to}/${size}` } : {})
  });

  fs.createReadStream(file, { start: from, end: to }).pipe(res);
});

// The stand the page builds when someone presses "Watch it get made", once it is finished. The buttons are hidden: a picture can't be pressed.
async function still(browser, address, work) {
  const page = await browser.newPage({
    viewport: { width: 1366, height: 900 },
    deviceScaleFactor: 2
  });
  await page.goto(address, { waitUntil: 'load' });
  const press = page.locator('#part .part-go');

  await press.scrollIntoViewIfNeeded();
  await press.click();
  await page.locator('#part .part-ask button').first().waitFor({ timeout: 40000 });
  await page.waitForTimeout(1500);
  await page.addStyleTag({
    content: '#part .part-ask, #part .part-go, #part .part-hint { display: none !important }'
  });
  await page.waitForTimeout(300);
  const png = path.join(work, 'part.png');

  await page.evaluate(() =>
    document.querySelector('#part').scrollIntoView({ block: 'center', behavior: 'instant' })
  );
  const box = await page.locator('#part').boundingBox(),
    edge = 18; // a little of the page around it, so nothing touches the border

  await page.screenshot({
    path: png,
    clip: {
      x: box.x - edge,
      y: box.y - edge,
      width: box.width + 2 * edge,
      height: box.height + 2 * edge
    }
  });

  await page.close();

  return png;
}

(async () => {
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const browser = await chromium.launch({
    args: [
      '--no-sandbox',
      '--use-gl=angle',
      '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--autoplay-policy=no-user-gesture-required'
    ]
  });
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'readme-loops-'));

  try {
    const address = `http://127.0.0.1:${server.address().port}/welcome.html`;
    for (const id of wanted.length ? wanted : NAMES) {
      if (id === 'part') {
        const png = await still(browser, address, work);
        if (test) {
          console.log('part test picture', png);
          continue;
        }
        fs.mkdirSync(OUT, { recursive: true });
        const to = path.join(OUT, 'part.jpg');

        execFileSync('ffmpeg', [
          '-v',
          'error',
          '-y',
          '-i',
          png,
          '-vf',
          'scale=1600:-2:flags=lanczos',
          '-q:v',
          '3',
          to
        ]);

        console.log('part.jpg', Math.round(fs.statSync(to).size / 1024), 'KB');
        continue;
      }

      const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
      const errors = [];

      page.on('pageerror', e => errors.push(e.message));
      await page.goto(address, { waitUntil: 'load' });
      await page.evaluate(name => Reel.open(name), id);
      await page.waitForTimeout(1200);
      const stage = page.locator('.reel-stage'),
        dir = path.join(work, id),
        seconds = SECONDS[id];

      fs.mkdirSync(dir);
      const times = test
        ? [1, seconds / 2, seconds - 0.5]
        : Array.from({ length: Math.round(seconds * FPS) }, (_, i) => i / FPS);
      let n = 0;

      for (const t of times) {
        await page.evaluate(
          async ([t, id]) => {
            Reel.seek(t);

            // A stopped card does not play its video, so its frame is put where the clock is.
            const video =
              id === 'screen' || id === 'slicer'
                ? document.querySelector(`.rs[data-rs="${id}"] video`)
                : null;
            const at = id === 'screen' ? t - 7.3 : Math.min(t, 7.55);

            if (video && at >= 0 && video.readyState && Math.abs(video.currentTime - at) > 0.02) {
              await new Promise(done => {
                video.onseeked = done;
                video.currentTime = at;
                setTimeout(done, 1500);
              });
            }

            await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
          },
          [t, id]
        );
        await stage.screenshot({ path: path.join(dir, `${String(n++).padStart(4, '0')}.png`) });
      }

      await page.close();
      if (errors.length) throw new Error(`${id}: the page reported ${errors[0]}`);
      if (test) {
        console.log(id, 'test frames in', dir);
        continue;
      }
      fs.mkdirSync(OUT, { recursive: true });
      const to = path.join(OUT, `${id}.avif`);

      execFileSync('ffmpeg', [
        '-v',
        'error',
        '-y',
        '-framerate',
        String(FPS),
        '-i',
        path.join(dir, '%04d.png'),
        '-vf',
        `tpad=stop_mode=clone:stop_duration=${HOLD},scale=${WIDTH}:-2:flags=lanczos,format=yuv420p`,
        '-c:v',
        'libsvtav1',
        '-preset',
        '5',
        '-crf',
        '34',
        '-svtav1-params',
        'tune=0',
        '-loop',
        '0',
        to
      ]);

      console.log(`${id}.avif`, n, 'frames', Math.round(fs.statSync(to).size / 1024), 'KB');
    }
  } finally {
    await browser.close();
    server.close();
    if (!test) fs.rmSync(work, { recursive: true, force: true });
  }
})().catch(e => {
  console.error(e.message);
  process.exit(1);
});
