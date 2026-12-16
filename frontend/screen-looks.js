/* screen-looks.js: the look maker for Deja Vu1's screen on the printer (backend/screen_looks.py), in Settings, Look.
 * Start from a look, change its colours, layout, panels and corners, and see the printer's screen drawn by the screen's
 * own code as you go. Keep it, download it to share, open a shared one, and send it to the printer, where it shows
 * under Settings, Look on the touchscreen. Contrast notes are advice: every look saves and sends.
 *
 * The preview needs Deja Vu1 running (the online demo shows the list and says so). */
const ScreenLooks = (() => {
  const $ = id => document.getElementById(id);
  let cat = null;             // GET /api/screen-looks
  let look = null;            // the look being made
  let editing = null;         // the id of the kept look being changed, or null for a new one
  let scene = 'home-printing';
  let onPrinter = [];         // look files the selected printer holds
  let timer = 0;
  let asked = 0;

  const card = () => $('screen-look-card');
  // The words on screen live here, so every language has them (the server sends ids only).
  const NAMES = { wall_top: 'Background, top', wall_bottom: 'Background, bottom', panel: 'Panels', rim: 'Panel edge light',
    border: 'Panel border', text: 'Text', muted: 'Quiet text', accent: 'Highlight', accent_text: 'Text on the highlight',
    ok: 'Good', warn: 'Needs a look', bad: 'Problem', track: 'Bars and tracks', glow: 'Glow or line colour',
    glow2: 'Second glow colour' };
  // Settings beyond colours: [key, legend, [[value, words], ...]]. The first choice is the one a look without the key gets.
  const PICKS = [
    ['wall', 'Wall', [['gradient', 'Gradient'], ['glow', 'Soft glow'], ['grid', 'Drafting grid'], ['dots', 'Dot grid'], ['stripes', 'Stripes'], ['waves', 'Waves'], ['twin', 'The U1, out of focus']]],
    ['material', 'Panels', [['glass', 'Frosted glass'], ['solid', 'Solid'], ['flat', 'Flat']]],
    ['icons', 'Icons', [['nav', 'On the tabs'], ['full', 'Tabs and buttons'], ['off', 'Words only']]],
    ['text_size', 'Text size', [['normal', 'Normal'], ['large', 'Large']]],
    ['motion', 'Moving parts', [['on', 'On'], ['off', 'Off']]],
    ['sound_style', 'Sound', [['soft', 'Soft'], ['bright', 'Bright'], ['retro', 'Retro'], ['chime', 'Chime'], ['wood', 'Wood']]]
  ];
  const EXTRA = ['wall', 'material', 'icons', 'text_size', 'motion', 'sound_style', 'sounds', 'made_with'];
  const SCENES = { 'home-printing': 'Printing', 'home-idle': 'Waiting', 'pause-card': 'Paused for you', error: 'An error',
    files: 'Files', controls: 'Controls', settings: 'Settings' };
  function adviceText(a) {
    const v = { ratio: Number(a.ratio).toFixed(1), want: Number(a.want).toFixed(1) };
    if (a.id === 'text-panel') return I18n.t('The text may be hard to read on the panels (contrast {ratio} to 1; {want} or more reads well).', v);
    if (a.id === 'muted-panel') return I18n.t('The quiet text may be hard to read on the panels (contrast {ratio} to 1; {want} or more reads well).', v);
    if (a.id === 'accent-text') return I18n.t('The text on the highlight may be hard to read (contrast {ratio} to 1; {want} or more reads well).', v);
    if (a.id === 'text-background') return I18n.t('The text may be hard to read on the background (contrast {ratio} to 1; {want} or more reads well).', v);
    return a.text;
  }
  const body = () => $('slk-body');
  const copy = obj => JSON.parse(JSON.stringify(obj));

  async function load() {
    const got = await getJSON('/api/screen-looks').catch(() => null);
    if (!got || !got.builtin) {
      body().innerHTML = `<p class="log-empty">The look maker needs Deja Vu1 running on a computer or on the printer.</p>`;
      return;
    }
    cat = got;
    if (!look) start(cat.builtin[0].look, null);
    readPrinter();
    draw();
  }

  async function readPrinter() {
    if (!cat || cat.where === 'printer') { onPrinter = []; return; }
    const got = await getJSON(api('/api/screen-looks/printer')).catch(() => null);
    onPrinter = got && Array.isArray(got.files) && got.connected !== false && !got.demo ? got.files : [];
    drawLists();
  }

  function start(from, id) {
    look = copy(from);
    editing = id;
    if (!id && cat.builtin.some(b => b.look === from)) look.label = 'My look';     // a built-in look is a start, not a name
  }

  /* ---- drawing --------------------------------------------------------------------------------------------------- */

  function colourRow(key) {
    const name = I18n.t(NAMES[key] || key);
    const off = look[key] === null;
    const canOff = key === 'rim' || key === 'border' || key === 'glow' || key === 'glow2';
    return `<label class="slk-colour"><input type="color" data-slk-colour="${esc(key)}" value="${esc(look[key] || '#000000')}"${off ? ' disabled' : ''}>
      <span>${esc(name)}</span>${canOff ? `<span class="slk-off"><input type="checkbox" data-slk-none="${esc(key)}"${off ? ' checked' : ''}> None</span>` : ''}</label>`;
  }

  function draw() {
    if (!cat || !look) return;
    const starts = cat.builtin.map(b => `<option value="b:${esc(b.id)}">${esc(b.look.label)}</option>`).join('')
      + cat.mine.map(m => `<option value="m:${esc(m.id)}">${esc(m.look.label)}</option>`).join('');
    const layouts = [['roomy', 'Roomy'], ['big', 'Big and simple'], ['dense', 'Everything at once'], ['focus', 'One big ring']]
      .map(([id, label]) => `<button type="button" class="btn slk-chip" role="radio" aria-checked="${look.layout === id}" data-slk-layout="${id}">${esc(label)}</button>`).join('');
    const picks = PICKS.map(([key, legend, choices]) => `<fieldset class="slk-group"><legend>${esc(legend)}</legend>
      <div class="slk-seg" role="radiogroup" aria-label="${esc(legend)}">${choices.map(([id, label]) =>
        `<button type="button" class="btn slk-chip" role="radio" aria-checked="${(look[key] || choices[0][0]) === id}" data-slk-pick="${esc(key)}" data-slk-value="${esc(id)}">${esc(label)}</button>`).join('')}</div></fieldset>`).join('');
    const scenes = cat.scenes.map(s => `<button type="button" class="btn slk-chip" role="radio" aria-checked="${scene === s.id}" data-slk-scene="${esc(s.id)}">${esc(I18n.t(SCENES[s.id] || s.label))}</button>`).join('');
    const where = cat.where === 'printer'
      ? 'A kept look goes straight onto this printer. Pick it on the touchscreen under Settings, Look.'
      : 'A kept look stays on this computer until you send it to the printer. Then pick it on the touchscreen under Settings, Look.';
    body().innerHTML = `
      <div class="slk-grid">
        <div class="slk-view">
          <div class="slk-frame"><img id="slk-shot" alt="The printer's screen drawn with this look" width="480" height="320"></div>
          <p class="slk-missing" id="slk-missing" hidden>The picture is drawn by Deja Vu1 itself, so it shows when Deja Vu1 is running.</p>
          <div class="slk-scenes" role="radiogroup" aria-label="What the screen shows">${scenes}</div>
          <ul class="slk-advice" id="slk-advice" aria-live="polite"></ul>
        </div>
        <div class="slk-edit">
          <div class="field-row">
            <label class="field">Start from<select id="slk-start"><option value="">Choose a look…</option>${starts}</select></label>
            <label class="field">Name<input id="slk-name" maxlength="24" value="${esc(look.label)}"></label>
          </div>
          <fieldset class="slk-group"><legend>Layout</legend><div class="slk-seg" role="radiogroup" aria-label="Layout">${layouts}</div></fieldset>
          ${picks}
          <fieldset class="slk-group"><legend>Colours</legend><div class="slk-colours">${cat.keys.map(colourRow).join('')}</div></fieldset>
          <div class="field-row">
            <label class="field">Panels you can see through<input type="range" id="slk-alpha" min="0" max="100" value="${Math.round(look.panel_alpha * 100)}"></label>
            <label class="field">Rounded corners<input type="range" id="slk-radius" min="0" max="24" value="${look.radius}"></label>
          </div>
          <div class="slk-actions">
            <button type="button" class="btn primary" data-slk-do="save">${editing ? 'Save changes' : 'Keep this look'}</button>
            ${editing ? '<button type="button" class="btn" data-slk-do="save-new">Keep as a new look</button>' : ''}
            <button type="button" class="btn" data-slk-do="download">Download to share</button>
            <label class="btn">Open a look file<input type="file" id="slk-open" accept=".json,application/json" hidden></label>
          </div>
          <p class="field-hint keep">${esc(where)}</p>
          <div class="slk-ai">
            <h3 class="slk-h">Have your own AI make one</h3>
            <p class="field-hint">Give your AI the guide, tell it the look you want, and open the file it writes. Tunes for a USB speaker can come with it.</p>
            <a class="btn" href="screen-look-ai-guide.md" download="deja-vu1-screen-look-guide.md">Get the guide for your AI</a>
          </div>
        </div>
      </div>
      <div id="slk-lists"></div>`;
    drawLists();
    preview();
  }

  function drawLists() {
    const host = $('slk-lists');
    if (!host || !cat) return;
    const swatch = lk => `<span class="slk-swatch" style="background:linear-gradient(${esc(lk.wall_top)},${esc(lk.wall_bottom)})"><i style="background:${esc(lk.accent)}"></i></span>`;
    const send = cat.where === 'printer' ? '' : '<button type="button" class="btn" data-slk-do="send">Send to the printer</button>';
    const mine = cat.mine.length ? cat.mine.map(m => `<li data-slk-id="${esc(m.id)}">${swatch(m.look)}<b>${esc(m.look.label)}</b>
        <button type="button" class="btn" data-slk-do="edit">Change</button>${send}<button type="button" class="btn" data-slk-do="delete">Delete</button></li>`).join('')
      : '<li class="log-empty">No looks of your own yet. Change any colour above and keep it.</li>';
    const printer = onPrinter.length ? `<h3 class="slk-h">On the printer</h3><ul class="slk-list">${onPrinter.map(n => `<li data-slk-file="${esc(n)}"><b>${esc(n.replace(/\.json$/, ''))}</b>
        <button type="button" class="btn" data-slk-do="unsend">Remove from the printer</button></li>`).join('')}</ul>` : '';
    host.innerHTML = `<h3 class="slk-h">Your looks <small>${cat.mine.length} of ${cat.max}</small></h3><ul class="slk-list">${mine}</ul>${printer}`;
  }

  function preview() {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const ask = ++asked;
      const r = await postJSON('/api/screen-looks/preview', { look, scene });
      if (ask !== asked) return;                                  // a newer change is already being drawn
      const shot = $('slk-shot');
      if (!shot) return;
      if (r.ok && r.body.png) {
        shot.src = r.body.png;
        shot.closest('.slk-frame').classList.remove('is-missing');
        $('slk-missing').hidden = true;
      } else {
        shot.removeAttribute('src');
        shot.closest('.slk-frame').classList.add('is-missing');
        $('slk-missing').hidden = false;
      }
      const advice = $('slk-advice');
      if (advice) advice.innerHTML = ((r.ok && r.body.advice) || []).map(a => `<li>${esc(adviceText(a))}</li>`).join('');
    }, 180);
  }

  /* ---- doing ----------------------------------------------------------------------------------------------------- */

  async function keep(asNew) {
    const r = await postJSON('/api/screen-looks/save', { look, id: asNew ? null : editing });
    if (!r.ok) { toast((r.body && r.body.error) || 'The look wasn’t kept', 'bad'); return; }
    editing = r.body.id;
    look = copy(r.body.look);
    toast(cat.where === 'printer' ? 'Kept. Pick it on the printer under Settings, Look' : 'Kept on this computer');
    await load();
  }

  function download() {
    const file = { base: look.base, label: look.label, about: look.about, layout: look.layout,
      panel_alpha: look.panel_alpha, radius: look.radius };
    EXTRA.forEach(k => { if (look[k] != null) file[k] = look[k]; });
    cat.keys.forEach(k => { file[k] = look[k]; });
    const blob = new Blob([JSON.stringify(file, null, 1) + '\n'], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = (look.label || 'my-look').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') + '.json';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  async function open(file) {
    if (!file) return;
    if (file.size > 16384) { toast('That file is too big to be a screen look', 'bad'); return; }
    let data = null;
    try { data = JSON.parse(await file.text()); } catch (_) { data = null; }
    if (!data || typeof data !== 'object' || Array.isArray(data)) { toast('That file isn’t a screen look', 'bad'); return; }
    // The server checks every key the way the screen does; only known keys are taken from the file.
    const base = (cat.builtin.find(b => b.id === data.base) || cat.builtin[0]).look;
    const next = copy(base);
    ['label', 'about', 'layout', 'panel_alpha', 'radius', ...EXTRA, ...cat.keys].forEach(k => { if (k in data) next[k] = data[k]; });
    next.base = base.base;
    start(next, null);
    look.label = String(data.label || 'Shared look').slice(0, 24);
    draw();
  }

  async function sendOrRemove(kind, row) {
    const r = kind === 'send'
      ? await postJSON(api('/api/screen-looks/send'), { id: row.dataset.slkId })
      : await postJSON(api('/api/screen-looks/printer-delete'), { name: row.dataset.slkFile });
    if (r.ok && r.body.connected === false) { toast('Connect your printer first', 'bad'); return; }
    if (!r.ok) { toast((r.body && r.body.error) || 'The printer didn’t take it', 'bad'); return; }
    if (r.body.demo) toast('A demo printer keeps no looks; a real U1 would show it under Settings, Look');
    else toast(kind === 'send' ? 'Sent. Pick it on the printer under Settings, Look' : 'Removed from the printer');
    readPrinter();
  }

  async function remove(id) {
    const r = await postJSON('/api/screen-looks/delete', { id });
    if (!r.ok) { toast((r.body && r.body.error) || 'The look wasn’t deleted', 'bad'); return; }
    if (editing === id) editing = null;
    toast('Deleted');
    load();
  }

  function wire() {
    const host = card();
    if (!host) return;
    host.addEventListener('input', e => {
      const t = e.target;
      if (!look) return;
      if (t.dataset.slkColour) look[t.dataset.slkColour] = t.value.toUpperCase();
      else if (t.id === 'slk-name') { look.label = t.value; return; }
      else if (t.id === 'slk-alpha') look.panel_alpha = Number(t.value) / 100;
      else if (t.id === 'slk-radius') look.radius = Number(t.value);
      else return;
      preview();
    });
    host.addEventListener('change', e => {
      const t = e.target;
      if (t.dataset.slkNone) {
        const key = t.dataset.slkNone;
        look[key] = t.checked ? null : '#FFFFFF';
        draw();
      } else if (t.id === 'slk-start' && t.value) {
        const [kind, id] = [t.value[0], t.value.slice(2)];
        const found = kind === 'b' ? cat.builtin.find(b => b.id === id) : cat.mine.find(m => m.id === id);
        if (found) { start(found.look, kind === 'm' ? id : null); draw(); }
      } else if (t.id === 'slk-open') {
        open(t.files && t.files[0]);
        t.value = '';
      }
    });
    host.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b || !look) return;
      if (b.dataset.slkLayout) { look.layout = b.dataset.slkLayout; draw(); return; }
      if (b.dataset.slkPick) { look[b.dataset.slkPick] = b.dataset.slkValue; draw(); return; }
      if (b.dataset.slkScene) { scene = b.dataset.slkScene; draw(); return; }
      const what = b.dataset.slkDo;
      const row = b.closest('li');
      if (what === 'save') keep(false);
      else if (what === 'save-new') keep(true);
      else if (what === 'download') download();
      else if (what === 'edit' && row) {
        const found = cat.mine.find(m => m.id === row.dataset.slkId);
        if (found) { start(found.look, found.id); draw(); host.scrollIntoView({ block: 'start', behavior: 'smooth' }); }
      } else if (what === 'send' || what === 'unsend') sendOrRemove(what, row);
      else if (what === 'delete' && row) remove(row.dataset.slkId);
    });
    // Built the first time the card is on screen: Settings is not where most visits go.
    const seen = new IntersectionObserver(entries => {
      if (entries.some(en => en.isIntersecting)) { seen.disconnect(); load(); }
    });
    seen.observe(host);
  }

  /* ---- putting the screen on a printer (backend/on_printer.py, open_installer) -----------------------------------
   * One press opens a window on this computer; ssh asks for the printer's root password in that window, so the
   * password never passes through this page. The command stays on screen as the way to do it by hand. */
  async function drawInstall() {
    const box = $('slk-install');
    const got = await getJSON('/api/on-printer/install').catch(() => null);
    if (!box || !got || got.on_printer || got.connected === false) return;
    box.hidden = false;
    const here = got.here !== false;
    box.innerHTML = `
      <details class="slk-install-box">
        <summary>Put Deja Vu1's screen on a U1</summary>
        <ol class="slk-steps">
          <li>On the printer, turn on Root Access (Settings, Maintenance, Root Access) and accept Snapmaker's terms there yourself. The screen shows the root password.</li>
          <li>Type the printer's address and press a button. A window opens on this computer and asks for that password.</li>
          <li>Check first looks at the printer and changes nothing. Try once shows Deja Vu1's screen until the next restart. Keep starts it every time. Snapmaker's screen stays on the printer in every case.</li>
          <li>To go back, hold any corner of the printer's screen for 8 seconds or restart the printer. Snapmaker's screen for good keeps it that way, and Remove also takes Deja Vu1's files off.</li>
        </ol>
        <label class="slk-field">Printer address <input type="text" id="slk-addr" inputmode="url" autocomplete="off" spellcheck="false" placeholder="192.168.1.60" value="${esc(got.address || '')}"></label>
        <label class="slk-check"><input type="checkbox" id="slk-phone" checked> Also put the phone page on the printer, so a phone works with no computer</label>
        <div class="slk-actions">
          <button class="btn" type="button" data-slk-install="check"${here ? '' : ' disabled'}>Check first</button>
          <button class="btn primary" type="button" data-slk-install="try"${here ? '' : ' disabled'}>Try once</button>
          <button class="btn" type="button" data-slk-install="keep"${here ? '' : ' disabled'}>Keep it</button>
          <button class="btn" type="button" data-slk-install="off"${here ? '' : ' disabled'}>Snapmaker's screen for good</button>
          <button class="btn" type="button" data-slk-install="remove"${here ? '' : ' disabled'}>Remove</button>
        </div>
        <p class="card-sub" id="slk-install-note">${here ? (got.ssh ? '' : esc(I18n.t('This computer has no ssh command, so copy the command below into a terminal on a computer that has it.'))) : esc(I18n.t('Use these buttons on the computer Deja Vu1 runs on.'))}</p>
        <p class="card-sub">Or type this in a terminal in the Deja Vu1 folder:</p>
        <pre class="slk-cmd" id="slk-cmd"></pre>
      </details>`;
    const cmd = () => {
      const addr = ($('slk-addr').value || '').trim() || '192.168.1.60';
      return 'python3 onprinter/install-from-computer.py ' + addr + ' try' + ($('slk-phone').checked ? '' : ' nophone');
    };
    const showCmd = () => { $('slk-cmd').textContent = cmd(); };
    showCmd();
    box.addEventListener('input', showCmd);
    box.addEventListener('click', async e => {
      const b = e.target.closest('button[data-slk-install]');
      if (!b) return;
      const note = $('slk-install-note');
      const address = ($('slk-addr').value || '').trim();
      b.disabled = true;
      const res = await postJSON('/api/on-printer/install', { address, mode: b.dataset.slkInstall, phone: $('slk-phone').checked });
      b.disabled = false;
      const r = res.body || {};
      if (!res.ok) note.textContent = r.error || I18n.t('That didn\u2019t work. Check the address and try again.');
      else if (r.opened) note.textContent = I18n.t('A window opened on this computer. Type the root password from the printer\u2019s Root Access screen there, then follow what it says.');
      else {
        note.textContent = I18n.t('No window could be opened here. Copy this command into a terminal in the Deja Vu1 folder:');
        $('slk-cmd').textContent = r.command || cmd();
      }
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { wire(); drawInstall(); });
  else { wire(); drawInstall(); }
  return { load };
})();
