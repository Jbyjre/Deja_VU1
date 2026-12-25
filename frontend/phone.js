// Open the dashboard on a phone. The sheet shows a QR code of this computer's
// address with a new one-time pairing code; the phone opens the link and pairs
// (?pair=, handled below), and this sheet says so. For typing it by hand it
// points out what goes wrong: a dot in place of the colon, or a missing
// "http://", turns the address into a web search. Opened from Overview and
// Settings › Phone & away; setup shows the same code on its own page (place).
'use strict';
window.Phone = (() => {
  let dialog = null,
    box = null, // where the code is drawn: the sheet's body or setup's page
    poll = 0,
    tick = 0,
    known = null,
    until = 0,
    link = null;

  function qrSvg(rows, label = 'QR code that opens this dashboard on your phone') {
    const n = rows.length,
      q = 4;
    let d = '';
    rows.forEach((row, y) => {
      for (let x = 0; x < n; x++) if (row[x] === '1') d += `M${x + q} ${y + q}h1v1h-1z`;
    });
    return `<svg viewBox="0 0 ${n + 2 * q} ${n + 2 * q}" role="img" aria-label="${esc(label)}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="${d}" fill="#0b1020"/></svg>`;
  }

  function build() {
    dialog = document.createElement('dialog');
    dialog.className = 'phone-dialog';
    dialog.setAttribute('aria-labelledby', 'phone-title');
    dialog.innerHTML = `
      <div class="phone-sheet">
        <header class="phone-head">
          <div><p class="eyebrow">Your phone</p><h2 id="phone-title">Point your phone’s camera here.</h2></div>
          <button type="button" class="guide-x" data-phone="close" aria-label="Close">×</button>
        </header>
        <div class="phone-body" id="phone-body"></div>
      </div>`;
    document.body.append(dialog);
    dialog.addEventListener('click', onClick);
    dialog.addEventListener('close', () => {
      if (!dialog.open) stop();
    });
    dialog.addEventListener('cancel', stop);
  }

  function onClick(e) {
    if (e.target === dialog) return close();
    const b = e.target.closest('[data-phone]');
    if (!b) return;
    const act = b.dataset.phone;

    if (act === 'close') close();
    else if (act === 'again') load();
    else if (act === 'copy' && link) {
      const text = link.origin.replace(/^https?:\/\//, '');
      copyText(text).then(ok =>
        ok ? toast('Address copied', 'ok') : toast(`Address: ${text}`, 'info', 8000)
      );
    }
  }

  function close() {
    if (dialog && dialog.open) dialog.close();
    stop();
  }

  function stop() {
    clearInterval(poll);
    clearInterval(tick);
    poll = tick = 0;
  }

  // "10.0.0.10:8000" with the colon picked out, because the colon is what
  // gets typed as a dot.
  function addressHtml(origin) {
    const bare = origin.replace(/^https?:\/\//, '');
    const at = bare.lastIndexOf(':');
    return at > 0 && !bare.endsWith(']')
      ? `${esc(bare.slice(0, at))}<b class="phone-colon" title="a colon, not a dot">:</b>${esc(bare.slice(at + 1))}`
      : esc(bare);
  }

  function render(data) {
    const inSheet = !!dialog && dialog.contains(box);
    if (!data.origin) {
      box.innerHTML = `<div class="phone-empty">
        <p><strong>This computer isn’t on a home network right now.</strong> A phone can only reach the dashboard when both are on the same Wi-Fi.</p>
        <p>Connect this computer to your home Wi-Fi or router, then press <b>Try again</b>.</p>
        <button type="button" class="btn primary" data-phone="again">Try again</button></div>`;
      return;
    }

    link = data;

    // The port and scheme of the address shown (a tunnel or proxy may differ
    // from the server's own).
    const shown = new URL(data.origin),
      port = shown.port,
      scheme = shown.protocol.replace(':', '');
    const others = (data.others || []).slice(0, 4);

    box.innerHTML = `
      <div class="phone-grid">
        <figure class="phone-qr">${qrSvg(data.qr)}<figcaption id="phone-timer" aria-live="off"></figcaption></figure>
        <div class="phone-steps">
          ${
            inSheet
              ? `<ol class="phone-list">
            <li><b>Join the same Wi-Fi</b> as this computer on your phone.</li>
            <li><b>Open the Camera</b> and point it at the code. Tap the link that pops up.</li>
            <li><b>That’s it.</b> The dashboard opens and your phone pairs itself.</li>
          </ol>`
              : ''
          }
          <p class="phone-status" id="phone-status" role="status"><span class="phone-pulse" aria-hidden="true"></span>Waiting for your phone…</p>
          <div class="phone-type">
            <p class="phone-label">No camera? Type this into Safari or Chrome’s address bar</p>
            <div class="phone-address"><code>${addressHtml(data.origin)}</code>
              <button type="button" class="btn small" data-phone="copy">Copy</button></div>
            <p class="field-hint">${port ? `<span>Use a <b>colon</b> before ${esc(port)}, not a dot.</span> ` : ''}If your phone shows search results, type <code>${esc(scheme)}://</code> in front.
              Pairing code, if asked: <b class="phone-code">${esc(String(data.code).replace(/(\d{3})(\d{3})/, '$1 $2'))}</b></p>
          </div>
        </div>
      </div>
      <details class="phone-help">
        <summary>The phone won’t open it?</summary>
        <ul>
          <li><b>Same Wi-Fi, not a guest network.</b> Guest networks keep devices apart on purpose. Mobile data won’t reach your home either.</li>
          <li><b>Allow Python through the firewall.</b> When Windows asks about Python, tick <i>Private networks</i> and press Allow. Missed it? Search Windows for “Allow an app through Windows Firewall” and tick Python’s Private box. On a Mac, allow incoming connections for Python. Don’t turn the firewall off.</li>
          <li><b>Keep the computer awake.</b> Deja Vu1 runs in the background on it; if the phone can't reach it, open ${esc(localAddress())} on the computer.</li>
          <li><b>VPN on either device?</b> Pause it and try again.</li>
          ${others.length ? `<li><b>This computer has more than one address.</b> If the code doesn’t open, try typing ${others.map(o => `<code>${addressHtml(o)}</code>`).join(' or ')}.</li>` : ''}
        </ul>
      </details>
      <div class="phone-foot">
        <button type="button" class="btn" data-phone="again">New code</button>
        ${inSheet ? '<button type="button" class="btn primary" data-phone="close">Done</button>' : ''}
      </div>`;
    until = Date.now() + 10 * 60 * 1000; // pairing.py CODE_TTL_MINUTES, counted here
    countdown();
    tick = setInterval(countdown, 1000);
    watch();
  }

  function countdown() {
    const el = box.querySelector('#phone-timer');
    if (!el) return stop();
    const left = Math.max(0, until - Date.now()),
      m = Math.floor(left / 60000),
      s = Math.floor(left / 1000) % 60;

    el.textContent = left
      ? `Code works for ${m}:${String(s).padStart(2, '0')}`
      : 'This code has run out';
    if (!left) {
      clearInterval(tick);
      clearInterval(poll);
      box.querySelector('.phone-qr')?.classList.add('is-spent');
      const st = box.querySelector('#phone-status');
      if (st) st.innerHTML = 'The code ran out. Press <b>New code</b> to make another.';
    }
  }

  async function watch() {
    clearInterval(poll);
    known = await getJSON('/api/pairing/devices')
      .then(d => new Set((d.devices || []).map(x => x.id)))
      .catch(() => null);
    poll = setInterval(async () => {
      if (!box.isConnected) return stop();
      if (!known) return;
      const data = await getJSON('/api/pairing/devices').catch(() => null);
      const added = ((data && data.devices) || []).filter(d => !known.has(d.id));
      if (!added.length) return;
      stop();
      const names = added.map(d => d.name).join(', ');
      const st = box.querySelector('#phone-status');

      if (st) {
        st.classList.add('is-done');
        st.innerHTML = `<span class="phone-tick" aria-hidden="true">✓</span><span><b>${esc(names)}</b> is connected and paired.</span>`;
      }
      box.querySelector('.phone-qr')?.classList.add('is-done');
      toast(`${names} paired`, 'ok');
      if (typeof loadDevices === 'function') loadDevices();
    }, 2000);
  }

  async function load() {
    stop();
    const mine = box;
    mine.innerHTML = '<p class="phone-loading">Making a code…</p>';
    const { ok, body } = await postJSON('/api/pairing/link', { base: location.origin });
    if (mine !== box || !box.isConnected) return;
    if (!ok) {
      box.innerHTML = `<p class="phone-empty">${esc(body.error || 'Couldn’t make a code. Is the launcher window still open?')}</p>`;
      return;
    }

    render(body);
  }

  function open() {
    if (!dialog) build();
    if (!dialog.open) dialog.showModal();
    return show(dialog.querySelector('.phone-body'));
  }

  // Setup's phone step: the same code on the page, without the sheet.
  function place(element) {
    if (dialog) dialog.querySelector('.phone-body').innerHTML = '';
    element.addEventListener('click', onClick);
    return show(element);
  }

  async function show(element) {
    box = element;
    box.innerHTML = '<p class="phone-loading">Making a code…</p>';
    const here = await serverReady();
    if (element !== box || !box.isConnected) return;

    if (tourOn() || !here) {
      box.innerHTML = `<div class="phone-empty">
        <p><strong>${tourOn() ? 'This is the online demo, so there’s no computer to connect to.' : 'The dashboard’s server isn’t running.'}</strong></p>
        <p>Run Deja Vu1 on your computer (double-click <b>start</b>), then open this from there. You’ll get a code to scan with your phone’s camera.</p>
        ${dialog && dialog.contains(box) ? '<button type="button" class="btn primary" data-phone="close">OK</button>' : ''}</div>`;
      return;
    }

    load();
  }

  // The phone's side: the QR link carries ?pair=123456. Redeem it once and
  // take it out of the address, so a reload or bookmark doesn't try it again.
  function deviceName() {
    const ua = navigator.userAgent;
    if (/iPhone/.test(ua)) return 'iPhone';
    if (/iPad/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return 'iPad';
    if (/Android/.test(ua)) return /Mobile/.test(ua) ? 'Android phone' : 'Android tablet';
    return /Mobile/.test(ua) ? 'Phone' : 'Browser';
  }

  async function redeemFromLink() {
    const params = new URLSearchParams(location.search);
    const code = params.get('pair');
    if (code === null) return;
    params.delete('pair');
    const rest = params.toString();

    history.replaceState(
      history.state,
      '',
      location.pathname + (rest ? `?${rest}` : '') + location.hash
    );
    if (!/^\d{6}$/.test(code)) return;
    try {
      const r = await fetch('/api/pairing/redeem', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, device_name: deviceName() })
      });
      const body = await r.json().catch(() => ({}));

      if (r.ok) {
        toast(
          `Paired. This ${deviceName() === 'Browser' ? 'device' : 'phone'} is on the list now. Tip: More → Install app puts it on your home screen.`,
          'ok',
          9000
        );

        // A pairing-code prompt may have opened (device lock) before the key arrived.
        const reloadIfAsked = () => {
          if (document.querySelector('#pair-gate[open]')) location.reload();
        };

        reloadIfAsked();
        setTimeout(reloadIfAsked, 1500);
      } else {
        toast(
          `Opened, but not paired: ${body.error || 'the code didn’t work'}. That’s fine unless the device lock is on.`,
          'info',
          9000
        );
      }
    } catch {
      /* no server: nothing to pair with */
    }
  }

  // Installing on the phone itself. Chrome installs a web app only from a
  // secure address: https with a valid certificate, localhost, or one on its
  // "Insecure origins treated as secure" list (Chromium:
  // components/webapps/browser/installable/installable_evaluator.cc
  // IsContentSecure, and the unsafely-treat-insecure-origin-as-secure flag in
  // chrome://flags, on Android too). A phone opens this dashboard at
  // http://<computer>:8000, so otherwise Chrome offers a shortcut. This shows
  // which case the phone is in and the steps for it.
  const FLAG = 'chrome://flags/#unsafely-treat-insecure-origin-as-secure';

  function platform() {
    const ua = navigator.userAgent;
    if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1))
      return 'ios';
    if (/Android/.test(ua))
      return /Chrome\//.test(ua) && !/EdgA|SamsungBrowser|Firefox|OPR/.test(ua)
        ? 'android-chrome'
        : 'android-other';
    return 'other';
  }

  function copyButton(text, label) {
    return `<button type="button" class="btn small" data-install-copy="${esc(text)}">${esc(label || 'Copy')}</button>`;
  }

  function installHtml() {
    const app = window.DesktopApp;
    if (app && app.standalone())
      return '<p class="pi-done"><span class="phone-tick" aria-hidden="true">✓</span> You’re using the installed app right now.</p>';
    if (tourOn())
      return '<p>Not in the online demo. Run Deja Vu1 on your computer, open it on your phone, then install it from there.</p>';
    if (app && app.canPrompt())
      return `<p>Your phone is ready. One tap adds Deja Vu1 to your home screen.</p>
      <button type="button" class="btn primary block" data-install="go">Install Deja Vu1</button>`;
    const kind = platform(),
      origin = location.origin;

    if (kind === 'ios')
      return `<ol class="pi-steps">
        <li>Tap the <b>Share</b> button in Safari.</li>
        <li>Choose <b>Add to Home Screen</b>, then <b>Add</b>.</li></ol>
      <p class="field-hint">It opens full screen from your home screen. Safari only offers this from its own Share menu.</p>`;

    if (window.isSecureContext)
      return `<ol class="pi-steps">
        <li>Open the browser menu <b>⋮</b>.</li>
        <li>Choose <b>Install app</b> or <b>Add to Home screen</b>, then <b>Install</b>.</li></ol>
      <p class="field-hint">If only “Create shortcut” shows, reload this page once and try again.</p>`;

    if (kind === 'android-chrome')
      return `<p>Chrome installs apps only from secure addresses. Your phone opens Deja Vu1 at <code>${esc(origin)}</code>, a home-network address, so Chrome offers just a shortcut. Tell Chrome to trust this one address, once:</p>
      <ol class="pi-steps">
        <li><span>Copy this, paste it into Chrome’s address bar and open it.</span><span class="pi-copy"><code>${esc(FLAG)}</code>${copyButton(FLAG)}</span></li>
        <li><span>Under <b>Insecure origins treated as secure</b>, paste this address into the box and set it to <b>Enabled</b>.</span><span class="pi-copy"><code>${esc(origin)}</code>${copyButton(origin)}</span></li>
        <li><span>Tap <b>Relaunch</b> at the bottom.</span></li>
        <li><span>Come back here. An <b>Install Deja Vu1</b> button appears, or use the menu <b>⋮</b> → <b>Add to Home screen</b> → <b>Install</b>.</span></li>
      </ol>
      <p class="field-hint">This trusts only <code>${esc(origin)}</code>, your own computer on your own Wi-Fi. If the computer’s address changes, add the new one the same way. Another route: open Deja Vu1 through an https address from a private tunnel (Settings › Phone & away on the computer), and Chrome can install it with no setting at all.</p>`;

    if (kind === 'android-other')
      return `<p>Open this page in <b>Chrome</b> to install it as an app: copy the address below into Chrome, then come back to <b>More → Install app</b>.</p>
      <p class="pi-copy"><code>${esc(origin)}</code>${copyButton(origin)}</p>`;

    return '<p>Open this dashboard on your phone (Settings › Phone & away on the computer shows a code to scan), then choose <b>More › Install app</b> there.</p>';
  }

  function renderInstall(host) {
    if (!host) return;
    host.innerHTML = installHtml();

    host.onclick = async e => {
      const c = e.target.closest('[data-install-copy]');
      if (c) {
        const text = c.dataset.installCopy;
        copyText(text).then(ok => (ok ? toast('Copied', 'ok') : toast(text, 'info', 10000)));
      } else if (e.target.closest('[data-install="go"]') && window.DesktopApp) {
        await DesktopApp.install();
        refreshInstall();
      }
    };
  }

  let installDialog = null;

  function refreshInstall() {
    renderInstall($('phone-install-body'));
    if (installDialog && installDialog.open) renderInstall(installDialog.querySelector('.pi-body'));
  }

  function install() {
    if (!installDialog) {
      installDialog = document.createElement('dialog');
      installDialog.className = 'phone-dialog install-dialog';
      installDialog.setAttribute('aria-labelledby', 'pi-title');
      installDialog.innerHTML = `<div class="phone-sheet">
          <header class="phone-head"><div><p class="eyebrow">Your phone</p><h2 id="pi-title">Install Deja Vu1</h2></div>
          <button type="button" class="guide-x" aria-label="Close">×</button></header>
          <div class="pi-body"></div></div>`;
      installDialog.addEventListener('click', e => {
        if (e.target === installDialog || e.target.closest('.guide-x')) installDialog.close();
      });
      document.body.append(installDialog);
    }

    renderInstall(installDialog.querySelector('.pi-body'));
    if (!installDialog.open) installDialog.showModal();
  }

  addEventListener('appinstalled', () => setTimeout(refreshInstall, 50));

  // Away from home (backend/remote.py). Tailscale on this computer and the
  // phone gives the dashboard a private https://….ts.net address that works on
  // any network. Switching it changes this computer's settings, so the server
  // allows that only from here; elsewhere the card shows the address.
  const onThisComputer = () =>
    ['localhost', '127.0.0.1', '[::1]', '::1'].includes(location.hostname);
  let remoteTimer = 0,
    remoteBusy = false;

  function copyRow(text) {
    return `<div class="phone-address"><code>${esc(text)}</code><button type="button" class="btn small" data-install-copy="${esc(text)}">Copy</button></div>`;
  }

  function remoteHtml(r) {
    const computer = onThisComputer();
    if (r.server_missing) return '<p>Away from home needs Deja Vu1 running on your computer.</p>';
    if (r.shared_url) {
      const usingIt = location.origin === r.shared_url;
      return `<p class="remote-on"><span class="phone-tick" aria-hidden="true">✓</span> <b>${usingIt ? 'You’re using the private address right now.' : 'On. Your phone can open Deja Vu1 from anywhere.'}</b></p>
        ${copyRow(r.shared_url)}
        ${
          computer
            ? `<div class="remote-grid"><figure class="phone-qr remote-qr" id="remote-qr" aria-live="off"></figure>
          <ol class="pi-steps"><li>On your phone, open <b>Tailscale</b> and make sure it’s connected.</li>
            <li>Point the phone’s camera at this code and tap the link. It opens and pairs by itself.</li>
            <li>Keep it: on the phone, <b>More → Install app</b>. This address is https, so Chrome installs it straight away.</li></ol></div>
          <div class="setup-choices"><button type="button" class="btn" data-remote="stop">Stop sharing</button></div>`
            : '<p class="field-hint">Keep Tailscale connected on this phone. To stop sharing, use this card on the computer running Deja Vu1.</p>'
        }`;
    }

    const again =
      '<div class="setup-choices"><button type="button" class="btn" data-remote="check">Check again</button></div>';

    if (r.error && r.installed === undefined) return unreadList(r) + again;
    if (!r.installed)
      return `<p><b>Tailscale isn’t on this computer yet.</b> It takes about five minutes, once:</p>
      <ol class="pi-steps"><li>Install <b>Tailscale</b> on this computer and on your phone (<a href="https://tailscale.com/download" target="_blank" rel="noopener">tailscale.com/download</a>, or the App Store or Google Play).</li>
        <li>Sign in to the <b>same account</b> on both, and connect.</li>
        <li>Come back here and press <b>Check again</b>.</li></ol>
      ${again}`;

    if (!r.running)
      return `<p><b>Tailscale is installed but not connected</b>${r.state ? ` (it says “${esc(r.state)}”)` : ''}. Open the Tailscale app, sign in and connect, then press <b>Check again</b>.</p>
      ${r.error ? `<p class="field-hint">${esc(r.error)}</p>` : ''}
      ${again}`;
    if (r.waiting)
      return `<p><b>One more step, once:</b> Tailscale needs secure addresses (HTTPS) switched on for your account.</p>
      ${r.approval_url ? `<p><a class="btn primary" href="${esc(r.approval_url)}" target="_blank" rel="noopener">Switch on HTTPS in Tailscale</a></p>` : ''}
      <p class="field-hint">Sign in, press Enable, and come back. This card notices.</p>`;

    return `<p>Tailscale is connected on this computer as <b>${esc(r.name || 'this computer')}</b>. Turn on a private address for Deja Vu1:</p>
      ${
        computer
          ? '<div class="setup-choices"><button type="button" class="btn primary" data-remote="share">Turn on Away from home</button></div>'
          : '<p class="field-hint">Turn it on from the computer running Deja Vu1: Settings › Phone & away.</p>'
      }
      ${r.http_url ? `<details class="remote-plain"><summary>Without https</summary><p class="field-hint">A phone with Tailscale on can also open this plain address. It works, but Chrome can’t install it as an app.</p>${copyRow(r.http_url)}</details>` : ''}`;
  }

  async function loadRemote() {
    const host = $('remote-body');
    if (!host || remoteBusy) return;
    clearTimeout(remoteTimer);
    if (tourOn()) {
      host.innerHTML =
        '<p>This is the online demo. On your own copy, this card sets up a private address for your phone with Tailscale.</p>';
      return;
    }

    const r = await getJSON('/api/remote').catch(() => ({ error: 'The dashboard didn’t answer' }));

    host.innerHTML = remoteHtml(r);
    host.onclick = onRemoteClick;
    if (r.shared_url && onThisComputer()) {
      const link = await postJSON('/api/remote/link', {});
      const fig = $('remote-qr');
      if (fig && link.ok && link.body.qr) fig.innerHTML = qrSvg(link.body.qr);
    }

    // While Tailscale waits for HTTPS to be switched on, look again every few seconds.
    if (r.waiting && document.querySelector('#tab-modules:not([hidden])'))
      remoteTimer = setTimeout(loadRemote, 3000);
  }

  async function onRemoteClick(e) {
    const copy = e.target.closest('[data-install-copy]');
    if (copy) {
      const text = copy.dataset.installCopy;
      copyText(text).then(ok => (ok ? toast('Copied', 'ok') : toast(text, 'info', 10000)));
      return;
    }

    const b = e.target.closest('[data-remote]');
    if (!b) return;
    if (b.dataset.remote === 'check') {
      const before = $('remote-body').innerText;
      b.disabled = true;
      b.textContent = 'Looking…';
      await loadRemote();
      if ($('remote-body').innerText === before)
        toast('Looked again: nothing has changed.', 'info');
      return;
    }
    remoteBusy = true;
    b.disabled = true;
    b.textContent = b.dataset.remote === 'share' ? 'Turning on…' : 'Stopping…';
    const r = await postJSON(`/api/remote/${b.dataset.remote}`, {});

    remoteBusy = false;
    if (!r.ok) toast(r.body.error || 'Tailscale didn’t do that', 'bad', 10000);
    else if (b.dataset.remote === 'share' && r.body.shared_url) toast('Away from home is on', 'ok');
    loadRemote();
  }

  window.addEventListener('dv-tab', e => {
    if (e.detail.tab === 'modules') loadRemote();
    else clearTimeout(remoteTimer);
  });

  document.addEventListener('DOMContentLoaded', () => {
    redeemFromLink();
    refreshInstall();
    if (document.querySelector('#tab-modules:not([hidden])')) loadRemote();
  });

  return { open, place, close, install, refreshInstall, loadRemote, qrSvg };
})();
