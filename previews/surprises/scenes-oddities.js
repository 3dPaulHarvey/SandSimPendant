/* Browser-only concepts. Shared drawing/runtime contract: SCENE-API.md. */
(function (root) {
  'use strict';
  const scenes = root.SurpriseScenes = root.SurpriseScenes || {};
  const TAU = Math.PI * 2;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = t => { t = clamp(t); return t * t * (3 - 2 * t); };

  function box(ctx, x, y, w, h, r, fill, stroke) {
    r = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r); ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h); ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke(); }
  }

  function bean(ctx, x, y, e, scale = 1, lookX = 0, lookY = 0, mood = 'normal') {
    const C = e.C;
    ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale);
    e.circle(ctx, -10, -16, 5, C.pink); e.circle(ctx, 10, -16, 5, C.pink);
    box(ctx, -18, -18, 36, 36, 14, C.pink);
    e.circle(ctx, -7, -5, 5, C.ink); e.circle(ctx, 7, -5, 5, C.ink);
    e.circle(ctx, -7 + lookX * 2, -5 + lookY * 2, 2.2, C.bg);
    e.circle(ctx, 7 + lookX * 2, -5 + lookY * 2, 2.2, C.bg);
    if (mood === 'surprised') e.circle(ctx, 0, 8, 3.5, C.bg);
    else { ctx.beginPath(); ctx.arc(0, 5, 5, 0.1, Math.PI - 0.1); ctx.strokeStyle = C.bg; ctx.lineWidth = 1.5; ctx.stroke(); }
    e.line(ctx, -10, 17, -12, 22, C.pink, 5); e.line(ctx, 10, 17, 12, 22, C.pink, 5);
    ctx.restore();
  }

  function eyes(ctx, x, y, lookX, lookY, e, scale = 1) {
    for (const d of [-1, 1]) {
      e.circle(ctx, x + d * 3.1 * scale, y, 3.7 * scale, e.C.ink);
      e.circle(ctx, x + (d * 3.1 + lookX * 1.2) * scale, y + lookY * scale, 1.6 * scale, e.C.bg);
    }
  }

  function apple(ctx, x, y, e, scale = 1) {
    e.circle(ctx, x - 3 * scale, y, 6 * scale, e.C.coral);
    e.circle(ctx, x + 3 * scale, y, 6 * scale, e.C.coral);
    e.line(ctx, x, y - 4 * scale, x + 1 * scale, y - 11 * scale, e.C.gold, 2 * scale);
    ctx.save(); ctx.translate(x + 5 * scale, y - 10 * scale); ctx.rotate(-0.45);
    ctx.beginPath(); ctx.ellipse(0, 0, 5 * scale, 2.4 * scale, 0, 0, TAU);
    ctx.fillStyle = e.C.mint; ctx.fill(); ctx.restore();
  }

  function sparks(ctx, particles, e) {
    for (const p of particles) {
      if (p.life <= 0) continue;
      ctx.save(); ctx.globalAlpha = clamp(p.life);
      e.line(ctx, p.x, p.y, p.x - p.vx * 0.025, p.y - p.vy * 0.025, p.color || e.C.gold, 2);
      ctx.restore();
    }
  }

  function updateSparks(items, dt) {
    for (const p of items) { p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 28 * dt; p.life -= dt; }
  }

  scenes.hatch = {
    create(e) { return { t: 0, dots: e.makeDots(22), knocks: 0, jump: 0, look: { x: 0, y: 0 } }; },
    update(s, dt, input, e) {
      s.look = { x: input.x, y: input.y }; s.jump = Math.max(0, s.jump - dt * 2.5);
      if (s.t < 2 || s.t > 7) e.updateDots(s.dots, dt, input, { gravity: 55 });
      const d = s.dots[0];
      if (s.t >= 2 && s.t < 2 + dt) s.stolenFrom = { x: d.x, y: d.y };
      if (!s.stolenFrom && s.t >= 2) s.stolenFrom = { x: d.x, y: d.y };
      if (s.t >= 3 && s.t < 5.3 && s.stolenFrom) {
        const f = ease((s.t - 3) / 2.3);
        d.x = lerp(s.stolenFrom.x, 120, f); d.y = lerp(s.stolenFrom.y, 133, f);
      }
    },
    draw(ctx, s, e) {
      const C = e.C;
      for (let i = 0; i < s.dots.length; i++) if (i || s.t < 5.3) e.dot(ctx, s.dots[i]);
      const open = ease((s.t - 1) / 0.8) * (1 - ease((s.t - 5.6) / 0.8));
      box(ctx, 88, 91, 64, 65, 6, '#02070b', C.muted);
      if (open > 0) {
        ctx.save(); ctx.beginPath(); ctx.rect(89, 92, 62, 63); ctx.clip();
        bean(ctx, 120, 160 - open * 35 - s.jump * 8, e, 0.85, s.look.x, s.look.y, s.jump > 0.1 ? 'surprised' : 'normal');
        ctx.restore();
        if (s.t > 2.3 && s.t < 5.3) {
          const d = s.dots[0];
          const reach = ease((s.t - 2.3) / 0.7);
          const hx = lerp(137, d.x, reach), hy = lerp(139, d.y, reach);
          e.line(ctx, 137, 138, hx, hy, C.pink, 6); e.circle(ctx, hx, hy, 4, C.pink);
          e.dot(ctx, d);
        }
      }
      box(ctx, 88, 91 - open * 56, 64, 65 * (1 - open) + 5, 5, '#1d3442', C.blue);
      if (open < 0.4) e.circle(ctx, 139, 121 - open * 50, 3, C.gold);
      if (s.t > 6.7) e.text(ctx, s.knocks ? 'NOT HOME.' : 'YOU SAW NOTHING.', 120, 177, 9, C.gold);
      else if (s.t > 2.2) e.text(ctx, 'just borrowing this', 120, 66, 8, C.pink);
      else e.text(ctx, 'KNOCK KNOCK', 120, 65, 10, C.mint);
      if (s.knocks && s.jump > 0.05) e.text(ctx, '!', 145, 91, 17, C.gold);
    },
    action(s, which) { if (which === 'primary') { s.knocks++; s.jump = 1; } },
    cue(s) { return s.t < 6 ? 'Press primary to knock. Someone is definitely home.' : 'A particle has mysteriously gone missing.'; }
  };

  function unionTargets() {
    const points = [];
    for (let i = 0; i < 9; i++) points.push({ x: 67, y: 93 + i * 6 });
    for (let i = 1; i < 9; i++) points.push({ x: 67 + i * 4.5, y: 93 + i * 6 });
    for (let i = 0; i < 9; i++) points.push({ x: 103, y: 93 + i * 6 });
    for (let i = 0; i < 18; i++) { const a = i * TAU / 18; points.push({ x: 153 + Math.cos(a) * 23, y: 117 + Math.sin(a) * 27 }); }
    return points;
  }
  scenes.union = {
    create(e) { return { t: 0, dots: e.makeDots(44), targets: unionTargets(), backAt: 5.7, bribes: 0 }; },
    update(s, dt, input, e) {
      if (s.t < 0.9 || s.t > s.backAt) e.updateDots(s.dots, dt, input, { gravity: 90 });
      else s.dots.forEach((d, i) => {
        const p = s.targets[i]; const q = Math.min(1, dt * 5);
        d.x = lerp(d.x, p.x, q); d.y = lerp(d.y, p.y, q);
        d.vx = 0; d.vy = 0;
      });
    },
    draw(ctx, s, e) {
      s.dots.forEach(d => e.circle(ctx, d.x, d.y, s.t > 1 && s.t < s.backAt ? 3.6 : d.r, d.color));
      if (s.t > 1.4 && s.t < s.backAt) {
        e.text(ctx, 'PARTICLE UNION', 120, 61, 9, e.C.mint);
        box(ctx, 67, 162, 106, 25, 4, '#20333c', e.C.gold);
        e.text(ctx, s.bribes ? 'SNACKS ACCEPTED' : 'GRAVITY IS OPTIONAL', 120, 178, 7, e.C.gold);
        e.line(ctx, 81, 186, 81, 202, e.C.muted); e.line(ctx, 159, 186, 159, 202, e.C.muted);
      } else if (s.t > s.backAt) e.text(ctx, s.bribes ? 'fine. one more shift.' : 'back to work...', 120, 69, 9, e.C.ink);
    },
    action(s, which) { if (which === 'primary' && s.t < s.backAt) { s.bribes++; s.backAt = Math.min(s.backAt, s.t + 1.2); } },
    cue(s) { return s.t < s.backAt ? 'Tilt all you want. Press primary to offer snacks.' : 'Negotiations complete. Gravity has resumed.'; }
  };

  scenes.inspector = {
    create(e) { return { t: 0, testAt: 2, apple: { x: 149, y: 89, vx: 0, vy: 0 }, rare: e.variant === 'rare', tested: false, drop: false }; },
    update(s, dt, input) {
      if (s.t >= s.testAt && !s.tested) {
        s.drop = true;
        s.apple.vx += input.x * 22 * dt;
        s.apple.vy += (s.rare ? -75 : 75) * dt;
        s.apple.x = clamp(s.apple.x + s.apple.vx * dt, 125, 183);
        s.apple.y += s.apple.vy * dt;
        if (s.apple.y > 174 || s.apple.y < 54) { s.apple.y = s.rare ? 54 : 174; s.tested = true; }
      }
    },
    draw(ctx, s, e) {
      const C = e.C, arrived = ease(s.t / 1.4), leaving = s.tested ? ease((s.t - s.testAt - 2.5) / 1.5) : 0;
      const x = lerp(20, 79, arrived) - leaving * (s.rare ? 80 : 0);
      e.text(ctx, 'DEPARTMENT OF DOWN', 120, 48, 7, C.muted);
      e.line(ctx, 43, 184, 197, 184, C.muted, 1);
      e.person(ctx, x, 168, 1.35, C.ink, arrived < 1 || leaving > 0 ? Math.sin(s.t * 12) : 0);
      box(ctx, x - 10, 137, 23, 7, 1, C.gold); box(ctx, x - 7, 130, 16, 9, 2, C.gold);
      box(ctx, x + 12, 150, 13, 20, 2, '#213640', C.blue);
      for (let i = 0; i < 3; i++) e.line(ctx, x + 15, 155 + i * 4, x + 21, 155 + i * 4, C.blue, 1);
      apple(ctx, s.apple.x, s.apple.y, e);
      if (!s.drop) {
        e.line(ctx, 149, 99, 149, 140, C.muted, 1);
        e.line(ctx, 144, 135, 149, 140, C.muted, 1); e.line(ctx, 154, 135, 149, 140, C.muted, 1);
      }
      if (s.tested) {
        ctx.save(); ctx.translate(145, 119); ctx.rotate(s.rare ? 0.13 : -0.16);
        box(ctx, -42, -17, 84, 34, 3, C.bg, s.rare ? C.coral : C.mint);
        e.text(ctx, s.rare ? 'NOT MY JOB' : 'APPROVED', 0, 4, s.rare ? 8 : 10, s.rare ? C.coral : C.mint);
        ctx.restore();
        e.text(ctx, s.rare ? 'file under: weird' : 'gravity passes inspection', 120, 205, 7, C.muted);
      } else e.text(ctx, 'STANDARD APPLE TEST', 120, 207, 8, C.gold);
    },
    action(s, which) {
      if (which === 'primary') { s.testAt = s.t + 0.3; s.apple = { x: 149, y: 89, vx: 0, vy: 0 }; s.tested = false; s.drop = false; }
    },
    cue(s) { return s.tested ? (s.rare ? 'The inspector has decided this is someone else’s problem.' : 'Certified down. Primary performs another test.') : 'Tilt to interfere with a very official experiment.'; }
  };

  scenes.spill = {
    create(e) { const dots = e.makeDots(28); return { t: 0, dots, starts: dots.map(p => ({ x: p.x, y: p.y })), angle: 0.7, rush: 0 }; },
    update(s, dt, input, e) {
      const t = s.t + s.rush;
      if (t > 8.5) {
        s.dots.forEach(p => { p.hidden = false; });
        e.updateDots(s.dots, dt, input, { gravity: 55 });
        return;
      }
      if (Math.hypot(input.x, input.y) > 0.2 && t < 3) s.angle = lerp(s.angle, Math.atan2(input.y, input.x), Math.min(1, dt * 5));
      const gx = 120 + Math.cos(s.angle) * 102, gy = 120 + Math.sin(s.angle) * 102;
      s.dots.forEach((d, i) => {
        const f = ease((t - 1.4 - i * 0.06) / 2);
        if (t < 5.2) { d.x = lerp(s.starts[i].x, gx, f); d.y = lerp(s.starts[i].y, gy, f); d.hidden = f > 0.97; }
        else {
          const p = ease((t - 5.2 - i * 0.025) / 2.2);
          d.hidden = p < 0.02; d.x = lerp(124, s.starts[i].x, p); d.y = lerp(65, s.starts[i].y, p) - Math.sin(p * Math.PI) * 12;
        }
      });
    },
    draw(ctx, s, e) {
      const C = e.C, t = s.t + s.rush, a = s.angle;
      ctx.save(); ctx.translate(120, 120); ctx.rotate(a);
      ctx.strokeStyle = C.blue; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, 110, 0.13, TAU - 0.13); ctx.stroke();
      e.line(ctx, 101, -15, 111, -16, C.gold, 3); e.line(ctx, 101, 15, 111, 16, C.gold, 3); ctx.restore();
      s.dots.forEach(p => { if (!p.hidden) e.dot(ctx, p); });
      const rise = ease((t - 2.4) / 1.2), pouring = ease((t - 5.1) / 0.7), exit = ease((t - 8) / 0.8);
      const bx = lerp(165, 133, pouring), by = lerp(235 - 58 * rise, 62, pouring) + exit * 180;
      ctx.save(); ctx.translate(bx, by); ctx.rotate(-pouring * 1.1);
      e.line(ctx, 20, 23, 47, 37, C.pink, 9); e.circle(ctx, 16, 20, 7, C.pink);
      ctx.beginPath(); ctx.moveTo(-21, -15); ctx.lineTo(-15, 22); ctx.lineTo(15, 22); ctx.lineTo(21, -15); ctx.closePath();
      ctx.fillStyle = '#23485b'; ctx.fill(); ctx.strokeStyle = C.blue; ctx.lineWidth = 2; ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -13, 17, Math.PI, TAU); ctx.stroke();
      e.text(ctx, 'OOPS', 0, 9, 7, C.ink); ctx.restore();
      e.text(ctx, t < 3 ? 'MIND THE GAP' : t < 5.2 ? 'I HAVE A BUCKET!' : t < 8 ? 'nothing to see here' : 'ALL BACK INSIDE', 120, t < 5.2 ? 51 : 195, 8, C.gold);
    },
    action(s, which) { if (which === 'primary' && s.t < 2) s.rush = 1.2; },
    cue(s) { return s.t < 3 ? 'Tilt toward an edge to choose where the pendant leaks.' : 'The emergency bucket department is handling it.'; }
  };

  scenes.escape = {
    create(e) { const dots = e.makeDots(23); return { t: 0, dots, start: { x: dots[0].x, y: dots[0].y }, caught: false, hurry: 0, rare: e.variant === 'rare' }; },
    update(s, dt, input, e) {
      e.updateDots(s.dots.slice(1), dt, input, { gravity: 30 });
      const d = s.dots[0], t = s.t + s.hurry;
      if (t < 3.2) { const q = ease((t - 0.8) / 2.4); d.x = lerp(s.start.x, 203, q); d.y = lerp(s.start.y, 119, q); }
      else if (t < 5.3) { const q = ease((t - 3.2) / 2.1); d.x = lerp(203, 185, q); d.y = lerp(119, 66, q); }
      else if (t < 7.5) { const q = ease((t - 5.3) / 2.2); d.x = lerp(185, 127, q); d.y = lerp(66, 135, q); s.caught = true; }
      else { d.vx += input.x * dt * 20; d.vy += input.y * dt * 20; e.updateDots([d], dt, input, { gravity: 40 }); }
    },
    draw(ctx, s, e) {
      const C = e.C, t = s.t + s.hurry, d = s.dots[0];
      e.drawDots(ctx, s.dots.slice(1));
      box(ctx, 195, 99, 27, 43, 3, '#010609', C.gold);
      const open = ease((t - 2.2) / 0.8) * (1 - ease((t - 7) / 0.5));
      box(ctx, 195 - 21 * open, 99, 27 * (1 - open) + 4, 43, 2, '#254352', C.blue);
      e.circle(ctx, 214 - open * 37, 120, 2, C.gold);
      e.dot(ctx, d); eyes(ctx, d.x, d.y - 1, t < 5.3 ? 1 : -1, 0, e, 0.8);
      if (t > 3 && t < 5) e.text(ctx, 'FREEDOM!', 150, 78, 9, C.mint);
      if (t > 4.6 && t < 7.7) {
        const hookY = t < 5.3 ? lerp(20, d.y - 6, ease((t - 4.6) / 0.7)) : d.y - 6;
        e.line(ctx, d.x, 8, d.x, hookY, C.muted, 1);
        ctx.beginPath(); ctx.arc(d.x - 3, hookY, 4, -0.5, Math.PI); ctx.strokeStyle = C.gold; ctx.lineWidth = 2; ctx.stroke();
      }
      if (t > 7.5) {
        if (s.rare) { e.star(ctx, d.x, d.y - 11, 5, C.gold); e.text(ctx, 'EMPLOYEE OF THE MONTH', 120, 60, 7, C.gold); }
        else e.text(ctx, 'NICE TRY.', 120, 60, 11, C.gold);
      } else if (t < 2.8) e.text(ctx, 'psst. there is a door.', 120, 61, 8, C.muted);
    },
    action(s, which) { if (which === 'primary' && s.t < 4) s.hurry = Math.min(2, s.hurry + 0.6); },
    cue(s) { return s.caught ? 'Escape attempt logged. Normal service resumes.' : 'Press primary to help the escape artist hurry.'; }
  };

  function cosmos(ctx, s, e, time, radius) {
    const C = e.C;
    ctx.save(); ctx.beginPath(); ctx.arc(120, 120, Math.max(0.1, radius), 0, TAU); ctx.clip();
    ctx.fillStyle = '#030a18'; ctx.fillRect(0, 0, 240, 240);
    for (const st of s.stars) {
      const glow = 0.35 + 0.55 * (0.5 + 0.5 * Math.sin(time * 1.5 + st.phase));
      ctx.globalAlpha = glow;
      e.circle(ctx, st.x + s.look.x * st.r * 3, st.y + s.look.y * st.r * 3, st.r, C.ink);
    }
    ctx.globalAlpha = 1;
    if (time < 5) {
      const r = lerp(9, 49, ease((time - 1.4) / 2));
      e.circle(ctx, 120, 120, r, C.blue);
      ctx.save(); ctx.beginPath(); ctx.arc(120, 120, r, 0, TAU); ctx.clip();
      for (let i = 0; i < 4; i++) {
        ctx.beginPath(); ctx.ellipse(106 + Math.sin(time * 0.6 + i * 1.5) * 24, 96 + i * 17, r * 0.45, r * 0.22, i * 0.7, 0, TAU);
        ctx.fillStyle = C.mint; ctx.fill();
      }
      ctx.restore();
      ctx.strokeStyle = '#3b5470'; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(120, 120, r + 22, (r + 22) * 0.42, -0.35, 0, TAU); ctx.stroke();
      e.circle(ctx, 120 + Math.cos(time) * (r + 22), 120 + Math.sin(time) * (r + 22) * 0.42, 5, C.gold);
    } else if (time < 7) {
      const zoom = ease((time - 5) / 2);
      e.circle(ctx, 120, 120, 11 * (1 - zoom) + 3, C.gold);
      for (let i = 0; i < 7; i++) {
        const r = 23 + i * 12;
        ctx.strokeStyle = '#243d55'; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.arc(120, 120, r, 0, TAU); ctx.stroke();
        const a = time * (0.9 - i * 0.08) + i * 2.1;
        e.circle(ctx, 120 + Math.cos(a) * r, 120 + Math.sin(a) * r, Math.max(1.5, 5 - zoom * 2), [C.blue, C.coral, C.purple, C.mint][i % 4]);
      }
    } else {
      for (let i = 0; i < 130; i++) {
        const r = Math.sqrt(i / 130) * 103;
        const a = i * 2.39996 + r * 0.055 + time * 0.16;
        ctx.globalAlpha = 0.35 + (i % 5) * 0.12;
        e.circle(ctx, 120 + Math.cos(a) * r, 120 + Math.sin(a) * r * 0.55, 0.7 + (i % 4) * 0.35, i % 3 ? C.blue : C.pink);
      }
      ctx.globalAlpha = 1; e.circle(ctx, 120, 120, 7, C.ink); e.circle(ctx, 120, 120, 3, C.gold);
    }
    ctx.restore();
  }
  scenes.universe = {
    create(e) {
      const dots = e.makeDots(27);
      Object.assign(dots[0], { x: 120, y: 120, r: 6, shape: 'circle', color: e.C.blue });
      return { t: 0, extra: 0, look: { x: 0, y: 0 }, dots, stars: Array.from({ length: 70 }, () => ({ x: e.rand() * 240, y: e.rand() * 240, r: 0.4 + e.rand(), phase: e.rand() * TAU })) };
    },
    update(s, dt, input, e) { s.look = { x: input.x, y: input.y }; if (s.t + s.extra < 1.5 || s.t + s.extra > 11) e.updateDots(s.dots.slice(1), dt, input, { gravity: 30 }); },
    draw(ctx, s, e) {
      const t = s.t + s.extra;
      e.drawDots(ctx, s.dots);
      if (t > 1) {
        const grow = ease((t - 1) / 1.1), shrink = ease((t - 9) / 2);
        const r = lerp(5, 170, grow) * (1 - shrink) + 6 * shrink;
        cosmos(ctx, s, e, t, r);
        if (t > 10.6) {
          e.line(ctx, 129, 123, 160, 153, e.C.muted, 1);
          e.text(ctx, 'ALL OF THAT.', 139, 170, 9, e.C.gold);
          e.text(ctx, 'one little dot.', 120, 188, 9, e.C.ink);
        } else e.text(ctx, t < 4.5 ? 'A WORLD' : t < 7 ? 'A SOLAR SYSTEM' : 'A WHOLE UNIVERSE', 120, 191, 8, e.C.ink);
      } else e.text(ctx, 'LOOK A LITTLE CLOSER', 120, 54, 8, e.C.mint);
    },
    action(s, which) { if (which === 'primary') s.extra = Math.min(10, s.extra + 1.2); },
    cue(s) { return s.t + s.extra > 10.5 ? 'It was inside a particle the whole time.' : 'Tilt to look around. Primary takes you a little deeper.'; }
  };

  function freshRock(s) {
    s.roundAt = s.t; s.x = 120; s.y = 140; s.vx = 0; s.vy = 0; s.lives = 3;
    s.bullets = []; s.sparks = []; s.lastShot = 0; s.invulnerable = 1.2; s.dodge = 0; s.ended = '';
  }
  scenes.asteroid = {
    create(e) {
      const s = { t: 0, angle: 0, rock: Array.from({ length: 9 }, () => 9 + e.rand() * 5), stars: Array.from({ length: 35 }, () => ({ x: e.rand() * 240, y: e.rand() * 240, r: 0.4 + e.rand() * 0.7 })) };
      freshRock(s); return s;
    },
    update(s, dt, input, e) {
      const elapsed = s.t - s.roundAt;
      s.invulnerable = Math.max(0, s.invulnerable - dt); s.dodge = Math.max(0, s.dodge - dt);
      s.angle += dt * (s.invulnerable > 0 ? 7 : 0.9);
      updateSparks(s.sparks, dt);
      if (s.ended) return;
      s.vx = lerp(s.vx, input.x * 83, Math.min(1, dt * 7)); s.vy = lerp(s.vy, input.y * 83, Math.min(1, dt * 7));
      s.x += s.vx * dt; s.y += s.vy * dt;
      const r = Math.hypot(s.x - 120, s.y - 120);
      if (r > 98) { s.x = 120 + (s.x - 120) * 98 / r; s.y = 120 + (s.y - 120) * 98 / r; }
      const a = elapsed * 0.55 - Math.PI / 2;
      s.ship = { x: 120 + Math.cos(a) * 96, y: 120 + Math.sin(a) * 96 };
      if (elapsed - s.lastShot > 0.85 && elapsed > 0.8) {
        const dx = s.x - s.ship.x, dy = s.y - s.ship.y, distance = Math.max(1, Math.hypot(dx, dy));
        s.bullets.push({ x: s.ship.x, y: s.ship.y, vx: dx / distance * 65, vy: dy / distance * 65, age: 0 });
        s.lastShot = elapsed;
      }
      for (const b of s.bullets) {
        b.x += b.vx * dt; b.y += b.vy * dt; b.age += dt;
        if (s.invulnerable <= 0 && Math.hypot(b.x - s.x, b.y - s.y) < 12) {
          b.age = 10; s.lives--; s.invulnerable = 1.1;
          for (let i = 0; i < 12; i++) { const aa = e.rand() * TAU; s.sparks.push({ x: s.x, y: s.y, vx: Math.cos(aa) * 55, vy: Math.sin(aa) * 55, life: 0.8, color: e.C.coral }); }
          if (s.lives <= 0) s.ended = 'SPACE GRAVEL';
        }
      }
      s.bullets = s.bullets.filter(b => b.age < 4 && Math.hypot(b.x - 120, b.y - 120) < 120);
      s.sparks = s.sparks.filter(p => p.life > 0);
      if (!s.ended && elapsed >= 20) s.ended = 'ROCK SOLID!';
    },
    draw(ctx, s, e) {
      const C = e.C;
      for (const st of s.stars) e.circle(ctx, st.x, st.y, st.r, C.muted);
      e.text(ctx, 'YOU ARE THE ASTEROID', 120, 49, 8, C.gold);
      e.text(ctx, Math.max(0, Math.ceil(20 - (s.t - s.roundAt))) + 's', 120, 68, 11, C.ink);
      for (let i = 0; i < 3; i++) e.circle(ctx, 106 + i * 14, 200, 3.5, i < s.lives ? C.mint : '#2c3942');
      const sh = s.ship || { x: 120, y: 24 };
      ctx.save(); ctx.translate(sh.x, sh.y); ctx.rotate(Math.atan2(s.y - sh.y, s.x - sh.x));
      ctx.beginPath(); ctx.moveTo(9, 0); ctx.lineTo(-7, -5); ctx.lineTo(-4, 0); ctx.lineTo(-7, 5); ctx.closePath();
      ctx.strokeStyle = C.coral; ctx.lineWidth = 1.7; ctx.stroke(); ctx.restore();
      for (const b of s.bullets) { e.circle(ctx, b.x, b.y, 2, C.coral); e.line(ctx, b.x, b.y, b.x - b.vx * 0.055, b.y - b.vy * 0.055, C.coral, 1); }
      ctx.save(); ctx.translate(s.x, s.y); ctx.rotate(s.angle);
      ctx.beginPath(); s.rock.forEach((r, i) => { const a = i * TAU / s.rock.length; if (!i) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r); else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); });
      ctx.closePath(); ctx.fillStyle = '#354c59'; ctx.fill(); ctx.strokeStyle = s.invulnerable > 0 ? C.mint : C.ink; ctx.lineWidth = 2; ctx.stroke();
      e.circle(ctx, -3, 1, 2.5, '#182932'); ctx.restore();
      if (s.invulnerable > 0) { ctx.globalAlpha = 0.45; e.circle(ctx, s.x, s.y, 18, null, C.mint); ctx.globalAlpha = 1; }
      sparks(ctx, s.sparks, e);
      if (s.ended) { box(ctx, 48, 96, 144, 50, 8, C.bg, s.lives ? C.mint : C.coral); e.text(ctx, s.ended, 120, 119, 11, s.lives ? C.mint : C.coral); e.text(ctx, 'PRIMARY TO RETRY', 120, 135, 7, C.ink); }
      else e.text(ctx, s.dodge > 0 ? 'TUMBLE RECHARGING' : 'PRIMARY = TUMBLE', 120, 184, 7, s.dodge > 0 ? C.muted : C.mint);
    },
    action(s, which) {
      if (which === 'secondary' || (s.ended && which === 'primary')) { freshRock(s); return; }
      if (which === 'primary' && s.dodge <= 0) { s.invulnerable = 0.65; s.dodge = 2.5; }
    },
    cue(s) { return s.ended ? 'Primary retries. The spaceship was the villain all along.' : 'Tilt to dodge the ship’s shots for 20 seconds. Primary gives a brief tumble shield.'; }
  };

  scenes.boss = {
    create(e) { return { t: 0, roundAt: 0, x: 120, target: { x: 120, y: 102 }, bullet: null, wonAt: -1, sparks: [], taunts: 0, rare: e.variant === 'rare' }; },
    update(s, dt, input, e) {
      s.x = lerp(s.x, 120 + input.x * 65, Math.min(1, dt * 8));
      if (s.wonAt < 0 && !s.bullet) s.target.x = 120 + Math.sin((s.t - s.roundAt) * 1.2) * 23;
      if (s.bullet) {
        const b = s.bullet; b.x += b.vx * dt; b.y += b.vy * dt;
        if (Math.hypot(b.x - s.target.x, b.y - s.target.y) < 7 || b.y < s.target.y) {
          s.wonAt = s.t; s.bullet = null;
          for (let i = 0; i < 35; i++) { const a = e.rand() * TAU; const v = 20 + e.rand() * 85; s.sparks.push({ x: s.target.x, y: s.target.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1.5, color: [e.C.mint, e.C.gold, e.C.pink][i % 3] }); }
        }
      }
      updateSparks(s.sparks, dt); s.sparks = s.sparks.filter(p => p.life > 0);
    },
    draw(ctx, s, e) {
      const C = e.C, elapsed = s.t - s.roundAt;
      e.text(ctx, 'THE INEVITABLE', 120, 55, 11, C.coral);
      box(ctx, 49, 65, 142, 9, 3, '#263644', C.muted);
      if (s.wonAt < 0) box(ctx, 51, 67, 138, 5, 2, C.coral);
      e.text(ctx, s.wonAt < 0 ? 'HP 999,999,999*' : 'HP 0', 120, 86, 7, C.muted);
      if (s.wonAt < 0) {
        e.circle(ctx, s.target.x, s.target.y, 3.5, C.coral);
        ctx.beginPath(); ctx.moveTo(s.target.x - 4, s.target.y - 5); ctx.lineTo(s.target.x - 5, s.target.y - 10); ctx.lineTo(s.target.x, s.target.y - 7); ctx.lineTo(s.target.x + 5, s.target.y - 10); ctx.lineTo(s.target.x + 4, s.target.y - 5); ctx.closePath(); ctx.fillStyle = C.gold; ctx.fill();
        if (elapsed > 1.5) e.text(ctx, s.taunts ? 'please stop looming' : 'tremble before me', 120, 124, 7, C.pink);
      }
      ctx.beginPath(); ctx.moveTo(s.x, 175); ctx.lineTo(s.x - 7, 190); ctx.lineTo(s.x + 7, 190); ctx.closePath(); ctx.strokeStyle = C.mint; ctx.lineWidth = 2; ctx.stroke();
      if (s.bullet) e.circle(ctx, s.bullet.x, s.bullet.y, 2.5, C.mint);
      sparks(ctx, s.sparks, e);
      if (s.wonAt >= 0) {
        box(ctx, 45, 111, 150, 43, 6, C.bg, C.gold);
        e.text(ctx, s.rare ? 'PROMOTED TO DUST' : 'THAT WAS IT?', 120, 130, 11, C.gold);
        e.text(ctx, '*health bar was decorative', 120, 145, 6, C.muted);
      }
      e.text(ctx, s.wonAt >= 0 ? 'PRIMARY TO ENCORE' : 'PRIMARY TO FIRE', 120, 208, 7, C.ink);
    },
    action(s, which) {
      if (which === 'secondary') { s.taunts++; return; }
      if (s.wonAt >= 0) { s.wonAt = -1; s.roundAt = s.t; s.sparks = []; return; }
      if (!s.bullet) { const dx = s.target.x - s.x, dy = s.target.y - 179, r = Math.max(1, Math.hypot(dx, dy)); s.bullet = { x: s.x, y: 179, vx: dx / r * 155, vy: dy / r * 155 }; }
    },
    cue(s) { return s.wonAt >= 0 ? 'One hit. Apparently the health bar was just for confidence.' : 'An unbelievably intimidating health bar. Press primary to fire one shot.'; }
  };

  scenes.hungry = {
    create(e) { const dots = e.makeDots(28); return { t: 0, dots, starts: dots.map(p => ({ x: p.x, y: p.y })), fed: 0, burp: 0, look: { x: 0, y: 0 }, rare: e.variant === 'rare' }; },
    update(s, dt, input) {
      s.look = { x: input.x, y: input.y };
      s.dots.forEach((d, i) => {
        const q = ease((s.t - 1.1 - i * 0.055 + s.fed * 0.12) / 2.1);
        d.x = lerp(s.starts[i].x, 120, q); d.y = lerp(s.starts[i].y, 126, q);
        d.hidden = q > 0.97;
      });
      s.burp = Math.max(0, s.burp - dt * 2);
    },
    draw(ctx, s, e) {
      const C = e.C, open = ease((s.t - 0.8) / 0.7) * (1 - ease((s.t - 4.4) / 0.7));
      for (const p of s.dots) if (!p.hidden) e.dot(ctx, p);
      if (open > 0) {
        e.circle(ctx, 99, 98, 6, C.ink); e.circle(ctx, 141, 98, 6, C.ink);
        e.circle(ctx, 99 + s.look.x * 2, 99 + s.look.y * 2, 2.5, C.bg); e.circle(ctx, 141 + s.look.x * 2, 99 + s.look.y * 2, 2.5, C.bg);
        ctx.beginPath(); ctx.ellipse(120, 127, 38, Math.max(1, open * 28), 0, 0, TAU); ctx.fillStyle = C.pink; ctx.fill();
        ctx.beginPath(); ctx.ellipse(120, 127, 31, Math.max(0.5, open * 22), 0, 0, TAU); ctx.fillStyle = '#351b38'; ctx.fill();
        ctx.save(); ctx.beginPath(); ctx.ellipse(120, 127, 31, Math.max(0.5, open * 22), 0, 0, TAU); ctx.clip();
        for (let i = 0; i < 5; i++) box(ctx, 98 + i * 9, 127 - open * 24, 7, 8, 2, C.ink);
        ctx.beginPath(); ctx.ellipse(124, 127 + open * 22, 17, 9, 0, 0, TAU); ctx.fillStyle = C.coral; ctx.fill(); ctx.restore();
      }
      if (s.t > 4.7) {
        const pop = ease((s.t - 4.7) / 1.3), fade = 1 - ease((s.t - 8) / 0.8);
        const x = 120 + s.look.x * 20 * pop, y = 127 - Math.sin(pop * Math.PI / 2) * 38 + Math.sin(s.t * 3) * 2;
        e.star(ctx, x, y, 16 * pop + 2, s.rare ? C.pink : C.gold, s.t * 0.18);
        if (pop > 0.6) eyes(ctx, x, y - 2, s.look.x, s.look.y, e, 0.9);
        ctx.save(); ctx.globalAlpha = fade;
        e.text(ctx, s.rare ? 'PARDON MY SPARKLES' : 'BURP.', 120, 166, s.rare ? 8 : 17, C.mint); ctx.restore();
        e.text(ctx, 'a balanced dot diet', 120, 188, 8, C.muted);
      } else e.text(ctx, 'I COULD EAT A CIRCLE', 120, 58, 8, C.gold);
      if (s.burp > 0) e.text(ctx, '+1 SNACK', 120, 78, 8, C.mint);
    },
    action(s, which) { if (which === 'primary') { s.fed++; s.burp = 1; } },
    cue(s) { return s.t < 4.7 ? 'Primary offers another snack. The screen is very hungry.' : 'Everything went in as circles. Something came out as a star.'; }
  };

  function plant(ctx, x, y, e) {
    const C = e.C;
    box(ctx, x - 7, y, 14, 12, 2, C.coral);
    e.line(ctx, x, y, x, y - 24, C.mint, 2);
    for (let i = 0; i < 4; i++) {
      const d = i % 2 ? 1 : -1;
      ctx.beginPath(); ctx.ellipse(x + d * 5, y - 6 - i * 5, 6, 3, d * 0.65, 0, TAU); ctx.fillStyle = C.mint; ctx.fill();
    }
  }

  scenes.resident = {
    create(e) { return { t: 0, stage: clamp(e.visit || 1, 1, 4), visit: e.visit || 1, activity: 0, surprise: 0, look: { x: 0, y: 0 }, rare: e.variant === 'rare' }; },
    update(s, dt, input) { s.look = { x: input.x, y: input.y }; s.surprise = Math.max(0, s.surprise - dt * 2); },
    draw(ctx, s, e) {
      const C = e.C, open = ease((s.t - 0.5) / 1.1);
      e.text(ctx, 'SOMEONE LIVES HERE', 120, 50, 8, C.mint);
      box(ctx, 59, 72, 122, 113, 7, '#162d3b', C.blue);
      ctx.save(); ctx.beginPath(); ctx.rect(61, 74, 118, 109); ctx.clip();
      ctx.fillStyle = '#203b48'; ctx.fillRect(61, 151, 118, 33);
      e.line(ctx, 61, 151, 179, 151, C.muted, 1);
      // The star sticker is the one possession present on the first visit.
      e.star(ctx, 78, 91, 5, C.gold, -0.2);
      if (s.stage >= 2) {
        box(ctx, 93, 131, 35, 28, 4, '#765a85', C.purple);
        box(ctx, 96, 123, 29, 24, 4, C.purple);
        e.line(ctx, 98, 156, 98, 167, C.gold, 3); e.line(ctx, 123, 156, 123, 167, C.gold, 3);
      }
      if (s.stage >= 3) plant(ctx, 162, 152, e);
      if (s.stage >= 4) {
        box(ctx, 129, 83, 37, 28, 4, '#09141f', C.gold);
        e.line(ctx, 143, 111, 143, 117, C.gold, 2); e.line(ctx, 136, 118, 152, 118, C.gold, 2);
        e.line(ctx, 139, 82, 134, 76, C.muted, 1); e.line(ctx, 147, 82, 153, 75, C.muted, 1);
        if (s.rare || s.activity === 2) {
          e.circle(ctx, 146 + Math.sin(s.t * 5) * 2, 92, 4, C.coral);
          e.line(ctx, 146, 96, 147 + Math.sin(s.t * 4) * 3, 106, C.ink, 4);
          e.line(ctx, 151, 94, 151, 108, C.muted, 1);
          e.text(ctx, 'RICK TV', 148, 124, 6, C.gold);
        } else {
          for (let i = 0; i < 4; i++) e.line(ctx, 134, 89 + i * 5, 159, 89 + i * 5, [C.mint, C.blue, C.pink, C.gold][i], 3);
        }
      }
      const x = s.stage >= 2 ? 111 : 120;
      bean(ctx, x, 134 - s.surprise * 7, e, 0.73, s.look.x, s.look.y, s.surprise ? 'surprised' : 'normal');
      if (s.activity === 1) {
        box(ctx, x - 12, 139, 24, 15, 2, C.gold);
        e.line(ctx, x, 140, x, 152, C.bg, 1);
      } else if (s.activity === 0) {
        box(ctx, x + 12, 141, 9, 9, 2, C.ink); e.circle(ctx, x + 22, 145, 3, null, C.ink);
        ctx.beginPath(); ctx.moveTo(x + 16, 138); ctx.quadraticCurveTo(x + 12 + Math.sin(s.t * 3) * 2, 132, x + 16, 128); ctx.strokeStyle = C.muted; ctx.lineWidth = 1; ctx.stroke();
      }
      ctx.restore();
      const cover = 113 * (1 - open);
      if (cover > 0.2) { box(ctx, 59, 72, 122, cover, 6, '#294454', C.blue); e.circle(ctx, 163, 80 + cover / 2, 3, C.gold); }
      e.text(ctx, ['A ROOM OF ONE’S OWN', 'A CHAIR. THINGS ARE LOOKING UP.', 'THE PLANT HAS A NAME.', 'PLEASE DO NOT CHANGE THE CHANNEL.'][s.stage - 1], 120, 200, s.stage === 4 ? 6 : 6.5, C.gold);
      e.text(ctx, 'VISIT ' + s.visit, 120, 62, 7, C.muted);
      if (s.surprise > 0.1) e.text(ctx, 'oh, hello!', 114, 107, 7, C.ink);
    },
    action(s, which) {
      if (which === 'primary') { s.surprise = 1; s.activity = (s.activity + 1) % 3; }
      else { s.stage = Math.min(4, s.stage + 1); s.visit++; }
    },
    cue(s) { return 'Primary says hello. Secondary previews the next visit. Furnishings grow across visits (' + s.stage + '/4).'; }
  };
})(globalThis);
