// Saved settings, first-visit hints, which printer the dashboard shows,
// announcements, sending commands, temperature units, the browser tab title,
// accent colour, connection state, the preview without a server, tabs and
// sections. Loaded after app-demo.js and shares its global names.
// localStorage can throw (private browsing in some browsers, or site data
// blocked), and that must not stop the dashboard loading.
// What this browser remembers. If localStorage throws, a value goes to the
// tab's sessionStorage, and failing that to the page, so the setup and the
// chosen screen hold until the tab closes or reloads. set() returns whether
// the value will outlive the tab.
const store = (() => {
  const page = new Map();
  const tries = [() => localStorage, () => sessionStorage];

  return {
    get(key) {
      for (const area of tries) {
        try {
          const v = area().getItem(key);
          if (v !== null) return v;
        } catch (_) {
          /* blocked */
        }
      }

      return page.has(key) ? page.get(key) : null;
    },
    set(key, value) {
      for (const [i, area] of tries.entries()) {
        try {
          area().setItem(key, value);
          return i === 0;
        } catch (_) {
          /* blocked or full */
        }
      }

      page.set(key, String(value));
      return false;
    },
    remove(key) {
      for (const area of tries) {
        try {
          area().removeItem(key);
        } catch (_) {
          /* blocked */
        }
      }

      page.delete(key);
    }
  };
})();

// Once someone has opened the app a few times and used a few screens, the
// explanations under the card titles and the ⓘ notes go away.
// Preferences → "Show beginner tips again" (or Ctrl+K, "tips") brings them
// back. Remembered in this browser.
window.Familiar = (() => {
  const OPENS = 'dejavu1.opens',
    USED = 'dejavu1.used',
    FORCE = 'dejavu1.tips';
  const OPENS_NEEDED = 4,
    SCREENS_NEEDED = 3;
  let opens = (+store.get(OPENS) || 0) + 1;

  store.set(OPENS, String(opens));
  let used = [];

  try {
    used = JSON.parse(store.get(USED) || '[]');
  } catch (_) {
    used = [];
  }

  const familiar = () =>
    store.get(FORCE) !== 'on' && opens >= OPENS_NEEDED && new Set(used).size >= SCREENS_NEEDED;
  const mark = () => document.documentElement.classList.toggle('familiar', familiar());

  mark();
  window.addEventListener('dv-tab', e => {
    const tab = e.detail && e.detail.tab;
    if (tab && !used.includes(tab)) {
      used.push(tab);
      store.set(USED, JSON.stringify(used.slice(-40)));
      mark();
    }
  });

  document.addEventListener('DOMContentLoaded', () => {
    const on = document.getElementById('tips-on'),
      off = document.getElementById('tips-off');

    const paint = () => {
      on && on.classList.toggle('active', !familiar());
      off && off.classList.toggle('active', familiar());
    };

    if (on)
      on.addEventListener('click', () => {
        store.set(FORCE, 'on');
        mark();
        paint();
      });

    if (off)
      off.addEventListener('click', () => {
        api.tipsAway();
        paint();
      });

    paint();
  });

  const api = {
    familiar,
    opens: () => opens,
    tipsAgain() {
      store.set(FORCE, 'on');
      mark();
    },
    tipsAway() {
      store.set(FORCE, '');
      opens = Math.max(opens, OPENS_NEEDED);
      store.set(OPENS, String(opens));
      used = [...new Set([...used, 'overview', 'control', 'files'])];
      store.set(USED, JSON.stringify(used));
      mark();
    }
  };

  return api;
})();

const STORE_KEY = 'dejavu1.demo';
let demoOn = store.get(STORE_KEY) === '1';

// A real printer with its connection open. Live figures come from there or
// from demo data.
let realOn = false;

function liveData() {
  return demoOn || realOn;
}

// Which printer the whole dashboard looks at. Every request has ?printer=<id>.
const PRINTER_KEY = 'dejavu1.printer';
let currentPrinter = store.get(PRINTER_KEY) || '';

function api(path) {
  const params = [];
  if (demoOn) params.push('demo=1');
  if (currentPrinter) params.push(`printer=${encodeURIComponent(currentPrinter)}`);
  return params.length ? path + (path.includes('?') ? '&' : '?') + params.join('&') : path;
}

// One polite live region for toasts, so screen-reader users hear "Paused -
// confirmed" or "Pause failed" too.

// navigator.clipboard only exists on https:// and localhost, and a phone on the
// home network gets this over plain http: there, select and copy.
async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (_) {
    /* fall through to the fallback */
  }

  const area = document.createElement('textarea');
  const from = document.activeElement;
  // outside an open window nothing can be selected
  const host = (from && from.closest('dialog')) || document.body;

  area.value = text;
  area.setAttribute('readonly', '');
  area.style.cssText = 'position:fixed;top:0;left:0;opacity:0;pointer-events:none';
  host.appendChild(area);
  area.select();
  let ok = false;

  try {
    ok = document.execCommand('copy');
  } catch (_) {
    ok = false;
  }

  area.remove();
  if (from && from.focus) from.focus({ preventScroll: true });

  return ok;
}

function toast(message, kind = 'info', ms = 4200, options) {
  // The notification orb (orb.js) shows and keeps every message when it is loaded.
  if (window.Orb) return Orb.notify(message, kind, ms, options);
  const host = $('toasts');
  if (!host) return;
  const el = document.createElement('div');

  el.className = `toast liquid-glass is-${kind}`;
  el.setAttribute('role', kind === 'bad' ? 'alert' : 'status');
  el.textContent = message;
  host.appendChild(el);
  requestAnimationFrame(() => el.classList.add('is-in'));
  setTimeout(() => {
    el.classList.remove('is-in');
    setTimeout(() => el.remove(), 400);
  }, ms);
}

// Sending a command: the button says so at once ("Pausing…"), the server sends
// it and reads the printer again, and the button shows what the printer now
// reports, or why it failed. It doesn't say "Paused" before the printer does.

async function runCommand(button, path, body, labels) {
  const original = button ? button.textContent : '';
  const started = performance.now();

  if (button) {
    button.disabled = true;
    button.dataset.phase = 'sending';
    button.textContent = labels.sending;
  }

  let result;

  try {
    result = await postJSON(api(path), body || {});
  } catch (err) {
    result = { ok: false, status: 0, body: { error: err.message } };
  }

  const ms = Math.round(performance.now() - started);
  if (button) delete button.dataset.phase;
  if (!result.ok) {
    const why = result.body.error || `HTTP ${result.status}`;
    if (button) {
      button.textContent = original;
      button.disabled = false;
      button.dataset.phase = 'failed';
      setTimeout(() => delete button.dataset.phase, 2400);
    }

    toast(`${labels.failed}: ${why}`, 'bad', 7000);
    if (window.Workshop) Workshop.refreshPrinter();
    return { ok: false, result };
  }

  const state = result.body.confirmed_state;

  // Hands-on printer commands show up in the G-code console straight away.
  if (
    /^\/api\/printer\/control\//.test(
      String(path)
        .replace(/^https?:\/\/[^/]+/, '')
        .split('?')[0]
    ) &&
    typeof loadPrinterConsole === 'function'
  )
    setTimeout(loadPrinterConsole, 0);

  const confirmed = !labels.expect || (state && labels.expect(state));
  if (state && window.Workshop) Workshop.applyState(state, true);
  if (button) {
    button.textContent = original;
    button.disabled = false;
    button.dataset.phase = confirmed ? 'done' : 'failed';
    setTimeout(() => delete button.dataset.phase, 1600);
  }

  // "Confirmed by the printer" only when the printer's state was read back.
  // Saving a rule or a queue entry isn't a printer act.
  if (confirmed && labels.expect && state)
    toast(`${labels.done}: confirmed by the printer in ${ms} ms`, 'ok');
  else if (confirmed) toast(`${labels.done} (${ms} ms)`, 'ok');
  else
    toast(
      `${labels.done.split(' ')[0]} sent, but the printer now reports "${state ? state.state : 'unknown'}"`,
      'warn',
      7000
    );

  return { ok: true, result, confirmed };
}

