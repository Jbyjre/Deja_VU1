// Sky Dash. Loaded with the other games (app-extras.js, loadGames).
'use strict';
function newSkyDash() {
  // Fly through the gaps. One canvas at 60 steps a second, with physics in
  // pixels per second. A flap lifts you about sixty pixels, and the first gate
  // is a few seconds away so you can find the rhythm.
  const t = plusTools(),
    BEST_KEY = 'dejavu1.skydash.best',
    W = 680,
    H = 390,
    GROUND = H - 34,
    BIRD_X = 150,
    R = 13;
  plusStats([
    ['Score', 's2-score'],
    ['Streak', 's2-streak'],
    ['Best', 's2-best', true, gameBest(BEST_KEY) || '0']
  ]);
  plusFrame(
    'Sky Dash',
    'Space, click or tap to flap · fly through the gaps · P pauses',
    `<div class="arcade-stage"><canvas id="s2-canvas" class="arcade-canvas" aria-label="Sky Dash"></canvas>
     <div class="game-overlay" id="s2-overlay"><div class="g-title">SKY DASH</div><div class="g-sub">Each flap lifts you a little. Tap in a steady rhythm to fly through the gaps.</div><button class="btn primary" type="button">Start flight</button></div></div>
     <div class="arcade-actions"><span id="s2-message" role="status">Press Space, click or tap to flap.</span></div>`,
    t
  );
  const canvas = $('s2-canvas'),
    ctx = canvas.getContext('2d'),
    dpr = Math.min(2, window.devicePixelRatio || 1);

  canvas.width = W * dpr;
  canvas.height = H * dpr;
  const STEP = 1 / 60,
    GRAVITY = 1500,
    FLAP = -430,
    TERMINAL = 620;
  let state = 'ready',
    paused = false,
    y = H / 2,
    vy = 0,
    score = 0,
    streak = 0,
    pipes = [],
    clock = 0,
    spawnIn = 1.6,
    crashT = 0;
  const clouds = Array.from({ length: 5 }, (_, i) => ({
    x: i * 160 + Math.random() * 60,
    y: 30 + Math.random() * 110,
    s: 0.6 + Math.random() * 0.6
  }));

  const say = text => {
    $('s2-message').textContent = text;
  };

  const hud = () => {
    $('s2-score').textContent = score;
    $('s2-streak').textContent = streak;
  };

  const speed = () => Math.min(240, 150 + score * 4);
  const gapSize = () => Math.max(112, 150 - score * 1.5);

  function start() {
    state = 'play';
    paused = false;
    y = H / 2;
    vy = FLAP;
    score = 0;
    streak = 0;
    pipes = [];
    clock = 0;
    spawnIn = 1.6;
    crashT = 0;
    $('s2-overlay').style.display = 'none';
    hud();
    say('Keep a steady rhythm.');
  }

  function flap() {
    if (state === 'ready' || state === 'over') {
      start();
      return;
    }
    if (paused) {
      paused = false;
      say('Back in the air.');
    }
    if (state === 'play') vy = FLAP;
  }

  function crash() {
    state = 'crash';
    crashT = 0;
    const best = Math.max(gameBest(BEST_KEY), score);
    setGameBest(BEST_KEY, best);
    $('s2-best').textContent = best;
  }

  function showOver() {
    state = 'over';
    const o = $('s2-overlay');
    o.style.display = '';
    o.innerHTML = `<div class="g-title">FLIGHT ENDED</div><div class="g-sub">${score} gate${score === 1 ? '' : 's'}${streak > 2 ? ` · best run of ${streak}` : ''}</div><button class="btn primary" type="button">Fly again</button>`;
    say('Press Space or tap to fly again.');
  }

  function step() {
    if (!paused) {
      clock += STEP;
      clouds.forEach(c => {
        c.x -= (state === 'play' ? 18 : 8) * c.s * STEP;
        if (c.x < -80) {
          c.x = W + 40;
          c.y = 30 + Math.random() * 110;
        }
      });

      if (state === 'ready') y = H / 2 + Math.sin(clock * 3) * 8;
      if (state === 'play' || state === 'crash') {
        vy = Math.min(TERMINAL, vy + GRAVITY * STEP);
        y += vy * STEP;
        if (y > GROUND - R) {
          y = GROUND - R;
          vy = 0;
          if (state === 'play') crash();
        }

        if (y < R) {
          y = R;
          vy = Math.max(0, vy);
        }
      }

      if (state === 'play') {
        const v = speed();
        pipes.forEach(p => {
          p.x -= v * STEP;
        });
        pipes = pipes.filter(p => p.x > -70);
        spawnIn -= STEP;
        if (spawnIn <= 0) {
          const g = gapSize();
          pipes.push({
            x: W + 10,
            w: 62,
            gap: 70 + g / 2 + Math.random() * (GROUND - 140 - g),
            size: g,
            passed: false
          });

          spawnIn = 270 / v;
        }

        for (const p of pipes) {
          if (!p.passed && p.x + p.w < BIRD_X - R) {
            p.passed = true;
            score++;
            streak++;
            hud();
            if (streak % 5 === 0) say(`${streak} in a row!`);
          }

          // A couple of pixels of forgiveness, so a graze isn't a crash.
          const top = p.gap - p.size / 2,
            bottom = p.gap + p.size / 2,
            r = R - 2;

          if (BIRD_X + r > p.x && BIRD_X - r < p.x + p.w && (y - r < top || y + r > bottom)) {
            crash();
            break;
          }
        }
      }

      if (state === 'crash') {
        crashT += STEP;
        if (crashT > 0.7) showOver();
      }
    }
  }

  function draw() {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const sky = ctx.createLinearGradient(0, 0, 0, H);

    sky.addColorStop(0, '#8fd3ff');
    sky.addColorStop(1, '#dff3ff');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(255, 236, 150, .9)';
    ctx.beginPath();
    ctx.arc(W - 90, 70, 34, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.9)';
    clouds.forEach(c => {
      ctx.beginPath();
      ctx.ellipse(c.x, c.y, 36 * c.s, 14 * c.s, 0, 0, Math.PI * 2);
      ctx.ellipse(c.x + 22 * c.s, c.y - 8 * c.s, 24 * c.s, 14 * c.s, 0, 0, Math.PI * 2);
      ctx.fill();
    });

    pipes.forEach(p => {
      const top = p.gap - p.size / 2,
        bottom = p.gap + p.size / 2;
      const body = ctx.createLinearGradient(p.x, 0, p.x + p.w, 0);

      body.addColorStop(0, '#3fa34d');
      body.addColorStop(0.45, '#7fd66b');
      body.addColorStop(1, '#2f7f3a');
      ctx.fillStyle = body;
      ctx.fillRect(p.x, 0, p.w, top);
      ctx.fillRect(p.x, bottom, p.w, GROUND - bottom);
      ctx.fillStyle = '#2f7f3a';
      ctx.fillRect(p.x - 4, top - 16, p.w + 8, 16);
      ctx.fillRect(p.x - 4, bottom, p.w + 8, 16);
    });

    ctx.fillStyle = '#c9b27a';
    ctx.fillRect(0, GROUND, W, H - GROUND);
    ctx.fillStyle = '#7fc96b';
    ctx.fillRect(0, GROUND, W, 6);
    ctx.fillStyle = 'rgba(0,0,0,.08)';
    const off = (clock * (state === 'play' ? speed() : 40)) % 24;

    for (let x = -off; x < W; x += 24) ctx.fillRect(x, GROUND + 12, 12, 4);

    // The bird tips nose-up when it flaps and nose-down as it falls.
    const tilt = Math.max(-0.45, Math.min(1.1, vy / 520));

    ctx.save();
    ctx.translate(BIRD_X, y);
    ctx.rotate(state === 'ready' ? 0 : tilt);
    ctx.fillStyle = state === 'crash' || state === 'over' ? '#ff8a65' : '#ffb020';
    ctx.beginPath();
    ctx.ellipse(0, 0, R + 2, R, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ffd36b';
    const wing = Math.sin(clock * 22) * 4;

    ctx.beginPath();
    ctx.ellipse(-4, 2 + (state === 'play' ? wing : 0), 7, 4.5, -0.3, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#fff';
    ctx.beginPath();
    ctx.arc(6, -4, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#1b1b1b';
    ctx.beginPath();
    ctx.arc(7.5, -4, 2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ff6b3d';
    ctx.beginPath();
    ctx.moveTo(R, 0);
    ctx.lineTo(R + 9, 3);
    ctx.lineTo(R, 6);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
    if (state === 'play') {
      ctx.fillStyle = 'rgba(255,255,255,.95)';
      ctx.font = 'bold 34px ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.lineWidth = 4;
      ctx.strokeStyle = 'rgba(0,0,0,.25)';
      ctx.strokeText(score, W / 2, 52);
      ctx.fillText(score, W / 2, 52);
    }

    if (paused) {
      ctx.fillStyle = 'rgba(0,0,0,.35)';
      ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 18px ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.fillText('PAUSED · flap to carry on', W / 2, H / 2);
    }
  }

  const pause = () => {
    if (state === 'play' && !paused) {
      paused = true;
      say('Paused. Flap to carry on.');
    }
  };

  t.on(document, 'keydown', e => {
    if ($('tab-games')?.hidden || e.target.closest?.('input,textarea,select,button')) return;
    if (e.code === 'Space' || e.code === 'ArrowUp' || e.code === 'KeyW') {
      e.preventDefault();
      if (!e.repeat) flap();
    } else if (e.code === 'KeyP') {
      e.preventDefault();
      if (paused) flap();
      else pause();
    }
  });

  t.on(canvas, 'pointerdown', e => {
    e.preventDefault();
    flap();
  });
  t.on($('s2-overlay'), 'click', e => {
    if (e.target.closest('button')) start();
  });
  t.on(document, 'visibilitychange', () => {
    if (document.hidden) pause();
  });
  t.on(window, 'blur', pause);
  hud();
  draw();
  t.every(step, 1000 / 60);
  t.every(draw, 0);
}
