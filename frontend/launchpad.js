// First-run setup and preferences. The profile stays in this browser.
'use strict';
(() => {
  const key = 'dejavu1.private-name',
    seenKey = 'dejavu1.setup-seen';

  // A phone that scanned the QR code (phone.js) joins a dashboard that is
  // already set up, so it skips setup.
  const viaPhoneLink = new URLSearchParams(location.search).has('pair');

  // store (app.js) falls back to the tab's memory when the browser blocks
  // saved settings; save() says whether it will last.
  const read = k => store.get(k) || '';

  const save = (k, v) => {
    if (v) return store.set(k, v);
    store.remove(k);
    return true;
  };

  const dialog = $('setup-dialog'),
    content = $('setup-content');
  let step = 0,
    mode = 'real',
    info = null,
    returnFocus = null,
    activeTarget = null,
    generation = 0;

  // The printer step: what was typed (kept when the step redraws), the printers
  // in the list, what the search found and what each found one is doing.
  const rows = new Map();
  let typedUrl = '',
    added = [],
    found = null,
    searching = false,
    renaming = '',
    renameText = null,
    askingMac = false,
    opensOn = '',
    lastConnect = Promise.resolve(),
    engine = null,
    engineWatch = 0,
    benchy = false,
    aiAfter = false;

  // Every step is full screen. What can wait (the slicing engine, an AI, the
  // tour, a window of its own, updates) is a card on the last one. A phone has
  // no code to scan and no computer settings, and gets the Home Screen step.
  const COMPUTER_STEPS = ['Welcome', 'Your printer', 'Make it yours', 'Your phone', 'Ready'];
  const PHONE_STEPS = ['Welcome', 'Your printer', 'Make it yours', 'Home Screen'];
  const onPhone = () =>
    matchMedia('(max-width: 720px)').matches && matchMedia('(pointer: coarse)').matches;
  let names = COMPUTER_STEPS;

  // The Language step comes first, but only if a language besides English is
  // installed and this browser hasn't chosen one (i18n.js). Choosing another
  // one saves it and reloads the page, which reopens setup in it.
  let installed = [];

  const loadLanguages = () =>
    (window.I18n && I18n.available ? I18n.available() : Promise.resolve([])).then(list => {
      installed = list;
      return list;
    });

  const wantsLanguage = () =>
    installed.length > 1 &&
    window.I18n &&
    I18n.canSave() &&
    !I18n.chosen() &&
    I18n.lang() !== 'pseudo';

  function suggestedLanguage() {
    const prefs = (
      navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language]
    ).filter(Boolean);
    for (const p of prefs) {
      const code = String(p).toLowerCase();
      const hit = installed.find(
        l =>
          l.code !== 'en' &&
          (l.code.toLowerCase() === code || l.code.toLowerCase() === code.split('-')[0])
      );
      if (hit) return hit;
      if (code.split('-')[0] === 'en') return null;
    }

    return null;
  }

  const languageLabel = l =>
    l.code === 'en' || l.native === l.name ? l.name : `${l.native} (${l.name})`;

  function greeting() {
    const name = read(key);
    $('private-greeting').textContent = name ? `Hello, ${name}` : 'Your Snapmaker U1 dashboard';
    $('private-name').value = name;
  }

  function clearHighlight() {
    if (activeTarget) activeTarget.classList.remove('setup-highlight');
    activeTarget = null;
  }

  function jump(tab, target) {
    clearHighlight();
    showTab(tab);
    const rail = window.Rail && Rail.shown() ? `#rail [data-dest="${Rail.destFor(tab)}"]` : null;
    const nav = matchMedia('(max-width:600px)').matches
      ? `#thumb-dock [data-tab="${tab}"]`
      : rail || `.navtab[data-tab="${tab}"]`;
    activeTarget = document.querySelector(target || nav);
    if (activeTarget) {
      activeTarget.classList.add('setup-highlight');
      activeTarget.scrollIntoView({ block: 'center', behavior: 'instant' });
    }
  }

  function finish() {
    generation++;
    save(seenKey, '1');
    clearHighlight();
    dialog.close();
    dialog.classList.remove('is-full');
    document.documentElement.classList.remove('setup-full-open');
    if (returnFocus) returnFocus.focus();
  }

  function setDemo(on) {
    if (tourOn()) return;
    $('demo-toggle').checked = on;
    $('demo-toggle').dispatchEvent(new Event('change'));
  }

  async function refreshInfo() {
    info = await Versions.refresh();
    renderDesktop();
  }

  // Since iOS 26 Safari keeps Share behind its three dots.
  const onIphone = 'In Safari, tap ⋯ and Share (or Share right away), then Add to Home Screen.';
  const onAndroid = 'In Chrome, open the menu (⋮) and tap Add to Home screen.';

  function homeScreenText() {
    const ua = navigator.userAgent;
    if (/iPhone|iPad/.test(ua)) return esc(onIphone);
    if (/Android/.test(ua)) return esc(onAndroid);
    return `<b>iPhone</b><br>${esc(onIphone)}<br><b>Android</b><br>${esc(onAndroid)}`;
  }

  const foundUrl = p => `http://${p.ip}:${p.port}`;
  const isAdded = p =>
    added.some(a => PrinterList.isSame(a, { url: foundUrl(p), serial: p.serial }));

  // One after another, so pressing Connect on three printers connects three.
  function connect(target) {
    const run = async () => {
      const printer = await PrinterList.add(target);
      if (added.some(a => a.id === printer.id)) return;
      added.push(printer);
      mode = 'real';
      if (demoOn) setDemo(false);
      await loadAddedPrinters();
      // The dashboard opens on the first one connected here.
      if (!opensOn) {
        opensOn = currentPrinter = printer.id;
        store.set(PRINTER_KEY, currentPrinter);
      }
      if (window.Workshop) Workshop.reconnect();
      refreshAll();
      firstReading(printer);
    };
    const mine = lastConnect.then(run);
    lastConnect = mine.catch(() => {});
    return mine;
  }

  // The first reading says more than "added": the bed's temperature, from the
  // printer in the room.
  async function firstReading(printer) {
    for (let i = 0; i < 12 && dialog.open; i++) {
      await new Promise(done => setTimeout(done, 700));
      const state = await getJSON(`/api/printer?printer=${encodeURIComponent(printer.id)}`).catch(
        () => null
      );
      const bed = state && state.bed_temperature;
      const now = bed && typeof bed === 'object' ? bed.current : bed;
      if (typeof now !== 'number') continue;
      printer.name = state.printer_name || printer.name;
      printer.reading = `the bed is at ${Math.round(now)} °C right now`;
      paintFound();
      return;
    }
  }

  // Connects the typed address. False, with the reason on screen, when it
  // can't. A printer that wants a sign-in joins the list, which asks for it.
  async function connectTyped() {
    const url = $('setup-url').value.trim(),
      btn = $('setup-test');

    if (!url) {
      tell('Type the printer’s address first. It is on the printer’s screen, like 192.168.1.50.');
      $('setup-url').focus();
      return false;
    }

    btn.disabled = true;
    tell('Testing the printer connection…');
    let failed = null;
    await connect({ url }).catch(e => {
      failed = e;
    });
    if (!$('setup-url')) return !failed;
    btn.disabled = false;
    if (failed && !failed.needsKey) {
      tell(failed.message || 'Could not connect. Check the address and try again.');
      $('setup-trouble').hidden = false;
      return false;
    }

    $('setup-url').value = typedUrl = '';
    $('setup-manual').open = false;
    tell('');
    if (failed) {
      const [host, port] = failed.url.replace(/^https?:\/\//, '').split(':');
      const row = { ip: host, port: port || 80, needs_key: true };
      found = (found || []).filter(p => p.ip !== host).concat(row);
      rowOf(row).ask = true;
    }
    paintFound();
    if (failed) focusSignIn();
    return !failed;
  }

  // The status line is under the address field, which can be below the fold.
  function tell(text) {
    const line = $('setup-status');
    line.textContent = text;
    if (text) line.scrollIntoView({ block: 'nearest' });
  }

  // Continue with an address typed but not connected yet connects it first, so
  // the address is not thrown away.
  const wantsConnect = () =>
    !tourOn() && mode === 'real' && !!$('setup-url') && !!$('setup-url').value.trim();
  let skipFor = '';

  function nameNext() {
    const next = $('setup-next'),
      last = step === names.length - 1;
    const skip =
      names[step] === 'Your printer' &&
      mode === 'real' &&
      !tourOn() &&
      !added.length &&
      !wantsConnect();
    next.textContent = last ? 'Finish setup' : skip ? 'Skip for now' : 'Continue';
    next.classList.toggle('primary', !skip);
  }

  // The strip names every step if that fits beside the title and Skip,
  // otherwise the numbers and the current step's name. The width depends on
  // the language, so it is measured.
  function fitSteps() {
    const strip = $('setup-steps');
    strip.classList.remove('is-compact');
    if (strip.scrollWidth > strip.clientWidth + 1) strip.classList.add('is-compact');
  }

  addEventListener('resize', () => {
    if (dialog.open && dialog.classList.contains('is-full')) fitSteps();
  });

  function render() {
    const view = ++generation;
    clearHighlight();
    if (!dialog.matches(':modal')) {
      dialog.close();
      dialog.showModal();
    }
    $('setup-step').textContent = `Step ${step + 1} of ${names.length} · ${names[step]}`;
    $('setup-steps').innerHTML = names
      .map(
        (n, i) =>
          `<li class="${i < step ? 'done' : i === step ? 'now' : ''}"${i === step ? ' aria-current="step"' : ''}><span>${esc(n)}</span></li>`
      )
      .join('');
    $('setup-back').hidden = step === 0;
    $('setup-skip').style.visibility = step === names.length - 1 ? 'hidden' : '';
    dialog.classList.add('is-full');
    fitSteps();
    document.documentElement.classList.add('setup-full-open');
    if (names[step] === 'Language') {
      const suggested = suggestedLanguage(),
        now = I18n.lang();
      content.innerHTML = `<h2 id="setup-title">Choose your language.</h2><p class="setup-lead">Deja Vu1 is available in more than one language. Pick the one you read best. Settings › Look changes it later.</p>
        <div class="setup-choices" role="group" aria-label="Language">${installed.map(l => `<button class="btn ${l.code === (suggested ? suggested.code : now) ? 'primary' : ''}" type="button" data-setup-lang="${esc(l.code)}" lang="${esc(l.code)}" translate="no" aria-pressed="${l.code === now}">${esc(languageLabel(l))}</button>`).join('')}</div>
        ${suggested ? `<p class="field-hint">Your browser is set to ${esc(suggested.name)}. Press ${esc(languageLabel(suggested))} to use it, or Continue to stay in English.</p>` : ''}
        <p class="field-hint">A new translation may have mistakes, and a text without one shows in English.</p>`;
      content.querySelectorAll('[data-setup-lang]').forEach(b => {
        b.onclick = () => {
          const code = b.dataset.setupLang;
          if (code === I18n.lang()) {
            I18n.choose(code);
            step++;
            render();
            return;
          }

          $('setup-status').textContent = '…';
          I18n.setLanguage(code);
        };
      });
    } else if (names[step] === 'Welcome') {
      renderWelcome();
    } else if (names[step] === 'Your printer') {
      renderPrinter();
    } else if (names[step] === 'Make it yours') {
      content.innerHTML = `<h2 id="setup-title">Make it yours.</h2>
        <p class="setup-lead">Pick a background and colours. Settings › Look has more.</p><div id="setup-backdrop"></div>`;
      if (typeof Backdrop !== 'undefined') Backdrop.picker($('setup-backdrop'));
    } else if (names[step] === 'Your phone') {
      content.innerHTML = `<h2 id="setup-title">Open it on your phone.</h2><p class="setup-lead">Point your phone’s camera at the code and tap the link. It needs the same Wi-Fi as this computer, no app store and no account.</p>
        <div id="setup-phone"></div>`;
      if (window.Phone) Phone.place($('setup-phone'));
    } else if (names[step] === 'Home Screen') {
      content.innerHTML = `<h2 id="setup-title">Keep it on your Home Screen.</h2>
        <p class="setup-lead">Then it opens like an app, without an app store or an account.</p>
        <div class="setup-ways"><div class="setup-way"><strong>Add it to your Home Screen</strong><span>${homeScreenText()}</span></div>
        ${tourCard()}</div>
        <p class="field-hint">Updates and the computer’s own settings are changed on the computer. Keep the computer awake and on the same Wi-Fi as this phone.</p>`;
      $('setup-guide').onclick = takeTour;
    } else {
      renderReady(view);
    }

    nameNext();
    $('setup-status').textContent = '';
    const title = $('setup-title');

    title.tabIndex = -1;
    title.focus({ preventScroll: true });
  }

  function renderWelcome() {
    const exp = window.DVTheme ? DVTheme.experience() : 'know';
    content.innerHTML = `<div class="setup-mark" aria-hidden="true">◉</div><h2 id="setup-title">Set up your U1 workspace.</h2>
      <p class="setup-lead">Deja Vu1 runs on this computer and watches your Snapmaker U1 over your home Wi-Fi. Setup takes about two minutes, and you can skip any step.</p>
      <label for="setup-name">What should we call you? <span class="field-hint">Optional</span></label>
      <input id="setup-name" type="text" maxlength="40" autocomplete="off" placeholder="Your name" value="${esc(read(key))}">
      <p class="field-hint">Kept only in this browser.</p>
      <p class="setup-ask" id="setup-exp-ask">How much help should the screens give?</p>
      <div class="setup-choices" role="group" aria-labelledby="setup-exp-ask"><button class="btn setup-pick" type="button" id="setup-exp-new" aria-pressed="${exp === 'new'}">New to 3D printing</button><button class="btn setup-pick" type="button" id="setup-exp-know" aria-pressed="${exp === 'know'}">I know my way around</button></div>`;
    $('setup-name').addEventListener('input', e => {
      $('setup-status').textContent = save(key, e.target.value.trim().slice(0, 40))
        ? ''
        : 'This browser is blocking saved settings, so your name is only kept until this tab closes.';
      greeting();
    });

    $('setup-name').addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        $('setup-next').click();
      }
    });
    ['new', 'know'].forEach(v => {
      $('setup-exp-' + v).onclick = () => {
        if (window.DVTheme) DVTheme.setExperience(v);
        ['new', 'know'].forEach(o => {
          $('setup-exp-' + o).setAttribute('aria-pressed', String(o === v));
        });
      };
    });
  }

  // The search starts by itself, and one press on a printer it finds connects
  // that printer. The address field opens when it finds none.
  function renderPrinter() {
    if (tourOn()) {
      content.innerHTML = `<h2 id="setup-title">Connect your U1.</h2><p class="setup-lead">On your own computer, Deja Vu1 looks for your printer here and connects it with one press.</p>
        <p class="setup-note">Not in the online demo. To connect a printer, run the download on your own computer.</p>`;
      return;
    }

    content.innerHTML = `<h2 id="setup-title">Connect your U1.</h2><p class="setup-lead">Connecting only reads from the printer: it doesn't start a print or change a setting. The firmware your U1 came with is fine.</p>
      <div id="setup-found" aria-live="polite"></div>
      <div class="setup-note" id="setup-trouble" hidden><strong>No answer yet? One of these is usually why.</strong>
        <ul><li>The printer is asleep, or still starting.</li>
        <li>It is on another network. The U1 joins 2.4 GHz Wi-Fi only, so it has to be on the same router as this computer and not on a guest network.</li>
        <li>LAN access is off. If the network settings on the printer's screen have a LAN switch, turn it on.</li>
        <li>A VPN on this computer sends the search somewhere else. Pause it and search again.</li></ul></div>
      <details class="setup-another" id="setup-manual" ${typedUrl ? 'open' : ''}><summary></summary>
      <div id="setup-connect">
        <label for="setup-url">Printer address</label>
        <div class="setup-address"><input id="setup-url" type="text" inputmode="url" autocapitalize="off" autocomplete="off" spellcheck="false" placeholder="192.168.1.50" value="${esc(typedUrl)}"><button class="btn" id="setup-test">Test and connect</button></div>
        <p class="field-hint">The printer's screen shows it under Settings, Wi-Fi. Type just the numbers; the app adds the rest.</p>
      </div></details>
      <p class="setup-demo-line" id="setup-demo-line">No printer nearby? <button class="btn small" id="setup-demo">Try the demo</button></p>`;
    paintFound();
    if (found && !found.length && !added.length) showTrouble();

    $('setup-demo').onclick = () => {
      mode = 'demo';
      setDemo(true);
      step++;
      render();
    };
    $('setup-url').addEventListener('input', e => {
      typedUrl = e.target.value;
      skipFor = '';
      nameNext();
    });
    $('setup-url').addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        connectTyped();
      }
    });
    $('setup-test').onclick = () => connectTyped();
    if (serverMissing()) return;
    if (found === null && !searching) search();
    PrinterList.listed().then(list => {
      list.forEach(p => {
        if (!added.some(a => a.id === p.id)) added.push(p);
      });
      paintFound();
    });
  }

  function showTrouble() {
    $('setup-trouble').hidden = false;
    $('setup-manual').open = true;
  }

  // What each found printer's row is doing: busy, the reason it failed, the
  // sign-in that was typed. Kept outside the page, which is drawn again when
  // another printer connects.
  const rowOf = p => {
    const key = foundUrl(p);
    if (!rows.has(key)) rows.set(key, {});
    return rows.get(key);
  };

  const canConnectNow = p => p.u1 && !p.needs_key && !rowOf(p).busy;

  function foundRow(p, several) {
    const row = rowOf(p),
      url = esc(foundUrl(p));
    const title =
      p.name || (p.u1 ? 'Snapmaker U1' : p.needs_key ? 'A printer' : 'A Klipper printer');
    const note = p.needs_key
      ? 'asks for a sign-in'
      : p.u1
        ? ''
        : 'not a U1, but it can be added too';
    const button = row.ask
      ? ''
      : `<button class="btn ${several || !p.u1 ? '' : 'primary'}" type="button" data-setup-found="${url}" aria-label="Connect ${esc(title)} at ${esc(p.ip)}" ${row.busy ? 'disabled' : ''}>${row.busy ? 'Connecting…' : row.error ? 'Try again' : 'Connect'}</button>`;

    return `<div class="setup-printer"><div><strong>${esc(title)}</strong><span>${esc(p.ip)}${note ? ` · <i>${note}</i>` : ''}</span>${row.error ? `<span class="setup-why" role="alert">${esc(row.error)}</span>` : ''}</div>${button}
      ${
        row.ask
          ? `<form class="setup-signin" data-setup-signin="${url}">
        <p class="field-hint">Use the username and password from the printer's web page. Only its key is kept, not the password.</p>
        <label for="setup-user">Username</label><input id="setup-user" type="text" autocomplete="username" autocapitalize="off" spellcheck="false" placeholder="admin" value="${esc(row.user || '')}">
        <label for="setup-pass">Password</label><input id="setup-pass" type="password" autocomplete="current-password" value="${esc(row.pass || '')}">
        <details class="setup-key-more" ${row.key ? 'open' : ''}><summary>I have an API key instead</summary>
        <label for="setup-key">API key</label><input id="setup-key" type="password" autocomplete="off" value="${esc(row.key || '')}"></details>
        <button class="btn primary" type="submit" ${row.busy ? 'disabled' : ''}>${row.busy ? 'Signing in…' : 'Sign in and connect'}</button></form>`
          : ''
      }</div>`;
  }

  function addedRow(p) {
    const name =
      renaming === p.id
        ? `<input class="setup-rename" id="setup-rename" type="text" maxlength="40" autocomplete="off" aria-label="Name of this printer" value="${esc(renameText === null ? p.name : renameText)}">`
        : `<strong>${esc(p.name)}</strong>`;
    return `<div class="setup-printer is-added"><span class="setup-tick" aria-hidden="true">✓</span><div>${name}<span data-setup-added="${esc(p.id)}">${esc(PrinterList.hostOf(p.url))}${p.reading ? ` · <i>${esc(p.reading)}</i>` : ''}</span></div>${renaming === p.id ? '' : `<button class="btn small" type="button" data-setup-rename="${esc(p.id)}" aria-label="Rename ${esc(p.name)}">Rename</button>`}</div>`;
  }

  function paintFound() {
    const box = $('setup-found');
    if (!box) return;
    const rest = (found || []).filter(p => !isAdded(p));
    const ready = rest.filter(canConnectNow);
    const none = found && !found.length;
    const again = askingMac
      ? `<div class="setup-printer is-looking"><span class="setup-spin" aria-hidden="true"></span><div><strong>Press Allow in the question from macOS.</strong><span>It asks whether Deja Vu1 may find devices on your local networks, which is how it reaches your printer. The search goes on by itself.</span><span>No question on your screen? Switch on Deja Vu1 under Local Network in the Mac's settings.</span><button class="btn small" type="button" id="setup-network">Open that setting</button></div></div>`
      : searching
        ? `<div class="setup-printer is-looking"><span class="setup-spin" aria-hidden="true"></span><div><strong>Looking on your home network…</strong><span>${none ? 'Nearby address ranges too this time, so it takes about 20 seconds.' : 'This takes a few seconds.'}</span></div></div>`
        : `<div class="setup-search">${ready.length > 1 ? `<button class="btn primary" type="button" id="setup-all">${ready.length === 2 ? 'Connect both U1s' : `Connect all ${ready.length} U1s`}</button>` : ''}<button class="btn ${ready.length > 1 ? '' : 'small'}" type="button" id="setup-find">Search again</button></div>`;

    // A reading that arrives draws the list again. What somebody is typing stays, with its cursor.
    const field = box.contains(document.activeElement) ? document.activeElement : null;
    const cursor = field && field.value !== undefined && [field.selectionStart, field.selectionEnd];
    if ($('setup-rename')) {
      renameText = $('setup-rename').value;
      $('setup-rename').onblur = null;
    }

    box.innerHTML =
      added.map(addedRow).join('') + rest.map(p => foundRow(p, ready.length > 1)).join('') + again;
    if (field && field.id && $(field.id)) {
      $(field.id).focus();
      if ($(field.id).setSelectionRange) $(field.id).setSelectionRange(...cursor);
    }

    box.querySelectorAll('[data-setup-found]').forEach(b => {
      b.onclick = () => connectFound(rest.find(p => foundUrl(p) === b.dataset.setupFound));
    });
    const signIn = box.querySelector('[data-setup-signin]');
    if (signIn) {
      const p = rest.find(x => foundUrl(x) === signIn.dataset.setupSignin);
      signIn.oninput = () =>
        Object.assign(rowOf(p), {
          user: $('setup-user').value,
          pass: $('setup-pass').value,
          key: $('setup-key').value
        });
      signIn.onsubmit = e => {
        e.preventDefault();
        connectFound(p);
      };
    }
    box.querySelectorAll('[data-setup-rename]').forEach(b => {
      b.onclick = () => {
        renaming = b.dataset.setupRename;
        renameText = null;
        paintFound();
        $('setup-rename').select();
      };
    });
    if ($('setup-rename')) bindRename($('setup-rename'));
    if ($('setup-all'))
      $('setup-all').onclick = () => {
        ready.forEach(connectFound);
      };
    if ($('setup-find')) $('setup-find').onclick = () => search(none);
    if ($('setup-network')) $('setup-network').onclick = PrinterList.networkSettings;

    if (added.length || askingMac) $('setup-trouble').hidden = true;
    $('setup-demo-line').hidden = added.length > 0;
    $('setup-manual').querySelector('summary').textContent = added.length
      ? 'Add another printer by its address'
      : 'Type the address instead';
    nameNext();
  }

  async function connectFound(p) {
    const row = rowOf(p);
    if (row.busy) return;

    // One sign-in at a time: another row's half-typed one closes.
    if (p.needs_key && !row.ask) {
      rows.forEach(r => {
        r.ask = false;
      });
      row.ask = true;
      row.error = '';
      paintFound();
      focusSignIn();
      return;
    }

    row.busy = true;
    row.error = '';
    paintFound();
    try {
      await connect({ url: foundUrl(p), apiKey: row.key, user: row.user, pass: row.pass });
      rows.delete(foundUrl(p));
    } catch (e) {
      row.error = e.message || 'Could not connect. Try again.';
      row.pass = '';
      if (e.needsKey) p.needs_key = row.ask = true;
    }
    row.busy = false;
    paintFound();
    if (row.ask && row.error) $('setup-pass').focus();
  }

  function focusSignIn() {
    const form = content.querySelector('.setup-signin');
    if (!form) return;
    $('setup-user').focus({ preventScroll: true });
    form.scrollIntoView({ block: 'nearest' });
  }

  // Enter or leaving the field saves the name, Escape keeps the old one.
  function bindRename(input) {
    const p = added.find(a => a.id === renaming);

    const close = async keep => {
      if (renaming !== p.id) return;
      renaming = '';
      const name = input.value.trim();
      if (keep && name && name !== p.name) {
        const r = await PrinterList.change(p.id, { name });
        if (r.ok) p.name = r.body.name;
        else tell(r.body.error || 'The name could not be saved.');
        loadAddedPrinters();
      }
      paintFound();
    };

    input.onblur = () => close(true);
    input.onkeydown = e => {
      if (e.key !== 'Enter' && e.key !== 'Escape') return;
      e.preventDefault();
      e.stopPropagation();
      close(e.key === 'Enter');
    };
  }

  // A second search after an empty one also tries the address ranges of nearby
  // routers.
  async function search(wider) {
    const here = () => dialog.open && names[step] === 'Your printer' && $('setup-found');
    searching = true;
    paintFound();
    await PrinterList.networkAllowed(() => {
      askingMac = !!here();
      if (askingMac) paintFound();
      return askingMac;
    });
    askingMac = false;
    if (!here()) {
      searching = false;
      return;
    }
    paintFound();
    let problem = '';
    try {
      const r = await postJSON('/api/printers/discover', { wider: !!wider });
      if (!r.ok) throw new Error(r.body.error);
      found = r.body.printers || [];
    } catch (e) {
      found = found || [];
      problem = e.message || 'Could not search. Try entering the address yourself.';
    }

    searching = false;
    if (names[step] !== 'Your printer' || !$('setup-found')) return;
    paintFound();
    if (!found.length && !added.length) showTrouble();
    if (problem) tell(problem);
  }

  const tourCard = () =>
    `<div class="setup-way"><strong>Take the quick tour.</strong><span>${Guide.count()} stops, about a minute, on the real dashboard. It doesn't move or start a printer.</span><button class="btn" id="setup-guide">Start the tour</button></div>`;

  // Guide.js runs the tour over the dashboard and comes back to this step.
  function takeTour() {
    generation++;
    clearHighlight();
    dialog.close();
    dialog.classList.remove('is-full');
    document.documentElement.classList.remove('setup-full-open');
    Guide.everything({
      onEnd: () => {
        dialog.showModal();
        render();
      }
    });
  }

  // Where to find it tomorrow, which is what people ask first.
  function openAgain() {
    const icon = (info && info.icon) || {};
    if (tourOn() || serverMissing())
      return 'On your own computer, this page says where its icon is.';
    if (icon.on && icon.kind === 'windows')
      return 'Next time, open Deja Vu1 from the Start menu. It stops a few minutes after its last page closes and never starts with the computer.';
    if (icon.on && icon.kind === 'mac')
      return 'Next time, open Deja Vu1 from the Applications folder in your home folder. It stops a few minutes after its last page closes and never starts with the computer.';
    if (icon.on)
      return 'Next time, open Deja Vu1 from your app menu. It stops a few minutes after its last page closes and never starts with the computer.';
    return 'Next time, double-click the start file in your Deja Vu1 folder. It stops a few minutes after its last page closes and never starts with the computer.';
  }

  function renderReady(view) {
    const off = tourOn() || serverMissing();
    content.innerHTML = `<h2 id="setup-title">You're ready.</h2><p class="setup-lead" id="setup-again">${esc(openAgain())}</p>
      <h3 class="setup-extras">If you want more now</h3>
      <div class="setup-ways">
        ${tourCard()}
        <div class="setup-way"><strong>Turn models into prints.</strong><div id="setup-engine" aria-live="polite"></div>
          ${off ? '' : `<label class="setup-check" id="setup-sample" hidden><input type="checkbox" id="setup-benchy" ${benchy ? 'checked' : ''}> Open the sample 3DBenchy in the Slicer when I finish</label>`}</div>
        <div class="setup-way"><strong>An AI of your own, if you want one.</strong><span>It can explain errors in plain words, watch a print through the camera and answer questions. Deja Vu1 works fully without one.</span><button class="btn" type="button" id="setup-ai" ${off ? 'disabled' : ''}>Set up an AI after this</button></div>
        <div class="setup-way"><strong>A window of its own.</strong><span id="setup-desktop-note"></span><button class="btn" type="button" id="setup-own"></button></div>
      </div>
      <label class="setup-check setup-updates"><input type="checkbox" id="setup-auto" ${info && info.automatic ? 'checked' : ''} ${off ? 'disabled' : ''}> Look for updates by itself</label>`;
    $('setup-guide').onclick = takeTour;
    paintOwnWindow();

    const chooseAI = () => {
      $('setup-ai').textContent = 'The AI screen opens when you finish';
      $('setup-ai').disabled = true;
    };

    $('setup-ai').onclick = () => {
      aiAfter = true;
      chooseAI();
    };
    if (aiAfter) chooseAI();
    if ($('setup-benchy'))
      $('setup-benchy').onchange = e => {
        benchy = e.target.checked;
      };

    $('setup-auto').onchange = async e => {
      const r = await postJSON('/api/app/updates/settings', { automatic: e.target.checked });
      if (!r.ok) {
        e.target.checked = !e.target.checked;
        $('setup-status').textContent = r.body.error || 'Could not save that.';
      } else {
        info = { ...info, ...r.body };
        Versions.refresh();
      }
    };
    renderEngine(view);
  }

  // One way to a window of its own: the browser's install when it offers one,
  // else the launcher's app window, else where the browser's menu has it.
  function paintOwnWindow() {
    const note = $('setup-desktop-note'),
      btn = $('setup-own');
    if (!btn || btn.disabled) return;
    const asWindow = info && info.desktop && info.desktop.window_browser;
    const ready = !tourOn() && !serverMissing() && !standalone() && !!(installEvent || asWindow);

    note.textContent = ready ? 'It opens like an app, without tabs.' : installHelp();
    btn.hidden = !ready;
    btn.textContent = installEvent ? 'Install Deja Vu1' : 'Use an app window';
    btn.onclick = async () => {
      if (installEvent) return install(note);
      btn.disabled = true;
      if (!(await saveWindow('window', note))) btn.disabled = false;
    };
  }

  // The slicing engine card: what is on this computer, and one press to
  // install Snapmaker's engine. The install goes on after setup closes, and
  // shows on the Slicer's engine card too.
  async function renderEngine(view) {
    if (tourOn() || serverMissing()) {
      $('setup-engine').innerHTML =
        `<span>On your own computer, Deja Vu1 installs Snapmaker’s official slicing engine for you here, so models turn into prints without a second app.</span>`;
      return;
    }
    $('setup-engine').innerHTML = `<p class="field-hint">Checking this computer…</p>`;
    try {
      engine = await getJSON('/api/slicer/engine');
    } catch (e) {
      engine = { error: e.message || 'The engine could not be checked.' };
    }

    if (view !== generation) return;
    paintEngineStep(view);
  }

  function paintEngineStep(view) {
    const box = $('setup-engine'),
      e = engine || {};
    if (!box || view !== generation) return;
    const job = e.job,
      running = job && job.state === 'running',
      inst = e.installed;
    let html;

    if (e.error)
      html = `<p class="setup-note">${esc(e.error)} The Slicer can install it later.</p>`;
    else if (running) {
      const pct = Math.round((job.progress || 0) * 100);
      html = `<p class="setup-note">Installing… ${pct}%. You can carry on: it keeps going, and the Slicer says when it is ready.</p><div class="sl-bar" role="progressbar" aria-label="Engine install" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i></div>`;
    } else if (inst)
      html = `<p class="setup-note">Ready: ${esc(inst.app || 'Snapmaker Orca')} ${esc(inst.engine_version || inst.version || '')} is installed and checked.</p>`;
    else if (e.own)
      html = `<p class="setup-note">Ready: Deja Vu1 uses the ${esc(e.own.name)} already on this computer, so there is nothing to install.</p><p class="field-hint">${esc(e.own.path)}</p>`;
    else if (!e.supported)
      html = `<p class="setup-note">${esc(e.reason || 'Deja Vu1 cannot install the engine on this computer.')} In the Slicer, “Use my own Snapmaker Orca” points it at a copy you installed yourself.</p>`;
    else {
      const failed =
        job && job.state === 'failed'
          ? `<p class="setup-note" role="alert">${esc(job.error)}</p>`
          : '';
      html = `${failed}<div class="setup-choices"><button class="btn" type="button" id="setup-engine-go">${(e.offer || {}).size_words ? `Install the engine (${esc(e.offer.size_words)})` : 'Install the engine'}</button></div>
        <p class="field-hint">Snapmaker’s own engine, checked before it runs. The Slicer offers it later too.</p>`;
    }

    box.innerHTML = html;
    if ($('setup-sample')) $('setup-sample').hidden = !(running || inst || e.own);
    const go = $('setup-engine-go');

    if (go)
      go.onclick = async () => {
        go.disabled = true;
        go.textContent = 'Starting…';
        const r = await postJSON('/api/slicer/engine/install', {});
        if (view !== generation) return;
        if (!r.ok) {
          engine = {
            ...engine,
            job: { state: 'failed', error: r.body.error || 'The install could not start.' }
          };
          paintEngineStep(view);
          return;
        }

        engine = r.body;
        paintEngineStep(view);
        watchEngine(view);
        if (window.Activity) Activity.refresh();
      };

    if (running) watchEngine(view);
  }

  function watchEngine(view) {
    if (engineWatch) return;
    engineWatch = setInterval(async () => {
      if (view !== generation || !dialog.open) {
        clearInterval(engineWatch);
        engineWatch = 0;
        return;
      }

      const next = await getJSON('/api/slicer/engine').catch(() => null);
      if (!next || view !== generation) return;
      engine = next;
      paintEngineStep(view);
      if (!(next.job && next.job.state === 'running')) {
        clearInterval(engineWatch);
        engineWatch = 0;
      }
    }, 1000);
  }

  // What the last step asked for, once setup has closed: the sample Benchy on
  // the Slicer's plate, AI settings.
  async function afterSetup() {
    if (aiAfter && !tourOn()) {
      showTab('ai');
      return;
    }
    if (!benchy || tourOn() || serverMissing() || !window.Slicer || onPhone()) return;
    try {
      const list = (await getJSON('/api/files')).files || [];
      if (!list.some(f => f.name === '3dbenchy.stl'))
        await postJSON('/api/files/samples', { name: '3dbenchy.stl' });
      await Slicer.open('3dbenchy.stl');
    } catch (e) {
      toast(`The sample could not be opened: ${e.message || e}`, 'warn');
    }
  }

  function open(at) {
    returnFocus = document.activeElement;
    mode = tourOn() ? 'demo' : 'real';
    names = (onPhone() ? PHONE_STEPS : COMPUTER_STEPS).slice();
    if (wantsLanguage()) names.unshift('Language');
    step = Math.max(0, names.indexOf(at));
    typedUrl = '';
    added = [];
    found = null;
    renaming = opensOn = '';
    rows.clear();
    skipFor = '';
    aiAfter = false;
    benchy = false;
    dialog.showModal();
    render();
    refreshInfo();
  }

  $('setup-replay').onclick = () => open();

  // The two ways out of an empty page (EMPTY in app-shell.js).
  document.addEventListener('click', e => {
    if (e.target.closest('[data-connect-printer]')) open('Your printer');
    else if (e.target.closest('[data-try-demo]')) setDemo(true);
  });
  $('setup-skip').onclick = finish;

  $('setup-next').onclick = async () => {
    const next = $('setup-next');
    if (names[step] === 'Your printer' && wantsConnect()) {
      const typed = $('setup-url').value.trim();

      // A second Continue for an address that did not connect moves on: the
      // printer can be added later.
      if (typed !== skipFor) {
        next.disabled = true;
        const ok = await connectTyped();
        next.disabled = false;
        if (!ok && wantsConnect()) {
          skipFor = typed;
          tell(
            `${$('setup-status').textContent} Press Continue again to skip this and add the printer later in Printer › All printers.`
          );
        }

        // Connected: this step now shows the printer, and the next press goes on.
        return;
      }
    }

    // The same for a sign-in that was filled in and not sent.
    const signingIn =
      names[step] === 'Your printer' &&
      (found || []).find(p => !isAdded(p) && rowOf(p).ask && (rowOf(p).pass || rowOf(p).key));
    if (signingIn) {
      connectFound(signingIn);
      return;
    }

    if (names[step] === 'Language' && window.I18n && !I18n.chosen()) I18n.choose(I18n.lang());
    if (step === names.length - 1) {
      const last = names[step] === 'Ready';
      finish();
      if (last) afterSetup();
    } else {
      step++;
      render();
    }
  };

  $('setup-back').onclick = () => {
    step = Math.max(0, step - 1);
    render();
  };
  dialog.addEventListener('cancel', e => {
    e.preventDefault();
    finish();
  });

  // However the sheet closes, the page behind it must come back (full-screen
  // setup hides it).
  dialog.addEventListener('close', () => {
    if (!dialog.open) {
      dialog.classList.remove('is-full');
      document.documentElement.classList.remove('setup-full-open');
    }
  });

  $('private-name').addEventListener('input', e => {
    save(key, e.target.value.trim().slice(0, 40));
    $('private-greeting').textContent = e.target.value.trim()
      ? `Hello, ${e.target.value.trim()}`
      : 'Your Snapmaker U1 dashboard';
  });

  $('private-delete').onclick = () => {
    save(key, '');
    greeting();
    toast('Name deleted from this browser', 'ok');
  };

  // Two ways out of the browser tab: install the dashboard as an app (Chrome
  // and Edge offer this on http://localhost), or let the launcher open an app
  // window (backend/desktop.py).
  let installEvent = null;

  addEventListener('beforeinstallprompt', e => {
    e.preventDefault();
    installEvent = e;
    renderDesktop();
  });
  addEventListener('appinstalled', () => {
    installEvent = null;
    toast(
      'Deja Vu1 is installed. Open it from the Start menu, the Dock or your desktop.',
      'ok',
      7000
    );
    renderDesktop();
  });

  const standalone = () =>
    matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

  function browserName() {
    const ua = navigator.userAgent;
    if (/Edg\//.test(ua)) return 'Edge';
    if (/Firefox\//.test(ua)) return 'Firefox';
    if (/Chrome\//.test(ua) && !/OPR\//.test(ua)) return 'Chrome';
    if (/Safari\//.test(ua)) return 'Safari';
    return '';
  }

  function installHelp() {
    if (tourOn() || serverMissing())
      return 'Not in the online demo. Run Deja Vu1 on your computer, then install that copy.';
    if (standalone()) return 'You are using the installed app right now.';
    if (!window.isSecureContext)
      return `Install it on the computer that runs Deja Vu1, at ${localAddress()}. On a phone, open More → Install app.`;
    if (installEvent) return 'Your browser is ready: press Install Deja Vu1.';

    return (
      {
        Edge: 'In Edge: the app icon at the right of the address bar, or the menu (…) → Apps → Install this site as an app.',
        Chrome:
          'In Chrome: the install icon at the right of the address bar, or the menu (⋮) → Cast, save and share → Install page as app.',
        Safari: 'In Safari on macOS Sonoma or newer: File → Add to Dock.',
        Firefox: `Firefox cannot install websites as apps. Choose “In its own app window” below, which uses Edge or Chrome, or open ${localAddress()} in one of those.`
      }[browserName()] ||
      'Look in your browser’s menu for Install or Add to Dock. The wording varies between browsers and versions.'
    );
  }

  async function install(note) {
    if (installEvent) {
      const ev = installEvent;
      installEvent = null;
      ev.prompt();
      const choice = await ev.userChoice.catch(() => null);
      if (choice && choice.outcome !== 'accepted') installEvent = ev;
    } else {
      (note || $('da-install-note')).textContent = installHelp();
      toast(installHelp(), 'info', 8000);
    }

    renderDesktop();
  }

  async function saveWindow(mode, note) {
    const r = await postJSON('/api/app/desktop', { open_as: mode });
    if (!r.ok) {
      toast(r.body.error || 'Could not save that choice', 'bad');
      return;
    }
    if (info) info.desktop = r.body;
    const msg =
      mode === 'window'
        ? r.body.window_browser
          ? `Next time you start the launcher, Deja Vu1 opens in its own ${r.body.window_browser} app window.`
          : 'Saved, but neither Edge nor Chrome was found on this computer, so the launcher will open a normal browser tab.'
        : mode === 'none'
          ? `Next time, the launcher opens nothing. Open ${localAddress()} or the installed app yourself.`
          : 'Next time, the launcher opens a browser tab.';
    if (note) note.textContent = msg;
    toast(msg, 'ok', 7000);
    renderDesktop();
    return true;
  }

  function renderDesktop() {
    paintOwnWindow();
    const btn = $('da-install'),
      offline = tourOn() || serverMissing();
    btn.disabled = offline || standalone();
    btn.textContent = standalone() ? 'Installed · in use now' : 'Install Deja Vu1';
    $('da-install-note').textContent = installHelp();
    const d = info && info.desktop;

    document.querySelectorAll('#da-modes input').forEach(r => {
      r.disabled = offline || !d;
      r.checked = !!d && r.value === d.open_as;
    });
    $('da-window-note').textContent = offline
      ? 'Belongs to the copy on your own computer.'
      : !d
        ? 'Loading…'
        : d.window_browser
          ? `The app window uses ${d.window_browser}, found on this computer. Applies the next time you start the launcher.`
          : 'Neither Edge nor Chrome was found on this computer, so an app window would open as a normal tab.';
    $('da-autostart-note').textContent = offline
      ? 'Belongs to the copy on your own computer.'
      : stopWords(info && info.idle_stop);
  }

  // When this copy stops, or why it is still running.
  function stopWords(s) {
    if (!s) return "Deja Vu1 stops when it hasn't been used for a while.";
    if (!s.started_by_launcher)
      return 'This copy was started by hand (python3 backend/app.py), so it runs until its window closes.';
    const n = s.minutes;

    if (s.busy && s.busy.length) {
      const what = s.busy.join(', ');
      return n === 1
        ? `Still running for ${what}; it stops by itself 1 minute after that ends and no page is open.`
        : `Still running for ${what}; it stops by itself ${n} minutes after that ends and no page is open.`;
    }

    if (s.stops_in_seconds != null) {
      const left = Math.max(1, Math.round(s.stops_in_seconds / 60));
      return left === 1
        ? 'No page is open, so it stops by itself in about a minute.'
        : `No page is open, so it stops by itself in about ${left} minutes.`;
    }

    return n === 1
      ? 'It stops by itself 1 minute after its last page closes.'
      : `It stops by itself ${n} minutes after its last page closes.`;
  }

  $('da-install').onclick = () => install();
  $('da-modes').addEventListener('change', e => {
    if (e.target.name === 'da-mode') saveWindow(e.target.value, $('da-window-note'));
  });
  $('guide-replay').onclick = () => Guide.everything();
  window.DesktopApp = { install, help: installHelp, canPrompt: () => !!installEvent, standalone };

  // A message with one button after the first real connection, shown once. Not
  // on a phone, in the demo, or when the app is installed or the launcher
  // opens its own window. Settings, Updates has the same.
  const OFFER_KEY = 'dejavu1.desktopOffer';

  const offerBusy = () =>
    !!document.querySelector('#setup-dialog[open]') ||
    document.documentElement.classList.contains('guide-open');

  function offerDesktop(tries) {
    if (
      read(OFFER_KEY) ||
      tourOn() ||
      serverMissing() ||
      standalone() ||
      matchMedia('(max-width: 720px)').matches
    )
      return;

    const d = info && info.desktop;
    if (d && d.open_as === 'window') return;
    if (offerBusy()) {
      if ((tries || 0) < 6) setTimeout(() => offerDesktop((tries || 0) + 1), 10000);
      return;
    }
    save(OFFER_KEY, '1');

    // Where the browser can install it straight away, the one button does
    // that; elsewhere it shows the Desktop app settings.
    const ready = !!installEvent;

    toast(
      ready
        ? 'Deja Vu1 can be installed as an app: its own window and an icon, same dashboard.'
        : 'Deja Vu1 can open in its own window instead of a browser tab.',
      'info',
      15000,
      {
        action: ready
          ? { label: 'Install', run: () => install() }
          : {
              label: 'See how',
              run: () => {
                location.hash = '#/settings';
                setTimeout(() => window.Settings && Settings.search('desktop app'), 400);
              }
            }
      }
    );
  }

  const connNow = $('conn');

  if (connNow) {
    new MutationObserver(() => {
      if (connNow.classList.contains('is-live') && !connNow.classList.contains('is-demo'))
        setTimeout(() => offerDesktop(0), 8000);
    }).observe(connNow, { attributes: true, attributeFilter: ['class'] });
  }

  addEventListener('beforeinstallprompt', () => window.Phone && Phone.refreshInstall());

  // The search box lives in finder.js.
  let cameraRun = 0,
    cameraURL = null,
    cameraTimer = null;

  function stopStock() {
    cameraRun++;
    clearTimeout(cameraTimer);
    if (cameraURL) URL.revokeObjectURL(cameraURL);
    cameraURL = null;
    $('stock-camera-image').hidden = true;
    $('stock-camera-image').removeAttribute('src');
    $('stock-camera-start').hidden = false;
    $('stock-camera-stop').hidden = true;
  }

  $('stock-camera-stop').onclick = () => {
    stopStock();
    $('stock-camera-status').textContent =
      'Stopped. The printer camera connection closes after it is idle.';
  };

  $('stock-camera-start').onclick = () => {
    if (tourOn()) {
      stopStock();
      $('stock-camera-status').textContent =
        'Not in the online demo. The app shows your printer’s camera here.';
      return;
    }

    stopStock();
    const run = cameraRun,
      printer = currentPrinter;

    $('stock-camera-start').hidden = true;
    $('stock-camera-stop').hidden = false;

    async function frame() {
      if (run !== cameraRun) return;
      if (printer !== currentPrinter || document.hidden || $('tab-control').hidden) {
        stopStock();
        return;
      }
      try {
        $('stock-camera-status').textContent = demoOn
          ? 'Demo illustration · not a camera photo'
          : 'Requesting a new camera picture…';
        const response = await fetch(api('/api/camera/snapshot?t=' + Date.now()));

        if (!response.ok || (response.headers.get('Content-Type') || '').includes('json')) {
          const d = await response.json();
          throw new Error(d.error || 'No printer connected. Connect your U1 or choose demo data.');
        }
        const blob = await response.blob();
        if (run !== cameraRun) return;
        if (cameraURL) URL.revokeObjectURL(cameraURL);
        cameraURL = URL.createObjectURL(blob);
        $('stock-camera-image').src = cameraURL;
        $('stock-camera-image').hidden = false;
        $('stock-camera-status').textContent = blob.type.includes('svg')
          ? 'Demo illustration · not a camera photo'
          : 'Picture received from the selected printer';
        cameraTimer = setTimeout(frame, 1500);
      } catch (e) {
        stopStock();
        $('stock-camera-status').textContent =
          e.message || 'The camera did not answer. Check the printer and try again.';
      }
    }

    frame();
  };

  greeting();

  // versions.js loads after this file, so wait until every script has run.
  const allLoaded = new Promise(r =>
    document.readyState === 'loading'
      ? addEventListener('DOMContentLoaded', r, { once: true })
      : r()
  );

  Promise.all([serverReady(), allLoaded, loadLanguages()]).then(async () => {
    await Versions.ready;
    info = Versions.info();
    renderDesktop();
    if (viaPhoneLink) save(seenKey, '1');
    else if (!read(seenKey) && !tourOn() && !new URLSearchParams(location.search).has('demo'))
      open();
  });

  if ('serviceWorker' in navigator && window.isSecureContext)
    navigator.serviceWorker.register('sw.js').catch(() => {});
})();
