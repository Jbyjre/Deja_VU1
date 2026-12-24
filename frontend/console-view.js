/* console-view.js: the G-code console.
 *
 * The log shows what the printer said, not only that a command ran: each line is one of
 *   command  a line typed here (the printer's G-code response log marks it `gcode`)
 *   action   something a button sent (pause, a temperature, a macro)
 *   info     Klipper's own notes, which begin with //
 *   response any other reply the printer gave
 *   error    a reply that begins !! (Klipper's marker for a failure)
 *   refused  a command Deja Vu1 or the printer turned down, with the reason in words (kept here; the server never ran it)
 * Each kind has its own colour and its own small tag, so colour is never the only signal. Filters (All, Commands, Answers, Problems),
 * Copy (the lines in view, as plain text) and Clear (this view only: the printer keeps its own log, and the page says so).
 *
 * Saved commands are kept in this browser (dejavu1.gcode.snippets, 30 at most): Save keeps what is typed, a press puts it back in
 * the box to edit and send. Suggestions come from the printer's own macros (with their descriptions), the common commands, the
 * commands already sent and the printer's own HELP list, matched on the first word as you type: the arrow keys pick, Tab or Enter
 * takes the pick, Escape closes; with the list closed the arrows walk through the history as before.
 *
 * The page's own functions call in: loadPrinterConsole -> render, sendGcode -> refused, gcodeSuggestions -> setSuggestions,
 * gcodeKeys -> key. classify() is pure so a browser check can ask it questions.
 */
