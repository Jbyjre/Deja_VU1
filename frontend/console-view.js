// The G-code console. Each line in the log is one of these, with a colour and
// a small tag:
//
//     command  a line typed here (the printer's G-code response log marks it `gcode`)
//     action   something a button sent (pause, a temperature, a macro)
//     info     Klipper's own notes, which begin with //
//     response any other reply
//     error    a reply that begins with !!, Klipper's marker for a failure
//     refused  a command Deja Vu1 or the printer turned down, with the reason
//
// Filters, Copy (the lines in view) and Clear work on this view; the printer
// keeps its own log. Saved commands stay in this browser
// (dejavu1.gcode.snippets, 30 at most), and a press puts one back in the box.
//
// Suggestions come from the printer's macros, the common commands, the
// commands already sent and the printer's HELP list, matched on the first
// word: the arrow keys pick, Tab or Enter takes the pick, Escape closes. With
// the list closed the arrows walk through the history.
//
// The page calls in with loadPrinterConsole -> render, sendGcode -> refused,
// gcodeSuggestions -> setSuggestions and gcodeKeys -> key.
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

  // the log
  function render(entries) {
    // the server lists newest first
    const server = Array.isArray(entries) ? entries.slice().reverse().map(toRow) : [];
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

  // A command that was turned down. The server didn't run it, so only this
  // view knows.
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
        !ok
          ? 'The browser did not allow copying'
          : list.length === 1
            ? 'Copied 1 line'
            : `Copied ${list.length} lines`,
        ok ? 'ok' : 'warn'
      );
  }

  function clearView() {
    clearedAt = Date.now();
    local = [];
    sig = '';
    draw();
  }

  // saved commands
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
    // one step past the ends is "none"
    active = (active + by + shown.length + 1) % (shown.length + 1);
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

  // keep it current while it is on screen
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

    // The delay lets a press on a suggestion land first. If the box has the
    // keyboard again by then, the list belongs to what is being typed now and
    // stays.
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