// The live update draws the cards, the twin and the controls in turn, and an
// error in one used to skip every part after it. Each failure is reported once
// per part and logged in full.
const drawFailed = new Set();

function drawSafely(part, fn) {
  try {
    return fn();
  } catch (err) {
    console.error(`Deja Vu1: ${part} could not be drawn`, err);
    if (!drawFailed.has(part)) {
      drawFailed.add(part);
      toast(
        `${part} couldn't be drawn (${err && err.message ? err.message : err}). The rest of the dashboard ` +
          'keeps working. Please send this message to the developer.',
        'bad',
        15000
      );
    }

    return undefined;
  }
}

// A reply with only an error (a server fault, a refusal, a body that didn't
// parse) isn't data. A loader that took it for data read a list it didn't have
// ("reading 'filter'" in a tester's record).
const ERROR_ONLY_KEYS = new Set([
  'error',
  'module_disabled',
  'pairing_required',
  'this_computer_only',
  'retry_after',
  'busy'
]);

function hasData(payload) {
  if (!payload || typeof payload !== 'object') return Boolean(payload);
  if (payload.connected !== undefined) return Boolean(payload.connected || payload.demo);
  const keys = Object.keys(payload);
  return keys.length === 0 || !keys.every(k => ERROR_ONLY_KEYS.has(k));
}

function isModuleDisabled(payload) {
  return Boolean(payload && payload.module_disabled);
}

// Every switched-off panel reads the same way: which module, where its switch
// is, and the switch itself.
function moduleDisabledEmpty(name) {
  const id = modGate.idOf[name];
  return `
  <div class="empty is-off">
    <span class="empty-mark" aria-hidden="true"></span>
    <p class="empty-title">${esc(name)}</p>
    <p class="empty-sub">${modGate.kindOf[id] === 'extra' ? 'Switched off in Settings › Advanced › Optional extras.' : 'Switched off.'}</p>
    ${id ? `<button class="btn small" type="button" data-turn-on="${esc(id)}">Turn on</button>` : ''}
  </div>`;
}

document.addEventListener('click', async e => {
  const btn = e.target.closest && e.target.closest('[data-turn-on]');
  if (!btn || btn.disabled) return;
  const id = btn.dataset.turnOn;

  btn.disabled = true;
  btn.textContent = 'Turning on…';
  const { ok, body } = await postJSON(api(`/api/modules/${id}/toggle`), { enabled: true });

  if (!ok) {
    btn.disabled = false;
    btn.textContent = 'Turn on';
    toast(`Couldn't turn it on: ${body.error || 'the server refused'}`, 'bad', 6000);
    return;
  }

  toast(`${modGate.nameOf[id] || 'Module'} is on`, 'ok', 2200);
  await refreshAll();
  if (window.showTab) window.showTab(store.get(TAB_KEY) || 'overview');
});

const STATUS_TEXT = { overdue: 'Overdue', due_soon: 'Due soon', ok: 'OK' };

function stagger(nodes, step = 45) {
  nodes.forEach((node, i) => {
    node.style.animationDelay = `${i * step}ms`;
  });
}

// Panels on the five-second refresh used to rebuild their rows every time,
// which replayed each row's entrance animation and made the panel flicker.
// paint() leaves an unchanged panel alone, and marks one that has shown its
// rows as settled, which turns that animation off (style.css, .is-settled).
// Returns true on the first paint, so callers stagger only then.
const painted = new WeakMap();

function paint(host, html) {
  if (!host || painted.get(host) === html) return false;
  const first = !painted.has(host);
  host.classList.toggle('is-settled', !first);
  host.innerHTML = html;
  painted.set(host, html);
  return first;
}

// The same for a card with buttons and fields in it. True when it was drawn, so
// the caller listens to the new ones.
function redraw(host, html) {
  if (!host || painted.get(host) === html) return false;
  host.innerHTML = html;
  painted.set(host, html);
  return true;
}

// A reading that redraws such a card waits until a press in it has ended, or
// until the field somebody types in is left.
function whenFree(host, draw) {
  const field = document.activeElement;
  if (host && host.contains(field) && field.matches(TYPED))
    field.addEventListener('blur', () => afterPress(host, draw), { once: true });
  else afterPress(host, draw);
}

// A control whose change was refused goes back to what it was drawn with.
// paint() can't do it: the markup is the same, so it draws nothing.
function undoChange(control) {
  if (control.matches('select')) for (const o of control.options) o.selected = o.defaultSelected;
  else if (control.type === 'radio')
    for (const r of document.getElementsByName(control.name)) r.checked = r.defaultChecked;
  else if (control.type === 'checkbox') control.checked = control.defaultChecked;
  else control.value = control.defaultValue;
}

const EMPTY = (title, sub) => {
  // Every "No printer connected" card names an added printer that isn't
  // answering instead.
  const away = title === 'No printer connected' && unreachablePrinter();
  if (away) [title, sub] = unreachableWords(away);
  // launchpad.js listens for the first two buttons, printer-list.js for the third.
  const ways =
    title === 'No printer connected'
      ? `<div class="empty-ways"><button type="button" class="btn small primary" data-connect-printer>Connect your U1</button><button type="button" class="btn small" data-try-demo>Try the demo</button></div>`
      : away
        ? `<div class="empty-ways">${retryButton(away)}</div>`
        : '';
  return `
  <div class="empty">
    <span class="empty-mark" aria-hidden="true"></span>
    <p class="empty-title">${esc(title)}</p>
    <p class="empty-sub">${esc(sub)}</p>${ways}
  </div>`;
};

// A row of tabs wider than the screen slides until the chosen one shows.
function slideTo(row, tab) {
  if (!row || !tab) return;
  const box = row.getBoundingClientRect();
  const at = tab.getBoundingClientRect();
  if (at.left >= box.left && at.right <= box.right) return;
  row.scrollLeft += at.left - box.left - (box.width - at.width) / 2;
}

// A spool in a few words. A printer that knows no colour name says "PLA blue",
// which has the material in it already.
function spoolWords(name, material) {
  const said = String(name || '');
  const what = String(material || '');
  const twice = said.toLowerCase().split(/\s+/).includes(what.toLowerCase());
  return [said, twice ? '' : what].filter(Boolean).join(' ');
}

// Where this page is on the computer that runs it: 8000 unless that was taken.
const localAddress = () => `http://localhost:${location.port || 8000}`;

// temperature units. A real user-facing preference: stored per-viewer, used
// everywhere a temperature is displayed.

const UNIT_KEY = 'dejavu1.units';
let tempUnit = store.get(UNIT_KEY) === 'F' ? 'F' : 'C';

