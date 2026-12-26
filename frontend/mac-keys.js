// The texts name the keys of a PC keyboard: Ctrl (in German Strg) and Alt. On
// a Mac this puts ⌘ and Option in their place as soon as a text is on the
// page, also a translated one. The shortcuts take either key.
(() => {
  'use strict';
  if (!/Mac|iPhone|iPad/.test(navigator.platform || '')) return;

  const ATTRS = ['title', 'placeholder', 'aria-label', 'data-tip'];
  const SKIP = 'script, style, pre, code, textarea, [translate="no"]';
  const NAMES_A_KEY = /Ctrl|Strg|Cmd|\bAlt\b/;
  // "Alt" is also German for old, so it only counts beside another key
  const OTHER_KEYS =
    /⌘|Shift|Umschalt|Maj |Mayús|[Aa]rrow|Pfeil|flèches|flechas|freccia|setas|矢印|화살표|方向/;

  function named(text) {
    const said = text
      // "Ctrl+K (Cmd+K on a Mac)", "Ctrl+C or ⌘C"
      .replace(/(?:Ctrl|Strg)\+([A-Z])\s?[(（][^()（）]*Cmd\+\1[^()（）]*[)）]/g, '⌘$1')
      .replace(/(?:Ctrl|Strg)\+([A-Z])\s\S+\s⌘\1/g, '⌘$1')
      // the same with the first half in bold, so in a text of its own
      .replace(/^\s?[(（][^()（）]*Cmd\+[A-Z][^()（）]*[)）]/, '')
      // "Ctrl+K", "Ctrl Z", "(Ctrl adds"
      .replace(/(?:Ctrl|Strg)\+(?=[A-Z](?![A-Za-z]))/g, '⌘')
      .replace(/(?:Ctrl|Strg) (?=[A-Z0-6](?!\.?[A-Za-z0-9]))/g, '⌘ ')
      .replace(/([(（])(?:Ctrl|Strg)(?![A-Za-z])/g, '$1⌘')
      .replace(/ (?:Ctrl|Strg)(?=[)）])/g, ' ⌘');

    return OTHER_KEYS.test(said) ? said.replace(/\bAlt\b/g, 'Option') : said;
  }

  function onText(node) {
    if (!NAMES_A_KEY.test(node.data)) return;
    if (!node.parentElement || node.parentElement.closest(SKIP)) return;
    const said = named(node.data);
    if (said !== node.data) node.data = said;
  }

  function onAttrs(el) {
    for (const name of ATTRS) {
      const text = el.getAttribute(name);
      if (!text || !NAMES_A_KEY.test(text)) continue;
      const said = named(text);
      if (said !== text) el.setAttribute(name, said);
    }
  }

  function all(root) {
    if (root.nodeType === Node.TEXT_NODE) return onText(root);
    if (root.nodeType !== Node.ELEMENT_NODE) return;
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) onText(walk.currentNode);
    onAttrs(root);
    root
      .querySelectorAll('[title], [placeholder], [aria-label], [data-tip]')
      .forEach(el => onAttrs(el));
  }

  new MutationObserver(list => {
    for (const change of list) {
      if (change.type === 'childList') change.addedNodes.forEach(all);
      else if (change.type === 'characterData') onText(change.target);
      else onAttrs(change.target);
    }
  }).observe(document.documentElement, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: ATTRS
  });
})();
