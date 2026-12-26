// Start-up, the 5-second refresh and the "program stopped answering" notice.
// The last of the app-*.js files; shares the global names of the ones before
// it.
// start up

// These files are also published as a plain website (Cloudflare Pages) without
// a Python server. The dashboard has nothing to show there, so it hands over
// to the product page. Only a 404 for /api/modules means that; a server that
// is down or unreachable keeps the dashboard and "Could not reach the
// backend". ?demo and ?dashboard skip the hand-over.
if (!['dashboard', 'demo'].some(k => new URLSearchParams(location.search).has(k))) {
  fetch('/api/modules', { cache: 'no-store' })
    .then(r => {
      if (r.status === 404) location.replace('welcome.html');
    })
    .catch(() => {});
}

// The time at the bottom is when the printer was last heard from. It used to
// change only on a full refresh and sat at 3:50:28 at 4:02 while readings kept
// arriving. Now every live reading moves it, at most once a second, and the
// 5-second refresh keeps it going without a printer.
let stampAt = 0;

function stampNow() {
  const now = Date.now();
  if (now - stampAt < 1000) return;
  stampAt = now;
  const el = $('stamp');
  if (el) {
    el.textContent = `Updated ${new Date(now).toLocaleTimeString()}`;
    el.dateTime = new Date(now).toISOString();
  }
}

window.addEventListener('dv-state', stampNow);

// The cards draw with names from files further down the page, and on a slow
// computer an answer can arrive before the last file. So the first refresh
// asks straight away and draws once every file is in.
const filesIn =
  document.readyState === 'loading'
    ? new Promise(done => document.addEventListener('DOMContentLoaded', done, { once: true }))
    : Promise.resolve();

async function refreshAll() {
  try {
    await loadConnection();
    await filesIn;

    // Before the cards draw: an added printer that isn't answering is named in them.
    if (!liveData()) await loadAddedPrinters();
    await Promise.all([
      loadMaintenance(),
      loadRings(),
      loadColorCheck(),
      loadStatusRibbon(),
      loadFilament(),
      loadCompare(),
      loadModules(),
      loadDevices(),
      loadUpdates(),
      loadPrinterControl(),
      loadCost()
    ]);

    if (window.Workshop) await Workshop.refresh();
    stampNow();
  } catch (err) {
    // A lost server is shown by watchServer's strip; only a real fault in a
    // screen's code is logged.
    if (err && err.quiet === true) return;
    console.error('Dashboard failed to load:', err);
    $('foot-state').textContent = 'Could not reach the backend.';
  }
}

// Segmented controls mark the chosen option with .active, and screen readers
// need aria-pressed. One observer keeps the two in step for every
// .pill-toggle.
function initPressedSync() {
  const sync = b => {
    // A radio reports its choice with aria-checked (set where it is chosen);
    // aria-pressed is not allowed on it.
    if (b.getAttribute('role') === 'radio') b.removeAttribute('aria-pressed');
    else b.setAttribute('aria-pressed', String(b.classList.contains('active')));
  };

  const watch = new MutationObserver(records =>
    records.forEach(r => {
      if (r.target.tagName === 'BUTTON') sync(r.target);
    })
  );

  document.querySelectorAll('.pill-toggle').forEach(group => {
    group.querySelectorAll('button').forEach(sync);
    watch.observe(group, { subtree: true, attributes: true, attributeFilter: ['class'] });
  });
}

function initDemoToggle() {
  const toggle = $('demo-toggle');

  // ?demo on your own copy shows the sample printers for this visit, without
  // changing the saved choice.
  if (new URLSearchParams(location.search).has('demo')) demoOn = true;
  toggle.checked = demoOn;
  const mirror = $('demo-setting');

  if (mirror) {
    mirror.checked = demoOn;
    mirror.addEventListener('change', () => {
      toggle.checked = mirror.checked;
      toggle.dispatchEvent(new Event('change'));
    });
    toggle.addEventListener('change', () => {
      mirror.checked = toggle.checked;
    });
  }

  toggle.addEventListener('change', () => {
    demoOn = toggle.checked;
    store.set(STORE_KEY, demoOn ? '1' : '0');
    if (window.Workshop) Workshop.reconnect();
    refreshAll();
  });
}

