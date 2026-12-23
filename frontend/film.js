/* The film, on the product page and on the online demo's first card.
   A page holds a [data-film] box with a picture button inside it ([data-film-play]). Pressing it puts the player in the box.
   Any [data-film-at="seconds"] button starts the film there. Nothing of the film is downloaded before a press.

   The film is six-second pieces in media/film/ (film.m3u8 lists them), because the site's host sends whole files only: one long
   file could not be jumped through, and an iPhone would refuse it. Safari and newer Chromium browsers play the list themselves.
   For the others, the pieces are handed to the browser one by one here. Every file in media/film/ is written by the film's own
   tool; `python3 tools/film_check.py` finds a place that still shows an older cut. */
(() => {
  const BASE = 'media/film/';
  const AHEAD = 40;                                 // seconds kept ready in front of the picture

  const once = (target, name) => new Promise((resolve, reject) => {
    target.addEventListener(name, resolve, { once: true });
    target.addEventListener('error', () => reject(new Error('The browser could not play it')), { once: true });
  });

  async function bytes(name) {
    const answer = await fetch(BASE + name);
    if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
    return answer.arrayBuffer();
  }

  async function feed(video) {
    const info = await (await fetch(BASE + 'film.json')).json();
    const type = `video/mp4; codecs="${info.codecs}"`;
    const Source = window.MediaSource || window.ManagedMediaSource;
    if (!Source || !Source.isTypeSupported(type)) throw new Error('This browser cannot play the film');
    const starts = [];
    const total = info.pieces.reduce((sum, length) => {
      starts.push(sum);
      return sum + length;
    }, 0);
    const media = new Source();
    if (window.ManagedMediaSource && !window.MediaSource) video.disableRemotePlayback = true;
    const opened = once(media, 'sourceopen');
    video.src = URL.createObjectURL(media);
    await opened;
    const buffer = media.addSourceBuffer(type);
    media.duration = total;
    const put = async data => {
      const done = once(buffer, 'updateend');
      buffer.appendBuffer(data);
      await done;
    };
    await put(await bytes('start.mp4'));
    const have = new Set();
    let busy = false;
    const next = () => {
      const now = video.currentTime;
      let i = starts.findIndex((start, n) => now < start + info.pieces[n]);
      if (i < 0) return -1;
      while (i < starts.length && have.has(i)) i++;
      return i < starts.length && starts[i] < now + AHEAD ? i : -1;
    };
    const fill = async () => {
      if (busy) return;
      busy = true;
      try {
        for (let i = next(); i >= 0; i = next()) {
          await put(await bytes(String(i).padStart(3, '0') + '.m4s'));
          have.add(i);
          if (i === starts.length - 1 && media.readyState === 'open') media.endOfStream();
        }
      } catch (e) {
        failed(video);
      } finally {
        busy = false;
      }
    };
    video.addEventListener('timeupdate', fill);
    video.addEventListener('seeking', fill);
    fill();
  }

  function failed(video) {
    const box = video.closest('[data-film]');
    if (!box || box.querySelector('.film-failed')) return;
    const say = document.createElement('p');
    say.className = 'film-failed';
    say.setAttribute('role', 'status');
    say.textContent = 'The film did not load. Check the connection and open this page again.';
    box.append(say);
  }

  async function play(box, at) {
    let video = box.querySelector('video');
    if (!video) {
      const picture = box.querySelector('img');
      video = document.createElement('video');
      video.controls = true;
      video.playsInline = true;
      video.poster = picture ? picture.getAttribute('src') : '';
      video.setAttribute('aria-label', 'The Deja Vu1 film');
      const words = document.createElement('track');
      Object.assign(words, { kind: 'captions', srclang: 'en', label: 'English', src: BASE + 'captions.vtt' });
      video.append(words);
      box.querySelector('[data-film-play]').replaceWith(video);
      box.classList.add('is-playing');
      if (video.canPlayType('application/vnd.apple.mpegurl')) {
        video.src = BASE + 'film.m3u8';
        // A browser that says it can and then can't gets the pieces the other way.
        video.addEventListener('error', () => feed(video).then(() => video.play()).catch(() => failed(video)), { once: true });
      } else {
        await feed(video).catch(() => failed(video));
      }
      video.focus({ preventScroll: true });
    }
    if (at) {
      if (video.readyState < 1) await new Promise(resolve => video.addEventListener('loadedmetadata', resolve, { once: true }));
      video.currentTime = at;
    }
    video.play().catch(() => {});                   // refused by a browser that wants a second press: its own button is there
  }

  document.addEventListener('click', event => {
    const button = event.target.closest('[data-film-play], [data-film-at]');
    if (!button) return;
    const box = button.closest('[data-film]') || document.querySelector('[data-film]');
    if (!box) return;
    event.preventDefault();
    play(box, Number(button.dataset.filmAt) || 0);
    if (button.dataset.filmAt) box.scrollIntoView({ block: 'nearest' });
  });
})();
