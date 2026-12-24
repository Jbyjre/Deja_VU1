/* colour-split.js: more colours than heads, in Files.
 *
 * A project with more colours than the U1's four heads gets three ways to print them under the colour panel: share heads (the panel above), the
 * fewest jobs of four colours (whole objects grouped, the others switched off in each copy), or one print that pauses so a spool can be swapped by
 * hand (colours that follow each other in height reuse a head). The plans come from GET /api/colours/split (backend/colour_split.py); the copies
 * are saved by POST /api/colours/split/jobs and /swaps. A copy made for hand swaps shows its pauses and slices as it is, because Deja Vu1 adds the
 * pauses to the G-code after the engine runs. Sentences are built here from the plan, one whole sentence each, so a translation never joins pieces.
 */
'use strict';
window.ColourSplit = (() => {
  const host = () => $('fd-split-host');

  function swapSentences(pauses) {
    const out = [];
    pauses.forEach((p, i) =>
      (p.swaps || []).forEach(s => {
        out.push(
          `Pause ${i + 1} at ${p.z} mm: take ${s.out_name} out of head ${s.head + 1} and load ${s.in_name}.`
        );
      })
    );
    return out;
  }

  /* How often the print stops and how many spools are swapped, one whole sentence per case. */
  function stopsSentence(stops, spools, offer) {
    if (stops === 1 && spools === 1)
      return offer
        ? 'One print that stops once for you to swap one spool.'
        : 'The print stops once for you to swap one spool.';
    if (stops === 1)
      return offer
        ? `One print that stops once for you to swap ${spools} spools.`
        : `The print stops once for you to swap ${spools} spools.`;
    return offer
      ? `One print that stops ${stops} times for you to swap ${spools} spools in all.`
      : `The print stops ${stops} times for you to swap ${spools} spools in all.`;
  }

  function jobSentence(job, i) {
    const shown = job.names.slice(0, 6);
    const more = job.names.length - 6;
    const names =
      more > 0 || shown.length === 1
        ? shown.join(', ')
        : `${shown.slice(0, -1).join(', ')} and ${shown[shown.length - 1]}`;
    const k = job.colours.length;

    if (more > 0)
      return k === 1
        ? `Job ${i + 1} prints ${names} and ${more} more in one colour.`
        : `Job ${i + 1} prints ${names} and ${more} more in ${k} colours.`;

    return k === 1
      ? `Job ${i + 1} prints ${names} in one colour.`
      : `Job ${i + 1} prints ${names} in ${k} colours.`;
  }

  const list = rows =>
    `<ul class="cs-list">${rows.map(r => `<li class="cm-fit"><span>${esc(r)}</span></li>`).join('')}</ul>`;
  const fileChip = name =>
    `<button class="chip-btn" type="button" data-open-file="${esc(name)}">${esc(name)}</button>`;

  function wire(box) {
    box
      .querySelectorAll('[data-open-file]')
      .forEach(b => b.addEventListener('click', () => Workshop.openFile(b.dataset.openFile)));
  }

  /* Slices the copy as it is, so the server adds the pauses (slicer_bridge reads the plan inside it). */
  async function sliceAsItIs(entry, button) {
    if (typeof tourOn === 'function' && tourOn()) {
      toast('Not in the online demo. The app slices this on your computer.', 'warn');
      return;
    }
    button.disabled = true;
    const r = await postJSON(api('/api/slicer/slice'), { name: entry.name, profile: null });

    button.disabled = false;
    if (window.Activity) Activity.refresh();
    if (!r.ok) {
      toast((r.body && r.body.error) || 'Slicing could not start', 'warn', 8000);
      return;
    }
    toast(
      'Slicing with the hand-swap pauses. The G-code appears in Files when it is done.',
      'info',
      6000
    );
  }

  function showPlanned(entry, plan) {
    const box = host();
    if (!box) return;
    if (plan.problem) {
      box.innerHTML = `<section class="cm cs" aria-labelledby="cs-title"><h3 class="fd-h" id="cs-title">Hand swaps in this copy</h3><p class="cm-warn" role="alert">${esc(plan.problem)}</p></section>`;
      return;
    }
    const pauses = plan.pauses || [];
    const spools = pauses.reduce((n, p) => n + (p.swaps || []).length, 0);

    box.innerHTML = `
      <section class="cm cs" aria-labelledby="cs-title">
        <div class="cm-head">
          <h3 class="fd-h" id="cs-title">Hand swaps in this copy</h3>
          <p class="cm-sub">${stopsSentence(pauses.length, spools, false)}</p>
        </div>
        ${list(swapSentences(pauses))}
        <p class="cm-sub">Deja Vu1 adds a pause before each of these heights when it slices this copy. Opening it in the Slicer would rebuild its settings and lose the pauses, so slice it from here.</p>
        <p class="cm-sub">When the printer pauses, change the spool on that head the way you normally change filament on the U1, then resume the print.</p>
        <div class="cm-actions"><button class="btn small primary" type="button" data-cs="slice">Slice with the pauses</button></div>
      </section>`;
    box
      .querySelector('[data-cs="slice"]')
      .addEventListener('click', e => sliceAsItIs(entry, e.currentTarget));
  }

  async function showOptions(entry, stillOpen) {
    const box = host();
    if (!box) return;
    const data = await getJSON(
      api(`/api/colours/split?name=${encodeURIComponent(entry.name)}`)
    ).catch(() => null);
    if (!stillOpen() || !data || !box.isConnected) return;
    if (!data.over) {
      if (data.reason)
        box.innerHTML = `<section class="cm cs" aria-labelledby="cs-title"><h3 class="fd-h" id="cs-title">Every colour, more than four heads</h3><p class="cm-sub">${esc(data.reason)}</p></section>`;
      return;
    }

    const jobs = data.jobs || {},
      swaps = data.swaps || {};
    const pauses = swaps.pauses || [];
    const spools = pauses.reduce((n, p) => n + (p.swaps || []).length, 0);
    const start = (swaps.heads || []).map(h => `head ${h.head + 1}: ${h.first_name}`);
    const jobsCost = `${(jobs.jobs || []).length} prints, each with its own objects. Take one job's parts off the plate before you start the next.`;
    const jobsButton = `Save ${(jobs.jobs || []).length} job files`;
    const startLine = `Load to start: ${start.join(', ')}.`;

    box.innerHTML = `
      <section class="cm cs" aria-labelledby="cs-title">
        <div class="cm-head">
          <h3 class="fd-h" id="cs-title">Every colour, more than four heads</h3>
          <p class="cm-sub">The model uses ${data.over.used} colours and the U1 has ${data.over.heads} heads. Sharing heads is above; these two ways keep every colour.</p>
        </div>
        <div class="cs-way${jobs.possible ? '' : ' is-off'}">
          <h4 class="cs-name">Split into jobs</h4>
          ${
            jobs.possible
              ? `
            <p class="cs-cost">${esc(jobsCost)}</p>
            ${list(jobs.jobs.map(jobSentence))}
            <div class="cm-actions"><button class="btn small" type="button" data-cs="jobs">${esc(jobsButton)}</button></div>`
              : `<p class="cs-cost">${esc(jobs.reason || '')}</p>`
          }
        </div>
        <div class="cs-way${swaps.possible ? '' : ' is-off'}">
          <h4 class="cs-name">One print, swap spools by hand</h4>
          ${
            swaps.possible
              ? `
            <p class="cs-cost">${stopsSentence(pauses.length, spools, true)}</p>
            <p class="cm-sub">${esc(startLine)}</p>
            ${list(swapSentences(pauses))}
            <p class="cm-sub">The heights come from the model's shape, with a margin for the solid layers each colour reaches.</p>
            <div class="cm-actions"><button class="btn small primary" type="button" data-cs="swaps">Save the hand-swap copy</button></div>`
              : `<p class="cs-cost">${esc(swaps.reason || '')}</p>`
          }
        </div>
        <p class="cm-status" role="status" aria-live="polite"></p>
      </section>`;
    box
      .querySelectorAll('[data-cs]')
      .forEach(b => b.addEventListener('click', () => save(entry, b)));
  }

  async function save(entry, button) {
    if (typeof tourOn === 'function' && tourOn()) {
      toast('Not in the online demo. The app saves the copy in your library.', 'warn');
      return;
    }
    const box = host(),
      status = box.querySelector('.cm-status'),
      kind = button.dataset.cs;

    button.disabled = true;
    const r = await postJSON(api(`/api/colours/split/${kind}`), { name: entry.name });

    button.disabled = false;
    if (!r.ok) {
      if (status) status.textContent = (r.body && r.body.error) || 'The copy could not be saved';
      toast('Nothing saved', 'warn');
      return;
    }

    if (kind === 'jobs') {
      const names = r.body.files.map(f => f.file.name);
      const saved = `Saved ${names.length} job files:`;
      if (status) status.innerHTML = `${esc(saved)} ${names.map(fileChip).join(' ')}`;
      toast(`Saved ${names.length} job files`, 'ok');
    } else {
      const saved = 'Saved the hand-swap copy. Open it and press Slice with the pauses.';
      if (status) {
        status.textContent = saved;
        status.insertAdjacentHTML('beforeend', ` ${fileChip(r.body.file.name)}`);
      }
      toast(`Saved ${r.body.file.name}`, 'ok', 4200, {
        action: { label: 'Open', run: () => Workshop.openFile(r.body.file.name) }
      });
    }

    wire(box);
    await Workshop.loadFiles();
  }

  /* Called by renderColours (workshop-files.js) with the colour plan it already has; stillOpen() says whether that file is still the one shown. */
  function show(entry, data, stillOpen) {
    const box = host();
    if (!box) return;
    box.innerHTML = '';
    if (data.hand_swaps) showPlanned(entry, data.hand_swaps);
    else if (data.over) showOptions(entry, stillOpen || (() => true));
  }

  return { show, swapSentences };
})();
