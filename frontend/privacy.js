/* privacy.js: Settings, Help, "What leaves this computer" (#privacy-card).
 *
 * Draws privacy.json, the one list of every connection Deja Vu1 can make: where, when, what is sent and how to stop it.
 * docs/privacy.md is made from the same file (tools/privacy_doc.py) and tests/test_privacy.py fails when the code can reach
 * an address the file does not name. The file is read once, the first time Settings opens. Everything goes through esc().
 */
'use strict';
(() => {
  const host = document.getElementById('privacy-card');
  if (!host) return;
  let loaded = false;

  function draw(data) {
    document.getElementById('pv-sub').textContent = data.summary;
    document.getElementById('pv-never').innerHTML = data.never
      .map(n => `<li>${esc(n)}</li>`)
      .join('');

    const group = (scope, heading) => {
      const items = data.connections.filter(c => c.scope === scope);
      if (!items.length) return '';

      return (
        `<h3 class="pv-h">${esc(heading)}</h3>` +
        items
          .map(
            c => `<details class="pv-item">
        <summary><b>${esc(c.title)}</b><span class="pv-scope">${esc(scope === 'internet' ? 'Internet' : 'Your network')}</span></summary>
        <dl><div><dt>Where</dt><dd>${esc(c.hosts.join(', '))}</dd></div>
          <div><dt>When</dt><dd>${esc(c.when)}</dd></div>
          <div><dt>What is sent</dt><dd>${esc(c.sends)}</dd></div>
          <div><dt>How to stop it</dt><dd>${esc(c.stop)}</dd></div></dl></details>`
          )
          .join('')
      );
    };

    document.getElementById('pv-list').innerHTML =
      group('internet', 'Connections to the internet') +
      group('your network', 'Connections on your own network') +
      `<p class="field-hint keep">List last updated ${esc(data.updated)}. The same list is in the repository as docs/privacy.md.</p>`;
  }

  async function load() {
    if (loaded) return;
    loaded = true;
    try {
      const res = await fetch('privacy.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(String(res.status));
      draw(await res.json());
    } catch (_) {
      loaded = false;
      document.getElementById('pv-sub').textContent =
        'The list could not be read. It is also in the repository as docs/privacy.md.';
    }
  }

  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'modules') load();
  });
  window.addEventListener('dv-section', e => {
    if (e.detail && e.detail.tab === 'modules') load();
  });
  if (document.body && document.body.dataset.tab === 'modules') load();
  window.PrivacyList = { load };
})();
