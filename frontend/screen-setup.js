/* screen-setup.js: the Printer screen place in the sidebar. It puts Deja Vu1's screen on a U1 in a few steps that tick
 * themselves green: the printer answers, Root Access is on, this copy has the screen files, the password. One button then
 * copies the screen over and starts it, with a bar that follows the real bytes and the printer's own steps.
 *
 * The server side is backend/screen_setup.py (GET /api/printer-screen, GET /api/printer-screen/job,
 * POST /api/printer-screen/run and /forget-key). The password lives in the box on this page and in the one request that
 * starts a step; nothing here saves it. In the online demo and with demo data on, the steps run as a practice that sends
 * nothing anywhere. Nothing runs until the place is opened: no request at start-up.
 *
 * The page has three places to be in (data-mode on #tab-screen): on the computer Deja Vu1 runs on (the steps and the one
 * button), on the printer itself (the copy the printer serves: a box of real controls, no steps, no password) and on
 * another device (nothing to set up from there, but watching the screen and its log work). Where the printer and a
 * computer are both involved the page names the one that matters; it never says the printer needs a computer to run.
 */
window.ScreenSetup = (() => {
  const DISMISS_KEY = 'dejavu1.screen.prompt';
  const RECHECK_MS = 4000;
  const POLL_MS = 700;
  let opened = false;
  let status = null;
  let job = null;
  let lastMode = '';
  let recheck = 0;
  let poll = 0;
  let typing = 0;
  let practice = null;
  let here = null; // GET /api/on-printer on the printer's own copy: which screen, what a restart does, why
  let hereBusy = false;
  let offerAsked = false;
  const el = id => document.getElementById(id);
  const t = s => (window.I18n ? I18n.t(s) : s);

  const isDemo = () =>
    (typeof demoOn !== 'undefined' && demoOn) ||
    document.documentElement.classList.contains('is-tour');

  const visible = () => !el('tab-screen')?.hidden && document.visibilityState === 'visible';

  /* ---- the four steps ------------------------------------------------------------------------------------------ */
  function mark(id, state, words) {
    const step = el(id);
    if (!step) return;
    step.dataset.state = state;
    const say = step.querySelector('.ps-say');
    if (say && words !== undefined) say.textContent = words;
  }

  const ready = () =>
    !!status &&
    status.printer &&
    status.root_access &&
    status.files &&
    status.ssh &&
    !status.bad_address;

  function modeOf(s) {
    if (s.on_printer) return 'printer';
    if (s.this_computer === false) return 'other';
    return 'computer';
  }

  /* Deja Vu1 was put on this printer before, and its own page no longer answers there: a restart without the start-up
   * file or a firmware update took it off again. Only said when that page was put there (the phone page is optional). */
  const lostIt = s =>
    !!(
      s.last &&
      s.phone_page === false &&
      s.printer &&
      s.last.phone &&
      (/^Deja Vu1/.test(s.last.now || '') || /^Deja Vu1/.test(s.last.after || ''))
    );

  function paint() {
    if (!opened) return;
    const s = status || {};
    const mode = status ? modeOf(s) : 'wait';

    el('tab-screen').dataset.mode = mode;
    const running = job && job.state === 'running';
    const banner = el('ps-banner');

    banner.hidden = true;
    if (mode === 'other') {
      banner.hidden = false;
      banner.textContent = t(
        'Putting the screen on the printer is done from the computer Deja Vu1 runs on, because the printer\u2019s password is typed there. Watching the screen, picking its look and reading its log all work from this device.'
      );
    } else if (s.missing) {
      banner.hidden = false;
      banner.textContent = t(
        'Deja Vu1 didn\u2019t answer just now, so the steps can\u2019t be checked. If this page came from your computer, check that Deja Vu1 is still running there. If it came from the printer, the printer may be restarting: open this page again in a minute.'
      );
    } else if (mode === 'computer' && s.ssh === false) {
      banner.hidden = false;
      banner.textContent = t(
        'This computer has no ssh program, which Deja Vu1 needs to reach the printer. On Windows open Settings, System, Optional features, and add OpenSSH Client. macOS and Linux have it already.'
      );
    } else if (mode === 'computer' && lostIt(s)) {
      banner.hidden = false;
      banner.textContent = t(
        'Deja Vu1 was put on this printer, but it isn\u2019t running there now. A restart without the start-up file, or a firmware update, does that. Press Put it back on my printer to bring it back.'
      );
    }

    paintHere();

    if (!s.address) mark('ps-step-printer', 'todo', t('Type the printer\u2019s IP address below.'));
    else if (s.bad_address)
      mark(
        'ps-step-printer',
        'bad',
        t(
          'That doesn\u2019t look like an IP address. It is four numbers with dots, such as 192.168.1.60.'
        )
      );
    else if (s.printer) mark('ps-step-printer', 'ok', t('The printer answers at this address.'));
    else
      mark(
        'ps-step-printer',
        'bad',
        t(
          'No printer answers at this address. Check that it is switched on, on the same Wi-Fi as this computer, and that the address is right.'
        )
      );

    if (!s.printer) mark('ps-step-root', 'wait', t('Waiting for the printer.'));
    else if (s.root_access) mark('ps-step-root', 'ok', t('Root Access is on.'));
    else
      mark(
        'ps-step-root',
        'todo',
        t('Root Access is off. Turn it on with the steps below; this tick turns green by itself.')
      );

    mark(
      'ps-step-files',
      s.files ? 'ok' : s.files === false ? 'bad' : 'wait',
      s.files
        ? t('This copy of Deja Vu1 has the screen files.')
        : s.files === false
          ? t('The screen files are missing from this copy.')
          : t('Checking.')
    );
    el('ps-files-fix').hidden = s.files !== false;

    const count = ['ps-step-printer', 'ps-step-root', 'ps-step-files', 'ps-step-password'].filter(
      id => el(id).dataset.state === 'ok'
    ).length;

    el('ps-ring-count').textContent = String(count);
    el('ps-ring').dataset.full = count === 4 ? 'yes' : 'no';

    const can = ready() && mode === 'computer' && !running;

    el('ps-try').disabled = !can;
    el('ps-try-once').disabled = !can;
    el('ps-try').textContent = lostIt(s)
      ? t('Put it back on my printer')
      : t('Put it on my printer');
    el('ps-check').disabled = !(s.printer && s.files && s.ssh) || running || mode !== 'computer';
    document.querySelectorAll('#tab-screen [data-ps-mode]').forEach(b => {
      b.disabled = !can;
    });

    const now = el('ps-now');
    const last = s.last || null;

    now.hidden = !last || mode !== 'computer';
    if (last && mode === 'computer') {
      const onNow = /^Deja Vu1/.test(last.now || '');
      const after = /^Deja Vu1/.test(last.after || '');

      if (s.phone_page === true) {
        now.textContent = after
          ? t('Deja Vu1 is running on the printer right now, and starts again after restarts.')
          : t('Deja Vu1 is running on the printer right now.');
      } else {
        now.textContent = onNow
          ? after
            ? t(
                'Last time Deja Vu1 looked, the printer showed Deja Vu1\u2019s screen, after restarts too.'
              )
            : t(
                'Last time Deja Vu1 looked, the printer showed Deja Vu1\u2019s screen until its next restart.'
              )
          : t('Last time Deja Vu1 looked, the printer showed Snapmaker\u2019s screen.');
      }
    }
  }

  /* ---- the printer's own copy: the box of controls ------------------------------------------------------------ */
  async function refreshHere() {
    let got = null;
    try {
      got = await getJSON('/api/on-printer');
    } catch (_) {
      got = null;
    }

    here = got && got.on_printer ? got : null;
    paintHere();
  }

  function paintHere() {
    const box = el('ps-here');
    if (!status || !status.on_printer) {
      box.hidden = true;
      return;
    }
    box.hidden = false;
    const say = el('ps-here-say');

    if (!here) {
      say.textContent = t(
        'Deja Vu1 on the printer didn\u2019t answer just now. It may be restarting. This box reads again every few seconds.'
      );
      ['ps-here-switch', 'ps-here-stay', 'ps-here-good'].forEach(id => {
        el(id).disabled = true;
      });
      return;
    }

    const mine = here.screen === 'deja_vu1';

    say.textContent = mine
      ? t(
          'Deja Vu1\u2019s screen is on the printer. Hold any corner of it for 8 seconds to get Snapmaker\u2019s screen.'
        )
      : t('The printer shows Snapmaker\u2019s own screen.');
    el('ps-here-now').textContent = mine
      ? t('Deja Vu1\u2019s screen.')
      : here.why
        ? t('Snapmaker\u2019s screen. Why:') + ' ' + here.why + '.'
        : t('Snapmaker\u2019s screen.');
    let after = t('Snapmaker\u2019s screen. Deja Vu1 does not start by itself after a restart.');

    if (here.stays)
      after = t('Deja Vu1\u2019s screen. It starts again by itself, until a firmware update.');
    else if (here.boot_file)
      after = t(
        'Snapmaker\u2019s screen. The start-up file is in place, but the printer may not keep it through a restart.'
      );

    el('ps-here-after').textContent = after;
    const sw = el('ps-here-switch');

    sw.textContent = mine ? t('Show Snapmaker\u2019s screen') : t('Show Deja Vu1\u2019s screen');
    sw.disabled = hereBusy || (!mine && !here.files);
    sw.classList.toggle('primary', !mine);
    const stay = el('ps-here-stay');

    stay.textContent = here.stays
      ? t('Stop starting after restarts')
      : t('Keep Deja Vu1\u2019s screen after restarts');
    stay.classList.toggle('primary', mine && !here.stays);
    stay.disabled = hereBusy || !here.files;
    el('ps-here-good').disabled = hereBusy || (!here.stays && !mine && !here.boot_file);
    const problem = el('ps-here-problem');

    problem.hidden = !here.last_problem;
    el('ps-here-problem-text').textContent = here.last_problem || '';
  }

  async function hereAct(what) {
    if (hereBusy || !here) return;
    const note = el('ps-here-note');

    hereBusy = true;
    paintHere();
    try {
      let res;
      if (what === 'switch') {
        const to = here.screen === 'deja_vu1' ? 'snapmaker' : 'deja_vu1';
        note.textContent =
          to === 'deja_vu1'
            ? t('Starting Deja Vu1\u2019s screen. This can take up to a minute the first time.')
            : t('Switching to Snapmaker\u2019s screen.');
        res = await postJSON('/api/on-printer/screen', { screen: to });
        if (res.ok)
          note.textContent =
            to === 'deja_vu1'
              ? t('Deja Vu1\u2019s screen is on.')
              : t(
                  'Snapmaker\u2019s screen is on. Deja Vu1\u2019s comes back when you press the button again.'
                );
      } else if (what === 'stay') {
        const on = !here.stays;
        note.textContent = on
          ? t('Setting Deja Vu1 to start after restarts.')
          : t('Stopping Deja Vu1 from starting after restarts.');
        res = await postJSON('/api/on-printer/stay', { stay: on });
        if (res.ok)
          note.textContent =
            res.body.said ||
            '' ||
            (on
              ? t('Deja Vu1 starts after restarts.')
              : t('Deja Vu1 no longer starts after restarts. The screen on show now stays.'));
      } else if (what === 'good') {
        note.textContent = t('Switching to Snapmaker\u2019s screen for good.');
        res = await postJSON('/api/on-printer/stay', { stay: false });
        if (res.ok) res = await postJSON('/api/on-printer/screen', { screen: 'snapmaker' });
        if (res.ok)
          note.textContent = t(
            'Snapmaker\u2019s screen is on, and stays after restarts. Deja Vu1\u2019s files are still on the printer. Press Keep Deja Vu1\u2019s screen after restarts to have it again.'
          );
      }

      if (res && !res.ok)
        note.textContent = (res.body || {}).error || t('The printer didn\u2019t take that.');
    } catch (_) {
      note.textContent = t('Deja Vu1 on the printer didn\u2019t answer. It may be restarting.');
    } finally {
      hereBusy = false;
      await refreshHere();
      keepChecking();
    }
  }

  /* ---- reading the printer ------------------------------------------------------------------------------------- */
  const address = () => (el('ps-address').value || '').trim();

  async function refresh() {
    if (!opened) return;
    if (isDemo()) {
      status = {
        on_printer: false,
        this_computer: true,
        files: true,
        ssh: true,
        address: address() || '192.168.1.60',
        printer: true,
        root_access: true,
        last: practice && practice.last,
        job: null
      };
      if (!address()) el('ps-address').value = status.address;
      paint();

      return;
    }

    const q = address() ? `?address=${encodeURIComponent(address())}` : '';
    let got;

    try {
      got = await getJSON('/api/printer-screen' + q);
    } catch (_) {
      got = null;
    }

    if (!got || got.module_disabled) got = { missing: true };
    else if (got.this_computer !== false && got.files === undefined) {
      got = got.error
        ? { ...(status || {}), bad_address: /address/i.test(got.error) }
        : { missing: true };
    }

    status = got;
    if (got.on_printer) await refreshHere();
    if (!address() && got.address) el('ps-address').value = got.address;
    if (got.job && !job) {
      job = got.job;
      if (job.state === 'running') follow();
      else showResult();
    }

    paint();
  }

  function keepChecking() {
    clearTimeout(recheck);
    if (!opened || !visible()) return;
    if (status && status.on_printer) {
      if (!hereBusy)
        recheck = setTimeout(async () => {
          await refreshHere();
          keepChecking();
        }, RECHECK_MS);

      return;
    }

    const waiting = !status || !status.printer || !status.root_access;

    if (waiting && !(job && job.state === 'running'))
      recheck = setTimeout(async () => {
        await refresh();
        keepChecking();
      }, RECHECK_MS);
  }

  /* ---- running a step ------------------------------------------------------------------------------------------ */
  const STAGE = {
    connecting: 'Connecting to the printer',
    sending: 'Copying Deja Vu1\u2019s screen to the printer',
    checks: 'The printer is checking it can run the screen',
    starting: 'Starting Deja Vu1\u2019s screen',
    waiting: 'Making sure the screen is drawing',
    printer: 'The printer is working on it',
    done: 'Finished'
  };

  async function run(mode) {
    const password = el('ps-password').value;
    if (!password) {
      el('ps-password').focus();
      return;
    }
    lastMode = mode;
    el('ps-result').hidden = true;
    if (isDemo()) return practiceRun(mode);
    const res = await postJSON('/api/printer-screen/run', {
      address: address(),
      mode,
      password,
      phone: el('ps-phone').checked
    });

    if (!res.ok) {
      job = {
        state: 'done',
        result: 'failed',
        reason: res.status === 403 ? 'not_here' : 'refused',
        message: (res.body || {}).error || '',
        mode
      };
      showResult();
      return;
    }

    job = res.body.job;
    follow();
  }

  function follow() {
    clearTimeout(poll);
    showProgress();
    paint();
    if (job.state !== 'running') return finish();
    poll = setTimeout(async () => {
      const got = await getJSON('/api/printer-screen/job').catch(() => null);
      if (got && got.job) job = got.job;
      follow();
    }, POLL_MS);
  }

  function showProgress() {
    const box = el('ps-progress');
    box.hidden = false;
    const pc = Math.max(0, Math.min(100, Math.round(job.percent || 0)));
    el('ps-bar-fill').style.width = pc + '%';
    el('ps-bar').setAttribute('aria-valuenow', String(pc));
    el('ps-percent').textContent = pc + '%';
    el('ps-stage').textContent = t(STAGE[job.stage] || STAGE.connecting);
  }

  function finish() {
    if (job.result !== 'ok') el('ps-progress').hidden = true;
    showResult();
    refresh().then(keepChecking);
  }

  const DONE = {
    check: 'The printer is ready for Deja Vu1\u2019s screen. Nothing was changed.',
    try: 'Deja Vu1\u2019s screen is on the printer until its next restart, which brings Snapmaker\u2019s screen back. Press Keep it to have Deja Vu1\u2019s screen after every restart.',
    keep: 'Done. Deja Vu1\u2019s screen is on the printer and starts again after every restart, until the next firmware update. Hold any corner of it for 8 seconds to get Snapmaker\u2019s screen.',
    off: 'Snapmaker\u2019s screen is back, after restarts too. Deja Vu1\u2019s files stay on the printer for next time.',
    remove: 'Deja Vu1 is off the printer and Snapmaker\u2019s screen is back.'
  };
  const FAILED = {
    printer_key:
      'The printer has a new key, which happens after a firmware update, so the connection was stopped to be safe.',
    wrong_password:
      'The printer didn\u2019t take that password. Snapmaker\u2019s standard one is snapmaker, unless you changed it.',
    no_askpass:
      'This computer\u2019s ssh program didn\u2019t take the password from Deja Vu1. Press Use a terminal window: when it asks for the password, type snapmaker (Snapmaker\u2019s standard one) and press Enter.',
    root_access_off:
      'The printer refused the connection, so Root Access is off. Turn it on with the steps above.',
    unreachable:
      'The printer didn\u2019t answer. Check that it is switched on, on the same Wi-Fi, and that the address is right.',
    ssh_failed: 'The connection to the printer didn\u2019t finish. What the printer said is below.',
    screen_failed:
      'Deja Vu1\u2019s screen didn\u2019t start, so Snapmaker\u2019s screen is back on the printer. What the printer said is below.',
    not_ready:
      'The printer isn\u2019t ready for Deja Vu1\u2019s screen yet, and nothing was changed. Each line below says why.',
    printer_said: 'That step didn\u2019t finish. What the printer said is below.',
    timeout: 'The printer didn\u2019t finish within ten minutes, so Deja Vu1 stopped waiting.',
    not_here: 'Set up the printer\u2019s screen from the computer Deja Vu1 runs on.'
  };
  const btn = (act, label, primary) =>
    `<button class="btn${primary ? ' primary' : ''}" type="button" data-ps-act="${act}">${esc(t(label))}</button>`;

  function showResult() {
    const box = el('ps-result');
    if (!job || job.state !== 'done') return;
    box.hidden = false;
    const ok = job.result === 'ok';

    box.dataset.result = ok ? 'ok' : 'bad';
    const text = ok ? DONE[job.mode] : FAILED[job.reason] || '';

    el('ps-result-text').textContent = text
      ? t(text)
      : job.message || t('That step didn\u2019t finish.');
    const problems = el('ps-problems');

    problems.hidden = !(job.problems && job.problems.length);
    problems.innerHTML = (job.problems || []).map(p => `<li>${esc(p)}</li>`).join('');
    let acts = '';

    if (ok && job.mode === 'try')
      acts = btn('keep', 'Keep it', true) + btn('off', 'Back to Snapmaker\u2019s screen');
    else if (ok && job.mode === 'keep')
      acts = btn('off', 'Back to Snapmaker\u2019s screen for good');
    else if (ok && job.mode === 'check') acts = btn('keep', 'Put it on my printer', true);
    else if (!ok) {
      if (job.reason === 'printer_key')
        acts = btn('trust', 'Trust the printer\u2019s new key', true);
      else if (job.reason === 'no_askpass')
        acts = btn('terminal', 'Use a terminal window instead', true);
      else if (job.reason === 'wrong_password')
        acts = btn('password', 'Type the password again', true);
      else if (job.reason === 'root_access_off')
        acts = btn('root', 'Show me the Root Access steps', true);
      else if (job.reason === 'unreachable')
        acts = btn('address', 'Check the address', true) + btn('again', 'Try again');
      else if (job.reason !== 'not_ready' && job.reason !== 'not_here')
        acts = btn('again', 'Try again', true) + btn('terminal', 'Use a terminal window instead');
    }

    el('ps-result-actions').innerHTML = acts;
    const words = [
      ...(job.ssh_version ? [t('This computer\u2019s ssh program:') + ' ' + job.ssh_version] : []),
      ...(job.ssh_words || []),
      ...(job.lines || []).slice(-12)
    ].filter(Boolean);

    el('ps-words').hidden = ok || !words.length;
    el('ps-words-text').textContent = words.join('\n');
    if (!ok && job.reason === 'wrong_password') el('ps-password').select();
  }

  async function act(what) {
    if (['try', 'keep', 'off', 'remove', 'check'].includes(what)) return run(what);
    if (what === 'again') return run(lastMode || job?.mode || 'keep');
    if (what === 'back') {
      // After a visit to Snapmaker's screen, the watcher on the printer runs the same steps that put Deja Vu1's screen on.
      const said = el('ps-back-said');
      said.textContent = t('Asking the printer…');
      const res = await postJSON(api('/api/screen-remote/back'), {});
      const r = res.body || {};

      said.textContent = res.ok
        ? r.demo
          ? t('A practice printer has no screen to bring back.')
          : t(
              'Asked. Deja Vu1’s screen comes back within a few seconds if Snapmaker’s screen was opened from it.'
            )
        : r.error ||
          t(
            'The printer didn’t take the ask. Hold the bottom left corner of its screen for 5 seconds instead.'
          );

      return;
    }

    if (what === 'password') {
      el('ps-password').focus();
      el('ps-password').select();
      return;
    }

    if (what === 'address') {
      el('ps-address').focus();
      return;
    }
    if (what === 'root') {
      el('ps-step-root').scrollIntoView({ block: 'center', behavior: 'smooth' });
      return;
    }
    if (what === 'trust') {
      const res = await postJSON('/api/printer-screen/forget-key', { address: address() });
      if (res.ok) return run(lastMode || job?.mode || 'keep');
      el('ps-result-text').textContent =
        (res.body || {}).error || t('That didn\u2019t work. Check the address and try again.');
      return;
    }

    if (what === 'terminal') {
      const res = await postJSON('/api/on-printer/install', {
        address: address(),
        mode: lastMode || job?.mode || 'keep',
        phone: el('ps-phone').checked
      });
      const r = res.body || {};

      if (res.ok && r.opened)
        el('ps-result-text').textContent = t(
          'A window opened on this computer. When it asks for the password, type snapmaker (Snapmaker\u2019s standard one, unless you changed it) and press Enter. It shows nothing while you type, which is normal. Then follow what it says.'
        );
      else
        el('ps-result-text').textContent =
          r.error || t('No window could be opened on this computer.');
    }
  }

  /* ---- the practice in the demo: nothing is sent ------------------------------------------------------------- */
  function practiceRun(mode) {
    let pc = 0;
    job = { state: 'running', mode, percent: 0, stage: 'connecting', sent: 0 };

    const step = () => {
      pc = Math.min(100, pc + (mode === 'try' || mode === 'keep' ? 7 : 25));
      job.percent = pc;
      job.sent = pc > 5 ? 1 : 0;
      job.stage =
        pc < 70
          ? pc > 5
            ? 'sending'
            : 'connecting'
          : pc < 80
            ? 'checks'
            : pc < 90
              ? 'starting'
              : 'waiting';
      if (pc >= 100) {
        job = { state: 'done', result: 'ok', mode, percent: 100, stage: 'done' };
        practice = {
          last: {
            now: mode === 'off' || mode === 'remove' ? "Snapmaker's screen." : "Deja Vu1's screen.",
            after: mode === 'keep' ? "Deja Vu1's screen." : "Snapmaker's screen."
          }
        };
        if (mode === 'check') practice.last = null;
        showProgress();
        finish();
        el('ps-result-text').textContent +=
          ' ' + t('This was a practice in the demo: nothing was sent to a printer.');
        return;
      }

      showProgress();
      poll = setTimeout(step, 260);
    };

    showProgress();
    poll = setTimeout(step, 260);
  }

  /* ---- opening the place, and the one offer on Overview ------------------------------------------------------- */
  function open() {
    if (!opened) {
      opened = true;
      wire();
    }
    refresh().then(keepChecking);
  }

  function wire() {
    el('ps-address').addEventListener('input', () => {
      clearTimeout(typing);
      typing = setTimeout(() => refresh().then(keepChecking), 600);
    });
    el('ps-show').addEventListener('click', e => {
      const box = el('ps-password');
      const show = box.type === 'password';
      box.type = show ? 'text' : 'password';
      e.currentTarget.setAttribute('aria-pressed', String(show));
      e.currentTarget.textContent = show ? t('Hide') : t('Show');
    });

    el('ps-password').addEventListener('input', () => {
      mark('ps-step-password', el('ps-password').value ? 'ok' : 'todo');
      paint();
    });
    el('ps-try').addEventListener('click', () => run('keep'));
    el('ps-try-once').addEventListener('click', () => run('try'));
    el('ps-here-switch').addEventListener('click', () => hereAct('switch'));
    el('ps-here-stay').addEventListener('click', () => hereAct('stay'));
    el('ps-here-good').addEventListener('click', () => hereAct('good'));
    el('ps-check').addEventListener('click', () => run('check'));
    el('ps-open-updates').addEventListener('click', () => {
      location.hash = '#/settings';
      setTimeout(() => el('version-card')?.scrollIntoView({ block: 'start' }), 400);
    });
    el('tab-screen').addEventListener('click', e => {
      const b = e.target.closest('[data-ps-act], [data-ps-mode]');
      if (b && !b.disabled) act(b.dataset.psAct || b.dataset.psMode);
    });
    document.addEventListener('visibilitychange', keepChecking);
  }

  /* A real U1 that answers while the screen was never set up: one offer at the top of Overview, until it is used or
   * set aside. It reads nothing from the server until then. */
  function offer(state) {
    if (
      !state ||
      state.real !== true ||
      state.link_lost ||
      state.never_connected ||
      isDemo() ||
      store.get(DISMISS_KEY)
    )
      return;

    const home = el('tab-overview');
    if (!home || el('ps-offer') || offerAsked) return;
    offerAsked = true;

    // On the printer itself there is nothing to set up: the place holds the screen's controls instead.
    getJSON('/api/on-printer')
      .catch(() => null)
      .then(r => {
        if (r && r.on_printer) return;
        showOffer(home);
      });
  }

  function showOffer(home) {
    if (el('ps-offer')) return;
    const card = document.createElement('section');

    card.className = 'card liquid-glass ps-offer';
    card.id = 'ps-offer';
    card.setAttribute('aria-labelledby', 'ps-offer-title');
    card.innerHTML = `<div><h2 id="ps-offer-title">${esc(t('Put Deja Vu1 on your printer\u2019s screen'))}</h2>
      <p class="card-sub">${esc(t('Your U1 is connected. Four short steps put Deja Vu1\u2019s screen on its touch screen, and Snapmaker\u2019s screen is always one hold of a corner away.'))}</p></div>
      <div class="ps-actions"><button class="btn primary" type="button" data-ps-offer="go">${esc(t('Set it up'))}</button>
      <button class="btn" type="button" data-ps-offer="later">${esc(t('Not now'))}</button></div>`;
    home.prepend(card);
    card.addEventListener('click', e => {
      const b = e.target.closest('[data-ps-offer]');
      if (!b) return;
      store.set(DISMISS_KEY, b.dataset.psOffer === 'go' ? 'opened' : 'later');
      card.remove();
      if (b.dataset.psOffer === 'go') location.hash = '#/screen';
    });
  }

  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'screen') open();
    else clearTimeout(recheck);
  });
  window.addEventListener('dv-state', e => offer(e.detail));
  if (document.body && document.body.dataset.tab === 'screen') open();

  return { open, refresh };
})();
