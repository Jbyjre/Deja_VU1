// A sample of "Your changes": what an AI writes into the person's own folder when asked for
// "a card with my four heads: colour, temperature and how many times each one was swapped in".
// shots.js copies it into the picture app's folder and the page loads it the usual way.
YourChanges.ready(() => {
  const card = document.createElement('section');
  card.className = 'mine-heads';
  card.innerHTML = '<h3>My heads</h3><div class="mine-rows"></div>';
  document.body.append(card);
  const rows = card.querySelector('.mine-rows');

  YourChanges.onPlace(({ place }) => {
    card.hidden = place !== 'printer';
  });
  YourChanges.onPrinter(state => {
    rows.innerHTML = Object.entries(state.toolheads || {})
      .map(([name, head]) => {
        const colour = /^#[0-9a-f]{6}$/i.test(head.filament_color_hex || '')
          ? head.filament_color_hex
          : '#8893a1';
        return (
          `<p><i style="background:${colour}"></i><b>Head ${Number(name.slice(1)) + 1}</b>` +
          `<span>${esc(Math.round(head.temperature))} °C</span><span>${esc(head.swaps || 0)} swaps</span></p>`
        );
      })
      .join('');
  });
});