serverReady();
initServerBanner();
initDemoToggle();
initPressedSync();
initTabs();
initPreferences();
initSpoolForm();
initSpoolLow();
initWatchOnly();
initRepeatSettings();
initPairing();
initNotifications();
initCostSettings();
initBridges();

// initGames() now runs inside games.js when the Games tab first opens.
trackHighlights();
refreshAll();
loadNotificationSettings();

// The printer's state arrives live (workshop.js, every 250 ms over the
// WebSocket). These panels are slower.
// An update can come from another page, a phone, automatic updates or the
// one-paste command, and an open page would go on running the old dashboard
// against the new server. So each page notices the new version and reloads, or
// offers to while something is being typed.
const updateWatch = { version: null, offered: false };

async function watchForUpdate() {
  if (serverMissing() || (typeof tourOn === 'function' && tourOn())) return;
  let info;

  try {
    info = await (await fetch('/api/app/info', { cache: 'no-store' })).json();
  } catch (_) {
    return;
  }

  showWatchOnly(info && info.watch_only);
  const v = info && info.version;
  if (!v) return;

  // The build changes too on the "newest builds" channel, where the number can
  // stay the same.
  const key = `${v}|${info.build || ''}`;

  if (!updateWatch.version) {
    updateWatch.version = key;
    return;
  }
  if (key === updateWatch.version || updateWatch.offered) return;
  updateWatch.offered = true;
  const el = document.activeElement;
  const typing =
    el && (el.isContentEditable || (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && el.value));

  if (typing || document.querySelector('dialog[open]')) {
    toast(`Deja Vu1 was updated to v${v}. Reload this page to use it.`, 'info', 60000, {
      action: { label: 'Reload', run: () => location.reload() }
    });
  } else {
    toast(`Deja Vu1 was updated to v${v}. Reloading this page…`, 'ok', 3000);
    setTimeout(() => location.reload(), 1500);
  }
}

let updateTicks = 0;

// When Deja Vu1 stops (its window closed, an update restarting, the computer
// asleep), an open page used to keep its old figures. Now a strip at the top
// says so, retries every 4 seconds, and after 20 seconds offers the page with
// the paste-in fix. When the program answers again the strip goes; if it
// restarted, the page reloads.
// how long the server must stay silent before the page says anything: a
// restart or a wake-up from sleep is over by then
const QUIET_MS = 10000;
// a request that ran out of time can be a computer with its hands full; only a
// refused one says that nothing is there
const BUSY_MS = 30000;
const serverWatch = { fails: 0, since: 0, pid: null, el: null, shown: false, stale: false };

function serverStrip(text, help, longGone = false) {
  if (!serverWatch.el) {
    const el = document.createElement('div');
    el.className = 'server-lost liquid-glass';
    el.setAttribute('role', 'status');
    el.innerHTML =
      '<i class="sl-dot" aria-hidden="true"></i><div class="sl-text"><b></b> <span></span> <a href="offline.html">How to start it again</a></div><a class="btn small primary sl-start" href="deja-vu1://start" hidden>Start Deja Vu1</a>';
    serverWatch.el = el;
  }

  // Between the top bar and the screen, so it covers nothing. A phone's page
  // scrolls as a whole: there it stays at the top of the window.
  const home = matchMedia('(max-width: 720px)').matches ? null : document.querySelector('.wrap');
  if (serverWatch.el.parentElement !== (home || document.body))
    (home || document.body).prepend(serverWatch.el);

  serverWatch.el.querySelector('b').textContent = text;
  serverWatch.el.querySelector('span').textContent = help;
  serverWatch.el.querySelector('a[href="offline.html"]').hidden = !longGone;

  // The start link only works on the computer Deja Vu1 runs on (it registers it there).
  serverWatch.el.querySelector('.sl-start').hidden =
    !longGone || !/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
  serverWatch.el.hidden = false;
}

// Who answers on this address. /api/app/alive is quick even while the server
// is busy with GitHub or the Windows Task Scheduler. An older server without
// it is asked the long way.
async function aliveInfo(signal) {
  for (const route of ['/api/app/alive', '/api/app/info']) {
    const r = await fetch(route, { cache: 'no-store', signal });
    if (r.status === 404) continue;
    return r.json();
  }

  return null;
}

