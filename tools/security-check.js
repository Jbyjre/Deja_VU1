#!/usr/bin/env node
/*
 * Settings, Security in a real browser: the three choices, the readouts, where the app can be reached, the paired devices, the list of
 * what other devices did, the restart notice and what protects it. It seeds a paired device, commands from "another device" and three
 * kinds of refusal through the real server (a Host label stands in for another device, as in tests/test_device_lock.py), then drives the
 * card: switches the choice, accepts the confirmation, checks that the server really turns another device away, unpairs every device,
 * clears the list, and measures the words' contrast (against the room's own gradient) and sideways scrolling in light, dark and
 * phone width. Needs Node, Playwright for Node and a Chromium. Add --shots <folder> for pictures of the card.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const shotsAt = args.indexOf('--shots') >= 0 ? args[args.indexOf('--shots') + 1] : null;
if (shotsAt) fs.mkdirSync(shotsAt, { recursive: true });
const failures = [];

const check = (ok, text) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`);
  if (!ok) failures.push(text);
};

const sleep = ms => new Promise(r => setTimeout(r, ms));
const PHONE =
  'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36';

const freePort = () =>
  new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });

// One request to the real server. `host` is the Host label: localhost is this computer, anything else another device.
const call = (port, method, route, { host = 'localhost', body, headers = {} } = {}) =>
  new Promise((resolve, reject) => {
    const data = body === undefined ? null : JSON.stringify(body);
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method,
        headers: {
          Host: `${host}:${port}`,
          'User-Agent': host === 'localhost' ? 'check' : PHONE,
          ...(data
            ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) }
            : {}),
          ...headers
        }
      },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json = null;
          try {
            json = JSON.parse(text);
          } catch (e) {
            /* not JSON */
          }

          resolve({ status: res.statusCode, json, text, headers: res.headers });
        });
      }
    );

    req.on('error', reject);
    if (data) req.write(data);
    req.end();
  });

// Press something the way a person does: with it in the middle of the screen, not flush against an edge.
const press = async (page, selector) => {
  await page
    .locator(selector)
    .first()
    .evaluate(el => el.scrollIntoView({ block: 'center' }));
  await page.waitForTimeout(120);
  await page.locator(selector).first().click();
};

async function seed(port) {
  await call(port, 'POST', '/api/pairing/mode', { body: { mode: 'anyone' } });
  await call(port, 'POST', '/api/pairing/devices/revoke-all', { body: {} });
  await call(port, 'POST', '/api/security/log/clear', { body: {} });
  const code = (await call(port, 'POST', '/api/pairing/code', { body: {} })).json.code;
  const paired = await call(port, 'POST', '/api/pairing/redeem', {
    host: '192.168.1.33',
    body: { code, device_name: 'Kitchen tablet' }
  });
  const cookie = String(paired.headers['set-cookie'] || '').split(';')[0];

  await call(port, 'POST', '/api/notifications/test', {
    host: '192.168.1.33',
    body: {},
    headers: { Cookie: cookie }
  });
  await call(port, 'GET', '/api/printer?demo=1', { host: 'printer.example.com' });
  await call(port, 'POST', '/api/pairing/lock', {
    body: { on: false },
    headers: { Origin: 'https://evil.example' }
  });
  await sleep(400);
}

