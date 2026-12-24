// The USB route for the colour checker. A Pico plugged into this computer
// prints one line per reading ("DV1 {json}"). With Web Serial (Chrome and
// Edge, on localhost) this page reads them, posts each reading to the app and
// sends the Pico commands down the same cable. It starts when you press
// Connect, or by itself if you allowed it before and the Pico is plugged in.
// On Wi-Fi the Pico posts its own readings.
//
// The Pico has no clock, so readings are stamped here in whole seconds on the
// app's clock (`server_time`), not in the future and each time once.
const ColourBridge = (() => {
  // Adafruit's USB vendor id, which CircuitPython boards (the Pico W among
  // them) report
  const VENDOR = 0x239a;
  const KEY = 'dejavu1.colour.usb';
  const MAX_LINE = 65536;
  const listeners = new Set();
  const state = {
    status: 'off',
    message: '',
    hello: null,
    net: null,
    lastReading: null,
    posted: 0,
    refused: '',
    unassigned: false,
    viaWifi: false
  };
  let port = null;
  let reader = null;
  let writer = null;
  let offset = null;
  let lastStamp = 0;
  let waiting = [];
  let closing = false;
  // "device|channel|sensor" of every sensor the app has given a head, from the
  // app's own list
  let assigned = null;
  let assignedAt = 0;

  const remembered = () => {
    try {
      return localStorage.getItem(KEY) === '1';
    } catch (_) {
      return false;
    }
  };

  const remember = on => {
    try {
      on ? localStorage.setItem(KEY, '1') : localStorage.removeItem(KEY);
    } catch (_) {
      /* private window */
    }
  };

  function supported() {
    return 'serial' in navigator && window.isSecureContext !== false;
  }

  // Why USB isn't available here, or ''.
  function why() {
    if (!('serial' in navigator)) {
      return window.isSecureContext === false
        ? "Chrome only allows USB on this computer's own address. Open Deja Vu1 at http://localhost:8000 on the computer the Pico is plugged into."
        : 'This browser cannot talk to a USB device. Use Chrome or Edge on a computer, or use the Wi-Fi route.';
    }

    return '';
  }

  // One line from the Pico -> an object, or null for anything that is not ours
  // (the console's own chatter).
  function parseLine(line) {
    const text = String(line).replace(/\r$/, '');
    if (!text.startsWith('DV1 ')) return null;
    try {
      const body = JSON.parse(text.slice(4));
      return body && typeof body === 'object' && !Array.isArray(body) && typeof body.t === 'string'
        ? body
        : null;
    } catch (_) {
      return null;
    }
  }

  // A capture time in whole seconds on the app's clock that doesn't go back or
  // repeat.
  function stamp(now = Date.now()) {
    const seconds = Math.floor(now / 1000) + (offset || 0);
    lastStamp = Math.max(seconds, lastStamp + 1);
    return lastStamp;
  }

  function set(status, message) {
    state.status = status;
    state.message = message;
    emit();
  }

  function emit() {
    listeners.forEach(fn => {
      try {
        fn(state);
      } catch (err) {
        console.error(err);
      }
    });
  }

  function on(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  // Every reading off the cable, one by one. `on` hears of changes in the
  // link; it does not fire for each reading.
  const readers = new Set();

  function onReading(fn) {
    readers.add(fn);
    return () => readers.delete(fn);
  }

  // Which sensors have a head, and the app's clock, from one ordinary read.
  // Asked at most every 10 seconds.
  async function loadAssigned(force) {
    if (!force && assigned && Date.now() - assignedAt < 10000) return;
    const status = await getJSON(api('/api/colorcheck/sensors')).catch(() => null);
    if (!status) return;
    assigned = new Set(
      (status.sensors || []).map(x => `${x.device_id}|${x.channel_id}|${x.sensor_id}`)
    );
    assignedAt = Date.now();
    if (Number.isInteger(status.server_time))
      offset = status.server_time - Math.floor(Date.now() / 1000);
  }

  // At most one a second (the app keeps whole seconds), and only the newest of
  // those that wait. On a busy computer several arrive at once, and the app
  // refuses a reading older than its last or ahead of its clock.
  let posting = false,
    waitingReading = null;

  async function post(reading) {
    waitingReading = reading;
    if (posting) return;
    posting = true;
    try {
      while (waitingReading) {
        const early = (lastStamp + 1 - (offset || 0)) * 1000 - Date.now();
        if (early > 0) await new Promise(done => setTimeout(done, Math.min(early, 2000)));
        const newest = waitingReading;
        waitingReading = null;
        await postOne(newest);
      }
    } finally {
      posting = false;
    }
  }

  async function postOne(reading) {
    if (!state.hello || !currentPrinter || demoOn) return;

    // A Pico that already posts over Wi-Fi would send every reading twice, and
    // the app would refuse the second. The cable then serves setup and
    // commands.
    // While it tries a new Wi-Fi, its first reading may already be there.
    if (viaWifi() || tryingWifi()) return;
    await loadAssigned(false);
    if (viaWifi() || tryingWifi()) return;

    // A sensor without a head isn't posted: the setup window lists it from the
    // cable, and the app would refuse the reading every two seconds.
    state.unassigned =
      !assigned || !assigned.has(`${reading.device_id}|${reading.channel_id}|${reading.sensor_id}`);
    if (state.unassigned) return;
    const body = {
      version: 1,
      simulated: false,
      captured_at: stamp(),
      calibrated: null,
      device_id: reading.device_id,
      channel_id: reading.channel_id,
      sensor_id: reading.sensor_id,
      sensor_model: reading.sensor_model,
      raw: reading.raw,
      quality_flags: reading.quality_flags || [],
      settings: reading.settings,
      info: { firmware: String((state.hello || {}).firmware || ''), transport: 'usb' }
    };
    const reply = await postJSON(api('/api/colorcheck/readings'), body);

    if (reply.ok) {
      state.posted += 1;
      state.refused = '';
      offset = reply.body.server_time - Math.floor(Date.now() / 1000);
    } else if (/repeated or older/.test((reply.body && reply.body.error) || '')) {
      state.refused = ''; // the Pico's own Wi-Fi was faster with a newer one
    } else {
      state.refused = (reply.body && reply.body.error) || 'Deja Vu1 refused that reading.';
      if (/clock/i.test(state.refused)) offset = null;
      assignedAt = 0; // look again: it may have been unassigned
    }

    emit();
  }

  const viaWifi = () => !!(state.net && state.net.state === 'ok' && state.net.joined);
  const tryingWifi = () => waiting.some(item => /^wifi_(set|test)$/.test(item.cmd));

  function handle(message) {
    if (message.t === 'hello') {
      state.hello = message;
      state.net = message.net || null;
      set(
        'connected',
        message.sensor_ready
          ? 'Pico found, sensor answering.'
          : 'Pico found, but the sensor is not answering. Check its four wires.'
      );
    } else if (message.t === 'reading') {
      state.lastReading = message;
      if (state.status !== 'reading') set('reading', 'Readings are arriving over USB.');
      state.viaWifi = viaWifi();
      post(message);
      readers.forEach(fn => {
        try {
          fn(message);
        } catch (err) {
          console.error(err);
        }
      });
    } else if (message.t === 'error') {
      set('trouble', message.message || 'The Pico reported a problem.');
    } else if (message.t === 'net') {
      state.net = message;
      emit();
    }

    if (message.t === 'ack' || message.t === 'autogain') {
      if (message.net) state.net = message.net;
      waiting = waiting.filter(item => {
        if (item.cmd !== message.cmd) return true;
        clearTimeout(item.timer);
        item.resolve(message);
        return false;
      });
    }
  }

  async function readLoop() {
    const decoder = new TextDecoder();
    let buffer = '';

    while (port && port.readable && !closing) {
      reader = port.readable.getReader();
      try {
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let cut;
          while ((cut = buffer.indexOf('\n')) >= 0) {
            const parsed = parseLine(buffer.slice(0, cut));
            buffer = buffer.slice(cut + 1);
            if (parsed) handle(parsed);
          }

          if (buffer.length > MAX_LINE) buffer = '';
        }
      } catch (error) {
        // A non-fatal read error (framing, overflow) leaves port.readable
        // usable; a fatal one (unplugged) nulls it.
        if (closing) break;
      } finally {
        try {
          reader.releaseLock();
        } catch (_) {
          /* already released */
        }

        reader = null;
      }
    }

    if (!closing) {
      port = null;
      writer = null;
      state.hello = null;
      state.lastReading = null;
      set('off', 'The Pico was unplugged.');
    }
  }

  async function open(chosen) {
    port = chosen;
    closing = false;
    state.hello = null;
    set('opening', 'Opening the USB connection…');
    try {
      await port.open({ baudRate: 115200 });
      // CircuitPython counts the host as connected only while DTR is asserted.
      await port.setSignals({ dataTerminalReady: true, requestToSend: true }).catch(() => {});
    } catch (error) {
      port = null;
      const busy = /busy|in use|Failed to open/i.test(String(error && error.message));
      set(
        'off',
        busy
          ? 'The USB port is busy. Close other pages or programs that show the Pico (a serial console, code.circuitpython.org, Mu) and try again.'
          : `Could not open the USB port (${error && error.message ? error.message : error}).`
      );
      return false;
    }

    writer = port.writable.getWriter();
    remember(true);
    set('connected', 'Connected. Waiting for the Pico to say hello…');
    readLoop();
    await send({ cmd: 'hello' });

    return true;
  }

  /* Ask for a port (a click is needed) or reuse one this page was allowed before. */
  async function connect({ choose = true } = {}) {
    if (!supported()) {
      set('off', why());
      return false;
    }
    if (port) return true;
    const known = (await navigator.serial.getPorts()).filter(
      p => (p.getInfo().usbVendorId || VENDOR) === VENDOR
    );
    if (known.length && !choose) return open(known[0]);

    // No remembered port is plugged in, and a browser lets only a click ask
    // for one, so wait.
    if (!choose) return false;
    try {
      return await open(await navigator.serial.requestPort({ filters: [{ usbVendorId: VENDOR }] }));
    } catch (error) {
      set(
        'off',
        error && error.name === 'NotFoundError'
          ? 'No port was chosen. Plug the Pico in with a USB cable that carries data, then press Connect again.'
          : `Could not ask for a USB port (${error && error.message ? error.message : error}).`
      );
      return false;
    }
  }

  // On page load: reconnect if it was connected before and the Pico is still
  // plugged in.
  async function resume() {
    if (!supported() || !remembered() || port || lent) return;
    try {
      await connect({ choose: false });
    } catch (_) {
      /* nothing plugged in: stay quiet */
    }
  }

  async function disconnect() {
    remember(false);
    await release('Disconnected.');
  }

  /* Close the port without forgetting it, so it can be opened again later. */
  async function release(message) {
    closing = true;
    waiting.forEach(item => {
      clearTimeout(item.timer);
      item.resolve(null);
    });
    waiting = [];
    try {
      if (reader) await reader.cancel();
    } catch (_) {
      /* done */
    }

    try {
      if (writer) {
        writer.releaseLock();
      }
    } catch (_) {
      /* done */
    }

    try {
      if (port) await port.close();
    } catch (_) {
      /* done */
    }

    port = null;
    writer = null;
    reader = null;
    state.hello = null;
    state.lastReading = null;
    set('off', message);
  }

  // One page at a time can hold the cable. The bench test page (bench.html)
  // asks the others to let go when it opens ("take") and hands it back when it
  // closes ("give"), so nobody gets "the USB port is busy".
  const channel =
    typeof BroadcastChannel === 'function' ? new BroadcastChannel('dejavu1.colour') : null;
  let lent = false;

  if (channel) {
    channel.addEventListener('message', event => {
      if (event.data === 'take') {
        lent = true; // also stops a reconnect that is still waiting to happen
        if (port) release('The bench test page is using the USB cable.');
      } else if (event.data === 'give' && lent) {
        lent = false;
        setTimeout(resume, 800); // the other page needs a moment to close the port
      }
    });
  }

  const take = () => {
    if (channel) channel.postMessage('take');
  };

  const give = () => {
    if (channel) channel.postMessage('give');
  };

  async function send(body) {
    if (!writer) return false;
    await writer.write(new TextEncoder().encode(`DV1 ${JSON.stringify(body)}\n`));
    return true;
  }

  /* Send a command and wait for the Pico's answer (null after the time runs out). */
  function request(body, ms = 20000) {
    return new Promise(resolve => {
      if (!writer) return resolve(null);
      const item = {
        cmd: body.cmd,
        resolve,
        timer: setTimeout(() => {
          waiting = waiting.filter(w => w !== item);
          resolve(null);
        }, ms)
      };
      waiting.push(item);
      send(body).catch(() => resolve(null));
    });
  }

  if (supported() && navigator.serial.addEventListener) {
    navigator.serial.addEventListener('disconnect', () => {
      if (port && !closing) {
        /* readLoop notices and reports */
      }
    });
    navigator.serial.addEventListener('connect', () => {
      if (!port) resume();
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    setTimeout(resume, 1500);
  });

  return {
    supported,
    why,
    viaWifi,
    connect,
    disconnect,
    resume,
    send,
    request,
    on,
    onReading,
    state,
    parseLine,
    stamp,
    take,
    give,
    refreshAssignments: () => loadAssigned(true),
    setOffset: value => {
      offset = value;
    },
    remembered
  };
})();
window.ColourBridge = ColourBridge;
