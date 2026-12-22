'use strict';
// Every marketing picture, as a layout in CSS pixels. Words here are checked by render.js (no em dashes, no stock praise,
// nothing that says demo or simulated). Figures come from the code and the docs: say where in a comment next to the figure.
const K = require('./kit.js');

const FINE = 'Independent project. Not made or endorsed by Snapmaker.';
const REPO = 'github.com/Jbyjre/Deja_VU1';
const W = 1600;
const H = 900;

// The cards GitHub and link previews show: what it is, in one sentence, beside Deja Vu1's own screen on a real U1.
const card = (w, h) => () => {
  const left = 60;
  const u = w / 1280;
  const px0 = Math.round(640 * u);
  return (
    K.photo('screen', { x: px0, y: 0, w: w - px0, h, focus: [0.42, 0.42], radius: 0 }) +
    K.brand({ x: left, y: 50, size: 44 }) +
    K.h1('Your own AI, a new screen and a <em>colour checker</em> for your U1.', { x: left, y: Math.round(144 * u), w: Math.round(550 * u), size: Math.round(66 * u) }) +
    K.sub('A free app for the Snapmaker U1, with a slicer built in.', { x: left, y: Math.round(382 * u), w: Math.round(520 * u), size: Math.round(27 * u) }) +
    K.mono('Free · Open source', { x: left, y: h - 98, size: 19 }) +
    K.cap('Independent project. Not made or endorsed by Snapmaker.', { x: left, y: h - 62, size: 15, color: 'var(--faint)' }) +
    K.tag('Real U1, stock firmware', { x: px0 + 24, y: h - 62, size: 19 })
  );
};

// The top of every feature picture: the name, the headline and one line under it.
const top = (head, line, { w = 1408, size = 92, subW = 1408, lineY } = {}) =>
  K.brand({ x: 96, y: 50, size: 32 }) +
  K.h1(head, { x: 96, y: 118, w, size }) +
  (line ? K.sub(line, { x: 96, y: lineY || 118 + size + 20, w: subW, size: 29 }) : '');

// The usual feature picture: words and a numbered list on the left, one zoomed cut of the app on the right with matching
// pins. `plate` is the K.plate spec; `pins` give points in the screenshot's own points and where the number sits (as an
// offset from the plate's left edge, so the badge can sit in the gutter).
const feature = o => () => {
  const left = 96;
  const plateSpec = { ...o.plate };
  if (o.flush) plateSpec.y = H - K.plateHeight(plateSpec.crop, plateSpec.w);
  const map = K.mapper(plateSpec);
  const pins = o.pins.map((p, i) => {
    const at = map(p.at[0], p.at[1]);
    const to = p.off ? [at[0] + p.off[0], at[1] + p.off[1]] : [plateSpec.x - 36, at[1]];
    return { n: i + 1, at, to };
  });
  return (
    K.brand({ x: left, y: 58, size: 34 }) +
    K.mono(REPO, { x: 332, y: 70, size: 17, raw: true, color: 'var(--faint)' }) +
    K.mono(o.tag, { x: left, y: 142, size: 21, color: 'var(--accent)' }) +
    K.h1(o.head, { x: left, y: 184, w: 620, size: o.headSize || 92 }) +
    K.sub(o.sub, { x: left, y: o.subY, w: o.subW || 520, size: 29 }) +
    K.legend(o.legend.map((l, i) => ({ n: i + 1, ...l })), { x: left, y: o.legendY, w: o.legendW || 520, gap: 28 }) +
    K.plate(o.shot, plateSpec) +
    K.pins(pins, { w: W, h: H })
  );
};

// A wide cut of the app along the bottom, bleeding off the edge. The headline is on the left and one sentence on the
// right; `notes` (optional) are three captions between the words and the picture.
const wide = o => () => {
  const left = 96;
  const spec = { x: left, w: 1408, radius: '22px 22px 0 0', ...o.plate };
  spec.y = H - K.plateHeight(spec.crop, spec.w);
  return (
    K.brand({ x: left, y: 58, size: 34 }) +
    K.mono(REPO, { x: 332, y: 70, size: 17, raw: true, color: 'var(--faint)' }) +
    K.mono(o.tag, { x: left, y: 142, size: 21, color: 'var(--accent)' }) +
    K.h1(o.head, { x: left, y: 184, w: o.headW || 800, size: o.headSize || 84 }) +
    K.sub(o.sub, { x: o.subX || 960, y: o.subY || 196, w: o.subW || 544, size: 28 }) +
    (o.notes ? K.notes(o.notes, { x: left, y: o.notesY, w: 1408 }) : '') +
    K.plate(o.shot, spec)
  );
};