function formatTemp(celsius) {
  if (celsius === null || celsius === undefined) return '—';
  const value = tempUnit === 'F' ? (celsius * 9) / 5 + 32 : celsius;
  return `${value.toFixed(0)}°${tempUnit}`;
}

// When a print should finish, on the clock: "4:12 PM", "tomorrow 1:05 AM", or
// "Sat 9:40 AM" further out. Empty without an estimate. It is as good as the
// time left it is made from.
function doneAt(hoursLeft) {
  if (hoursLeft == null || !isFinite(hoursLeft) || hoursLeft < 0) return '';
  const at = new Date(Date.now() + hoursLeft * 3600e3);
  const clock = at.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const day = d => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((day(at) - day(new Date())) / 864e5);
  if (days === 0) return clock;
  if (days === 1) return `tomorrow ${clock}`;
  return `${at.toLocaleDateString([], { weekday: 'short' })} ${clock}`;
}

// Time left, from the server's estimate (backend/print_eta.py), which the
// fleet rows, the rules and the phone use too. Without one (the online demo's
// recording) it is elapsed time scaled by progress. Null when there is
// neither.
function hoursLeft(state) {
  const eta = state && state.eta;
  if (state && state.state === 'printing' && eta && eta.remaining_hours != null)
    return eta.remaining_hours;
  const p = state && state.progress,
    elapsed = state && state.print_duration_hours;
  return state && state.state === 'printing' && p > 0 && p < 1 && elapsed != null
    ? elapsed / p - elapsed
    : null;
}

// One short line saying where the estimate comes from, for beside a time (""
// when there is none).
function etaWords(state) {
  const eta = state && state.eta;
  return eta && eta.words ? eta.words : '';
}

// With the dashboard in a background tab, its title and icon show the print:
// "46% · Lenny", "Paused · …", "Finished · …", and the same progress ring.
// Both change only when what they show changes.
const BASE_TITLE = document.title;
const tabMirror = { title: null, icon: null };

function mirrorInTab(data) {
  const s = data && data.state;
  const name = (data && data.printer_name) || 'Printer';
  const pct = s ? Math.round((data.progress || 0) * 100) : 0;
  const lead = {
    printing: `${pct}%`,
    paused: 'Paused',
    complete: 'Finished',
    error: 'Needs attention'
  }[s];
  const title = lead ? `${lead} · ${name} · Deja Vu1` : BASE_TITLE;

  if (title !== tabMirror.title) {
    document.title = title;
    tabMirror.title = title;
  }

  // redrawn per whole percent
  const key = `${s}|${pct}|${document.documentElement.style.getPropertyValue('--accent')}|${document.documentElement.dataset.states || ''}`;
  if (key === tabMirror.icon) return;
  tabMirror.icon = key;
  const accent =
    getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#4a8df8';
  const color =
    {
      paused: stateColour('warn', '#d9a400'),
      error: stateColour('bad', '#e5483e'),
      complete: stateColour('ok', '#2fa84f')
    }[s] || accent;
  const frac =
    s === 'printing' || s === 'paused' ? Math.max(0.02, pct / 100) : s === 'complete' ? 1 : 0;
  const c = 2 * Math.PI * 12;
  const ring = frac
    ? `<circle cx='16' cy='16' r='12' fill='none' stroke='${color}' stroke-opacity='.22' stroke-width='5'/>` +
      `<circle cx='16' cy='16' r='12' fill='none' stroke='${color}' stroke-width='5' stroke-linecap='round' stroke-dasharray='${(c * frac).toFixed(1)} ${c.toFixed(1)}' transform='rotate(-90 16 16)'/>`
    : `<circle cx='16' cy='16' r='12' fill='none' stroke='${color}' stroke-width='4'/>`;
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>${ring}<circle cx='16' cy='16' r='5' fill='${color}'/></svg>`;
  const link = document.querySelector('link[rel="icon"]');
  if (link) link.href = `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

// A status colour from the stylesheet (--ok, --warn, --bad), so the tab icon,
// the fleet rings and the print check follow Settings › Look › Status
// colours. `fallback` is for before the stylesheet has loaded.
function stateColour(name, fallback) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();
  return v || fallback;
}

// The accent colour swaps the CSS custom properties every accent-coloured
// element reads.

// Blue is the default. Each accent has its own text-on-fill colour ("on") and
// text colour, measured for WCAG AA.
const ACCENTS = [
  // darkText: the accent as text on the dark theme's panels (#18212d), 7:1 or better.
  {
    id: 'blue',
    label: 'Sky Blue',
    hex: '#4a8df8',
    light: '#7db2ff',
    on: '#04122b',
    text: '#1d5fc8',
    darkText: '#9cc4ff'
  },
  {
    id: 'orange',
    label: 'Snapmaker Orange',
    hex: '#ff7a2f',
    light: '#ff9c66',
    on: '#2a1200',
    text: '#a8430a',
    darkText: '#ffb48a'
  },
  {
    id: 'red',
    label: 'Signal Red',
    hex: '#c8102e',
    light: '#d42640',
    on: '#ffffff',
    text: '#a50d26',
    darkText: '#ff9aa6'
  },
  {
    id: 'green',
    label: 'Grass Green',
    hex: '#2f9e44',
    light: '#5cc16f',
    on: '#04200c',
    text: '#1d6d31',
    darkText: '#8fdc9f'
  }
];

// Only a colour you picked is remembered. The old key was written on every
// load, so every browser had "orange" stored; a red or green there was a
// choice and still counts.
const ACCENT_KEY = 'dejavu1.accent-choice';
const OLD_ACCENT_KEY = 'dejavu1.accent';

// "Spool" takes the accent from the filament on the selected printer's
// toolhead. The colour goes into OKLCH with its lightness and strength
// clamped, so buttons stay readable: the fill between 56 and 70 per cent
// lightness with white or near-black text, and the accent as text darkened for
// light panels and lightened for dark ones until it meets 4.5:1 and 7:1. A
// white, black or grey spool has too little colour and keeps Sky Blue, as does
// a printer with no spool seen yet in this browser.
const SPOOL_KEY = 'dejavu1.accent-spool-last';
const spoolAccent = { hex: null, head: null };

function srgbToLinear(c) {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function linearToSrgb(c) {
  return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055;
}

function hexToOklch(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || '').trim());
  if (!m) return null;
  const [r, g, b] = [0, 2, 4].map(i => srgbToLinear(parseInt(m[1].slice(i, i + 2), 16) / 255));
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const mm = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l + 0.793617785 * mm - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * mm + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * mm - 0.808675766 * s;
  return { l: L, c: Math.hypot(A, B), h: Math.atan2(B, A) };
}

// OKLCH back to #rrggbb; out-of-range colours lose strength (chroma) until
// they fit, so the hue stays the spool's.
function oklchToHex(L, C, h) {
  for (let c = C; c >= 0; c -= 0.005) {
    const A = c * Math.cos(h),
      B = c * Math.sin(h);
    const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
    const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
    const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
    const rgb = [
      4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s
    ];

    if (rgb.every(v => v >= -0.0005 && v <= 1.0005)) {
      return (
        '#' +
        rgb
          .map(v =>
            Math.round(Math.min(1, Math.max(0, linearToSrgb(Math.min(1, Math.max(0, v))))) * 255)
              .toString(16)
              .padStart(2, '0')
          )
          .join('')
      );
    }
  }

  return null;
}

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map(i => srgbToLinear(parseInt(hex.slice(i, i + 2), 16) / 255));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}

