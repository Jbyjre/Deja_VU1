/* file-folders.js: folders in the file library.
 *
 * A folder is a label on a file. The files stay where they are on the shelf, so no name that the print queue, the print
 * record or a saved project remembers ever changes (backend/file_library.py keeps the labels and the empty folders).
 * This script draws the folder bar above the library grid (All files, each folder with its count, No folder, New
 * folder, and Rename and Delete folder for the folder that is open), filters the grid, and draws the Folder list in
 * the open file's panel. Moving a file asks the server, then reads the library again, so what is on screen is what
 * the server keeps. Every sentence is whole, so a translation can order it its own way.
 */
'use strict';
window.FileFolders = (() => {
  // view: null shows every file, '' the files in no folder, a name the files in that folder. edit: null, 'new', 'rename' or 'delete'.
  const state = {
    view: null,
    edit: null,
    draft: '',
    folders: [],
    list: [],
    wired: false,
    focus: null,
    redraw: () => {},
    load: async () => null
  };

  const bar = () => document.getElementById('file-folders');
  const countIn = name =>
    state.list.filter(f => (name === '' ? !f.folder : f.folder === name)).length;

  const tidy = text =>
    String(text == null ? '' : text)
      .replace(/\s+/g, ' ')
      .trim();

  const reload = () => state.load();
  const lost = r =>
    (r && r.body && r.body.error) || 'Deja Vu1 did not answer, so nothing was changed.';

  function inView(file) {
    if (state.view === null) return true;
    return state.view === '' ? !file.folder : file.folder === state.view;
  }

  function filter(list) {
    return list.filter(inView);
  }

  /* The words for a grid with nothing to show, or '' when the folder bar has nothing to add. */
  function emptyWords(query) {
    if (state.view === null) return '';
    if (query)
      return state.view === ''
        ? `No file outside a folder matches "${query}". Try part of its name, a material such as PETG, or a designer.`
        : `No file in this folder matches "${query}". Try part of its name, a material such as PETG, or a designer.`;
    return state.view === ''
      ? 'Every file is in a folder.'
      : 'This folder is empty. Open a file and choose this folder in its Folder list to put it here.';
  }

  function formHtml() {
    const n = countIn(state.view);
    if (state.edit === 'delete') {
      const sentence =
        n === 0
          ? `Delete the empty folder "${state.view}"?`
          : n === 1
            ? `Delete the folder "${state.view}"? Its file stays in the library.`
            : `Delete the folder "${state.view}"? Its ${n} files stay in the library.`;
      return `<div class="fo-form" role="group" aria-label="Delete this folder"><span class="fo-ask">${esc(sentence)}</span>
        <button type="button" class="btn small danger" data-fo-delete-yes>Delete folder</button>
        <button type="button" class="btn small" data-fo-cancel>Keep it</button>
        <span class="field-hint" id="fo-msg" role="status" aria-live="polite"></span></div>`;
    }

    if (!state.edit) return '';
    const renaming = state.edit === 'rename';

    return `<form class="fo-form" data-fo-form="${state.edit}">
        <label class="sr-only" for="fo-name">${renaming ? 'New name for the folder' : 'Name for the new folder'}</label>
        <input type="text" id="fo-name" maxlength="40" autocomplete="off" placeholder="Folder name" value="${esc(state.draft)}">
        <button type="submit" class="btn small primary">${renaming ? 'Rename folder' : 'Create folder'}</button>
        <button type="button" class="btn small" data-fo-cancel>Cancel</button>
        <span class="field-hint" id="fo-msg" role="status" aria-live="polite"></span></form>`;
  }

  /* Draws the bar. `list` is every file in the library and `folders` every folder, empty ones included. */
  function renderBar(list, folders) {
    const host = bar();
    if (!host) return;
    state.list = list;
    state.folders = folders;
    if (state.view && !folders.includes(state.view)) {
      state.view = null;
      state.edit = null;
    } // gone since: show everything
    if (state.view === '' && !folders.length) state.view = null;
    const typing = host.querySelector('#fo-name');
    if (typing) state.draft = typing.value;
    const refocus = typing && document.activeElement === typing;

    host.hidden = !(list.length || folders.length);
    if (host.hidden) return;
    const chip = (attr, label, count, on) =>
      `<button type="button" class="chip-btn fo-chip" ${attr} aria-pressed="${on}">${label} <span class="fo-n">${count}</span></button>`;
    const unfiled = countIn('');
    let html = chip('data-fo-all', 'All files', list.length, state.view === null);

    html += folders
      .map(name =>
        chip(`data-fo-name="${esc(name)}"`, esc(name), countIn(name), state.view === name)
      )
      .join('');
    if (folders.length && (unfiled || state.view === ''))
      html += chip('data-fo-none', 'No folder', unfiled, state.view === '');
    html += '<button type="button" class="btn small" data-fo-new>New folder</button>';
    if (state.view)
      html +=
        '<button type="button" class="btn small" data-fo-rename>Rename</button><button type="button" class="btn small" data-fo-delete>Delete folder</button>';
    host.innerHTML = html + formHtml();
    wire(host);
    if (state.focus) {
      const target = host.querySelector(state.focus);
      state.focus = null;
      if (target) target.focus();
    } else if (refocus) {
      const field = host.querySelector('#fo-name');
      if (field) {
        field.focus();
        field.setSelectionRange(field.value.length, field.value.length);
      }
    }
  }

  const again = () => state.redraw();

  async function submit(form) {
    const field = form.querySelector('input'),
      msg = form.querySelector('#fo-msg'),
      go = form.querySelector('[type=submit]');
    const name = tidy(field.value);

    msg.textContent = '';
    go.disabled = true;
    const renaming = form.dataset.foForm === 'rename';
    const r = await postJSON(
      renaming ? '/api/files/folder/rename' : '/api/files/folder/create',
      renaming ? { name: state.view, to: name } : { name }
    );

    go.disabled = false;
    if (!r.ok) {
      msg.textContent = lost(r);
      field.focus();
      return;
    }

    const kept = (r.body.folders || []).find(x => x.toLowerCase() === name.toLowerCase()) || name;

    state.view = kept;
    state.edit = null;
    state.draft = '';
    state.focus = `[data-fo-name="${CSS.escape(kept)}"]`;
    await reload();
  }

  async function removeView(button) {
    const msg = bar().querySelector('#fo-msg');
    button.disabled = true;
    const r = await postJSON('/api/files/folder/delete', { name: state.view });

    button.disabled = false;
    if (!r.ok) {
      if (msg) msg.textContent = lost(r);
      return;
    }
    state.view = null;
    state.edit = null;
    state.focus = '[data-fo-all]';
    await reload();
  }

  function wire(host) {
    if (state.wired) return;
    state.wired = true;
    host.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b || !host.contains(b)) return;
      if (
        b.hasAttribute('data-fo-all') ||
        b.hasAttribute('data-fo-none') ||
        b.dataset.foName !== undefined
      ) {
        state.view = b.hasAttribute('data-fo-all')
          ? null
          : b.hasAttribute('data-fo-none')
            ? ''
            : b.dataset.foName;
        state.edit = null;
        again();
      } else if (b.hasAttribute('data-fo-new')) {
        state.edit = 'new';
        state.draft = '';
        state.focus = '#fo-name';
        again();
      } else if (b.hasAttribute('data-fo-rename')) {
        state.edit = 'rename';
        state.draft = state.view;
        state.focus = '#fo-name';
        again();
      } else if (b.hasAttribute('data-fo-delete')) {
        state.edit = 'delete';
        state.focus = '[data-fo-delete-yes]';
        again();
      } else if (b.hasAttribute('data-fo-delete-yes')) {
        removeView(b);
      } else if (b.hasAttribute('data-fo-cancel')) {
        state.focus =
          state.edit === 'new'
            ? '[data-fo-new]'
            : state.edit === 'rename'
              ? '[data-fo-rename]'
              : '[data-fo-delete]';
        state.edit = null;
        again();
      }
    });

    host.addEventListener('submit', e => {
      e.preventDefault();
      submit(e.target);
    });
    host.addEventListener('keydown', e => {
      if (e.key === 'Escape' && state.edit) {
        e.preventDefault();
        host.querySelector('[data-fo-cancel]').click();
      }
    });
  }

  /* The Folder list in an open file's panel: choose a folder, or make one on the spot. */
  function renderDetail(entry, folders) {
    const host = document.getElementById('fd-folder');
    if (!host) return;
    if (!entry || entry.local) {
      host.hidden = true;
      host.innerHTML = '';
      return;
    }

    host.hidden = false;

    const pick = () => {
      host.innerHTML = `<label for="fd-folder-pick">Folder</label>
        <select id="fd-folder-pick"><option value="">No folder</option>${folders.map(f => `<option value="${esc(f)}"${entry.folder === f ? ' selected' : ''}>${esc(f)}</option>`).join('')}<option data-new value="">New folder…</option></select>
        <span class="field-hint" id="fd-folder-msg" role="status" aria-live="polite"></span>`;
    };

    const naming = () => {
      host.innerHTML = `<form class="fo-form" data-fd-new><label for="fd-folder-new">Name for the new folder</label>
        <input type="text" id="fd-folder-new" maxlength="40" autocomplete="off" placeholder="Folder name">
        <button type="submit" class="btn small primary">Create and put this file in it</button>
        <button type="button" class="btn small" data-fd-cancel>Cancel</button>
        <span class="field-hint" id="fd-folder-msg" role="status" aria-live="polite"></span></form>`;
      host.querySelector('input').focus();
    };

    const move = async folder => {
      const msg = host.querySelector('#fd-folder-msg');
      if (msg) msg.textContent = '';
      const r = await postJSON('/api/files/folder/move', { names: [entry.name], folder });

      if (!r.ok) {
        if (msg) msg.textContent = lost(r);
        return false;
      }
      const fresh = ((await reload()) || []).find(f => f.name === entry.name);

      if (fresh && fresh.folder) entry.folder = fresh.folder;
      else delete entry.folder;
      renderDetail(entry, state.folders);
      const list = host.querySelector('#fd-folder-pick');
      if (list) list.focus();

      return true;
    };

    pick();

    host.onchange = e => {
      if (e.target.id !== 'fd-folder-pick') return;
      if (e.target.selectedOptions[0].hasAttribute('data-new')) naming();
      else move(e.target.value);
    };

    host.onsubmit = async e => {
      e.preventDefault();
      const field = host.querySelector('#fd-folder-new'),
        go = e.target.querySelector('[type=submit]');
      go.disabled = true;
      const ok = await move(tidy(field.value));
      if (!ok) go.disabled = false;
    };

    host.onclick = e => {
      if (e.target.closest('[data-fd-cancel]')) {
        pick();
        host.querySelector('#fd-folder-pick').focus();
      }
    };

    host.onkeydown = e => {
      if (e.key === 'Escape' && host.querySelector('[data-fd-cancel]')) {
        e.preventDefault();
        host.querySelector('[data-fd-cancel]').click();
      }
    };
  }

  function hide() {
    const host = bar();
    if (host) {
      host.hidden = true;
      host.innerHTML = '';
    }
    state.view = null;
    state.edit = null;
  }

  /* The Files screen hands over how to draw the grid again and how to read the library again. */
  function bind(redraw, load) {
    state.redraw = redraw;
    state.load = load;
  }

  return { bind, filter, renderBar, renderDetail, emptyWords, hide, view: () => state.view };
})();
