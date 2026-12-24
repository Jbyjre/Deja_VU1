/* screen-looks.js: the look maker for Deja Vu1's screen on the printer (backend/screen_looks.py), in Settings, Look.
 * Start from a look, change its colours, layout, panels and corners, and see the printer's screen drawn by the screen's
 * own code as you go. Keep it, download it to share, open a shared one, paste what your own AI wrote, and send it to
 * the printer, whose screen then asks "A new look has arrived" (and lists it under Settings, Look). Contrast notes are
 * advice: every look saves and sends.
 *
 * The preview needs Deja Vu1 running (the online demo shows the list and says so). */
const ScreenLooks = (() => {
  const $ = id => document.getElementById(id);
  let cat = null; // GET /api/screen-looks
  let look = null; // the look being made
  let editing = null; // the id of the kept look being changed, or null for a new one
  let scene = 'home-printing';
  let onPrinter = []; // look files the selected printer holds
  let timer = 0;
  let asked = 0;
  let pasted = ''; // the text in the paste box, kept across redraws
  let notes = []; // what the server changed when it read the pasted look, in its own words
  let reply = null; // a message to send back to the AI when something needed changing

  const card = () => $('screen-look-card');

  // The words on screen live here, so every language has them (the server sends ids only).
  const NAMES = {
    wall_top: 'Background, top',
    wall_bottom: 'Background, bottom',
    panel: 'Panels',
    rim: 'Panel edge light',
    border: 'Panel border',
    text: 'Text',
    muted: 'Quiet text',
    accent: 'Highlight',
    accent_text: 'Text on the highlight',
    ok: 'Good',
    warn: 'Needs a look',
    bad: 'Problem',
    track: 'Bars and tracks',
    glow: 'Glow or line colour',
    glow2: 'Second glow colour'
  };

  // Settings beyond colours: [key, legend, [[value, words], ...]]. The first choice is the one a look without the key gets.
  const PICKS = [
    [
      'wall',
      'Wall',
      [
        ['gradient', 'Plain'],
        ['grid', 'Drafting grid'],
        ['dots', 'Dot grid'],
        ['stripes', 'Stripes']
      ]
    ],
    [
      'icons',
      'Icons',
      [
        ['nav', 'On the tabs'],
        ['full', 'Tabs and buttons'],
        ['off', 'Words only']
      ]
    ],
    [
      'text_size',
      'Text size',
      [
        ['normal', 'Normal'],
        ['large', 'Large']
      ]
    ],
    [
      'motion',
      'Moving parts',
      [
        ['on', 'On'],
        ['off', 'Off']
      ]
    ],
    [
      'sound_style',
      'Sound',
      [
        ['soft', 'Soft'],
        ['bright', 'Bright'],
        ['retro', 'Retro'],
        ['chime', 'Chime'],
        ['wood', 'Wood'],
        ['toy', 'Music box']
      ]
    ]
  ];
  const EXTRA = [
    'wall',
    'material',
    'icons',
    'text_size',
    'motion',
    'sound_style',
    'sounds',
    'made_with'
  ];
  const SCENES = {
    'home-printing': 'Printing',
    'home-idle': 'Waiting',
    'pause-card': 'Paused for you',
    error: 'An error',
    files: 'Files',
    controls: 'Controls',
    settings: 'Settings'
  };

  function adviceText(a) {
    const v = { ratio: Number(a.ratio).toFixed(1), want: Number(a.want).toFixed(1) };
    if (a.id === 'text-panel')
      return I18n.t(
        'The text may be hard to read on the panels (contrast {ratio} to 1; {want} or more reads well).',
        v
      );

    if (a.id === 'muted-panel')
      return I18n.t(
        'The quiet text may be hard to read on the panels (contrast {ratio} to 1; {want} or more reads well).',
        v
      );

    if (a.id === 'accent-text')
      return I18n.t(
        'The text on the highlight may be hard to read (contrast {ratio} to 1; {want} or more reads well).',
        v
      );

    if (a.id === 'text-background')
      return I18n.t(
        'The text may be hard to read on the background (contrast {ratio} to 1; {want} or more reads well).',
        v
      );

    return a.text;
  }

  const LAYOUTS = [
    ['stock', 'Stock screen'],
    ['timer', 'Oven clock'],
    ['twin', 'The printer itself'],
    ['roomy', 'Roomy'],
    ['big', 'Big and simple'],
    ['dense', 'Everything at once'],
    ['focus', 'One big ring'],
    ['gauges', 'Dials']
  ];

  // One whole sentence per kind of change the server made, so a translation can reorder it.
  function noteText(n) {
    const a = n.args || {};
    const name = NAMES[a.key] ? I18n.t(NAMES[a.key]) : a.key;

    if (n.id === 'mended')
      return I18n.t(
        'I fixed small typing slips in what your AI wrote (curly quotes, a comma at the end or a missing closing brace).'
      );
    if (n.id === 'words_around')
      return I18n.t('Your AI added words around the look. I used only the look itself.');
    if (n.id === 'base')
      return I18n.t(
        'The starting look “{value}” isn’t one the screen has, so I started from Enhanced.',
        { value: a.value }
      );

    if (n.id === 'colour')
      return I18n.t(
        '{name} (“{value}”) isn’t a colour like #3AA0FF, so the starting look’s colour stays.',
        { name, value: a.value }
      );

    if (n.id === 'choice')
      return I18n.t(
        '{name} can’t be “{value}”. The choices are {choices}, so I kept the starting look’s.',
        { name: a.key, value: a.value, choices: a.choices }
      );

    if (n.id === 'number')
      return I18n.t('{name} must be a number, so I kept the starting look’s.', { name: a.key });
    if (n.id === 'range')
      return I18n.t('{name} must be between {low} and {high}, so I brought it into range.', {
        name: a.key,
        low: a.low,
        high: a.high
      });

    if (n.id === 'label') return I18n.t('The name was longer than 24 letters, so I shortened it.');
    if (n.id === 'about')
      return I18n.t('The one-line description was longer than 60 letters, so I shortened it.');
    if (n.id === 'unknown')
      return a.count === 1
        ? I18n.t('The screen has no setting called {names}, so I left it out.', { names: a.names })
        : I18n.t('The screen has no settings called {names}, so I left them out.', {
            names: a.names
          });

    if (n.id === 'tunes')
      return I18n.t('I left out the tunes for {names}: they were not notes the speaker can play.', {
        names: a.names
      });
    if (n.id === 'tunes_shape')
      return I18n.t('The tunes weren’t written the way the guide shows, so I left them out.');

    return n.text;
  }

  const body = () => $('slk-body');
  const copy = obj => JSON.parse(JSON.stringify(obj));

  /* The look being made stays in this browser until it is kept or another start is picked, so a reload or a closed tab
     never loses it. Only the look's own settings are kept: no file, no printer, nothing private. */
  const DRAFT = 'dejavu1.screenlook.draft';

  function saveDraft() {
    if (look)
      try {
        store.set(DRAFT, JSON.stringify({ look, editing, scene }));
      } catch (e) {
        /* no room: this visit only */
      }
  }

  function readDraft() {
    try {
      const d = JSON.parse(store.get(DRAFT) || 'null');
      if (!d || typeof d.look !== 'object' || !d.look || typeof d.look.layout !== 'string')
        return null;
      if (d.editing && !(cat.mine || []).some(m => m.id === d.editing)) d.editing = null; // that kept look is gone
      return d;
    } catch (e) {
      return null;
    }
  }

  async function load() {
    const got = await getJSON('/api/screen-looks').catch(() => null);
    if (!got || !got.builtin) {
      body().innerHTML = `<p class="log-empty">The look maker needs Deja Vu1 running on a computer or on the printer.</p>`;
      return;
    }
    cat = got;
    const draft = look ? null : readDraft();

    if (draft) {
      look = copy(draft.look);
      editing = draft.editing || null;
      if ((cat.scenes || []).some(s => s.id === draft.scene)) scene = draft.scene;
    }

    if (!look) start(cat.builtin[0].look, null);
    readPrinter();
    draw();
  }

  async function readPrinter() {
    if (!cat || cat.where === 'printer') {
      onPrinter = [];
      return;
    }
    const got = await getJSON(api('/api/screen-looks/printer')).catch(() => null);
    onPrinter =
      got && Array.isArray(got.files) && got.connected !== false && !got.demo ? got.files : [];
    drawLists();
  }

  function start(from, id) {
    look = copy(from);
    editing = id;
    if (!id && cat.builtin.some(b => b.look === from)) look.label = 'My look'; // a built-in look is a start, not a name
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
    const starts =
      cat.builtin
        .map(b => `<option value="b:${esc(b.id)}">${esc(b.look.label)}</option>`)
        .join('') +
      cat.mine.map(m => `<option value="m:${esc(m.id)}">${esc(m.look.label)}</option>`).join('');
    const layouts = LAYOUTS.map(
      ([id, label]) =>
        `<button type="button" class="btn slk-chip" role="radio" aria-checked="${look.layout === id}" data-slk-layout="${id}">${esc(I18n.t(label))}</button>`
    ).join('');
    const picks = PICKS.map(
      ([key, legend, choices]) => `<fieldset class="slk-group"><legend>${esc(legend)}</legend>
      <div class="slk-seg" role="radiogroup" aria-label="${esc(legend)}">${choices
        .map(
          ([id, label]) =>
            `<button type="button" class="btn slk-chip" role="radio" aria-checked="${(look[key] || choices[0][0]) === id}" data-slk-pick="${esc(key)}" data-slk-value="${esc(id)}">${esc(label)}</button>`
        )
        .join('')}</div></fieldset>`
    ).join('');
    const scenes = cat.scenes
      .map(
        s =>
          `<button type="button" class="btn slk-chip" role="radio" aria-checked="${scene === s.id}" data-slk-scene="${esc(s.id)}">${esc(I18n.t(SCENES[s.id] || s.label))}</button>`
      )
      .join('');
    const where =
      cat.where === 'printer'
        ? 'A kept look goes straight onto this printer, and its screen asks to use it.'
        : 'A kept look stays on this computer until you send it to the printer. Then the printer’s screen asks to use it.';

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
            <ol class="slk-steps">
              <li>Press Copy instructions for my AI and paste them into your AI (ChatGPT, Claude, Gemini or any other). Then tell it the look you want.</li>
              <li>Paste what it writes back here and press Show it. If something in it needed fixing, the fixes are listed in words.</li>
            </ol>
            <div class="slk-actions">
              <button type="button" class="btn" data-slk-do="copy-guide">Copy instructions for my AI</button>
              <a class="btn" href="screen-look-ai-guide.md" download="deja-vu1-screen-look-guide.md">Download them instead</a>
            </div>
            <label class="field">Paste what your AI wrote<textarea id="slk-paste" rows="5" spellcheck="false" autocomplete="off" placeholder="{ &quot;label&quot;: &quot;Deep sea&quot;, … }">${esc(pasted)}</textarea></label>
            <div class="slk-actions">
              <button type="button" class="btn primary" data-slk-do="show-pasted">Show it</button>
              <button type="button" class="btn" data-slk-do="copy-reply"${reply ? '' : ' hidden'}>Copy a message back to my AI</button>
            </div>
            <ul class="slk-notes" id="slk-notes" aria-live="polite">${notes.map(n => `<li>${esc(noteText(n))}</li>`).join('')}</ul>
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
    const swatch = lk =>
      `<span class="slk-swatch" style="background:linear-gradient(${esc(lk.wall_top)},${esc(lk.wall_bottom)})"><i style="background:${esc(lk.accent)}"></i></span>`;
    const send =
      cat.where === 'printer'
        ? ''
        : '<button type="button" class="btn" data-slk-do="send">Send to the printer</button>' +
          (window.ScreenRemote
            ? '<button type="button" class="btn" data-slk-do="send-use">Send and use it now</button>'
            : '');
    const mine = cat.mine.length
      ? cat.mine
          .map(
            m => `<li data-slk-id="${esc(m.id)}">${swatch(m.look)}<b>${esc(m.look.label)}</b>
        <button type="button" class="btn" data-slk-do="edit">Change</button>${send}<button type="button" class="btn" data-slk-do="delete">Delete</button></li>`
          )
          .join('')
      : '<li class="log-empty">No looks of your own yet. Change any colour above and keep it.</li>';
    const printer = onPrinter.length
      ? `<h3 class="slk-h">On the printer</h3><ul class="slk-list">${onPrinter
          .map(
            n => `<li data-slk-file="${esc(n)}"><b>${esc(n.replace(/\.json$/, ''))}</b>
        <button type="button" class="btn" data-slk-do="unsend">Remove from the printer</button></li>`
          )
          .join('')}</ul>`
      : '';

    host.innerHTML = `<h3 class="slk-h">Your looks <small>${cat.mine.length} of ${cat.max}</small></h3><ul class="slk-list">${mine}</ul>${printer}`;
  }

  function preview() {
    saveDraft();
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const ask = ++asked;
      const r = await postJSON('/api/screen-looks/preview', { look, scene });
      if (ask !== asked) return; // a newer change is already being drawn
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

      if (advice)
        advice.innerHTML = ((r.ok && r.body.advice) || [])
          .map(a => `<li>${esc(adviceText(a))}</li>`)
          .join('');
    }, 180);
  }

  /* ---- doing ----------------------------------------------------------------------------------------------------- */

  async function keep(asNew) {
    const r = await postJSON('/api/screen-looks/save', { look, id: asNew ? null : editing });
    if (!r.ok) {
      toast((r.body && r.body.error) || 'The look wasn’t kept', 'bad');
      return;
    }
    editing = r.body.id;
    look = copy(r.body.look);
    toast(
      cat.where === 'printer'
        ? 'Kept. The printer’s screen asks to use it'
        : 'Kept on this computer'
    );
    await load();
  }

  function download() {
    const file = {
      base: look.base,
      label: look.label,
      about: look.about,
      layout: look.layout,
      panel_alpha: look.panel_alpha,
      radius: look.radius
    };
    EXTRA.forEach(k => {
      if (look[k] != null) file[k] = look[k];
    });
    cat.keys.forEach(k => {
      file[k] = look[k];
    });
    const blob = new Blob([JSON.stringify(file, null, 1) + '\n'], { type: 'application/json' });
    const a = document.createElement('a');

    a.href = URL.createObjectURL(blob);
    a.download =
      (look.label || 'my-look')
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '') + '.json';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  // The server reads the text the way the screen does: it forgives what an AI gets wrong and says what it changed.
  async function showText(text, from) {
    const r = await postJSON('/api/screen-looks/read', { text, source: from });
    if (!r.ok) {
      toast((r.body && r.body.error) || 'That isn’t a screen look', 'bad');
      return false;
    }
    start(r.body.look, null);
    notes = r.body.notes || [];
    reply = r.body.reply || null;
    if (from === 'paste') pasted = text; // a pasted look stays in its box so it can be fixed and shown again
    draw();
    const shot = $('slk-shot');
    if (shot) shot.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    if (!notes.length) toast('Here it is. It needed no changes.');
    else if (notes.length === 1) toast('Here it is. I changed one thing, listed below.');
    else toast(I18n.t('Here it is. I changed {n} things, listed below.', { n: notes.length }));

    return true;
  }

  async function open(file) {
    if (!file) return;
    if (file.size > 16384) {
      toast('That file is too big to be a screen look', 'bad');
      return;
    }
    let text = '';

    try {
      text = await file.text();
    } catch (_) {
      text = '';
    }

    showText(text, 'file');
  }

  async function copyGuide() {
    let text = '';
    try {
      const r = await fetch('screen-look-ai-guide.md', { cache: 'no-cache' });
      text = r.ok ? await r.text() : '';
    } catch (_) {
      text = '';
    }

    if (!text) {
      toast('The instructions couldn’t be loaded. Use Download them instead', 'bad');
      return;
    }
    const ok = await copyText(text);

    toast(
      ok
        ? 'Copied. Paste it into your AI, then tell it the look you want.'
        : 'This page couldn’t copy. Use Download them instead',
      ok ? 'ok' : 'bad',
      6000
    );
  }

  async function copyReply() {
    if (!reply) return;
    const ok = await copyText(reply);
    toast(
      ok ? 'Copied. Paste it into your AI so it can fix the file.' : 'This page couldn’t copy',
      ok ? 'ok' : 'bad'
    );
  }

  async function sendOrRemove(kind, row, quiet) {
    const r =
      kind === 'send'
        ? await postJSON(api('/api/screen-looks/send'), { id: row.dataset.slkId })
        : await postJSON(api('/api/screen-looks/printer-delete'), { name: row.dataset.slkFile });
    if (r.ok && r.body.connected === false) {
      toast('Connect your printer first', 'bad');
      return false;
    }
    if (!r.ok) {
      toast((r.body && r.body.error) || 'The printer didn’t take it', 'bad');
      return false;
    }
    if (r.body.demo) toast('A demo printer keeps no looks; a real U1 would ask to use it');
    else if (!quiet)
      toast(
        kind === 'send' ? 'Sent. The printer’s screen asks to use it' : 'Removed from the printer'
      );

    readPrinter();

    return true;
  }

  /* Send a look, then ask the printer's screen to switch to it straight away (screen-remote.js), and open the Printer
   * screen place, where the live picture shows the change. */
  async function sendAndUse(row) {
    if (!row || !(await sendOrRemove('send', row, true))) return;
    location.hash = '#/screen';
    setTimeout(() => window.ScreenRemote && ScreenRemote.pick('custom-' + row.dataset.slkId), 300);
  }

  async function remove(id) {
    const r = await postJSON('/api/screen-looks/delete', { id });
    if (!r.ok) {
      toast((r.body && r.body.error) || 'The look wasn’t deleted', 'bad');
      return;
    }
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
      if (t.id === 'slk-paste') {
        pasted = t.value;
        return;
      }
      if (t.dataset.slkColour) look[t.dataset.slkColour] = t.value.toUpperCase();
      else if (t.id === 'slk-name') {
        look.label = t.value;
        saveDraft();
        return;
      } else if (t.id === 'slk-alpha') look.panel_alpha = Number(t.value) / 100;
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
        const found =
          kind === 'b' ? cat.builtin.find(b => b.id === id) : cat.mine.find(m => m.id === id);
        if (found) {
          start(found.look, kind === 'm' ? id : null);
          draw();
        }
      } else if (t.id === 'slk-open') {
        open(t.files && t.files[0]);
        t.value = '';
      }
    });

    host.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b || !look) return;
      if (b.dataset.slkLayout) {
        look.layout = b.dataset.slkLayout;
        draw();
        return;
      }

      if (b.dataset.slkPick) {
        look[b.dataset.slkPick] = b.dataset.slkValue;
        draw();
        return;
      }

      if (b.dataset.slkScene) {
        scene = b.dataset.slkScene;
        draw();
        return;
      }

      const what = b.dataset.slkDo;
      const row = b.closest('li');

      if (what === 'save') keep(false);
      else if (what === 'save-new') keep(true);
      else if (what === 'download') download();
      else if (what === 'copy-guide') copyGuide();
      else if (what === 'copy-reply') copyReply();
      else if (what === 'show-pasted') showText(($('slk-paste') || {}).value || pasted, 'paste');
      else if (what === 'edit' && row) {
        const found = cat.mine.find(m => m.id === row.dataset.slkId);
        if (found) {
          start(found.look, found.id);
          draw();
          host.scrollIntoView({ block: 'start', behavior: 'smooth' });
        }
      } else if (what === 'send' || what === 'unsend') sendOrRemove(what, row);
      else if (what === 'send-use') sendAndUse(row);
      else if (what === 'delete' && row) remove(row.dataset.slkId);
    });

    // Built the first time the card is on screen: Settings is not where most visits go.
    const seen = new IntersectionObserver(entries => {
      if (entries.some(en => en.isIntersecting)) {
        seen.disconnect();
        load();
      }
    });

    seen.observe(host);
  }

  // Putting the screen on a printer has its own place now (screen-setup.js, #/screen); this card links to it.

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();

  return { load };
})();