// The accent set for a spool colour, or null when the spool has too little
// colour to tint with.
function accentFromSpool(hex) {
  const o = hexToOklch(hex);
  if (!o || o.c < 0.04) return null;
  let fillL = Math.min(0.7, Math.max(0.56, o.l));
  let fill = oklchToHex(fillL, Math.min(o.c, 0.17), o.h);
  const light = oklchToHex(Math.min(0.82, fillL + 0.1), Math.min(o.c, 0.14), o.h);
  let text = null,
    darkText = null;

  for (let L = 0.5; L >= 0.2 && !text; L -= 0.02) {
    const t = oklchToHex(L, Math.min(o.c, 0.14), o.h);
    if (t && contrast(t, '#fbfbfc') >= 4.5 && contrast(t, '#eceef1') >= 4.5) text = t;
  }
  for (let L = 0.8; L <= 0.97 && !darkText; L += 0.02) {
    const t = oklchToHex(L, Math.min(o.c, 0.12), o.h);
    if (t && contrast(t, '#18212d') >= 7) darkText = t;
  }
  if (!fill || !light || !text || !darkText) return null;
  const on = contrast(fill, '#ffffff') >= contrast(fill, '#0b0f14') ? '#ffffff' : '#0b0f14';

  // The words on a button need 4.5:1: move the fill away from the text colour
  // until they have it.
  for (let i = 0; i < 20 && contrast(fill, on) < 4.5; i++) {
    fillL += on === '#ffffff' ? -0.01 : 0.01;
    fill = oklchToHex(fillL, Math.min(o.c, 0.17), o.h) || fill;
  }
  if (contrast(fill, on) < 4.5) return null;

  return { id: 'spool', label: 'The spool on the toolhead', hex: fill, light, on, text, darkText };
}

// Called with every live state: remembers the colour on the toolhead and
// re-tints when it changed.
function followSpool(state) {
  const head =
    state && state.active_toolhead && state.toolheads
      ? state.toolheads[state.active_toolhead]
      : null;
  const hex =
    head && /^#[0-9a-f]{6}$/i.test(head.filament_color_hex || '')
      ? head.filament_color_hex.toLowerCase()
      : null;
  if (!hex || (hex === spoolAccent.hex && state.active_toolhead === spoolAccent.head)) return;
  spoolAccent.hex = hex;
  spoolAccent.head = state.active_toolhead;
  // demo colours are not kept for a real printer's visit
  if (!demoOn && !state.demo) store.set(SPOOL_KEY, hex);
  if (
    document.documentElement.dataset.accent === 'spool' ||
    document.documentElement.dataset.accentChoice === 'spool'
  )
    applyAccent('spool');
}

function applyAccent(id) {
  let accent = ACCENTS.find(a => a.id === id) || ACCENTS[0];
  const note = $('accent-spool-note');

  if (id === 'spool') {
    const hex = spoolAccent.hex || store.get(SPOOL_KEY);
    const fromSpool = accentFromSpool(hex);

    accent = fromSpool || ACCENTS[0];
    document.documentElement.dataset.accentChoice = 'spool';
    if (note) {
      note.hidden = false;
      note.textContent = fromSpool
        ? spoolAccent.head
          ? I18n.t('Following the spool on {head}.', { head: spoolAccent.head })
          : 'Following the last spool seen on the toolhead.'
        : hex
          ? 'This spool has too little colour to tint with, so Sky Blue stays until a coloured spool is on the toolhead.'
          : 'Sky Blue stays until a printer has a head on the toolhead.';
    }
  } else {
    delete document.documentElement.dataset.accentChoice;
    if (note) note.hidden = true;
  }

  document.documentElement.style.setProperty('--accent', accent.hex);
  document.documentElement.style.setProperty('--accent-light', accent.light);
  document.documentElement.style.setProperty('--on-accent', accent.on);
  const dark = document.documentElement.getAttribute('data-theme') === 'dark';

  document.documentElement.style.setProperty('--accent-text', dark ? accent.darkText : accent.text);
  document.documentElement.dataset.accent = accent.id;
  const picked = document.documentElement.dataset.accentChoice || accent.id;

  document.querySelectorAll('.accent-swatch').forEach(el => {
    el.classList.toggle('is-active', el.dataset.accent === picked);
    el.setAttribute('aria-pressed', String(el.dataset.accent === picked));
  });
}

function initPreferences() {
  const host = $('accent-swatches');
  host.innerHTML =
    ACCENTS.map(
      a => `
    <button class="accent-swatch" type="button" data-accent="${a.id}" aria-label="${esc(a.label)}"
            style="background:${a.hex};"></button>
  `
    ).join('') +
    `<button class="accent-swatch accent-swatch-spool" type="button" data-accent="spool"
            aria-label="The spool on the toolhead" title="The spool on the toolhead"></button>`;
  host.querySelectorAll('.accent-swatch').forEach(btn => {
    btn.addEventListener('click', () => {
      applyAccent(btn.dataset.accent);
      store.set(ACCENT_KEY, btn.dataset.accent);
    });
  });

  const old = store.get(OLD_ACCENT_KEY);

  applyAccent(store.get(ACCENT_KEY) || (old === 'red' || old === 'green' ? old : 'blue'));
  window.addEventListener('dv-state', e => followSpool(e.detail));

  // Light / Dark / System (theme-boot.js applies it before the page is drawn).
  const showTheme = () => {
    const pref = window.DVTheme ? DVTheme.get() : 'light';
    document.querySelectorAll('[data-theme-choice]').forEach(b => {
      const on = b.dataset.themeChoice === pref;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', String(on));
    });
  };

  document.querySelectorAll('[data-theme-choice]').forEach(b =>
    b.addEventListener('click', () => {
      if (window.DVTheme) DVTheme.set(b.dataset.themeChoice);
    })
  );
  window.addEventListener('dv-theme', () => {
    showTheme();
    applyAccent(
      document.documentElement.dataset.accentChoice || document.documentElement.dataset.accent
    );
  });

  showTheme();

  // Glass (the default) / Workbench / Control room (theme-boot.js applies it
  // before the page is drawn).
  const showLook = () => {
    const look = window.DVTheme ? DVTheme.look() : 'glass';
    document
      .querySelectorAll('[data-look-choice]')
      .forEach(b => b.setAttribute('aria-checked', String(b.dataset.lookChoice === look)));
  };

  document.querySelectorAll('[data-look-choice]').forEach(b =>
    b.addEventListener('click', () => {
      if (window.DVTheme) DVTheme.setLook(b.dataset.lookChoice);
    })
  );
  window.addEventListener('dv-ui', showLook);
  showLook();

  // Comfortable / Compact spacing (theme-boot.js applies it before the page is drawn).
  const showDensity = () => {
    const density = window.DVTheme ? DVTheme.density() : 'comfortable';
    document
      .querySelectorAll('[data-density-choice]')
      .forEach(b => b.setAttribute('aria-checked', String(b.dataset.densityChoice === density)));
  };

  document.querySelectorAll('[data-density-choice]').forEach(b =>
    b.addEventListener('click', () => {
      if (window.DVTheme) DVTheme.setDensity(b.dataset.densityChoice);
    })
  );
  window.addEventListener('dv-density', showDensity);
  showDensity();

  // Status colours and the Glass room's colour (theme-boot.js applies both
  // before the page is drawn).
  [
    ['states', 'statesChoice', 'dv-states', 'setStates'],
    ['room', 'roomChoice', 'dv-room', 'setRoom']
  ].forEach(([name, data, event, setter]) => {
    const attr = `data-${name}-choice`;

    const show = () => {
      const now = window.DVTheme ? DVTheme[name]() : '';
      document
        .querySelectorAll(`[${attr}]`)
        .forEach(b => b.setAttribute('aria-checked', String(b.dataset[data] === now)));
    };

    document.querySelectorAll(`[${attr}]`).forEach(b =>
      b.addEventListener('click', () => {
        if (window.DVTheme) DVTheme[setter](b.dataset[data]);
      })
    );
    window.addEventListener(event, show);
    show();
  });

  window.addEventListener('dv-states', () => {
    tabMirror.icon = null;
  });

  const setUnits = unit => {
    tempUnit = unit;
    store.set(UNIT_KEY, unit);
    $('units-c').classList.toggle('active', unit === 'C');
    $('units-f').classList.toggle('active', unit === 'F');
    loadPrinterControl();
    renderOverviewControl(lastPrinterState);
  };

  $('units-c').addEventListener('click', () => setUnits('C'));
  $('units-f').addEventListener('click', () => setUnits('F'));
  setUnits(tempUnit);
}

