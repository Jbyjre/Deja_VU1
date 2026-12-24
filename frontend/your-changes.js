/* your-changes.js: Your changes (backend/your_changes.py). Loads the person's own style.css and script.js from the
 * folder on their computer, after everything else, and gives that script a few stable calls (YourChanges below).
 * The files are written on the computer itself, by hand or by an AI the person runs there; nothing in the page writes
 * them. Settings, Your changes shows the folder, the switch and a prompt to hand to an AI.
 *
 * ?mine=0 (or ?safe=1) opens one visit without them. On this computer a saved style.css shows within a few seconds:
 * the server's 4-second "alive" answer carries a stamp that changes with the files (watchServer, app-start.js).
 */
const YourChanges = (() => {
  const $ = id => document.getElementById(id);
  const BASE = '/api/your-changes/';
  const params = new URLSearchParams(location.search);
  const skipped = params.get('mine') === '0' || params.get('safe') === '1';
  let info = null;
  let stamp = null;
  let loaded = { style: 0, script: 0 };
  const waiting = { ready: [], place: [], printer: [], theme: [] };
  let isReady = false;
  let lastPlace = '';

  /* ---- what a script in the folder may call ---------------------------------------------------------------- */

  // A mistake in the person's own code must never stop the app: each call runs on its own and a failure is reported once.
  const reported = new Set();

  function report(where, err) {
    const text = String((err && err.message) || err || 'an error');
    const key = where + text;
    if (reported.has(key)) return;
    reported.add(key);
    console.error('[your changes]', where, err);
    toast(I18n.t('Your changes have a problem ({where}): {text}', { where, text }), 'bad', 12000, {
      action: { label: 'Open without them', run: () => openWithout() }
    });
  }

  const run = (where, fn, ...args) => {
    try {
      fn(...args);
    } catch (err) {
      report(where, err);
    }
  };

  function placeNow() {
    const id = window.Rail ? Rail.current() : '';
    return {
      place: window.Rail ? Rail.place() : '',
      part: id,
      tab: document.body.dataset.tab || ''
    };
  }

  function themeNow() {
    const root = document.documentElement.dataset;
    return { theme: root.theme || 'light', look: root.ui || 'glass' };
  }

  const api = {
    get on() {
      return !!(info && info.active) && !skipped;
    },
    ready(fn) {
      if (isReady) run('ready', fn);
      else waiting.ready.push(fn);
    },
    onPlace(fn) {
      waiting.place.push(fn);
      if (isReady) run('onPlace', fn, placeNow());
    },
    onPrinter(fn) {
      waiting.printer.push(fn);
    },
    onTheme(fn) {
      waiting.theme.push(fn);
      if (isReady) run('onTheme', fn, themeNow());
    },
    place: placeNow,
    go(dest) {
      if (window.Rail) Rail.goDest(dest);
    },
    file: name => BASE + 'files/' + encodeURIComponent(name),
    addStyle(css) {
      const el = document.createElement('style');
      el.dataset.yours = '';
      el.textContent = String(css);
      document.head.append(el);
      return el;
    },
    addButton(where, opts) {
      if (!window.PageBar || !opts || typeof opts.run !== 'function') return;
      PageBar.add(String(where), {
        key:
          'yours-' +
          String(opts.label || 'button')
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, '-'),
        label: String(opts.label || ''),
        title: opts.title ? String(opts.title) : '',
        cls: opts.primary ? 'primary' : '',
        run: () => run('a button', opts.run)
      });
    }
  };

  function fire(kind, value) {
    waiting[kind].forEach(fn =>
      run(kind === 'place' ? 'onPlace' : kind === 'printer' ? 'onPrinter' : 'onTheme', fn, value)
    );
  }

  function placeChanged() {
    const now = placeNow();
    const sig = now.place + '/' + now.part;
    if (sig === lastPlace) return;
    lastPlace = sig;
    fire('place', now);
  }

  /* ---- loading the files ----------------------------------------------------------------------------------- */

  const fileOf = name => ((info && info.files) || []).find(f => f.name === name);

  function stamped(name) {
    const f = fileOf(name);
    return BASE + name + '?v=' + (f ? f.changed + '-' + f.bytes : '0');
  }

  function applyStyle() {
    let link = document.querySelector('link[data-yours]');
    if (!api.on || !fileOf('style.css')) {
      if (link) link.remove();
      loaded.style = 0;
      return;
    }

    const href = stamped('style.css');
    if (link && link.getAttribute('href') === href) return;

    // The new sheet goes in before the old one leaves, so nothing flashes back to the app's own look in between.
    const next = document.createElement('link');

    next.rel = 'stylesheet';
    next.dataset.yours = '';
    next.href = href;
    next.addEventListener(
      'load',
      () => {
        if (link) link.remove();
      },
      { once: true }
    );
    next.addEventListener(
      'error',
      () => {
        next.remove();
      },
      { once: true }
    );
    document.head.append(next);
    loaded.style = fileOf('style.css').changed;
  }

  function applyScript() {
    if (!api.on || !fileOf('script.js') || document.querySelector('script[data-yours]')) return;
    const el = document.createElement('script');

    el.dataset.yours = '';
    el.src = stamped('script.js');
    el.addEventListener(
      'load',
      () => {
        settle();
      },
      { once: true }
    );
    el.addEventListener(
      'error',
      () => {
        settle();
      },
      { once: true }
    );
    document.body.append(el);
    loaded.script = fileOf('script.js').changed;
  }

  // An error thrown at the top of the person's script (not inside a call above) arrives here.
  window.addEventListener('error', e => {
    if (e.filename && e.filename.indexOf(BASE + 'script.js') !== -1)
      report(`script.js, line ${e.lineno}`, e.error || e.message);
  });

  function settle() {
    if (isReady) return;
    isReady = true;
    waiting.ready.splice(0).forEach(fn => run('ready', fn));
    placeChanged();
    fire('theme', themeNow());
  }

  async function read() {
    try {
      info = await getJSON('/api/your-changes');
    } catch (_) {
      info = null;
    }

    if (!info || !Array.isArray(info.files)) info = null;
    return info;
  }

  async function start() {
    await serverReady();
    if (serverMissing() || tourOn()) {
      settle();
      draw();
      return;
    }

    await read();
    if (info) stamp = info.stamp;
    draw();
    if (!api.on) {
      settle();
      return;
    }
    applyStyle();
    if (fileOf('script.js')) applyScript();
    else settle();
  }

  /* The stamp from /api/app/alive (every 4 s). A changed style.css is swapped in place; a changed script needs a reload,
   * which is offered, never forced (a form being filled in would be lost). */
  async function noteStamp(value) {
    if (value == null || skipped) return;
    if (stamp === null) {
      stamp = value;
      return;
    }
    if (value === stamp) return;
    stamp = value;
    const before = loaded.script;

    await read();
    if (info) stamp = info.stamp;
    draw();
    applyStyle();
    const script = fileOf('script.js');

    if (api.on && script && before && script.changed !== before) {
      loaded.script = script.changed;
      toast('Your script.js changed. Reload to run it.', 'info', 20000, {
        action: { label: 'Reload', run: () => location.reload() }
      });
    } else if (api.on && script && !before) {
      toast('Your changes now have a script. Reload to run it.', 'info', 20000, {
        action: { label: 'Reload', run: () => location.reload() }
      });
    }
  }

  function openWithout() {
    const url = new URL(location.href);
    url.searchParams.set('mine', '0');
    location.href = url.toString();
  }

  /* ---- Settings, Your changes ----------------------------------------------------------------------------- */

  function ago(seconds) {
    const s = Math.max(0, Date.now() / 1000 - seconds);
    if (s < 60) return I18n.t('changed just now');
    if (s < 3600) return I18n.t('changed {n} min ago', { n: Math.round(s / 60) });
    if (s < 86400) return I18n.t('changed {n} h ago', { n: Math.round(s / 3600) });
    return I18n.t('changed on {date}', { date: new Date(seconds * 1000).toLocaleDateString() });
  }

  const size = bytes =>
    bytes < 1024
      ? I18n.t('{n} bytes', { n: bytes })
      : I18n.t('{n} KB', { n: (bytes / 1024).toFixed(1) });

  function promptText() {
    return (
      'I use Deja Vu1, the dashboard for my Snapmaker U1. Read AGENTS.md in this folder and follow it. ' +
      'Then make this change, only in this folder: '
    );
  }

  function draw() {
    const body = $('yours-body');
    const sw = $('yours-on');
    if (!body) return;
    if (!info || serverMissing() || tourOn()) {
      if (sw) {
        sw.checked = false;
        sw.disabled = true;
      }

      // The online demo has no folder, so it shows how it works and plays one example change in this page only.
      const demo = tourOn()
        ? `<ol class="yrs-steps">
          <li>${esc('Set up your folder. It sits with your Deja Vu1 data on this computer, outside the app, so updates never touch it.')}</li>
          <li>${esc('Start your AI in that folder (Claude Code, Codex, Cursor or another) and say what you want changed.')}</li>
          <li>${esc('Your changes show here as your AI saves them. Nothing leaves this computer.')}</li>
        </ol>
        <p class="yrs-note">${esc('Try: make the sidebar orange, hide Games, or add a Preheat PLA button to Overview.')}</p>
        <div class="yrs-tools"><button type="button" class="btn primary" data-yrs="example" aria-pressed="${example ? 'true' : 'false'}">${esc(example ? 'Put it back' : 'Show an example change')}</button></div>
        <p class="field-hint keep">${esc('The example is the style.css an AI writes when you ask for an orange Deja Vu1. It lasts until you reload.')}</p>`
        : '';

      body.innerHTML = `<p class="yrs-note">${esc('Your changes work with the Deja Vu1 program on your computer: your own AI makes them there, in a folder only you have.')}</p>${demo}`;

      return;
    }

    if (sw) {
      sw.checked = !!info.on && !info.held;
      sw.disabled = !info.here || !info.exists;
    }
    const files = info.files.length
      ? `<ul class="yrs-files">${info.files.map(f => `<li><code>${esc(f.name)}</code><span>${esc(size(f.bytes))} · ${esc(ago(f.changed))}</span></li>`).join('')}</ul>`
      : '';
    let state = '';

    if (info.held)
      state = `<p class="yrs-state is-held" role="status">${esc('Brought back from a backup, so it stays off until you switch it on here.')}</p>`;
    else if (skipped)
      state = `<p class="yrs-state" role="status">${esc('This visit is open without your changes.')} <a href="${esc(location.pathname + location.hash)}">${esc('Open with them')}</a></p>`;
    else if (info.exists && !info.on)
      state = `<p class="yrs-state" role="status">${esc('Switched off: Deja Vu1 looks and works as it came.')}</p>`;
    else if (info.active)
      state = `<p class="yrs-state is-on" role="status">${esc('On: your changes load on every device that opens Deja Vu1.')}</p>`;

    if (!info.here) {
      body.innerHTML = `${state}${files}<p class="yrs-note">${esc('Set up and switch your changes on the computer Deja Vu1 runs on.')}</p>`;
      return;
    }
    if (!info.exists) {
      body.innerHTML = `<ol class="yrs-steps">
          <li>${esc('Set up your folder. It sits with your Deja Vu1 data on this computer, outside the app, so updates never touch it.')}</li>
          <li>${esc('Start your AI in that folder (Claude Code, Codex, Cursor or another) and say what you want changed.')}</li>
          <li>${esc('Your changes show here as your AI saves them. Nothing leaves this computer.')}</li>
        </ol>
        <div class="yrs-tools"><button type="button" class="btn primary" data-yrs="setup">${esc('Set up my folder')}</button></div>`;
      return;
    }

    const cmd = `cd "${info.folder}"`;

    body.innerHTML = `${state}
      <div class="yrs-where"><span class="stat-key">${esc('Your folder')}</span><code class="yrs-path" translate="no">${esc(info.folder)}</code></div>
      ${files}
      <div class="yrs-tools">
        <button type="button" class="btn" data-yrs="open">${esc('Open the folder')}</button>
        <button type="button" class="btn" data-yrs="copy-path">${esc('Copy its path')}</button>
        <button type="button" class="btn primary" data-yrs="copy-prompt">${esc('Copy a prompt for your AI')}</button>
      </div>
      <details class="yrs-how"><summary>${esc('How to start your AI there')}</summary>
        <p>${esc('In a terminal, go to the folder, then start your AI:')}</p>
        <pre class="yrs-cmd" translate="no">${esc(cmd)}\nclaude</pre>
        <p>${esc('Codex: run codex instead of claude. Cursor or VS Code: open the folder. Any AI that can edit files works: it reads AGENTS.md first.')}</p>
        <p>${esc('Try: make the sidebar orange, hide Games, or add a Preheat PLA button to Overview.')}</p>
      </details>
      <p class="field-hint keep">${esc('If a change ever stops Deja Vu1 from opening, add ?mine=0 to the end of the address to open it without your changes once.')}</p>`;
  }

  /* The online demo's example: the kind of style.css a person's AI writes for "make Deja Vu1 orange", put on this page
   * and taken off again. Nothing is saved. */
  let example = false;
  const EXAMPLE_CSS =
    ':root, html[data-theme] { --accent: #e8730c !important; --accent-text: #c25e05 !important; }\n' +
    'html[data-theme="dark"] { --accent-text: #ffb066 !important; }\n' +
    '.rail-card { box-shadow: inset 3px 0 0 #e8730c, 0 12px 32px rgba(120, 60, 0, 0.12) !important; }';

  function showExample(on) {
    example = on;
    let tag = document.getElementById('yours-example');

    if (on && !tag) {
      tag = document.createElement('style');
      tag.id = 'yours-example';
      tag.textContent = EXAMPLE_CSS;
      document.head.append(tag);
    } else if (!on && tag) tag.remove();

    window.dispatchEvent(
      new CustomEvent('dv-ui', { detail: { ui: document.documentElement.dataset.ui } })
    ); // canvas and 3D colours redraw
    draw();
  }

  async function copy(text, done) {
    try {
      await navigator.clipboard.writeText(text);
      toast(done, 'ok');
    } catch (_) {
      toast('Copying was refused by the browser. Select the text and copy it by hand.', 'warn');
    }
  }

  async function act(action, button) {
    if (button) button.disabled = true;
    const r = await postJSON('/api/your-changes', { action });
    if (button) button.disabled = false;
    if (!r.ok) {
      toast(r.body.error || 'That didn’t work', 'bad');
      return r;
    }
    if (r.body && Array.isArray(r.body.files)) {
      info = r.body;
      draw();
    }
    return r;
  }

  function wire() {
    const card = $('yours-card');
    if (!card || card.dataset.wired) return;
    card.dataset.wired = '1';
    card.addEventListener('click', async e => {
      const b = e.target.closest('[data-yrs]');
      if (b && b.dataset.yrs === 'example' && tourOn()) {
        showExample(!example);
        return;
      }
      if (!b || !info) return;
      const what = b.dataset.yrs;

      if (what === 'setup') {
        const r = await act('setup', b);
        if (r.ok)
          toast('Your folder is ready. Start your AI there and ask for a change.', 'ok', 6000);
      } else if (what === 'open') {
        const r = await act('open', b);
        if (r.ok && r.body.words) toast(r.body.words, 'ok');
      } else if (what === 'copy-path') copy(info.folder, 'Copied the folder’s path.');
      else if (what === 'copy-prompt')
        copy(promptText(), 'Copied. Paste it into your AI, then add the change you want.');
    });

    const sw = $('yours-on');

    if (sw)
      sw.addEventListener('change', async () => {
        const r = await postJSON('/api/your-changes', { action: 'on', on: sw.checked });
        if (!r.ok) {
          sw.checked = !sw.checked;
          toast(r.body.error || 'That didn’t work', 'bad');
          return;
        }

        info = r.body;
        draw();
        if (skipped) return;
        if (!info.active) {
          applyStyle();
          toast('Your changes are off. Reload to clear a script that already ran.', 'info', 8000, {
            action: { label: 'Reload', run: () => location.reload() }
          });
        } else {
          applyStyle();
          if (fileOf('script.js') && !document.querySelector('script[data-yours]')) applyScript();
        }
      });
  }

  window.addEventListener('dv-state', e => fire('printer', e.detail));
  ['dv-tab', 'dv-section', 'dv-rail'].forEach(name =>
    window.addEventListener(name, () => {
      if (isReady) placeChanged();
    })
  );
  ['dv-theme', 'dv-ui'].forEach(name =>
    window.addEventListener(name, () => {
      if (isReady) fire('theme', themeNow());
    })
  );
  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'modules') read().then(draw);
  });
  document.addEventListener('DOMContentLoaded', () => {
    wire();
    start();
  });

  return Object.assign(api, { noteStamp, refresh: () => read().then(draw) });
})();
window.YourChanges = YourChanges;
