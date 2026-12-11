/* Eight browser-only surprises. Shared drawing/input contract: SCENE-API.md. */
(function () {
  'use strict';
  const scenes = globalThis.SurpriseScenes = globalThis.SurpriseScenes || {};
  const TAU = Math.PI * 2;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ease = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;

  function box(ctx, x, y, w, h, r, fill, stroke) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke(); }
  }
  function ellipse(ctx, x, y, rx, ry, fill, stroke) {
    ctx.beginPath(); ctx.ellipse(x, y, Math.max(.01, rx), Math.max(.01, ry), 0, 0, TAU);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke(); }
  }
  function triangle(ctx, points, fill) {
    ctx.beginPath(); ctx.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1]);
    ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
  }
  function eyes(ctx, x, y, r, gazeX, gazeY, env, blink = 0) {
    const sep = r * .42, white = Math.max(2.3, r * .42);
    for (const side of [-1, 1]) {
      if (blink > .65) env.line(ctx, x + side * sep - white, y - r * .12,
        x + side * sep + white, y - r * .12, env.C.ink, 1.5);
      else {
        ellipse(ctx, x + side * sep, y - r * .13, white, white * (1 - blink * .8), env.C.ink);
        env.circle(ctx, x + side * sep + gazeX * white * .38,
          y - r * .13 + gazeY * white * .38, Math.max(1, white * .43), env.C.bg);
      }
    }
  }
  function broom(ctx, x, y, angle, env) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(angle);
    env.line(ctx, 0, -29, 0, 9, env.C.gold, 2.4);
    triangle(ctx, [[-11, 17], [11, 17], [6, 6], [-6, 6]], env.C.coral);
    for (let i = -6; i <= 6; i += 4) env.line(ctx, i, 10, i * 1.3, 17, env.C.gold, 1);
    ctx.restore();
  }

  scenes.janitor = {
    create(env) {
      const dots = env.makeDots(23);
      dots.forEach((p, i) => { p.x = 48 + env.rand() * 145; p.y = 148 + env.rand() * 35; p.r = 3 + env.rand() * 3; p.vx = p.vy = 0; p.targetX = 165 + (i % 5 - 2) * 7; p.targetY = 183 - Math.floor(i / 5) * 7; });
      return { t: 0, dots, angry: false, angryAt: 0, workerX: 20, kick: false };
    },
    update(s, dt, input, env) {
      const sweep = ease((s.t - 1.5) / 3.6);
      s.workerX = lerp(27, 147, ease(s.t / 5.2));
      if (s.t < 5.1) s.dots.forEach(p => {
        if (p.x < s.workerX + 26) { p.x += (p.targetX - p.x) * dt * (1 + sweep * 4); p.y += (p.targetY - p.y) * dt * 4; }
      });
      else {
        env.updateDots(s.dots, dt, { x: input.x, y: .15 + input.y }, { gravity: 125, damping: .985 });
        if (!s.angry && (Math.hypot(input.x, input.y) > .32 || s.kick || env.variant === 'rare')) {
          s.angry = true; s.angryAt = s.t;
          if (s.kick || env.variant === 'rare') s.dots.forEach((p, i) => { p.vx = (i % 2 ? 1 : -1) * (40 + i * 2); p.vy = -45 - i; });
        }
      }
      if (s.angry) s.workerX = 147 - (s.t - s.angryAt) * 38;
    },
    action(s, which) { if (which === 'primary') s.kick = true; },
    draw(ctx, s, env) {
      env.text(ctx, 'TIDYING UP', 120, 43, 11, env.C.mint);
      env.line(ctx, 31, 190, 209, 190, '#27404b', 1);
      env.drawDots(ctx, s.dots);
      env.person(ctx, s.workerX, 166, 1.15, env.C.ink, s.angry ? -1 : Math.sin(s.t * 9) * .6);
      box(ctx, s.workerX - 7, 143, 14, 5, 2, env.C.mint);
      if (!s.angry) broom(ctx, s.workerX + 18, 167, -.32 + Math.sin(s.t * 8) * .2, env);
      else {
        const d = s.t - s.angryAt;
        broom(ctx, 163 + d * 12, 156 - Math.sin(clamp(d, 0, 1.7) / 1.7 * Math.PI) * 48, d * 4, env);
      }
      if (s.t > 5) {
        box(ctx, s.angry ? 58 : 106, 83, s.angry ? 122 : 89, 37, 9, '#14313b', env.C.muted);
        env.text(ctx, s.angry ? 'I JUST CLEANED!' : 'PERFECT.', s.angry ? 119 : 150, 106, s.angry ? 9 : 10, s.angry ? env.C.coral : env.C.gold);
      }
    },
    cue(s) { return s.t < 5 ? 'A little cleaning crew has arrived.' : s.angry ? 'You have been reported to housekeeping.' : 'Tilt to ruin the neat pile. A gives it a nudge.'; }
  };

  scenes['googly-eyes'] = {
    create(env) { return { t: 0, dots: env.makeDots(23), gx: 0, gy: 0, blink: 0 }; },
    update(s, dt, input, env) {
      env.updateDots(s.dots, dt, input, { gravity: 65, damping: .97 });
      s.gx += (input.x - s.gx) * Math.min(1, dt * 10);
      s.gy += (input.y - s.gy) * Math.min(1, dt * 10);
      s.blink = Math.max(0, s.blink - dt * 3.5);
    },
    action(s, which) { if (which === 'primary') s.blink = 1; },
    draw(ctx, s, env) {
      env.text(ctx, s.t < 1.4 ? 'SOMETHING IS WATCHING' : 'OH. ALL OF THEM.', 120, 37, 9, env.C.mint);
      s.dots.forEach((p, i) => {
        const r = p.r + 4;
        env.circle(ctx, p.x, p.y, r, p.color);
        const wake = ease((s.t - i * .035) / .8);
        eyes(ctx, p.x, p.y, r, s.gx, s.gy, env, Math.max(1 - wake, s.blink));
        if (env.variant === 'rare' && i === 0) {
          env.star(ctx, p.x, p.y - r - 7, 7, env.C.gold);
          env.text(ctx, 'BOSS', p.x, p.y + r + 10, 6, env.C.gold);
        }
      });
    },
    cue() { return 'Tilt: every pupil follows. A makes the whole crowd blink.'; }
  };

  scenes['gravity-error'] = {
    create(env) { return { t: 0, dots: env.makeDots(25), repairAt: 4.5 }; },
    update(s, dt, input, env) {
      if (s.t < .9 || s.t > s.repairAt) {
        const upsideDown = env.variant === 'rare' && s.t < s.repairAt + .8;
        env.updateDots(s.dots, dt, { x: input.x * .4, y: upsideDown ? -1 : 1 }, { gravity: 200 });
      } else s.dots.forEach((p, i) => {
        p.x += Math.cos(i + s.t) * dt * 8; p.y += Math.sin(i * .8 + s.t) * dt * 8;
        const dx = p.x - 120, dy = p.y - 120, d = Math.hypot(dx, dy);
        if (d > 103) { p.x = 120 + dx / d * 103; p.y = 120 + dy / d * 103; }
        p.vx = p.vy = 0;
      });
    },
    action(s, which) { if (which === 'primary' && s.t < s.repairAt) s.repairAt = s.t + .2; },
    draw(ctx, s, env) {
      env.drawDots(ctx, s.dots);
      const failed = s.t > .9 && s.t < s.repairAt;
      if (failed) {
        box(ctx, 39, 72, 162, 94, 7, '#091b28', env.C.coral);
        box(ctx, 39, 72, 162, 19, 6, env.C.coral);
        env.text(ctx, 'GRAVITY.EXE', 120, 85, 10, env.C.bg);
        env.text(ctx, 'HAS STOPPED', 120, 111, 13, env.C.ink);
        env.text(ctx, 'Please remain weightless.', 120, 128, 8, env.C.muted);
        box(ctx, 57, 143, 126, 7, 3, '#243846');
        box(ctx, 57, 143, Math.max(1, 126 * clamp((s.t - .9) / Math.max(.1, s.repairAt - .9), 0, 1)), 7, 3, env.C.gold);
      } else if (s.t > s.repairAt) {
        env.text(ctx, env.variant === 'rare' && s.t < s.repairAt + .8 ? 'WRONG WAY!' : 'GRAVITY RESTORED', 120, 51, 11, env.C.mint);
        env.text(ctx, 'Thank you for your patience.', 120, 67, 7, env.C.muted);
      }
    },
    cue(s) { return s.t < s.repairAt ? 'A reboots gravity early. This is a very fake error.' : 'Everything has somewhere to fall again.'; }
  };

  function saucer(ctx, x, y, env, scan) {
    ellipse(ctx, x, y - 7, 20, 17, '#163a4a', env.C.blue);
    ellipse(ctx, x, y, 38, 9, env.C.purple, env.C.ink);
    for (let i = -2; i <= 2; i++) env.circle(ctx, x + i * 12, y + 1, 2.3, i === scan ? env.C.coral : env.C.gold);
    env.circle(ctx, x - 5, y - 13, 3, env.C.mint);
    env.circle(ctx, x + 5, y - 13, 3, env.C.mint);
  }
  function cow(ctx, x, y, r, env) {
    ellipse(ctx, x, y, r * 1.4, r, env.C.ink);
    env.circle(ctx, x - r * .5, y - r * .2, r * .4, env.C.bg);
    env.circle(ctx, x + r * 1.1, y - r * .4, r * .65, env.C.ink);
    ellipse(ctx, x + r * 1.4, y - r * .1, r * .45, r * .3, env.C.pink);
    env.line(ctx, x - r * .7, y + r * .6, x - r * .7, y + r * 1.4, env.C.ink, 2);
    env.line(ctx, x + r * .5, y + r * .6, x + r * .5, y + r * 1.4, env.C.ink, 2);
  }
  scenes.ufo = {
    create(env) {
      const dots = env.makeDots(24);
      dots.slice(0, 3).forEach((p, i) => { p.x = 91 + i * 29; p.y = 169 + i * 3; p.r = 7; });
      return { t: 0, dots, originals: dots.slice(0, 3).map(p => ({ x: p.x, y: p.y })), x: 120, beamPulse: 0 };
    },
    update(s, dt, input, env) {
      s.x = 120 + input.x * 15;
      s.beamPulse = Math.max(0, s.beamPulse - dt);
      s.dots.slice(0, 3).forEach((p, i) => {
        if (s.t < 4.3) {
          const f = ease((s.t - 1.8 - i * .35) / 1.8);
          p.x = lerp(s.originals[i].x, s.x, f); p.y = lerp(s.originals[i].y, 76, f);
        } else if (s.t < 7.2) {
          const f = ease((s.t - 5 - i * .18) / 1.7);
          p.x = lerp(s.x, s.originals[i].x, f); p.y = lerp(76, s.originals[i].y, f);
          if (i === 2) p.shape = 'triangle';
        }
      });
      if (s.t > 7.2) env.updateDots(s.dots, dt, input, { gravity: 50 });
    },
    action(s, which) { if (which === 'primary') s.beamPulse = .5; },
    draw(ctx, s, env) {
      const shipX = s.t < 1.4 ? lerp(-48, s.x, ease(s.t / 1.4)) : s.t > 7 ? s.x + (s.t - 7) * 95 : s.x;
      const shipY = 75 + Math.sin(s.t * 2.2) * 3;
      if (s.t > 1.4 && s.t < 7) {
        ctx.save(); ctx.globalAlpha = .14 + s.beamPulse * .3;
        triangle(ctx, [[shipX - 10, shipY], [shipX + 10, shipY], [shipX + 58, 191], [shipX - 58, 191]], env.C.mint);
        ctx.restore();
        for (let j = 0; j < 5; j++) {
          const y = 91 + ((j * 22 - s.t * 23) % 105 + 105) % 105;
          env.line(ctx, shipX - (y - 69) * .37, y, shipX + (y - 69) * .37, y, '#244f4f', 1);
        }
      }
      s.dots.forEach((p, i) => {
        if (i < 3 && s.t > 4.2 && s.t < 5 + i * .18) return;
        if (env.variant === 'rare' && i === 2 && s.t > 5.4) cow(ctx, p.x, p.y, 7, env);
        else env.dot(ctx, p);
      });
      saucer(ctx, shipX, shipY, env, Math.floor(s.t * 8) % 5 - 2);
      env.text(ctx, s.t < 5 ? 'ROUTINE INSPECTION' : env.variant === 'rare' ? 'THAT IS NOT A DOT.' : 'NOTHING TO SEE HERE.', 120, 36, 8, env.C.mint);
    },
    cue(s) { return s.t < 5 ? 'Tilt the saucer. A pulses its suspiciously official beam.' : 'Three went up. Three came back. Mostly.'; }
  };

  function fish(ctx, x, y, r, color, direction, env, big = false) {
    ctx.save(); ctx.translate(x, y); ctx.scale(direction < 0 ? -1 : 1, 1);
    triangle(ctx, [[-r * .7, 0], [-r * 1.7, -r * .7], [-r * 1.7, r * .7]], color);
    ellipse(ctx, 0, 0, r * 1.2, r * .66, color);
    triangle(ctx, [[-r * .25, -r * .45], [r * .25, -r], [r * .6, -r * .25]], color);
    env.circle(ctx, r * .58, -r * .15, big ? r * .17 : Math.max(1.7, r * .19), env.C.ink);
    env.circle(ctx, r * .63, -r * .15, big ? r * .075 : Math.max(.8, r * .08), env.C.bg);
    if (big) env.line(ctx, r * .9, r * .2, r * .6, r * .3, env.C.bg, 2);
    ctx.restore();
  }
  scenes.fish = {
    create(env) { return { t: 0, dots: env.makeDots(19), gx: 0, gy: 0, food: null }; },
    update(s, dt, input, env) {
      s.gx = input.x; s.gy = input.y;
      if (s.food) { s.food.life -= dt; s.food.y += dt * 8; if (s.food.life <= 0) s.food = null; }
      const bigX = -80 + (s.t - 2.7) * 110;
      s.dots.forEach((p, i) => {
        const targetX = s.food ? s.food.x : 120 + input.x * 55 + Math.cos(s.t * .7 + i) * 54;
        const targetY = s.food ? s.food.y : 120 + input.y * 45 + Math.sin(s.t * .9 + i * 1.8) * 48;
        p.vx += (targetX - p.x) * dt * 1.6; p.vy += (targetY - p.y) * dt * 1.6;
        if (s.t > 2.7 && s.t < 6.3 && Math.hypot(p.x - bigX, p.y - 133) < 72) { p.vx += dt * 145; p.vy += Math.sign(p.y - 133 || 1) * dt * 90; }
        p.vx *= Math.pow(.97, dt * 60); p.vy *= Math.pow(.97, dt * 60);
        p.x += p.vx * dt; p.y += p.vy * dt;
        const dx = p.x - 120, dy = p.y - 120, d = Math.hypot(dx, dy);
        if (d > 100) { p.x = 120 + dx / d * 100; p.y = 120 + dy / d * 100; p.vx *= -.5; p.vy *= -.5; }
      });
    },
    action(s, which) { if (which === 'primary') s.food = { x: 120 + s.gx * 70, y: 75 + s.gy * 30, life: 2.5 }; },
    draw(ctx, s, env) {
      env.text(ctx, s.t > 7.2 ? 'WE WERE NEVER FISH.' : 'EMERGENCY FISH MODE', 120, 35, 8, env.C.blue);
      for (let i = 0; i < 7; i++) {
        const y = 222 - ((s.t * 15 + i * 31) % 205);
        env.circle(ctx, 30 + i * 29 + Math.sin(s.t + i) * 5, y, 2 + i % 3, null, '#203b4c');
      }
      s.dots.forEach(p => {
        if (s.t < .8 || s.t > 7.2) env.dot(ctx, p);
        else fish(ctx, p.x, p.y, Math.max(4, p.r), p.color, p.vx, env);
      });
      if (s.t > 2.7 && s.t < 6.3) fish(ctx, -80 + (s.t - 2.7) * 110, 133 + Math.sin(s.t * 3) * 4, 32, env.variant === 'rare' ? env.C.gold : env.C.coral, 1, env, true);
      if (s.food) { env.circle(ctx, s.food.x, s.food.y, 2.5, env.C.gold); env.circle(ctx, s.food.x - 5, s.food.y - 5, 1.5, env.C.gold); }
    },
    cue() { return 'Tilt to guide the school. A drops a little fish food.'; }
  };

  scenes.dvd = {
    create() { return { t: 0, x: 115, y: 110, vx: 51, vy: 38, hits: 0, spark: 0, sx: 0, sy: 0 }; },
    update(s, dt, input) {
      s.spark = Math.max(0, s.spark - dt * 3);
      if (s.t > 5.2) return;
      s.vx += input.x * dt * 15; s.vy += input.y * dt * 15;
      s.vx = clamp(s.vx, -95, 95); s.vy = clamp(s.vy, -95, 95);
      s.x += s.vx * dt; s.y += s.vy * dt;
      const dx = s.x - 120, dy = s.y - 120, d = Math.hypot(dx, dy);
      if (d > 84) {
        const nx = dx / d, ny = dy / d, dot = s.vx * nx + s.vy * ny;
        s.x = 120 + nx * 84; s.y = 120 + ny * 84;
        if (dot > 0) { s.vx -= 2 * dot * nx; s.vy -= 2 * dot * ny; ++s.hits; s.spark = 1; s.sx = 120 + nx * 114; s.sy = 120 + ny * 114; }
      }
    },
    action(s, which) { if (which === 'primary') { s.vx *= 1.25; s.vy *= 1.25; } },
    draw(ctx, s, env) {
      const colors = [env.C.mint, env.C.coral, env.C.gold, env.C.purple];
      const color = colors[s.hits % colors.length];
      if (s.spark) { ctx.save(); ctx.globalAlpha = s.spark; env.star(ctx, s.sx, s.sy, 8, color); ctx.restore(); }
      ctx.save(); ctx.translate(s.x, s.y);
      if (s.t > 5.8) ctx.rotate(Math.sin((s.t - 5.8) * 2) * .12);
      box(ctx, -26, -15, 52, 29, 7, color);
      env.text(ctx, 'DVD', 0, 4, 17, env.C.bg);
      ellipse(ctx, 0, 20, 19, 3, color);
      ctx.restore();
      if (s.t < 5.2) env.text(ctx, 'WAITING FOR A CORNER...', 120, 37, 8, env.C.muted);
      else if (env.variant === 'rare') {
        env.line(ctx, 163, 73, 163, 53, env.C.gold, 4); env.line(ctx, 163, 53, 187, 53, env.C.gold, 4);
        env.text(ctx, 'DIY CORNER.', 120, 180, 11, env.C.gold);
        env.text(ctx, 'we can work with this', 120, 194, 7, env.C.muted);
      } else {
        env.text(ctx, 'WAIT.', 120, 58, 14, env.C.ink);
        env.text(ctx, 'NO CORNERS?', 120, 182, 14, env.C.gold);
        env.text(ctx, '...oh.', 120, 199, 10, env.C.muted);
      }
    },
    cue(s) { return s.t < 5.2 ? 'Tilt changes its bounce. A makes it more optimistic.' : 'A difficult discovery for a DVD logo.'; }
  };

  scenes.flush = {
    create(env) {
      const dots = env.makeDots(26);
      dots.forEach(p => { const a = env.rand() * TAU, r = 20 + env.rand() * 46; p.angle = a; p.radius = r; p.x = 120 + Math.cos(a) * r; p.y = 130 + Math.sin(a) * r * .8; p.r = 3 + env.rand() * 3; });
      return { t: 0, dots, flushAt: 1.4, tilt: 0 };
    },
    update(s, dt, input) {
      s.tilt += (input.x - s.tilt) * Math.min(1, dt * 8);
      const progress = clamp((s.t - s.flushAt) / 3.1, 0, 1);
      s.dots.forEach((p, i) => {
        if (progress < 1) {
          const a = p.angle + progress * progress * 19, r = p.radius * (1 - ease(progress));
          p.x = 120 + Math.cos(a) * r + s.tilt * 7; p.y = 130 + Math.sin(a) * r * .8;
        } else {
          const fill = ease((s.t - s.flushAt - 3.4 - i * .035) / 1.4);
          p.x = lerp(120 + s.tilt * 30, 120 + Math.cos(p.angle) * p.radius, fill);
          p.y = lerp(57, 130 + Math.sin(p.angle) * p.radius * .8, fill);
        }
      });
    },
    action(s, which) { if (which === 'primary') s.flushAt = Math.min(s.flushAt, s.t); },
    draw(ctx, s, env) {
      const progress = clamp((s.t - s.flushAt) / 3.1, 0, 1), refill = s.t > s.flushAt + 3.3;
      box(ctx, 74, 39, 92, 36, 10, '#d8e5e8');
      box(ctx, 153, 49, 23, 8, 3, env.C.gold);
      ellipse(ctx, 120, 133, 89, 75, '#d8e5e8');
      ellipse(ctx, 120, 133, 76, 62, '#244552');
      ellipse(ctx, 120, 133, 65, 52, '#132c3c');
      for (let i = 0; i < 4; i++) {
        ctx.beginPath(); ctx.strokeStyle = '#346879'; ctx.lineWidth = 1.5;
        const r = 12 + i * 13;
        ctx.ellipse(120, 133, r, r * .8, s.t * (1 + progress * 2), .1, Math.PI * 1.6); ctx.stroke();
      }
      if (progress < .97 || refill) env.drawDots(ctx, s.dots);
      env.circle(ctx, 120, 133, 7 + Math.sin(progress * Math.PI) * 8, env.C.bg);
      if (env.variant === 'rare' && s.t > s.flushAt + 5) fish(ctx, 120, 122, 17, env.C.gold, 1, env);
      env.text(ctx, progress === 0 ? 'A FRESH START?' : refill ? env.variant === 'rare' ? 'BONUS GOLDFISH.' : 'GOOD AS NEW.' : 'PLEASE STAND BY.', 120, 219, 8, env.C.mint);
    },
    cue(s) { return s.t < s.flushAt ? 'A pulls the handle early. Tilt stirs the bowl.' : 'A completely unnecessary plumbing feature.'; }
  };

  scenes.eyeball = {
    create() { return { t: 0, gx: 0, gy: 0, blink: 0, dizzy: 0, lastX: 0, lastY: 0, boops: 0 }; },
    update(s, dt, input) {
      const change = Math.hypot(input.x - s.lastX, input.y - s.lastY);
      s.dizzy = clamp(s.dizzy + change * .9 - dt * .3, 0, 4);
      s.lastX = input.x; s.lastY = input.y;
      s.gx += (input.x - s.gx) * Math.min(1, dt * 9); s.gy += (input.y - s.gy) * Math.min(1, dt * 9);
      s.blink = Math.max(0, s.blink - dt * 3.3);
    },
    action(s, which) { if (which === 'primary') { s.blink = 1; ++s.boops; } },
    draw(ctx, s, env) {
      const opening = ease((s.t - .35) / 1.2), closing = 1 - ease((s.t - 7.4) / 1.2);
      const natural = Math.max(0, 1 - Math.abs((s.t % 4.3) - 3.6) / .13);
      const height = Math.max(.03, opening * closing * (1 - Math.max(s.blink, natural) * .98));
      const eyePath = () => {
        ctx.beginPath(); ctx.moveTo(23, 119);
        ctx.bezierCurveTo(61, 119 - 70 * height, 175, 119 - 70 * height, 217, 119);
        ctx.bezierCurveTo(175, 119 + 61 * height, 63, 119 + 61 * height, 23, 119);
        ctx.closePath();
      };
      eyePath(); ctx.fillStyle = env.C.ink; ctx.fill();
      ctx.save(); eyePath(); ctx.clip();
      const x = 120 + s.gx * 32, y = 119 + s.gy * 20;
      env.circle(ctx, x, y, 34, env.variant === 'rare' ? env.C.purple : env.C.blue);
      for (let i = 0; i < 20; i++) {
        const a = i / 20 * TAU;
        env.line(ctx, x + Math.cos(a) * 23, y + Math.sin(a) * 23,
          x + Math.cos(a) * 31, y + Math.sin(a) * 31, '#3c7388', 1);
      }
      env.circle(ctx, x, y, 17, env.C.bg);
      if (s.dizzy > 1.5) {
        ctx.beginPath(); ctx.strokeStyle = env.C.gold; ctx.lineWidth = 2;
        for (let i = 0; i < 75; i++) {
          const a = i * .17 + s.t * 3, r = i * .19;
          const px = x + Math.cos(a) * r, py = y + Math.sin(a) * r;
          if (!i) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.stroke();
      } else { env.circle(ctx, x - 8, y - 10, 6, '#ffffff'); env.circle(ctx, x + 7, y + 7, 2, '#ffffff'); }
      ctx.restore();
      eyePath(); ctx.strokeStyle = env.C.muted; ctx.lineWidth = 2; ctx.stroke();
      for (let i = 0; i < 5; i++) {
        const x = 65 + i * 28, y = 119 - Math.sin((i + 1) / 6 * Math.PI) * 51 * height;
        env.line(ctx, x, y, x + (i - 2) * 2, y - 9, env.C.muted, 2);
      }
      if (s.boops) { ellipse(ctx, 56, 166, 15, 5, '#593d51'); ellipse(ctx, 184, 166, 15, 5, '#593d51'); }
      env.text(ctx, s.t > 7.4 ? 'ENOUGH INTERNET.' : s.dizzy > 1.5 ? 'PLEASE STOP SPINNING.' : s.boops ? 'BOOP RECEIVED.' : 'OH, HELLO.', 120, 50, 9, env.C.mint);
      if (s.t > 7.8) env.text(ctx, 'z z z', 120, 185, 14, env.C.muted);
    },
    cue() { return 'Tilt to look around. A boops the eye. Quick direction changes make it dizzy.'; }
  };
}());