// connection state

async function loadConnection() {
  const data = await getJSON('/api/connection');
  if (data.server_missing) return; // showServerMissing() has said so already
  const pill = $('conn');
  const label = $('conn-label');
  const wasReal = realOn;

  realOn = !!data.connected || (data.printers || []).some(p => p.connected);

  // with a real printer, demo data is a switch in Settings, Advanced
  document.body.classList.toggle('has-printer', realOn);

  // A printer that connects or drops while the page is open: open or close the
  // live connection to match.
  if (wasReal !== realOn && window.Workshop) setTimeout(() => Workshop.reconnect(), 0);

  pill.classList.toggle('is-live', !!data.connected);
  if (data.connected) {
    pill.classList.remove('is-demo');
    label.textContent = 'Connected';
    $('foot-state').textContent = 'Connected to Moonraker.';
  } else if (demoOn) {
    pill.classList.add('is-demo');
    label.textContent = 'Simulated';
    $('foot-state').textContent = 'Demo data: no printer connected, nothing is contacted.';
  } else {
    pill.classList.remove('is-demo');
    label.textContent = 'Not connected';
    $('foot-state').textContent = (data.printers || []).length
      ? data.message
      : 'No printer connected. Nothing is contacted.';
  }

  // Demo data stays labelled: the chip says Simulated, the switch beside it is
  // on, and this is the whole sentence.
  pill.title =
    demoOn && !data.connected
      ? 'Demo data: no printer is connected, so every figure is simulated.'
      : '';
}

// Without a server: a banner says what is missing and what still works, and
// every card that needs the server keeps its heading and says so in one line.
// The demo data switch is off, because the practice printers are on the server
// too.
const RUN_IT_URL = 'https://github.com/Jbyjre/Deja_VU1#install';
const BROWSER_ONLY =
  '[data-browser-only], [data-module-off], #sb-off, #ap-off, #demo-tools-card, #file-detail';

function needsServerNote(what) {
  return `<p class="needs-server-note">${what ? `${esc(what)} needs` : 'Needs'} the Deja Vu1 server, which isn't running at this address.
    <a href="${RUN_IT_URL}" target="_blank" rel="noopener">How to run it</a></p>`;
}

function needsServerEmpty(what) {
  return `
  <div class="empty is-off">
    <span class="empty-mark" aria-hidden="true"></span>
    <p class="empty-title">Needs the Deja Vu1 server</p>
    <p class="empty-sub">${esc(what ? `${what[0].toUpperCase()}${what.slice(1)} runs` : 'This runs')} on the server, which isn't running at this address.
      <a href="${RUN_IT_URL}" target="_blank" rel="noopener">How to run it</a></p>
  </div>`;
}

// Stands in an empty list whose read failed, where "none yet" would read as
// if everything in it were gone.
const didNotLoad = body => !body || (!!body.error && !body.module_disabled && !body.server_missing);

// Set by every card that says so; app-start.js reads again until none does.
let unreadSaid = false;

function unreadWords(body) {
  unreadSaid = true;
  const why = String((body && body.error) || 'Deja Vu1 isn’t answering').replace(/[.\s]+$/, '');
  return `This didn’t load: ${why}. It shows again as soon as that works.`;
}

const unreadList = body => `<p class="log-empty">${esc(unreadWords(body))}</p>`;

// Fields somebody types in. A tick, a list or a slider acts at once.
const TYPED =
  'textarea, input:not([type=checkbox], [type=radio], [type=range], [type=color], [type=file])';

// Something typed on the open screen and not sent yet. Drawing the screen
// again would lose it, so that waits, for three minutes at most.
let draft = null;
let draftAt = 0;

document.addEventListener('input', e => {
  const el = e.target;
  if (!el.matches(TYPED) || el.type === 'search' || !el.closest('main')) return;
  draft = el.value ? el : null;
  draftAt = Date.now();
});
document.addEventListener('submit', () => (draft = null));

const unsentDraft = () =>
  !!draft && draft.getClientRects().length > 0 && Date.now() - draftAt < 180000;

// Printers added by address (/api/fleet/registry, loaded by workshop.js):
// names and connection state, no figures.
let addedPrinters = [];

// The printer this screen is about, when it was added but isn't answering.
// "No printer connected" would read as if it had been removed.
function unreachablePrinter() {
  if (demoOn || serverMissing()) return null;
  // without a choice the server answers for the first one
  const chosen = addedPrinters.find(p => p.id === currentPrinter) || addedPrinters[0];
  return chosen && !chosen.connected ? chosen : null;
}

async function loadAddedPrinters() {
  const data = await getJSON('/api/fleet/registry').catch(() => null);
  if (data && Array.isArray(data.printers)) addedPrinters = data.printers;
}

// Why a printer is silent, what to try, and what Deja Vu1 does meanwhile. A
// reason that ends in a question or names a setting has the advice in it.
function whatNow(why, hint) {
  const reason = String(why).replace(/([^?])[.\s]*$/, '$1.');
  const advice =
    hint ||
    (/\?$|Local Network/.test(reason)
      ? ''
      : 'Check that it is on, and on the same Wi-Fi as this computer.');

  return `${advice ? `${reason} ${advice}` : reason} Deja Vu1 keeps trying, and looks for it at a new address too.`;
}

/* [title, sub] for a printer that was added but isn't answering. */
function unreachableWords(p) {
  const why = String(p.link || '')
    .replace(/^Not connected:\s*/i, '')
    .replace(/[.\s]+$/, '');
  if (!why || /^connecting/i.test(why)) {
    return [`Connecting to ${p.name}…`, 'This takes a few seconds once it is switched on.'];
  }

  // When the two addresses show they are on different networks, that is the
  // likely reason, so it is said first.
  const hint = p.network_hint && (p.network_hint.short || p.network_hint.words);

  return [`${p.name} isn't answering`, whatNow(why, hint)];
}

const retryButton = p =>
  `<button type="button" class="btn small" data-retry-printer="${esc(p.id)}">Try again now</button>`;

// Why there is nothing to show from the printer: the read failed (body is what
// came back), an added printer is silent, or there is none.
function noPrinterWords(otherwise, body = {}) {
  if (didNotLoad(body)) return unreadWords(body);
  if (body.error) return body.error;
  const away = unreachablePrinter();
  return away ? unreachableWords(away).join('. ') : otherwise;
}