(() => {
  const $ = id => document.getElementById(id);
  const FILTER_KEY = 'dejavu1.console.filter';
  const SNIPPET_KEY = 'dejavu1.gcode.snippets';
  const MAX_SNIPPETS = 30,
    MAX_LOCAL = 50,
    MAX_SUGGESTIONS = 8,
    POLL_MS = 4000;
  const FILTERS = {
    all: null,
    commands: ['command', 'action', 'refused'],
    answers: ['response', 'info', 'error'],
    problems: ['error', 'refused']
  };
  const TAG = {
    command: '>',
    action: '•',
    info: '//',
    response: '',
    error: '!!',
    refused: 'refused'
  };

  let filter = 'all',
    rows = [],
    local = [],
    clearedAt = 0,
    suggestions = [],
    shown = [],
    active = -1,
    open = false,
    sig = '';

  const read = (k, d) => {
    try {
      const v = JSON.parse(localStorage.getItem(k));
      return v == null ? d : v;
    } catch (_) {
      return d;
    }
  };

  const write = (k, v) => {
    try {
      localStorage.setItem(k, JSON.stringify(v));
    } catch (_) {
      /* a convenience only */
    }
  };

  /* One log entry from the server, as a row. */
  function classify(entry) {
    const text = String(entry && entry.detail != null ? entry.detail : '');
    const kind = String((entry && entry.kind) || '');
    if (kind === 'refused') return { type: 'refused', text };
    if (kind === 'gcode') return { type: 'command', text };
    if (kind === 'response') {
      if (/^!!/.test(text)) return { type: 'error', text: text.replace(/^!!\s*/, '') };
      if (/^\/\//.test(text)) return { type: 'info', text: text.replace(/^\/\/\s*/, '') };
      return { type: 'response', text };
    }

    if (kind === 'error') return { type: 'error', text };
    return { type: 'action', text: kind ? (text ? `${kind}: ${text}` : kind) : text };
  }

  const clock = t =>
    t
      ? new Date(t).toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
          hour12: false
        })
      : '';

  const toRow = entry => {
    const t = Date.parse(entry && entry.time) || 0;
    return { ...classify(entry), t };
  };

  /* ---- the log ---- */
  function render(entries) {
    const server = Array.isArray(entries) ? entries.slice().reverse().map(toRow) : []; // the server lists newest first
    rows = [...server, ...local].sort((a, b) => a.t - b.t);
    draw();
  }

  const visibleRows = () => {
    const types = FILTERS[filter];
    return rows.filter(r => r.t > clearedAt && (!types || types.includes(r.type)));
  };

  function draw() {
    const log = $('gcode-log');
    if (!log) return;
    const list = visibleRows();
    const html = list.length
      ? list
          .map(
            r =>
              `<div class="con-row is-${r.type}"><time>${esc(clock(r.t))}</time><span class="con-tag" aria-hidden="true">${esc(TAG[r.type])}</span><span class="con-text">${r.type === 'refused' ? '<b>Refused:</b> ' : ''}${esc(r.text)}</span></div>`
          )
          .join('')
      : `<span class="c-detail">${rows.some(r => r.t > clearedAt) ? 'Nothing of this kind in the log.' : clearedAt ? 'Cleared from this view. The printer keeps its own log.' : 'No commands sent yet.'}</span>`;
    const next = `${filter}|${html}`;
    if (next === sig) return;
    const atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 28 || !sig;

    sig = next;
    log.innerHTML = html;
    if (atEnd) log.scrollTop = log.scrollHeight;
    const copy = $('gcode-copy'),
      clear = $('gcode-clear');
    if (copy) copy.disabled = !list.length;
    if (clear) clear.disabled = !rows.some(r => r.t > clearedAt);
  }

  /* A command that was turned down: said in the log, in words. The server never ran it, so only this view knows. */
  function refused(command, words) {
    const row = {
      type: 'refused',
      text: `${command}${words ? ` (${words})` : ''}`,
      t: Date.now(),
      local: true
    };
    local.push(row);
    if (local.length > MAX_LOCAL) local.shift();
    rows = [...rows, row].sort((a, b) => a.t - b.t);
    draw();
  }

  function setFilter(name) {
    if (!(name in FILTERS)) return;
    filter = name;
    write(FILTER_KEY, name);
    document
      .querySelectorAll('[data-con-filter]')
      .forEach(b => b.setAttribute('aria-pressed', String(b.dataset.conFilter === name)));
    sig = '';
    draw();
  }

  async function copyView() {
    const list = visibleRows();
    if (!list.length) return;
    const text = list
      .map(
        r =>
          `${clock(r.t)}  ${r.type === 'command' ? '> ' : r.type === 'error' ? '!! ' : r.type === 'info' ? '// ' : r.type === 'refused' ? 'Refused: ' : ''}${r.text}`
      )
      .join('\n');
    let ok = false;

    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch (_) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try {
        ok = document.execCommand('copy');
      } catch (__) {
        ok = false;
      }

      ta.remove();
    }

    if (typeof toast === 'function')
      toast(
        ok ? `Copied ${list.length} lines` : 'The browser did not allow copying',
        ok ? 'ok' : 'warn'
      );
  }

  function clearView() {
    clearedAt = Date.now();
    local = [];
    sig = '';
    draw();
  }

  /* ---- saved commands ---- */
  const snippets = () => {
    const l = read(SNIPPET_KEY, []);
    return Array.isArray(l) ? l.filter(s => typeof s === 'string' && s).slice(0, MAX_SNIPPETS) : [];
  };

  function drawSnippets() {
    const host = $('gcode-snippets');
    if (!host) return;
    const list = snippets();
    host.hidden = !list.length;
    host.innerHTML = list
      .map(
        (s, i) =>
          `<span class="con-snip"><button type="button" class="pchip" data-snip="${i}" title="Put it in the box">${esc(s)}</button><button type="button" class="con-x" data-snip-remove="${i}" aria-label="Remove the saved command ${esc(s)}">×</button></span>`
      )
      .join('');
  }

  function saveSnippet() {
    const input = $('gcode-input');
    const command = (input.value || '').trim().slice(0, 200);
    if (!command) return;
    const list = snippets();

    if (list.includes(command)) {
      if (typeof toast === 'function') toast('That command is already saved', 'info');
      return;
    }
    if (list.length >= MAX_SNIPPETS) {
      if (typeof toast === 'function')
        toast(`At most ${MAX_SNIPPETS} saved commands. Remove one first.`, 'warn');
      return;
    }

    write(SNIPPET_KEY, [...list, command]);
    drawSnippets();
    if (typeof toast === 'function') toast('Saved. It stays in this browser.', 'ok');
  }

  /* ---- suggestions ---- */
  function setSuggestions(list) {
    suggestions = (list || []).filter(x => x && x[0]);
  }

  const matches = q => {
    const up = q.toUpperCase();
    const starts = suggestions.filter(([v]) => v.toUpperCase().startsWith(up));
    const inside = suggestions.filter(
      ([v]) => !v.toUpperCase().startsWith(up) && v.toUpperCase().includes(up)
    );
    return [...starts, ...inside].filter(([v]) => v.toUpperCase() !== up).slice(0, MAX_SUGGESTIONS);
  };

  function close() {
    open = false;
    active = -1;
    const box = $('gcode-suggest'),
      input = $('gcode-input');
    if (box) box.hidden = true;
    if (input) {
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
    }
  }

  function update() {
    const input = $('gcode-input'),
      box = $('gcode-suggest');
    if (!input || !box) return;
    const q = input.value.trim();

    if (!q || /\s/.test(q) || input.disabled) {
      close();
      return;
    }
    shown = matches(q);
    if (!shown.length) {
      close();
      return;
    }
    active = -1;
    open = true;
    box.innerHTML = shown
      .map(
        ([v, label], i) =>
          `<li role="option" id="gcode-opt-${i}" data-i="${i}" aria-selected="false"><b>${esc(v)}</b><span>${esc(label || '')}</span></li>`
      )
      .join('');
    box.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  }

  function move(by) {
    if (!shown.length) return;
    active = (active + by + shown.length + 1) % (shown.length + 1); // one step past the ends is "none"
    if (active === shown.length) active = -1;
    document
      .querySelectorAll('#gcode-suggest li')
      .forEach((li, i) => li.setAttribute('aria-selected', String(i === active)));
    const input = $('gcode-input');
    if (active >= 0) input.setAttribute('aria-activedescendant', `gcode-opt-${active}`);
    else input.removeAttribute('aria-activedescendant');
  }

  function pick(i) {
    const input = $('gcode-input');
    if (!shown[i] || !input) return;
    input.value = `${shown[i][0]} `;
    close();
    input.focus();
  }

  /* The input's key handler asks first. True means it was used here. */
  function key(e) {
    if (!open) return false;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      move(e.key === 'ArrowDown' ? 1 : -1);
      return true;
    }

    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      close();
      return true;
    }

    if (e.key === 'Tab' && shown.length) {
      e.preventDefault();
      pick(active >= 0 ? active : 0);
      return true;
    }

    if (e.key === 'Enter' && active >= 0) {
      e.preventDefault();
      pick(active);
      return true;
    }

    return false;
  }

  /* ---- keep it current while it is on screen ---- */
  function onScreen() {
    const card = $('pp-console');
    if (!card || document.visibilityState !== 'visible') return false;
    const r = card.getBoundingClientRect();
    return (
      r.width > 0 &&
      r.height > 0 &&
      r.right > 0 &&
      r.left < innerWidth &&
      r.bottom > 0 &&
      r.top < innerHeight
    );
  }

  function start() {
    const input = $('gcode-input');
    if (!input) return;
    filter = read(FILTER_KEY, 'all');
    if (!(filter in FILTERS)) filter = 'all';
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-controls', 'gcode-suggest');
    input.setAttribute('aria-expanded', 'false');
    input.setAttribute('autocomplete', 'off');
    input.setAttribute('autocapitalize', 'off');
    input.setAttribute('spellcheck', 'false');
    input.addEventListener('input', () => {
      update();
      const save = $('gcode-save');
      if (save) save.disabled = !input.value.trim();
    });

    // The delay lets a press on a suggestion land first; if the box has the keyboard again by then (clicked away and straight back),
    // the list belongs to what is being typed now and stays.
    input.addEventListener('blur', () =>
      setTimeout(() => {
        if (document.activeElement !== input) close();
      }, 150)
    );
    input.addEventListener('focus', update);
    $('gcode-suggest').addEventListener('mousedown', e => {
      const li = e.target.closest('li[data-i]');
      if (li) {
        e.preventDefault();
        pick(parseInt(li.dataset.i, 10));
      }
    });

    document
      .querySelectorAll('[data-con-filter]')
      .forEach(b => b.addEventListener('click', () => setFilter(b.dataset.conFilter)));
    $('gcode-copy').addEventListener('click', copyView);
    $('gcode-clear').addEventListener('click', clearView);
    $('gcode-save').addEventListener('click', saveSnippet);
    $('gcode-snippets').addEventListener('click', e => {
      const use = e.target.closest('[data-snip]'),
        gone = e.target.closest('[data-snip-remove]');
      if (use) {
        input.value = snippets()[parseInt(use.dataset.snip, 10)] || '';
        input.focus();
        const save = $('gcode-save');
        if (save) save.disabled = !input.value.trim();
        close();
      }

      if (gone) {
        const list = snippets();
        list.splice(parseInt(gone.dataset.snipRemove, 10), 1);
        write(SNIPPET_KEY, list);
        drawSnippets();
      }
    });

    setFilter(filter);
    drawSnippets();
    setInterval(() => {
      if (
        onScreen() &&
        typeof loadPrinterConsole === 'function' &&
        !(typeof tourOn === 'function' && tourOn())
      )
        loadPrinterConsole();
    }, POLL_MS);
  }

  window.ConsoleView = {
    render,
    refused,
    setSuggestions,
    key,
    classify,
    close,
    filters: Object.keys(FILTERS)
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
