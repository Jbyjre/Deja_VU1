// The dashboard in another language. The English stays in the page and the
// scripts. frontend/strings/en.json lists every text under a short key
// (tools/i18n.py makes it from the page files), and
// frontend/strings/<code>.json has the same keys translated. This file puts
// the translation where the English appears:
//
// - every text, title, placeholder, aria-label, alt and data-tip on the page,
//   when it appears and when it changes (a MutationObserver);
// - a sentence made of pieces ("Couldn't change ${name}: ${why}", listed as
//   "Couldn't change {0}: {1}"), matched as a pattern;
// - alert, confirm and prompt;
// - I18n.t('Saved {name}', { name }), for texts that don't reach the page as
//   one text node.
//
// In English nothing is fetched or watched. A text without a translation stays
// English. pre, code, kbd, textarea and anything with translate="no" or
// data-no-i18n are left alone.
//
// Choosing a language (Settings, Look) saves it in this browser
// (dejavu1.lang) and reloads the page. ?lang=de does the same from a link.
// ?lang=pseudo shows every catalogued text accented and about a quarter
// longer, to find texts that aren't in the catalogue or don't fit. ?i18n=debug
// lists the texts that weren't found: I18n.misses().
//
// Code that needs the English of something on screen asks I18n.source(text),
// I18n.englishText(element) for an element a piece at a time, or
// I18n.same(text, 'English') to compare.
(() => {
  'use strict';
  const STORE = 'dejavu1.lang';
  const ATTRS = ['title', 'placeholder', 'aria-label', 'alt', 'data-tip', 'data-title', 'label'];
  const SKIP = 'script, style, pre, code, kbd, samp, textarea, [translate="no"], [data-no-i18n]';

  // A slot in a translation may choose its text by the English piece it gets:
  // {1|=Spule|s=Spulen} or {2|is=ist|are=sind}. Each choice is "piece=text",
  // and one without "=" is for any other piece. English doesn't use this form.
  const TOKEN = /\{([A-Za-z0-9_]+)(?:\|([^{}\n]*))?\}/g;
  const HAS_SLOT = /\{[A-Za-z0-9_]+(?:\|[^{}\n]*)?\}/;
  const WORDS = /[^\W\d_]{2,}/;
  const CACHE_MAX = 4000;
  const SHOW_ENGLISH_AFTER_MS = 2500;

  const store = {
    get: k => {
      try {
        return localStorage.getItem(k);
      } catch (_) {
        return null;
      }
    },
    set: (k, v) => {
      try {
        localStorage.setItem(k, v);
      } catch (_) {
        /* private window: the choice lasts for this visit only */
      }
    }
  };
  const collapse = s => s.replace(/\s+/g, ' ').trim();
  const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

  const query = new URLSearchParams(location.search);
  let lang = 'en';
  let pseudo = false;
  const asked = query.get('lang');

  if (asked === 'pseudo') {
    pseudo = true;
    lang = 'pseudo';
  } else if (asked && /^[a-z]{2,3}(-[A-Za-z]{2,4})?$/.test(asked)) {
    lang = asked;
    store.set(STORE, asked);
  } else if (store.get(STORE) === 'pseudo') {
    pseudo = true;
    lang = 'pseudo';
  } // set by hand or by tools/text-audit.js --lang pseudo
  else if (store.get(STORE) && /^[a-z]{2,3}(-[A-Za-z]{2,4})?$/.test(store.get(STORE)))
    lang = store.get(STORE);

  if (asked === 'en') store.set(STORE, 'en');
  const debug = query.get('i18n') === 'debug';

  // the catalogue, once loaded
  let ready = lang === 'en';
  const exact = new Map(); // English text -> translation (plain texts and templates alike)
  const untranslated = new Set(); // whole texts that have no translation yet and stay as they are
  const reverse = new Map(); // translation -> English text, for plain texts
  const byHead = new Map(); // first 3 letters of a pattern's opening words -> [pattern]
  const loose = []; // patterns that open with a piece: tested by their longest fixed part
  // the translated sentences with pieces, to turn a translated text with
  // figures in it back into English
  const backwards = [];
  const cache = new Map(); // text -> translation or null
  const missed = new Map(); // text -> { count, where } (debug only)
  let observer = null;

  const PSEUDO_MAP = {
    a: 'á',
    e: 'é',
    i: 'í',
    o: 'ó',
    u: 'ú',
    y: 'ý',
    c: 'ç',
    n: 'ñ',
    s: 'š',
    z: 'ž',
    A: 'Á',
    E: 'É',
    I: 'Í',
    O: 'Ó',
    U: 'Ú',
    C: 'Ç',
    N: 'Ñ',
    S: 'Š'
  };
  const PSEUDO_KEEP =
    /\{[A-Za-z0-9_]*\}|%[sdif]|<[^<>\n]{1,200}>|`[^`\n]+`|\[\[[^\]\n]+\]\]|https?:\/\/[^\s)<>"]+/g;

  function pseudoize(text) {
    const parts = [];
    let last = 0;

    text.replace(PSEUDO_KEEP, (m, at) => {
      parts.push(
        text
          .slice(last, at)
          .replace(/[a-zA-Z]/g, ch => PSEUDO_MAP[ch] || ch)
          .replace(/[aeiouáéíóúý]/g, v => v + v),
        m
      );
      last = at + m.length;
      return m;
    });

    parts.push(
      text
        .slice(last)
        .replace(/[a-zA-Z]/g, ch => PSEUDO_MAP[ch] || ch)
        .replace(/[aeiouáéíóúý]/g, v => v + v)
    );
    const out = parts.join('');

    // a word with nothing to accent still shows that it went through
    return /[áéíóúýçñšž]/.test(out) ? out : out + 'ž';
  }

  function choices(spec) {
    const map = new Map();
    let other;
    for (const part of spec.split('|')) {
      const at = part.indexOf('=');
      if (at < 0) other = part;
      else map.set(part.slice(0, at).trim(), part.slice(at + 1));
    }

    return { map, other };
  }

  // A pattern for one side's text. A slot glued to a word ("spool{1}") or
  // straight after another slot may be empty, because the code fills it with
  // "" or "s"; any other slot has at least one character. A choice slot (in a
  // translation, read backwards) matches one of its texts and gives back the
  // English piece that chose it.
  function compile(english, translation) {
    const names = [],
      parts = [],
      groups = [];
    const theirs = new Map();

    translation.replace(TOKEN, (m, name, spec) => {
      if (spec !== undefined && !theirs.has(name)) theirs.set(name, choices(spec));
      return m;
    });
    let last = 0;

    english.replace(TOKEN, (m, name, spec, at) => {
      const before = english.slice(last, at);
      parts.push(before);
      if (spec !== undefined) {
        const { map, other } = choices(spec);
        const back = new Map();
        for (const [piece, words] of map) if (!back.has(words)) back.set(words, piece);
        const words = [...back.keys()];
        if (other !== undefined && !back.has(other)) words.push(other);
        words.sort((a, b) => b.length - a.length);
        names.push({ name, back });
        groups.push('(' + words.map(escapeRe).join('|') + ')');
      } else {
        // Glued to a word, the slot is first read as that word's ending ("s"
        // in "gates"), so the slot straight after it can't take the ending
        // ("{0} gate{1}{2}", where {2} is " · best run of 5").
        const ending = before && /[^\W\d_]$/.test(before);
        const afterSlot = !before && names.length > 0;

        // Two slots side by side ("Move {3} {4}{5}", "paired: {2}{3}.") have
        // nothing between them to tell where one ends. If the translation
        // chooses texts for one of them ({4|plus=plus|minus=moins}) without a
        // default, that slot is read as one of its English pieces and the
        // other keeps the rest. Space belongs to the piece it came with: a
        // listed slot takes the space before it only after another slot (" and
        // more" after a name), and the space after it only when no slot
        // follows ("{1}{2}" with {2} = " · best run").
        const choice = theirs.get(name);
        const nextIsSlot = /^\{/.test(english.slice(at + m.length));
        const listed =
          choice && choice.other === undefined && choice.map.size && (afterSlot || nextIsSlot);

        names.push({ name });
        groups.push(
          listed
            ? '(' +
                (afterSlot ? '\\s*' : '') +
                '(?:' +
                [...choice.map.keys()]
                  .sort((a, b) => b.length - a.length)
                  .map(escapeRe)
                  .join('|') +
                ')' +
                (nextIsSlot ? '' : '\\s*') +
                ')'
            : ending
              ? '([^\\W\\d_]*|[\\s\\S]+?)'
              : afterSlot
                ? '([\\s\\S]*?)'
                : '([\\s\\S]+?)'
        );
      }

      last = at + m.length;

      return m;
    });

    if (!names.length) return null;
    parts.push(english.slice(last));
    const fixed = parts.join('');
    if (!WORDS.test(fixed)) return null;

    return {
      re: new RegExp(
        '^' + parts.map((p, i) => escapeRe(p) + (i < groups.length ? groups[i] : '')).join('') + '$'
      ),
      names,
      translation,
      parts,
      letters: (fixed.match(/[^\W\d_]/g) || []).length,
      size: fixed.length,
      head: parts[0],
      must: parts.reduce((a, b) => (b.length > a.length ? b : a), '')
    };
  }

  function install(en, tr) {
    exact.clear();
    untranslated.clear();
    reverse.clear();
    byHead.clear();
    loose.length = 0;
    backwards.length = 0;
    cache.clear();
    for (const key of Object.keys(en)) {
      const text = en[key];
      const translation = pseudo ? pseudoize(text) : tr[key];
      if (typeof translation !== 'string' || !translation.trim() || translation === text) {
        if (!HAS_SLOT.test(text)) untranslated.add(text);
        continue;
      }
      exact.set(text, translation);
      const pattern = compile(text, translation);
      const back = pattern && compile(translation, text);
      if (back) backwards.push(back);
      if (pattern) {
        const head = pattern.head;
        if (head.length >= 3) {
          const k = head.slice(0, 3).toLowerCase();
          (byHead.get(k) || byHead.set(k, []).get(k)).push(pattern);
        } else {
          loose.push(pattern);
        }
      } else if (!reverse.has(translation)) {
        reverse.set(translation, text);
      }
    }

    for (const list of byHead.values()) list.sort((a, b) => b.size - a.size);
    loose.sort((a, b) => b.size - a.size);
  }

  // `raw` holds the English pieces as found, for a choice slot; `values` what
  // goes into a plain slot.
  function fill(template, values, raw) {
    return template.replace(TOKEN, (m, name, spec) => {
      const have = v => v !== undefined && v !== null;
      if (spec !== undefined) {
        const piece =
          raw && have(raw[name]) ? raw[name] : values && have(values[name]) ? values[name] : null;
        if (piece === null) return m;
        const { map, other } = choices(spec);
        const key = String(piece).trim();
        if (map.has(key)) return map.get(key);
        if (map.has(key.toLowerCase())) return map.get(key.toLowerCase());
        return other !== undefined ? other : String(piece);
      }

      return values && have(values[name]) ? String(values[name]) : m;
    });
  }

  // "{0} on {1}" also fits "Swap the screen on your printer", which would come
  // out as half a translation in the wrong order. So a slot next to a word may
  // hold a name or a figure, but no piece of an English sentence, unless the
  // words around it are enough to be sure of the pattern. After punctuation
  // ("Not saved: {0}") a sentence is fine.
  const RUNNING =
    /\b(the|a|an|is|are|was|were|it|its|this|that|these|you|your|has|have|can|be|there|what|which|The|This|Your|It|You|There)\b/;
  const JOINING = /\b(with|for|from|by|on|in|at|to|of|and|or|when|if|not|no)\b/g;
  const FILE = /\.\w{2,5}$/;

  function running(piece) {
    const said = collapse(piece || '');
    if (!/\s/.test(said) || FILE.test(said) || exact.has(said)) return false;
    return RUNNING.test(said) || (said.match(JOINING) || []).length > 1;
  }

  // A translation that has its own words for a piece ("{1|devices are=Geräte
  // sind}"), or needs none for it, doesn't show the English.
  function shown(p, i, piece) {
    const slot = '{' + p.names[i].name;
    if (p.translation.includes(slot + '}')) return true;
    if (p.translation.includes(slot + '|')) return !p.translation.includes('|' + piece + '=');
    return piece.trim().split(/\s+/).length > 3;
  }

  function fits(p, m) {
    const inside = [];
    for (let i = 0; i < p.names.length; i++) {
      const before = p.parts[i].trimEnd();
      let piece = m[i + 1];
      let english = shown(p, i, piece);
      while (!p.parts[i + 1] && i + 1 < p.names.length) {
        piece += m[++i + 1];
        english = shown(p, i, m[i + 1]) || english;
      }
      const after = p.parts[i + 1].trimStart();
      const alone = before ? !/[\w’'”")%°]$/.test(before) : !/^[\w(]/.test(after);
      if (!alone && english && running(piece)) inside.push(piece);
    }
    return !inside.length || (p.letters >= 16 && inside.join('').length < 3 * p.letters);
  }

  function matchPattern(core, letters = 0) {
    if (untranslated.has(core)) return null;
    const lists = [];
    if (core.length >= 3) {
      const h = byHead.get(core.slice(0, 3).toLowerCase());
      if (h) lists.push(h);
    }
    lists.push(loose);
    for (const list of lists) {
      for (const p of list) {
        if (p.letters < letters || (p.must.length > 2 && core.indexOf(p.must) < 0)) continue;
        const m = p.re.exec(core);
        if (!m || !fits(p, m)) continue;
        const values = {},
          raw = {};

        p.names.forEach(({ name }, i) => {
          if (!(name in values)) {
            raw[name] = m[i + 1];
            values[name] = pieceOf(m[i + 1]);
          }
        });

        return fill(p.translation, values, raw);
      }
    }

    return null;
  }

  // A piece of a sentence ("{0}") is translated too if it is a whole text of
  // its own, such as "on" or "Sign in", or a reason of a few words. A name can
  // look like a short pattern, so those don't count here.
  function pieceOf(text) {
    const core = collapse(text);
    const hit = exact.get(core);
    if (hit !== undefined) return HAS_SLOT.test(hit) ? text : hit;
    if (core.split(' ').length < 3) return text;
    return matchPattern(core, 12) || sentences(core) || text;
  }

  // Several sentences set as one text: each has its own translation, or some
  // share one. With one missing the text stays English, so no text comes out in
  // two languages.
  function sentences(core) {
    const all = core.replace(/([.?!…]) (?=["“(]?[A-Z0-9])/g, '$1\n').split('\n');
    const done = [];

    for (let from = 0, to; from < all.length; from = to) {
      let hit = null;
      for (to = all.length - (from ? 0 : 1); to > from; to--) {
        const some = all.slice(from, to).join(' ');
        hit = exact.get(some) || matchPattern(some, 12);
        if (hit) break;
      }
      if (!hit) return null;
      done.push(hit);
    }

    return done.join(/^(zh|ja)/.test(lang) ? '' : ' ') || null;
  }

  /* The translation of a text, or null when there is none. */
  function lookup(text) {
    const core = collapse(text);
    if (!core || !WORDS.test(core)) return null;
    if (cache.has(core)) return cache.get(core);
    let out = exact.get(core);
    if (out === undefined) out = matchPattern(core) || sentences(core);
    if (cache.size >= CACHE_MAX) cache.clear();
    cache.set(core, out);
    return out;
  }

  // the page
  const doneText = new WeakMap(); // a text node -> the text this file wrote into it
  const doneAttr = new WeakMap(); // an element -> { attribute: the value this file wrote }

  const nameOf = el => {
    if (!el || !el.tagName) return '';
    return (
      el.tagName.toLowerCase() +
      (el.id ? '#' + el.id : '') +
      (typeof el.className === 'string' && el.className
        ? '.' + el.className.trim().split(/\s+/)[0]
        : '')
    );
  };

  function note(text, where) {
    const core = collapse(text);
    if (!core || !WORDS.test(core)) return;
    const seen = missed.get(core);
    if (seen) seen.count++;
    else if (missed.size < 3000) missed.set(core, { count: 1, where: nameOf(where) });
  }

  function skipped(el) {
    return !el || (el.closest && el.closest(SKIP));
  }

  function text(node) {
    const value = node.nodeValue;
    if (!value || doneText.get(node) === value) return;
    if (skipped(node.parentElement)) return;
    const hit = lookup(value);

    if (hit === null) {
      if (debug) note(value, node.parentElement);
      return;
    }
    const lead = value.match(/^\s*/)[0],
      trail = value.match(/\s*$/)[0];
    const out = lead + hit + trail;

    doneText.set(node, out);
    node.nodeValue = out;
  }

  function attr(el, name) {
    const value = el.getAttribute(name);
    if (!value) return;
    const mine = doneAttr.get(el);
    if (mine && mine[name] === value) return;
    if (skipped(el)) return;
    const hit = lookup(value);

    if (hit === null) {
      if (debug) note(value, el);
      return;
    }
    const record = mine || {};

    record[name] = hit;
    doneAttr.set(el, record);
    el.setAttribute(name, hit);
  }

  function attrs(el) {
    for (const name of ATTRS) if (el.hasAttribute(name)) attr(el, name);
  }

  function walk(root) {
    if (root.nodeType === 3) return text(root);
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;
    if (root.nodeType === 1) {
      if (skipped(root)) return;
      attrs(root);
    }
    const walker = document.createTreeWalker(root, 1 | 4, {
      acceptNode: n => (n.nodeType === 1 && n.matches(SKIP) ? 2 : 1)
    });
    let n = walker.nextNode();

    while (n) {
      if (n.nodeType === 3) text(n);
      else attrs(n);
      n = walker.nextNode();
    }
  }

  function observe() {
    if (observer) return;
    observer = new MutationObserver(list => {
      for (const m of list) {
        try {
          if (m.type === 'characterData') text(m.target);
          else if (m.type === 'attributes') attr(m.target, m.attributeName);
          else m.addedNodes.forEach(n => walk(n));
        } catch (_) {
          // the page goes on without the translation
        }
      }
    });

    observer.observe(document.documentElement, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: ATTRS
    });
  }

  function start() {
    document.documentElement.lang = lang === 'pseudo' ? 'en-XA' : lang;
    walk(document.documentElement);
    observe();
  }

  // alert, confirm and prompt are not on the page, so they are translated
  // where they are called.
  function nativeDialogs() {
    ['alert', 'confirm', 'prompt'].forEach(name => {
      const original = window[name];
      if (typeof original !== 'function') return;
      window[name] = function (message, ...rest) {
        return original.call(this, translate(message), ...rest);
      };
    });
  }

  // Dates and times in the page's language ("sábado", "Sa.") wherever the page
  // asks for the browser's format. Numbers are left alone: the page writes
  // them with a point, and one screen shouldn't mix points and commas.
  function dateLanguage() {
    const tag = pseudo ? 'en' : lang;
    ['toLocaleString', 'toLocaleDateString', 'toLocaleTimeString'].forEach(name => {
      const original = Date.prototype[name];
      if (typeof original !== 'function') return;

      Date.prototype[name] = function (locales, ...rest) {
        // [] means "the browser's own language" to the callers (most write
        // toLocaleTimeString([], {...})), so it takes the page's language too.
        // Before, those times stayed "4:34 PM" in a translated page.
        const own = locales === undefined || (Array.isArray(locales) && locales.length === 0);
        if (!own) return original.call(this, locales, ...rest);
        try {
          return original.call(this, tag, ...rest);
        } catch (_) {
          return original.call(this, locales, ...rest);
        }
      };
    });
  }

  // the public part
  // A text with its {name} pieces filled in, in English until a language is
  // loaded or when there is no translation.
  function translate(english, values) {
    const text = String(english);
    if (lang === 'en' || !ready) return fill(text, values);
    const hit = exact.get(collapse(text));
    if (hit !== undefined) return fill(hit, values);
    const matched = matchPattern(collapse(text));
    return matched === null ? fill(text, values) : matched;
  }

  // The English of a translated text, for code that looks something up by its
  // English words.
  function source(text) {
    const core = collapse(String(text == null ? '' : text));
    if (reverse.has(core)) return reverse.get(core);
    for (const p of backwards) {
      if (p.must.length > 2 && core.indexOf(p.must) < 0) continue;
      const m = p.re.exec(core);
      if (!m) continue;
      const values = {};
      p.names.forEach(({ name, back }, i) => {
        if (!(name in values))
          values[name] = back && back.has(m[i + 1]) ? back.get(m[i + 1]) : m[i + 1];
      });
      return fill(p.translation, values);
    }

    return core;
  }

  // The English of an element, a piece at a time (a heading with a badge in it
  // is two texts), for code that looks up a title.
  function englishText(el) {
    if (!el) return '';
    if (lang === 'en' || !ready) return el.textContent || '';
    let out = '';
    const walker = document.createTreeWalker(el, 4);
    let n = walker.nextNode();
    while (n) {
      const v = n.nodeValue;
      out += collapse(v) ? v.match(/^\s*/)[0] + source(v) + v.match(/\s*$/)[0] : v;
      n = walker.nextNode();
    }

    return out;
  }

  const same = (text, english) => {
    const core = collapse(String(text == null ? '' : text));
    return core === collapse(english) || core === collapse(translate(english));
  };

  let languageList = null;

  // [{ code, name, native, translated, total }] for English and every language
  // with a file.
  function available() {
    if (languageList) return languageList;

    const get = name =>
      fetch('strings/' + name, { cache: 'no-cache' })
        .then(r => (r.ok ? r.json() : null))
        .catch(() => null);

    languageList = Promise.all([get('languages.json'), get('meta.json')]).then(([all, meta]) => {
      const have = (meta && meta.languages) || {};
      const list = [{ code: 'en', name: 'English', native: 'English', translated: 0, total: 0 }];

      for (const item of (all && all.languages) || []) {
        if (have[item.code])
          list.push({
            code: item.code,
            name: item.name,
            native: item.native,
            translated: have[item.code].translated || 0,
            total: meta.strings || 0
          });
      }

      return list;
    });

    return languageList;
  }

  // Saves a choice without reloading (the first-run setup does this when the
  // language on screen is the one that was picked).
  function choose(code) {
    store.set(STORE, code);
  }

  /* True once a language, English included, has been chosen on this browser. */
  function chosen() {
    return !!store.get(STORE);
  }

  // False in a browser that blocks saved settings: a choice would be lost at
  // the reload, so none is offered.
  function canSave() {
    try {
      localStorage.setItem(STORE + '.probe', '1');
      localStorage.removeItem(STORE + '.probe');
      return true;
    } catch (_) {
      return false;
    }
  }

  function setLanguage(code) {
    store.set(STORE, code);
    const url = new URL(location.href);
    url.searchParams.delete('lang');
    // Replacing a page with the same address (every address here ends in
    // #/place) only moves within the page: reload it instead.
    if (url.toString() === location.href) location.reload();
    else location.replace(url.toString());
  }

  // The picker in Settings, Look.
  function picker() {
    const select = document.getElementById('language-choice');
    if (!select) return;
    available().then(list => {
      select.textContent = '';
      for (const item of list) {
        const option = document.createElement('option');
        option.value = item.code;
        option.textContent =
          item.code === 'en' || item.native === item.name
            ? item.name
            : `${item.native} (${item.name})`;
        option.setAttribute('translate', 'no');
        select.append(option);
      }

      select.value = list.some(i => i.code === lang) ? lang : 'en';
      select.addEventListener('change', () => setLanguage(select.value));
      const noteEl = document.getElementById('language-note');

      if (noteEl) {
        const done = list.length > 1;
        noteEl.hidden = false;
        const item = list.find(i => i.code === lang);
        noteEl.textContent = !done
          ? 'No translations are installed yet. English is the original.'
          : item && item.code !== 'en'
            ? `${item.translated} of ${item.total} texts are translated. A text without a translation shows in English.`
            : '';
      }
    });
  }

  window.I18n = {
    t: translate,
    source,
    englishText,
    same,
    available,
    setLanguage,
    choose,
    chosen,
    canSave,
    lang: () => lang,
    misses: () =>
      [...missed]
        .map(([textValue, v]) => ({ text: textValue, count: v.count, where: v.where }))
        .sort((a, b) => b.count - a.count),
    translateNow: root => {
      if (lang !== 'en' && ready) walk(root || document.documentElement);
    },
    ready: null
  };

  document.addEventListener('DOMContentLoaded', picker);
  if (lang === 'en') {
    window.I18n.ready = Promise.resolve();
    return;
  }

  // a language other than English: fetch the catalogue, then translate what is
  // on the page
  const css = document.createElement('style');

  css.textContent = 'html.i18n-wait body{visibility:hidden}';
  document.head.append(css);
  document.documentElement.classList.add('i18n-wait');
  const reveal = () => document.documentElement.classList.remove('i18n-wait');
  const timer = setTimeout(reveal, SHOW_ENGLISH_AFTER_MS);

  const fetchJSON = name =>
    fetch('strings/' + name, { cache: 'no-cache' })
      .then(r => (r.ok ? r.json() : {}))
      .catch(() => ({}));

  window.I18n.ready = Promise.all([
    fetchJSON('en.json'),
    pseudo ? {} : fetchJSON(lang + '.json')
  ]).then(([en, tr]) => {
    install(en, tr);
    ready = true;
    nativeDialogs();
    dateLanguage();

    const go = () => {
      start();
      clearTimeout(timer);
      reveal();
    };

    if (document.readyState === 'loading')
      document.addEventListener('DOMContentLoaded', go, { once: true });
    else go();
  });
})();