// Safari on a Mac loses WebGL in Lockdown Mode, which has a switch per website.
function no3dWords() {
  return /Macintosh/.test(navigator.userAgent)
    ? 'This browser can’t draw in 3D right now: its WebGL is off. Is this Mac in Lockdown Mode? Then open Settings for this website in Safari’s menu and untick Enable Lockdown Mode. Another browser may work too.'
    : 'This browser can’t draw in 3D right now: its WebGL is off. Turn on hardware acceleration in the browser’s settings, or try another browser.';
}

// "Try again now": ends the wait before the next attempt, then says how it
// went. Nothing saved changes.
async function retryPrinter(id, button) {
  const label = button.textContent;

  button.disabled = true;
  button.textContent = 'Trying…';
  const r = await postJSON('/api/printers/retry', { printer: id });
  let up = r.ok && r.body.connected;

  for (let i = 0; r.ok && !up && i < 5; i++) {
    await new Promise(done => setTimeout(done, 1200));
    await loadAddedPrinters();
    up = addedPrinters.some(p => p.id === id && p.connected);
  }

  const p = addedPrinters.find(x => x.id === id);

  if (up) toast('The printer is connected', 'ok');
  else if (r.ok && p) toast(unreachableWords(p).join('. '), 'bad', 9000);
  else toast(r.body.error || 'Could not try again', 'bad', 7000);
  button.disabled = false;
  button.textContent = label;
}

/* "No printer" wording, unless there's no server to have a printer at all. */
function noPrinterEmpty(sub, what) {
  return serverMissing() ? needsServerEmpty(what) : EMPTY('No printer connected', sub);
}

function showServerMissing() {
  document.body.classList.add('no-server');
  $('server-banner').hidden = false;

  const toggle = $('demo-toggle');

  demoOn = false; // the remembered choice is kept for when the server is back
  toggle.checked = false;
  toggle.disabled = true;
  toggle.closest('.switch').title =
    "Demo data runs on the Deja Vu1 server, which isn't running at this address.";
  toggle.setAttribute('aria-describedby', 'server-banner-text');

  const pill = $('conn');

  pill.classList.remove('is-demo');
  pill.classList.add('is-offline');
  $('conn-label').textContent = 'No server';
  $('printer-chip').hidden = true;
  $('foot-state').textContent =
    "Browser-only preview: the Deja Vu1 server isn't running at this address.";
  $('rb-text').textContent = 'Browser-only preview: no printer or demo farm without the server.';

  document.querySelectorAll('.tab-panel section.card').forEach(card => {
    if (card.matches(BROWSER_ONLY) || card.querySelector(':scope > .needs-server-note')) return;
    card.classList.add('needs-server');
    const head = card.querySelector(':scope > .card-head');
    if (head) head.insertAdjacentHTML('afterend', needsServerNote());
    else
      card.insertAdjacentHTML(
        'afterbegin',
        needsServerNote(card.dataset.serverWhat || card.querySelector('h2')?.textContent.trim())
      );
  });

  if (window.Workshop) Workshop.reconnect();
}

function initServerBanner() {
  document
    .querySelectorAll('#server-banner [data-go]')
    .forEach(b => b.addEventListener('click', () => showTab(b.dataset.go)));
  $('server-retry').addEventListener('click', async e => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = 'Checking…';
    let here = false;

    try {
      const r = await fetch('/api/health', { cache: 'no-store' });
      here = r.status !== 404 && (r.headers.get('content-type') || '').includes('application/json');
    } catch (_) {
      here = false;
    }

    if (here) {
      location.reload();
      return;
    }
    btn.disabled = false;
    btn.textContent = 'Check again';
    toast('Still no server at this address.', 'warn');
  });
}

// tabs

const TAB_KEY = 'dejavu1.tab';

// What each screen is for, behind the ? button (kept in the toolbar's hidden
// holder, pagebar.js).
const TAB_NAMES = {
  overview: 'Overview',
  fleet: 'Printers',
  control: 'Printer',
  files: 'Files',
  studio: 'Photo studio',
  models: 'Models',
  ai: 'AI',
  automations: 'Automations',
  maintenance: 'Maintenance',
  prefs: 'Preferences',
  modules: 'Settings',
  games: 'Games',
  slicer: 'Slicer',
  screen: 'Printer screen'
};
// Screens with many cards open on their first part, with buttons for the
// others and "Everything". Cards are sorted by title or id, so one that
// another script adds later lands in its part, and one no rule names joins the
// first. Whatever scrolls to a card in a hidden part (search, tours, "Slice…")
// opens that part first.
const SECTIONS = {
  control: [
    [
      'control',
      'Control',
      [
        '#pp-head',
        '#twin-card',
        '#pp-camera-card',
        '#pp-move',
        '#pp-heaters',
        '#pp-extrude',
        '#pp-tune',
        '#pp-outputs',
        '#pp-mesh',
        '#pp-heads',
        '#pp-calibrate',
        '#pp-macros',
        '#pp-console',
        '#pp-print',
        '#ctrl-plate'
      ]
    ],
    ['live', 'Live readings', ['#telemetry', '#chamber-card']],
    [
      'history',
      'Prints & upkeep',
      ['#prints-card', '#insights-card', 'ready to print', 'print cost']
    ],
    ['camera', 'Camera & time-lapses', ['#camera-card', '#timelapse-card']]
  ],
  fleet: [
    ['printers', 'All printers', ['your printers', '#fleet-add-card', 'add a printer']],
    ['desk', 'Farm', ['#tab-desk']],
    ['farmhistory', 'Farm history', ['farm history']],
    ['sandbox', 'Practice printers', ['#tab-sandbox']]
  ],
  // prettier-ignore
  files: [
    ['projects', 'Projects', ['#projects-card']],
    ['onprinter', 'On the printer', ['#printer-files-card']],
    ['library', 'Library', ['#orca-import', '#convert-card', 'file library', '#file-detail', '#studio-link']],
    ['jobs', 'Queue', ['print queue']],
  ],
  slicer: [
    ['prepare', 'Prepare', ['#sl-prepare']],
    ['preview', 'Preview', ['#sl-preview']]
  ],
  maintenance: [
    ['upkeep', 'Maintenance', ['maintenance', '#error-codes', '#logbook', 'swapped a nozzle']],
    ['filament', 'Filament', ['#tab-filament']]
  ],
  // Settings' groups. A card no rule names joins the first. #fleet-add-card
  // (find, test and add a printer) lives in All printers, and settings.js
  // moves it here while Settings is open.
  modules: [
    [
      'connection',
      'Printers & connection',
      ['#fleet-add-card', '#watch-only-card', '#practice-card', '#halt-card', 'printer firmware']
    ],
    ['look', 'Look', ['#appearance-card', '#screen-look-card']],
    ['prefs', 'Preferences', ['#prefs-card', '#layout-card']],
    ['phone', 'Phone & away', ['#phone-install-card', 'paired devices', '#remote-card']],
    ['security', 'Security', ['#security-card']],
    [
      'alerts',
      'Alerts & smart home',
      ['notifications', 'sounds', 'radio', 'wled bridge', 'home assistant bridge']
    ],
    ['tester', 'Tester mode', ['#tester-card']],
    ['updates', 'Updates', ['#version-card', '#desktop-card', '#about-card']],
    ['plugins', 'Plugins', ['#plugins-card']],
    ['yours', 'Your changes', ['#yours-card']],
    [
      'advanced',
      'Advanced',
      ['#ai-apps-card', '#demo-card', '#demo-tools-card', '#memory-card', 'optional extras']
    ],
    ['help', 'Help', ['.setup-settings', '#privacy-card']]
  ]
};
const SECTION_KEY = 'dejavu1.section.';

