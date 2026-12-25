// Printer › All printers › Add a printer: finding, testing and adding printers,
// and the list to rename, re-address or remove them. Setup (launchpad.js) adds
// printers through add() too.
'use strict';
const PrinterList = (() => {
  const { enc, qs, qsa, renderChip, wsState } = WorkshopStatus;

  // What is open in the list, kept outside the page because the list is drawn
  // again whenever a connection changes.
  const open = { edit: '', armed: '', timer: 0, details: new Map() };

  const hostOf = url =>
    String(url || '')
      .replace(/^https?:\/\//, '')
      .split(/[/:]/)[0]
      .toLowerCase();

  // How an address is shown: without what everybody's address has.
  const shortUrl = url =>
    String(url || '')
      .replace(/^http:\/\//, '')
      .replace(/:7125$/, '');

  // A U1 answers on 7125 and, through its web page, on 80. Any other port is
  // another printer behind the same address.
  const doorOf = url => {
    const [, port = ''] = /:(\d+)\/?$/.exec(String(url || '')) || [];
    return hostOf(url) + (['', '80', '7125'].includes(port) ? '' : `:${port}`);
  };

  const isSame = (a, b) =>
    a.serial && b.serial ? a.serial === b.serial : doorOf(a.url) === doorOf(b.url);

  async function listed() {
    const data = await getJSON('/api/fleet/registry').catch(() => null);
    return ((data && data.printers) || []).map(p => ({
      id: p.id,
      name: p.name,
      url: p.moonraker_url,
      serial: p.serial
    }));
  }

  // Signs in if a password was typed, then asks the address what it is. Throws
  // the reason it can't be used; needsKey is set when it wants a sign-in.
  async function test({ url, apiKey, user, pass }) {
    let key = apiKey || '',
      at = url;

    if (!key && pass) {
      const login = await postJSON('/api/printers/login', {
        moonraker_url: url,
        username: user,
        password: pass
      });
      if (!login.ok) throw Object.assign(new Error(login.body.error), { needsKey: true, url });
      key = login.body.api_key;
      at = login.body.url;
    }

    const r = await postJSON('/api/printers/test', { moonraker_url: at, api_key: key });
    if (!r.ok || !r.body.ok)
      throw Object.assign(new Error(r.body.error || 'The printer did not answer.'), {
        needsKey: !!r.body.needs_key,
        // a refusal of the address itself, such as three numbers instead of four
        badAddress: !r.ok,
        url: r.body.url || at
      });
    return { ...r.body, key };
  }

  // Puts a printer in the list, or finds the one that is there already.
  // anyway: add an address that doesn't answer, for a printer that is off.
  async function add(target) {
    let seen;
    try {
      seen = await test(target);
    } catch (e) {
      if (!target.anyway || e.needsKey || e.badAddress) throw e;
      seen = { url: target.url, key: target.apiKey || '' };
    }

    const printer = { url: seen.url, serial: seen.serial };
    const same = (await listed()).find(p => isSame(p, printer));
    if (same) return { ...same, already: true };

    const r = await postJSON('/api/fleet/registry', {
      name: target.name || '',
      moonraker_url: seen.url,
      api_key: seen.key,
      serial: seen.serial,
      own_name: seen.name
    });
    if (!r.ok) throw new Error(r.body.error);
    return { ...printer, id: r.body.id, name: r.body.name, already: r.body.was_listed };
  }

  const change = (id, body) => postJSON(`/api/fleet/registry/${enc(id)}/update`, body);

  // the list

  async function load() {
    const host = $('fleet-registry');
    const data = await getJSON('/api/fleet/registry').catch(() => ({}));

    $('add-printer-form').hidden = isModuleDisabled(data);
    if (isModuleDisabled(data)) {
      host.dataset.sig = '';
      host.innerHTML = moduleDisabledEmpty('Printer fleet');
      return;
    }
    // A failed read keeps the list that is there: "Nothing added yet" would be
    // wrong.
    if (Array.isArray(data.printers)) wsState.registry = addedPrinters = data.printers;
    else if (!wsState.registry.length) {
      host.innerHTML = `<p class="field-hint keep">${esc(unreadWords(data))}</p>`;
      host.dataset.sig = '';
      return;
    }
    draw();
    renderChip();
  }

  function draw() {
    const host = $('fleet-registry'),
      printers = wsState.registry;

    setText(
      qs('#fleet-add-title > span'),
      printers.length ? 'Printers you added' : 'Add a printer'
    );

    // With nothing added yet the form is all there is, so it stays open.
    qs('#add-printer-form > summary').hidden = !printers.length;
    if (!printers.length) $('add-printer-form').open = true;

    // A name being typed isn't wiped by a connection that changes meanwhile.
    if (open.edit && qs('.reg-edit', host) && printers.some(p => p.id === open.edit)) return;
    const html = printers.length
      ? printers.map(row).join('')
      : '<p class="field-hint keep">Nothing added yet. The search below finds printers on your network.</p>';

    if (host.dataset.sig === html) return;
    host.dataset.sig = html;
    host.innerHTML = html;
  }

  // The link's text is a state and, when it is down, a reason ("Not connected:
  // 192.168.1.50 refused..."). The state is the short label and the reason goes
  // under it, because a reason on one line ran off the card.
  function linkWords(p) {
    const text = p.link || (p.connected ? 'Connected' : 'Not connected');
    const cut = p.connected ? -1 : text.indexOf(': ');
    if (cut < 0) return [text, ''];
    const why = text.slice(cut + 2);
    return [text.slice(0, cut), why.charAt(0).toUpperCase() + why.slice(1)];
  }

  function row(p) {
    const [state, why] = linkWords(p),
      id = esc(p.id),
      about = `aria-label="${esc(p.name)}: `;
    if (open.edit === p.id) return editRow(p);
    const armed = open.armed === p.id;

    return `
      <div class="reg-row">
        <span class="reg-name">${esc(p.name)}</span>
        <span class="pill reg-pill ${p.connected ? 'is-ok' : /^Connecting/.test(state) ? '' : 'is-bad'}" role="status">${esc(state)}</span>
        <code class="reg-url">${esc(shortUrl(p.moonraker_url))}</code>
        ${why ? `<p class="reg-why">${esc(why)}</p>` : ''}
        <div class="reg-acts">
        ${p.link_off ? '<button class="btn small primary" data-turn-on="printer_link" type="button">Turn on</button>' : p.connected || p.needs_key ? '' : `<button class="btn small" data-reg-retry="${id}" type="button">Try again now</button>`}
        <button class="btn small ${p.needs_key ? 'primary' : ''}" data-reg-edit="${id}" type="button" ${about}${p.needs_key ? 'Sign in' : 'Edit'}">${p.needs_key ? 'Sign in' : 'Edit'}</button>
        <button class="btn small" data-reg-details="${id}" type="button" ${about}Details" aria-expanded="${open.details.has(p.id)}">Details</button>
        <button class="btn small ${armed ? 'is-armed danger' : ''}" data-reg-remove="${id}" type="button" ${about}${armed ? 'Press again to remove' : 'Remove'}">${armed ? 'Press again to remove' : 'Remove'}</button>
        </div>
        ${!p.connected && p.network_hint ? `<p class="reg-hint" role="note">${esc(p.network_hint.words)}</p>` : ''}
        ${open.details.has(p.id) ? `<div class="reg-details">${open.details.get(p.id)}</div>` : ''}
      </div>`;
  }

  const editRow = p => `
      <form class="reg-row reg-edit add-form" data-reg-save="${esc(p.id)}">
        <label for="reg-name">Name</label>
        <input id="reg-name" type="text" maxlength="40" autocomplete="off" value="${esc(p.name)}" placeholder="Empty: the printer's own name">
        <label for="reg-url">Address</label>
        <input id="reg-url" type="text" inputmode="url" autocapitalize="off" autocomplete="off" spellcheck="false" value="${esc(shortUrl(p.moonraker_url))}" required>
        <details class="add-key" ${p.needs_key ? 'open' : ''}><summary>Sign in to the printer</summary>
          <p class="field-hint keep">Only if its web page asks for a sign-in. Its key is kept, not the password.</p>
          <label for="reg-user">Username</label>
          <input id="reg-user" type="text" autocomplete="username" autocapitalize="off" spellcheck="false" placeholder="admin">
          <label for="reg-pass">Password</label>
          <input id="reg-pass" type="password" autocomplete="current-password">
          <label for="reg-key">Or its API key</label>
          <input id="reg-key" type="password" autocomplete="off" maxlength="128" placeholder="${p.api_key ? 'Empty: the saved key stays' : ''}">
        </details>
        <p class="reg-why" id="reg-problem" role="alert"></p>
        <div class="add-form-acts"><button class="btn primary" type="submit">Save</button><button class="btn" type="button" data-reg-cancel>Cancel</button></div>
      </form>`;

  // Saves what was changed. A new address or key is tried first; one that
  // doesn't answer can be saved with a second press, for a printer that is off.
  async function save(form) {
    const p = wsState.registry.find(x => x.id === form.dataset.regSave),
      btn = qs('[type=submit]', form),
      problem = $('reg-problem');
    if (!p) return;
    const name = $('reg-name').value.trim(),
      url = $('reg-url').value.trim();
    const target = {
      url: url === shortUrl(p.moonraker_url) ? p.moonraker_url : url,
      user: $('reg-user').value,
      pass: $('reg-pass').value,
      apiKey: $('reg-key').value.trim()
    };
    const body = {};
    if (name !== p.name) body.name = name;

    problem.textContent = '';
    btn.disabled = true;
    if (target.url !== p.moonraker_url || target.pass || target.apiKey) {
      btn.textContent = 'Checking the printer…';
      try {
        const seen = await test(target);
        body.moonraker_url = seen.url;
        if (seen.key) body.api_key = seen.key;
      } catch (e) {
        btn.disabled = false;
        const again = form.dataset.failed === target.url && !e.needsKey && !e.badAddress;
        if (!again) {
          form.dataset.failed = target.url;
          problem.textContent = e.message;
          btn.textContent = e.needsKey || e.badAddress ? 'Save' : 'Save anyway';
          if (e.needsKey) qs('.add-key', form).open = true;
          return;
        }
        body.moonraker_url = target.url;
        if (target.apiKey) body.api_key = target.apiKey;
      }
    }

    const r = await change(p.id, body);
    btn.disabled = false;
    if (!r.ok) {
      btn.textContent = 'Save';
      problem.textContent = r.body.error;
      return;
    }
    toast(`${r.body.name} saved`, 'ok');
    open.edit = '';
    settle();
  }

  // The list and the screens again while a connection opens, so it shows
  // without a reload.
  function settle() {
    [0, 2000, 5000, 10000, 20000].forEach(ms =>
      setTimeout(() => {
        load();
        refreshAll();
      }, ms)
    );
  }

  async function toggleDetails(id) {
    if (open.details.delete(id)) return draw();
    open.details.set(id, 'Loading…');
    draw();
    const d = await getJSON(`/api/printers/diagnostics?printer=${enc(id)}`).catch(() => null);
    if (!open.details.has(id)) return;
    open.details.set(
      id,
      !d || d.error
        ? esc((d && d.error) || "Couldn't load the connection details.")
        : detailsHtml(d)
    );
    draw();
  }

  function detailsHtml(d) {
    // prettier-ignore
    const facts = [
      ['Connection', d.connected ? `open since ${String(d.connected_at || '?').replace('T', ' ')}` : `closed: ${d.last_error || 'connecting…'}`],
      ['Klipper', d.klippy_state || '—'],
      ['Toolheads', (d.toolheads || []).join(', ') || '—'],
      ['Chamber sensor', d.chamber_sensor || 'none reported'],
      ['Print history', d.history_error ? `couldn't read it: ${d.history_error}` : `${d.history_jobs ?? 0} jobs`],
    ];
    const log = (d.log || [])
      .slice(0, 14)
      .map(
        e =>
          `<li><span class="reg-t">${esc((e.t || '').slice(11))}</span> ${esc(e.method || '')} ${esc(e.path || '')}${e.status ? ` → ${esc(e.status)}` : ''}${e.error ? ` <strong class="reg-err">${esc(e.error)}</strong>` : ''}</li>`
      )
      .join('');

    return `<dl class="reg-facts">${facts.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
        <p class="reg-log-head">Last exchanges with its Moonraker (newest first)</p><ol class="reg-log">${log || '<li>Nothing yet.</li>'}</ol>`;
  }

  async function remove(id) {
    clearTimeout(open.timer);
    if (open.armed !== id) {
      open.armed = id;
      open.timer = setTimeout(() => {
        open.armed = '';
        draw();
      }, 5000);
      draw();
      return;
    }

    open.armed = '';
    const p = wsState.registry.find(x => x.id === id);
    const r = await postJSON(`/api/fleet/registry/${enc(id)}/remove`, {});
    toast(
      r.ok ? `${p ? p.name : 'Printer'} removed from the list` : `Couldn't remove: ${r.body.error}`,
      r.ok ? 'ok' : 'bad'
    );
    // the screens can't go on asking for a printer that is gone
    if (r.ok && currentPrinter === id) {
      currentPrinter = '';
      store.set(PRINTER_KEY, '');
      Workshop.reconnect();
    }
    await load();
    refreshAll();
  }

  // finding and testing printers (backend/discovery.py)

  function describe(r) {
    const heads = r.toolheads
      ? r.toolheads === 1
        ? ' with one toolhead'
        : ` with ${r.toolheads} toolheads`
      : '';
    if (r.ok)
      return `${r.u1 ? 'A Snapmaker U1' : 'A Klipper printer'}${heads} answers${r.error ? `. ${r.error}` : ' and is ready'}.`;
    return r.error || 'No answer';
  }

  function say(text, ok) {
    const out = $('fleet-test-result');
    out.hidden = !text;
    out.className = `test-result ${ok ? 'is-ok' : 'is-warn'}`;
    out.textContent = text;
    if (text) out.scrollIntoView({ block: 'nearest' });
  }

  let found = [];
  const foundUrl = p => `http://${p.ip}:${p.port}`;
  const inList = p =>
    wsState.registry.find(a =>
      isSame({ url: a.moonraker_url, serial: a.serial }, { url: foundUrl(p), serial: p.serial })
    );

  function foundWords(p) {
    if (p.needs_key) return 'Asks for a sign-in';
    if (p.ok && !p.error) return p.u1 ? 'Ready to add' : 'Not a U1, but it can be added too';
    return describe(p);
  }

  function drawFound() {
    const list = $('fleet-found');
    const ready = found.filter(p => p.u1 && !p.needs_key && !inList(p));

    list.hidden = !found.length;
    list.innerHTML =
      found
        .map(
          (p, i) => `<li class="found">
      <span class="found-main"><b>${esc((inList(p) || {}).name || p.name || (p.needs_key || !p.u1 ? 'A printer' : 'Snapmaker U1'))}</b>
        <small>${esc(shortUrl(foundUrl(p)))}${p.where && p.where !== 'this network' ? ` · ${esc(p.where)}` : ''}</small>
        ${inList(p) ? '' : `<small class="${p.ok && !p.error ? 'is-ok' : 'is-warn'}">${esc(foundWords(p))}</small>`}</span>
      ${inList(p) ? '<span class="found-added">In your list</span>' : `<button class="btn small" type="button" data-add-found="${i}">${p.needs_key ? 'Sign in' : 'Add'}</button>`}</li>`
        )
        .join('') +
      (ready.length > 1
        ? `<li class="found"><button class="btn small primary" type="button" id="fleet-add-all">Add all ${ready.length}</button></li>`
        : '');

    qsa('[data-add-found]', list).forEach(b =>
      b.addEventListener('click', () => addFound([found[+b.dataset.addFound]], b))
    );
    if ($('fleet-add-all'))
      $('fleet-add-all').addEventListener('click', e => addFound(ready, e.currentTarget));
  }

  async function addFound(printers, btn) {
    const [first] = printers;
    if (first.needs_key) {
      $('fleet-add-url').value = shortUrl(foundUrl(first));
      askSignIn();
      return;
    }

    btn.disabled = true;
    btn.textContent = 'Adding…';
    for (const p of printers) await addOne({ url: foundUrl(p) });
    drawFound();
  }

  function askSignIn() {
    $('fleet-login').hidden = false;
    $('fleet-login').scrollIntoView({ block: 'nearest' });
    $('fleet-login-user').focus({ preventScroll: true });
  }

  // Adds one and says how it went: true, or the error that stopped it.
  async function addOne(target) {
    try {
      const p = await add(target);
      toast(
        p.already
          ? `That is ${p.name}, which is already in your list`
          : `${p.name} added, connecting to it now`,
        p.already ? 'info' : 'ok',
        5000
      );
      say('');
      $('fleet-login').hidden = true;
      // Somebody who adds their own printer wants to see it, not the demo ones.
      if (demoOn && !tourOn()) {
        $('demo-toggle').checked = false;
        $('demo-toggle').dispatchEvent(new Event('change'));
      }
      await load();
      settle();
      return true;
    } catch (e) {
      say(e.message || 'Could not add it. Try again.');
      if (e.needsKey) askSignIn();
      return e;
    }
  }

  // macOS 15 and newer ask before a program may use the home network, and
  // refuse everything until somebody presses Allow. Comes back once they did,
  // or when `waiting` says nobody waits for it any more.
  async function networkAllowed(waiting) {
    for (;;) {
      const r = await getJSON('/api/printers/network').catch(() => null);
      if (!r || !r.blocked || !waiting()) return;
      await new Promise(done => setTimeout(done, 1500));
    }
  }

  async function networkSettings() {
    const r = await postJSON('/api/printers/network', {});
    if (!r.ok || !r.body.opened)
      toast(
        r.body.error || "The Mac's settings didn't open. Look under Privacy & Security.",
        'bad'
      );
  }

  async function find(btn, wider) {
    const label = btn.textContent;
    const both = [$('fleet-find'), $('fleet-find-wider')];

    both.forEach(b => (b.disabled = true));
    btn.textContent = 'Looking…';
    $('fleet-find-note').textContent = wider
      ? "Looking on this computer's networks, the address ranges home routers often use and your Tailscale network: about 20 seconds."
      : 'Looking on your home network. This takes a few seconds.';
    const looking = $('fleet-find-note').textContent;
    await networkAllowed(() => {
      $('fleet-find-note').textContent =
        'Press Allow in the question from macOS. No question? Open System Settings, Privacy & Security, Local Network and switch on Deja Vu1. The search goes on by itself.';
      return $('fleet-find').offsetParent;
    });
    $('fleet-find-note').textContent = looking;
    const r = await postJSON('/api/printers/discover', { wider: !!wider });

    both.forEach(b => (b.disabled = false));
    btn.textContent = label;
    $('fleet-find-wider').hidden = false;
    found = r.ok ? r.body.printers || [] : [];
    drawFound();
    $('fleet-find-note').textContent = !r.ok
      ? r.body.error || "Couldn't look"
      : found.length === 1
        ? 'Found one printer.'
        : found.length
          ? `Found ${found.length} printers.`
          : r.body.wider
            ? 'Found nothing. Check that the printer is on. If it is on another network, type its address below, or see Away from home in Settings.'
            : 'Found nothing. Check that the printer is on. Look further tries a second router, a mesh and Tailscale, or type its address below.';
  }

  const typed = () => ({
    url: $('fleet-add-url').value.trim(),
    apiKey: $('fleet-add-key').value.trim(),
    name: $('fleet-add-name').value.trim()
  });

  // Runs with a button that says what it is doing.
  async function during(btn, words, run) {
    const label = btn.textContent;
    btn.disabled = true;
    btn.textContent = words;
    try {
      return await run();
    } finally {
      btn.disabled = false;
      btn.textContent = label;
    }
  }

  function init() {
    $('fleet-find').addEventListener('click', e => find(e.currentTarget));
    $('fleet-find-wider').addEventListener('click', e => find(e.currentTarget, true));

    $('fleet-registry').addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) return;
      const d = b.dataset;
      if (d.regRetry) retryPrinter(d.regRetry, b).then(load);
      else if (d.regDetails) toggleDetails(d.regDetails);
      else if (d.regRemove) remove(d.regRemove);
      else if (d.regEdit) {
        open.edit = d.regEdit;
        $('fleet-registry').innerHTML = '';
        draw();
        const p = wsState.registry.find(x => x.id === open.edit);
        $(p && p.needs_key ? 'reg-user' : 'reg-name').focus();
      } else if ('regCancel' in d) {
        open.edit = '';
        draw();
      }
    });
    // the same button on every screen that waits for a silent printer
    document.addEventListener('click', e => {
      const b = e.target.closest('[data-retry-printer]');
      if (b) retryPrinter(b.dataset.retryPrinter, b).then(load);
    });
    $('fleet-registry').addEventListener('submit', e => {
      e.preventDefault();
      save(e.target);
    });

    $('fleet-add-test').addEventListener('click', e =>
      during(e.currentTarget, 'Testing…', async () => {
        $('fleet-login').hidden = true;
        if (!typed().url) return say('Type the printer’s address first, like 192.168.1.50.');
        try {
          say(describe(await test(typed())), true);
        } catch (err) {
          say(err.message);
          if (err.needsKey) askSignIn();
        }
      })
    );

    $('fleet-login').addEventListener('submit', e => {
      e.preventDefault();
      during(qs('button', e.target), 'Signing in…', async () => {
        const done = await addOne({
          ...typed(),
          user: $('fleet-login-user').value,
          pass: $('fleet-login-pass').value
        });
        $('fleet-login-pass').value = '';
        if (done === true) clearForm();
        drawFound();
      });
    });

    // A printer that is off can be added with a second press. The first says
    // why there is no answer, because it is more often a typing mistake.
    const form = $('fleet-add-form'),
      submit = qs('[type=submit]', form);
    $('fleet-add-url').addEventListener('input', () => {
      form.dataset.failed = '';
      submit.textContent = 'Add printer';
    });
    form.addEventListener('submit', async e => {
      e.preventDefault();
      const target = typed();
      const anyway = form.dataset.failed === target.url;
      const done = await during(submit, 'Checking the address…', () =>
        addOne({ ...target, anyway })
      );

      if (done === true) clearForm();
      else if (!done.needsKey && !done.badAddress) {
        form.dataset.failed = target.url;
        submit.textContent = 'Add it anyway';
      }
      drawFound();
    });
  }

  function clearForm() {
    $('fleet-add-form').reset();
    $('fleet-add-form').dataset.failed = '';
    qs('#fleet-add-form [type=submit]').textContent = 'Add printer';
    qsa('#fleet-add-form details').forEach(d => (d.open = false));
  }

  return { add, change, hostOf, init, isSame, listed, load, networkAllowed, networkSettings };
})();
