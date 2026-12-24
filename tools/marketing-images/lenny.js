'use strict';

// The online demo with its control bar, for the README's "Borrow Lenny" picture. Serves frontend/ itself, the way the public site does.
//   node tools/marketing-images/lenny.js      writes out/shots/lenny-light.png
const fs = require('fs');
const http = require('http');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..', '..', 'frontend');
const OUT = path.join(__dirname, 'out', 'shots');
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2'
};

const server = http.createServer((req, res) => {
  const file = path.join(
    ROOT,
    decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/\/$/, '/index.html')
  );
  if (!file.startsWith(ROOT) || !fs.existsSync(file)) return res.writeHead(404).end();
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});

(async () => {
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const browser = await chromium.launch(
    process.env.DEJAVU_BROWSER
      ? { executablePath: process.env.DEJAVU_BROWSER, args: ['--no-sandbox'] }
      : {}
  );

  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 768 },
      deviceScaleFactor: 2.5
    });
    await page.goto(`http://127.0.0.1:${server.address().port}/?demo&nowelcome#/printer`);
    await page.waitForSelector('#demo-deck', { timeout: 30000 });
    await page.mouse.move(900, 500);
    await page.waitForTimeout(7000);
    fs.mkdirSync(OUT, { recursive: true });
    await page.screenshot({ path: path.join(OUT, 'lenny-light.png') });
    console.log('saved lenny-light.png');
  } finally {
    await browser.close();
    server.close();
  }
})().catch(error => {
  console.error('The demo picture failed: ' + error.message);
  process.exit(1);
});
