/* twin-sure.js: the one quiet line under the twin that says where what it draws comes from and how old the reading is.
 *
 * It only reads what it is given, so the same words come out in the card, in the Printer room and in the tests
 * (tests/test_twin_sure.py runs this file in Node). Nothing here is a guess: every phrase is a fact the page already holds.
 *
 * say(state, ctx) -> { text, kind: 'ok' | 'warn', parts: [{ part, from }] } or null
 *   state: the printer's state as the page received it.
 *   ctx.follow: what Twin3D.syncInfo() returns while the twin follows the file's G-code, else null.
 *   ctx.posKind: 'exact' | 'homing' | 'last' | 'unknown' (how well the head's place is known).
 *   ctx.layers: 'file' | 'copy' | 'loading' | 'outline' | 'none' (where the print's layers came from); ctx.layersWhy: why they could not be read, or how far a big file has been read; ctx.simplified: the file is so long that its picture was thinned.
 *   ctx.quietFor: seconds since the last live reading, when the link has dropped and the page kept time itself.
 */
const TwinSure = (() => {
  const clock = s => {
    s = Math.max(0, Math.round(s));
    const h = Math.floor(s / 3600),
      m = Math.floor(s / 60) % 60,
      x = s % 60;
    return h
      ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}`
      : `${m}:${String(x).padStart(2, '0')}`;
  };

  /* "just now", "6 s ago", "3 min ago": whole numbers, so the line does not change every quarter second. */
  const ago = s => {
    if (typeof s !== 'number' || !isFinite(s) || s < 0) return '';
    if (s < 1.5) return 'just now';
    if (s < 90) return `${Math.round(s)} s ago`;
    if (s < 5400) return `${Math.round(s / 60)} min ago`;
    return `${Math.round(s / 3600)} h ago`;
  };

  function headFrom(st, ctx) {
    const f = ctx.follow;
    if (ctx.posKind === 'homing') return 'the motion the printer reports while it homes';
    if (ctx.posKind === 'unknown') return 'place unknown, not homed';
    if (ctx.posKind === 'last') return 'where it was last seen, not homed';
    if (f) {
      const at = `${clock(f.play)} of ${clock(f.total)}`;
      if (f.offPath) return 'the printer’s own position, a move outside the file';
      if (f.paused) return `paused at ${at} of the file`;
      if (f.live) {
        const mm =
          typeof f.error_mm === 'number'
            ? ` (within ${f.error_mm < 0.1 ? '0.1' : f.error_mm.toFixed(1)} mm)`
            : '';
        return `in step with the file, ${at}${mm}`;
      }

      return `following the file from where the printer reads, ${at}`;
    }

    if (st.position_source === 'commanded')
      return 'the last place it was told to go, no live position reported';

    return 'the printer’s live position';
  }

  function layersFrom(ctx) {
    switch (ctx.layers) {
      case 'file':
        return ctx.simplified
          ? 'the printer’s own file, simplified because it is so long'
          : 'the printer’s own file';
      case 'copy':
        return ctx.simplified
          ? 'this computer’s copy of the file, simplified because it is so long'
          : 'this computer’s copy of the file';
      case 'loading':
        return ctx.layersWhy ? String(ctx.layersWhy).slice(0, 120) : 'still being read';
      case 'outline':
        return ctx.layersWhy
          ? `outlines only (${String(ctx.layersWhy).slice(0, 120)})`
          : 'outlines only, the file was not read';
      default:
        return '';
    }
  }

  function say(st, ctx = {}) {
    if (!st || typeof st !== 'object') return null;
    const parts = [];
    let kind = 'ok';

    if (st.link_lost) {
      const when = ago(ctx.quietFor);
      return {
        text: `No live link: showing the last reading${when ? `, from ${when}` : ''}`,
        kind: 'warn',
        parts: [{ part: 'Everything', from: `the last reading${when ? `, from ${when}` : ''}` }]
      };
    }

    if (st.real !== true) {
      return {
        text: 'A practice printer: the simulation drives everything shown',
        kind: 'ok',
        parts: [{ part: 'Everything', from: 'the practice printer’s simulation' }]
      };
    }

    parts.push({ part: 'Head', from: headFrom(st, ctx) });
    if (['printing', 'paused', 'complete'].includes(st.state)) {
      const l = layersFrom(ctx);
      if (l) parts.push({ part: 'Layers', from: l });
      if (ctx.layers === 'outline') kind = 'warn';
    }

    if (
      ctx.posKind === 'last' ||
      ctx.posKind === 'unknown' ||
      (ctx.follow && (ctx.follow.offPath || ctx.follow.paused))
    )
      kind = 'warn';

    const age = st.reading_age_s;
    let reading;

    if (typeof age === 'number' && age >= 5 && st.state === 'printing') {
      reading = `no new reading for ${Math.round(age)} s`;
      kind = 'warn';
    } else if (st.reading_directly) reading = 'asked directly, its updates stopped';
    else if (typeof age === 'number') reading = ago(age);

    if (reading) parts.push({ part: 'Reading', from: reading });

    return { text: parts.map(p => `${p.part}: ${p.from}`).join(' · '), kind, parts };
  }

  return { say, clock, ago };
})();
if (typeof window !== 'undefined') window.TwinSure = TwinSure;
