// Blackjack. Loaded with the other games (app-extras.js, loadGames).
'use strict';
function newBlackjack() {
  const t = plusTools(),
    key = 'dejavu1.blackjack.best',
    suits = ['♠', '♥', '♦', '♣'],
    ranks = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];
  plusStats([
    ['Bankroll', 'bj-bank'],
    ['Shoe', 'bj-shoe'],
    ['Wins', 'bj-wins'],
    ['Best', 'bj-best', true, gameBest(key) || '—']
  ]);

  plusFrame(
    'Blackjack',
    'H hit · S stand · D double · P basic-strategy hint · dealer stands on soft 17',
    `<div class="blackjack"><div class="bj-table"><div class="bj-hand"><b>DEALER</b><div id="bj-dealer"></div></div><div class="bj-message" id="bj-message">Place your hand.</div><div class="bj-hand"><b>PLAYER</b><div id="bj-player"></div></div></div><div class="bj-controls"><button class="btn primary" id="bj-deal">Deal</button><button class="btn" id="bj-hit">Hit</button><button class="btn" id="bj-stand">Stand</button><button class="btn" id="bj-double">Double</button><button class="btn" id="bj-hint">Hint</button></div></div>`,
    t
  );
  let shoe,
    hand = [],
    dealer = [],
    bank = 100,
    wins = 0,
    wager = 10,
    active = false;

  const card = () => {
    if (shoe.length < 24) shoe = freshShoe();
    return shoe.pop();
  };

  const newShoe = () =>
    suits.flatMap(s => ranks.map((r, i) => ({ s, r, n: Math.min(i + 1, 10), ace: i === 0 })));

  const shuffle = a => {
    for (let i = a.length - 1; i; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };

  const freshShoe = () => shuffle(Array.from({ length: 6 }, () => newShoe()).flat());

  const value = h => {
    let total = h.reduce((n, c) => n + c.n, 0),
      aces = h.filter(c => c.ace).length;
    while (aces && total + 10 <= 21) {
      total += 10;
      aces--;
    }
    return { total, soft: aces > 0 };
  };

  const face = c => c.r + c.s;

  const message = (m, good) => {
    $('bj-message').textContent = m;
    $('bj-message').classList.toggle('good', !!good);
  };

  function draw(hole = true) {
    $('bj-player').innerHTML = hand
      .map(
        c => `<span class="bj-card ${c.s === '♥' || c.s === '♦' ? 'red' : ''}">${face(c)}</span>`
      )
      .join('');
    $('bj-dealer').innerHTML = dealer
      .map(
        (c, i) =>
          `<span class="bj-card ${i === 1 && hole ? 'hidden-card' : ' '}">${i === 1 && hole ? '?' : face(c)}</span>`
      )
      .join('');
    $('bj-bank').textContent = bank;
    $('bj-wins').textContent = wins;
    $('bj-shoe').textContent = shoe.length;
    $('bj-deal').disabled = active;
    for (const id of ['bj-hit', 'bj-stand', 'bj-hint']) $(id).disabled = !active;
    $('bj-double').disabled = !canDouble();
  }

  // Doubling is for the first two cards.
  function canDouble() {
    return active && hand.length === 2 && bank >= wager * 2;
  }

  function finish() {
    active = false;
    const p = value(hand).total,
      d = value(dealer).total,
      pbj = p === 21 && hand.length === 2,
      dbj = d === 21 && dealer.length === 2;

    if (p > 21) {
      bank -= wager;
      message('Bust. Dealer wins.');
    } else if (pbj && !dbj) {
      bank += wager * 1.5;
      wins++;
      message('Blackjack, paid 3:2!', true);
    } else if (dbj && !pbj) {
      bank -= wager;
      message('Dealer blackjack.');
    } else if (d > 21 || p > d) {
      bank += wager;
      wins++;
      message('You win.', true);
    } else if (p === d) {
      message('Push, your wager returns.');
    } else {
      bank -= wager;
      message('Dealer wins.');
    }

    draw(false);
    const best = Math.max(gameBest(key), bank);

    setGameBest(key, best);
    $('bj-best').textContent = best;
  }

  function dealerTurn() {
    while (value(dealer).total < 17) dealer.push(card());
    finish();
  }

  function deal() {
    if (active) return;
    if (bank <= 0) {
      bank = 100;
      message('Bankroll reset for a new shoe.');
    }
    wager = 10;
    shoe = shoe?.length > 24 ? shoe : freshShoe();
    hand = [card(), card()];
    dealer = [card(), card()];
    active = true;
    if (value(hand).total === 21) {
      message('Blackjack, dealer check.');
      dealerTurn();
    } else {
      message('Your move: hit, stand, or double.');
      draw();
    }
  }

  function hit() {
    if (!active) return;
    hand.push(card());
    if (value(hand).total > 21) finish();
    else if (value(hand).total === 21) dealerTurn();
    else draw();
  }

  function stand() {
    if (active) dealerTurn();
  }

  function dbl() {
    if (!canDouble()) return;
    // one more card, then it is the dealer's turn
    wager *= 2;
    hit();
    if (active) stand();
  }

  function hint() {
    if (!active) return;
    const v = value(hand).total,
      up = dealer[0].n;
    if (v <= 11) message('Basic strategy: hit.');
    else if (v >= 17) message('Basic strategy: stand.');
    else if (v === 12 && up >= 4 && up <= 6)
      message('Basic strategy: stand against a weak up-card.');
    else message(up >= 7 ? 'Basic strategy: hit.' : 'Basic strategy: stand.');
  }

  t.on($('bj-deal'), 'click', deal);
  t.on($('bj-hit'), 'click', hit);
  t.on($('bj-stand'), 'click', stand);
  t.on($('bj-double'), 'click', dbl);
  t.on($('bj-hint'), 'click', hint);
  t.on(document, 'keydown', e => {
    if (e.key.toLowerCase() === 'h') hit();
    if (e.key.toLowerCase() === 's') stand();
    if (e.key.toLowerCase() === 'd') dbl();
    if (e.key.toLowerCase() === 'p') hint();
  });

  shoe = freshShoe();
  draw();
}