const scenes = [
  { name: 'social-preview', w: 1280, h: 640, theme: 'room', body: card(1280, 640) },
  { name: 'social-card', w: 1200, h: 630, theme: 'room', body: card(1200, 630) },

  {
    // The top of the README and the forum post: three things that are new for a U1, each with a real photo.
    name: 'hero',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      K.brand({ x: 96, y: 50, size: 34 }) +
      K.h1('Your own AI, a new screen and<br>a <em>colour checker</em> for your U1.', { x: 96, y: 112, w: 1450, size: 100 }) +
      K.photo('screen', { x: 96, y: 330, w: 560, h: 440, focus: [0.4, 0.4], radius: 22 }) +
      K.photo('strand', { x: 680, y: 330, w: 460, h: 440, focus: [0.62, 0.8], radius: 22 }) +
      K.tag('Worth a look: a loose strand', { x: 700, y: 350, size: 19 }) +
      K.photo('checker-on-printer', { x: 1164, y: 330, w: 340, h: 440, focus: [0.5, 0.45], radius: 22 }) +
      K.cap('<b>Deja Vu1\'s screen</b> on the printer', { x: 100, y: 786, size: 23, color: 'var(--fg)' }) +
      K.cap('<b>Your AI</b> finds a loose strand', { x: 684, y: 786, size: 23, color: 'var(--fg)' }) +
      K.cap('<b>The checker</b> going on', { x: 1168, y: 786, size: 23, color: 'var(--fg)' }) +
      K.cap('Free and open source, with a slicer built in. Photos from a real Snapmaker U1.', { x: 96, y: 838, size: 23 }) +
      K.cap(FINE, { x: 1066, y: 842, size: 17, color: 'var(--faint)' })
  },

  {
    // The parts are in docs/colour-checker.md. No accuracy figure anywhere: the project quotes none.
    name: 'colour-checker',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      top('It reads the colour <em>before you print.</em>', 'The colour checker is a small sensor you build for the side of your U1. Wrong spool? Confirm Print tells you.') +
      K.photo('checker-build', { x: 96, y: 300, w: 330, h: 390, focus: [0.5, 0.55], radius: 22 }) +
      K.photo('checker-on-printer', { x: 450, y: 300, w: 500, h: 390, focus: [0.4, 0.52], radius: 22 }) +
      K.photo('checker-reading', { x: 974, y: 300, w: 530, h: 390, focus: [0.5, 0.2], radius: 22 }) +
      K.steps(
        [
          ['Print the case', 'Add an AS7341 colour sensor and a Pico W.'],
          ['Hang it on the U1', 'Filament runs past the sensor.'],
          ['Read it in the app', 'Here it says red, on a laptop.']
        ],
        { x: 96, y: 724, w: 1408, cols: 3, gap: 30 }
      )
  },

  {
    // A frame from the printer's own camera. The words are what the AI wrote about it (a saved time-lapse of a real
    // print, 19 December 2026). That print finished fine, so nothing here says the AI saved it.
    name: 'print-watch',
    w: W,
    h: H,
    theme: 'night',
    scales: [1, 1.2],
    body: () =>
      K.photo('strand', { x: 0, y: 0, w: W, h: H, radius: 0 }) +
      `<div class="scrim"></div>` +
      top('Your AI <em>watches the print.</em>', 'It looks through the U1\'s camera every few minutes and tells you what it sees.') +
      `<div class="frame" style="left:694px;top:404px;width:420px;height:326px"></div>` +
      K.pane(
        `<div class="who">${K.mark(34)}Your AI<small>Worth a look</small></div><h4>A thin loose strand of filament arcs across the top of the duck print.</h4><p>Cosmetic flaw. You choose what it does about each kind: note it, alert you, or pause.</p>`,
        { x: 1130, y: 398, w: 400 }
      ) +
      K.cap('The printer\'s own camera. Duck model: The Duck Vault', { x: 96, y: 842, size: 20 })
  },

  {
    // A real conversation with a Claude plan, on the app connected to a real U1, 19 December 2026 (src/part-chat.jpg).
    name: 'ai-design',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      top('Describe a part. <em>Your AI builds it.</em>', 'It makes a model you can print, measures it, and changes it when you ask. Every version is kept.') +
      K.src('part-chat', { x: 96, y: 290, w: 440, crop: [1382, 118, 526, 690], base: [1920, 1080], radius: 22 }) +
      K.src('part-chat', { x: 566, y: 290, w: 938, crop: [300, 248, 712, 438], base: [1920, 1080], radius: 22 })
  },

  {
    // mine/ holds the two small files that made this card; the app loaded them the way it loads anyone's.
    name: 'ai-code',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      top('Want it different? <em>Tell your AI.</em>', 'Claude Code, Codex or any AI that edits files can change how Deja Vu1 looks and works.') +
      K.pane(
        `<div style="text-align:right"><span class="ask">Add a card with my four heads: colour, temperature and how many swaps. Make it orange.</span></div><p>It writes two small files in your own folder.</p>`,
        { x: 96, y: 300, w: 470 }
      ) +
      K.steps([['Your folder, your files', 'The app itself is never changed.'], ['Updates leave it alone', 'Your changes stay.'], ['One switch turns it off', 'In Settings, Your changes.']], { x: 96, y: 566, w: 470, gap: 8 }) +
      K.plate('mine-light', { x: 610, y: 318, w: 990, crop: [478, 268, 950, 560], radius: '22px 0 0 0' })
  },

  {
    name: 'printer-screen',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      top('A new screen <em>for the printer itself.</em>', 'Live drawing, filament, files, error help and ten looks. Snapmaker\'s own screen stays one tap away.') +
      K.photo('screen', { x: 96, y: 306, w: 800, h: 530, focus: [0.4, 0.38], radius: 24 }) +
      K.bezel('enhanced-home-printing', { x: 924, y: 306, w: 282 }) +
      K.bezel('dashboard-home-printing', { x: 1222, y: 306, w: 282 }) +
      K.bezel('halo-home-printing', { x: 924, y: 512, w: 282 }) +
      K.bezel('daylight-home-printing', { x: 1222, y: 512, w: 282 }) +
      K.cap('Left: a photo of it on a U1.', { x: 924, y: 738, size: 23, color: 'var(--fg)' }) +
      K.cap('Above: four of the ten looks, drawn by the<br>screen\'s own code. Or make your own look.', { x: 924, y: 772, size: 23 })
  },

  {
    // Play here: the video is Snapmaker's own, from its wiki page for the error.
    name: 'screen-video',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      top('Watch the fix <em>on the printer.</em>', 'Snapmaker\'s own video for 165 error codes, played on the U1\'s screen. Any YouTube link works too.') +
      K.photo('screen-video', { x: 660, y: 306, w: 844, h: 500, focus: [0.5, 0.72], radius: 24 }) +
      K.bezel('enhanced-error-message', { x: 96, y: 306, w: 380 }) +
      K.steps([['The error, in plain words', 'With the steps to clear it.'], ['Press Play here', 'Pause, 10 s back, 10 s on.'], ['Hands on the printer', 'Nothing to look up on a phone.']], { x: 96, y: 600, w: 520, gap: 16 }) +
      K.cap('Photo of a real U1. Video: Snapmaker on YouTube', { x: 664, y: 822, size: 21 })
  },

  {
    name: 'needs-you',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Overview',
      head: 'Problems come first.',
      sub: 'Errors, pauses, runouts and overdue upkeep, across every printer.',
      subY: 376,
      legend: [
        { title: 'The error, named', text: 'Which printer, which dock, what it reported.' },
        { title: 'A pause with its code', text: 'The error code Snapmaker gives it, and how far the print got.' },
        { title: 'Upkeep that is due', text: 'Overdue tasks link to Maintenance.' }
      ],
      legendY: 500,
      shot: 'overview-light',
      plate: { x: 800, y: 120, w: 720, crop: [1064, 72, 372, 356] },
      pins: [{ at: [1110, 167] }, { at: [1110, 255] }, { at: [1110, 358] }]
    })
  },

  {
    name: 'twin',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Printer · 3D twin',
      head: 'Watch the print, layer by layer.',
      headSize: 84,
      sub: 'The 3D twin follows the printer: heads, spools, temperatures and the layer being printed.',
      subY: 420,
      legend: [
        { title: 'Every head, live', text: 'Colour, temperature and which head is printing.' },
        { title: 'The print so far', text: 'Progress and time left, from the printer.' },
        { title: 'Scrub back through the layers', text: 'Drag the slider to see an earlier layer.' }
      ],
      legendY: 566,
      flush: true,
      shot: 'twin-dark',
      plate: { x: 700, y: 0, w: 900, crop: [84, 70, 980, 820], radius: '22px 0 0 0' },
      pins: [{ at: [723, 299], off: [-30, -86] }, { at: [200, 186] }, { at: [559, 797], off: [0, 64] }]
    })
  },

  {
    name: 'confirm',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Confirm Print',
      head: 'Checks the G-code first.',
      headSize: 88,
      sub: 'Confirm Print reads the file and lists what is wrong before it reaches the printer. You decide whether to go on.',
      subY: 376,
      legend: [
        { title: 'Moves outside the bed', text: 'It names the line that leaves the build volume.' },
        { title: 'Time, weight and cost', text: 'And a health score for the whole file.' },
        { title: 'Filament that does not match', text: 'The colours in the file against what the printer reports.' }
      ],
      legendY: 508,
      shot: 'confirm-dark-box',
      plate: { x: 820, y: 48, w: 680, crop: [0, 0, 720, 852], base: [720, 852], radius: 22 },
      pins: [
        { at: [690, 180], off: [78, 0] },
        { at: [690, 526], off: [78, 0] },
        { at: [698, 603], off: [78, 0] }
      ]
    })
  },

  {
    name: 'layer-check',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      feature({
        tag: 'First layer check',
        head: 'Looks at<br>layer one.',
        headSize: 84,
        sub: 'The file says where each colour goes. The camera says where it went.',
        subY: 394,
        legend: [
          { title: 'Swapped spools', text: 'It names the two heads that are the wrong way round.' },
          { title: 'It shows its work', text: 'Every spot it judged is drawn on the picture.' },
          { title: 'Said per head', text: 'Missing, patchy or the wrong colour.' }
        ],
        legendY: 484,
        shot: 'layer-light',
        plate: { x: 812, y: 150, w: 680, crop: [0, 0, 672, 552], base: [672, 738], radius: 22 },
        pins: [
          { at: [508, 28], off: [180, 0] },
          { at: [462, 158], off: [248, 0] },
          { at: [290, 500], off: [430, 0] }
        ]
      })() + K.mono('No AI service. Arithmetic on your computer.', { x: 96, y: 846, size: 17, color: 'var(--faint)' })
  },

  {
    // The figures are what the app says for the sample file two_benchies_two_colours.gcode, stopped at 20 mm.
    name: 'finish',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Print only the rest',
      head: 'It failed.<br>Keep half.',
      headSize: 84,
      sub: 'Deja Vu1 writes a file with only the missing layers. Print it and glue it on.',
      subY: 394,
      legend: [
        { title: '27 minutes, not 95', text: 'Shown beside what starting again would take.' },
        { title: 'You say how tall it is', text: 'Type the height in mm or move the slider.' },
        { title: 'The picture shows the cut', text: 'Grey you have. Blue gets printed.' }
      ],
      legendY: 500,
      shot: 'finish-dark',
      plate: { x: 690, y: 262, w: 830, crop: [0, 0, 980, 448], base: [980, 448], radius: 22 },
      pins: [
        { at: [966, 266], off: [48, 0] },
        { at: [875, 92], off: [0, -118] },
        { at: [33, 250], off: [-66, 0] }
      ]
    })
  },

  {
    name: 'slicer',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Slicer',
      head: 'Slice it<br><em>right here.</em>',
      sub: 'Snapmaker Orca\'s own slicing engine, installed with one press.',
      subY: 408,
      legend: [
        { title: 'A head for each object', text: 'T0 to T3, with its own filament.' },
        { title: 'Colour picks the head', text: 'Name the colour you want. Deja Vu1 finds the spool.' },
        { title: 'Slice plate', text: 'Then Confirm Print, then the printer.' }
      ],
      legendY: 516,
      legendW: 440,
      subW: 460,
      flush: true,
      shot: 'slicer-dark',
      plate: { x: 620, y: 0, w: 980, crop: [500, 80, 940, 740], radius: '22px 0 0 0' },
      pins: [{ at: [1118, 356], off: [-96, 0] }, { at: [1128, 421], off: [-110, 0] }, { at: [1344, 776], off: [0, -72] }]
    })
  }
  ,
  {
    name: 'phone',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      K.brand({ x: 96, y: 58, size: 34 }) +
      K.mono(REPO, { x: 332, y: 70, size: 17, raw: true, color: 'var(--faint)' }) +
      K.mono('Phone', { x: 96, y: 142, size: 21, color: 'var(--accent)' }) +
      K.h1('The same dashboard on your phone.', { x: 96, y: 184, w: 500, size: 84 }) +
      K.legend(
        [
          { n: 1, title: 'Scan to open', text: 'Press Connect your phone on Overview and scan the code.' },
          { n: 2, title: 'Halt in reach', text: 'Pause, Cancel and Halt sit at the top of the Printer screen.' },
          { n: 3, title: 'Install it as an app', text: 'More, then Install app.' }
        ],
        { x: 96, y: 500, w: 480, gap: 22 }
      ) +
      K.phone('phone-overview-light', { x: 618, y: 300, w: 280 }) +
      K.phone('phone-printer-light', { x: 944, y: 200, w: 280 }) +
      K.phone('phone-maintenance-light', { x: 1270, y: 300, w: 280 })
  },

  {
    name: 'screen',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () =>
      K.brand({ x: 96, y: 58, size: 34 }) +
      K.mono(REPO, { x: 332, y: 70, size: 17, raw: true, color: 'var(--faint)' }) +
      K.mono('Printer screen', { x: 96, y: 142, size: 21, color: 'var(--accent)' }) +
      K.h1('A screen app for the U1 itself.', { x: 96, y: 184, w: 1400, size: 92 }) +
      K.sub('Status, filament, files, controls and error help, drawn for the 480 by 320 touchscreen. You install it from the dashboard.', { x: 96, y: 312, w: 900, size: 30 }) +
      K.bezel('enhanced-home-printing', { x: 80, y: 440, w: 470 }) +
      K.bezel('enhanced-error-message', { x: 565, y: 440, w: 470 }) +
      K.bezel('enhanced-filament', { x: 1050, y: 440, w: 470 }) +
      K.mono('Home, with a print running', { x: 96, y: 780, size: 19, color: 'var(--fg)' }) +
      K.mono('An error, with the steps', { x: 581, y: 780, size: 19, color: 'var(--fg)' }) +
      K.mono('Filament', { x: 1066, y: 780, size: 19, color: 'var(--fg)' }) +
      K.mono('Pictures drawn by the screen app itself, at its 480 by 320 size.', { x: 96, y: 840, size: 15, raw: true, color: 'var(--faint)' })
  },

  {
    name: 'looks',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () => {
      const items = [
        ['enhanced-home-printing', 'Enhanced'],
        ['daylight-home-printing', 'Light'],
        ['night-home-printing', 'Night'],
        ['dashboard-home-printing', 'Dashboard, with dials'],
        ['halo-home-printing', 'Halo, one big ring'],
        ['big-home-printing', 'Big and simple']
      ];
      const w = 440;
      const xs = [96, 580, 1064];
      const ys = [190, 532];
      return (
        K.brand({ x: 96, y: 58, size: 34 }) +
        K.mono(REPO, { x: 332, y: 70, size: 17, raw: true, color: 'var(--faint)' }) +
        K.mono('Six of the ten, drawn by the screen app itself at 480 by 320', { x: 804, y: 70, w: 700, size: 15, raw: true, align: 'right', color: 'var(--dim)' }) +
        K.h1('Ten looks for the printer screen.', { x: 96, y: 112, w: 1300, size: 70 }) +
        items
          .map(([name, label], i) => {
            const x = xs[i % 3];
            const y = ys[Math.floor(i / 3)];
            return K.bezel(name, { x, y, w }) + K.mono(label, { x: x + 4, y: y + K.bezelHeight(w) + 12, size: 18, color: 'var(--fg)' });
          })
          .join('')
      );
    }
  },

  {
    name: 'install',
    w: W,
    h: H,
    theme: 'blue',
    scales: [1, 1.2],
    body: () => {
      const col = (x, n, title, text, chips) =>
        K.big(n, { x, y: 330, size: 230 }) +
        K.h2(title, { x, y: 560, w: 480, size: 38 }) +
        K.sub(text, { x, y: 656, w: 420, size: 26, color: 'var(--dim)' }) +
        chips;
      return (
        K.brand({ x: 96, y: 58, size: 34 }) +
        K.mono('Install', { x: 96, y: 142, size: 21, color: 'var(--fg)' }) +
        K.h1('Running in three steps.', { x: 96, y: 184, w: 1400, size: 104 }) +
        col(96, '1', 'Download and double-click', 'Unzip Deja_VU1.zip, then open the launcher for your system.', '') +
        col(594, '2', 'Your browser opens it', 'The launcher starts the app and opens the dashboard.', '') +
        col(1092, '3', 'Connect your printer', 'Press Find printers, or type its address.', '') +
        K.mono('start-windows.bat<br>start-mac.command<br>start-linux.sh', { x: 96, y: 760, size: 19, raw: true, color: 'var(--fg)' }) +
        K.mono('http://localhost:8000', { x: 594, y: 760, size: 19, raw: true, color: 'var(--fg)' }) +
        K.mono('Needs Python 3.8 or newer', { x: 1092, y: 760, size: 19, raw: true, color: 'var(--fg)' }) +
        K.mono('Paste-in commands for Windows, macOS and Linux are in the README.', { x: 96, y: 856, size: 15, raw: true, color: 'var(--dim)' })
      );
    }
  },

  {
    // Photos from the printer. Figures: the print history counts are in docs/evidence/README.md, the test count in
    // docs/testing.md.
    name: 'tested',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () => {
      const cell = (name, col, row, caption, focus) => {
        const x = 96 + col * 478;
        const y = 300 + row * 286;
        return (
          K.photo(name, { x, y, w: 452, h: 234, focus, radius: 14 }) +
          K.mono(caption, { x, y: y + 244, size: 17, raw: true, color: 'var(--dim)' })
        );
      };
      return (
        K.brand({ x: 96, y: 52, size: 34 }) +
        K.mono(REPO, { x: 332, y: 64, size: 17, raw: true, color: 'var(--faint)' }) +
        K.h1('Run on a real U1.', { x: 96, y: 128, w: 800, size: 96 }) +
        K.sub('WLED light strips and macOS start-up are tested with stand-ins.', { x: 930, y: 134, w: 574, size: 22, color: 'var(--dim)' }) +
        K.mono('Stock firmware 2.1.2 · 21 print jobs in its history, 31 October to 5 December 2026 · 4608 automated tests', { x: 96, y: 252, size: 19, raw: true, color: 'var(--fg)' }) +
        cell('heads', 0, 0, 'The printer and its four heads', [0.5, 0.45]) +
        cell('camera', 1, 0, 'Through its camera. Duck: The Duck Vault', [0.55, 0.5]) +
        cell('app-connected', 2, 0, 'Deja Vu1 connected to it', [0.5, 0.2]) +
        cell('moving', 0, 1, 'A head moving beside the laptop', [0.5, 0.5]) +
        cell('checker-on-printer', 1, 1, 'Fitting the colour checker to its side', [0.5, 0.45]) +
        cell('checker-reading', 2, 1, 'The checker reading red, on the laptop', [0.6, 0.3])
      );
    }
  },

  {
    name: 'privacy',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: () => {
      const rows = [
        ['Check for a new version', 'GitHub', 'When you press Check. Automatic checks are off.'],
        ['Install the slicing engine', 'GitHub', 'When you press Install or Update.'],
        ['Open an error code\'s guide', 'Snapmaker\'s wiki', 'The video loads only after you press play.'],
        ['Use the AI you connect', 'The service you chose', 'Only after you connect one.'],
        ['Send an alert', 'ntfy, Discord or Telegram', 'Only if you added one in Settings.'],
        ['Paste a model link', 'The site in the link', 'Public https sites only.'],
        ['Use it away from home', 'Tailscale, which you install', 'When you press Share.'],
        ['Play the radio', 'Radio Browser and the station', 'When you press Search or Play.'],
        ['Click a link', 'Your browser opens the site', 'Nothing is sent from Deja Vu1.'],
        ['Play a video on the printer screen', 'YouTube', 'An extra that starts off.']
      ];
      const y0 = 390;
      const rh = 47;
      return (
        K.brand({ x: 96, y: 58, size: 34 }) +
        K.mono(REPO, { x: 332, y: 70, size: 17, raw: true, color: 'var(--faint)' }) +
        K.mono('Privacy', { x: 96, y: 142, size: 21, color: 'var(--accent)' }) +
        K.h1('Every connection, listed.', { x: 96, y: 184, w: 1400, size: 96 }) +
        K.sub('No account, no analytics, no crash reports. Each connection starts with something you did.', { x: 96, y: 300, w: 1408, size: 28 }) +
        K.mono('You do this', { x: 96, y: 362, size: 16, color: 'var(--faint)' }) +
        K.mono('It goes to', { x: 640, y: 362, size: 16, color: 'var(--faint)' }) +
        K.mono('When', { x: 1010, y: 362, size: 16, color: 'var(--faint)' }) +
        rows
          .map(
            (r, i) =>
              `<div class="abs" style="left:96px;top:${y0 + i * rh}px;width:1408px;height:${rh}px;border-top:1px solid var(--rule)"></div>` +
              `<div class="abs" style="left:96px;top:${y0 + i * rh + 11}px;font-weight:600;font-size:26px;letter-spacing:-0.01em;white-space:nowrap">${r[0]}</div>` +
              `<div class="abs" style="left:640px;top:${y0 + i * rh + 13}px;font-family:Plex,monospace;font-weight:500;font-size:20px;color:var(--accent);white-space:nowrap">${r[1]}</div>` +
              `<div class="abs" style="left:1010px;top:${y0 + i * rh + 13}px;font-size:22px;color:var(--dim);white-space:nowrap">${r[2]}</div>`
          )
          .join('') +
        `<div class="abs" style="left:96px;top:${y0 + rows.length * rh}px;width:1408px;height:1px;background:var(--rule)"></div>`
      );
    }
  }
  ,
  {
    // Error help: the dialog the app opens for a code. 413 codes is the size of the table in reference/ (docs/error-codes.md).
    name: 'errors',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Error codes',
      head: 'Every U1 error, explained.',
      headSize: 88,
      sub: 'Type the code. All 413 are in Snapmaker\'s own words, with the steps.',
      subY: 388,
      legend: [
        { title: 'The code, in parts', text: 'Level, module, sub-module, issue.' },
        { title: 'Snapmaker\'s own words', text: 'With the date the page was read.' },
        { title: 'Their video, on request', text: 'Nothing loads until you press play.' }
      ],
      legendY: 500,
      legendW: 540,
      subW: 540,
      shot: 'errors-dark',
      plate: { x: 820, y: 48, w: 680, crop: [358, 42, 706, 798], radius: 22 },
      pins: [
        { at: [1040, 178], off: [78, 0] },
        { at: [1040, 330], off: [78, 0] },
        { at: [1040, 560], off: [78, 0] }
      ]
    })
  },

  {
    name: 'maintenance',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: feature({
      tag: 'Maintenance',
      head: 'Upkeep that<br>counts itself.',
      headSize: 88,
      sub: 'Tasks come due by print hours, or by days. Overdue ones turn red.',
      subY: 380,
      subW: 540,
      legend: [
        { title: 'Counts at the top', text: 'Overdue, due soon and fine, with total print hours.' },
        { title: 'Overdue turns red', text: 'It also shows under Needs you.' },
        { title: 'Snooze what can wait', text: 'Tomorrow, in 3 days or in a week.' }
      ],
      legendY: 500,
      legendW: 540,
      shot: 'maintenance-light',
      plate: { x: 700, y: 196, w: 800, crop: [96, 118, 890, 560], radius: 22 },
      pins: [{ at: [130, 150] }, { at: [276, 205] }, { at: [884, 220], off: [60, 0] }]
    })
  },

  {
    name: 'fleet',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'All printers',
      head: 'Every printer on one screen.',
      sub: 'Status, filament, temperatures and open problems for each U1. Up to 12 printers share one dashboard.',
      shot: 'fleet-light',
      plate: { crop: [84, 190, 1048, 380] }
    })
  },

  {
    // The wording of the three captions is the farm board's own legend and header.
    name: 'farm',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'Farm',
      head: 'Plan the day across every printer.',
      headW: 1408,
      headSize: 78,
      sub: 'Dispatch lays out what runs where, when plates need clearing and what to print next.',
      subX: 96,
      subY: 290,
      subW: 1100,
      notesY: 420,
      notes: [
        { title: 'One row per printer', text: 'Printing, paused and queued jobs sit on one timeline.' },
        { title: 'Set the hours you are around', text: 'Time outside them is shaded.' },
        { title: 'Estimates, labelled', text: 'Times are the slicer\'s. Real prints run longer or shorter.' }
      ],
      shot: 'farm-dark',
      plate: { crop: [60, 136, 1336, 266] }
    })
  },

  {
    name: 'gcode',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'Files',
      head: 'See the G-code before it prints.',
      sub: 'Open any file in Files for a 3D view, its numbers and a check before it goes to the printer.',
      notesY: 396,
      notes: [
        { title: 'Every layer, on a slider', text: 'Drag back to an earlier layer.' },
        { title: 'Time, filament and heads', text: 'From the slicer\'s own figures.' },
        { title: 'A pre-flight check', text: 'Every move is checked first.' }
      ],
      shot: 'gcode-dark',
      plate: { crop: [160, 306, 1220, 322] }
    })
  },

  {
    // Telemetry table: the columns are the app's own (head, dock, nozzle, last 90 readings, filament, swaps).
    name: 'readings',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'Printer · Readings',
      head: 'Every head, in numbers.',
      headW: 1100,
      sub: 'Live readings for the printer you pick.',
      subX: 96,
      subY: 290,
      subW: 900,
      notesY: 400,
      notes: [
        { title: 'Nozzle and bed, live', text: 'Each temperature against its target, with the last 90 readings as a line.' },
        { title: 'The filament in every head', text: 'Name, colour and nozzle size.' },
        { title: 'Swaps counted', text: 'Tool changes per head, with retries and errors.' }
      ],
      shot: 'readings-dark',
      plate: { crop: [60, 352, 1340, 300] }
    })
  },

  {
    name: 'automations',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'Automations',
      head: 'Start from an example,<br>then change anything.',
      headW: 940,
      sub: 'A rule says when, only if and then. The answer can be a message, a pause, heaters off, a light or a Home Assistant sensor.',
      subX: 1060,
      subW: 444,
      shot: 'automations-dark',
      plate: { crop: [93, 186, 1330, 454] }
    })
  },

  {
    name: 'ai',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'AI assistant',
      head: 'Bring your own AI,<br>or none.',
      sub: 'Deja Vu1 does everything without one. Connect a plan you already pay for, or a model on this computer, and ask in your own words.',
      shot: 'ai-dark',
      plate: { crop: [205, 105, 1100, 400] }
    })
  },

  {
    // The three steps and the list of slicers are the card's own words (frontend, Files).
    name: 'library',
    w: W,
    h: H,
    theme: 'room',
    scales: [1, 1.2],
    body: wide({
      tag: 'Files · Slicer profiles',
      head: 'Open a Bambu Studio<br>project on the U1.',
      headW: 900,
      sub: 'Also OrcaSlicer, PrusaSlicer, Creality Print and QIDI Studio. You get a U1 copy, and your original is never changed.',
      subX: 1040,
      subW: 464,
      notesY: 410,
      notes: [
        { title: 'Choose a .3mf', text: 'A project file from your slicer.' },
        { title: 'Read the report', text: 'See what changed for the U1.' },
        { title: 'Open the U1 copy and slice', text: 'It is saved beside the original.' }
      ],
      shot: 'library-dark',
      plate: { crop: [84, 150, 1330, 340] }
    })
  },

  {
    // 3 services: notifications.py. 28 sensors: README and tests/test_public_numbers.py. WLED: the Set the light colour action.
    name: 'alerts',
    w: W,
    h: H,
    theme: 'blue',
    scales: [1, 1.2],
    body: () => {
      const col = (x, n, title, text) =>
        K.big(n, { x, y: 320, size: 190 }) +
        K.h2(title, { x, y: 560, w: 440, size: 38 }) +
        K.sub(text, { x, y: 656, w: 420, size: 26, color: 'var(--dim)' });
      return (
        K.brand({ x: 96, y: 58, size: 34 }) +
        K.mono('Alerts and integrations', { x: 96, y: 142, size: 21, color: 'var(--fg)' }) +
        K.h1('Alerts, sensors and lights.', { x: 96, y: 184, w: 1408, size: 104 }) +
        col(96, '3', 'Alerts to your phone', 'ntfy, Discord or Telegram when a print finishes or fails. A failure always comes straight through.') +
        col(594, '28', 'Home Assistant sensors', 'Printer state and temperatures, pushed as sensors you can use in your own automations.') +
        col(1092, 'WLED', 'A light for the status', 'Rules can set a strip\'s colour, for example amber when a print pauses.') +
        K.mono('Each one is off until you set it up in Settings.', { x: 96, y: 852, size: 15, raw: true, color: 'var(--dim)' })
      );
    }
  }
];

// Pins in `feature` default to a badge in the gutter left of the plate at the same height as the target.
module.exports = scenes;
