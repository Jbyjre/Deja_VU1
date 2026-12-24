/* projects.js: the Projects part of Files (#projects-card).
 *
 * One list of everything Files can open: the library and the recent projects of every slicer found on this computer
 * (GET /api/projects, which reads the slicers' own lists and never changes them). Open is the main action: it asks
 * POST /api/projects/open to bring the project in and set it up for the U1, then puts it on the Slicer's plate, and
 * says in words anything that could not carry over. A project changed in its slicer since it was brought in is
 * marked, and Open brings the new version in (the earlier copy stays in Files).
 *
 * The list refreshes by itself while this part is on screen and when the window gets focus again (coming back from a
 * slicer), so a project saved there shows up without a button. Every text that reaches innerHTML goes through esc().
 */
'use strict';
(() => {
  const host = document.getElementById('projects-card');
  if (!host) return;
  const $id = id => document.getElementById(id);
  const VIEW = 'dejavu1.projects.view';
  const SORT = 'dejavu1.projects.sort';
  const SOURCES_SHOWN = 6;
  const state = {
    list: [],
    slicers: [],
    found: false,
    allowed: null,
    last: null,
    loaded: false,
    error: '',
    q: '',
    source: 'all',
    sort: 'new',
    view: 'list',
    selected: null,
    busy: '',
    report: {},
    pending: 0,
    timer: 0,
    retries: 0,
    loading: false
  };

  try {
    state.view = localStorage.getItem(VIEW) === 'grid' ? 'grid' : 'list';
  } catch (_) {
    /* private window */
  }

  try {
    state.sort = ['new', 'used', 'name', 'long'].includes(localStorage.getItem(SORT))
      ? localStorage.getItem(SORT)
      : 'new';
  } catch (_) {
    /* private window */
  }

  const enc = encodeURIComponent;
  const kindOf = row => (row.kind || '').toLowerCase();
  const isModel = row => ['3mf', 'stl', 'obj'].includes(kindOf(row));

  const hm = hours => {
    if (hours == null || !isFinite(hours)) return '';
    const mins = Math.round(hours * 60);
    return mins < 60 ? `${mins} min` : `${Math.floor(mins / 60)} h ${mins % 60} min`;
  };

  const size = bytes =>
    bytes >= 1048576
      ? `${(bytes / 1048576).toFixed(1)} MB`
      : `${Math.max(1, Math.round(bytes / 1024))} KB`;

  const when = epoch => {
    if (!epoch) return '';
    const s = Date.now() / 1000 - epoch;
    if (s < 90) return 'just now';
    if (s < 3600) return `${Math.round(s / 60)} min ago`;
    if (s < 86400) return `${Math.round(s / 3600)} h ago`;
    if (s < 86400 * 14) return `${Math.round(s / 86400)} d ago`;
    return new Date(epoch * 1000).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric'
    });
  };

  const safeColour = c => (/^#[0-9a-f]{6}$/i.test(c || '') ? c : '');
  const slicerOf = row => (row.from && row.from.app) || (row.details && row.details.slicer) || '';

  const sourceOf = row => {
    if (row.from && row.from.app) return row.from.app;
    if (kindOf(row) === 'gcode') return 'G-code';
    if (kindOf(row) === '3mf') return (row.details && row.details.slicer) || 'Files';
    return 'Models';
  };

  const thumbUrl = row => {
    if (!row.thumbnail) return '';
    if (row.key.startsWith('slicer:'))
      return `/api/projects/thumb?key=${enc(row.key)}&v=${row.modified}`;
    return tourOn()
      ? `demo/thumbs/${enc(row.name)}.png`
      : `/api/files/thumb?name=${enc(row.name)}&v=${row.modified}`;
  };

  /* ---- what a row says about itself ---------------------------------------------------------------------------------- */
  function figures(row) {
    const d = row.details || {};
    const out = [];
    if (d.plates > 1) out.push(`${d.plates} plates`);
    if (d.filaments > 4) out.push(`${d.filaments} colours on 4 heads`);
    else if (d.filaments > 1) out.push(`${d.filaments} colours`);
    if (d.sliced && d.sliced.hours) out.push(hm(d.sliced.hours));
    if (d.sliced && d.sliced.grams) out.push(`${d.sliced.grams} g`);
    if (!out.length && row.size_mm)
      out.push(`${row.size_mm.map(v => v.toFixed(v < 10 ? 1 : 0)).join(' × ')} mm`);
    return out.join(' · ');
  }

  function swatches(row) {
    const list = ((row.details && row.details.colours) || []).map(safeColour).filter(Boolean);
    return list.length
      ? `<span class="pj-sw" aria-hidden="true">${list.map(c => `<i style="background:${c}"></i>`).join('')}</span>`
      : '';
  }

  function badges(row) {
    const out = [];
    if (row.from && row.from.changed)
      out.push(
        `<span class="pj-b is-changed">Changed in ${esc(row.from.app || 'the slicer')}</span>`
      );
    else if (!row.in_files) out.push('<span class="pj-b is-new">Not in Files yet</span>');

    const d = row.details;

    if (d && d.ready && kindOf(row) === '3mf')
      out.push('<span class="pj-b is-ready">Set up for a Snapmaker</span>');
    if (d && d.over_heads) out.push('<span class="pj-b is-warn">More colours than heads</span>');
    if (row.origin === 'earlier') out.push('<span class="pj-b">Earlier copy</span>');
    if (row.detail_state === 'pending') out.push('<span class="pj-b">Reading…</span>');
    return out.join('');
  }

  /* ---- filtering, sorting ---------------------------------------------------------------------------------------------- */
  function shown() {
    const q = state.q.trim().toLowerCase();
    const list = state.list.filter(
      r =>
        (state.source === 'all' || sourceOf(r) === state.source) &&
        (!q ||
          `${r.name} ${sourceOf(r)} ${((r.details && r.details.types) || []).join(' ')} ${r.note || ''}`
            .toLowerCase()
            .includes(q))
    );
    const by = {
      new: (a, b) => Math.max(b.modified, b.opened) - Math.max(a.modified, a.opened),
      used: (a, b) => (b.opened || 0) - (a.opened || 0) || b.modified - a.modified,
      name: (a, b) =>
        a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }),
      long: (a, b) =>
        ((b.details && b.details.sliced && b.details.sliced.hours) || 0) -
        ((a.details && a.details.sliced && a.details.sliced.hours) || 0)
    }[state.sort];

    return list.slice().sort(by);
  }

  const sources = () => {
    const count = {};
    for (const r of state.list) count[sourceOf(r)] = (count[sourceOf(r)] || 0) + 1;
    return Object.entries(count).sort((a, b) => b[1] - a[1]);
  };

  /* ---- drawing ---------------------------------------------------------------------------------------------------------- */
  function rowHtml(r) {
    const sel = state.selected === r.key;
    const busy = state.busy === r.key;
    const openKey = r.open_key || r.key;
    const meta = [
      slicerOf(r) || kindOf(r).toUpperCase(),
      figures(r),
      when(Math.max(r.modified, r.opened))
    ]
      .filter(Boolean)
      .join(' · ');
    const thumb = thumbUrl(r);

    return `<li class="pj-item${sel ? ' is-selected' : ''}" role="listitem" data-key="${esc(r.key)}">
      <button type="button" class="pj-select" data-select="${esc(r.key)}" aria-pressed="${sel}" aria-label="${esc(r.name)}">
        <span class="pj-thumb">${thumb ? `<img loading="lazy" alt="" src="${esc(thumb)}" data-hide-on-error>` : `<b>${esc(kindOf(r).toUpperCase())}</b>`}</span>
        <span class="pj-text"><span class="pj-name">${escName(r.name)}</span><span class="pj-meta">${esc(meta)}</span>
          <span class="pj-tags">${swatches(r)}${badges(r)}</span></span>
      </button>
      <button type="button" class="btn small pj-open${r.from && r.from.changed ? '' : ' primary'}" data-open="${esc(openKey)}"${busy ? ' disabled' : ''}>${busy ? 'Opening…' : r.from && r.from.changed ? 'Open new version' : 'Open'}</button>
    </li>`;
  }

  function previewHtml(r) {
    if (!r) return `<p class="log-empty pj-hint">Choose a project to see what it holds.</p>`;
    const d = r.details || {};
    const rows = [];

    const add = (k, v) => {
      if (v) rows.push(`<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`);
    };

    add('Made in', esc(slicerOf(r) || (kindOf(r) === 'gcode' ? 'Already sliced (G-code)' : '')));
    if (d.plates > 1) add('Plates', `${d.plates}`);
    if (d.filaments)
      add(
        'Colours',
        `${swatches(r)} ${d.over_heads ? `${d.filaments} colours, 4 heads` : d.filaments === 1 ? '1 colour' : `${d.filaments} colours`}`
      );

    if (d.types && d.types.length) add('Material', esc(d.types.join(', ')));
    if (d.sliced && d.sliced.hours)
      add(
        'Estimated print',
        `${esc(hm(d.sliced.hours))}${d.sliced.grams ? ` · ${d.sliced.grams} g` : ''} <small>from the project's own slice</small>`
      );

    if (r.size_mm)
      add('Size', `${esc(r.size_mm.map(v => v.toFixed(v < 10 ? 1 : 0)).join(' × '))} mm`);
    add('File', `${esc(size(r.bytes))}${r.in_files ? '' : ' · in your slicer'}`);
    add('Changed', esc(when(r.modified)));
    const note = state.report[r.key];
    const words = note
      ? `<div class="pj-report" role="status"><h3>${note.problem ? 'It came in as it is' : 'Set up for the U1'}</h3>
        <ul>${(note.problem ? [note.problem.error] : note.words).map(w => `<li>${esc(w)}</li>`).join('')}</ul></div>`
      : '';
    const changed =
      r.from && r.from.changed
        ? `<p class="pj-alert" role="status">${esc(r.from.app || 'Your slicer')} saved this project again after you brought it in. Opening it brings the new version in and keeps the earlier copy.</p>`
        : '';
    const large =
      r.detail_state === 'too_large'
        ? '<p class="field-hint">This project is large, so its details are not read here. It still opens.</p>'
        : '';
    const problem = d.error ? `<p class="pj-alert" role="status">${esc(d.error)}</p>` : '';
    const thumb = thumbUrl(r);
    const slicerKey = r.from && r.from.id ? `slicer:${r.from.id}` : '';

    // Snapmaker Orca by name: a slicer's project or a .3mf in the library, when the server found the program (slicer_app)
    const orcaKey =
      slicerKey ||
      (/\.3mf$/i.test(r.name || '') && String(r.key || '').startsWith('file:') ? r.key : '');

    return `<div class="pj-pv-pic">${thumb ? `<img alt="" src="${esc(thumb)}" data-hide-on-error>` : ''}</div>
      <h3 class="pj-pv-name" title="${esc(r.name)}">${escName(r.name)}</h3>
      ${changed}${problem}
      <dl class="pj-facts">${rows.join('')}</dl>${large}${words}
      <div class="pj-actions">
        <button type="button" class="btn primary" data-open="${esc(r.open_key || r.key)}"${state.busy === r.key ? ' disabled' : ''}>${isModel(r) ? 'Open in the Slicer' : r.from && r.from.changed ? 'Open new version' : 'Open'}</button>
        ${orcaKey && state.app && !tourOn() ? `<button type="button" class="btn" data-reveal="orca" data-rkey="${esc(orcaKey)}">${state.app === 'OrcaSlicer' ? 'Open in OrcaSlicer' : 'Open in Snapmaker Orca'}</button>` : ''}
        ${
          slicerKey && !tourOn()
            ? `<button type="button" class="btn" data-reveal="open" data-rkey="${esc(slicerKey)}">Open in my slicer</button>
          <button type="button" class="btn" data-reveal="show" data-rkey="${esc(slicerKey)}">Show in folder</button>`
            : ''
        }
      </div>`;
  }

  function sourceChips() {
    const list = sources();
    if (list.length < 2) return '';
    const chip = (key, label, n) =>
      `<button type="button" class="pj-chip${state.source === key ? ' is-on' : ''}" data-source="${esc(key)}" aria-pressed="${state.source === key}">${esc(label)} <small>${n}</small></button>`;
    return (
      chip('all', 'All', state.list.length) +
      list
        .slice(0, SOURCES_SHOWN)
        .map(([k, n]) => chip(k, k, n))
        .join('')
    );
  }

  function summary() {
    if (!state.loaded) return 'Looking for your projects…';
    if (!state.list.length)
      return state.found
        ? 'Nothing here yet. Open a project in your slicer and it shows up here.'
        : 'Nothing here yet.';
    const names = state.slicers.filter(s => s.count).map(s => `${s.app} (${s.count})`);
    return names.length
      ? `Also found in your slicers: ${names.join(', ')}. Nothing in them is changed.`
      : '';
  }

  // The question is asked once. The answer is the server's (POST /api/projects/settings): without a yes it never opens a slicer's folder.
  const askHtml =
    () => `<div class="pj-ask" role="group" aria-labelledby="pj-ask-t"><b id="pj-ask-t">Show the projects from your slicers here?</b>
    <p>Deja Vu1 reads the list of recent projects that Snapmaker Orca, OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and PrusaSlicer keep on this computer. It only reads. It never changes a slicer's files, and nothing leaves this computer.</p>
    <div class="pj-ask-go"><button type="button" class="btn primary" data-allow="yes">Show them</button><button type="button" class="btn" data-allow="no">Not now</button></div></div>`;

  const quietHtml = () => {
    if (tourOn() || state.error || !state.loaded) return '';
    if (state.allowed === true)
      return `<button type="button" class="pj-quiet" data-allow="no">Stop showing my slicers' projects</button>`;
    if (state.allowed === false)
      return `<button type="button" class="pj-quiet" data-allow="yes">Show my slicers' projects</button>`;
    return '';
  };

  function continueHtml() {
    const r = state.list.find(x => x.name === state.last);
    if (!r || !state.last) return '';
    return `<div class="pj-continue"><span>Continue where you left off</span><b>${escName(r.name)}</b>
      <button type="button" class="btn small" data-open="${esc(r.key)}">Continue</button></div>`;
  }

  function render() {
    const body = $id('pj-list');
    if (!body) return;
    const list = shown();
    const sel = state.list.find(r => r.key === state.selected) || null;

    $id('pj-sub').textContent = summary();
    paint(
      $id('pj-ask'),
      state.allowed === null && state.loaded && !state.error && !tourOn() ? askHtml() : ''
    );
    paint($id('pj-quiet'), quietHtml());
    paint($id('pj-continue'), continueHtml());
    const chips = sourceChips();

    paint($id('pj-sources'), chips);
    $id('pj-sources').hidden = !chips;
    $id('pj-tools').hidden = state.list.length < 2;
    host.dataset.view = state.view;
    for (const b of host.querySelectorAll('[data-view]'))
      b.setAttribute('aria-pressed', String(b.dataset.view === state.view));
    let html;

    if (state.error) html = `<li class="pj-empty log-empty">${esc(state.error)}</li>`;
    else if (!state.loaded) html = '<li class="pj-empty log-empty">Looking…</li>';
    else if (!state.list.length) {
      html = `<li class="pj-empty"><b>No projects yet</b><span>Add a model or a project file, or save one in a slicer on this computer.</span>
        <button type="button" class="btn small" data-add>Add files</button></li>`;
    } else if (!list.length)
      html = `<li class="pj-empty log-empty">No project matches. Try part of its name, a slicer or a material.</li>`;
    else html = list.map(rowHtml).join('');

    paint(body, html);
    paint($id('pj-preview'), previewHtml(sel));
    $id('pj-preview').hidden = !state.list.length;
  }

  /* ---- loading ---------------------------------------------------------------------------------------------------------- */
  async function load() {
    if (state.loading) return;
    state.loading = true;
    try {
      const data = await getJSON('/api/projects');
      if (!data || data.error || !Array.isArray(data.projects)) {
        state.error =
          data && data.module_disabled
            ? 'Files is switched off in Settings, so there is nothing to list.'
            : 'The list of projects could not be read. Deja Vu1 is not answering.';
        if (!state.loaded) state.loaded = true;
      } else {
        state.error = '';
        state.list = data.projects;
        state.slicers = data.slicers || [];
        state.found = !!data.found;
        state.allowed = typeof data.slicers_allowed === 'boolean' ? data.slicers_allowed : null;
        state.last = data.last || null;
        state.pending = data.pending || 0;
        state.loaded = true;
        state.app = data.slicer_app || null;
        if (state.selected && !state.list.some(r => r.key === state.selected))
          state.selected = null;
      }
    } catch (_) {
      state.error = 'The list of projects could not be read. Deja Vu1 is not answering.';
      state.loaded = true;
    }

    state.loading = false;
    render();
    clearTimeout(state.timer);
    if (state.pending > 0 && state.retries++ < 12) state.timer = setTimeout(load, 1200);
    else state.retries = 0;
  }

  const visible = () => {
    const tab = $id('tab-files');
    return (
      !document.hidden &&
      tab &&
      !tab.hidden &&
      (!window.Sections || Sections.current('files') === 'projects')
    );
  };

  /* ---- Open ------------------------------------------------------------------------------------------------------------- */
  // A dialog interrupts only when something could not carry over (a warning from the converter, a problem, more colours than heads).
  const needsNote = r =>
    !!(r.problem || r.over_heads || (r.report && r.report.warnings && r.report.warnings.length));

  function reportDialog(row, result) {
    let dialog = $id('pj-report');
    if (!dialog) {
      dialog = document.createElement('dialog');
      dialog.id = 'pj-report';
      dialog.className = 'glass-dialog pj-dialog';
      dialog.setAttribute('aria-labelledby', 'pj-report-title');
      document.body.append(dialog);
    }

    const lines = result.problem ? [result.problem.error] : result.words;

    dialog.innerHTML = `<form method="dialog" class="pj-dialog-body">
      <h2 id="pj-report-title">${result.problem ? 'It came in as it is' : 'Set up for the U1'}</h2>
      <p class="pj-dialog-name">${escName(result.name)}</p>
      <ul>${lines.map(w => `<li>${esc(w)}</li>`).join('')}</ul>
      ${result.over_heads ? '<p>This project uses more colours than the U1 has heads. Check which colour goes on which head in the Slicer before you slice.</p>' : ''}
      ${result.report && result.report.unverified ? `<p class="field-hint">${esc(result.report.unverified)}</p>` : ''}
      ${result.earlier && result.earlier.length ? `<p class="field-hint">The earlier copy is kept in Files as ${esc(result.earlier[0])}.</p>` : ''}
      <div class="pj-dialog-actions"><button class="btn primary" value="ok">Got it</button></div></form>`;
    if (!dialog.open) dialog.showModal();
  }

  async function openRow(key) {
    const row = state.list.find(r => r.key === key || r.open_key === key);
    if (!row || state.busy) return;
    state.selected = row.key;
    if (kindOf(row) === 'gcode') {
      // already sliced: Files' own viewer, not the plate
      if (window.Sections) Sections.choose('files', 'library');
      if (window.Workshop && Workshop.openFile) Workshop.openFile(row.name);
      return;
    }

    state.busy = row.key;
    render();
    const r = await postJSON('/api/projects/open', {
      key: row.open_key || row.key,
      demo: !!window.demoOn
    }).catch(() => null);

    state.busy = '';
    if (!r || !r.ok) {
      const words =
        (r && r.body && r.body.error) || 'Deja Vu1 did not answer, so the project was not opened.';
      state.report[row.key] = { problem: { error: words }, words: [words] };
      toast(words, 'bad');
      render();
      return;
    }

    const result = r.body;

    state.report[row.key] = result;
    if (window.Workshop && Workshop.loadFiles) Workshop.loadFiles();
    load();
    if (isModel(row) && window.Slicer) {
      await Slicer.open(result.name);
      if (needsNote(result)) reportDialog(row, result);
      else
        toast(
          result.unchanged
            ? `Opened ${result.name}`
            : `Opened ${result.name}: ${(result.words && result.words[0]) || 'ready on the plate'}`,
          'ok'
        );
    } else {
      if (window.Sections) Sections.choose('files', 'library');
      if (window.Workshop && Workshop.openFile) Workshop.openFile(result.name);
    }
  }

  async function reveal(key, how, button) {
    button.disabled = true;
    const r = await postJSON('/api/projects/reveal', { key, how }).catch(() => null);
    button.disabled = false;
    toast(
      r && r.ok ? r.body.words : (r && r.body && r.body.error) || 'Deja Vu1 did not answer.',
      r && r.ok ? 'ok' : 'bad'
    );
  }

  async function allow(button, yes) {
    button.disabled = true;
    const r = await postJSON('/api/projects/settings', { slicers: yes }).catch(() => null);

    button.disabled = false;
    if (!r || !r.ok) {
      toast(
        (r && r.body && r.body.error) || 'Deja Vu1 did not answer, so nothing was changed.',
        'bad'
      );
      return;
    }

    state.allowed = !!r.body.slicers_allowed;
    await load();
  }

  /* ---- events ------------------------------------------------------------------------------------------------------------ */
  host.addEventListener('click', e => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.allow) {
      allow(t, t.dataset.allow === 'yes');
      return;
    }
    if (t.dataset.select) {
      state.selected = t.dataset.select;
      render();
      return;
    }

    if (t.dataset.open) {
      openRow(t.dataset.open);
      return;
    }
    if (t.dataset.reveal) {
      reveal(t.dataset.rkey, t.dataset.reveal, t);
      return;
    }
    if (t.dataset.source) {
      state.source = t.dataset.source;
      render();
      return;
    }

    if (t.dataset.view) {
      state.view = t.dataset.view;
      try {
        localStorage.setItem(VIEW, state.view);
      } catch (_) {
        /* private window */
      }

      render();
      return;
    }

    if (t.hasAttribute('data-add')) {
      const up = $id('file-upload');
      if (up) up.click();
    }
  });

  host.addEventListener('dblclick', e => {
    const b = e.target.closest('[data-select]');
    if (b) openRow(b.dataset.select);
  });
  $id('pj-q').addEventListener('input', e => {
    state.q = e.target.value;
    render();
  });
  $id('pj-sort').value = state.sort;
  $id('pj-sort').addEventListener('change', e => {
    state.sort = e.target.value;
    try {
      localStorage.setItem(SORT, state.sort);
    } catch (_) {
      /* private window */
    }

    render();
  });

  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'files') load();
  });
  window.addEventListener('dv-section', e => {
    if (e.detail && e.detail.tab === 'files' && e.detail.key === 'projects') load();
  });
  window.addEventListener('focus', () => {
    if (visible()) load();
  });
  document.addEventListener('visibilitychange', () => {
    if (visible()) load();
  });
  setInterval(() => {
    if (visible()) load();
  }, 8000);
  window.Projects = {
    load,
    openRow,
    get state() {
      return state;
    }
  };
  render();
  if (visible()) load();
})();