async function main() {
  if (args.includes('--probe')) {
    try {
      const b = await chromium.launch({ args: ['--no-sandbox'] });
      await b.close();
      process.exit(0);
    } catch (e) {
      process.exit(1);
    }
  }

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-security-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  const base = 'http://localhost:' + port;
  let up = false;

  for (let i = 0; i < 100 && !up; i++) {
    try {
      up = (await call(port, 'GET', '/api/health')).status === 200;
    } catch (e) {
      await sleep(200);
    }
  }

  if (!up) {
    server.kill();
    throw new Error('the server did not answer');
  }
  const browser = await chromium.launch({ args: ['--no-sandbox'] });

  try {
    const errors = [];
    for (const [width, label, theme] of [
      [1366, 'desktop', 'light'],
      [390, 'phone', 'light'],
      [1366, 'dark desktop', 'dark'],
      [390, 'dark phone', 'dark']
    ]) {
      await seed(port);
      const context = await browser.newContext({
        viewport: { width, height: width > 500 ? 900 : 844 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block'
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      const seen = [],
        modeCalls = [];

      page.on('response', r => {
        if (r.url().includes('/api/pairing/mode')) modeCalls.push(r.status());
      });
      page.on('request', r => {
        if (r.url().includes('/api/pairing/mode')) modeCalls.push('sent ' + r.postData());
      });
      page.on('console', m => {
        if (m.type() === 'warning' || m.type() === 'error') seen.push(m.text().slice(0, 160));
      });
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      await page.goto(base + '/?nointro#/settings', { waitUntil: 'load' });
      await page
        .locator('#tab-modules .set-groups')
        .first()
        .waitFor({ state: 'visible', timeout: 30000 });
      await page.mouse.move(Math.round(width / 2), 450);
      await page
        .locator('#tab-modules .set-groups button', { hasText: 'Security' })
        .first()
        .click({ timeout: 30000 });
      await page.locator('#sec-now > div').first().waitFor({ state: 'visible', timeout: 20000 });
      const text = sel => page.locator(sel).innerText();

      // The card says what the server holds.
      check(
        (await page.locator('.sec-choice input').evaluateAll(a => a.map(i => i.checked))).join() ===
          'true,false,false',
        `${label}: "any device" is the chosen row`
      );
      check(
        /Kitchen tablet/.test(await text('#sec-paired-text')),
        `${label}: the paired device is named`
      );
      const rows = await page.locator('#sec-recent .sec-row').allInnerTexts();

      check(
        rows.some(
          r => /Done|Refused/.test(r) && /notifications\/test/.test(r) && /Kitchen tablet/.test(r)
        ),
        `${label}: a command from the paired device is listed with its name and result`
      );
      check(
        rows.some(r => /Came from another website/.test(r)),
        `${label}: a request from another website is listed as turned away`
      );
      check(
        rows.some(r => /does not answer to/.test(r)),
        `${label}: a name the dashboard does not answer to is listed`
      );
      check(
        /2 turned away/.test(await text('#sec-now')),
        `${label}: the last-24-hours readout counts the refusals`
      );
      check(
        (await page.locator('#sec-reach li').first().innerText()).includes('localhost'),
        `${label}: this computer's address is first under "where it can be reached"`
      );
      check(
        (await page.locator('#sec-unpair-all').isVisible()) &&
          (await page.locator('#sec-clear').isVisible()),
        `${label}: this computer is offered Unpair all and Clear`
      );
      check(
        !(await page.locator('#sec-restart').isVisible()),
        `${label}: no restart notice while the choice and the port agree`
      );
      const details = page.locator('.sec-guards');

      await details.locator('summary').click();
      check(
        (await page.locator('#sec-guards li').count()) >= 8 &&
          (await page.locator('#sec-guards li.is-gap').count()) === 2,
        `${label}: what protects it lists the guards and two honest gaps`
      );
      check(
        /script-src 'self'/.test(await text('#sec-headers')),
        `${label}: the page policy is shown as the server sends it`
      );
      if (shotsAt)
        await page
          .locator('#security-card')
          .screenshot({ path: path.join(shotsAt, `security-${label.replace(/ /g, '-')}.png`) });

      // Switching, with the server as the judge.
      // A press with the real mouse must not move the screen under the pointer (it did: a focus handler centred the whole scroll area, so
      // the release landed elsewhere and the click was lost). Measured with the row in the middle of the screen.
      await page
        .locator('.sec-choice[data-mode="paired"]')
        .evaluate(el => el.scrollIntoView({ block: 'center' }));
      await page.waitForTimeout(150);
      const rowBox = await page.locator('.sec-choice[data-mode="paired"]').boundingBox();

      await page.mouse.move(rowBox.x + rowBox.width / 2, rowBox.y + rowBox.height / 2);
      await page.mouse.down();
      await page.waitForTimeout(80);
      const movedBy = Math.abs(
        (await page.locator('.sec-choice[data-mode="paired"]').boundingBox()).y - rowBox.y
      );

      await page.mouse.up();
      check(
        movedBy < 1,
        `${label}: pressing a row does not move the screen under the pointer (moved ${movedBy.toFixed(1)} px)`
      );
      await page
        .waitForFunction(
          () =>
            /Only this computer and the devices you paired/.test(
              document.getElementById('sec-sub').textContent
            ),
          null,
          { timeout: 10000 }
        )
        .catch(async e => {
          console.log(
            '  (stalled) sub:',
            await text('#sec-sub'),
            '| note:',
            await text('#sec-note'),
            '| checked:',
            await page
              .locator('.sec-choice input')
              .evaluateAll(a => a.map(i => `${i.checked}/${i.disabled}`))
              .catch(() => '?'),
            '| server mode:',
            JSON.stringify((await call(port, 'GET', '/api/security')).json.mode),
            '| mode calls:',
            JSON.stringify(modeCalls),
            '| console:',
            JSON.stringify(seen.slice(-4))
          );
          throw e;
        });

      check(
        (await call(port, 'GET', '/api/security')).json.mode === 'paired',
        `${label}: choosing paired devices is what the server holds`
      );
      check(
        (await call(port, 'GET', '/api/printer?demo=1', { host: '192.168.1.99' })).status === 401,
        `${label}: an unpaired device is now asked for a code`
      );
      page.once('dialog', d => d.accept());
      await press(page, '.sec-choice[data-mode="this_computer"]');
      await page.locator('#sec-restart').waitFor({ state: 'visible', timeout: 10000 });
      const only = await call(port, 'GET', '/api/printer?demo=1', { host: '192.168.1.99' });

      check(
        only.status === 403 && only.json.this_computer_only === true,
        `${label}: only this computer turns another device away at once`
      );
      check(
        (await call(port, 'GET', '/', { host: '192.168.1.99' })).status === 403,
        `${label}: another device is not even handed the page`
      );
      check(
        /closes when Deja Vu1 restarts/.test(await text('#sec-restart-text')),
        `${label}: the restart notice says the port closes at the next start`
      );
      check(
        (await text('#sec-reach')).split('\n').length <= 2,
        `${label}: only this computer's address is listed now`
      );
      await press(page, '.sec-choice[data-mode="anyone"]');
      await page.waitForFunction(
        () => /Any device on your network/.test(document.getElementById('sec-sub').textContent),
        null,
        { timeout: 10000 }
      );
      check(
        (await call(port, 'GET', '/api/printer?demo=1', { host: '192.168.1.99' })).status === 200,
        `${label}: switching back lets every device in again`
      );

      // Keyboard: a radio can be reached and has a visible ring.
      await page.locator('.sec-choice[data-mode="anyone"] input').focus();
      check(
        await page.evaluate(
          () => document.activeElement && document.activeElement.name === 'sec-mode'
        ),
        `${label}: the choices can be reached by keyboard`
      );

      // Unpair all, Clear.
      page.once('dialog', d => d.accept());
      await press(page, '#sec-unpair-all');
      await page.waitForFunction(
        () => /No device is paired/.test(document.getElementById('sec-paired-text').textContent),
        null,
        { timeout: 10000 }
      );
      check(
        (await call(port, 'GET', '/api/security')).json.devices.length === 0,
        `${label}: Unpair all leaves no device`
      );
      await press(page, '#sec-clear');
      await page.waitForFunction(
        () => document.querySelectorAll('#sec-recent .sec-row').length === 0,
        null,
        { timeout: 10000 }
      );
      check(
        (await call(port, 'GET', '/api/security')).json.recent.length === 0,
        `${label}: Clear empties the list`
      );

      // Forget all keys: another device cannot press it, a cancelled question changes nothing, the real press removes the
      // paired device and lists what went, and the key is gone from the server's own answer too.
      await seed(port);
      await page.evaluate(() => window.SecurityCard.load());
      await page.locator('#sec-forget').waitFor({ state: 'visible', timeout: 10000 });
      check(
        (
          await call(port, 'POST', '/api/security/forget-keys', {
            host: '192.168.1.33',
            body: { confirm: true }
          })
        ).status === 403,
        `${label}: another device cannot press Forget all keys`
      );
      check(
        (await call(port, 'POST', '/api/security/forget-keys', { body: {} })).status === 400,
        `${label}: the server wants the second press too`
      );
      page.once('dialog', d => d.dismiss());
      await press(page, '#sec-forget');
      await sleep(400);
      check(
        (await call(port, 'GET', '/api/security')).json.devices.length === 1,
        `${label}: cancelling the question forgets nothing`
      );
      page.once('dialog', d => d.accept());
      await press(page, '#sec-forget');
      await page.locator('#sec-forgot li').first().waitFor({ state: 'visible', timeout: 10000 });
      check(
        /paired devices\s*1/i.test(await text('#sec-forgot')),
        `${label}: it says what it removed (${(await text('#sec-forgot')).replace(/\s+/g, ' ')})`
      );
      check(
        (await call(port, 'GET', '/api/security')).json.devices.length === 0,
        `${label}: Forget all keys unpaired the device`
      );
      check(
        await page.locator('#sec-forget').isVisible(),
        `${label}: the button stays for the next time`
      );

      // Readable words and nothing sideways.
      await seed(port);
      await press(page, '.sec-choice[data-mode="anyone"]');
      await page.evaluate(() => window.SecurityCard.load());
      await page
        .locator('#sec-recent .sec-row')
        .first()
        .waitFor({ state: 'visible', timeout: 10000 });
      const contrast = await page.evaluate(() => {
        const px = css => {
          const c = document.createElement('canvas');
          c.width = c.height = 1;
          const g = c.getContext('2d', { willReadFrequently: true });
          g.clearRect(0, 0, 1, 1);
          g.fillStyle = css;
          g.fillRect(0, 0, 1, 1);
          return [...g.getImageData(0, 0, 1, 1).data];
        };

        const lum = ([r, g, b]) =>
          [r, g, b]
            .map(v => {
              v /= 255;
              return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
            })
            .reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);

        const room = () => {
          const toks =
            getComputedStyle(document.body).backgroundImage.match(
              /(?:oklch|oklab|rgba?|color|hsla?)\([^)]*\)|#[0-9a-f]{3,8}/gi
            ) || [];
          const cs = toks
            .map(t => px(t))
            .filter(c => c[3] >= 250)
            .map(c => c.slice(0, 3));
          return cs.length ? cs : [[255, 255, 255]];
        };

        const solids = el => {
          const layers = [];
          let base = null;

          for (let e = el; e; e = e.parentElement) {
            const c = px(getComputedStyle(e).backgroundColor);
            if (c[3] === 0) continue;
            if (c[3] >= 250) {
              base = c.slice(0, 3);
              break;
            }
            layers.push(c);
          }

          return (base ? [base] : room()).map(b => {
            let out = b.slice();
            for (const c of layers.slice().reverse()) {
              const a = c[3] / 255;
              out = out.map((v, i) => c[i] * a + v * (1 - a));
            }
            return out;
          });
        };

        const ratio = el => {
          const a = lum(px(getComputedStyle(el).color));
          return Math.min(
            ...solids(el).map(b => {
              const l = lum(b);
              return Math.round(((Math.max(a, l) + 0.05) / (Math.min(a, l) + 0.05)) * 100) / 100;
            })
          );
        };

        const one = sel => document.querySelector(sel);

        return {
          choice: ratio(one('.sec-choice b')),
          why: ratio(one('.sec-why')),
          key: ratio(one('.sec-now dt')),
          value: ratio(one('.sec-now dd')),
          reach: ratio(one('.sec-reach li')),
          who: ratio(one('.sec-row b')),
          route: ratio(one('.sec-row code')),
          result: ratio(one('.sec-result')),
          guard: ratio(one('.sec-guards li')),
          header: ratio(one('.sec-guards dd')),
          link: ratio(one('.sec-paired a')),
          docs: ratio(one('.sec-guards a')),
          forgot: ratio(one('.sec-forgot b')),
          keys: ratio(one('#sec-keys-text'))
        };
      });

      check(
        Object.values(contrast).every(v => v >= 4.5),
        `${label}: the words are readable (contrast ${JSON.stringify(contrast)}; 4.5 needed)`
      );
      check(
        (await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0,
        `${label}: no sideways scroll`
      );
      const wide = await page.evaluate(() => {
        const card = document.getElementById('security-card').getBoundingClientRect();
        return [...document.querySelectorAll('#security-card *')].filter(
          e => e.offsetParent && e.getBoundingClientRect().right > card.right + 1
        ).length;
      });
      const narrowest = await page.evaluate(() =>
        Math.min(
          ...[...document.querySelectorAll('#sec-recent .sec-row > span:nth-of-type(1)')].map(
            e => e.getBoundingClientRect().width
          )
        )
      );

      check(
        narrowest >= 150,
        `${label}: the words beside each result keep a readable width (narrowest ${Math.round(narrowest)} px)`
      );
      check(wide === 0, `${label}: nothing inside the card is wider than the card (${wide})`);
      check(
        !seen.some(m => /Permissions-Policy|Content Security Policy|Refused to/.test(m)),
        `${label}: the browser raised no warning about the page's own headers` +
          (seen.length ? ' (' + seen.slice(0, 2).join(' | ') + ')' : '')
      );
      await context.close();
    }

    check(
      errors.length === 0,
      'no script errors' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : '')
    );
  } finally {
    await call(port, 'POST', '/api/pairing/mode', { body: { mode: 'anyone' } }).catch(() => {});
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll security checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});
