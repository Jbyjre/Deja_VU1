/* wall-logic.js: the decisions behind the Printers screen's camera pictures (wall.js draws them).
 *
 * Words and timing only: no page, no requests, so Node can run it (tests/test_wall_logic.py). Loads before wall.js.
 * A picture is a still from `GET /api/camera/snapshot?printer=<id>`, one per printer, fetched a few at a time, only for a printer
 * whose tile is on screen, so a wall of twelve printers asks for about four pictures a second at most and none while the screen
 * is hidden. */
const WallLogic = (() => {
  const REFRESH_MS = 3000; // a new picture for each printer this often
  const OLD_AFTER_S = 12; // a picture older than this is called old, never live
  const MAX_IN_FLIGHT = 3; // at most this many pictures are being fetched at once
  const BACKOFF_MAX_MS = 30000; // after failures the wait grows to this

  /* How long ago, in words a person reads at a glance. */
  function ago(seconds) {
    const s = Math.max(0, Math.round(Number(seconds) || 0));
    if (s < 2) return 'just now';
    if (s < 60) return `${s} s ago`;
    if (s < 3600) return `${Math.floor(s / 60)} min ago`;
    return `${Math.floor(s / 3600)} h ago`;
  }

  /* The wait before the next picture: the normal rhythm, then doubling after each failure up to half a minute. */
  function wait(failures) {
    const n = Math.max(0, Math.min(6, Number(failures) || 0));
    return n === 0 ? REFRESH_MS : Math.min(BACKOFF_MAX_MS, REFRESH_MS * Math.pow(2, n));
  }

  /* Which printers get a picture now. Each entry: { id, visible, busy, skip, last (ms of the last try or 0), failures }.
   * Oldest try first, never more than MAX_IN_FLIGHT in the air, never one that is hidden, busy or skipped. */
  function due(entries, now, inFlight) {
    const room = Math.max(0, MAX_IN_FLIGHT - (Number(inFlight) || 0));
    return entries
      .filter(e => e.visible && !e.busy && !e.skip && now - (e.last || 0) >= wait(e.failures))
      .sort((a, b) => (a.last || 0) - (b.last || 0))
      .slice(0, room)
      .map(e => e.id);
  }

  /* What a printer's picture area says. `s`: { pictures (the person's switch), recording (the online demo), moduleOff, lost
   * (the printer is not answering), error (the last failure in the server's words), has (a picture is on show), ageS, demo
   * (the picture is a drawing, not a photo) }. Returns { key, text, tone, note } where `note` is true when the words fill the
   * area (no picture to show) and false when they are a small label over the picture. */
  function caption(s) {
    if (!s.pictures) return { key: 'off', tone: 'idle', note: true, text: 'Camera pictures are off.' };
    if (s.recording) return { key: 'recording', tone: 'idle', note: true, text: 'The online demo is a recording, so it has no camera pictures. Run your own copy to see your printers.' };
    if (s.moduleOff) return { key: 'module', tone: 'idle', note: true, text: 'The Camera module is switched off. Turn it on in Settings.' };
    if (s.has) {
      const age = Number(s.ageS) || 0;
      if (s.lost) return { key: 'lost', tone: 'bad', note: false, text: `Not answering. Last picture ${ago(age)}` };
      if (s.demo) return { key: 'demo', tone: 'idle', note: false, text: 'Demo picture, not a photo' };
      if (age > OLD_AFTER_S) return { key: 'old', tone: 'wait', note: false, text: `Last picture ${ago(age)}` };
      return { key: 'live', tone: 'ok', note: false, text: `Picture ${ago(age)}` };
    }
    if (s.lost) return { key: 'lost', tone: 'bad', note: true, text: 'This printer is not answering, so there is no picture.' };
    if (s.error) return { key: 'error', tone: 'bad', note: true, text: s.error };
    return { key: 'waiting', tone: 'wait', note: true, text: 'Waiting for the first picture…' };
  }

  /* An answer from the server that was not a picture, in words. `body` is its JSON, `status` its HTTP status. */
  function failureWords(status, body) {
    const b = body || {};
    if (b.connected === false && !b.error) return { text: 'No printer is connected.', moduleOff: false };
    const text = b.error ? String(b.error) : (status === 429 ? 'Too many requests at once. Slowing down.' : 'The camera did not answer.');
    return { text, moduleOff: b.module_disabled === true }; // the server's own flag: only the camera route is asked here
  }

  /* A printer's progress as a whole percent for the thin bar, or null when it has none to show. */
  function percent(printer) {
    const p = printer && printer.progress;
    if (typeof p !== 'number' || !isFinite(p) || p < 0) return null;
    return Math.max(0, Math.min(100, Math.round(p * 100)));
  }

  return { REFRESH_MS, OLD_AFTER_S, MAX_IN_FLIGHT, ago, wait, due, caption, failureWords, percent };
})();
window.WallLogic = WallLogic;
