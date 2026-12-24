// Starts the live connection, the fleet, files, automations and the glass
// effects, whose code is in the workshop-*.js files. Loaded after them, app.js
// and viewer3d.js.
'use strict';

const Workshop = (() => {
  // from the workshop-*.js files, loaded before this one
  const {
    fmtHours,
    isLive,
    live,
    loadRegistry,
    printerName,
    tween,
    twin,
    twinAnchor,
    twinFx,
    twinPickAt
  } = WorkshopStatus;
  const { flipbookVideo, loadCamera, morph, stopCamera } = WorkshopCamera;
  const { showSlicerPlate } = WorkshopTwin;
  const {
    applyState,
    loadFiles,
    loadQueue,
    openConfirm,
    openDialog,
    openDiff,
    openFile,
    refreshPrinter
  } = WorkshopFiles;
  const { closeDialog, init, nudgeLive, onTab, reconnect, refresh, selectPrinter, watchLive } =
    WorkshopLive;

  document.addEventListener('visibilitychange', nudgeLive);
  window.addEventListener('online', nudgeLive);
  setInterval(watchLive, 10000);
  window.addEventListener('pageshow', e => {
    if (e.persisted) nudgeLive();
  });
  setInterval(() => {
    if (!isLive()) return;
    const age = (performance.now() - live.lastAt) / 1000;
    const how = live.mode === 'ws' ? 'Live' : tourOn() ? 'Recording' : 'Polling 1 s';
    $('rb-live-text').textContent = live.lastAt
      ? `${how} · ${age < 1 ? age.toFixed(1) : Math.round(age)} s`
      : how;
    $('rb-live').classList.toggle('is-stale', age > 3);
  }, 250);

  // "Show on the printer" in the Slicer: its plate on the twin's bed, and the
  // button that takes it off again.
  window.addEventListener('dv-slicer-plate', e => {
    showSlicerPlate(e.detail && e.detail.objects);
    if (e.detail) e.detail.openedCase = !!twin.plateOpenedCase;
  });
  if ($('twin-plate-off'))
    $('twin-plate-off').addEventListener('click', () => showSlicerPlate(null));
  document.addEventListener('click', e => {
    const btn = e.target.closest('[data-att-printer]');
    if (!btn) return;
    const id = btn.dataset.attPrinter,
      tab = btn.dataset.attTab;
    if (id !== (currentPrinter || (live.fleet[0] && live.fleet[0].id)))
      selectPrinter(id, null, true);
    showTab(tab);
  });

  // 5. the live print pill

  // The ribbon at the top already has the print's progress, so the floating
  // pill appears once that has been scrolled out of view. Before that both say
  // the same, and the pill covers the bottom-right corner.
  if ('IntersectionObserver' in window && $('printer-chip')) {
    new IntersectionObserver(([entry]) =>
      document.body.classList.toggle('ribbon-in-view', entry.isIntersecting)
    ).observe($('printer-chip'));
  }

  // The full camera (Printer → Camera & time-lapses) runs only while its part is open.
  window.addEventListener('dv-section', e => {
    if (e.detail.tab !== 'control') return;
    if (e.detail.key === 'camera' || e.detail.key === 'all') loadCamera();
    else stopCamera();
  });

  return {
    init,
    refresh,
    applyState,
    refreshPrinter,
    reconnect,
    onTab,
    isLive,
    selectPrinter,
    morph,
    twinAnchor,
    twinFx,
    twinPickAt,
    openFile,
    openConfirm,
    openDiff,
    loadQueue,
    loadFiles,
    loadRegistry,
    printerName,
    fmtHours,
    openDialog,
    closeDialog,
    tween,
    flipbookVideo
  };
})();

window.Workshop = Workshop;
Workshop.init();
