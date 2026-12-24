/* printer-files.js: the On the printer part of Files (#printer-files-card).
 *
 * The G-code files the selected printer holds in its own storage, as a list or a grid of the pictures slicers put in them
 * (GET /api/printer/files, GET /api/printer/files/thumb). Choose several to download, delete, or one to rename. The file the printer is
 * running or has paused is marked and cannot be chosen: the server refuses it too, and so does the printer. Print copies the file into
 * your Files, where Confirm Print checks it, then opens Confirm Print (POST /api/printer/files/fetch never replaces a file you added
 * yourself: a different file with the same name makes the copy `<name>-printer.gcode`).
 *
 * A practice printer keeps no files, so this part says so in words and shows nothing made up. The list refreshes by itself while the part is
 * on screen. Every text that reaches innerHTML goes through esc().
 */
'use strict';
(() => {
  const host = document.getElementById('printer-files-card');
  if (!host) return;
  const $id = id => document.getElementById(id);
  const VIEW = 'dejavu1.printerfiles.view';
  const SORT = 'dejavu1.printerfiles.sort';
  const LIMIT = 500;
  const POLL_MS = 10000;
  const state = {
    files: [],
    printing: null,
    loaded: false,
    kind: '',
    error: '',
    q: '',
    sort: 'new',
    view: 'list',
    picked: new Set(),
    loading: false,
    copying: '',
    busy: false
  };
  const seen = { printer: null, busy: null }; // what the live reading said last

  try {
    state.view = localStorage.getItem(VIEW) === 'grid' ? 'grid' : 'list';
  } catch (_) {
    /* private window */
  }

  try {
    state.sort = ['new', 'name', 'big'].includes(localStorage.getItem(SORT))
      ? localStorage.getItem(SORT)
      : 'new';
  } catch (_) {
    /* private window */
  }

  const enc = encodeURIComponent;

  const size = bytes =>
    bytes >= 1073741824
      ? `${(bytes / 1073741824).toFixed(1)} GB`
      : bytes >= 1048576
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

  const lastPart = path => String(path).split('/').pop();
  const byPath = path => state.files.find(f => f.path === path);
  const thumbUrl = f => api(`/api/printer/files/thumb?path=${enc(f.path)}&v=${f.modified}`);

  /* ---- what is shown ------------------------------------------------------------------------------------------------------ */
  function shown() {
    const q = state.q.trim().toLowerCase();
    const list = state.files.filter(f => !q || f.path.toLowerCase().includes(q));
    const by = {
      new: (a, b) => b.modified - a.modified,
      name: (a, b) =>
        a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }),
      big: (a, b) => b.size - a.size
    }[state.sort];
    return list.slice().sort(by);
  }

  function summary() {
    if (state.error && !state.files.length) return state.error;
    if (!state.loaded) return "Reading the printer's files…";
    if (state.kind === 'practice') return 'A practice printer keeps no files of its own.';
    if (state.kind === 'none') return 'No printer is connected.';
    if (state.kind === 'off') return 'Printer control is switched off in Settings.';
    const n = state.files.length;
    if (!n) return state.error || 'The printer holds no G-code files.';
    const total = size(state.files.reduce((sum, f) => sum + f.size, 0));
    const here = shown().length;
    if (here !== n) return `Showing ${here} of ${n} on the printer · ${total}`;

    return state.error
      ? state.error
      : n === 1
        ? `1 file on the printer · ${total}`
        : `${n} files on the printer · ${total}`;
  }

  function emptyHtml() {
    if (state.error && !state.files.length)
      return `<li class="prf-empty log-empty">${esc(state.error)}</li>`;
    if (!state.loaded) return '<li class="prf-empty log-empty">Reading…</li>';
    if (state.kind === 'practice') {
      return `<li class="prf-empty"><b>Nothing to list</b><span>A practice printer prints from your Library and holds no files. Connect your own printer to see what it holds.</span></li>`;
    }
    if (state.kind === 'none')
      return '<li class="prf-empty"><b>No printer connected</b><span>Add your printer and its files show up here.</span></li>';
    if (state.kind === 'off')
      return '<li class="prf-empty"><b>Switched off</b><span>Turn on Printer control in Settings to list the printer\'s files.</span></li>';
    if (!state.files.length) {
      return `<li class="prf-empty"><b>No files on the printer</b><span>Files you send from a slicer, or put on its USB stick, show up here.</span></li>`;
    }

    return '<li class="prf-empty log-empty">No file matches. Try part of its name or its folder.</li>';
  }

  function rowHtml(f) {
    const picked = state.picked.has(f.path);
    const meta = [f.folder, size(f.size), when(f.modified)].filter(Boolean).join(' · ');
    const label = f.printing
      ? `${f.name} is printing now, so it can't be changed`
      : `Choose ${f.name}`;
    const copying = state.copying === f.path;
    const hold = state.busy ? ' title="Printing waits until this print ends"' : '';

    return `<li class="prf-item${picked ? ' is-picked' : ''}${f.printing ? ' is-printing' : ''}" data-path="${esc(f.path)}">
      <input type="checkbox" class="prf-check" data-pick="${esc(f.path)}" aria-label="${esc(label)}"${picked ? ' checked' : ''}${f.printing ? ' disabled' : ''}>
      <span class="prf-thumb" aria-hidden="true"><b>G-code</b><img loading="lazy" alt="" src="${esc(thumbUrl(f))}" data-hide-on-error></span>
      <span class="prf-text"><span class="prf-name">${escName(f.name)}</span><span class="prf-meta">${esc(meta)}</span>
        ${f.printing ? '<span class="prf-tag"><i aria-hidden="true"></i>Printing now</span>' : ''}</span>
      <button type="button" class="btn small primary prf-print" data-print="${esc(f.path)}"${state.busy || state.copying ? ' disabled' : ''}${hold}>${copying ? 'Copying…' : 'Print…'}</button>
    </li>`;
  }

  function barHtml() {
    const n = state.picked.size;
    if (!n) return '';
    return `<span class="prf-count" role="status">${n} chosen</span>
      ${n === 1 ? '<button type="button" class="btn small" data-act="rename">Rename…</button>' : ''}
      <button type="button" class="btn small" data-act="download">${n === 1 ? 'Download' : `Download ${n}`}</button>
      <button type="button" class="btn small danger" data-act="delete">Delete…</button>
      <button type="button" class="btn small" data-act="clear">Clear</button>`;
  }

  function render() {
    const list = $id('prf-list');
    if (!list) return;
    const rows = shown();

    $id('prf-sub').textContent = summary();
    host.dataset.prfView = state.view;
    for (const b of host.querySelectorAll('[data-prf-view]'))
      b.setAttribute('aria-pressed', String(b.dataset.prfView === state.view));
    $id('prf-tools').hidden = state.files.length < 2;
    const pickable = rows.filter(f => !f.printing);
    const all = $id('prf-all');

    all.checked = pickable.length > 0 && pickable.every(f => state.picked.has(f.path));
    all.indeterminate = !all.checked && pickable.some(f => state.picked.has(f.path));
    const bar = $id('prf-bar');

    paint(bar, barHtml());
    bar.hidden = !state.picked.size;
    paint(list, rows.length ? rows.map(rowHtml).join('') : emptyHtml());
    $id('prf-foot').hidden =
      state.kind === 'practice' || state.kind === 'none' || state.kind === 'off';
  }

  /* ---- loading ------------------------------------------------------------------------------------------------------------- */
  async function load() {
    if (state.loading) return;
    state.loading = true;
    let body = null;

    try {
      body = await getJSON(api(`/api/printer/files?limit=${LIMIT}`));
    } catch (_) {
      body = null;
    }

    state.loading = false;
    if (!body) {
      state.error = "Deja Vu1 is not answering, so the printer's files could not be read.";
    } else if (body.module_disabled) {
      state.kind = 'off';
      state.error = '';
      state.files = [];
      state.printing = null;
    } else if (body.connected === false && !body.demo) {
      state.kind = 'none';
      state.error = '';
      state.files = [];
      state.printing = null;
    } else if (body.error) {
      state.error = body.error; // the printer's own words; the list drawn before stays
    } else if (body.demo) {
      state.kind = 'practice';
      state.error = '';
      state.files = [];
      state.printing = null;
    } else {
      state.kind = 'real';
      state.error = '';
      state.files = Array.isArray(body.files) ? body.files : [];
      state.printing = body.printing || null;
      state.busy = seen.busy === null ? !!state.printing : seen.busy;
    }

    state.loaded = true;
    for (const path of [...state.picked])
      if (!byPath(path) || byPath(path).printing) state.picked.delete(path);
    render();
  }

  const visible = () => {
    const tab = $id('tab-files');
    return (
      !document.hidden &&
      tab &&
      !tab.hidden &&
      (!window.Sections || Sections.current('files') === 'onprinter')
    );
  };

  /* ---- the small dialogs: rename and delete ------------------------------------------------------------------------------------ */
  function dialog() {
    let el = $id('prf-dialog');
    if (!el) {
      el = document.createElement('dialog');
      el.id = 'prf-dialog';
      el.className = 'glass-dialog prf-dialog';
      el.setAttribute('aria-labelledby', 'prf-dialog-title');
      document.body.append(el);
      el.addEventListener('click', e => {
        const t = e.target.closest('[data-dlg]');
        if (!t) return;
        if (t.dataset.dlg === 'cancel') {
          el.close();
          return;
        }
        if (t.dataset.dlg === 'delete') {
          el.close();
          doDelete(JSON.parse(el.dataset.paths || '[]'));
        }
      });

      el.addEventListener('submit', e => {
        e.preventDefault();
        if (el.dataset.mode === 'rename') doRename(el.dataset.path, $id('prf-newname').value, el);
      });
    }

    return el;
  }

  function askRename(path) {
    const f = byPath(path);
    if (!f || f.printing) return;
    const el = dialog();

    el.dataset.mode = 'rename';
    el.dataset.path = path;
    el.innerHTML = `<form class="prf-dialog-body" novalidate>
      <h2 id="prf-dialog-title">Rename this file</h2>
      <p class="prf-dialog-name">${escName(f.path)}</p>
      <label for="prf-newname">New name</label>
      <input id="prf-newname" type="text" value="${esc(f.name)}" autocomplete="off" spellcheck="false" maxlength="120">
      <p class="prf-error" id="prf-dialog-error" role="alert" hidden></p>
      <div class="prf-dialog-actions"><button type="button" class="btn" data-dlg="cancel">Cancel</button>
        <button type="submit" class="btn primary" id="prf-rename-go">Rename</button></div></form>`;
    el.showModal();
    const input = $id('prf-newname');

    input.focus();
    input.setSelectionRange(
      0,
      f.name.lastIndexOf('.') > 0 ? f.name.lastIndexOf('.') : f.name.length
    );
  }

  function askDelete(paths) {
    const files = paths.map(byPath).filter(f => f && !f.printing);
    if (!files.length) return;
    const el = dialog();

    el.dataset.mode = 'delete';
    el.dataset.paths = JSON.stringify(files.map(f => f.path));
    const names = files
      .slice(0, 6)
      .map(f => `<li>${escName(f.path)}</li>`)
      .join('');
    const rest = files.length - 6;
    const title =
      files.length === 1
        ? 'Delete this file from the printer?'
        : `Delete ${files.length} files from the printer?`;
    const go = files.length === 1 ? 'Delete this file' : `Delete ${files.length} files`;

    el.innerHTML = `<div class="prf-dialog-body">
      <h2 id="prf-dialog-title">${esc(title)}</h2>
      <ul class="prf-dlg-list">${names}${rest > 0 ? `<li class="prf-more">and ${rest} more</li>` : ''}</ul>
      <p>The printer has no bin, so Deja Vu1 can't bring them back. Copies in your Files stay.</p>
      <div class="prf-dialog-actions"><button type="button" class="btn" data-dlg="cancel" autofocus>Keep them</button>
        <button type="button" class="btn danger" data-dlg="delete">${esc(go)}</button></div></div>`;
    el.showModal();
  }

  /* ---- what the buttons do ------------------------------------------------------------------------------------------------------ */
  async function doRename(path, name, el) {
    const go = $id('prf-rename-go');

    const fail = words => {
      const p = $id('prf-dialog-error');
      p.textContent = words;
      p.hidden = false;
      go.disabled = false;
      go.textContent = 'Rename';
    };

    go.disabled = true;
    go.textContent = 'Renaming…';
    const r = await postJSON(api('/api/printer/files/rename'), { path, name }).catch(() => null);

    if (!r || !r.ok) {
      fail((r && r.body && r.body.error) || 'Deja Vu1 did not answer, so nothing was renamed.');
      return;
    }
    el.close();
    state.picked.delete(path);
    toast(`Renamed to ${lastPart(r.body.path)}`, 'ok');
    await load();
  }

  async function doDelete(paths) {
    const r = await postJSON(api('/api/printer/files/delete'), { paths }).catch(() => null);
    if (!r || !r.ok) {
      toast(
        (r && r.body && r.body.error) || 'Deja Vu1 did not answer, so nothing was deleted.',
        'bad',
        7000
      );
      return;
    }

    const gone = r.body.deleted || [];
    const stayed = r.body.refused || [];

    for (const p of gone) state.picked.delete(p);
    if (gone.length && !stayed.length)
      toast(
        gone.length === 1 ? `Deleted ${lastPart(gone[0])}` : `Deleted ${gone.length} files`,
        'ok'
      );
    else if (stayed.length) {
      const first = `${lastPart(stayed[0].path)}: ${stayed[0].reason}`;
      toast(
        gone.length
          ? `Deleted ${gone.length} of ${paths.length}. ${first}`
          : `Nothing was deleted. ${first}`,
        'warn',
        9000
      );
    }

    await load();
    const search = $id('prf-q');
    if (search && !$id('prf-tools').hidden) search.focus();
  }

  function download(paths) {
    paths.forEach((path, i) =>
      setTimeout(() => {
        const a = document.createElement('a');
        a.href = api(`/api/printer/files/download?path=${enc(path)}`);
        a.download = lastPart(path);
        a.rel = 'noopener';
        document.body.append(a);
        a.click();
        a.remove();
      }, i * 700)
    );
    toast(
      paths.length === 1
        ? `Downloading ${lastPart(paths[0])}`
        : `Downloading ${paths.length} files. Your browser may ask to allow several downloads.`,
      'ok'
    );
  }

  async function printFile(path) {
    if (state.copying || state.busy) return;
    state.copying = path;
    render();
    const r = await postJSON(api('/api/printer/files/fetch'), { path }).catch(() => null);

    state.copying = '';
    render();
    if (!r || !r.ok) {
      toast(
        `Couldn't copy ${lastPart(path)} from the printer: ${(r && r.body && r.body.error) || 'Deja Vu1 did not answer'}`,
        'bad',
        7000
      );
      return;
    }

    if (window.Workshop && Workshop.loadFiles) Workshop.loadFiles();
    const copy = r.body.name;

    if (copy !== lastPart(path)) {
      toast(
        `Your files already hold a different ${lastPart(path)}, so the printer's copy is saved as ${copy}.`,
        'ok',
        8000
      );
    }

    const back = host.querySelector(`[data-print="${CSS.escape(path)}"]`) || $id('prf-list');
    if (window.Workshop && Workshop.openConfirm) Workshop.openConfirm(copy, back);
  }

  /* ---- events ------------------------------------------------------------------------------------------------------------------- */
  host.addEventListener('change', e => {
    const box = e.target.closest('[data-pick]');
    if (box) {
      if (box.checked) state.picked.add(box.dataset.pick);
      else state.picked.delete(box.dataset.pick);
      render();
      return;
    }

    if (e.target.id === 'prf-all') {
      const rows = shown().filter(f => !f.printing);
      if (e.target.checked) rows.forEach(f => state.picked.add(f.path));
      else rows.forEach(f => state.picked.delete(f.path));
      render();
    }
  });

  host.addEventListener('click', e => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.print) {
      printFile(t.dataset.print);
      return;
    }
    if (t.dataset.prfView) {
      state.view = t.dataset.prfView;
      try {
        localStorage.setItem(VIEW, state.view);
      } catch (_) {
        /* private window */
      }

      render();
      return;
    }

    const picked = [...state.picked];

    if (t.dataset.act === 'rename' && picked.length === 1) askRename(picked[0]);
    else if (t.dataset.act === 'delete') askDelete(picked);
    else if (t.dataset.act === 'download') download(picked);
    else if (t.dataset.act === 'clear') {
      state.picked.clear();
      render();
    }
  });

  host.addEventListener('keydown', e => {
    if (
      e.key !== 'Delete' ||
      !state.picked.size ||
      e.target.closest('input[type=search], select, input[type=text]')
    )
      return;

    e.preventDefault();
    askDelete([...state.picked]);
  });

  $id('prf-q').addEventListener('input', e => {
    state.q = e.target.value;
    render();
  });
  $id('prf-sort').value = state.sort;
  $id('prf-sort').addEventListener('change', e => {
    state.sort = e.target.value;
    try {
      localStorage.setItem(SORT, state.sort);
    } catch (_) {
      /* private window */
    }

    render();
  });

  // A print starting or ending changes what may be touched, and another printer has other files: read the list again at once.
  window.addEventListener('dv-state', e => {
    const s = e.detail;
    if (!s) return;
    const now = s.state === 'printing' || s.state === 'paused';
    const moved = seen.printer !== null && s.printer_id !== seen.printer;
    const changed = seen.busy !== null && now !== seen.busy;

    seen.printer = s.printer_id;
    seen.busy = now;
    state.busy = now;
    if (moved) {
      state.picked.clear();
      state.files = [];
      state.loaded = false;
      state.printing = null;
      render();
    }

    if ((moved || changed) && visible()) load();
  });

  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'files' && visible()) load();
  });
  window.addEventListener('dv-section', e => {
    if (e.detail && e.detail.tab === 'files' && e.detail.key === 'onprinter') load();
  });
  window.addEventListener('focus', () => {
    if (visible()) load();
  });
  document.addEventListener('visibilitychange', () => {
    if (visible()) load();
  });
  setInterval(() => {
    const open = $id('prf-dialog');
    if (visible() && !(open && open.open)) load();
  }, POLL_MS);
  window.PrinterFiles = {
    load,
    get state() {
      return state;
    }
  };
  render();
  if (visible()) load();
})();
