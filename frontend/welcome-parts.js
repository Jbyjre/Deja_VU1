/* The product page's hands-on parts: the photo of the colour checker, the spools to try, the AI's look at a print, the slicer's steps and the
   full-size pictures. Everything waits for a press, works from the keyboard and stands still when the visitor asked for less motion. */
(() => {
  'use strict';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (sel, root = document) => root.querySelector(sel), all = (sel, root = document) => [...root.querySelectorAll(sel)];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  /* Moves a picture so that the box [left, top, width, height] (in % of it) fills the frame, or back to the whole picture. */
  function zoom(el, box) {
    if (!box) { el.style.transform = ''; return; }
    const [x, y, w, h] = box, k = Math.min(4, 100 / Math.max(w, h));
    const go = (at, size) => Math.min(0, Math.max(100 - 100 * k, 50 - (at + size / 2) * k));
    el.style.transform = `translate(${go(x, w)}%, ${go(y, h)}%) scale(${k})`;
  }

  /* ---- the colour checker, part by part. `at` is where the part is in the photo; `photo` is a close-up shown whole beside it. ---- */
  const PARTS = [
    { id: 'sensor', name: 'The sensor', at: [25, 27, 18, 14], photo: ['u1-checker-sensor', 720, 904, 'The blue AS7341 sensor board out of its case, lit, with coloured wires, the printed lid and a green Pico W.'],
      text: 'It’s the blue board in this close-up, an AS7341 made by Waveshare. It splits the light coming off the filament into eight bands of colour, which is how it tells one red from another.' },
    { id: 'hole', name: 'Where it looks', at: [39, 32, 5, 7], photo: ['u1-checker-lit', 766, 888, 'A close-up of the case: a square opening with the sensor’s white light showing at the back.'],
      text: 'The filament goes in here and passes 1 to 2 mm under the sensor. The board has its own white light, and the case keeps the light of the room out.' },
    { id: 'case', name: 'The printed case', at: [26, 24, 18, 27], photo: ['u1-checker-strand', 780, 812, 'The black sensor case on its holder, with a strand of grey filament going in at the right.'],
      text: 'You print the case and the holder yourself, and the files come with the app. This one is my first, in black. It made every colour read too dark, so the instructions now say white.' },
    { id: 'pico', name: 'The Pico W', at: [8, 72, 18, 20],
      text: 'A Raspberry Pi Pico W, which is a computer about as long as your finger. It reads the sensor and sends the colour to the app over Wi-Fi, or through a USB cable if you prefer.' },
    { id: 'wires', name: 'The wires', at: [9, 33, 24, 42],
      text: 'Four of them do the work: power, ground and two for data. They only run between the sensor and the Pico, so nothing is connected to the printer’s electronics.' }
  ];
  const explore = $('#explore');
  if (explore) {
    const photo = $('.explore-photo', explore), back = $('.explore-back', explore), say = $('.explore-say', explore), list = $('#explore-parts');
    list.innerHTML = PARTS.map(p => `<li><button type="button" data-part="${p.id}" aria-pressed="false">${esc(p.name)}</button></li>`).join('');
    photo.insertAdjacentHTML('beforeend', PARTS.slice().sort((a, b) => b.at[2] * b.at[3] - a.at[2] * a.at[3])
      .map(p => `<button type="button" class="spot" data-part="${p.id}" tabindex="-1" aria-label="${esc(p.name)}" style="left:${p.at[0]}%;top:${p.at[1]}%;width:${p.at[2]}%;height:${p.at[3]}%"></button>`).join(''));
    const show = id => {
      const near = PARTS.find(p => p.id === id), part = near || PARTS[0];             // with the whole photo showing, the sensor's close-up is beside it
      zoom(photo, near && near.at);
      explore.classList.toggle('is-near', !!near);
      back.hidden = !near;
      all('[data-part]', list).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.part === id)));
      say.innerHTML = `${part.photo ? `<img src="img/${part.photo[0]}.jpg" width="${part.photo[1]}" height="${part.photo[2]}" alt="${esc(part.photo[3])}" data-big>` : ''}<p><b>${esc(part.name)}</b>${esc(part.text)}</p>`;
    };
    explore.addEventListener('click', e => {
      const b = e.target.closest('[data-part]');
      if (b) show(b.getAttribute('aria-pressed') === 'true' ? null : b.dataset.part);
      else if (e.target.closest('.explore-back')) show(null);
    });
    // Resting on a name lights that part in the photo, and the other way round.
    const light = id => all('.spot', photo).forEach(s => s.classList.toggle('is-lit', s.dataset.part === id));
    for (const type of ['pointerover', 'focusin']) explore.addEventListener(type, e => { const b = e.target.closest('[data-part]'); light(b && !explore.classList.contains('is-near') ? b.dataset.part : null); });
    explore.addEventListener('pointerleave', () => light(null));
    show(null);
  }

  /* ---- the spools: what the file wants, what was loaded, and the app's answer from the bench readings ---- */
  const B = window.BENCHMARK, tryit = $('#tryit');
  if (tryit && B) {
    const NAMES = { R7: 'red', R6: 'orange', R4: 'yellow', R1: 'green', M7: 'cyan', M6: 'azure', M8: 'royal blue', R8: 'pink', M4: 'brown', M2: 'white' };
    const spool = id => B.spools.find(s => s.id === id), read = id => { const r = spool(id).reads; return r[r.length - 1]; };
    const pick = { want: 'R7', load: 'M4' }, [near, far] = B.limits.after;
    const draw = () => {
      for (const which of ['want', 'load']) {
        all('button', $(`[data-try="${which}"]`, tryit)).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.id === pick[which])));
      }
      const gap = read(pick.load).d_after[B.order.indexOf(pick.want)], same = pick.want === pick.load;
      const [mark, title, text] = gap <= near ? ['ok', 'Same colour', same ? 'The app has nothing to say, so you just print.' : 'This is one it gets wrong. Those two are too close for it.']
        : gap <= far ? ['look', 'Close, worth a look', same ? 'It’s the right spool, but the reading is a little off, so the app asks you to look.' : 'The app asks you to check the spool before you start.']
          : ['bad', 'Different colour', 'The app shows you both colours before you start. You can still print, because it never blocks one.'];
      $('.tryit-out', tryit).innerHTML = `<div class="pair"><span style="background:${esc(spool(pick.want).hex)}"></span><span style="background:${esc(read(pick.load).after)}"></span></div>
        <div class="pair-names"><span>The file: ${esc(NAMES[pick.want])}</span><span>The sensor read this</span></div>
        <p class="is-${mark}"><b>${esc(title)}</b>${esc(text)}</p><p class="gap">They’re ${gap.toFixed(1)} apart. Up to ${near} counts as the same colour, and past ${far} as a different one.</p>`;
    };
    for (const which of ['want', 'load']) {
      $(`[data-try="${which}"]`, tryit).innerHTML = Object.keys(NAMES).map(id => `<button type="button" data-id="${id}" aria-pressed="false" aria-label="${esc(NAMES[id])}" title="${esc(NAMES[id])}, ${esc(spool(id).brand)}" style="--c:${esc(spool(id).hex)}"></button>`).join('');
    }
    tryit.addEventListener('click', e => {
      const b = e.target.closest('[data-id]');
      if (!b) return;
      pick[b.parentElement.dataset.try] = b.dataset.id;
      draw();
    });
    tryit.hidden = false;
    draw();
  }

  /* ---- the AI's look at a print: a real picture and the note an AI wrote about it. How each one connects is from docs/ai-assistant.md. ---- */
  const AI = {
    claude: ['Claude', 'You sign in with the Claude plan you already have, through Claude Code.'],
    chatgpt: ['ChatGPT', 'You press Continue with ChatGPT and sign in with the plan you already have.'],
    gemini: ['Gemini', 'You paste a key from Google AI Studio.']
  };
  const watch = $('#ai-watch');
  if (watch) {
    const picture = $('.ai-view img', watch), say = $('.ai-say', watch);
    let timer = 0;
    watch.addEventListener('click', e => {
      const b = e.target.closest('[data-ai]');
      if (!b) return;
      const [name, how] = AI[b.dataset.ai];
      clearTimeout(timer);
      all('[data-ai]', watch).forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      zoom(picture, null);
      say.innerHTML = `<p>${esc(name)} gets the picture from the camera…</p>`;
      timer = setTimeout(() => {
        zoom(picture, [44, 46, 17, 28]);
        timer = setTimeout(() => {
          say.innerHTML = `<div class="ai-note"><i>Worth a look</i><p><b>A thin loose strand of filament arcs across the top of the duck print, typical of minor stringing.</b></p><p>You decide what happens next: just a note, a message on your phone, or a pause.</p></div>
            <p class="ai-how"><b>Connecting ${esc(name)}</b>${esc(how)}</p>`;
        }, still ? 0 : 900);
      }, still ? 0 : 500);
    });
  }

  /* ---- the slicer's steps ---- */
  const STEPS = {
    prepare: [null, null],
    paint: ['Give each part its own head, or paint colours straight onto the model with a brush or a fill. You can paint where supports go, and where they mustn’t, in the same way.',
      'slicer-paint', 'A 3DBenchy painted in blue, white and orange, with the Paint colours panel open at the right.'],
    preview: ['Once it’s sliced you can drag through every layer and see what each line is for, how long the print takes, how much filament it needs and what that costs. This one was sliced in the online demo.',
      'slicer-preview', 'The Preview with the 3DBenchy cut open at layer 134 of 240, and the time, filament and cost at the left.'],
    confirm: ['Before anything prints, the app compares the file with what’s in the printer: the colours, the materials, the nozzles, and whether any move would leave the plate. If something doesn’t match, it says so here.',
      'slicer-confirm', 'The Confirm print window: Everything checks out, with the time, filament, cost and the head the colour prints on.'],
    watch: ['Then it goes to the printer, or into the queue. You can watch it grow on a 3D copy of your U1, and press a part of the printer to move it, heat it or load it.',
      'app-twin', 'The Printer page: a 3D copy of a U1 in the middle of a print, with each head’s temperature on it.']
  };
  const tabs = all('.steps-tabs [data-step]'), panel = $('#step-panel');
  if (tabs.length && panel) {
    const words = $('.step-say', panel), picture = $('img', panel);
    STEPS.prepare = [words.textContent, 'slicer-prepare', picture.alt];
    const choose = tab => {
      const [text, name, alt] = STEPS[tab.dataset.step];
      tabs.forEach(t => { t.setAttribute('aria-selected', String(t === tab)); t.tabIndex = t === tab ? 0 : -1; });
      panel.setAttribute('aria-labelledby', tab.id);
      words.textContent = text;
      picture.src = `img/${name}.jpg`;
      picture.alt = alt;
    };
    tabs.forEach((tab, i) => {
      tab.addEventListener('click', () => choose(tab));
      tab.addEventListener('keydown', e => {
        const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
        if (next === undefined) return;
        e.preventDefault();
        const to = tabs[(next + tabs.length) % tabs.length];
        to.focus();
        choose(to);
      });
    });
  }

  /* ---- any picture marked data-big opens at full size ---- */
  let big = null;
  const openBig = img => {
    if (!big) {
      big = document.createElement('dialog');
      big.className = 'fullsize';
      big.innerHTML = '<img alt=""><button type="button" aria-label="Close">&times;</button>';
      big.addEventListener('click', () => big.close());
      document.body.append(big);
    }
    const shown = $('img', big);
    shown.src = img.currentSrc || img.src;
    shown.alt = img.alt;
    big.setAttribute('aria-label', img.alt);
    big.showModal();
  };
  document.addEventListener('click', e => { const img = e.target.closest('img[data-big]'); if (img) openBig(img); });
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('img[data-big]')) { e.preventDefault(); openBig(e.target); } });
  all('img[data-big]').forEach(img => { img.tabIndex = 0; img.setAttribute('role', 'button'); });
})();
