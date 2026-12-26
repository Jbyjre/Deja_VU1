// The Printer tab (data-tab "control") and the Overview cards: the camera,
// moving, temperatures, extruding, tuning, the printer's own buttons and the
// console. Both draw from the live state workshop.js hands out (dv-state for
// the selected printer, dv-fleet for all). Controls go through runCommand
// (app-shell.js): the server checks the values, sends Klipper G-code, and the
// page shows the printer's answer or refusal.
'use strict';
window.PrinterPage = (() => {
  const PRESET_KEY = 'dejavu1.presets';
  const STEP_KEY = 'dejavu1.jogstep';

  // the usual nozzle and bed temperatures on most spools of these materials,
  // which Preferences can change
  const DEFAULT_PRESETS = [
    { name: 'PLA', nozzle: 210, bed: 60 },
    { name: 'PETG', nozzle: 240, bed: 80 },
    { name: 'TPU', nozzle: 225, bed: 50 }
  ];
  const STEPS = [0.1, 1, 10, 100];
  const WORD = {
    printing: 'Printing',
    paused: 'Paused',
    error: 'Stopped',
    complete: 'Finished',
    ready: 'Ready'
  };
  let state = null,
    fleet = [];

  const num = (v, d = 0) => (v == null || !isFinite(v) ? '—' : Number(v).toFixed(d));
  const busy = s => s && (s.state === 'printing' || s.state === 'paused');
  const canDrive = s => s && s.state && !s.link_lost;

  function presets() {
    try {
      const saved = JSON.parse(store.get(PRESET_KEY) || 'null');
      if (Array.isArray(saved) && saved.length) return saved.slice(0, 6);
    } catch (e) {
      /* a damaged value falls back to the defaults */
    }

    return DEFAULT_PRESETS;
  }

  /* Hours as people say them: 0:45 is "45 min", 2.5 is "2 h 30 min". */
  function hoursWords(h) {
    if (h == null || !isFinite(h)) return '';
    const m = Math.max(0, Math.round(h * 60));
    if (m < 60) return `${m} min`;
    return `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`;
  }

  // The camera view, one small player per place. It tries a saved camera
  // address first, then the Extended Firmware's WebRTC, then the live stream
  // Deja Vu1 builds from the printer's pictures, then one picture after
  // another. Whatever doesn't answer is skipped, and the note under the
  // picture says which one is showing. It runs only while it can be seen.
  const cams = [];

  function initCam(host) {
    host.innerHTML = `<div class="pcam-frame" data-mode="off">
        <img class="pcam-img" alt="Live picture from the selected printer's camera" hidden>
        <span class="pcam-empty"><b>Camera off</b><small></small></span>
        <span class="pcam-mode" role="status"></span>
        <button class="pcam-toggle" type="button" aria-pressed="false">Turn camera on</button>${
          host.dataset.cam === 'window'
            ? ''
            : `
        <button class="pcam-pop" type="button" aria-label="Open the camera in a window" title="Open the camera in a window you can move, resize, zoom into and pin"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-8 8M18 14v5H5V6h5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>`
        }
      </div><p class="pcam-note" hidden></p>`;
    const saved = store.get(`dejavu1.cam.${host.dataset.cam}`);
    const cam = {
      host,
      run: 0,
      on: saved ? saved !== 'off' : store.get('dejavu1.pref.cam') !== 'off',
      url: null,
      timer: 0,
      noStream: null,
      noLive: null
    };

    cam.frame = host.querySelector('.pcam-frame');
    cam.img = host.querySelector('.pcam-img');

    // The window takes the picture's own shape, so nothing is cropped and
    // there are no bars.
    const shape = e => {
      const el = e.target,
        w = el.naturalWidth || el.videoWidth,
        h = el.naturalHeight || el.videoHeight;
      if (!(w > 0 && h > 0)) return;
      const ar = `${w} / ${h}`,
        box = host.closest('.card') || host;
      if (box.dataset.camAr !== ar) {
        box.dataset.camAr = ar;
        box.style.setProperty('--cam-ar', ar);
      }
    };

    cam.frame.addEventListener('load', shape, true);
    cam.frame.addEventListener('loadedmetadata', shape, true);
    cam.mode = host.querySelector('.pcam-mode');
    cam.note = host.querySelector('.pcam-note');
    cam.toggle = host.querySelector('.pcam-toggle');
    host.querySelector('.pcam-pop')?.addEventListener('click', () => {
      if (window.CameraWindow) CameraWindow.open();
    });
    cam.toggle.addEventListener('click', () => {
      // A camera that failed is still switched on, and this tries it again,
      // every way it has. While the camera window is open the other views
      // wait; turning one on brings the picture back here instead.
      const running = cam.frame.dataset.mode !== 'off';
      if (!running || shared(cam)) {
        if (shared(cam)) CameraWindow.close();
        cam.on = true;
        cam.noStream = cam.noRtc = cam.noLive = null;
        store.set(`dejavu1.cam.${host.dataset.cam}`, 'on');
        syncCams();
        return;
      }

      cam.on = false;
      store.set(`dejavu1.cam.${host.dataset.cam}`, 'off');
      syncCam(cam);
    });

    cams.push(cam);

    return cam;
  }

  // Shown on screen now (a floating window has no offsetParent, so this asks
  // for its boxes instead).
  const visible = el => !!el && !document.hidden && el.getClientRects().length > 0;

  // While the camera window is open the other views wait, so the camera sends
  // one stream.
  const shared = cam =>
    cam.host.dataset.cam !== 'window' && !!window.CameraWindow && CameraWindow.isOpen();

  // What the picture fell back from, in a few words (each is remembered per
  // printer until the page is reloaded).
  const pkey = () => String(currentPrinter || 'none');

  const fellBack = cam => {
    const stream = cam.noStream === pkey(),
      live = cam.noLive === pkey();
    if (stream && live)
      return 'The saved camera address and the live stream did not answer, so this shows still pictures from the printer.';
    if (stream)
      return 'The saved camera address did not answer, so this shows the printer\u2019s own camera.';
    if (live)
      return 'The live stream did not start, so this shows still pictures from the printer.';
    return '';
  };

  // WebRTC, where the printer's camera offers it (backend/webrtc_relay.py).
  // The three signalling messages pass through Deja Vu1 and the video comes
  // straight from the printer. There is no STUN server, so it works where the
  // browser can reach the printer directly; elsewhere the picture stream below
  // takes over after 8 seconds.
  const rtcSend = body =>
    postJSON(api('/api/camera/webrtc'), body).then(r => {
      if (!r.ok) throw new Error(r.body.error || `HTTP ${r.status}`);
      return r.body;
    });

  function closeRtc(cam) {
    if (cam.pc) {
      try {
        cam.pc.close();
      } catch (_) {
        /* already closed */
      }

      cam.pc = null;
    }

    if (cam.video) {
      cam.video.srcObject = null;
      cam.video.remove();
      cam.video = null;
    }
  }

  async function startRtc(cam, run) {
    try {
      const offer = await rtcSend({ type: 'request', iceServers: [], keepAlive: true });
      if (run !== cam.run || !offer || !offer.sdp) return false;
      const pc = (cam.pc = new RTCPeerConnection({
        iceServers: Array.isArray(offer.iceServers) ? offer.iceServers : []
      }));
      const video = (cam.video = document.createElement('video'));

      video.className = 'pcam-img pcam-video';
      video.muted = true;
      video.autoplay = true;
      video.playsInline = true;
      video.hidden = true;
      video.setAttribute('aria-label', "Live video from the selected printer's camera");
      cam.frame.prepend(video);
      pc.addTransceiver('video', { direction: 'recvonly' });

      // The printer checks the link with a "keepalive" data channel and expects "pong".
      pc.ondatachannel = e => {
        if (e.channel.label === 'keepalive')
          e.channel.onmessage = () => {
            try {
              e.channel.send('pong');
            } catch (_) {
              /* closing */
            }
          };
      };

      pc.ontrack = e => {
        video.srcObject = e.streams[0] || new MediaStream([e.track]);
      };

      pc.onicecandidate = e => {
        if (e.candidate && run === cam.run)
          rtcSend({
            type: 'remote_candidate',
            id: offer.id,
            candidates: [e.candidate.toJSON()]
          }).catch(() => {});
      };

      await pc.setRemoteDescription({ type: offer.type || 'offer', sdp: offer.sdp });
      await pc.setLocalDescription(await pc.createAnswer());
      await rtcSend({ type: pc.localDescription.type, id: offer.id, sdp: pc.localDescription.sdp });
      const playing = await new Promise(done => {
        const t = setTimeout(() => done(false), 8000);
        video.onplaying = () => {
          clearTimeout(t);
          done(true);
        };

        pc.onconnectionstatechange = () => {
          if (pc.connectionState === 'failed') {
            clearTimeout(t);
            done(false);
          }
        };
      });

      if (!playing || run !== cam.run) {
        closeRtc(cam);
        return false;
      }
      video.hidden = false;
      cam.frame.dataset.mode = 'stream';
      setText(cam.mode, 'Live video (WebRTC)');

      pc.onconnectionstatechange = () => {
        if (run === cam.run && ['failed', 'disconnected', 'closed'].includes(pc.connectionState)) {
          closeRtc(cam);
          cam.frame.dataset.mode = 'off';
          startCam(cam);
        }
      };

      return true;
    } catch (_) {
      closeRtc(cam);
      return false;
    }
  }

  function stopCam(cam, why) {
    closeRtc(cam);
    cam.run++;
    clearTimeout(cam.timer);
    cam.img.onload = cam.img.onerror = null;
    cam.img.removeAttribute('src');
    cam.img.hidden = true;
    if (cam.url) {
      URL.revokeObjectURL(cam.url);
      cam.url = null;
    }
    cam.frame.dataset.mode = 'off';
    setText(cam.host.querySelector('.pcam-empty b'), why || 'Camera off');
    note(cam, '');
    setText(cam.toggle, 'Turn camera on');
    cam.toggle.setAttribute('aria-pressed', 'false');
  }

  function note(cam, text) {
    cam.note.hidden = !text;
    setText(cam.note, text || '');
    setText(cam.host.querySelector('.pcam-empty small'), text || '');
  }

  async function startCam(cam) {
    const run = ++cam.run;
    setText(cam.toggle, 'Turn camera off');
    cam.toggle.setAttribute('aria-pressed', 'true');
    cam.frame.dataset.mode = 'connecting';
    setText(cam.mode, 'Connecting…');
    setText(cam.host.querySelector('.pcam-empty b'), 'Connecting…');
    note(cam, '');

    // The online demo has no camera: it shows a labelled drawing of the
    // practice printer, one still picture at a time.
    const drawn = tourOn();
    const settings = drawn ? null : await getJSON('/api/camera/settings').catch(() => null);
    if (run !== cam.run) return;
    if (settings && settings.error && /module/i.test(settings.error)) {
      stopCam(cam, 'Camera switched off');
      note(cam, 'Switch on Use the camera in Printer › Camera & time-lapses.');
      return;
    }

    if (settings && settings.stream_url && cam.noStream !== pkey()) {
      cam.frame.dataset.mode = 'stream';
      setText(cam.mode, 'Live video');
      let shown = false;

      cam.img.onload = () => {
        if (run === cam.run) {
          cam.img.hidden = false;
          shown = true;
        }
      };

      cam.img.onerror = () => {
        if (run !== cam.run) return;
        cam.img.onload = cam.img.onerror = null;
        if (shown) {
          cam.timer = setTimeout(() => {
            if (run === cam.run) {
              cam.frame.dataset.mode = 'off';
              startCam(cam);
            }
          }, 1500);
          return;
        } // it was working: ask again

        cam.noStream = pkey(); // it didn't answer: use the printer's own camera
        cam.frame.dataset.mode = 'off';
        startCam(cam);
      };

      cam.img.src = `/api/camera/stream?t=${Date.now()}`;

      return;
    }

    if (!demoOn && !drawn && window.RTCPeerConnection && cam.noRtc !== currentPrinter) {
      const rtc = await getJSON(api('/api/camera/webrtc')).catch(() => null);
      if (run !== cam.run) return;
      if (rtc && rtc.available) {
        setText(cam.mode, 'Connecting (WebRTC)…');
        if (await startRtc(cam, run)) return;
        if (run !== cam.run) return;
        note(cam, "WebRTC video didn't connect from here, so the camera shows pictures instead.");
      }

      cam.noRtc = currentPrinter; // this printer: no WebRTC until the page is reloaded
    }

    cam.frame.dataset.mode = 'pictures';

    // A real printer's built-in camera as one live stream, which Deja Vu1
    // makes from single pictures. Demo data, or a stream that won't start,
    // uses the single pictures below, which also show why the camera can't
    // start.
    if (!demoOn && !drawn && cam.noLive !== pkey()) {
      let live = false;
      note(cam, fellBack(cam));

      cam.img.onload = () => {
        if (run !== cam.run) return;
        cam.img.hidden = false;
        if (!live) {
          live = true;
          setText(cam.mode, 'Live');
          note(cam, fellBack(cam));
        }
      };

      cam.img.onerror = () => {
        if (run !== cam.run) return;
        cam.img.onload = cam.img.onerror = null;
        if (live) {
          cam.timer = setTimeout(() => {
            if (run === cam.run) {
              cam.frame.dataset.mode = 'off';
              startCam(cam);
            }
          }, 1500);
          return;
        }

        cam.noLive = pkey(); // this printer: single pictures from now on, said in the note
        startCam(cam);
      };

      cam.img.src = api(`/api/camera/live?t=${Date.now()}`);

      return;
    }

    let shown = 0,
      torn = 0,
      began = performance.now();

    const next = async () => {
      if (run !== cam.run) return;
      if (!visible(cam.host)) {
        stopCam(cam, 'Paused while hidden');
        return;
      }
      const asked = performance.now();

      try {
        const r = await fetchRead(api(`/api/camera/snapshot?t=${Date.now()}`));
        if (!r.ok || (r.headers.get('Content-Type') || '').includes('json')) {
          const d = await r.json().catch(() => ({}));
          const failure = new Error(
            d.error ||
              (d.connected === false ? 'No printer connected.' : 'The camera did not answer.')
          );
          failure.noPrinter = d.connected === false && !d.error;
          throw failure;
        }

        const blob = await r.blob();
        if (run !== cam.run) return;
        const url = URL.createObjectURL(blob);
        const pic = new Image();

        pic.src = url;
        const opens = await pic.decode().then(
          () => true,
          () => false
        );
        if (run !== cam.run || !opens) URL.revokeObjectURL(url);
        if (run !== cam.run) return;
        if (!opens) {
          // one torn picture is skipped, three in a row are a fault
          torn++;
          if (torn >= 3) throw new Error("The camera's pictures arrive damaged.");
          cam.timer = setTimeout(next, 500);
          return;
        }
        torn = 0;
        cam.img.src = url;
        cam.img.hidden = false;
        if (cam.url) URL.revokeObjectURL(cam.url);
        cam.url = url;
        shown++;
        const secs = (performance.now() - began) / 1000;
        const rate =
          shown > 2 && secs > 0 ? `${(shown / secs).toFixed(1)} pictures a second` : 'Pictures';

        setText(cam.mode, blob.type.includes('svg') ? 'Demo picture, not a photo' : rate);
        note(
          cam,
          drawn
            ? 'The online demo has no camera: the picture is a drawing of the practice printer.'
            : fellBack(cam)
        );

        // Ask again as soon as this one is up, at most five a second to go
        // easy on the Wi-Fi.
        cam.timer = setTimeout(
          next,
          Math.max(0, (drawn ? 1000 : 200) - (performance.now() - asked))
        );
      } catch (e) {
        if (run !== cam.run) return;
        const away = unreachablePrinter() || (state && state.link_lost && state);
        if ((e && e.noPrinter) || away) {
          // nothing to show yet isn't a camera fault, so say what is missing
          stopCam(
            cam,
            away
              ? `${away.name || state.printer_name || 'The printer'} isn't answering`
              : 'No printer connected'
          );
          note(
            cam,
            away
              ? 'The picture comes back with the printer.'
              : 'Add your printer under Printer › All printers, or turn on demo data to look around.'
          );
          return;
        }

        stopCam(cam, 'Camera not answering');
        note(
          cam,
          e.quiet
            ? e.message
            : `${String(e.message || e).replace(/([^.!?])$/, '$1.')} Add a camera address under Printer › Camera & time-lapses if your printer has one.`
        );
      }
    };

    next();
  }

  function syncCam(cam) {
    const away = shared(cam),
      want = cam.on && !away && visible(cam.host);
    const running = cam.frame.dataset.mode !== 'off';

    if (want && !running) startCam(cam);
    else if (!want && running)
      stopCam(
        cam,
        away ? 'Showing in the camera window' : cam.on ? 'Paused while hidden' : 'Camera off'
      );
    else if (away && !running && cam.on) {
      setText(cam.host.querySelector('.pcam-empty b'), 'Showing in the camera window');
      note(cam, '');
    }

    if (away) setText(cam.toggle, 'Show it here');
    cam.host.classList.toggle('pcam-away', away);
  }

  const syncCams = () => cams.forEach(syncCam);

  // Overview cards
  function renderNow(s) {
    const body = $('ov-now-body');
    if (!body) return;
    if (!s || !s.state) {
      const away = unreachablePrinter();
      paint(
        body,
        `<div class="ov-quiet"><p class="ov-big">${esc(away ? unreachableWords(away)[0] : 'No printer connected')}</p>
        <p class="field-hint keep">${esc(away ? unreachableWords(away)[1] : 'Add your printer under Printer › All printers, or turn on demo data to look around.')}</p>
        ${away ? retryButton(away) : ''}</div>`
      );
      setText($('ov-now-sub'), 'The selected printer');
      return;
    }

    setText($('ov-now-sub'), s.printer_name || 'The selected printer');
    const head = s.active_toolhead && s.toolheads ? s.toolheads[s.active_toolhead] : null;
    const pct = Math.round((s.progress || 0) * 100);
    const left = hoursLeft(s);

    // Each figure is put in the reader's language on its own: the line they
    // make together matches no sentence.
    const facts = [];

    if (left != null && s.state !== 'complete') {
      facts.push(I18n.t(`${hoursWords(left)} left`));
      if (doneAt(left)) facts.push(I18n.t(`done ${doneAt(left)}`));
    }
    if (s.layer && s.layer.current && s.layer.total)
      facts.push(I18n.t(`Layer ${s.layer.current} of ${s.layer.total}`));
    const lines =
      busy(s) || s.state === 'complete'
        ? `<p class="ov-file">${esc(s.current_file || 'Current print')}</p>
         <div class="ov-progress" role="progressbar" aria-label="Print progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><span style="width:${pct}%"></span></div>
         <p class="ov-facts"><b>${pct}%</b>${facts.map(f => ` · ${esc(f)}`).join('')}</p>
         ${left != null && s.state !== 'complete' && etaWords(s) ? `<p class="ov-why">${esc(etaWords(s))}</p>` : ''}`
        : s.state === 'error'
          ? `<p class="ov-file">${esc(s.state_message || 'The printer stopped with an error')}</p>`
          : s.link_lost
            ? ''
            : `<p class="ov-file">Ready for a print</p><p class="ov-facts">${esc(readyLine(s))}</p>`;
    const lost = s.link_lost
      ? `<p class="field-hint keep">${esc(linkLostWords(s))}</p>${retryButton({ id: s.printer_id })}`
      : '';

    paint(
      body,
      `<div class="ov-state" data-state="${esc(s.link_lost ? 'lost' : s.state)}">
        <span class="ov-dot" aria-hidden="true"></span><span class="ov-word">${esc(s.link_lost ? 'No live link' : WORD[s.state] || s.state)}</span>
        ${head ? `<span class="ov-head"><i style="background:${esc(head.filament_color_hex || '#ccc')}"></i>${esc(s.active_toolhead)}</span>` : ''}
      </div>${lines}${lost}${window.ErrorHelp ? ErrorHelp.now(s) : ''}${resumeCard(s)}${nextStopLine(s)}${screenCard()}${nowFigures(s, head)}`
    );
  }

  // When the running print next stops for you (a filament change or a pause in
  // its file) and roughly when, from GET /api/print/next-stop
  // (backend/attention.py). Asked at most every 30 seconds, and again when the
  // file changes.
  let stopAsk = { at: 0, file: '', words: '' };

  function nextStopLine(s) {
    if (s.link_lost || (s.state !== 'printing' && s.state !== 'paused')) {
      stopAsk = { at: 0, file: '', words: '' };
      return '';
    }
    if (s.current_file !== stopAsk.file || Date.now() - stopAsk.at > 30000) {
      stopAsk.at = Date.now();
      stopAsk.file = s.current_file;
      fetch(api('/api/print/next-stop'))
        .then(r => (r.ok ? r.json() : null))
        .then(d => {
          const words = (d && d.stop && d.stop.words) || '';
          if (words !== stopAsk.words) {
            stopAsk.words = words;
            if (state) drawSafely('Right now', () => renderNow(state));
          }
        })
        .catch(() => {});
    }

    return stopAsk.words ? `<p class="ov-stop">${esc(stopAsk.words)}</p>` : '';
  }

  // Deja Vu1 running on the U1 itself (onprinter/): which screen the
  // touchscreen shows, switched from the phone too.
  let onPrinter = null;

  function screenCard() {
    if (!onPrinter || !onPrinter.on_printer || !onPrinter.screen_installed) return '';
    const mine = onPrinter.screen === 'deja_vu1';
    const why = mine
      ? 'It shows Deja Vu1. Snapmaker’s own screen comes back from here, from Settings on the printer, or at the next restart.'
      : 'It shows Snapmaker’s own screen until you switch back or the printer restarts.';
    const label = mine ? 'Show Snapmaker’s screen' : 'Show Deja Vu1’s screen';
    return `<div class="eh-strip rs-card op-card" role="status"><span class="eh-strip-text"><b>The printer’s touchscreen</b>
      <span class="rs-why">${esc(why)}</span></span>
      <button class="btn small" type="button" data-screen-switch="${mine ? 'snapmaker' : 'deja_vu1'}">${esc(label)}</button></div>`;
  }

  async function readOnPrinter() {
    if (window.DVStaticHost) return; // the public copy has no server
    try {
      const r = await fetch('/api/on-printer');
      onPrinter = r.ok ? await r.json() : null;
    } catch (_) {
      onPrinter = null;
    }

    if (state && onPrinter && onPrinter.on_printer) drawSafely('Right now', () => renderNow(state));
  }

  async function switchScreen(button) {
    button.disabled = true;
    const r = await postJSON('/api/on-printer/screen', { screen: button.dataset.screenSwitch });

    if (r.ok) {
      onPrinter = r.body;
      toast(
        r.body.screen === 'deja_vu1'
          ? 'The printer is switching to Deja Vu1’s screen'
          : 'The printer is switching to Snapmaker’s screen'
      );
    } else {
      toast((r.body && r.body.error) || 'The printer didn’t switch screens', 'bad');
    }

    button.disabled = false;
    if (state) drawSafely('Right now', () => renderNow(state));
  }

  // After a Halt or a power cut the U1 keeps its print and can restart it onto
  // whatever is on the bed now (seen on firmware 2.1.2). Confirm Print refuses
  // another start until this is decided: discard it here, or restore it on the
  // printer.
  function resumeCard(s) {
    if (!s.resume_saved || s.link_lost) return '';
    return `<div class="eh-strip is-warning rs-card" role="status"><span class="eh-level is-warning">Saved print</span>
      <span class="eh-strip-text"><b>The printer still holds a halted print</b>
        <span class="rs-why">It can restart that print by itself, onto whatever is on the bed now. Clear the bed, then discard it here or restore it on the printer's screen. Deja Vu1 starts no other print until then.</span></span>
      <button class="btn small" type="button" data-resume-discard>Discard the halted print</button></div>`;
  }

  // Discarding can't be undone, so the first press only arms the button, like
  // Cancel.
  function discardSaved(button) {
    if (button.dataset.armed) {
      clearTimeout(Number(button.dataset.armed));
      delete button.dataset.armed;
      button.classList.remove('is-armed');
      button.textContent = button.dataset.label;
      runCommand(
        button,
        '/api/printer/control/discard-saved-print',
        {},
        {
          sending: 'Discarding…',
          done: 'Halted print discarded',
          failed: 'Discard refused',
          expect: st => !st.resume_saved
        }
      );

      return;
    }

    button.dataset.label = button.textContent;
    button.textContent = 'Press again to discard';
    button.classList.add('is-armed');
    button.dataset.armed = String(
      setTimeout(() => {
        delete button.dataset.armed;
        button.classList.remove('is-armed');
        button.textContent = button.dataset.label;
      }, 4000)
    );
  }

  // The head and bed against their targets, speed, fan and flow, as the
  // printer reports them. One it doesn't report is left out.
  function nowFigures(s, head) {
    const t = s.tuning || {};
    const pct = v => (v == null ? null : `${Math.round(v * 100)}%`);
    const cells = [
      head
        ? [
            `${s.active_toolhead} nozzle`,
            `${formatTemp(head.temperature)}${head.target_temperature ? ` → ${formatTemp(head.target_temperature)}` : ''}`
          ]
        : null,
      [
        'Bed',
        `${s.bed_temperature != null ? formatTemp(s.bed_temperature) : '—'}${s.bed_target ? ` → ${formatTemp(s.bed_target)}` : ''}`
      ],
      s.chamber_temperature != null ? ['Chamber', formatTemp(s.chamber_temperature)] : null,
      pct(t.speed_factor) ? ['Speed', pct(t.speed_factor)] : null,
      pct(t.part_fan) ? ['Part fan', pct(t.part_fan)] : null,
      pct(t.extrude_factor) ? ['Flow', pct(t.extrude_factor)] : null
    ].filter(Boolean);

    return `<dl class="ov-figs">${cells.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
  }

  function readyLine(s) {
    const hot = Object.entries(s.toolheads || {})
      .filter(([, t]) => (t.target_temperature || 0) > 0)
      .map(([th]) => th);
    const loaded = Object.values(s.toolheads || {}).filter(t => t.filament_loaded).length;
    const bits = [];
    if (hot.length) bits.push(`Heating ${hot.join(', ')}`);
    else bits.push('Heaters off');
    if (s.toolheads) bits.push(`${loaded} of ${Object.keys(s.toolheads).length} heads loaded`);
    if (s.homed_axes === 'xyz') bits.push('homed');
    return bits.join(' · ');
  }

  function tempRow(label, now, target, colour) {
    const pct = target > 0 && now != null ? Math.max(0, Math.min(100, (now / target) * 100)) : 0;
    return `<li class="ot-row">
      <span class="ot-label">${colour ? `<i style="background:${esc(colour)}"></i>` : ''}${esc(label)}</span>
      ${target > 0 ? `<span class="ot-bar" aria-hidden="true"><span style="width:${pct.toFixed(0)}%"></span></span>` : `<span class="ot-rest">${target === 0 ? 'not heating' : ''}</span>`}
      <span class="ot-val"><b>${now != null ? formatTemp(now) : '—'}</b>${target > 0 ? ` <small>→ ${formatTemp(target)}</small>` : ''}</span>
    </li>`;
  }

  function renderTemps(s) {
    const body = $('ov-temps-body');
    if (!body) return;
    if (!s || !s.toolheads) {
      paint(body, '<p class="log-empty">No readings yet.</p>');
      return;
    }
    const rows = Object.entries(s.toolheads).map(([th, t]) =>
      tempRow(
        th === s.active_toolhead ? I18n.t('{head} · on the toolhead', { head: th }) : th,
        t.temperature,
        t.target_temperature,
        t.filament_color_hex
      )
    );

    rows.push(tempRow('Bed', s.bed_temperature, s.bed_target));
    if (s.chamber_temperature != null) rows.push(tempRow('Chamber', s.chamber_temperature, null));
    paint(body, `<ul class="ot-list">${rows.join('')}</ul>`);
  }

  const renderPrinters = () => afterPress($('ov-printers-list'), drawPrinters);

  function drawPrinters() {
    const list = $('ov-printers-list');
    if (!list) return;
    $('ov-printers')?.classList.toggle('is-single', fleet.length <= 1);
    // None answers: the ones that were added, or the way to add the first.
    const silent = !fleet.length && unreachablePrinter();
    if (!fleet.length && !silent) {
      paint(
        list,
        '<li class="log-empty">No printers yet. <button type="button" class="btn small primary" data-connect-printer>Connect your U1</button></li>'
      );
      return;
    }
    paint(
      list,
      (silent ? addedPrinters.map(p => ({ id: p.id, name: p.name, link_lost: true })) : fleet)
        .map(p => {
          const pct = Math.round((p.progress || 0) * 100);
          const word = p.link_lost ? 'No live link' : WORD[p.state] || p.state;
          return `<li><button type="button" class="ov-prow" data-open-printer="${esc(p.id)}" data-state="${esc(p.link_lost ? 'lost' : p.state)}">
        <span class="ov-dot" aria-hidden="true"></span>
        <span class="ov-pname">${esc(p.name)}</span>
        <span class="ov-pword">${esc(word)}${busy(p) ? ` · ${pct}%` : ''}</span>
        ${p.remaining_hours != null && busy(p) ? `<span class="ov-pleft">${esc(hoursWords(p.remaining_hours))} left</span>` : '<span class="ov-pleft"></span>'}
      </button></li>`;
        })
        .join('')
    );
  }

  // Printer page
  function renderHead(s) {
    setText($('pp-name'), (s && s.printer_name) || 'Printer');
    const estop = $('pp-estop');
    if (estop && estop.dataset.phase !== 'sending') estop.disabled = !canDrive(s);
  }

  function step() {
    const v = parseFloat(store.get(STEP_KEY));
    return STEPS.includes(v) ? v : 10;
  }

  function buildMove() {
    const host = $('pp-move-body');
    if (!host || host.dataset.built) return;
    host.dataset.built = '1';
    const arrow = (axis, dir, label, cls) =>
      `<button type="button" class="jog ${cls}" data-jog="${axis}" data-dir="${dir}" aria-label="Move ${axis} ${dir > 0 ? 'plus' : 'minus'}${axis === 'Z' ? (dir > 0 ? ', away from the bed' : ', toward the bed') : ''}">${label}</button>`;

    host.innerHTML = `
      <div class="jog-steps" role="radiogroup" aria-label="Step size">
        ${STEPS.map(v => `<button type="button" role="radio" data-step="${v}" aria-checked="false">${v} mm</button>`).join('')}
      </div>
      <div class="jog-pads">
        <div class="jog-xy" role="group" aria-label="Move X and Y">
          ${arrow('Y', 1, '↑', 'up')}${arrow('X', -1, '←', 'left')}
          <span class="jog-centre" aria-hidden="true">XY</span>
          ${arrow('X', 1, '→', 'right')}${arrow('Y', -1, '↓', 'down')}
        </div>
        <div class="jog-z" role="group" aria-label="Move Z (the bed)">
          ${arrow('Z', 1, 'Z +', 'up')}<span class="jog-centre" aria-hidden="true">Z</span>${arrow('Z', -1, 'Z −', 'down')}
        </div>
      </div>
      <p class="jog-pos" id="pp-pos" aria-live="off"></p>
      <form class="jog-goto" id="pp-goto">
        <label>X <input type="number" step="0.1" inputmode="decimal" name="x" aria-label="Go to X, mm"></label>
        <label>Y <input type="number" step="0.1" inputmode="decimal" name="y" aria-label="Go to Y, mm"></label>
        <label>Z <input type="number" step="0.1" inputmode="decimal" name="z" aria-label="Go to Z, mm"></label>
        <button class="btn small" type="submit">Go</button>
      </form>
      <div class="jog-nudge" id="pp-nudge" role="group" aria-label="Nudge the nozzle height">
        <span>Nozzle height</span>
        <button type="button" class="btn small" data-nudge="-0.05">−0.05</button>
        <button type="button" class="btn small" data-nudge="-0.01">−0.01</button>
        <button type="button" class="btn small" data-nudge="0.01">+0.01</button>
        <button type="button" class="btn small" data-nudge="0.05">+0.05</button>
        <span class="jog-offset" id="pp-offset"></span>
      </div>`;

    const syncStep = () =>
      host
        .querySelectorAll('[data-step]')
        .forEach(b =>
          b.setAttribute('aria-checked', String(parseFloat(b.dataset.step) === step()))
        );

    host.querySelectorAll('[data-step]').forEach(b =>
      b.addEventListener('click', () => {
        store.set(STEP_KEY, b.dataset.step);
        syncStep();
      })
    );
    syncStep();
    host.querySelectorAll('[data-jog]').forEach(b =>
      b.addEventListener('click', () => {
        // Z+ opens the gap between nozzle and bed; Z− closes it.
        const distance = step() * parseInt(b.dataset.dir, 10);
        runCommand(
          b,
          '/api/printer/control/jog',
          { axis: b.dataset.jog, distance },
          {
            sending: '…',
            done: `Moved ${b.dataset.jog} ${distance > 0 ? '+' : ''}${distance} mm`,
            failed: 'Move refused'
          }
        );
      })
    );
    $('pp-goto').addEventListener('submit', e => {
      e.preventDefault();
      const f = new FormData(e.target),
        body = {};

      ['x', 'y', 'z'].forEach(k => {
        const v = f.get(k);
        if (v !== '' && v != null) body[k] = parseFloat(v);
      });
      runCommand(e.target.querySelector('button'), '/api/printer/control/move', body, {
        sending: 'Going…',
        done: 'Moved',
        failed: 'Move refused'
      });
    });

    host.querySelectorAll('[data-nudge]').forEach(b =>
      b.addEventListener('click', () =>
        runCommand(
          b,
          '/api/printer/control/z-nudge',
          { delta: parseFloat(b.dataset.nudge) },
          {
            sending: '…',
            done: `Nozzle ${parseFloat(b.dataset.nudge) > 0 ? 'raised' : 'lowered'} ${Math.abs(b.dataset.nudge)} mm`,
            failed: 'Nudge refused'
          }
        )
      )
    );
  }

  function renderMove(s) {
    buildMove();
    const host = $('pp-move-body');
    if (!host) return;
    const moving = canDrive(s) && !busy(s);

    host.querySelectorAll('[data-jog], #pp-goto button').forEach(b => {
      if (b.dataset.phase !== 'sending')
        b.disabled =
          !moving ||
          (s.homed_axes != null && !s.homed_axes.includes((b.dataset.jog || 'x').toLowerCase()));
    });

    host.querySelectorAll('[data-nudge]').forEach(b => {
      if (b.dataset.phase !== 'sending') b.disabled = !canDrive(s);
    });
    const pos = s && s.toolhead_position;
    const homed = s && s.homed_axes;

    setText(
      $('pp-pos'),
      pos
        ? `X ${num(pos[0], 1)} · Y ${num(pos[1], 1)} · Z ${num(pos[2], 2)} mm` +
            (homed != null
              ? ` · ${homed === 'xyz' ? 'all homed' : homed ? `homed ${homed.toUpperCase()}` : 'not homed: press Home all'}`
              : '')
        : 'No position yet'
    );
    const off = s && s.tuning && s.tuning.z_offset;

    setText($('pp-offset'), off ? `${off > 0 ? '+' : ''}${off} mm` : '');
    const sub = $('pp-move-sub');

    if (sub)
      setText(
        sub,
        !canDrive(s)
          ? 'Waiting for the printer'
          : busy(s)
            ? 'While it prints, only the nozzle height nudge works'
            : homed === 'xyz' || homed == null
              ? 'Pick a step, then press an arrow. Watch the camera.'
              : 'Home first, then move by the step you pick'
      );
  }

  function buildExtrude() {
    const host = $('pp-extrude-body');
    if (!host || host.dataset.built) return;
    host.dataset.built = '1';
    host.innerHTML = `
      <p class="ex-head" id="pp-ex-head"></p>
      <div class="ex-pick" id="pp-ex-pick" role="group" aria-label="Pick up a head"></div>
      <div class="ex-row"><span>Length</span>
        ${[5, 10, 25, 50].map(v => `<button type="button" class="pchip" data-len="${v}">${v} mm</button>`).join('')}
        <input type="number" id="pp-ex-len" min="1" max="100" step="1" value="10" inputmode="decimal" aria-label="Length, mm"></div>
      <div class="ex-row"><span>Speed</span>
        ${[2, 5, 10].map(v => `<button type="button" class="pchip" data-speed="${v}">${v} mm/s</button>`).join('')}
        <input type="number" id="pp-ex-speed" min="0.5" max="15" step="0.5" value="5" inputmode="decimal" aria-label="Speed, mm per second"></div>
      <div class="ex-go">
        <button type="button" class="btn" id="pp-retract">Retract</button>
        <button type="button" class="btn primary" id="pp-extrude-go">Extrude</button>
      </div>
      <p class="field-hint" id="pp-ex-why"></p>`;
    // The buttons fill in the number, and the one that matches it is lit.
    const light = () =>
      [
        ['len', 'pp-ex-len'],
        ['speed', 'pp-ex-speed']
      ].forEach(([key, id]) =>
        host.querySelectorAll(`[data-${key}]`).forEach(b => {
          const on = Number(b.dataset[key]) === Number($(id).value);
          b.classList.toggle('is-on', on);
          b.setAttribute('aria-pressed', on);
        })
      );
    host.addEventListener('click', e => {
      const b = e.target.closest('[data-len], [data-speed]');
      if (!b) return;
      if (b.dataset.len) $('pp-ex-len').value = b.dataset.len;
      else $('pp-ex-speed').value = b.dataset.speed;
      light();
    });
    host.addEventListener('input', light);
    light();

    const go = (b, sign) =>
      runCommand(
        b,
        '/api/printer/control/extrude',
        {
          length: sign * Math.abs(parseFloat($('pp-ex-len').value)),
          speed: parseFloat($('pp-ex-speed').value)
        },
        {
          sending: sign > 0 ? 'Extruding…' : 'Retracting…',
          done: sign > 0 ? 'Extruded' : 'Retracted',
          failed: 'Refused'
        }
      );

    $('pp-extrude-go').addEventListener('click', e => go(e.currentTarget, 1));
    $('pp-retract').addEventListener('click', e => go(e.currentTarget, -1));
  }

  function renderExtrude(s) {
    buildExtrude();
    if (!$('pp-extrude-body')) return;
    const active = s && s.active_toolhead;
    const head = active && s.toolheads ? s.toolheads[active] : null;
    const hot =
      head &&
      (head.can_extrude === true || (head.can_extrude == null && (head.temperature || 0) >= 170));

    setText(
      $('pp-ex-head'),
      !s || !s.state
        ? 'No printer'
        : head
          ? `${active} is on the toolhead · ${formatTemp(head.temperature)}${hot ? '' : ' (too cold to extrude)'}`
          : 'No head is on the toolhead'
    );
    const why = !canDrive(s)
      ? 'Waiting for the printer'
      : s.state === 'printing'
        ? 'Pause the print to extrude.'
        : !head
          ? 'Pick up a head first.'
          : !hot
            ? `Heat ${active} under Temperatures first. Klipper won't extrude below its minimum temperature.`
            : '';

    setText($('pp-ex-why'), why);
    ['pp-extrude-go', 'pp-retract'].forEach(id => {
      const b = $(id);
      if (b.dataset.phase !== 'sending') b.disabled = !canDrive(s) || !!why;
    });
    const pick = $('pp-ex-pick');
    const heads = Object.keys((s && s.toolheads) || {});
    const sig = heads.join() + active + (busy(s) ? 'b' : '');

    // a press in it comes first; the next reading draws it
    if (pick.dataset.sig !== sig && !pressedIn(pick)) {
      pick.dataset.sig = sig;
      pick.innerHTML = heads
        .map(
          th =>
            `<button type="button" class="pchip${th === active ? ' is-on' : ''}" data-pick="${esc(th)}" ${th === active || busy(s) ? 'disabled' : ''}>${th === active ? esc(I18n.t('{head} on the toolhead', { head: th })) : `Pick up ${esc(th)}`}</button>`
        )
        .join('');
      pick.querySelectorAll('[data-pick]').forEach(b =>
        b.addEventListener('click', () => {
          if (
            !confirm(
              `Change to ${b.dataset.pick}? The printer parks the current head and picks up ${b.dataset.pick}.`
            )
          )
            return;

          runCommand(
            b,
            '/api/printer/control/tool',
            { toolhead: b.dataset.pick },
            {
              sending: 'Changing…',
              done: `${b.dataset.pick} picked up`,
              failed: 'Head change refused',
              expect: st => st.active_toolhead === b.dataset.pick
            }
          );
        })
      );
    }
  }

  function slider(id, label, min, max, stepSize, unit, path, key) {
    return `<div class="tn-row" data-tune="${id}">
      <label for="pp-${id}">${label}</label>
      <input type="range" id="pp-${id}" min="${min}" max="${max}" step="${stepSize}" data-path="${path}" data-key="${key}">
      <output for="pp-${id}" id="pp-${id}-out"></output><span class="tn-unit">${unit}</span>
    </div>`;
  }

  function buildTune() {
    const host = $('pp-tune-body');
    if (!host || host.dataset.built) return;
    host.dataset.built = '1';
    host.innerHTML = `
      ${slider('speed', 'Speed', 10, 300, 5, '%', '/api/printer/control/speed', 'percent')}
      ${slider('flow', 'Flow', 50, 150, 1, '%', '/api/printer/control/flow', 'percent')}
      ${slider('fan', 'Part fan', 0, 100, 5, '%', '/api/printer/control/fan', 'percent')}
      <form class="tn-form" id="pp-pa"><label for="pp-pa-val">Pressure advance <span id="pp-pa-head"></span></label>
        <input type="number" id="pp-pa-val" min="0" max="1" step="0.001" inputmode="decimal">
        <button class="btn small" type="submit">Set</button></form>
      <form class="tn-form" id="pp-limits"><label>Max speed <input type="number" id="pp-vel" min="1" step="10" inputmode="numeric" aria-label="Max speed, mm/s"> mm/s</label>
        <label>Acceleration <input type="number" id="pp-acc" min="1" step="100" inputmode="numeric" aria-label="Max acceleration, mm/s²"> mm/s²</label>
        <button class="btn small" type="submit">Set</button></form>
      <p class="field-hint" id="pp-tune-note"></p>`;
    host.querySelectorAll('input[type=range]').forEach(r => {
      r.addEventListener('input', () => {
        r.dataset.touched = '1';
        setText($(`${r.id}-out`), r.value);
      });

      // sent on letting go
      r.addEventListener('change', async () => {
        const sent = await runCommand(
          null,
          r.dataset.path,
          { [r.dataset.key]: parseFloat(r.value) },
          {
            sending: '',
            done: `${r.closest('.tn-row').querySelector('label').textContent} set to ${r.value}%`,
            failed: 'Refused'
          }
        );

        delete r.dataset.touched;
        if (sent.ok) return;
        undoChange(r);
        setText($(`${r.id}-out`), r.value);
      });
    });

    $('pp-pa').addEventListener('submit', e => {
      e.preventDefault();
      const th = state && state.active_toolhead;

      if (!th) {
        toast('Pick up a head first: pressure advance is set per head', 'warn');
        return;
      }
      runCommand(
        e.target.querySelector('button'),
        '/api/printer/control/pressure-advance',
        { toolhead: th, value: parseFloat($('pp-pa-val').value) },
        { sending: 'Setting…', done: `Pressure advance for ${th} set`, failed: 'Refused' }
      );
    });

    $('pp-limits').addEventListener('submit', e => {
      e.preventDefault();
      runCommand(
        e.target.querySelector('button'),
        '/api/printer/control/limits',
        { velocity: $('pp-vel').value, accel: $('pp-acc').value },
        { sending: 'Setting…', done: 'Limits set', failed: 'Refused' }
      );
    });
  }

  function renderTune(s) {
    buildTune();
    const host = $('pp-tune-body');
    if (!host) return;
    const t = (s && s.tuning) || {};

    const put = (id, v) => {
      const r = $(`pp-${id}`);
      if (!r) return;
      r.disabled = !canDrive(s) || v == null;
      if (r.dataset.touched || document.activeElement === r || v == null) {
        if (v == null) setText($(`pp-${id}-out`), '—');
        return;
      }
      const val = String(Math.round(v * 100));
      if (r.value !== val) r.value = val;
      if (r.defaultValue !== val) r.defaultValue = val; // what a refused change goes back to
      setText($(`pp-${id}-out`), val);
    };

    put('speed', t.speed_factor);
    put('flow', t.extrude_factor);
    put('fan', t.part_fan);
    const th = s && s.active_toolhead;
    const pa = th && s.toolheads[th] ? s.toolheads[th].pressure_advance : null;

    setText($('pp-pa-head'), th ? `(${th})` : '');
    if (document.activeElement !== $('pp-pa-val')) $('pp-pa-val').value = pa != null ? pa : '';
    if (document.activeElement !== $('pp-vel') && t.max_velocity != null)
      $('pp-vel').value = Math.round(t.max_velocity);
    if (document.activeElement !== $('pp-acc') && t.max_accel != null)
      $('pp-acc').value = Math.round(t.max_accel);
    host.querySelectorAll('form button').forEach(b => {
      if (b.dataset.phase !== 'sending') b.disabled = !canDrive(s);
    });
    setText(
      $('pp-tune-note'),
      t.part_fan_rpm ? `Part fan at ${Math.round(t.part_fan_rpm)} rpm.` : ''
    );
  }

  function renderMacros(s) {
    const host = $('pp-macros-body');
    if (!host) return;
    const t = (s && s.tuning) || {};
    const sig = JSON.stringify([t.macros, canDrive(s), busy(s)]);
    if (host.dataset.sig === sig) return;
    host.dataset.sig = sig;
    if (!canDrive(s)) {
      host.innerHTML = '<p class="log-empty">Waiting for the printer.</p>';
      return;
    }
    const off = busy(s) ? 'disabled' : '';

    host.innerHTML = `
      <div class="mc-main">
        <button type="button" class="btn" data-act="motors-off" ${off}>Motors off</button>
      </div>
      ${
        (t.macros || []).length
          ? `<p class="mc-label">Your printer's macros</p>
        ${(window.PrinterExtras
          ? PrinterExtras.groupMacros(t.macros)
          : [{ group: '', items: t.macros }]
        )
          .map(
            g => `<div class="mc-group">
          ${g.group ? `<h3 class="mc-group-h">${esc(g.group)}</h3>` : ''}
          <div class="mc-list mc-rows">${g.items.map(m => `<button type="button" class="pchip mc-macro" data-macro="${esc(m)}" ${off}><span class="mc-name">${esc(m.replace(/_/g, ' ').toLowerCase())}</span><span class="mc-desc"></span><span class="mc-risk" hidden>asks first</span></button>`).join('')}</div></div>`
          )
          .join('')}
        <p class="field-hint">A macro marked … takes settings: press it to fill them in. One marked "asks first" checks with you before it runs.</p>`
          : '<p class="field-hint">This printer lists no macros of its own.</p>'
      }
      ${busy(s) ? '<p class="field-hint">Motors off and the printer\'s own macros wait until the print ends: a macro\'s own text can move the head or change what is loaded.</p>' : ''}`;
    host.querySelectorAll('[data-act]').forEach(b =>
      b.addEventListener('click', () => {
        runCommand(
          b,
          `/api/printer/control/${b.dataset.act}`,
          {},
          { sending: 'Turning off…', done: 'Motors off', failed: 'Refused' }
        );
      })
    );
    host.querySelectorAll('[data-macro]').forEach(b =>
      b.addEventListener('click', () => {
        if (window.PrinterExtras && PrinterExtras.macroClicked(b)) return;
        if (window.PrinterExtras && !PrinterExtras.askFirst(b.dataset.macro)) return;
        runCommand(
          b,
          '/api/printer/control/macro',
          { name: b.dataset.macro },
          {
            sending: 'Running…',
            done: `${b.dataset.macro} ran`,
            failed: `${b.dataset.macro} refused`
          }
        );
      })
    );
  }

  function renderHeaters(s) {
    const pre = $('pp-presets');
    if (pre && !pre.dataset.built) {
      pre.dataset.built = '1';
      const list = presets();

      pre.innerHTML =
        list
          .map(
            (p, i) =>
              `<button type="button" class="pchip" data-preset="${i}" title="${esc(p.name)}: nozzle ${p.nozzle} °C, bed ${p.bed} °C">${esc(p.name)}</button>`
          )
          .join('') + '<button type="button" class="pchip" data-preset="off">Cool down</button>';
      pre.querySelectorAll('[data-preset]').forEach(b =>
        b.addEventListener('click', async () => {
          const st = state;
          const heads = Object.keys(st.toolheads || {});

          if (b.dataset.preset === 'off') {
            for (const th of heads)
              await runCommand(
                null,
                '/api/printer/control/temperature',
                { toolhead: th, target: 0 },
                { sending: '', done: `${th} off`, failed: `${th} refused` }
              );

            await runCommand(
              b,
              '/api/printer/control/bed-temperature',
              { target: 0 },
              { sending: 'Cooling…', done: 'Bed off', failed: 'Bed refused' }
            );

            return;
          }

          const p = presets()[parseInt(b.dataset.preset, 10)];
          const th = st.active_toolhead || heads[0];

          await runCommand(
            null,
            '/api/printer/control/temperature',
            { toolhead: th, target: p.nozzle },
            {
              sending: '',
              done: `${th} heating to ${formatTemp(p.nozzle)}`,
              failed: `${th} refused`
            }
          );
          await runCommand(
            b,
            '/api/printer/control/bed-temperature',
            { target: p.bed },
            {
              sending: 'Heating…',
              done: `Bed heating to ${formatTemp(p.bed)}`,
              failed: 'Bed refused'
            }
          );
        })
      );
    }

    if (pre)
      pre.querySelectorAll('[data-preset]').forEach(b => {
        if (b.dataset.phase !== 'sending') b.disabled = !canDrive(s);
      });

    const bed = $('pp-bed');
    if (!bed) return;
    if (!bed.dataset.built) {
      bed.dataset.built = '1';
      bed.innerHTML = `<span class="stat-key">Bed</span><b id="pp-bed-now">—</b><span class="stat-foot" id="pp-bed-target"></span>
        <form id="pp-bed-form" class="inline-form"><label class="sr-only" for="pp-bed-in">Bed target temperature</label>
        <input type="number" id="pp-bed-in" inputmode="decimal" placeholder="target"><button class="btn small" type="submit">Set</button></form>`;
      $('pp-bed-form').addEventListener('submit', e => {
        e.preventDefault();
        const raw = parseFloat($('pp-bed-in').value);

        if (Number.isNaN(raw)) {
          toast('Type a bed temperature first', 'warn');
          return;
        }
        const c = tempUnit === 'F' ? ((raw - 32) * 5) / 9 : raw;

        runCommand(
          e.target.querySelector('button'),
          '/api/printer/control/bed-temperature',
          { target: c },
          { sending: 'Setting…', done: `Bed target set to ${formatTemp(c)}`, failed: 'Bed refused' }
        ).then(r => {
          if (r.ok) $('pp-bed-in').value = '';
        });
      });
    }

    setText($('pp-bed-now'), s && s.bed_temperature != null ? formatTemp(s.bed_temperature) : '—');
    setText(
      $('pp-bed-target'),
      s && s.bed_target ? `target ${formatTemp(s.bed_target)}` : 'heater off'
    );
    const extra =
      s && s.tuning
        ? [...(s.tuning.sensors || []), ...(s.tuning.fans || []).filter(f => f.temperature != null)]
        : [];
    let more = $('pp-sensors');

    if (!more) {
      more = document.createElement('p');
      more.id = 'pp-sensors';
      more.className = 'pp-sensors field-hint';
      bed.after(more);
    }

    // Fan speeds live in Fans, lights and sensors; this line is for temperatures only.
    setText(more, extra.map(x => `${x.name} ${formatTemp(x.temperature)}`).join(' · '));
  }

  function renderPage(s) {
    renderHead(s);
    renderMove(s);
    renderHeaters(s);
    renderExtrude(s);
    renderTune(s);
    renderMacros(s);
  }

  /* Preferences tab: the choices above, kept in this browser. */
  function initPrefs() {
    const start = $('pref-start'),
      stepSel = $('pref-step'),
      camBox = $('pref-cam'),
      cel = $('pref-celebrate');
    if (!start) return;
    start.value = store.get('dejavu1.pref.start') || 'last';
    start.onchange = () => {
      store.set('dejavu1.pref.start', start.value);
      toast('Saved: Deja Vu1 opens there next time', 'ok');
    };
    stepSel.value = String(step());

    stepSel.onchange = () => {
      store.set(STEP_KEY, stepSel.value);
      const host = $('pp-move-body');
      host &&
        host
          .querySelectorAll('[data-step]')
          .forEach(b => b.setAttribute('aria-checked', String(b.dataset.step === stepSel.value)));
    };

    camBox.checked = store.get('dejavu1.pref.cam') !== 'off';

    camBox.onchange = () => {
      store.set('dejavu1.pref.cam', camBox.checked ? 'on' : 'off');
      cams.forEach(c => {
        store.set(`dejavu1.cam.${c.host.dataset.cam}`, camBox.checked ? 'on' : 'off');
        c.on = camBox.checked;
      });
      syncCams();
    };

    cel.checked = store.get('dejavu1.pref.celebrate') !== 'off';
    cel.onchange = () => store.set('dejavu1.pref.celebrate', cel.checked ? 'on' : 'off');

    const draw = list => {
      $('pref-presets').innerHTML = list
        .map(
          (p, i) => `<div class="pref-preset" data-i="${i}">
        <label>Name <input type="text" maxlength="12" value="${esc(p.name)}" data-k="name"></label>
        <label>Nozzle °C <input type="number" min="0" max="300" step="1" value="${esc(p.nozzle)}" data-k="nozzle"></label>
        <label>Bed °C <input type="number" min="0" max="120" step="1" value="${esc(p.bed)}" data-k="bed"></label></div>`
        )
        .join('');
    };

    draw(presets());

    $('pref-presets-save').onclick = () => {
      const list = [...document.querySelectorAll('#pref-presets .pref-preset')]
        .map(row => {
          const v = k => row.querySelector(`[data-k="${k}"]`).value;
          return { name: v('name').trim(), nozzle: Number(v('nozzle')), bed: Number(v('bed')) };
        })
        .filter(p => p.name);
      const bad = list.find(p => !(p.nozzle >= 0 && p.nozzle <= 300 && p.bed >= 0 && p.bed <= 120));

      if (bad) {
        toast(`${bad.name}: nozzle 0 to 300 °C, bed 0 to 120 °C`, 'warn');
        return;
      }
      store.set(PRESET_KEY, JSON.stringify(list));
      const pre = $('pp-presets');

      if (pre) {
        delete pre.dataset.built;
        renderHeaters(state);
      }
      toast('Warm-up buttons saved', 'ok');
    };

    $('pref-presets-reset').onclick = () => {
      store.set(PRESET_KEY, '');
      draw(DEFAULT_PRESETS);
      const pre = $('pp-presets');
      if (pre) {
        delete pre.dataset.built;
        renderHeaters(state);
      }
    };
  }

  function init() {
    initPrefs();
    document.querySelectorAll('.pcam[data-cam]').forEach(initCam);
    document.addEventListener('click', e => {
      const discard = e.target.closest('[data-resume-discard]');
      if (discard) {
        discardSaved(discard);
        return;
      }
      const screen = e.target.closest('[data-screen-switch]');

      if (screen) {
        switchScreen(screen);
        return;
      }
      const open = e.target.closest('[data-open-printer]');

      if (open) {
        if (
          window.Workshop &&
          Workshop.selectPrinter &&
          open.dataset.openPrinter !== currentPrinter
        )
          Workshop.selectPrinter(open.dataset.openPrinter);
        else showTab('control');

        return;
      }

      if (e.target.closest('[data-go-printer]')) showTab('control');
      const tab = e.target.closest('[data-open-tab]');
      if (tab) showTab(tab.dataset.openTab);
    });

    $('pp-estop')?.addEventListener('click', e => {
      if (
        !confirm(
          'Emergency stop? Every motor and heater stops at once and any print is lost. The printer then needs a firmware restart.'
        )
      )
        return;

      runCommand(
        e.currentTarget,
        '/api/printer/control/estop',
        {},
        { sending: 'Stopping…', done: 'Emergency stop sent', failed: 'Emergency stop failed' }
      );
    });

    window.addEventListener('dv-state', e => {
      // A camera that gave up without a printer starts when one connects.
      const wasLive = !!(state && state.state && !state.link_lost);
      state = e.detail;
      if (!wasLive && state && state.state && !state.link_lost) setTimeout(syncCams, 0);
      drawSafely('Right now', () => renderNow(state));
      drawSafely('Temperatures', () => renderTemps(state));
      drawSafely('The printer page', () => renderPage(state));
    });

    window.addEventListener('dv-fleet', e => {
      fleet = e.detail || [];
      drawSafely('Your printers', renderPrinters);
    });
    window.addEventListener('dv-tab', () => setTimeout(syncCams, 0));
    window.addEventListener('dv-section', () => setTimeout(syncCams, 0));
    document.addEventListener('visibilitychange', syncCams);

    // A camera that failed waits for the next screen change. Demo data or
    // another printer is a new source, so ask again at once.
    const restartCams = () => {
      cams.forEach(c => {
        if (c.on) stopCam(c, 'Connecting…');
      });
      setTimeout(syncCams, 0);
    };

    window.addEventListener('dv-printer', restartCams);
    const demoBox = $('demo-toggle');
    if (demoBox) demoBox.addEventListener('change', restartCams);
    setTimeout(syncCams, 0);
    renderNow(null);
    renderTemps(null);
    renderPrinters();
    renderPage(null);
    readOnPrinter();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  // A player somebody else made (the AI page's print watch). The caller keeps
  // the node and puts it back after it redraws.
  function attachCam(host) {
    if (!host.dataset.cam) host.dataset.cam = 'extra';
    const cam = initCam(host);
    setTimeout(() => syncCam(cam), 0);
    return cam;
  }

  // What the Printer screen (cockpit.js) shows under This print: the halted
  // print the U1 still holds.
  const notes = s => (s ? resumeCard(s) : '');

  return { presets, DEFAULT_PRESETS, PRESET_KEY, hoursWords, syncCams, attachCam, notes };
})();
