// Caches only the offline page. Printer readings, API replies, control
// requests and the app itself are not cached.
const OFFLINE_CACHE = 'dejavu-offline-v10';
self.addEventListener('install', event => {
  // cache: 'reload' skips the browser's own cache, so an update always stores
  // the new page.
  event.waitUntil(
    caches
      .open(OFFLINE_CACHE)
      .then(cache => cache.add(new Request('offline.html', { cache: 'reload' })))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches
      .keys()
      .then(keys =>
        Promise.all(
          keys
            .filter(k => k.startsWith('dejavu-offline-') && k !== OFFLINE_CACHE)
            .map(k => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

const pause = ms => new Promise(done => setTimeout(done, ms));

// Deja Vu1 restarting (an update, a crash, the computer waking) is usually
// back within a few seconds, and a refused connection comes back at once, so
// ask again for about 4 seconds before showing the offline page.
async function navigate(request) {
  for (let attempt = 0; attempt < 6; attempt++) {
    try {
      return await fetch(request);
    } catch (_) {
      await pause(700);
    }
  }

  return (await caches.match('offline.html')) || Response.error();
}

self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (
    event.request.method !== 'GET' ||
    event.request.mode !== 'navigate' ||
    url.origin !== self.location.origin ||
    url.pathname.startsWith('/api/')
  )
    return;

  event.respondWith(navigate(event.request));
});