function typingNow() {
  const el = document.activeElement;
  if (unsentDraft() || !el) return unsentDraft();
  return el.isContentEditable || ((el.tagName === 'SELECT' || el.matches(TYPED)) && !!el.value);
}

// again: the screen stays as it is (the Slicer keeps its view)
function readEverything(again) {
  unreadSaid = false;
  refreshAll();
  window.dispatchEvent(
    new CustomEvent('dv-tab', { detail: { tab: document.body.dataset.tab, again } })
  );
}

// A card that didn't load is read again at the next check, then half as often
// each time, down to once a minute.
let checksToSkip = 0;
let checksSkipped = 0;

function readUnread(later) {
  if (!unreadSaid) checksToSkip = 0;
  else if (!later && checksSkipped++ >= checksToSkip) {
    checksSkipped = 0;
    checksToSkip = Math.min(checksToSkip * 2 + 1, 15);
    readEverything(true);
  }
}

async function watchServer() {
  if (serverMissing() || (typeof tourOn === 'function' && tourOn())) return;
  let d = null;
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 6000);

  try {
    d = await aliveInfo(stop.signal);
  } catch (_) {
    d = null;
  }

  clearTimeout(timer);
  if (d && d.version) {
    if (window.YourChanges) YourChanges.noteStamp(d.your_changes);
    const restarted = serverWatch.pid && d.server_pid && d.server_pid !== serverWatch.pid;

    serverWatch.pid = d.server_pid || serverWatch.pid;
    // this page is from before the restart, so it reloads as soon as it can
    if (restarted) serverWatch.stale = true;
    if (serverWatch.shown || serverWatch.stale) {
      if (serverWatch.el) serverWatch.el.hidden = true;
      if (serverWatch.stale && !typingNow() && !document.querySelector('dialog[open]')) {
        toast('Deja Vu1 is back. Reloading this page…', 'ok', 3000);
        setTimeout(() => location.reload(), 1200);
        // only if the page had said it stopped
      } else if (serverWatch.shown) {
        toast('Deja Vu1 is answering again.', 'ok');
        serverWatch.shown = false;
        if (typingNow())
          unreadSaid = true; // at the next check without something half typed
        else readEverything(false);
      }
    }

    serverWatch.shown = false;
    serverWatch.fails = 0;
    readUnread(typingNow());

    return;
  }

  if (++serverWatch.fails === 1) serverWatch.since = Date.now();
  // a short loss passes without a word (failed reads ask for an early check,
  // so this counts time)
  if (Date.now() - serverWatch.since < (stop.signal.aborted ? BUSY_MS : QUIET_MS)) return;
  serverWatch.shown = true;
  let updating = 0;

  try {
    updating = Number(sessionStorage.getItem('dv-updating')) || 0;
  } catch (_) {
    updating = 0;
  }

  const secs = Math.round((Date.now() - serverWatch.since) / 1000);

  if (Date.now() - updating < 5 * 60 * 1000 && secs < 90)
    serverStrip(
      'Deja Vu1 is restarting after the update.',
      'This page carries on by itself in a moment. A print on your printer keeps going.'
    );
  else if (secs < 20) serverStrip('Deja Vu1 stopped answering.', 'Trying again every few seconds…');
  else if (/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname))
    serverStrip(
      'Deja Vu1 isn’t answering.',
      /Mac/.test(navigator.platform)
        ? 'Press Start Deja Vu1, or open it from the Applications folder. This page reconnects by itself.'
        : 'Press Start Deja Vu1. This page reconnects by itself.',
      true
    );
  else
    serverStrip(
      'Deja Vu1 isn’t answering.',
      'Start it again on the computer it runs on: open the dashboard there, or double-click the launcher. This page reconnects by itself.',
      true
    );
}

setInterval(watchServer, 4000);

setInterval(() => {
  loadConnection()
    .then(stampNow)
    .catch(() => {});
  if (updateTicks++ % 3 === 0) watchForUpdate();
  if (liveData()) {
    loadRings();
    loadColorCheck();
    loadCost();
    if (!window.Workshop || !Workshop.isLive()) loadStatusRibbon();
  }
}, 5000);
