/* security.js: Settings, Security (#security-card).
 *
 * Who may use Deja Vu1 (any device, paired devices, only this computer), where it can be reached right now, how many devices are
 * paired, what other devices asked it to do lately and what protects it. Everything comes from GET /api/security (backend/app_get.py,
 * which reads pairing.py, access_log.py and security_headers.py), so what this card says is what the server does. The choice is
 * changed with POST /api/pairing/mode. Every text from the server goes through esc(). The online demo has no server behind it, so the
 * card says so there.
 */
'use strict';
(() => {
  const host = document.getElementById('security-card');
  if (!host) return;
  const $ = id => document.getElementById(id);
  const LABEL = {
    anyone: 'Any device on my network',
    paired: 'This computer and paired devices',
    this_computer: 'Only this computer'
  };
  let st = null;
  let busy = false;
  let timer = null;

  const shown = () => !!host.offsetParent && document.visibilityState === 'visible';

  function readouts() {
    const sum = st.summary || { commands: 0, refused: 0 };
    const rows = [
      ['Choice', LABEL[st.mode] || st.mode, false],
      [
        'Network port',
        st.listening === 'this_computer'
          ? `This computer only (${st.port})`
          : `Open to the network (${st.port})`,
        st.restart_needed
      ],
      ['Paired devices', String(st.devices.length), false],
      [
        'Last 24 hours',
        `${sum.commands} from other devices, ${sum.refused} turned away`,
        sum.refused > 0
      ]
    ];

    $('sec-now').innerHTML = rows
      .map(
        ([k, v, warn]) =>
          `<div class="${warn ? 'is-warn' : ''}"><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`
      )
      .join('');
  }

  function choices() {
    const may = {
      anyone: st.this_computer,
      paired: st.this_computer || st.paired,
      this_computer: st.this_computer
    };
    host.querySelectorAll('.sec-choice').forEach(row => {
      const mode = row.dataset.mode,
        input = row.querySelector('input');
      input.checked = mode === st.mode;
      input.disabled = busy || (!may[mode] && mode !== st.mode);
      row.classList.toggle('is-locked', !may[mode] && mode !== st.mode);
    });

    const here = `http://localhost:${st.port}`;

    $('sec-note').textContent = st.this_computer
      ? 'You are on the computer Deja Vu1 runs on, so you can change this and are never locked out.'
      : st.paired
        ? `This device is paired. It can switch to paired devices only. Letting every device in again, or making it only this computer, is done on the computer itself, at ${here}.`
        : `Changing this is done on the computer Deja Vu1 runs on, at ${here}, or from a paired device.`;
    $('sec-sub').textContent =
      {
        anyone: 'Any device on your network can open Deja Vu1 right now.',
        paired: 'Only this computer and the devices you paired can open Deja Vu1.',
        this_computer: 'Only this computer can open Deja Vu1. Every other device is turned away.'
      }[st.mode] || '';
  }

  function restart() {
    const box = $('sec-restart');
    box.hidden = !st.restart_needed;
    if (!st.restart_needed) return;
    $('sec-restart-text').textContent =
      st.mode === 'this_computer'
        ? 'The network port closes when Deja Vu1 restarts. Until then it still turns other devices away.'
        : 'The network port is still closed. Restart Deja Vu1 so other devices can reach it.';
  }

  async function reach() {
    const items = [];
    items.push(`<li>http://localhost:${esc(st.port)}<small>this computer</small></li>`);
    if (st.mode !== 'this_computer') {
      st.addresses.forEach(a => items.push(`<li>${esc(a)}<small>on your network</small></li>`));
      st.allowed_hosts.forEach(h =>
        items.push(`<li>${esc(h)}<small>a name you allowed with DEJAVU_ALLOWED_HOSTS</small></li>`)
      );
      if (!st.addresses.length && !st.allowed_hosts.length)
        items.push('<li><small>No network address was found for this computer.</small></li>');
    }

    const away = await getJSON('/api/remote').catch(() => null);

    if (away && away.shared_url) {
      items.push(
        `<li>${esc(away.shared_url)}<small>${st.mode === 'this_computer' ? 'Away from home: turned away while only this computer is allowed' : 'Away from home, your own Tailscale devices only'}</small></li>`
      );
    }

    $('sec-reach').innerHTML = items.join('');
  }

  function paired() {
    const n = st.devices.length;
    $('sec-paired-text').innerHTML = n
      ? `${n} ${n === 1 ? 'device is' : 'devices are'} paired: ${esc(
          st.devices
            .map(d => d.name)
            .slice(0, 4)
            .join(', ')
        )}${n > 4 ? ' and more' : ''}. <a href="#/settings" data-sec-open="phone">Manage them under Phone &amp; away.</a>`
      : 'No device is paired. A phone pairs from Phone &amp; away, with a code that lasts a few minutes.';
    const all = $('sec-unpair-all');

    all.hidden = !n || !st.this_computer;
    $('sec-forget').hidden = !st.this_computer;
  }

  function recent() {
    const rows = st.recent || [];
    $('sec-recent').innerHTML = rows.length
      ? rows
          .slice(0, 14)
          .map(r => {
            const who = r.device
              ? `${r.device}${r.agent ? ` (${r.agent})` : ''}`
              : r.agent || 'A device';
            const done = r.kind === 'command';
            const ok = done && r.status >= 200 && r.status < 300;
            const chip =
              r.kind === 'refused'
                ? r.reason_words || `Turned away (${r.status})`
                : ok
                  ? 'Done'
                  : `Refused (${r.status || 'no answer'})`;
            const times = r.count > 1 ? ` · ${r.count} times` : '';

            return `<div class="sec-row"><time datetime="${esc(r.at)}">${esc(deviceAgo(r.at))}</time>
        <span><b>${esc(who)}</b><code>${esc(r.address || '')} ${esc(done ? 'sent' : 'asked for')} ${esc((r.route || '').replace(/^\/api\//, ''))}${esc(times)}</code></span>
        <span class="sec-result ${ok ? 'is-ok' : 'is-bad'}">${esc(chip)}</span></div>`;
          })
          .join('')
      : '<p class="log-empty">Nothing from another device yet. Commands from other devices and requests turned away are listed here, newest first.</p>';
    const sum = st.summary || { commands: 0, refused: 0 };

    $('sec-recent-sum').textContent = rows.length
      ? `Last 24 hours: ${sum.commands} commands from other devices, ${sum.refused} requests turned away. Kept on this computer only.`
      : '';
    $('sec-clear').hidden = !rows.length || !st.this_computer;
  }

  function guards() {
    const lim = st.limits || {},
      cmd = lim.commands || {},
      pair = st.pairing || {};
    const good = [
      'Another website cannot send a command. Every command, and the live link, must come from this dashboard’s own address.',
      'Only names that belong to your own network are answered, so a web address that someone points at this computer is refused.',
      'Pages run scripts only from Deja Vu1’s own files. Markup hidden in a file name or a model’s notes cannot run.',
      'A command from another device goes through the same checks as one from this computer: watch-only, Confirm Print and the printer’s own refusals.',
      `At most ${lim.connections || 256} connections at once. Uploads over ${lim.upload_megabytes || 64} MB, and other requests over 1 MB, are refused before they are read.`,
      cmd.printer
        ? `One address can send at most ${cmd.printer} printer commands and ${cmd.other} other commands every ${cmd.window_seconds} seconds. Halt, Pause and Cancel are never held back.`
        : '',
      'Commands that rewrite the printer’s own settings (motor current, saved offsets, its configuration file) are taken only from this computer, and Confirm Print lists any print file that holds one.',
      `A pairing code lasts ${pair.minutes || 10} minutes and stops working after ${pair.tries || 5} wrong tries.`
    ];
    const gaps = [
      'There is no password and the address is plain http. On “Any device on my network”, anyone on that network can do what you can, including pausing and cancelling a print.',
      'Traffic on your own network is not encrypted. Away from home sends it through your own Tailscale network instead.'
    ];

    $('sec-guards').innerHTML =
      good
        .filter(Boolean)
        .map(t => `<li>${esc(t)}</li>`)
        .join('') + gaps.map(t => `<li class="is-gap">${esc(t)}</li>`).join('');
    const h = st.headers || {};
    const other = Object.entries(h.other || {})
      .map(([k, v]) => `${k}: ${v}`)
      .join('\n');

    $('sec-headers').innerHTML = [
      ['Page policy', h.content_security_policy],
      ['Browser powers', h.permissions_policy],
      ['Also sent', other]
    ]
      .filter(([, v]) => v)
      .map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v).replace(/\n/g, '<br>')}</dd></div>`)
      .join('');
  }

  async function draw() {
    readouts();
    choices();
    restart();
    paired();
    recent();
    guards();
    await reach();
  }

  async function load() {
    const body = await getJSON('/api/security').catch(() => null);
    if (!body || body.error || !Array.isArray(body.devices)) {
      st = null;
      $('sec-sub').textContent =
        'This part works when Deja Vu1 runs on your computer. The online demo has no computer behind it.';
      [
        'sec-now',
        'sec-reach',
        'sec-recent',
        'sec-guards',
        'sec-headers',
        'sec-paired-text',
        'sec-recent-sum',
        'sec-note'
      ].forEach(id => {
        $(id).textContent = '';
      });

      host.querySelectorAll('.sec-choice input').forEach(i => {
        i.disabled = true;
        i.checked = false;
      });
      $('sec-restart').hidden = true;
      $('sec-unpair-all').hidden = true;
      $('sec-clear').hidden = true;
      $('sec-forget').hidden = true;

      return;
    }

    st = body;
    await draw();
  }

  async function choose(mode) {
    if (!st || mode === st.mode || busy) return;
    if (
      mode === 'this_computer' &&
      !confirm(
        'Only this computer will be able to open Deja Vu1. Phones, other computers, the Wi-Fi colour checker and Away from home stop working until you change this back. Switch to only this computer?'
      )
    ) {
      choices();
      return;
    }

    if (mode === 'paired' && !st.paired && !st.this_computer) {
      choices();
      return;
    }
    busy = true;
    choices();
    const r = await postJSON('/api/pairing/mode', { mode });

    busy = false;
    if (!r.ok) toast(r.body.error || 'The choice was not changed', 'bad', 6000);
    else toast(`Now: ${LABEL[mode].toLowerCase()}`, 'ok');
    await load();
  }

  host.addEventListener('change', e => {
    const i = e.target.closest('.sec-choice input');
    if (i) choose(i.value);
  });

  $('sec-restart-go').addEventListener('click', async () => {
    const r = await postJSON('/api/app/restart', {});
    toast(
      r.ok
        ? 'Restarting. This page reconnects by itself.'
        : r.body.error || 'It could not restart by itself. Close Deja Vu1 and start it again.',
      r.ok ? 'ok' : 'bad',
      8000
    );
  });

  $('sec-unpair-all').addEventListener('click', async () => {
    if (!confirm('Unpair every device? Each one has to be paired again with a new code.')) return;
    const r = await postJSON('/api/pairing/devices/revoke-all', {});
    toast(
      r.ok ? 'Every device was unpaired' : r.body.error || 'The devices were not unpaired',
      r.ok ? 'ok' : 'bad'
    );
    if (typeof loadDevices === 'function') loadDevices();
    load();
  });

  // What a Forget all keys removed, one line each (no plural words to get wrong).
  function forgot(r) {
    const rows = [];
    if (r.ai.length) rows.push(['AI keys', r.ai.join(', ')]);
    if (r.devices) rows.push(['Paired devices', String(r.devices)]);
    if (r.printers) rows.push(['Printer keys', String(r.printers)]);
    const other = r.fields - r.printers;
    if (other > 0) rows.push(['Other saved tokens and passwords', String(other)]);
    const list = $('sec-forgot');

    list.innerHTML = rows.length
      ? rows
          .map(([k, v]) => `<li><span class="sec-key">${esc(k)}</span><b>${esc(v)}</b></li>`)
          .join('')
      : '<li>There were no saved keys to forget.</li>';
    list.hidden = false;
  }

  $('sec-forget').addEventListener('click', async () => {
    if (busy) return;
    if (
      !confirm(
        'Forget every key on this computer? AI keys, printer keys, alert and smart-home tokens are removed and every paired device is unpaired. Printers stay in the list and ask for their key again. This cannot be undone.'
      )
    )
      return;

    busy = true;
    $('sec-forget').disabled = true;
    const r = await postJSON('/api/security/forget-keys', { confirm: true });

    busy = false;
    $('sec-forget').disabled = false;
    if (!r.ok) {
      toast(r.body.error || 'The keys were not forgotten', 'bad', 6000);
      return;
    }
    toast(
      r.body.total ? 'Every saved key was forgotten' : 'There were no saved keys to forget',
      'ok'
    );
    forgot(r.body);
    if (typeof loadDevices === 'function') loadDevices();
    await load();
  });

  $('sec-clear').addEventListener('click', async () => {
    const r = await postJSON('/api/security/log/clear', {});
    if (!r.ok) toast(r.body.error || 'The list was not cleared', 'bad');
    load();
  });

  document.addEventListener('click', e => {
    const link = e.target.closest('[data-sec-open]');
    if (!link) return;
    e.preventDefault();
    // The connection orb offers this link on every screen: go to Settings first, then pick the group.
    if (document.body.dataset.tab !== 'modules' && window.Rail && Rail.goDest)
      Rail.goDest('settings');
    if (window.Sections) Sections.choose('modules', link.dataset.secOpen || 'security');
  });

  const start = () => {
    load();
    clearInterval(timer);
    timer = setInterval(() => {
      if (shown() && !busy) load();
    }, 6000);
  };

  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'modules') start();
  });
  window.addEventListener('dv-section', e => {
    if (e.detail && e.detail.tab === 'modules') start();
  });
  if (document.body && document.body.dataset.tab === 'modules') start();
  window.SecurityCard = { load };
})();
