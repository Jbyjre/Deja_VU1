/* The film, on the product page and on the online demo's first card.
   A page holds a [data-film] box with a picture button inside it ([data-film-play]). Pressing it puts YouTube's player in the
   box, so the film plays where it is. Any [data-film-at="seconds"] button starts it there. Nothing is asked of YouTube before a
   press. A new cut means a new id here and in README.md: tools/film_check.py compares the two. */
(() => {
  const FILM = '4jVRlqfx6X8';

  function play(box, at) {
    const start = at ? `&start=${at}` : '';
    let player = box.querySelector('iframe');
    const first = !player;
    if (first) {
      player = document.createElement('iframe');
      player.title = 'The Deja Vu1 film';
      player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      player.allowFullscreen = true;
      // YouTube's player refuses (Error 153) when it is not told which site it is on.
      player.referrerPolicy = 'strict-origin-when-cross-origin';
    }
    player.src = `https://www.youtube-nocookie.com/embed/${FILM}?autoplay=1&rel=0&playsinline=1${start}`;
    if (first) {
      box.querySelector('[data-film-play]').replaceWith(player);
      box.classList.add('is-playing');
    }
    player.focus({ preventScroll: true });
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
