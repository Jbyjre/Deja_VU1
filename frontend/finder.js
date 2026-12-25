// The search box for every screen, setting, printer and file. Ctrl/Cmd+K or
// "/" focuses it. Results are grouped (Go to, Do, Printers, Files) and ranked
// by how well each word matches a title, its path or its synonyms (whole word,
// word start, inside a word, letters in order, one typo). With nothing typed
// it shows recent picks, kept in this browser, and a few suggestions.
'use strict';
window.Finder = (() => {
  const input = document.getElementById('feature-search');
  const panel = document.getElementById('feature-results');
  if (!input || !panel) return null;
  const RECENT_KEY = 'dv-finder-recent';
  const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

  // [title, path, synonyms, how to get there]. A string target is a card
  // heading; the finder opens its tab and scrolls to it.
  const PLACES = [
    ['Needs you', 'Overview', 'attention alerts problems errors jam warnings to do', 'Needs you'],
    [
      'Right now',
      'Overview',
      'current print status progress time left selected printer',
      'Right now'
    ],
    ['Temperatures', 'Overview', 'temperatures nozzle bed chamber heat targets', 'Temperatures'],
    ['Camera', 'Printer', 'camera live view webcam watch picture', '#pp-camera-card'],
    [
      'Move the head · jog',
      'Printer',
      'move jog arrows x y z axis position 10 mm step head toolhead motors off',
      'Move'
    ],
    [
      'Extrude or retract',
      'Printer',
      'extrude retract push pull filament purge length speed',
      'Extrude'
    ],
    [
      'Tune speed, flow, fan, pressure advance',
      'Printer',
      'speed factor flow rate fan part cooling pressure advance velocity acceleration z offset babystep nudge',
      'Tune'
    ],
    [
      "Printer's own buttons · macros",
      'Printer',
      'macros macro settings parameters motors off buttons',
      "Printer's own buttons"
    ],
    [
      'Bed mesh',
      'Printer',
      'bed mesh level calibrate probe flatness profile load clear map',
      'Bed mesh'
    ],
    [
      'Fans, lights and sensors',
      'Printer',
      'fan fans light led lights chamber cavity filament runout sensor endstops limit switch auto feeding feed load',
      'Fans, lights and sensors'
    ],
    [
      'Print a file',
      'Printer',
      'upload print start file gcode preview confirm print',
      'Print a file'
    ],
    [
      'Temperature chart',
      'Printer',
      'temperature chart graph history heaters over time',
      '#pp-heaters'
    ],
    [
      'Digital twin',
      'Printer',
      '3d model printer view drawing engineering realistic twin case off see-through print benchy colours',
      'Digital twin'
    ],
    [
      'Prints · a record of every print',
      'Printer › Prints',
      'prints record history log past prints reprint end picture notes finished failed stopped search time-lapse',
      '#prints-card'
    ],
    [
      'What your history says',
      'Printer › Prints',
      'insights history success rate failures statistics trends stats filament per week',
      'What your history says'
    ],
    ['Quick control', 'Overview', 'pause resume cancel stop print buttons', 'Quick control'],
    [
      'Ready to print',
      'Printer › Prints',
      'print health score first layer quality readiness ready to print',
      'Ready to print'
    ],
    [
      'Telemetry · live readings',
      'Printer › Readings',
      'telemetry live readings numbers temperatures nozzle bed position layer progress swaps sensors',
      'Telemetry'
    ],
    [
      'Chamber climate',
      'Printer › Readings',
      'chamber temperature humidity enclosure air',
      'Chamber climate'
    ],
    [
      'Print cost',
      'Printer › Prints',
      'price money electricity cost per print spend',
      'Print cost'
    ],
    [
      'Use it on your phone',
      'Overview',
      'phone mobile qr code scan camera pair handoff',
      'Use this dashboard on your phone'
    ],
    [
      'What the words mean',
      'Settings',
      'glossary words meaning help explain jargon g-code slicer stl 3mf moonraker nozzle head',
      'Your space'
    ],
    [
      'Objects on the plate',
      'Printer',
      'skip object exclude cancel one part plate objects',
      'Objects on the plate'
    ],
    ['Home axes', 'Printer', 'home g28 xyz axes', 'Move'],
    ['G-code console', 'Printer', 'terminal command macro gcode console klipper', 'G-code console'],
    [
      'Your printers',
      'Printer › All printers',
      'fleet farm printers cards all printers',
      'Your printers'
    ],
    [
      'Farm history',
      'Printer › Farm',
      'stats history chart success rate hours prints',
      'Farm history'
    ],
    [
      'Add a printer',
      'Printer › All printers',
      'connect ip address moonraker discover find printer network new printer',
      () => {
        showTab('printers');
        PageBar.addPrinter();
      }
    ],
    [
      'Farm sandbox',
      'Printer › Practice printers',
      'simulate sandbox test events scenario practice',
      'Farm sandbox'
    ],
    [
      'Dispatch timeline',
      'Printer › Farm',
      'dispatch schedule timeline gantt plan day plates clear overnight when free',
      'Dispatch'
    ],
    [
      'Best printer for a file',
      'Printer › Farm',
      'best printer which printer match colours route send to',
      'Best printer for a file'
    ],
    [
      'Print right now',
      'Printer › Farm',
      'what can i print now loaded colours match idle',
      'Print right now'
    ],
    [
      'Filament outlook',
      'Printer › Farm',
      'filament needed shortfall buy stock queue grams resources',
      'Filament outlook'
    ],
    [
      'Worth printing?',
      'Printer › Farm',
      'profit price sell margin money per hour worth cost per piece',
      'Worth printing?'
    ],
    [
      'Projects from your slicers',
      'Files',
      'projects recent slicer orca bambu prusa creality elegoo qidi flashforge open continue',
      '#projects-card'
    ],
    [
      'Files on the printer',
      'Files › On the printer',
      'printer files on the printer usb stick storage gcode list grid thumbnails download rename delete remove print copy',
      '#printer-files-card'
    ],
    [
      'File library',
      'Files',
      'library files upload gcode stl 3mf obj models library',
      'File library'
    ],
    [
      'Print queue',
      'Files › Queue',
      'jobs queue next schedule auto advance waiting jobs',
      'Print queue'
    ],
    [
      'Bambu Studio profiles to Snapmaker U1 profiles',
      'Files',
      'snapmaker u1 profiles library convert converter bambu makerworld elegoo x1c p1s a1 h2d 3mf project import printables other slicer profiles',
      '#convert-card'
    ],
    [
      'Pick up where you left off · Orca import',
      'Files',
      'library import orca orcaslicer snapmaker orca presets projects recent bring in migrate existing',
      'Pick up where you left off'
    ],
    [
      'Photo-to-Print studio',
      'Photo studio',
      'photo image picture heightmap tiles lithophane colour mosaic',
      'Photo-to-Print Studio'
    ],
    [
      'AI assistant',
      'AI',
      'ai assistant claude chatgpt codex api key model connect approvals',
      'tab:ai'
    ],
    ['Automation rules', 'Automations', 'automations rules if this then notify trigger', 'Rules'],
    ['New automation rule', 'Automations', 'add rule create automation', 'New rule'],
    ['What fired', 'Automations', 'automation log history fired', 'What fired'],
    [
      'Logbook · problems and fixes',
      'Maintenance',
      'care logbook log problems fixes clog jam repair history notes what fixed',
      'Logbook'
    ],
    [
      'Maintenance tasks',
      'Maintenance',
      'care upkeep service lube belts clean grease rods maintenance due',
      'Maintenance'
    ],
    [
      'Swapped a nozzle or hotend',
      'Maintenance',
      'care nozzle swap hotend change replace',
      'Swapped a nozzle or hotend?'
    ],
    [
      'Filament & colour',
      'Maintenance › Filament',
      'materials filament colour color spool loaded',
      'Filament & colour'
    ],
    [
      'Dock status rings',
      'Maintenance › Filament',
      'materials led ring lights dock status',
      'Dock status rings'
    ],
    [
      'Right colour loaded?',
      'Maintenance › Filament',
      'materials colour check color match wrong filament',
      'Right colour loaded?'
    ],
    [
      'Filament inventory',
      'Maintenance › Filament',
      'materials spools spoolman inventory grams stock filament left',
      'Filament inventory'
    ],
    [
      'Appearance',
      'Settings › Look',
      'theme background dots dot colour color constellation colours accent look style',
      'Appearance'
    ],
    [
      'Optional extras · slicing, lights, Home Assistant',
      'Settings',
      'optional extras modules add-ons slicing slicer wled home assistant led lights low latency camera colour checker switch on off enable disable',
      'Optional extras'
    ],
    [
      'Paired devices',
      'Settings',
      'pair phone devices tablets lock only paired access password login security',
      'Paired devices'
    ],
    [
      'Your data is safe · safety copies',
      'Settings',
      'safety copy snapshot restore undo lost settings memory data recover',
      'Your data is safe'
    ],
    [
      'About Deja Vu1 · check it yourself',
      'Settings',
      'about version credits licence check it yourself self test verify proof',
      'About Deja Vu1'
    ],
    [
      'Preferences',
      'Settings › Preferences',
      'units celsius fahrenheit accent preferences warm up preheat presets pla petg tpu start screen camera celebrate step',
      'Preferences'
    ],
    [
      'Sounds and spoken alerts',
      'Settings',
      'sound chime tune speaker voice speak say audio alarm quiet volume',
      'Sounds'
    ],
    ['Radio', 'Settings', 'radio music internet station audio listen', 'Radio'],
    [
      'Notifications',
      'Settings',
      'ntfy discord telegram push email notify alerts',
      'Notifications'
    ],
    [
      'Tester mode · save a tester report',
      'Settings',
      'tester mode report beta testing record bugs slow lag log zip forum questions answers',
      'Tester mode'
    ],
    [
      'Backup, firmware & recovery',
      'Settings',
      'backup restore recovery firmware update snapshot',
      'Printer firmware & app recovery'
    ],
    [
      'App updates',
      'Settings',
      'update upgrade new version newest build latest automatic install github command paste powershell terminal',
      '#version-card'
    ],
    [
      'Restart, repair or stop the app',
      'Settings',
      'restart repair reinstall fix broken files stop quit close shut down manage app',
      '#vc-manage'
    ],
    [
      'Print cost prices',
      'Printer › Prints',
      'electricity price filament price kwh cost settings pricing prices',
      '#cost-pricing'
    ],
    ['WLED bridge', 'Settings', 'wled leds lights strip', 'WLED bridge'],
    [
      'Home Assistant bridge',
      'Settings',
      'home assistant hass sensors mqtt smart home',
      'Home Assistant bridge'
    ],
    [
      'Camera settings',
      'Printer › Camera & time-lapses',
      'camera webcam stream mjpeg webrtc go2rtc',
      'Camera settings'
    ],
    [
      'Time-lapses',
      'Printer › Camera & time-lapses',
      'timelapse time-lapse video recording',
      'Time-lapses'
    ],
    [
      'Away from home',
      'Settings',
      'remote access tunnel tailscale anywhere mobile data outside internet different wifi network phone',
      'Away from home'
    ],
    ['Demo controls', 'Settings', 'demo data simulated sample', 'Demo controls'],
    ['Games', 'Games', 'games tetris pacman pac-man snake sky dash play bored', 'tab:games'],
    [
      "Deja Vu1 on the printer's screen · set it up",
      'Printer screen',
      'printer screen touch screen touchscreen u1 display custom ui interface install put on printer root access ssh password snapmaker screen back undo remove',
      'tab:screen'
    ],
    [
      "Design the printer's screen",
      'Settings › Look',
      'printer screen look design colours layout panels corners touchscreen custom theme',
      '#screen-look-card'
    ]
  ];
  const ACTIONS = [
    [
      'Halt the selected printer',
      'Do',
      'halt stop emergency estop e-stop m112 kill motors heaters',
      () => window.Strip && Strip.halt(),
      'H H'
    ],
    [
      "Restart the printer's firmware",
      'Do',
      'restart firmware klipper recover error after halt',
      () => window.Strip && Strip.restart()
    ],
    [
      'Check the first layer',
      'Do',
      'first layer camera check colour swapped spool missing adhesion verify',
      () => {
        showTab('control');
        window.Cockpit && Cockpit.open('layer');
      }
    ],
    [
      'See why a print stopped',
      'Do',
      'black box recording camera failed failure replay last seconds paused error what happened spaghetti',
      () => {
        showTab('control');
        window.Cockpit && Cockpit.open('box');
        if (window.BlackBox) BlackBox.load();
      }
    ],
    [
      'Narrow or widen the sidebar',
      'Do',
      'sidebar narrow wide fold collapse icons labels',
      () => window.Rail && Rail.toggleNarrow(),
      '['
    ],
    [
      'Switch between light and dark',
      'Do',
      'dark light theme mode night day appearance',
      () => window.DVTheme && DVTheme.set(DVTheme.current() === 'dark' ? 'light' : 'dark')
    ],
    [
      'Play the opening scene',
      'Do',
      'intro opening scene animation start twin printer replay welcome',
      () => {
        if (DVIntro.replay()) return;
        toast(
          matchMedia('(prefers-reduced-motion: reduce)').matches
            ? 'This device asks for less motion, so the opening scene stays off.'
            : 'The opening scene can’t play now. It needs a connected printer, and a browser that draws with the graphics chip.',
          'info'
        );
      }
    ],
    [
      'Reset layout',
      'Do',
      'reset layout panes sizes dividers sidebar defaults',
      () => {
        if (window.Panes) Panes.reset();
        if (window.Rail) Rail.setMode('auto');
        toast('Layout reset: every pane and the sidebar are back to their defaults', 'ok');
      }
    ],
    [
      'Show me this screen',
      'Do',
      'tour tips guide this screen walk through help',
      () => {
        const t = document.body.dataset.tab;
        if (window.Guide && Guide.has(t)) Guide.screen(t);
        else toast('This screen has no extra tips', 'info');
      }
    ],
    [
      'Hints: I know my way around',
      'Do',
      'experience hints words text less explainers expert',
      () => {
        DVTheme.setExperience('know');
        toast('Hints are off.', 'ok');
      }
    ],
    [
      'Hints: New to 3D printing',
      'Do',
      'experience hints words text more explainers beginner new',
      () => {
        DVTheme.setExperience('new');
        toast('Hints are on for your first few visits.', 'ok');
      }
    ],
    [
      'Set up the colour checker',
      'Do',
      'colour color checker sensor pico wifi wi-fi usb setup set up connect spool match as7341 right colour loaded',
      () => window.ColourSetup && ColourSetup.open(null)
    ],
    [
      'Colour bench test',
      'Do',
      'bench test colour color checker sensor spools measure accuracy results report benchmark swatch',
      () => location.assign('bench.html')
    ],
    ['Open the camera', 'Do', 'camera live view webcam watch', () => go('#pp-camera-card')],
    [
      'Ask the assistant',
      'Do',
      'ai assistant chat ask help claude chatgpt codex gemini grok api key explain',
      () => window.Assistant && Assistant.open()
    ],
    [
      'Keyboard shortcuts',
      'Do',
      'keyboard shortcuts keys hotkeys go to power user fast',
      () => window.Rail && Rail.keys && Rail.keys()
    ],
    [
      'Show beginner tips again',
      'Do',
      'tips help show me this screen intro beginner new',
      () => {
        window.Familiar && Familiar.tipsAgain();
        toast('Beginner tips are back on every screen.', 'info');
      }
    ],
    [
      'Turn demo data on or off',
      'Do',
      'demo simulated toggle sample data',
      () => document.querySelector('label[for=demo-toggle]')?.click()
    ],
    [
      'Open my last project',
      'Do',
      'continue resume last recent project pick up where left off',
      async () => {
        go('#projects-card');
        if (!window.Projects) return;
        await Projects.load();
        const row = Projects.state.list.find(r => r.name === Projects.state.last);
        if (row) Projects.openRow(row.key);
        else toast('No project has been opened yet.', 'info');
      }
    ],
    [
      'Add the sample files',
      'Do',
      'samples benchy gear vase example test models',
      async () => {
        go('File library');
        document.getElementById('file-samples')?.click();
      }
    ],
    [
      'Convert the 3-plate MakerWorld sample',
      'Do',
      'converter try sample bambu makerworld',
      async () => {
        go('#convert-card');
        document.getElementById('cv-sample')?.click();
      }
    ],
    [
      'Slicing engine · install or update',
      'Slicer',
      'prepare set up slicing setup find my slicer orca orcaslicer snapmaker orca install update engine connect program path',
      () => window.Slicer && Slicer.show('engine')
    ],
    [
      'Slice a model',
      'Slicer › Prepare',
      'prepare slice now plate gcode from model stl 3mf step add models',
      () => window.Slicer && Slicer.show('objects')
    ],
    [
      'Print settings · quality, speed, supports',
      'Slicer › Prepare',
      'prepare slicer profile process preset quality speed infill supports walls brim layer',
      () => window.Slicer && Slicer.show('process')
    ],
    [
      'Heads and filaments',
      'Slicer › Prepare',
      'prepare tools & filaments heads nozzles t0 t1 t2 t3 colours materials toolheads setup',
      () => window.Slicer && Slicer.show('heads')
    ],
    [
      'Layer height per head · mixed layer heights',
      'Slicer › Prepare',
      'mixed layer height per head nozzle detail speed fast fine thick thin variable stack',
      () => window.Slicer && Slicer.show('heads')
    ],
    [
      'Open 3DBenchy',
      'Do',
      'benchy boat test model calibration',
      async () => {
        showTab('files');
        if (window.Workshop) Workshop.openFile('3dbenchy.stl');
      }
    ],
    [
      'Set up and help',
      'Do',
      'setup help guide getting started tour',
      () => document.getElementById('setup-replay')?.click()
    ],
    [
      'Install the app on this phone',
      'Do',
      'install app phone home screen android chrome iphone pwa shortcut',
      () => window.Phone && Phone.install()
    ],
    [
      "Find my printer's camera",
      'Do',
      'camera find webcam stream mjpeg extended firmware',
      async () => {
        go('#camera-card');
        document.getElementById('camera-find')?.scrollIntoView({ block: 'center' });
      }
    ]
  ];
  const SUGGESTED = [
    'Needs you',
    'Bambu Studio profiles to Snapmaker U1 profiles',
    'Slice a model',
    'Add a printer',
    'Open the camera'
  ];

  let items = [],
    active = -1,
    dynamic = { printers: [], files: [] },
    loadedAt = 0;

  const norm = s =>
    String(s)
      .toLowerCase()
      .normalize('NFKD')
      .replace(/[̀-ͯ]/g, '')
      .replace(/[^a-z0-9.#+]+/g, ' ')
      .trim();

  function oneTypo(a, b) {
    if (Math.abs(a.length - b.length) > 1 || a.length < 4) return false;
    let i = 0,
      j = 0,
      edits = 0;

    while (i < a.length && j < b.length) {
      if (a[i] === b[j]) {
        i++;
        j++;
        continue;
      }

      if (++edits > 1) return false;
      if (a.length > b.length) i++;
      else if (b.length > a.length) j++;
      else {
        i++;
        j++;
      }
    }

    return edits + (a.length - i) + (b.length - j) <= 1;
  }

  function inOrder(q, w) {
    let i = 0;
    for (const c of w) if (c === q[i]) i++;
    return i === q.length;
  }

  function wordScore(q, words) {
    let best = 0;
    for (const w of words) {
      const s =
        w === q
          ? 10
          : w.startsWith(q)
            ? 7
            : q.length > 2 && w.includes(q)
              ? 4
              : oneTypo(q, w.slice(0, q.length + 1)) || oneTypo(q, w)
                ? 3
                : q.length > 2 && inOrder(q, w)
                  ? 1.5
                  : 0;
      if (s > best) best = s;
    }

    return best;
  }

  function score(entry, q) {
    const tokens = norm(q).split(' ').filter(Boolean);
    if (!tokens.length) return 0;
    const title = norm(entry.title).split(' '),
      rest = norm(entry.path + ' ' + entry.keys).split(' ');
    let total = 0;

    for (const t of tokens) {
      const s = Math.max(wordScore(t, title) * 1.4, wordScore(t, rest));
      if (!s) return 0;
      total += s;
    }

    if (norm(entry.title).startsWith(norm(q))) total += 6;
    return total;
  }

  function mark(text, q) {
    const tokens = norm(q)
      .split(' ')
      .filter(t => t.length > 0);
    let html = esc(text);
    tokens
      .sort((a, b) => b.length - a.length)
      .forEach(t => {
        const re = new RegExp(`(^|[^a-z0-9])(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'ig');
        html = html.replace(re, (m, pre, hit) => `${pre}<mark>${hit}</mark>`);
      });

    return html;
  }

  function entries() {
    const places = PLACES.filter(
      row => row[0] !== 'Farm sandbox' || (window.Rail && Rail.practice && Rail.practice())
    ).map(([title, path, keys, target]) => ({
      group: 'Go to',
      title,
      path,
      keys,
      run: () => (typeof target === 'function' ? target() : go(target))
    }));

    // Every place and every part of a place, with the keys that reach it (Rail
    // is the one list of them).
    const eight = window.Rail ? Rail.places.filter(p => p.group !== 'more') : [];
    // one list: its entries are compared with each other below
    const allDests = window.Rail ? Rail.destinations : [];
    const dests = window.Rail
      ? allDests
          .filter(d => !d.hide)
          .map(d => {
            const home = allDests.find(x => x.place === d.place) === d;
            const letter = Rail.keyFor(d.id),
              at = eight.findIndex(p => p.id === d.place);
            const hint = [
              letter ? `G ${letter.toUpperCase()}` : '',
              home && at >= 0 ? `${mac ? 'Option' : 'Alt'} ${at + 1}` : ''
            ]
              .filter(Boolean)
              .join('  ');

            return {
              group: 'Go to',
              title: home ? Rail.placeLabel(d.place) : `${Rail.placeLabel(d.place)} › ${d.label}`,
              path: 'Place',
              hint,
              keys: `${d.label} ${d.place} ${d.id} go open place`,
              run: () => Rail.goDest(d.id)
            };
          })
      : [];
    const groups =
      typeof SECTIONS !== 'undefined' && SECTIONS.modules
        ? SECTIONS.modules.map(([k, label]) => ({
            group: 'Go to',
            title: `Settings › ${label}`,
            path: 'Setting',
            keys: `settings preferences ${label} group`,
            run: () => {
              Rail.goDest('settings');
              setTimeout(() => window.Sections && Sections.choose('modules', k), 0);
            }
          }))
        : [];
    const actions = ACTIONS.map(([title, path, keys, run, hint]) => ({
      group: 'Do',
      title,
      path,
      keys,
      run,
      hint
    }));
    const printers = dynamic.printers.map(p => ({
      group: 'Printers',
      title: p.name,
      path: `${p.state || 'printer'}${p.current_file ? ' · ' + p.current_file : ''}`,
      keys: 'printer select switch ' + p.id,
      run: () => {
        if (window.Rail) Rail.goDest('printer', p.id);
        else showTab('control');
      }
    }));
    const files = dynamic.files.map(f => ({
      group: 'Files',
      title: f.name,
      path: `${(f.kind || '').toUpperCase()} file${f.origin ? ' · ' + f.origin : ''}`,
      keys: 'file open ' + (f.kind || ''),
      run: () => {
        showTab('files');
        if (window.Workshop) Workshop.openFile(f.name);
      }
    }));

    return [...dests, ...groups, ...places, ...actions, ...printers, ...files];
  }

  async function refreshDynamic() {
    if (Date.now() - loadedAt < 15000) return;
    loadedAt = Date.now();
    try {
      const [fleet, lib] = await Promise.all([
        getJSON(api('/api/fleet')).catch(() => null),
        getJSON(api('/api/files')).catch(() => null)
      ]);
      dynamic.printers = (fleet && fleet.printers) || [];
      dynamic.files = (lib && lib.files) || [];
      if (!panel.hidden) render();
    } catch (_) {
      /* the finder works without them */
    }
  }

  function recent() {
    try {
      return JSON.parse(localStorage.getItem(RECENT_KEY) || '[]').slice(0, 5);
    } catch (_) {
      return [];
    }
  }

  function remember(title) {
    try {
      localStorage.setItem(
        RECENT_KEY,
        JSON.stringify([title, ...recent().filter(t => t !== title)].slice(0, 5))
      );
    } catch (_) {
      /* private window */
    }
  }

  // triesLeft: right after the page opens some parts aren't built yet
  function go(target, triesLeft = 12) {
    if (target.startsWith('tab:')) {
      showTab(target.slice(4));
      focusPanel(document.getElementById('tab-' + target.slice(4)));
      return;
    }

    let el = target.startsWith('#') ? document.querySelector(target) : null;

    // A title's own words: without its ⓘ help button (explain.js) or
    // screen-reader-only text.
    const words = h => {
      const c = h.cloneNode(true);
      c.querySelectorAll('.xp-btn, .sr-only, .vc-badge').forEach(n => n.remove());
      return I18n.englishText(c).replace(/\s+/g, ' ').trim();
    };

    if (!el)
      el =
        [...document.querySelectorAll('main h2, main h3')].find(h => words(h) === target) || null;
    if (!el) {
      if (triesLeft) setTimeout(() => go(target, triesLeft - 1), 250);
      else toast('That part isn’t there right now.', 'warn');
      return;
    }
    const tab = el.closest('.tab-panel');
    if (tab) showTab(tab.id.replace(/^tab-/, ''));
    // a folded block that was searched for opens
    if (el.tagName === 'DETAILS') el.open = true;
    const card = el.closest('.card, .tab-sub') || el;

    requestAnimationFrame(() => {
      card.scrollIntoView({
        behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
        block: 'start'
      });
      card.classList.remove('is-found');
      void card.offsetWidth;
      card.classList.add('is-found');
      setTimeout(() => card.classList.remove('is-found'), 1800);
      focusPanel(card);
    });
  }

  function focusPanel(el) {
    if (!el) return;
    if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
    el.focus({ preventScroll: true });
  }

  function render() {
    const q = input.value.trim(),
      all = entries();
    let list;

    if (!q) {
      const byTitle = t => all.find(e => e.title === t);
      const rec = recent()
        .map(byTitle)
        .filter(Boolean)
        .map(e => ({ ...e, group: 'Recent' }));
      const sug = SUGGESTED.map(byTitle)
        .filter(e => e && !rec.some(r => r.title === e.title))
        .map(e => ({ ...e, group: 'Suggested' }));
      list = [...rec, ...sug];
    } else {
      list = all
        .map(e => ({ e, s: score(e, q) }))
        .filter(x => x.s > 0)
        .sort((a, b) => b.s - a.s || a.e.title.length - b.e.title.length)
        .slice(0, 12)
        .map(x => x.e);
      const order = ['Go to', 'Do', 'Printer › All printers', 'Files'];
      const firstGroup = list[0] ? list[0].group : null;

      list.sort(
        (a, b) =>
          (a.group === firstGroup ? -1 : 0) - (b.group === firstGroup ? -1 : 0) ||
          order.indexOf(a.group) - order.indexOf(b.group)
      );
    }

    items = list;
    active = list.length ? 0 : -1;
    if (!list.length) {
      panel.innerHTML = `<p class="fx-empty">Nothing matches “${esc(q)}”. Try <button type="button" data-try="camera">camera</button>, <button type="button" data-try="bambu">bambu</button> or <button type="button" data-try="layer height">layer height</button>.</p>`;
      panel.querySelectorAll('[data-try]').forEach(
        b =>
          (b.onmousedown = e => {
            e.preventDefault();
            input.value = b.dataset.try;
            render();
          })
      );
    } else {
      let html = '',
        group = null;
      list.forEach((e, i) => {
        if (e.group !== group) {
          group = e.group;
          html += `<li class="fx-group" role="presentation">${esc(group)}</li>`;
        }
        html += `<li class="fx-item" role="option" id="fx-${i}" data-i="${i}" aria-selected="${i === active}">
          <span class="fx-ico" aria-hidden="true">${icon(e.group)}</span>
          <span class="fx-text"><span class="fx-title">${q ? mark(e.title, q) : esc(e.title)}</span><span class="fx-path">${esc(e.path)}</span></span>
          <span class="fx-enter" aria-hidden="true">${
            e.hint
              ? e.hint
                  .split(/ +/)
                  .map(k => `<kbd>${esc(k)}</kbd>`)
                  .join('')
              : '↵'
          }</span></li>`;
      });

      panel.innerHTML = `<ul class="fx-list" role="listbox" id="fx-list" aria-label="Results">${html}</ul>
        <p class="fx-foot" aria-hidden="true"><kbd>↑</kbd><kbd>↓</kbd> move <kbd>↵</kbd> open <kbd>esc</kbd> close</p>`;
      panel.querySelectorAll('.fx-item').forEach(li => {
        li.onmousedown = e => {
          e.preventDefault();
          run(+li.dataset.i);
        };
        li.onmousemove = () => setActive(+li.dataset.i, false);
      });
    }

    input.setAttribute('aria-activedescendant', active >= 0 ? `fx-${active}` : '');
  }

  function icon(group) {
    const p =
      {
        'Go to': 'M5 12h12M13 6l6 6-6 6',
        Do: 'M7 4l12 8-12 8z',
        Printers: 'M6 9V4h12v5M5 9h14v8H5zM8 17v3h8v-3',
        Files: 'M7 3h7l5 5v13H7zM14 3v5h5',
        Recent: 'M12 7v5l3 2M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18',
        Suggested: 'M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.6 6.7 19.4l1.2-6L3.4 9.3l6-.7z'
      }[group] || 'M5 12h14';
    return `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${p}"/></svg>`;
  }

  function setActive(i, scroll = true) {
    if (!items.length) return;
    active = (i + items.length) % items.length;
    panel
      .querySelectorAll('.fx-item')
      .forEach(li => li.setAttribute('aria-selected', String(+li.dataset.i === active)));
    input.setAttribute('aria-activedescendant', `fx-${active}`);
    if (scroll) document.getElementById(`fx-${active}`)?.scrollIntoView({ block: 'nearest' });
  }

  async function run(i) {
    const e = items[i];
    if (!e) return;
    close();
    input.value = '';
    input.blur();
    remember(e.title);
    await e.run();
  }

  function open() {
    panel.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    panel.classList.remove('is-open');
    void panel.offsetWidth;
    panel.classList.add('is-open');
    render();
    refreshDynamic();
  }

  function close() {
    panel.hidden = true;
    panel.classList.remove('is-open');
    input.setAttribute('aria-expanded', 'false');
  }

  input.setAttribute('role', 'combobox');
  input.setAttribute('aria-autocomplete', 'list');
  input.setAttribute('aria-controls', 'feature-results');
  input.setAttribute('aria-expanded', 'false');
  input.placeholder = 'Find anything…';
  const hint = document.createElement('kbd');

  hint.className = 'fx-hint';
  hint.setAttribute('aria-hidden', 'true');
  hint.textContent = mac ? '⌘K' : 'Ctrl K';
  input.after(hint);
  input.addEventListener('focus', open);
  input.addEventListener('input', () => {
    if (panel.hidden) open();
    else render();
  });

  // The delay lets a press on a result land first; a box that has the keyboard
  // again by then keeps its list.
  input.addEventListener('blur', () =>
    setTimeout(() => {
      if (document.activeElement !== input) close();
    }, 120)
  );
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (panel.hidden) open();
      else setActive(active + 1);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActive(active - 1);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      run(active);
    } else if (e.key === 'Escape') {
      if (input.value) {
        input.value = '';
        render();
      } else {
        close();
        input.blur();
      }
    }
  });

  document.addEventListener('keydown', e => {
    const typing =
      /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '') ||
      document.activeElement?.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      input.focus();
      input.select();
    } else if (e.key === '/' && !typing) {
      e.preventDefault();
      input.focus();
    }
  });

  return { open, close, go, score: (title, q) => score({ title, path: '', keys: '' }, q) };
})();
