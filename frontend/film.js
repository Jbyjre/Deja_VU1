// The film: YouTube's player in every [data-film] box, on the product page and
// the online demo's first card. Film.fill(root) does the same for a card made
// later. A new cut needs its new id here and in README.md (tools/film_check.py
// compares them). Film.clip(video, file) is for the two short clips the site
// hosts itself.
window.Film = (() => {
  const FILM = '4jVRlqfx6X8';

  function fill(root = document) {
    for (const box of root.querySelectorAll('[data-film]')) {
      if (box.querySelector('iframe')) continue;
      const player = document.createElement('iframe');
      player.title = 'The Deja Vu1 film, 4 minutes 30 seconds';
      player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      player.allowFullscreen = true;
      // YouTube's player refuses (Error 153) when it is not told which site it
      // is on
      player.referrerPolicy = 'strict-origin-when-cross-origin';
      player.src = `https://www.youtube-nocookie.com/embed/${FILM}?rel=0&playsinline=1`;
      box.replaceChildren(player);
    }
  }

  // A short clip, fetched once and played from memory: the host answers a
  // request for a piece of a file with the whole file, and an iPhone then
  // plays nothing.
  const clips = {};

  function clip(video, file) {
    const had =
      clips[file] ||
      (clips[file] = fetch(file)
        .then(r => (r.ok ? r.blob() : Promise.reject(new Error(r.status))))
        .then(b => URL.createObjectURL(b))
        .catch(() => file));
    video.muted = true;
    video.playsInline = true;
    return had.then(src => {
      if (video.getAttribute('src') !== src) video.src = src;
      return video;
    });
  }

  fill();

  return { fill, clip };
})();
