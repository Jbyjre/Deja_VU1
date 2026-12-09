/* The Printers screen's camera pictures (frontend/wall-logic.js) in Node: when a picture is asked for, how often, and the words
 * around it. Prints one line per check ("ok ..." or "FAIL ..."); tests/test_wall_logic.py runs it. */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

globalThis.window = globalThis;
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'frontend', 'wall-logic.js'), 'utf8'), { filename: 'wall-logic.js' });
const W = globalThis.WallLogic;

let failed = 0;
const check = (ok, what) => { console.log((ok ? 'ok   ' : 'FAIL ') + what); if (!ok) failed++; };
const base = { pictures: true, recording: false, moduleOff: false, lost: false, error: '', has: false, ageS: 0, demo: false };

/* how long ago */
check([0, 1, 2, 9, 59, 60, 119, 3599, 3600, 7300].map(W.ago).join('|') === 'just now|just now|2 s ago|9 s ago|59 s ago|1 min ago|1 min ago|59 min ago|1 h ago|2 h ago', 'ages read as just now, seconds, minutes and hours');
check(W.ago(-5) === 'just now' && W.ago('x') === 'just now' && W.ago(undefined) === 'just now', 'a missing or negative age reads as just now');

/* the rhythm */
check(W.wait(0) === W.REFRESH_MS && W.wait(undefined) === W.REFRESH_MS, 'a printer that answers is asked every 3 seconds');
check([1, 2, 3, 4, 5, 6, 50].map(W.wait).join() === '6000,12000,24000,30000,30000,30000,30000', 'after each failure the wait doubles, up to 30 seconds');

const e = (id, extra) => ({ id, visible: true, busy: false, skip: false, last: 0, failures: 0, ...extra });
const now = 100000;
check(W.due([e('a'), e('b'), e('c'), e('d'), e('f')], now, 0).length === W.MAX_IN_FLIGHT, 'at most three pictures are asked for at once');
check(W.due([e('a'), e('b')], now, 2).length === 1 && W.due([e('a')], now, 3).length === 0 && W.due([e('a')], now, 9).length === 0, 'pictures already on their way count against the three');
check(W.due([e('a', { visible: false })], now, 0).length === 0, 'a tile that is off screen is never asked for');
check(W.due([e('a', { busy: true })], now, 0).length === 0, 'a printer whose picture is on its way is not asked again');
check(W.due([e('a', { skip: true })], now, 0).length === 0, 'a printer that is not answering is skipped');
check(W.due([e('a', { last: now - 2999 })], now, 0).length === 0 && W.due([e('a', { last: now - 3000 })], now, 0).length === 1, 'a printer is asked again after 3 seconds, not before');
check(W.due([e('a', { last: now - 4000, failures: 1 })], now, 0).length === 0 && W.due([e('a', { last: now - 6000, failures: 1 })], now, 0).length === 1, 'a printer that failed is asked again after the longer wait');
check(W.due([e('new', { last: 0 }), e('old', { last: now - 20000 }), e('older', { last: now - 40000 }), e('x', { last: now - 30000 })], now, 0).join() === 'new,older,x', 'the printers that waited longest go first');

/* the words */
check(W.caption({ ...base, pictures: false }).key === 'off' && /off/.test(W.caption({ ...base, pictures: false }).text) && W.caption({ ...base, pictures: false }).note, 'with pictures switched off the area says so');
check(W.caption({ ...base, pictures: false, has: true }).key === 'off', 'the switch wins over a picture that is still held');
const rec = W.caption({ ...base, recording: true });
check(rec.key === 'recording' && /recording/.test(rec.text) && /Run your own copy/.test(rec.text), 'the online demo says it has no camera pictures and what to do');
check(W.caption({ ...base, moduleOff: true }).key === 'module' && /Camera module is switched off/.test(W.caption({ ...base, moduleOff: true }).text), 'a switched-off Camera module is named');
check(W.caption(base).key === 'waiting' && W.caption(base).note, 'no picture yet and no trouble: waiting for the first picture');
const err = W.caption({ ...base, error: 'The printer is not connected. Check its address and power' });
check(err.key === 'error' && err.tone === 'bad' && err.text === 'The printer is not connected. Check its address and power', 'a camera that cannot start shows the server\'s own words');
const lostNone = W.caption({ ...base, lost: true });
check(lostNone.key === 'lost' && lostNone.note && /not answering/.test(lostNone.text), 'a printer that is not answering and has no picture says so');
const live = W.caption({ ...base, has: true, ageS: 3 });
check(live.key === 'live' && live.tone === 'ok' && !live.note && live.text === 'Picture 3 s ago', 'a fresh picture is labelled with its age');
const old = W.caption({ ...base, has: true, ageS: W.OLD_AFTER_S + 1 });
check(old.key === 'old' && old.tone === 'wait' && /^Last picture 13 s ago$/.test(old.text), 'a picture older than 12 seconds is called last picture, never live');
check(W.caption({ ...base, has: true, ageS: W.OLD_AFTER_S }).key === 'live', 'exactly 12 seconds is still live');
const lost = W.caption({ ...base, has: true, lost: true, ageS: 90 });
check(lost.key === 'lost' && !lost.note && lost.text === 'Not answering. Last picture 1 min ago', 'a printer that went quiet keeps its last picture with its age');
const demo = W.caption({ ...base, has: true, demo: true, ageS: 1 });
check(demo.key === 'demo' && demo.text === 'Demo picture, not a photo', 'a drawn demo picture is never called a photo');
check(W.caption({ ...base, has: true, error: 'The camera did not answer.', ageS: 30 }).key === 'old', 'a failed refresh keeps the old picture on show, labelled old');

/* what the server said */
check(W.failureWords(200, { connected: false, demo: false }).text === 'No printer is connected.', 'the "not connected" answer is turned into a sentence');
check(W.failureWords(400, { error: 'The printer is not connected. Check its address and power' }).text === 'The printer is not connected. Check its address and power', 'a server error is shown as it came');
const off = W.failureWords(403, { error: 'Module disabled', module_disabled: true });
check(off.moduleOff === true, 'the server\'s module-disabled answer is recognised');
check(W.failureWords(400, { error: 'The printer is not connected. Check its address and power' }).moduleOff === false && W.failureWords(403, { error: 'Module disabled' }).moduleOff === false, 'any other refusal is shown in its own words, never taken for a switched-off module');
check(W.failureWords(429, {}).text === 'Too many requests at once. Slowing down.' && W.failureWords(500, null).text === 'The camera did not answer.', 'an empty answer still gets words');

/* progress */
check(W.percent({ progress: 0.426 }) === 43 && W.percent({ progress: 1 }) === 100 && W.percent({ progress: 0 }) === 0, 'progress is a whole percent');
check(W.percent({}) === null && W.percent(null) === null && W.percent({ progress: -1 }) === null && W.percent({ progress: NaN }) === null, 'no progress is none, never zero');
check(W.percent({ progress: 7 }) === 100, 'a figure past the end is held at 100');

process.exit(failed ? 1 : 0);
