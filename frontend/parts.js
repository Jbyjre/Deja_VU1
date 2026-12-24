/* parts.js: the Parts card on the AI screen.
 *
 * What the assistant has made, every version of it with its size, its weight if solid and whether it is a closed shell a slicer can print,
 * a 3D view of the version you pick (the same viewer Files uses), the way back to an earlier version, and the way on: Open in Slicer, Download,
 * or a change asked for in your own words. The facts come from the server (backend/part_versions.py: GET /api/parts, POST /api/parts/*); this
 * file only shows them and never works a figure out beyond volume times density for the material you pick.
 *
 * The card is one node that outlives the AI screen's redraws (assistant-part1.js draws the page again whenever something changes), so the 3D view
 * is not rebuilt each time and the WebGL canvas keeps its context. Parts.node() is what the page puts in its slot. */
'use strict';
(() => {
  const MATERIAL_KEY = 'dejavu1.parts.material';
  const U1_MM = 270;
  const st = {
    data: null,
    part: '',
    version: 0,
    material: store.get(MATERIAL_KEY) || '',
    file: '',
    token: 0,
    busy: false,
    error: '',
    viewer: null
  };
  let root = null;
  let refreshing = null;

  const demo = () => typeof tourOn === 'function' && tourOn();

  const num = (v, d = 1) =>
    typeof v === 'number' && isFinite(v)
      ? v.toLocaleString(undefined, { maximumFractionDigits: d })
      : '–';

  const sizeText = s =>
    Array.isArray(s) ? s.map(v => num(v, v < 10 ? 1 : 0)).join(' × ') + ' mm' : '–';
  const partOf = id => (st.data ? st.data.parts.find(p => p.id === id) : null);
  const current = () => partOf(st.part);
  const versionOf = (p, n) => (p ? p.versions.find(v => v.n === n) : null);

  function ago(seconds) {
    const s = Math.max(0, Math.round(Date.now() / 1000 - seconds));
    if (s < 60) return 'just now';
    if (s < 3600) return `${Math.floor(s / 60)} min ago`;
    if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
    return `${Math.floor(s / 86400)} d ago`;
  }

  function density() {
    const table = (st.data && st.data.materials) || {};
    const name = table[st.material] ? st.material : (st.data && st.data.default_material) || 'PLA';
    return { name, value: table[name] || 1.24 };
  }

  /* One badge for what the check found: the words the server wrote stay in the sentence under the figures. */
  function shell(check) {
    if (!check || check.checked === false) return { kind: 'dim', label: 'Not checked' };
    if (check.open_edges || check.non_manifold_edges)
      return {
        kind: 'warn',
        label: `${(check.open_edges || 0) + (check.non_manifold_edges || 0)} gaps`
      };

    if (check.wrong_way_edges || check.inside_out) return { kind: 'warn', label: 'Faces flipped' };
    if (check.pieces > 1) return { kind: 'info', label: `${check.pieces} pieces` };
    return { kind: 'ok', label: 'Closed' };
  }

  function node() {
    if (root) return root;
    root = document.createElement('section');
    root.className = 'card liquid-glass ai-parts';
    root.id = 'ai-parts';
    root.setAttribute('aria-label', 'Parts');
    root.innerHTML = `<div class="card-head"><div><h2>Parts</h2><p class="card-sub">Every change the assistant makes is a version you can go back to.</p></div>
        <div class="pt-tools" id="pt-tools"></div></div>
      <p class="pt-error" id="pt-error" role="alert" hidden></p>
      <div class="pt-empty" id="pt-empty" hidden></div>
      <div class="pt-body" id="pt-body" hidden>
        <nav class="pt-parts" id="pt-parts" aria-label="Your parts"></nav>
        <div class="pt-stage">
          <div class="pt-view" id="pt-view"><canvas id="pt-canvas" role="img" aria-label="3D view of the part"></canvas><img id="pt-thumb" alt="" hidden><p class="pt-note" id="pt-note" hidden></p></div>
          <div class="pt-facts" id="pt-facts"></div>
          <div class="pt-actions" id="pt-actions"></div>
        </div>
        <div class="pt-side"><h3>Versions</h3><ol class="pt-list" id="pt-list"></ol>
          <form class="pt-ask" id="pt-ask"><label for="pt-ask-text">Ask for a change</label>
            <textarea id="pt-ask-text" rows="2" placeholder="Make it 5 mm taller and add two M4 holes"></textarea>
            <div class="pt-ask-row"><button class="btn primary small" type="submit">Ask the assistant</button></div></form></div>
      </div>
      <details class="pt-more" id="pt-more"><summary>Start a part from a model you already have</summary>
        <div class="pt-start-row"><label class="sr-only" for="pt-pick">A model in your library</label>
          <select id="pt-pick"><option value="">Loading the library…</option></select>
          <button type="button" class="btn small primary" data-start disabled>Start a part</button></div>
        <div class="pt-start-row"><button type="button" class="btn small" data-upload>Add a model from this computer</button>
          <input type="file" id="pt-upload" accept=".stl,.3mf,.obj" hidden aria-label="A model file from this computer (STL, 3MF or OBJ)"></div>
        <p class="pt-hint">The model becomes version 1 of a new part. Nothing in your library changes, and a file you add is never allowed to replace one you have.</p></details>`;
    root.addEventListener('click', onClick);
    root.querySelector('#pt-more').addEventListener('toggle', e => {
      if (e.target.open) fillPicker();
    });
    root.addEventListener('change', onChange);
    root.querySelector('#pt-ask').addEventListener('submit', onAsk);

    return root;
  }

  const q = id => root && root.querySelector('#' + id);

  async function refresh(select) {
    if (refreshing) return refreshing;
    refreshing = (async () => {
      const data = await getJSON(api('/api/parts')).catch(() => null);
      refreshing = null;
      if (!data || !Array.isArray(data.parts)) {
        st.error = 'The parts could not be read.';
        draw();
        return;
      }

      st.error = '';
      st.data = data;
      if (!st.material || !data.materials[st.material])
        st.material = data.default_material || 'PLA';
      if (select && partOf(select.part)) {
        st.part = select.part;
        st.version = select.version || partOf(select.part).current;
      }
      if (!partOf(st.part)) {
        const first = data.parts[0];
        st.part = first ? first.id : '';
        st.version = first ? first.current : 0;
      } else if (!versionOf(partOf(st.part), st.version)) st.version = partOf(st.part).current;

      draw();
    })();

    return refreshing;
  }

  function draw() {
    if (!root) return;
    const data = st.data,
      parts = data ? data.parts : [];
    const err = q('pt-error');

    err.hidden = !st.error;
    err.textContent = st.error;
    q('pt-body').hidden = !parts.length;
    q('pt-empty').hidden = !!parts.length;
    q('pt-more').hidden = demo();
    if (!parts.length) {
      drawEmpty();
      return;
    }
    drawParts();
    drawVersions();
    drawFacts();
    loadView();
  }

  function drawEmpty() {
    const box = q('pt-empty');
    const inDemo = demo();
    const ideas = [
      'A 40 mm wall hook with two screw holes',
      'A round lid, 60 mm across, 3 mm thick',
      'A gear with 24 teeth for a 5 mm shaft'
    ];

    box.innerHTML = `<p><b>No parts yet.</b> ${inDemo ? 'Not in the online demo. In the app, your AI makes parts here.' : 'Describe one to the assistant, or start from a model in your library.'}</p>
      ${inDemo ? '' : `<div class="pt-ideas">${ideas.map(t => `<button type="button" class="btn small" data-ask="${esc(t)}">${esc(t)}</button>`).join('')}</div>`}`;
    if (!inDemo) {
      q('pt-more').open = true;
      fillPicker();
    }
  }

  async function fillPicker() {
    const pick = q('pt-pick');
    if (!pick) return;
    const rows = await getJSON(api('/api/files')).catch(() => null);
    const models = ((rows && (rows.files || rows)) || []).filter(f =>
      ['stl', '3mf', 'obj'].includes(String(f.kind || '').toLowerCase())
    );
    if (!q('pt-pick')) return;
    const chosen = pick.value;

    pick.innerHTML = models.length
      ? `<option value="">Choose a model…</option>${models.map(f => `<option value="${esc(f.name)}">${esc(f.name)}</option>`).join('')}`
      : '<option value="">No models in the library yet</option>';
    if (chosen && [...pick.options].some(o => o.value === chosen)) pick.value = chosen;
    const b = root.querySelector('[data-start]');
    if (b) b.disabled = !pick.value;
  }

  function drawParts() {
    const nav = q('pt-parts');
    const parts = st.data.parts;
    nav.hidden = parts.length < 2;
    nav.innerHTML = parts
      .map(
        p =>
          `<button type="button" class="pt-chip${p.id === st.part ? ' is-on' : ''}" data-part="${esc(p.id)}" aria-pressed="${p.id === st.part}">${esc(p.name)}<small>${p.versions.length}</small></button>`
      )
      .join('');
  }

  function drawVersions() {
    const p = current();
    q('pt-list').innerHTML = p.versions
      .slice()
      .reverse()
      .map(v => {
        const c = v.check || {},
          s = shell(c),
          on = v.n === st.version,
          now = v.n === p.current;
        return `<li><button type="button" class="pt-v${on ? ' is-on' : ''}${now ? ' is-current' : ''}" data-v="${v.n}" aria-pressed="${on}">
        <span class="pt-v-n">v${v.n}</span><span class="pt-v-how">${esc(v.how || 'Made')}</span>
        <span class="pt-v-meta"><span class="pt-badge is-${s.kind}">${esc(s.label)}</span>${v.state !== 'ok' ? `<span class="pt-badge is-warn">${v.state === 'missing' ? 'File removed' : 'File edited'}</span>` : ''}${now ? '<span class="pt-badge is-now">Next change builds on this</span>' : ''}</span>
        <span class="pt-v-when">${esc(c.size_mm ? sizeText(c.size_mm) + ' · ' : '')}${esc(ago(v.at))}</span></button></li>`;
      })
      .join('');
  }

  function drawFacts() {
    const p = current(),
      v = versionOf(p, st.version);
    if (!v) return;
    const c = v.check || {},
      d = density(),
      s = shell(c);
    const weight = typeof c.volume_cm3 === 'number' ? c.volume_cm3 * d.value : null;
    const fits = Array.isArray(c.size_mm) ? c.size_mm.every(x => x <= U1_MM) : null;
    const before = versionOf(p, v.parent),
      bc = before && before.check;
    let change = '';

    if (bc && Array.isArray(bc.size_mm) && Array.isArray(c.size_mm)) {
      const bits = [];
      if (sizeText(bc.size_mm) !== sizeText(c.size_mm))
        bits.push(`${sizeText(bc.size_mm)} → ${sizeText(c.size_mm)}`);
      if (
        typeof bc.volume_cm3 === 'number' &&
        typeof c.volume_cm3 === 'number' &&
        bc.volume_cm3 !== c.volume_cm3
      )
        bits.push(`${num(bc.volume_cm3 * d.value)} → ${num(weight)} g`);

      change = bits.length
        ? `<p class="pt-change">From v${before.n}: ${esc(bits.join(' · '))}</p>`
        : `<p class="pt-change">Same size and weight as v${before.n}.</p>`;
    }

    const materials = Object.keys(st.data.materials || {});

    q('pt-facts').innerHTML = `<dl class="pt-stats">
        <div><dt>Size</dt><dd>${esc(sizeText(c.size_mm))}</dd><dd class="pt-under">${fits === null ? '' : fits ? 'Fits the U1' : 'Too big for the U1 (270 mm each way)'}</dd></div>
        <div><dt>Volume</dt><dd>${num(c.volume_cm3, 2)} cm³</dd><dd class="pt-under">${num(c.triangles, 0)} triangles</dd></div>
        <div><dt>Weight if solid</dt><dd>${weight === null ? '–' : num(weight) + ' g'}</dd>
          <dd class="pt-under"><label class="pt-mat"><span class="sr-only">Material</span><select id="pt-material" aria-label="Material for the weight">${materials.map(m => `<option${m === d.name ? ' selected' : ''}>${esc(m)}</option>`).join('')}</select></label> · a print uses less</dd></div>
        <div><dt>Shell</dt><dd><span class="pt-badge is-${s.kind}">${esc(s.label)}</span></dd><dd class="pt-under">${esc(c.verdict || c.why || '')}</dd></div>
      </dl>${change}${v.state === 'changed' ? '<p class="pt-stale">This file was edited after the version was made, so these figures may no longer fit. <button type="button" class="btn small" data-recheck>Measure again</button></p>' : ''}${v.state === 'missing' ? '<p class="pt-stale">This file is no longer in the library. The figures are from when it was made.</p>' : ''}`;
    const here = v.n === p.current;

    q('pt-actions').innerHTML =
      `${v.state === 'missing' ? '' : `<button type="button" class="btn primary small" data-slicer>Open in Slicer</button>`}
      ${here ? '' : '<button type="button" class="btn small" data-use>Build on this version</button>'}
      ${v.state === 'missing' ? '' : `<a class="btn small" href="${esc(api('/api/files/raw?name=' + encodeURIComponent(v.file) + '&download=1'))}" download>Download</a>`}
      <button type="button" class="btn small" data-rename>Rename</button><button type="button" class="btn small" data-forget>Forget this part</button>`;
  }

  /* ---- the 3D view -------------------------------------------------------------------------------------------------------------------- */
  async function loadView() {
    const p = current(),
      v = versionOf(p, st.version);
    const canvas = q('pt-canvas'),
      thumb = q('pt-thumb'),
      note = q('pt-note');
    if (!v || !canvas) return;
    if (v.file === st.file && st.viewer) return;
    const mine = ++st.token;

    st.file = v.file;
    note.hidden = true;
    if (v.state === 'missing') {
      clearView();
      note.textContent = 'This file is no longer in the library.';
      note.hidden = false;
      return;
    }

    try {
      if (!st.viewer) {
        try {
          st.viewer = new DV3D.Viewer(canvas);
        } catch (e) {
          st.viewer = null;
          thumb.src = api('/api/files/thumb?name=' + encodeURIComponent(v.file));
          thumb.hidden = false;
          canvas.hidden = true;
          note.textContent = '3D view unavailable here: ' + (e.message || 'WebGL could not start');
          note.hidden = false;
          return;
        }
      }

      const res = await fetch(api('/api/files/raw?name=' + encodeURIComponent(v.file)));

      if (!res.ok)
        throw new Error(
          (await res.json().catch(() => ({}))).error || `The server said ${res.status}`
        );
      const mesh = await DV3D.parseModel(await res.arrayBuffer(), v.file);
      if (mine !== st.token) return;
      thumb.hidden = true;
      canvas.hidden = false;
      st.viewer.setMesh(
        mesh,
        getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#ff7a2f'
      );
      canvas.setAttribute(
        'aria-label',
        `3D view of ${p.name}, version ${v.n}: ${sizeText((v.check || {}).size_mm)}`
      );
    } catch (e) {
      if (mine !== st.token) return;
      st.file = '';
      note.textContent = `Could not show ${v.file}: ${e.message}`;
      note.hidden = false;
    }
  }

  function clearView() {
    if (st.viewer) {
      st.viewer.clear();
      st.viewer.draw();
    }
    const thumb = q('pt-thumb');
    if (thumb) thumb.hidden = true;
  }

  /* ---- doing things ---------------------------------------------------------------------------------------------------------------------- */
  async function call(verb, body) {
    if (st.busy) return null;
    st.busy = true;
    const res = await postJSON(api('/api/parts/' + verb), body);
    st.busy = false;
    if (!res.ok) {
      toast(res.body.error || 'That did not work', 'bad');
      return null;
    }
    return res.body;
  }

  async function onClick(e) {
    const t = e.target.closest('button, a');
    if (!t || !root.contains(t)) return;
    const p = current();

    if (t.dataset.part) {
      st.part = t.dataset.part;
      st.version = partOf(st.part).current;
      st.file = '';
      draw();
      return;
    }

    if (t.dataset.v) {
      st.version = +t.dataset.v;
      drawVersions();
      drawFacts();
      loadView();
      return;
    }

    if (t.dataset.ask) {
      if (window.Assistant) Assistant.ask(t.dataset.ask);
      return;
    }
    if (t.hasAttribute('data-upload')) {
      const input = q('pt-upload');
      if (input) input.click();
      return;
    }

    if (t.hasAttribute('data-start')) {
      const pick = q('pt-pick');
      if (!pick || !pick.value) return;
      const made = await call('start', { file: pick.value });
      if (made) await refresh({ part: made.id, version: made.current });
      return;
    }

    if (!p) return;
    const v = versionOf(p, st.version);

    if (t.hasAttribute('data-slicer')) {
      if (window.Slicer) Slicer.open(v.file);
      return;
    }
    if (t.hasAttribute('data-use')) {
      if (await call('use', { part: p.id, version: v.n })) {
        toast(`The next change builds on version ${v.n}. Nothing was deleted.`, 'info');
        await refresh({ part: p.id, version: v.n });
      }
      return;
    }

    if (t.hasAttribute('data-recheck')) {
      if (await call('recheck', { part: p.id, version: v.n }))
        await refresh({ part: p.id, version: v.n });
      return;
    }

    if (t.hasAttribute('data-rename')) {
      const name = window.prompt('A new name for this part', p.name);
      if (
        name &&
        name.trim() &&
        name.trim() !== p.name &&
        (await call('rename', { part: p.id, name: name.trim() }))
      )
        await refresh({ part: p.id, version: st.version });

      return;
    }

    if (t.hasAttribute('data-forget')) {
      if (
        !window.confirm(
          `Forget ${p.name}? Its ${p.versions.length} file${p.versions.length === 1 ? ' stays' : 's stay'} in the library. Only the list of versions goes.`
        )
      )
        return;

      if (await call('forget', { part: p.id })) {
        st.part = '';
        st.file = '';
        clearView();
        await refresh();
      }
    }
  }

  /* A model from this computer goes into the library under a name no file has (keep=1: the server never replaces one), then becomes version 1 of a new part. */
  async function addModel(file) {
    const input = q('pt-upload');
    if (input) input.value = '';
    if (!file) return;
    if (!/\.(stl|3mf|obj)$/i.test(file.name)) {
      toast('Choose an STL, 3MF or OBJ model.', 'bad');
      return;
    }
    const res = await fetch('/api/files/upload?keep=1&name=' + encodeURIComponent(file.name), {
      method: 'POST',
      body: file
    }).catch(() => null);
    const saved = res ? await res.json().catch(() => ({})) : {};

    if (!res || !res.ok) {
      toast(
        `Could not add ${file.name}: ${saved.error || (res ? 'the server said ' + res.status : 'the server did not answer')}`,
        'bad',
        6000
      );
      return;
    }

    const made = await call('start', { file: saved.name });

    if (made) {
      toast(`Added ${saved.name} and started a part from it.`, 'ok');
      await refresh({ part: made.id, version: made.current });
    } else {
      toast(`${saved.name} is in your files, but no part was started from it.`, 'info', 6000);
    }
  }

  function onChange(e) {
    if (e.target.id === 'pt-upload') {
      addModel(e.target.files && e.target.files[0]);
      return;
    }
    if (e.target.id === 'pt-pick') {
      const b = root.querySelector('[data-start]');
      if (b) b.disabled = !e.target.value;
      return;
    }

    if (e.target.id !== 'pt-material') return;
    st.material = e.target.value;
    store.set(MATERIAL_KEY, st.material);
    drawFacts();
  }

  function onAsk(e) {
    e.preventDefault();
    const p = current(),
      v = versionOf(p, st.version),
      box = q('pt-ask-text');
    const text = box.value.trim();
    if (!p || !text || !window.Assistant) return;
    box.value = '';
    Assistant.ask(
      `Change the part ${p.name}, version ${v.n} (file ${v.file}): ${text}`,
      undefined,
      undefined,
      'parts'
    );
  }

  /* The card counts as shown only while it is on a screen the person can see. */
  const onScreen = () => !!root && root.isConnected && root.offsetParent !== null;

  /* What the assistant is told when you send a message while this card shows a part, so "make it taller" means this one. */
  function context() {
    const p = current(),
      v = versionOf(p, st.version);
    if (!onScreen() || !p || !v) return '';
    return `The Parts card shows the part ${p.name}, version ${v.n} (file ${v.file}); the next change builds on version ${p.current}.`;
  }

  /* Parts.attach(slot): the page put the card in its slot. The page redraws often, so the list is asked for again only when the last answer is a few seconds old. */
  let fetchedAt = 0;

  function attach(slot) {
    slot.replaceWith(node());
    if (st.data && Date.now() - fetchedAt < 4000) {
      draw();
      return;
    }
    fetchedAt = Date.now();
    refresh();
  }

  /* Parts.show(part, version) brings that version up; the chat's cards use it, so a new version appears as soon as it is made. */
  function show(part, version) {
    fetchedAt = Date.now();
    return refresh({ part, version });
  }

  window.Parts = { attach, refresh, context, node, show, onScreen };
})();
