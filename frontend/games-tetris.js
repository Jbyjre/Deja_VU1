// Tetris. Loaded with the other games (app-extras.js, loadGames).
// Tetris, Pac-Man and Solitaire. Loaded after games-shell.js (app.js
// loadGames) and shares the arcade's global names.
function newTetris() {
  // Tetris on the standard 10 x 20 well: a shuffled bag of all seven pieces, a
  // ghost piece, hold, wall kicks, half a second to slide a piece once it
  // lands, and gravity that speeds up every ten lines. Tapping the board turns
  // the piece.
  const t = plusTools(),
    key = 'dejavu1.tetris.v2.best',
    COLS = 10,
    ROWS = 20,
    C = 30,
    W = COLS * C,
    H = ROWS * C;
  const SHAPES = [
    [[1, 1, 1, 1]],
    [
      [1, 0, 0],
      [1, 1, 1]
    ],
    [
      [0, 0, 1],
      [1, 1, 1]
    ],
    [
      [1, 1],
      [1, 1]
    ],
    [
      [0, 1, 1],
      [1, 1, 0]
    ],
    [
      [0, 1, 0],
      [1, 1, 1]
    ],
    [
      [1, 1, 0],
      [0, 1, 1]
    ]
  ];
  const COLORS = ['#4fd8ff', '#5b7cff', '#ff9f43', '#ffd84a', '#5ee07a', '#c77dff', '#ff5f6d'];

  plusStats([
    ['Score', 'te-score'],
    ['Lines', 'te-lines'],
    ['Level', 'te-level'],
    ['Best', 'te-best', true, gameBest(key) || '—']
  ]);

  plusFrame(
    'Tetris',
    '← → move · ↑ or X turns · Z turns back · ↓ drops faster · Space drops at once · C holds · P pauses',
    `<div class="tetris-v2"><div class="arcade-stage"><canvas id="te-canvas" class="tetris-canvas" aria-label="Tetris well"></canvas>
       <div class="game-overlay" id="te-overlay"><div class="g-title">TETRIS</div><div class="g-sub">Fill a whole row to clear it. Clear four at once for the biggest score.</div><button class="btn primary" type="button">Start</button></div></div>
     <aside class="tetris-side"><b>Next</b><canvas id="te-next" width="96" height="216" aria-label="Next pieces"></canvas><b>Hold</b><canvas id="te-hold" width="96" height="72" aria-label="Held piece"></canvas><button class="btn" type="button" id="te-pause">Pause</button></aside></div>
     <div class="arcade-pad wide" aria-label="Tetris buttons"><button class="btn" type="button" data-te="left" aria-label="Move left">◀</button><button class="btn" type="button" data-te="rotate" aria-label="Turn">⟳</button><button class="btn" type="button" data-te="right" aria-label="Move right">▶</button><button class="btn" type="button" data-te="soft" aria-label="Drop faster">▼</button><button class="btn" type="button" data-te="hard" aria-label="Drop at once">⤓</button><button class="btn" type="button" data-te="hold" aria-label="Hold">Hold</button></div>
     <div class="arcade-actions"><span id="te-message" role="status">Press Start.</span></div>`,
    t
  );
  const canvas = $('te-canvas'),
    ctx = canvas.getContext('2d'),
    dpr = Math.min(2, window.devicePixelRatio || 1);

  canvas.width = W * dpr;
  canvas.height = H * dpr;
  let board,
    bag,
    queue,
    cur,
    hold,
    usedHold,
    score = 0,
    lines = 0,
    level = 1,
    state = 'idle',
    paused = false,
    fallClock = 0,
    lockClock = 0,
    lockMoves = 0,
    flash = null,
    flashClock = 0;

  const msg = text => {
    $('te-message').textContent = text;
  };

  const hud = () => {
    $('te-score').textContent = score.toLocaleString();
    $('te-lines').textContent = lines;
    $('te-level').textContent = level;
  };

  const shuffle = a => {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };

  const take = () => {
    if (!bag.length) bag = shuffle([0, 1, 2, 3, 4, 5, 6]);
    return bag.pop();
  };

  const spawn = id => ({
    id,
    shape: SHAPES[id].map(r => r.slice()),
    x: Math.floor((COLS - SHAPES[id][0].length) / 2),
    y: 0
  });

  const hits = (p, dx = 0, dy = 0, shape = p.shape) =>
    shape.some((row, r) =>
      row.some((v, c) => {
        if (!v) return false;
        const x = p.x + c + dx,
          y = p.y + r + dy;
        return x < 0 || x >= COLS || y >= ROWS || (y >= 0 && board[y][x]);
      })
    );

  // Seconds per row: the usual guideline curve, about 1 s at level 1.
  const gravity = () => Math.max(0.03, Math.pow(0.8 - (level - 1) * 0.007, level - 1));

  function next() {
    cur = spawn(queue.shift());
    queue.push(take());
    usedHold = false;
    fallClock = 0;
    lockClock = 0;
    lockMoves = 0;
    if (hits(cur)) gameOver();
    drawSide();
  }

  function start() {
    board = Array.from({ length: ROWS }, () => Array(COLS).fill(0));
    bag = [];
    queue = [take(), take(), take()];
    hold = null;
    score = 0;
    lines = 0;
    level = 1;
    flash = null;
    state = 'play';
    paused = false;
    $('te-overlay').style.display = 'none';
    $('te-pause').textContent = 'Pause';
    msg('Fill whole rows to clear them.');
    hud();
    next();
  }

  function gameOver() {
    state = 'over';
    const best = Math.max(gameBest(key), score);
    setGameBest(key, best);
    $('te-best').textContent = best.toLocaleString();
    const o = $('te-overlay');
    o.style.display = '';
    o.innerHTML = `<div class="g-title">GAME OVER</div><div class="g-sub">${score.toLocaleString()} points · ${lines} lines · level ${level}</div><button class="btn primary" type="button">Play again</button>`;
    msg('The stack reached the top.');
  }

  function pause(on) {
    if (state !== 'play') return;
    paused = on;
    $('te-pause').textContent = on ? 'Resume' : 'Pause';
    msg(on ? 'Paused.' : 'Back to it.');
  }

  const grounded = () => hits(cur, 0, 1);

  function shift(dx) {
    if (!hits(cur, dx, 0)) {
      cur.x += dx;
      if (grounded() && lockMoves < 15) {
        lockClock = 0;
        lockMoves++;
      }
    }
  }

  function rotate(dir) {
    const s = cur.shape,
      r =
        dir > 0
          ? s[0].map((_, i) => s.map(row => row[i]).reverse())
          : s[0].map((_, i) => s.map(row => row[row.length - 1 - i]));
    for (const [kx, ky] of [
      [0, 0],
      [-1, 0],
      [1, 0],
      [-2, 0],
      [2, 0],
      [0, -1]
    ]) {
      if (!hits(cur, kx, ky, r)) {
        cur.x += kx;
        cur.y += ky;
        cur.shape = r;
        if (grounded() && lockMoves < 15) {
          lockClock = 0;
          lockMoves++;
        }
        return;
      }
    }
  }

  function lock() {
    cur.shape.forEach((row, r) =>
      row.forEach((v, c) => {
        if (v && cur.y + r >= 0) board[cur.y + r][cur.x + c] = cur.id + 1;
      })
    );
    const full = board.map((row, i) => (row.every(Boolean) ? i : -1)).filter(i => i >= 0);

    if (full.length) {
      flash = full;
      flashClock = 0;
      const n = full.length;

      score += [0, 100, 300, 500, 800][n] * level;
      lines += n;
      msg(n === 4 ? 'Tetris! Four lines at once.' : `${n} line${n > 1 ? 's' : ''} cleared.`);
      const lv = Math.floor(lines / 10) + 1;

      if (lv > level) {
        level = lv;
        msg(`Level ${level}: pieces fall faster.`);
      }
      hud();
    } else next();
  }

  function hard() {
    let n = 0;
    while (!hits(cur, 0, 1)) {
      cur.y++;
      n++;
    }
    score += n * 2;
    hud();
    lock();
  }

  function soft() {
    if (!hits(cur, 0, 1)) {
      cur.y++;
      score += 1;
      fallClock = 0;
      hud();
    }
  }

  function holdPiece() {
    if (usedHold) return;
    const id = cur.id;
    if (hold == null) {
      hold = id;
      next();
    } else {
      cur = spawn(hold);
      hold = id;
    }

    usedHold = true;
    drawSide();
  }

  function step() {
    if (state === 'play' && !paused) {
      const dt = 1 / 60;
      if (flash) {
        flashClock += dt;
        if (flashClock > 0.22) {
          board = board.filter((_, i) => !flash.includes(i));
          while (board.length < ROWS) board.unshift(Array(COLS).fill(0));
          flash = null;
          next();
        }
      } else if (grounded()) {
        lockClock += dt;
        if (lockClock >= 0.5) lock();
      } else {
        fallClock += dt;
        if (fallClock >= gravity()) {
          fallClock = 0;
          cur.y++;
        }
      }
    }
  }

  const cellAt = (c2, x, y, col, alpha = 1) => {
    c2.globalAlpha = alpha;
    c2.fillStyle = col;
    c2.fillRect(x + 1, y + 1, C - 2, C - 2);
    c2.fillStyle = 'rgba(255,255,255,.22)';
    c2.fillRect(x + 1, y + 1, C - 2, 4);
    c2.globalAlpha = 1;
  };

  function draw() {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = '#0d1624';
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = 'rgba(255,255,255,.05)';
    ctx.beginPath();
    for (let x = 1; x < COLS; x++) {
      ctx.moveTo(x * C + 0.5, 0);
      ctx.lineTo(x * C + 0.5, H);
    }
    for (let y = 1; y < ROWS; y++) {
      ctx.moveTo(0, y * C + 0.5);
      ctx.lineTo(W, y * C + 0.5);
    }
    ctx.stroke();
    if (!board) return;
    board.forEach((row, y) =>
      row.forEach((v, x) => {
        if (v)
          cellAt(
            ctx,
            x * C,
            y * C,
            flash && flash.includes(y) && Math.floor(flashClock * 20) % 2
              ? '#ffffff'
              : COLORS[v - 1]
          );
      })
    );
    if (cur && state !== 'over' && !flash) {
      let gy = 0;
      while (!hits(cur, 0, gy + 1)) gy++;
      cur.shape.forEach((row, r) =>
        row.forEach((v, c) => {
          if (v && cur.y + r + gy >= 0) {
            ctx.strokeStyle = COLORS[cur.id];
            ctx.globalAlpha = 0.55;
            ctx.strokeRect((cur.x + c) * C + 2.5, (cur.y + r + gy) * C + 2.5, C - 5, C - 5);
            ctx.globalAlpha = 1;
          }
        })
      );
      cur.shape.forEach((row, r) =>
        row.forEach((v, c) => {
          if (v && cur.y + r >= 0) cellAt(ctx, (cur.x + c) * C, (cur.y + r) * C, COLORS[cur.id]);
        })
      );
    }

    if (paused) {
      ctx.fillStyle = 'rgba(0,0,0,.5)';
      ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 18px ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.fillText('PAUSED', W / 2, H / 2);
    }
  }

  function mini(cv, ids) {
    const c2 = cv.getContext('2d');
    c2.clearRect(0, 0, cv.width, cv.height);
    ids.forEach((id, i) => {
      if (id == null) return;
      const s = SHAPES[id],
        m = 18,
        ox = (cv.width - s[0].length * m) / 2,
        oy = i * 72 + (72 - s.length * m) / 2;

      s.forEach((row, r) =>
        row.forEach((v, c) => {
          if (v) {
            c2.fillStyle = COLORS[id];
            c2.fillRect(ox + c * m + 1, oy + r * m + 1, m - 2, m - 2);
          }
        })
      );
    });
  }

  function drawSide() {
    mini($('te-next'), queue.slice(0, 3));
    mini($('te-hold'), [hold]);
  }

  const act = a => {
    if (state !== 'play') {
      if (a === 'start') start();
      return;
    }
    if (a === 'pause') {
      pause(!paused);
      return;
    }
    if (paused || flash) return;
    ({
      left: () => shift(-1),
      right: () => shift(1),
      rotate: () => rotate(1),
      back: () => rotate(-1),
      soft,
      hard,
      hold: holdPiece
    })[a]?.();
  };

  const KEYS = {
    ArrowLeft: 'left',
    ArrowRight: 'right',
    ArrowUp: 'rotate',
    KeyX: 'rotate',
    KeyZ: 'back',
    ArrowDown: 'soft',
    Space: 'hard',
    KeyC: 'hold',
    KeyP: 'pause',
    Escape: 'pause'
  };

  t.on(document, 'keydown', e => {
    if ($('tab-games')?.hidden || e.target.closest?.('input,textarea,select')) return;
    const a = KEYS[e.code];
    if (!a) return;
    e.preventDefault();
    if (state !== 'play' && (a === 'hard' || a === 'rotate')) {
      start();
      return;
    }
    if (
      e.repeat &&
      (a === 'hard' || a === 'hold' || a === 'rotate' || a === 'back' || a === 'pause')
    )
      return;

    act(a);
  });

  document.querySelectorAll('[data-te]').forEach(b =>
    t.on(b, 'pointerdown', e => {
      e.preventDefault();
      if (state !== 'play') start();
      else act(b.dataset.te);
    })
  );
  let touch = null;

  t.on(canvas, 'pointerdown', e => {
    touch = { x: e.clientX, y: e.clientY };
  });
  t.on(canvas, 'pointerup', e => {
    if (!touch || state !== 'play') return;
    const dx = e.clientX - touch.x,
      dy = e.clientY - touch.y;

    touch = null;
    if (Math.max(Math.abs(dx), Math.abs(dy)) < 14) {
      act('rotate');
      return;
    }
    if (Math.abs(dx) > Math.abs(dy)) {
      const cells = Math.max(
        1,
        Math.round(Math.abs(dx) / (canvas.getBoundingClientRect().width / COLS))
      );
      for (let i = 0; i < cells; i++) act(dx > 0 ? 'right' : 'left');
    } else if (dy > 0) act('hard');
  });

  t.on($('te-overlay'), 'click', e => {
    if (e.target.closest('button')) start();
  });
  t.on($('te-pause'), 'click', () => {
    if (state === 'play') pause(!paused);
    else start();
  });
  t.on(document, 'visibilitychange', () => {
    if (document.hidden) pause(true);
  });
  t.on(window, 'blur', () => pause(true));
  board = Array.from({ length: ROWS }, () => Array(COLS).fill(0));
  bag = [];
  queue = [take(), take(), take()];
  hold = null;
  hud();
  draw();
  drawSide();
  t.every(step, 1000 / 60);
  t.every(draw, 0);
}
