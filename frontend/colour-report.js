/* colour-report.js: the text the colour checker's setup window copies for a message ("If nothing works: copy a report to send").
 *
 * Plain English for whoever helps: what the window, Deja Vu1 and the Pico say. Whatever is in `secrets` (the Wi-Fi name, the
 * password, a pairing code) is blanked wherever it shows up. Pure (no page, no requests), so Node can run it. Loads before
 * colour-setup.js, which gathers the facts (collectDiagnostics) and draws the text. */
const ColourReport = (() => {
  /* Plain text with what this window, the app and the Pico say, for whoever helps. Whatever is in `secrets` (the Wi-Fi
   * name, the password, a pairing code) is blanked wherever it shows up, because the Pico's own sentences can name the
   * Wi-Fi. Kept as English on purpose: it goes to a person who may not read the app's language. */
  function diagnosticsText(d) {
    const out = [];
    const line = text => out.push(text);
    const one = (value, none = 'unknown') =>
      value === undefined || value === null || value === '' ? none : String(value);
    const c = d.connection || {};
    const usb = d.usb || {};
    const hello = usb.hello || null;
    const net = (hello && hello.net) || usb.net || null;

    line(`Deja Vu1 colour checker report, ${one(d.when)}`);
    line(
      `Deja Vu1 ${one(d.version)}; the colour checker firmware this build offers: ${one(d.firmware)}`
    );
    line(
      `Right colour loaded? switched ${d.moduleOff ? 'OFF' : 'on'}; ${d.simulated ? 'a demo printer is selected' : 'a real printer is selected'} (${one(c.printer_id)})`
    );
    line(
      `Addresses this computer offers the Pico: ${(c.addresses || []).join(', ') || 'none found'}; its name ${one(c.name, 'none')}; device lock ${c.device_lock ? 'on' : 'off'}`
    );
    line(
      `Window steps: ${(d.marks || []).map(([key, state]) => `${key} ${one(state)}`).join(', ')}`
    );
    const sensors = d.sensors || [];

    line(`Sensors with a head: ${sensors.length}`);
    for (const x of sensors) {
      const r = x.reading || {};
      const set = r.settings || {};
      const info = r.info || {};
      const cal = x.calibration || {};
      const cmd = x.command;
      line(
        `- ${one(x.toolhead)}: ${one(x.device_id)} / ${one(x.channel_id)} / ${one(x.sensor_id)}; ${one(x.status)}, ${x.age_s == null ? 'no reading' : `reading ${x.age_s} s old`}; ` +
          `via ${one(info.transport)}${info.rssi ? ` ${info.rssi} dBm` : ''}, firmware ${one(info.firmware)}; gain ${one(set.gain)}, light ${one(set.led_ma)} mA, flags ${(r.quality_flags || []).join(' ') || 'none'}; ` +
          `calibration ${one(cal.state)}${cal.message ? ` (${cal.message})` : ''}${cmd ? `; last command ${one(cmd.cmd)} ${one(cmd.state)}: ${one(cmd.message, '')}` : ''}`
      );
    }

    const waiting = d.unassigned || [];

    line(`Sensors waiting for a head: ${waiting.length}`);
    for (const x of waiting) {
      const info = x.info || {};
      line(
        `- ${one(x.device_id)} / ${one(x.channel_id)}; ${Math.round(Number(x.age_s) || 0)} s ago; via ${one(info.transport)}${info.rssi ? ` ${info.rssi} dBm` : ''}, firmware ${one(info.firmware)}`
      );
    }

    line(
      `USB: web serial ${d.serialSupported ? 'available' : 'not available here'}; ${one(usb.status, 'not connected')}${usb.message ? ` ("${usb.message}")` : ''}; readings posted by this page ${one(usb.posted, 0)}; last refusal ${one(usb.refused, 'none')}`
    );
    if (hello)
      line(
        `Pico over USB: ${one(hello.device_id)}, firmware ${one(hello.firmware)}, sensor ${hello.sensor_ready ? 'answering' : 'NOT answering'}`
      );
    if (net) {
      line(
        `Pico's Wi-Fi: ${net.ssid ? 'details saved' : 'no details saved'} (from ${one(net.source)}); joined ${net.joined ? 'yes' : 'no'}; state ${one(net.state)}; address ${one(net.ip, 'none')}; ` +
          `signal ${one(net.rssi, 'none')}; app address(es) ${(net.server || []).join(', ') || 'none'}; paired ${net.paired ? 'yes' : 'no'}`
      );
      if (net.message) line(`Pico says: ${net.message}`);
    }

    if (d.test && d.test.result)
      line(
        `Channel test: ${d.test.result.ok ? 'every band reacted' : `no reaction in ${(d.test.result.silent || []).join(', ')}`}`
      );
    if (d.gainNote)
      line(
        `Brightness: ${d.gainNote.ok === true ? 'ok' : d.gainNote.ok === false ? 'failed' : 'still working'}: ${one(d.gainNote.message, '')}`
      );
    if (d.calNote)
      line(
        `Last reference: ${d.calNote.ok ? 'recorded' : 'not recorded'}: ${one(d.calNote.message, '')}${(d.calNote.notes || []).length ? ` (${d.calNote.notes.join(' ')})` : ''}`
      );
    let text = out.join('\n') + '\n';

    for (const secret of (d.secrets || []).filter(x => typeof x === 'string' && x.length >= 3))
      text = text.split(secret).join('<hidden>');

    return text;
  }

  return { text: diagnosticsText };
})();
window.ColourReport = ColourReport;
