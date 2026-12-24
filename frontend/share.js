/* share.js: "Send to phone". A button marked data-share-kind and data-share-name (a library file, a kept time-lapse) asks this computer
   for a link that lasts ten minutes (backend/share_links.py); the sheet shows it as a QR code, the phone's camera opens it and the phone
   saves that one file. The link is the permission, so it is drawn here once, for the person who pressed the button, and never stored by
   the page. It only works for a computer reached as localhost (the server refuses anything else). Window.Share. */
'use strict';
window.Share = (() => {
  let dialog = null,
    tick = 0,
    poll = 0,
    current = null,
    until = 0,
    opener = null;

  function sizeWords(bytes) {
    if (!Number.isFinite(bytes) || bytes < 0) return '';
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))}\u00a0KB`;
    return `${(bytes / (1024 * 1024)).toFixed(bytes < 10 * 1024 * 1024 ? 1 : 0)}\u00a0MB`;
  }

  function build() {
    if (dialog) return;
    dialog = document.createElement('dialog');
    dialog.className = 'phone-dialog share-dialog';
    dialog.setAttribute('aria-labelledby', 'share-title');
    dialog.innerHTML = `
      <div class="phone-sheet">
        <header class="phone-head">
          <div><p class="eyebrow">Your phone</p><h2 id="share-title">Send this file to your phone</h2></div>
          <button type="button" class="guide-x" data-share="close" aria-label="Close">×</button>
        </header>
        <div class="phone-body" id="share-body"></div>
      </div>`;
    document.body.append(dialog);
    dialog.addEventListener('click', onClick);
    dialog.addEventListener('close', () => {
      if (dialog.open) return;
      stop();
      if (opener && opener.isConnected) opener.focus({ preventScroll: true });
    });
  }

  function stop() {
    clearInterval(tick);
    clearInterval(poll);
    tick = poll = 0;
  }

  function onClick(e) {
    if (e.target === dialog) return close();
    const b = e.target.closest('[data-share]');
    if (!b) return;
    const act = b.dataset.share;
    if (act === 'close') close();
    else if (act === 'copy' && current) {
      (navigator.clipboard ? navigator.clipboard.writeText(current.url) : Promise.reject()).then(
        () => toast('Link copied', 'ok'),
        () => toast('Select the link and copy it by hand', 'info', 6000)
      );
    } else if (act === 'stop' && current) endIt();
  }

  function close() {
    if (dialog && dialog.open) dialog.close();
    stop();
  }

  async function endIt() {
    const made = current;
    const r = await postJSON(api('/api/share/stop'), { id: made.id });
    toast(
      r.ok ? `Stopped sharing ${made.name}` : (r.body && r.body.error) || 'Could not stop the link',
      r.ok ? 'ok' : 'bad'
    );
    if (r.ok) close();
  }

  function showError(text) {
    $('share-body').innerHTML = `<div class="phone-empty"><p><strong>${esc(text)}</strong></p>
      <button type="button" class="btn primary" data-share="close">Close</button></div>`;
  }

  function render(data, name) {
    current = data;
    until = Date.now() + (data.seconds || 600) * 1000;
    const size = sizeWords(data.size);

    $('share-body').innerHTML = `
      <div class="phone-grid">
        <figure class="phone-qr">${Phone.qrSvg(data.qr, `QR code that saves ${name} on your phone`)}<figcaption id="share-timer" aria-live="off"></figcaption></figure>
        <div class="phone-steps">
          <ol class="phone-list">
            <li><b>Join the same Wi-Fi</b> as this computer on your phone.</li>
            <li><b>Open the Camera</b>, point it at the code and tap the link that pops up.</li>
            <li><b>Your phone saves ${esc(name)}</b>${size ? ` (${esc(size)})` : ''}.</li>
          </ol>
          <p class="phone-status" id="share-status" role="status"><span class="phone-pulse" aria-hidden="true"></span>Waiting for your phone…</p>
          <div class="phone-type">
            <p class="phone-label">No camera? Copy the link</p>
            <div class="phone-address"><code class="share-link">${esc(data.url)}</code>
              <button type="button" class="btn small" data-share="copy">Copy</button></div>
            <p class="field-hint keep">Anyone on your Wi-Fi who has this link can save this one file until the time runs out. Nothing else on this computer opens.</p>
          </div>
        </div>
      </div>
      <div class="phone-foot">
        <button type="button" class="btn" data-share="stop">Stop sharing</button>
        <button type="button" class="btn primary" data-share="close">Done</button>
      </div>`;
    countdown();
    tick = setInterval(countdown, 1000);
    poll = setInterval(watch, 2500);
  }

  function countdown() {
    const el = $('share-timer');
    if (!el) return;
    const left = Math.max(0, until - Date.now()),
      m = Math.floor(left / 60000),
      s = Math.floor(left / 1000) % 60;
    el.textContent = left
      ? `Link works for ${m}:${String(s).padStart(2, '0')}`
      : 'This link has ended';
    if (!left) ended();
  }

  function ended() {
    stop();
    dialog.querySelector('.phone-qr')?.classList.add('is-spent');
    const st = $('share-status');
    if (st) {
      st.classList.remove('is-done');
      st.innerHTML = 'The link has ended. Press Send to phone again for a new one.';
    }
  }

  async function watch() {
    if (!current || !dialog.open) return;
    const data = await getJSON('/api/share').catch(() => null);
    if (!data || !current) return;
    const mine = (data.shares || []).find(x => x.id === current.id);
    if (!mine) return ended();
    if (!mine.opened) return;
    const st = $('share-status');

    if (st && !st.classList.contains('is-done')) {
      st.classList.add('is-done');
      st.innerHTML =
        '<span class="phone-tick" aria-hidden="true">✓</span><span>Your phone opened the link.</span>';
      dialog.querySelector('.phone-qr')?.classList.add('is-done');
    }
  }

  async function open(kind, name, from) {
    if (tour.on) {
      toast(
        'Sending a file to a phone needs the Deja Vu1 program on your computer, so it is not part of the online demo.',
        'info',
        7000
      );
      return;
    }

    build();
    stop();
    current = null;
    opener = from || null;
    $('share-body').innerHTML = '<p class="phone-loading" role="status">Making a link…</p>';
    if (!dialog.open) dialog.showModal();
    const r = await postJSON(api('/api/share'), { kind, name });
    if (!dialog.open) return;
    if (!r.ok || !r.body || !r.body.url)
      return showError((r.body && r.body.error) || 'Deja Vu1 could not make a link for that file.');
    render(r.body, String(r.body.name || name));
  }

  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-share-kind]');
    if (b) open(b.dataset.shareKind, b.dataset.shareName, b);
  });

  return { open, close };
})();