// Fixed ids for each screen's row of parts, so tours can point at them.
const SECTION_BAR_IDS = {
  control: 'sec-control',
  fleet: 'sec-fleet',
  files: 'sec-files',
  maintenance: 'sec-maintenance',
  modules: 'sec-modules',
  slicer: 'sec-slicer'
};

window.Sections = (() => {
  const chosen = {};
  const UNIT = 'section.card, section.stats, .tab-sub';
  const unitsOf = panel =>
    [...panel.querySelectorAll(UNIT)].filter(u => !u.parentElement.closest(UNIT));

  const titleOf = u => {
    const h = u.querySelector('h2');
    if (!h) return '';
    const own = h.cloneNode(true); // the title's own words, without its help button or hidden text
    own.querySelectorAll('.xp-btn, .sr-only, .vc-badge').forEach(n => n.remove());
    return I18n.englishText(own).replace(/\s+/g, ' ').trim().toLowerCase();
  };

  const matches = (u, rule, title) =>
    rule[0] === '#'
      ? u.id === rule.slice(1)
      : rule[0] === '.'
        ? u.classList.contains(rule.slice(1))
        : title.startsWith(rule);

  function groupOf(tab, unit) {
    const title = titleOf(unit);
    const hit = SECTIONS[tab].find(([, , rules]) => rules.some(r => matches(unit, r, title)));
    return (hit || SECTIONS[tab][0])[0];
  }

  function apply(tab) {
    const panel = $(`tab-${tab}`),
      groups = SECTIONS[tab];
    if (!panel || !groups) return;
    const now = chosen[tab];

    panel.classList.toggle('sec-one', now !== 'all');
    const units = unitsOf(panel);
    const wrappers = new Set();

    units.forEach(u => {
      u.classList.toggle('sec-off', now !== 'all' && groupOf(tab, u) !== now);
      for (let p = u.parentElement; p && p !== panel; p = p.parentElement) wrappers.add(p);
    });

    // A grid or column whose every card is in another part goes too, so no gap is left.
    wrappers.forEach(w =>
      w.classList.toggle(
        'sec-off',
        units.some(u => w.contains(u)) &&
          units.every(u => !w.contains(u) || u.classList.contains('sec-off'))
      )
    );

    // A two-column row left with one card gives it the whole width.
    panel
      .querySelectorAll('.grid-2')
      .forEach(g =>
        g.classList.toggle(
          'sec-single',
          [...g.children].filter(c => !c.hidden && !c.classList.contains('sec-off')).length === 1
        )
      );

    // the row of parts is in the page bar (#pb-tabs)
    const bar = $(SECTION_BAR_IDS[tab]);

    if (bar)
      bar
        .querySelectorAll('button')
        .forEach(b => b.setAttribute('aria-pressed', String(b.dataset.sec === now)));
  }

  function choose(tab, key, remember = true) {
    if (!SECTIONS[tab] || (key !== 'all' && !SECTIONS[tab].some(([k]) => k === key))) return;
    const panel = $(`tab-${tab}`),
      was = new Set(unitsOf(panel).filter(u => u.classList.contains('sec-off')));

    chosen[tab] = key;
    if (remember) store.set(SECTION_KEY + tab, key);
    apply(tab);
    window.dispatchEvent(new CustomEvent('dv-section', { detail: { tab, key } }));

    // fade in the cards that just appeared, and not on the 5-second refresh
    unitsOf(panel)
      .filter(u => was.has(u) && !u.classList.contains('sec-off'))
      .forEach(u => {
        u.classList.remove('sec-enter');
        void u.offsetWidth;
        u.classList.add('sec-enter');

        const done = e => {
          if (e.target === u) {
            u.classList.remove('sec-enter');
            u.removeEventListener('animationend', done);
          }
        };

        u.addEventListener('animationend', done);
      });
  }

  /* Opens the part that holds `el`, so it can be seen. */
  function reveal(el) {
    const panel = el?.closest?.('.tab-panel');
    const tab = panel?.id.replace(/^tab-/, '');
    if (!tab || !SECTIONS[tab] || !el.closest('.sec-off')) return;
    const unit =
      el.matches(UNIT) && !el.parentElement.closest(UNIT)
        ? el
        : unitsOf(panel).find(u => u.contains(el));
    if (unit) choose(tab, groupOf(tab, unit));
  }

  function init() {
    for (const tab of Object.keys(SECTIONS)) {
      const panel = $(`tab-${tab}`);
      if (!panel) continue;
      const saved = store.get(SECTION_KEY + tab);

      // "Everything" is gone from the parts row, so a remembered "all" opens
      // the first part.
      chosen[tab] = SECTIONS[tab].some(([k]) => k === saved) ? saved : SECTIONS[tab][0][0];
      const bar = document.createElement('nav');

      bar.className = 'sec-bar';
      bar.id = SECTION_BAR_IDS[tab];
      bar.dataset.tab = tab;
      bar.hidden = true;
      bar.setAttribute('aria-label', `Parts of ${TAB_NAMES[tab] || tab}`);
      bar.innerHTML = `<div class="sec-track">${[...SECTIONS[tab], ['all', 'Everything']]
        .map(
          ([k, label]) =>
            `<button type="button" data-sec="${k}" aria-pressed="false"${k === 'all' ? ' class="sec-all"' : ''}>${esc(label)}</button>`
        )
        .join('')}</div>`;
      bar.addEventListener('click', e => {
        const b = e.target.closest('button[data-sec]');
        if (!b) return;
        choose(tab, b.dataset.sec);
        b.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      });

      // the slim bar at the top; the panel itself only if the page has none
      const home = $('pb-tabs');

      if (home) home.append(bar);
      else {
        bar.hidden = false;
        panel.prepend(bar);
      }

      apply(tab);

      // Cards drawn later (telemetry, logbook, the farm desk…) are sorted as
      // they arrive.
      let queued = 0;

      new MutationObserver(records => {
        if (
          queued ||
          !records.some(r => [...r.addedNodes].some(n => n.nodeType === 1 && n.matches(UNIT)))
        )
          return;

        queued = requestAnimationFrame(() => {
          queued = 0;
          apply(tab);
        });
      }).observe(panel, { childList: true, subtree: true });
    }

    // Every way of jumping to a card (search, tours, links) goes through
    // scrollIntoView.
    const scrollTo = Element.prototype.scrollIntoView;

    Element.prototype.scrollIntoView = function (...args) {
      // A folded section (<details>) opens when something points into it.
      const fold = this.closest && this.closest('details:not([open])');
      if (fold && fold !== this) fold.open = true;
      if (window.Panes && Panes.unfold) Panes.unfold(this); // a folded Printer section opens too
      if (this.closest && this.closest('.sec-off')) reveal(this);
      return scrollTo.apply(this, args);
    };
  }

  return { init, reveal, choose, current: tab => chosen[tab] };
})();

