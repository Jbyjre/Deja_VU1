#!/usr/bin/env node
// Takes the clean, raw screenshots every marketing picture starts from.
//
//   node tools/marketing-images/shots.js                 every shot, dark and light
//   node tools/marketing-images/shots.js --only slicer   one shot (comma list)
//   node tools/marketing-images/shots.js --theme dark    one theme
//   node tools/marketing-images/shots.js --force         take it again even if the file exists
//
// The app runs on its sample printers, renamed in memory (app_for_pictures.py), with the words "demo", "simulated" and
// "practice" hidden and the camera pictures left out, so a picture looks like the app does when a printer is connected.
// Desktop shots are 1440 x 900 at two pixels per point; phone shots are 390 x 844 at two. Files go to out/shots/.
const fs = require('fs');
const path = require('path');
const L = require('./lib.js');

const out = path.join(__dirname, 'out', 'shots');

const arg = name => {
  const i = process.argv.indexOf('--' + name);
  return i < 0
    ? null
    : process.argv[i + 1] && !process.argv[i + 1].startsWith('--')
      ? process.argv[i + 1]
      : true;
};

const only = arg('only') && arg('only') !== true ? String(arg('only')).split(',') : null;
const themes = arg('theme') && arg('theme') !== true ? [arg('theme')] : ['dark', 'light'];
const force = !!arg('force');
const port = Number(arg('port')) || 8795;

// Buttons that float over a screen and are not what a picture is about.
const quiet = '#ai-launch,.tester-note,#tester-note-btn{display:none!important}';

const DESKTOP = { width: 1440, height: 900 };
const PHONE = { width: 390, height: 844 };

