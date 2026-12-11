/* Eight browser-only toy/game sketches. No device connection or firmware imports. */
(function () {
  'use strict';
  const scenes = globalThis.SurpriseScenes = globalThis.SurpriseScenes || {};
  const TAU = Math.PI * 2;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const angleDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));

  function box(ctx, x, y, w, h, r, color, stroke) {
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
    if (color) { ctx.fillStyle = color; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.4; ctx.stroke(); }
  }
  function arc(ctx, x, y, radius, from, to, color, width) {
    ctx.beginPath(); ctx.arc(x, y, radius, from, to);
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineCap = 'round'; ctx.stroke();
  }
  function result(ctx, s, e, headline, detail) {
    ctx.save();
    box(ctx, 39, 85, 162, 73, 13, '#0a1728', s.win ? e.C.mint : e.C.coral);
    e.text(ctx, headline, 120, 109, 12, s.win ? e.C.mint : e.C.coral);
    e.text(ctx, detail, 120, 130, 9, e.C.ink);
    e.text(ctx, 'PRIMARY TO RETRY', 120, 147, 7.5, e.C.muted);
    ctx.restore();
  }
  function timebar(ctx, elapsed, limit, e, y = 209) {
    const remaining = clamp(1 - elapsed / limit, 0, 1);
    box(ctx, 74, y, 92, 3, 1.5, '#223849');
    if (remaining > .01) box(ctx, 74, y, 92 * remaining, 3, 1.5,
      remaining < .2 ? e.C.coral : e.C.mint);
  }
  function ballStep(ball, dt, input, acceleration, drag, limit) {
    ball.vx += input.x * acceleration * dt;
    ball.vy += input.y * acceleration * dt;
    const damping = Math.pow(drag, dt * 60);
    ball.vx *= damping; ball.vy *= damping;
    const speed = Math.hypot(ball.vx, ball.vy);
    if (speed > limit) { ball.vx *= limit / speed; ball.vy *= limit / speed; }
    ball.x += ball.vx * dt; ball.y += ball.vy * dt;
  }
  function rimBounce(ball, radius = 104) {
    const dx = ball.x - 120, dy = ball.y - 120, length = Math.hypot(dx, dy);
    if (length <= radius || !length) return false;
    const nx = dx / length, ny = dy / length;
    ball.x = 120 + nx * radius; ball.y = 120 + ny * radius;
    const velocity = ball.vx * nx + ball.vy * ny;
    if (velocity > 0) { ball.vx -= 1.5 * velocity * nx; ball.vy -= 1.5 * velocity * ny; }
    return true;
  }
  function wallBounce(ball, wall, radius = 5) {
    const px = clamp(ball.x, wall.x, wall.x + wall.w);
    const py = clamp(ball.y, wall.y, wall.y + wall.h);
    let dx = ball.x - px, dy = ball.y - py, length = Math.hypot(dx, dy);
    if (length >= radius) return false;
    if (length < .0001) {
      const distances = [ball.x - wall.x, wall.x + wall.w - ball.x,
        ball.y - wall.y, wall.y + wall.h - ball.y];
      const nearest = distances.indexOf(Math.min.apply(null, distances));
      dx = nearest === 0 ? -1 : nearest === 1 ? 1 : 0;
      dy = nearest === 2 ? -1 : nearest === 3 ? 1 : 0;
      if (nearest === 0) ball.x = wall.x - radius;
      else if (nearest === 1) ball.x = wall.x + wall.w + radius;
      else if (nearest === 2) ball.y = wall.y - radius;
      else ball.y = wall.y + wall.h + radius;
      length = 1;
    } else {
      ball.x += dx / length * (radius - length);
      ball.y += dy / length * (radius - length);
    }
    const nx = dx / length, ny = dy / length;
    const velocity = ball.vx * nx + ball.vy * ny;
    if (velocity < 0) { ball.vx -= 1.65 * velocity * nx; ball.vy -= 1.65 * velocity * ny; }
    return true;
  }

  function mazeState(invisible) {
    return { t: 0, elapsed: 0, invisible, ball: {x: 65, y: 174, vx: 0, vy: 0},
      gates: [{x: 65, y: 112}, {x: 176, y: 116}, {x: 120, y: 63}], gate: 0,
      walls: [{x: 99, y: 132, w: 8, h: 68}, {x: 80, y: 87, w: 91, h: 8}],
      flash: 0, brake: 0, bumps: 0, win: false, lost: false };
  }
  function mazeDefinition(invisible) {
    return {
      create() { return mazeState(invisible); },
      update(s, dt, input) {
        if (s.win || s.lost) return;
        s.elapsed += dt; s.flash = Math.max(0, s.flash - dt); s.brake = Math.max(0, s.brake - dt);
        ballStep(s.ball, dt, input, 160, s.brake || input.primary ? .82 : .986, 67);
        if (rimBounce(s.ball)) s.flash = .32;
        s.walls.forEach(wall => { if (wallBounce(s.ball, wall)) { s.flash = .45; ++s.bumps; } });
        const gate = s.gates[s.gate];
        if (gate && Math.hypot(s.ball.x - gate.x, s.ball.y - gate.y) < 12) {
          ++s.gate; s.flash = .35;
          if (s.gate === s.gates.length) s.win = true;
        }
        if (s.elapsed > 22 && !s.win) s.lost = true;
      },
      draw(ctx, s, e) {
        ctx.save();
        arc(ctx, 120, 120, 109, 0, TAU, '#263c4b', 2);
        e.text(ctx, invisible ? 'REMEMBER THE WALLS' : 'THREE LITTLE GATES', 120, 39, 8.5, e.C.muted);
        const visible = !invisible || s.elapsed < 1.4 || s.flash > 0;
        if (visible) {
          ctx.globalAlpha = invisible && s.elapsed > 1.4 ? Math.min(1, s.flash * 3) : 1;
          s.walls.forEach(w => box(ctx, w.x, w.y, w.w, w.h, 3, e.C.blue));
          ctx.globalAlpha = 1;
        }
        s.gates.forEach((gate, i) => {
          const color = i < s.gate ? e.C.mint : i === s.gate ? e.C.gold : '#385166';
          arc(ctx, gate.x, gate.y, 11, 0, TAU, color, i === s.gate ? 2.5 : 1);
          e.text(ctx, i < s.gate ? '✓' : String(i + 1), gate.x, gate.y + 3, 9, color);
          if (i === s.gate) arc(ctx, gate.x, gate.y, 15 + Math.sin(s.t * 4), 0, TAU, color + '55', 1);
        });
        e.circle(ctx, s.ball.x + 2, s.ball.y + 3, 6, '#00000055');
        e.circle(ctx, s.ball.x, s.ball.y, 5.5, e.C.ink);
        e.circle(ctx, s.ball.x - 1.5, s.ball.y - 1.5, 1.5, '#ffffff');
        e.text(ctx, s.gate + ' / 3', 120, 198, 9, e.C.mint);
        timebar(ctx, s.elapsed, 22, e);
        if (s.win || s.lost) result(ctx, s, e, s.win ? 'NICELY NAVIGATED' : 'LOST IN A CIRCLE',
          s.win ? 'A tiny expedition, complete.' : 'The walls remember you.');
        ctx.restore();
      },
      action(s, which) {
        if (s.win || s.lost || which === 'secondary') Object.assign(s, mazeState(invisible));
        else { s.brake = .8; if (invisible) s.flash = .8; }
      },
      cue(s) {
        if (s.win) return 'All three gates! Primary to try again.';
        if (s.lost) return 'Time ran out. Primary to retry.';
        return invisible ? 'Memorize the walls, then tilt through gates 1–3. Primary peeks.' : 'Tilt through gates 1–3. Hold Primary to brake.';
      }
    };
  }
  scenes.maze = mazeDefinition(false);
  scenes['invisible-maze'] = mazeDefinition(true);

  function coffeeState() {
    return {t: 0, elapsed: 0, stable: 0, spill: 0, x: 0, y: 0, vx: 0, vy: 0, win: false, lost: false};
  }
  scenes.coffee = {
    create: coffeeState,
    update(s, dt, input) {
      if (s.win || s.lost) return;
      s.elapsed += dt;
      s.vx += (input.x * 44 - s.x) * dt * 13;
      s.vy += (input.y * 44 - s.y) * dt * 13;
      s.vx *= Math.pow(.9, dt * 60); s.vy *= Math.pow(.9, dt * 60);
      s.x += s.vx * dt; s.y += s.vy * dt;
      const tilt = Math.hypot(input.x, input.y);
      s.stable = tilt < .23 ? s.stable + dt : Math.max(0, s.stable - dt * .6);
      if (tilt > .45) s.spill += (tilt - .45) * dt * .47;
      s.spill = Math.min(1, s.spill);
      if (s.stable >= 5) s.win = true;
      else if (s.spill >= 1 || s.elapsed > 11) s.lost = true;
    },
    draw(ctx, s, e) {
      ctx.save();
      e.circle(ctx, 207, 120, 24, null, e.C.ink);
      e.circle(ctx, 207, 120, 14, e.C.bg);
      e.circle(ctx, 120, 120, 86, '#b9dbe2');
      e.circle(ctx, 120, 120, 78, '#452c24');
      ctx.save(); ctx.beginPath(); ctx.arc(120, 120, 76, 0, TAU); ctx.clip();
      e.circle(ctx, 120 + s.x * .7, 120 + s.y * .7, 69 - s.spill * 12, '#aa7350');
      e.circle(ctx, 110 + s.x, 110 + s.y, 47 - s.spill * 9, '#bd8b61');
      for (let i = 0; i < 5; i++) arc(ctx, 120 + s.x, 120 + s.y, 17 + i * 10 + Math.sin(s.t * 2 + i) * 2,
        -.6 + i, 1.1 + i, '#d6ac7c55', 1.3);
      e.circle(ctx, 120 + s.x, 120 + s.y, 4.5, e.C.gold);
      arc(ctx, 120, 120, 14, 0, TAU, '#f6d6a080', 1);
      ctx.restore();
      arc(ctx, 120, 120, 91, -Math.PI / 2, -Math.PI / 2 + TAU * clamp(s.stable / 5, 0, 1), e.C.mint, 4);
      e.text(ctx, 'COFFEE EMERGENCY', 120, 25, 8.5, e.C.ink);
      e.text(ctx, 'STEADY ' + s.stable.toFixed(1) + ' / 5s', 120, 216, 8.5, e.C.mint);
      if (s.spill > .05) {
        const direction = Math.atan2(s.y || .01, s.x || .01);
        for (let i = 0; i < 6; i++) e.circle(ctx, 120 + Math.cos(direction + i * .09) * (87 + i * 3),
          120 + Math.sin(direction + i * .09) * (87 + i * 3), 1.5 + s.spill * 3, '#ae805a');
      }
      if (s.win) {
        box(ctx, 102, 95, 36, 32, 9, '#fff3d2');
        e.circle(ctx, 113, 108, 2, '#402c2d'); e.circle(ctx, 127, 108, 2, '#402c2d');
        arc(ctx, 120, 112, 5, 0, Math.PI, '#402c2d', 1.5);
        e.text(ctx, e.variant === 'rare' ? 'CERTIFIED SOUP HOLDER' : 'ONE MARSHMALLOW EARNED', 120, 162, 8, e.C.ink);
      } else if (s.lost) result(ctx, s, e, 'COFFEE EVERYWHERE', 'The mug forgives you.');
      ctx.restore();
    },
    action(s) { Object.assign(s, coffeeState()); },
    cue(s) { return s.win ? 'A marshmallow for your steady hands. Primary refills.' : s.lost ? 'Spilled it! Primary refills the cup.' : 'Keep tilt centered for five seconds. Tilting too far spills the coffee.'; }
  };

  function golfState() {
    return {t: 0, elapsed: 0, ball: {x: 63, y: 168, vx: 0, vy: 0}, hole: {x: 173, y: 77},
      wall: {x: 104, y: 105, w: 13, h: 66}, brake: 0, win: false, lost: false};
  }
  scenes.golf = {
    create: golfState,
    update(s, dt, input, e) {
      if (s.win || s.lost) return;
      s.elapsed += dt; s.brake = Math.max(0, s.brake - dt);
      if (e.variant === 'rare' && s.elapsed > 3) {
        s.hole.x = 160 + Math.sin((s.elapsed - 3) * .8) * 23;
        s.hole.y = 78 + Math.cos((s.elapsed - 3) * .7) * 9;
      }
      ballStep(s.ball, dt, input, 132, s.brake || input.primary ? .8 : .987, 68);
      rimBounce(s.ball, 102); wallBounce(s.ball, s.wall, 5);
      if (Math.hypot(s.ball.x - s.hole.x, s.ball.y - s.hole.y) < 10 && Math.hypot(s.ball.vx, s.ball.vy) < 40) s.win = true;
      if (s.elapsed > 22 && !s.win) s.lost = true;
    },
    draw(ctx, s, e) {
      ctx.save();
      e.circle(ctx, 120, 120, 105, '#103b35', '#2e6f5b');
      for (let i = 0; i < 5; i++) arc(ctx, 120, 140, 28 + i * 20, -.65, 3.8, '#4a806333', 1);
      e.text(ctx, 'ONE-PUTT PLANET', 120, 37, 9, e.C.mint);
      box(ctx, s.wall.x - 3, s.wall.y - 3, s.wall.w + 6, s.wall.h + 6, 5, '#071c1d');
      box(ctx, s.wall.x, s.wall.y, s.wall.w, s.wall.h, 4, '#c6a57c');
      e.circle(ctx, s.hole.x, s.hole.y, 10, '#051215', e.C.mint);
      e.line(ctx, s.hole.x + 3, s.hole.y - 3, s.hole.x + 3, s.hole.y - 27, e.C.ink, 1.5);
      ctx.beginPath(); ctx.moveTo(s.hole.x + 3, s.hole.y - 27); ctx.lineTo(s.hole.x + 18, s.hole.y - 21);
      ctx.lineTo(s.hole.x + 3, s.hole.y - 15); ctx.closePath(); ctx.fillStyle = e.C.coral; ctx.fill();
      if (e.variant === 'rare' && s.elapsed > 3 && !s.win) {
        const step = Math.sin(s.t * 9) * 5;
        e.line(ctx, s.hole.x - 4, s.hole.y + 6, s.hole.x - 7 + step, s.hole.y + 16, e.C.ink, 2);
        e.line(ctx, s.hole.x + 4, s.hole.y + 6, s.hole.x + 7 - step, s.hole.y + 16, e.C.ink, 2);
      }
      if (!s.win) { e.circle(ctx, s.ball.x + 1, s.ball.y + 2, 5, '#00000077'); e.circle(ctx, s.ball.x, s.ball.y, 4.8, '#f8f3dc'); }
      timebar(ctx, s.elapsed, 22, e, 200);
      if (s.win || s.lost) result(ctx, s, e, s.win ? 'A COSMIC BIRDIE' : 'THE HOLE GOT BORED',
        s.win ? 'A very small round of golf.' : 'Give it another little nudge.');
      ctx.restore();
    },
    action(s, which) { if (s.win || s.lost || which === 'secondary') Object.assign(s, golfState()); else s.brake = .8; },
    cue(s) { return s.win ? 'In the hole! Primary to play again.' : s.lost ? 'Primary to retry.' : 'Tilt around the sand bar and settle into the hole. Hold Primary to brake.'; }
  };

  function breakoutState() {
    return {t: 0, elapsed: 0, ball: {x: 120, y: 120, vx: 43, vy: 67}, paddle: Math.PI / 2,
      bricks: Array(12).fill(true), lives: 3, serve: 0, cooldown: 0, widen: 0, win: false, lost: false};
  }
  scenes.breakout = {
    create: breakoutState,
    update(s, dt, input) {
      if (s.win || s.lost) return;
      s.elapsed += dt; s.cooldown = Math.max(0, s.cooldown - dt); s.widen = Math.max(0, s.widen - dt);
      if (Math.hypot(input.x, input.y) > .12) s.paddle += angleDiff(Math.atan2(input.y, input.x), s.paddle) * Math.min(1, dt * 12);
      if (s.serve > 0) { s.serve -= dt; return; }
      const b = s.ball;
      b.x += b.vx * dt; b.y += b.vy * dt;
      let dx = b.x - 120, dy = b.y - 120, radius = Math.hypot(dx, dy), angle = Math.atan2(dy, dx);
      const index = Math.floor(((angle + TAU) % TAU) / (TAU / 12));
      if (radius > 58 && radius < 75 && s.bricks[index] && s.cooldown <= 0) {
        s.bricks[index] = false; s.cooldown = .12;
        const nx = dx / radius, ny = dy / radius, dot = b.vx * nx + b.vy * ny;
        b.vx -= 2 * dot * nx; b.vy -= 2 * dot * ny;
        const speed = Math.hypot(b.vx, b.vy), scale = Math.min(125, speed * 1.04) / speed;
        b.vx *= scale; b.vy *= scale;
        s.win = s.bricks.every(value => !value);
      }
      if (radius >= 97) {
        if (Math.abs(angleDiff(angle, s.paddle)) < (s.widen > 0 ? .9 : .55)) {
          const nx = dx / radius, ny = dy / radius, dot = b.vx * nx + b.vy * ny;
          b.x = 120 + nx * 96; b.y = 120 + ny * 96;
          if (dot > 0) {
            // The paddle adds "english" so a center-launched ball can reach
            // every brick instead of retracing one diameter forever.
            const span = s.widen > 0 ? .9 : .55;
            const offset = clamp(angleDiff(angle, s.paddle) / span, -1, 1);
            const heading = angle + Math.PI + offset * .8;
            const speed = Math.hypot(b.vx, b.vy);
            b.vx = Math.cos(heading) * speed; b.vy = Math.sin(heading) * speed;
          }
        } else if (radius > 111) {
          --s.lives;
          if (s.lives <= 0) s.lost = true;
          else { Object.assign(b, {x: 120, y: 120, vx: Math.cos(s.paddle) * 80, vy: Math.sin(s.paddle) * 80}); s.serve = .8; }
        }
      }
      if (s.elapsed > 22 && !s.win) s.lost = true;
    },
    draw(ctx, s, e) {
      ctx.save();
      arc(ctx, 120, 120, 106, 0, TAU, '#2a3b50', 1);
      const colors = [e.C.mint, e.C.blue, e.C.purple, e.C.coral];
      s.bricks.forEach((alive, i) => { if (alive) arc(ctx, 120, 120, 66, i * TAU / 12 + .065, (i + 1) * TAU / 12 - .065, colors[Math.floor(i / 3)], 9); });
      const span = s.widen > 0 ? .9 : .55;
      arc(ctx, 120, 120, 101, s.paddle - span, s.paddle + span, e.C.gold, 7);
      e.circle(ctx, s.ball.x, s.ball.y, 4.2, e.C.ink);
      e.text(ctx, 'ORBIT', 120, 109, 9, e.C.muted);
      e.text(ctx, String(12 - s.bricks.filter(Boolean).length) + ' / 12', 120, 127, 15, e.C.ink);
      for (let i = 0; i < 3; i++) e.circle(ctx, 110 + i * 10, 143, 2.5, i < s.lives ? e.C.coral : '#29394c');
      if (s.serve > 0) e.text(ctx, 'READY…', 120, 161, 8, e.C.gold);
      if (s.win || s.lost) result(ctx, s, e, s.win ? 'ORBIT CLEARED' : 'OUT OF ORBIT',
        s.win ? 'The bricks are now space dust.' : (12 - s.bricks.filter(Boolean).length) + ' bricks, beautifully scattered.');
      ctx.restore();
    },
    action(s, which) { if (s.win || s.lost) Object.assign(s, breakoutState()); else if (which === 'primary') s.widen = 1.2; else s.serve = 0; },
    cue(s) { return s.win || s.lost ? 'Primary starts another orbit.' : 'Tilt toward the ball to move the rim paddle. Primary briefly widens it.'; }
  };

  function clawState(e) {
    const dots = [];
    for (let i = 0; i < 13; i++) {
      const x = 49 + (i % 5) * 35 + (i >= 10 ? 14 : 0);
      dots.push({x, y: 147 + Math.floor(i / 5) * 21, r: 7, color: [e.C.blue, e.C.coral, e.C.purple][i % 3], shape: i === 7 ? 'triangle' : 'circle'});
    }
    return {t: 0, elapsed: 0, x: 120, y: 48, phase: 'aim', caught: -1, dots,
      message: 'FIND THE TRIANGLE', messageTime: 0, win: false, lost: false, wonAt: 0, drops: 0};
  }
  scenes.claw = {
    create: clawState,
    update(s, dt, input) {
      if (s.win || s.lost) return;
      s.elapsed += dt; s.messageTime = Math.max(0, s.messageTime - dt);
      if (s.phase === 'aim') {
        s.x += input.x * 87 * dt; s.x = clamp(s.x, 44, 196);
      } else if (s.phase === 'drop') {
        s.y += 85 * dt;
        for (let i = 0; i < s.dots.length; i++) {
          const p = s.dots[i];
          if (Math.abs(p.x - s.x) < 12 && Math.abs(p.y - s.y - 8) < 11) {
            s.caught = i; s.phase = 'rise'; break;
          }
        }
        if (s.y > 195) { s.y = 195; s.phase = 'rise'; }
      } else if (s.phase === 'rise') {
        s.y -= 96 * dt;
        if (s.caught >= 0) { s.dots[s.caught].x = s.x; s.dots[s.caught].y = s.y + 11; }
        if (s.y <= 48) {
          s.y = 48;
          if (s.caught === 7) { s.win = true; s.wonAt = s.t; }
          else {
            s.message = s.caught < 0 ? 'A FISTFUL OF NOTHING.' : 'NICE DOT. WRONG DOT.';
            s.messageTime = 1.8;
            if (s.caught >= 0) { s.dots[s.caught].x = s.x; s.dots[s.caught].y = 181; }
            s.caught = -1; s.phase = 'aim';
          }
        }
      }
      if (s.elapsed > 22 && !s.win) s.lost = true;
    },
    draw(ctx, s, e) {
      ctx.save();
      e.text(ctx, s.messageTime > 0 ? s.message : 'FIND THE TRIANGLE', 120, 28, 8, e.C.gold);
      e.line(ctx, 38, 40, 202, 40, '#486070', 3);
      for (let x = 45; x <= 195; x += 15) e.line(ctx, x, 37, x, 43, e.C.muted, 1);
      box(ctx, s.x - 10, 35, 20, 10, 3, e.C.gold);
      e.line(ctx, s.x, 44, s.x, s.y, e.C.ink, 1.6);
      e.circle(ctx, s.x, s.y, 3, e.C.gold);
      const closed = s.caught >= 0;
      const reach = closed ? 8 : 14;
      e.line(ctx, s.x, s.y, s.x - reach, s.y + 10, e.C.ink, 2.3);
      e.line(ctx, s.x, s.y, s.x + reach, s.y + 10, e.C.ink, 2.3);
      e.line(ctx, s.x - reach, s.y + 10, s.x - (closed ? 3 : 10), s.y + 17, e.C.ink, 2.3);
      e.line(ctx, s.x + reach, s.y + 10, s.x + (closed ? 3 : 10), s.y + 17, e.C.ink, 2.3);
      s.dots.forEach((p, i) => {
        if (i === 7) { e.star(ctx, p.x, p.y, 11, '#ffc77633', s.t); }
        e.dot(ctx, p);
      });
      arc(ctx, 120, 120, 105, .64, 2.5, '#486070', 3);
      timebar(ctx, s.elapsed, 22, e);
      if (s.win) {
        if (e.variant === 'rare') {
          e.line(ctx, s.x - 5, s.y + 11, s.x - 15, s.y - 3, e.C.coral, 2);
          e.line(ctx, s.x + 5, s.y + 11, s.x + 15, s.y - 3, e.C.coral, 2);
        }
        box(ctx, 46, 91, 148, 59, 10, '#0a1728', e.C.mint);
        e.text(ctx, e.variant === 'rare' ? 'WHO CAUGHT WHO?' : 'ODD ONE CAPTURED', 120, 113, 10, e.C.mint);
        e.text(ctx, 'PRIMARY FOR ANOTHER GO', 120, 135, 7.5, e.C.ink);
      } else if (s.lost) result(ctx, s, e, 'THE CLAW IS TIRED', 'The triangle remains free.');
      ctx.restore();
    },
    action(s, which, e) {
      if (s.win || s.lost) Object.assign(s, clawState(e));
      else if (which === 'primary' && s.phase === 'aim') { s.phase = 'drop'; ++s.drops; }
      else if (which === 'secondary' && s.phase === 'drop') s.phase = 'rise';
    },
    cue(s) { return s.win || s.lost ? 'Primary to reset the machine.' : 'Tilt left/right to aim. Primary drops the claw; catch the triangle.'; }
  };

  const answers = [['PROBABLY.'], ['ASK THE', 'TRIANGLE.'], ['A SMALL', 'YES.'], ['AFTER A', 'SNACK.'], ['TRY ME', 'UPSIDE DOWN.'], ['THE DOTS', 'SAY NO.'], ['WHY', 'NOT?']];
  function oracleState(e) {
    return {t: 0, elapsed: 0, mode: e.variant === 'rare' ? 'oracle' : 'dice', value: 1 + Math.floor(e.rand() * 6),
      answer: Math.floor(e.rand() * answers.length), rolling: .9, cooldown: 1.2, lastX: 0, lastY: 0, shake: 0};
  }
  function oracleRoll(s, e) {
    if (s.rolling > .1) return;
    s.value = 1 + Math.floor(e.rand() * 6); s.answer = Math.floor(e.rand() * answers.length);
    s.rolling = 1; s.cooldown = 1.4;
  }
  scenes.oracle = {
    create: oracleState,
    update(s, dt, input, e) {
      s.elapsed += dt; s.rolling = Math.max(0, s.rolling - dt); s.cooldown = Math.max(0, s.cooldown - dt);
      s.shake = Math.hypot(input.x - s.lastX, input.y - s.lastY);
      if (s.shake > .35 && s.cooldown <= 0) oracleRoll(s, e);
      s.lastX = input.x; s.lastY = input.y;
    },
    draw(ctx, s, e) {
      ctx.save();
      const wobble = s.rolling > 0 ? Math.sin(s.t * 28) * s.rolling * .2 : 0;
      ctx.translate(120, 120); ctx.rotate(wobble);
      if (s.mode === 'dice') {
        box(ctx, -57, -52, 114, 114, 19, '#597d88');
        box(ctx, -57, -60, 114, 114, 19, '#e2f1e9');
        const value = s.rolling > 0 ? 1 + Math.floor(s.t * 17) % 6 : s.value;
        const positions = [];
        if (value % 2) positions.push([0, -3]);
        if (value > 1) positions.push([-27, -30], [27, 24]);
        if (value > 3) positions.push([27, -30], [-27, 24]);
        if (value === 6) positions.push([-27, -3], [27, -3]);
        positions.forEach(p => e.circle(ctx, p[0], p[1], 8, '#173c45'));
      } else {
        e.circle(ctx, 0, 0, 89, '#08101b', '#365171');
        e.circle(ctx, -27, -40, 24, '#ffffff08');
        ctx.beginPath(); ctx.moveTo(0, -59); ctx.lineTo(61, 44); ctx.lineTo(-61, 44); ctx.closePath();
        ctx.fillStyle = '#263c6c'; ctx.fill(); ctx.strokeStyle = e.C.blue; ctx.lineWidth = 1.5; ctx.stroke();
        const answer = s.rolling > 0 ? ['CONSULTING', 'THE DOTS…'] : answers[s.answer];
        answer.forEach((text, index) => e.text(ctx, text, 0, 1 + index * 15 - (answer.length - 1) * 5, 9.5, e.C.ink));
      }
      ctx.restore();
      e.text(ctx, s.mode === 'dice' ? 'A LITTLE RANDOMNESS' : 'POCKET ORACLE', 120, 25, 8.5, e.C.gold);
      e.text(ctx, s.rolling > 0 ? 'THINKING…' : 'PRIMARY TO ROLL', 120, 215, 8, e.C.muted);
    },
    action(s, which, e) {
      if (which === 'secondary') { s.mode = s.mode === 'dice' ? 'oracle' : 'dice'; s.rolling = 0; }
      oracleRoll(s, e);
    },
    cue(s) { return 'Primary rolls. Secondary switches dice / Magic 8 Ball. A quick tilt flick also rolls.'; }
  };
})();