function initTabs() {
  Sections.init();
  const tabs = document.querySelectorAll('.navtab[data-tab]');
  const panels = document.querySelectorAll('.tab-panel');

  // Old names of screens that became a section (a remembered tab, a "Slice…"
  // button, another device's handoff) open the parent tab and scroll there.
  const FOLDED = {
    sandbox: 'fleet',
    autoprint: 'slicer',
    layerplan: 'slicer',
    filament: 'maintenance',
    prefs: 'modules'
  };

  function show(requested, initial = false) {
    const name = FOLDED[requested] || requested;
    tabs.forEach(t => {
      t.classList.toggle('active', t.dataset.tab === name);
      if (t.dataset.tab === name) t.setAttribute('aria-current', 'page');
      else t.removeAttribute('aria-current');
    });
    panels.forEach(p => {
      p.hidden = p.id !== `tab-${name}`;
    });
    // the Slicer alone on the product page changes nothing in the whole demo
    if (!window.DVDemoOnly) store.set(TAB_KEY, name);
    document.body.dataset.tab = name;

    // The top of the page: the banner on Overview, the slim bar with this
    // screen's parts elsewhere. theme-boot.js already chose from the link;
    // pagebar.js settles it once the sidebar has opened the screen.
    if (!initial) document.documentElement.dataset.page = name === 'overview' ? 'overview' : 'page';
    document.querySelectorAll('#pb-tabs > .sec-bar').forEach(b => {
      b.hidden = b.dataset.tab !== name;
    });
    if (name === 'games') startCurrentGame();
    else stopCurrentGame();
    if (window.Workshop) Workshop.onTab(name);
    window.dispatchEvent(new CustomEvent('dv-tab', { detail: { tab: name } }));

    // Open the part, wait until the cards above have filled in, then scroll,
    // or the section slides away.
    if (FOLDED[requested]) {
      Sections.reveal($(`tab-${requested}`)?.querySelector('h2') || $(`tab-${requested}`));
      setTimeout(() => $(`tab-${requested}`)?.scrollIntoView({ block: 'start' }), 350);
    }
  }

  window.showTab = show;

  tabs.forEach(t => t.addEventListener('click', () => show(t.dataset.tab)));
  $('overview-pair-btn').addEventListener('click', () => window.Phone && Phone.open());

  // Preferences → Open on: a fixed screen, or the one used last.
  const opening = store.get('dejavu1.pref.start');

  // the Printer screen is where a first start lands
  show(opening && opening !== 'last' ? opening : store.get(TAB_KEY) || 'control', true);
}

// status ribbon (always visible)

let lastPrinterState = null;

async function loadStatusRibbon() {
  renderStatusRibbon(await getJSON(api('/api/printer')));
}

// The printer chip (kept in the toolbar's hidden holder; the strip shows the
// same): the state, the progress and the finish time.
function renderChipStatus(data) {
  const chip = $('printer-chip'),
    status = $('pc-status'),
    bar = $('pc-progress');
  if (!chip || !status) return;
  const st = data && data.state ? (data.link_lost ? 'lost' : data.state) : 'none';
  if (chip.dataset.state !== st) chip.dataset.state = st;
  const running = st === 'printing' || st === 'paused';
  const finish = running ? doneAt(hoursLeft(data)) : '';
  const words =
    {
      printing: 'Printing',
      paused: 'Paused',
      complete: 'Finished',
      error: 'Stopped',
      ready: 'Ready',
      lost: 'No live link',
      none: ''
    }[st] || st;

  setText(status, running ? `${words} ${Math.round((data.progress || 0) * 100)}%` : words);
  setText($('pc-finish'), finish ? `done ${finish}` : '');
  const w = running || st === 'complete' ? `${((data.progress || 0) * 100).toFixed(1)}%` : '0%';
  if (bar && bar.style.width !== w) bar.style.width = w;
}

function renderStatusRibbon(data) {
  const ribbon = $('status-ribbon');
  const text = $('rb-text');
  const bar = $('rb-bar');
  const fill = $('rb-bar-fill');
  const pct = $('rb-pct');

  drawSafely('The printer button', () => renderChipStatus(data));
  if (!hasData(data) || !data.state) {
    ribbon.classList.remove('is-live');
    const away = unreachablePrinter();

    text.textContent = serverMissing()
      ? 'Browser-only preview: no printer or demo farm without the server.'
      : away
        ? `${unreachableWords(away)[0]}. Retrying by itself.`
        : 'No printer connected.';
    bar.hidden = true;
    pct.hidden = true;
    $('rb-done').hidden = true;
    lastPrinterState = null;
    mirrorInTab(null);
    renderOverviewControl(null);

    return;
  }

  lastPrinterState = data;
  mirrorInTab(data);
  const isPrinting = data.state === 'printing';

  ribbon.classList.toggle('is-live', isPrinting);

  if (data.state === 'ready' || data.state === 'error') {
    setText(
      text,
      data.state === 'error' ? `Error: ${data.state_message || ''}` : 'Ready for a print.'
    );
    bar.hidden = true;
    pct.hidden = true;
    $('rb-done').hidden = true;
  } else {
    const word = { paused: 'Paused', complete: 'Finished' }[data.state] || 'Printing';
    const who = data.printer_name ? data.printer_name + ' · ' : '';

    setText(
      text,
      `${who}${word}: ${data.current_file || 'unknown file'}` +
        (data.link_lost ? ' · no live link, last reading' : '')
    );
    bar.hidden = false;
    pct.hidden = false;

    // Eases like the other progress visuals (Workshop.tween: each frame closes
    // a fixed fraction of the gap), so switching printers glides.
    const setFill = v => {
      fill.style.width = `${(v * 100).toFixed(2)}%`;
    };

    if (window.Workshop && Workshop.tween) Workshop.tween('ribbon', data.progress, setFill);
    else setFill(data.progress);
    setText(pct, `${Math.round(data.progress * 100)}%`);
    const finish = doneAt(hoursLeft(data));

    setText($('rb-done'), finish ? `done ${finish}` : '');
    $('rb-done').hidden = !finish;
  }

  drawSafely('Printer control on Overview', () => renderOverviewControl(data));
  drawSafely('The Control screen', () => renderControlTab(data));
}

// Which floating parts are showing, for stylesheet rules such as
// body[data-shown~="quick"]. With body:has(.quick-actions:not([hidden])) the
// browser checked the whole page again on every changed reading, which took
// most of a phone's time, so no rule asks :has() of html or body
// (tests/test_dark_theme.py). The names change before the next frame.
(() => {
  const PARTS = {
    quick: '#quick-actions',
    more: '#more-sheet',
    pill: 'body > .live-pill',
    orb: '#link-orb',
    sheet: '.cp-sheet',
    part: '.tt-sheet',
    plate: '#twin-plate-off'
  };

  const mark = () => {
    const shown = Object.keys(PARTS)
      .filter(name => document.querySelector(PARTS[name] + ':not([hidden])'))
      .join(' ');
    if ((document.body.dataset.shown || '') !== shown) document.body.dataset.shown = shown;
  };

  const known = Object.values(PARTS).join() + ', .tt-card, .live-pill';

  new MutationObserver(changes => {
    if (changes.some(c => c.target.matches(known))) mark();
  }).observe(document.body, {
    subtree: true,
    attributes: true,
    attributeFilter: ['hidden', 'class']
  });

  // a narrow window moves the pill and turns a part's card into a sheet
  window.addEventListener('resize', mark);
  mark();
})();