// Each shot: a name, the screen size, and what to do on the page before the picture. `clip` names an element to cut out.
const SHOTS = [
  {
    name: 'overview',
    run: async page => {
      await L.showTab(page, 'overview', 3500);
    }
  },
  {
    name: 'fleet',
    run: async page => {
      await L.showTab(page, 'fleet', 3000);
      await page.addStyleTag({ content: '.fc-pictures,#fleet-live-badge{display:none!important}' });
    }
  },
  {
    name: 'twin',
    run: async page => {
      await L.showTab(page, 'control', 2500);
      await page.evaluate(() => {
        const card = document.getElementById('twin-card');
        window.scrollTo(0, card.getBoundingClientRect().top + window.scrollY - 24);
      });
      await L.wait(4500);
    }
  },
  {
    // The twin on a tall window, the shape the product page uses (1010 by 1392 points).
    name: 'twin-card',
    run: async page => {
      await page.setViewportSize({ width: 1010, height: 1392 });
      await L.showTab(page, 'control', 2500);
      await L.wait(4500);
    },
    after: async page => page.setViewportSize({ width: 1440, height: 900 })
  },
  {
    name: 'readings-tall',
    run: async page => {
      await page.setViewportSize({ width: 1010, height: 1392 });
      await L.go(page, '#/readings', 4500);
    },
    after: async page => page.setViewportSize({ width: 1440, height: 900 })
  },
  {
    name: 'library',
    run: async page => {
      await L.go(page, '#/library', 3000);
    }
  },
  {
    name: 'maintenance',
    run: async page => {
      await L.showTab(page, 'maintenance', 3000);
    }
  },
  {
    name: 'ai',
    run: async page => {
      await L.showTab(page, 'ai', 3000);
    }
  },
  {
    name: 'automations',
    run: async page => {
      await L.showTab(page, 'automations', 3000);
    }
  },
  {
    name: 'screen',
    run: async page => {
      await L.showTab(page, 'screen', 3500);
    }
  },
  {
    name: 'models',
    run: async page => {
      await L.showTab(page, 'models', 3000);
    }
  },
  {
    name: 'gcode',
    run: async page => {
      await L.go(page, '#/library', 2500);
      await page.locator('#file-samples').click();
      await page.waitForFunction(() => !document.getElementById('file-samples').disabled, null, {
        timeout: 120000
      });
      await L.wait(2000);
      await page.evaluate(async () => {
        await Workshop.openFile('two_benchies_two_colours.gcode');
      });
      await L.wait(4000);
      await page.locator('#file-detail').scrollIntoViewIfNeeded();
      await L.wait(800);
    }
  },
  {
    name: 'layer',
    run: async page => {
      // The printer that is printing the two benchies, with the swapped-spool fault: what the check is for.
      await page.evaluate(async () => {
        await Workshop.selectPrinter('u1-workshop', null, true);
      });
      await L.wait(1200);
      await page.evaluate(() => {
        showTab('control');
        Cockpit.open('layer');
      });

      // Pressed from the script: the row it sits in is folded on a screen that already shows a check.
      await page.locator('#pp-layer-body [data-lck="swap"]').evaluate(b => b.click());
      await page.locator('#pp-layer-body image').waitFor();
      await L.wait(2000);
      await page.addStyleTag({
        content:
          '#pp-layer-body [data-lck="swap"], #pp-layer-body [data-lck="wide"] { display: none !important }'
      });
    },
    element: '#pp-layer',
    after: async page => {
      await page.keyboard.press('Escape');
      await L.wait(600);
    }
  },
  {
    name: 'finish',
    run: async page => {
      // The two benchies stopped 20 mm up: what is left, against starting again.
      await page.evaluate(() => FinishPrint.open('two_benchies_two_colours.gcode', document.body));
      await page.locator('#fin-mm').waitFor({ timeout: 60000 });
      await page.fill('#fin-mm', '20');
      await L.wait(1200);
      await page.evaluate(() => document.activeElement.blur());
    },
    element: '#finish-dialog',
    after: async page => {
      await page.keyboard.press('Escape');
      await L.wait(600);
    }
  },
  {
    name: 'confirm',
    run: async page => {
      // The idle printer, so "the printer is busy" is not one of the findings.
      await page.evaluate(async () => {
        await Workshop.selectPrinter('u1-garage', null, true);
      });
      await L.wait(1200);
      await page.evaluate(async () => {
        await Workshop.openFile('unsafe_example_purge_past_bed.gcode');
      });
      await L.wait(1500);
      await page.locator('#fd-print').evaluate(b => b.click());
      await page.locator('#confirm-dialog').waitFor();
      await L.wait(1800);
    }
  },
  {
    name: 'slicer',
    engine: true,
    run: async page => {
      // The sample files carry the 3DBenchy; they are added first so this picture does not depend on which shots ran before it.
      await L.go(page, '#/library', 2500);
      await page.locator('#file-samples').click();
      await page.waitForFunction(() => !document.getElementById('file-samples').disabled, null, {
        timeout: 120000
      });
      await L.wait(2000);
      await L.showTab(page, 'slicer', 3500);
      await page.evaluate(async () => {
        await SL.openFromLibrary('3dbenchy.stl');
      });
      await L.wait(5000);

      // The engine here is a stand-in whose version number is made up, so the chip that shows it is not drawn.
      await page.evaluate(() => {
        for (const el of document.querySelectorAll('button, span, div, a')) {
          if (el.children.length <= 3 && /^\s*Engine\s+\d[\d.]*\s*$/.test(el.textContent))
            el.style.visibility = 'hidden';
        }
      });
    }
  },
  {
    // The same plate with three heads' colours painted on: the brush and the fill at work.
    name: 'slicer-paint',
    engine: true,
    run: async page => {
      if (
        !(await page.evaluate(
          () => !!(window.SL && SL.state && SL.state.model && SL.state.model.objects.length)
        ))
      )
        await SHOTS.find(s => s.name === 'slicer').run(page);

      await page.mouse.move(700, 840);
      await page.keyboard.press('n');
      await page.locator('[data-phead]').first().waitFor();
      await page.locator('[data-pmode="fill"]').click();
      for (const [head, spots] of [
        [
          3,
          [
            [790, 372],
            [716, 344],
            [700, 372]
          ]
        ],
        [
          4,
          [
            [905, 520],
            [640, 590]
          ]
        ]
      ]) {
        await page.locator(`[data-phead="${head}"]`).click();
        for (const [x, y] of spots) {
          await page.mouse.click(x, y);
          await L.wait(700);
        }
      }

      await L.wait(800);
    },
    after: async page => {
      await page.keyboard.press('Escape');
    }
  },
  {
    name: 'errors',
    run: async page => {
      await L.go(page, '#/maintenance', 3000);
      await page.locator('#eh-card-q').fill('0002-0523-0000-0038');
      await page.locator('#eh-card-q').press('Enter');
      await L.wait(3500);
    },
    // The error window stays open on the page, so it is closed before the next picture.
    after: async page => {
      await page.keyboard.press('Escape');
      await page.evaluate(() => {
        for (const b of document.querySelectorAll(
          'dialog[open] button, .modal button, [role="dialog"] button'
        )) {
          if (/^\s*close\s*$/i.test(b.textContent)) b.click();
        }
      });

      await L.wait(800);
    }
  },
  {
    name: 'filament',
    run: async page => {
      await L.go(page, '#/filament', 3500);
    }
  },
  {
    name: 'readings',
    run: async page => {
      await L.go(page, '#/readings', 4500);
    }
  },
  {
    name: 'farm',
    run: async page => {
      await L.go(page, '#/desk', 3500);
    }
  },
  {
    name: 'prints',
    run: async page => {
      await L.go(page, '#/history', 3500);
    }
  },
  {
    // "Your changes" at work: mine/ holds a style.css and a script.js like the ones an AI writes into the person's folder.
    // The app loads them the usual way, through /api/your-changes. Taken last on the desktop, and taken out again after.
    name: 'mine',
    run: async (page, app) => {
      const post = body => page.evaluate(b => postJSON('/api/your-changes', b), body);
      await post({ action: 'setup' });
      for (const file of ['style.css', 'script.js']) {
        fs.mkdirSync(path.join(app.data, 'your-changes'), { recursive: true });
        fs.copyFileSync(
          path.join(__dirname, 'mine', file),
          path.join(app.data, 'your-changes', file)
        );
      }

      await post({ action: 'on', on: true });
      await L.wait(1500);
      await page.reload();
      await L.wait(2500);
      await page.addStyleTag({ content: quiet });
      await page.evaluate(() => {
        if (!demoOn) document.querySelector('label[for="demo-toggle"]').click();
      });
      await L.wait(2500);
      await L.go(page, '#/overview', 1200);
      await L.go(page, '#/printer', 5000);
      await page.locator('.mine-heads p').first().waitFor();

      // The same moment without the card, in the app's own blue and in orange: the product page's "it changes the app" animation goes from one to the other.
      const dress = await page.addStyleTag({
        content: '.mine-heads { display: none !important } html { --accent: #4a8fff !important }'
      });

      for (const [name, css] of [
        ['own-plain', null],
        ['own-orange', '.mine-heads { display: none !important }']
      ]) {
        if (css)
          await dress.evaluate((el, text) => {
            el.textContent = text;
          }, css);
        await page.evaluate(() => window.dispatchEvent(new CustomEvent('dv-theme')));
        await L.wait(900);
        await page.screenshot({
          path: path.join(L.OUT || path.join(__dirname, 'out/shots'), `${name}.png`)
        });
      }

      await dress.evaluate(el => el.remove());
      await L.wait(400);
    },
    after: async page => {
      await page.evaluate(() => postJSON('/api/your-changes', { action: 'on', on: false }));
      await page.reload();
      await L.wait(1500);
    }
  },
  {
    name: 'phone-maintenance',
    size: PHONE,
    run: async page => {
      await L.go(page, '#/maintenance', 3000);
    }
  },
  {
    name: 'phone-printer',
    size: PHONE,
    run: async page => {
      await L.showTab(page, 'control', 3500);
    }
  },
  {
    name: 'phone-overview',
    size: PHONE,
    run: async page => {
      await L.showTab(page, 'overview', 3500);
    }
  },
  {
    name: 'phone-files',
    size: PHONE,
    run: async page => {
      await L.showTab(page, 'files', 3000);
    }
  }
];

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const wanted = SHOTS.filter(s => !only || only.includes(s.name));

  if (!wanted.length)
    throw new Error(
      'No shot is called ' + only.join(', ') + '. Names: ' + SHOTS.map(s => s.name).join(', ')
    );
  const todo = wanted.flatMap(s =>
    themes.map(t => ({ s, t, file: path.join(out, `${s.name}-${t}.png`) }))
  );
  const missing = todo.filter(j => force || !fs.existsSync(j.file));

  if (!missing.length) {
    console.log('Nothing to do: every file exists (use --force to take them again).');
    return;
  }
  const needsEngine = missing.some(j => j.s.engine);
  const app = await L.startApp(port, { engine: needsEngine });
  const browser = await L.openBrowser();
  const report = [];
  const failed = [];

  try {
    for (const theme of themes) {
      for (const sizeKey of ['desktop', 'phone']) {
        const jobs = missing.filter(
          j => j.t === theme && (j.s.size ? 'phone' : 'desktop') === sizeKey
        );
        if (!jobs.length) continue;

        // `confirm` opens a file the sample files make, so those are made first when only `confirm` was asked for.
        if (jobs.some(j => j.s.name === 'confirm') && !jobs.some(j => j.s.name === 'gcode')) {
          jobs.unshift({ s: SHOTS.find(x => x.name === 'gcode'), t: theme, file: null });
        }
        const size = sizeKey === 'phone' ? PHONE : DESKTOP;
        const errors = [];

        const fresh = async () => {
          const opened = await L.openPage(browser, app.base, { ...size, scale: 2, theme });
          opened.page.on('pageerror', e => errors.push(e.message));
          opened.page.setDefaultTimeout(15000);
          await opened.page.addStyleTag({ content: quiet });
          return opened;
        };

        let { page, context } = await fresh();

        for (const job of jobs) {
          const started = Date.now();

          // A shot that fails gets one more try on a new page, because an earlier shot can leave a screen open. After that the
          // rest still run, and the failures are listed at the end.
          let failure = null;

          for (let attempt = 0; attempt < 2; attempt++) {
            try {
              await job.s.run(page, app);
              failure = null;
              break;
            } catch (e) {
              failure = e;
              await context.close();
              ({ page, context } = await fresh());
            }
          }

          if (failure) {
            failed.push(`${job.s.name}-${theme}: ${failure.message.split('\n')[0]}`);
            console.log('FAILED', failed[failed.length - 1]);
            continue;
          }

          if (!job.file) continue;
          await L.wait(400);
          await page.mouse.move(size.width - 40, size.height / 2);
          const hidden = await L.scrub(page);

          if (job.s.element)
            await page.locator(job.s.element).screenshot({ path: job.file, type: 'png' });
          else await page.screenshot({ path: job.file, type: 'png' });
          if (job.s.name === 'confirm') {
            await page
              .locator('#confirm-dialog')
              .screenshot({ path: job.file.replace('.png', '-box.png'), type: 'png' });
            await page.locator('#confirm-cancel').click();
            await page.evaluate(async () => {
              await Workshop.selectPrinter('u1-workshop', null, true);
            });
          }

          if (job.s.after) await job.s.after(page);
          report.push({
            shot: path.basename(job.file),
            seconds: Math.round((Date.now() - started) / 1000),
            hidden
          });
          console.log(
            'saved',
            path.basename(job.file),
            hidden.length ? '(hid: ' + hidden.join(' | ') + ')' : ''
          );
        }

        if (errors.length) console.log('page errors:', errors.slice(0, 5));
        await context.close();
      }
    }

    fs.writeFileSync(path.join(out, 'report.json'), JSON.stringify(report, null, 1));
    if (failed.length) throw new Error('These shots failed:\n' + failed.join('\n'));
  } finally {
    await browser.close();
    app.stop();
  }
})().catch(e => {
  console.error(e);
  process.exit(1);
});
