(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const canvas = $('game-screen'), ctx = canvas.getContext('2d');
  const game = new SimCircleAsteroids.Game({ seed: 0xA57E2026 });
  const TAU = Math.PI * 2, keys = new Set();
  let paused = false, demo = false, actual = false, pointerOwner = null;
  let lastFrame = 0, elapsed = 0, frames = 0, hudAt = 0, fps = 0;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let demoClock = 0;

  function clearInput() {
    keys.clear(); pointerOwner = null;
    game.setTilt(0, 0); game.setFiring(false);
    $('fire').classList.remove('firing');
  }
  function stopDemo() {
    if (!demo) return;
    demo = false; game.invulnerable = $('practice').checked;
    $('demo').setAttribute('aria-pressed', 'false');
    $('demo').innerHTML = '<span aria-hidden="true">▷</span> Watch a flight';
    game.setTilt(0, 0);
  }
  function launch(asDemo) {
    clearInput(); demo = !!asDemo; demoClock = 0; paused = false;
    game.invulnerable = demo || $('practice').checked;
    game.autoFire = $('autofire').checked;
    game.start();
    if ($('sector').value !== 'field') game.previewStructure(Number($('sector').value));
    $('demo').setAttribute('aria-pressed', String(demo));
    $('demo').innerHTML = demo ? '<span aria-hidden="true">↗</span> Take the controls' : '<span aria-hidden="true">▷</span> Watch a flight';
    updateHud(); draw();
  }
  function ensurePlay() {
    stopDemo();
    if (game.state !== 'playing') launch(false);
    if (paused) { paused = false; updateHud(); }
  }
  function setTilt(x, y) {
    const length = Math.hypot(x, y);
    if (length > 1) { x /= length; y /= length; }
    game.setTilt(x, y);
  }
  function updateKeys() {
    let x = Number(keys.has('ArrowRight') || keys.has('KeyD')) - Number(keys.has('ArrowLeft') || keys.has('KeyA'));
    let y = Number(keys.has('ArrowDown') || keys.has('KeyS')) - Number(keys.has('ArrowUp') || keys.has('KeyW'));
    setTilt(x, y);
  }
  function bindTilt(element, radiusScale) {
    function move(event) {
      if (!pointerOwner || pointerOwner.id !== event.pointerId || pointerOwner.element !== element) return;
      const r = element.getBoundingClientRect();
      const radius = Math.min(r.width, r.height) * radiusScale;
      setTilt((event.clientX - r.left - r.width / 2) / radius,
              (event.clientY - r.top - r.height / 2) / radius);
      updateHud();
    }
    element.addEventListener('pointerdown', event => {
      if (event.button !== 0 || pointerOwner) return;
      event.preventDefault(); ensurePlay(); keys.clear();
      pointerOwner = { id: event.pointerId, element };
      element.setPointerCapture(event.pointerId);
      element.focus({ preventScroll: true }); move(event);
    });
    element.addEventListener('pointermove', move);
    function end(event) {
      if (!pointerOwner || pointerOwner.id !== event.pointerId || pointerOwner.element !== element) return;
      pointerOwner = null; game.setTilt(0, 0); updateHud();
    }
    element.addEventListener('pointerup', end);
    element.addEventListener('pointercancel', end);
    element.addEventListener('lostpointercapture', end);
  }
  bindTilt(canvas, .38); bindTilt($('tilt-pad'), .36);
  function togglePause() {
    if (game.state !== 'playing') return;
    paused = !paused;
    if (paused) clearInput();
    updateHud(); draw();
  }
  document.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.target.matches('input,select,textarea,[contenteditable=true]')) return;
    const directions = ['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','KeyW','KeyA','KeyS','KeyD'];
    if (directions.includes(event.code)) {
      if (event.repeat && (paused || game.state !== 'playing')) { event.preventDefault(); return; }
      event.preventDefault(); ensurePlay(); keys.add(event.code); updateKeys();
    } else if (event.code === 'Space' && !event.target.matches('button,a')) {
      if (event.repeat && (paused || game.state !== 'playing')) { event.preventDefault(); return; }
      event.preventDefault(); ensurePlay(); game.setFiring(true); $('fire').classList.add('firing');
    } else if (event.code === 'KeyP' && !event.repeat) {
      event.preventDefault(); togglePause();
    } else if (event.code === 'KeyB' && !event.repeat) {
      event.preventDefault(); ensurePlay(); game.boost(); updateHud();
    } else if (event.code === 'Escape') {
      clearInput(); if (game.state === 'playing' && !paused) togglePause();
    }
  });
  document.addEventListener('keyup', event => {
    if (keys.delete(event.code)) { event.preventDefault(); updateKeys(); }
    if (event.code === 'Space') { game.setFiring(false); $('fire').classList.remove('firing'); }
  });
  function suspend() {
    clearInput();
    if (game.state === 'playing') paused = true;
    updateHud(); draw();
  }
  window.addEventListener('blur', suspend);
  document.addEventListener('visibilitychange', () => { if (document.hidden) suspend(); lastFrame = 0; });
  $('launch').addEventListener('click', () => {
    if (demo) { stopDemo(); paused = false; updateHud(); }
    else if (game.state === 'playing' && paused) { paused = false; updateHud(); }
    else if (game.state === 'playing' && !demo) { canvas.focus({ preventScroll: true }); }
    else launch(false);
    canvas.focus({ preventScroll: true });
  });
  $('restart').addEventListener('click', () => { launch(false); canvas.focus({ preventScroll: true }); });
  $('demo').addEventListener('click', () => {
    if (demo) { stopDemo(); paused = false; updateHud(); canvas.focus({ preventScroll: true }); }
    else { launch(true); canvas.focus({ preventScroll: true }); }
  });
  $('pause').addEventListener('click', togglePause);
  $('sector').addEventListener('change', () => {
    launch(false);
    canvas.focus({ preventScroll: true });
  });
  document.querySelectorAll('[data-structure-kind]').forEach(card => {
    card.addEventListener('click', () => {
      $('sector').value = card.dataset.structureKind; launch(false);
      $('flight-stage').scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'center' });
      canvas.focus({ preventScroll: true });
    });
  });
  $('boost').addEventListener('click', () => { ensurePlay(); game.boost(); updateHud(); draw(); });
  $('level').addEventListener('click', () => { stopDemo(); clearInput(); updateHud(); });
  $('autofire').addEventListener('change', event => { game.autoFire = event.target.checked; });
  $('practice').addEventListener('change', event => { game.invulnerable = demo || event.target.checked; updateHud(); });
  const fire = $('fire');
  fire.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    event.preventDefault(); ensurePlay(); game.setFiring(true); fire.classList.add('firing'); fire.setPointerCapture(event.pointerId);
  });
  function releaseFire() { game.setFiring(false); fire.classList.remove('firing'); }
  fire.addEventListener('pointerup', releaseFire);
  fire.addEventListener('pointercancel', releaseFire);
  fire.addEventListener('lostpointercapture', releaseFire);
  fire.addEventListener('keydown', event => {
    if (event.code !== 'Space' && event.code !== 'Enter') return;
    event.preventDefault();
    if (event.repeat && (paused || game.state !== 'playing')) return;
    ensurePlay(); game.setFiring(true); fire.classList.add('firing');
  });
  fire.addEventListener('keyup', event => { if (event.code === 'Space' || event.code === 'Enter') releaseFire(); });
  fire.addEventListener('blur', releaseFire);
  $('actual-size').addEventListener('click', () => {
    actual = !actual; $('device').classList.toggle('actual', actual);
    $('actual-size').setAttribute('aria-pressed', String(actual));
    $('actual-size').textContent = actual ? 'Enlarge view ↗' : '240px view ↗';
    canvas.width = canvas.height = actual ? 240 : 720; draw();
  });
  function hash(a, b, salt) {
    let n = Math.imul(a ^ salt, 374761393) + Math.imul(b, 668265263);
    n = Math.imul(n ^ n >>> 13, 1274126177);
    return ((n ^ n >>> 16) >>> 0) / 4294967296;
  }
  function drawStars() {
    const cell = 36, px = game.camera.x * .24, py = game.camera.y * .24;
    const gx = Math.floor(px / cell), gy = Math.floor(py / cell);
    for (let y = gy - 4; y <= gy + 4; y++) for (let x = gx - 4; x <= gx + 4; x++) {
      const sx = x * cell + hash(x,y,14) * cell - px + 120;
      const sy = y * cell + hash(x,y,29) * cell - py + 120;
      ctx.fillStyle = 'rgba(177,206,190,' + (.12 + hash(x,y,51) * .25) + ')';
      const size = hash(x,y,72) > .85 ? .8 : .45;
      ctx.fillRect(sx, sy, size, size);
    }
  }
  function shipPath(scale) {
    ctx.beginPath(); ctx.moveTo(10 * scale, 0);
    ctx.lineTo(-6.5 * scale, -6.5 * scale); ctx.lineTo(-3.4 * scale, 0);
    ctx.lineTo(-6.5 * scale, 6.5 * scale); ctx.closePath();
  }
  function drawStructures(context = ctx, objects = game.structures, camera = game.camera, time = game.time) {
    for (const structure of objects) {
      const preset = SimCircleAsteroids.structurePresets[structure.kind];
      if (Math.hypot(structure.x - camera.x, structure.y - camera.y) > 120 + preset.radius) continue;
      context.save();
      context.translate(120 + structure.x - camera.x, 120 + structure.y - camera.y);
      context.rotate(structure.quarter * Math.PI / 2);
      const line = (ax, ay, bx, by, color, width, alpha = 1) => {
        context.beginPath(); context.moveTo(ax, ay); context.lineTo(bx, by);
        context.strokeStyle = color; context.lineWidth = width; context.globalAlpha = alpha; context.stroke();
      };
      let markedCargo = 0;
      for (const segment of preset.segments) {
        const { ax, ay, bx, by } = segment;
        const present = (segment.kind !== 1 && segment.kind !== 2) || !(structure.broken & (1 << segment.bit));
        if (segment.kind === 1) {
          const length = Math.hypot(bx - ax, by - ay), tx = (bx - ax) / length, ty = (by - ay) / length;
          const nx = -ty, ny = tx, mx = (ax + bx) / 2, my = (ay + by) / 2;
          line(ax - nx * 6, ay - ny * 6, ax + nx * 6, ay + ny * 6, '#f1f4dd', 2);
          line(bx - nx * 6, by - ny * 6, bx + nx * 6, by + ny * 6, '#f1f4dd', 2);
          if (!present) continue;
          line(ax, ay, bx, by, '#e5f6b1', 1.5, .85);
          line(mx - tx * 5, my - ty * 5, mx + nx * 5, my + ny * 5, '#e5f6b1', 1.5);
          line(mx + nx * 5, my + ny * 5, mx + tx * 5, my + ty * 5, '#e5f6b1', 1.5);
          line(mx + tx * 5, my + ty * 5, mx - nx * 5, my - ny * 5, '#e5f6b1', 1.5);
          line(mx - nx * 5, my - ny * 5, mx - tx * 5, my - ty * 5, '#e5f6b1', 1.5);
          continue;
        }
        if (!present) continue;
        line(ax, ay, bx, by, segment.kind === 3 ? '#849e8d' : segment.kind === 2 ? '#d1dcba' : '#c4d7cd',
          segment.kind === 3 ? .85 : segment.kind === 2 ? 1.3 : 1.8, segment.kind === 3 ? .62 : 1);
        if (segment.kind === 2 && !(markedCargo & (1 << segment.bit))) {
          markedCargo |= 1 << segment.bit;
          const pieces = preset.segments.filter(item => item.kind === 2 && item.bit === segment.bit);
          const left = Math.min(...pieces.flatMap(item => [item.ax, item.bx])), right = Math.max(...pieces.flatMap(item => [item.ax, item.bx]));
          const top = Math.min(...pieces.flatMap(item => [item.ay, item.by])), bottom = Math.max(...pieces.flatMap(item => [item.ay, item.by]));
          line(left, top, right, bottom, '#d1dcba', .9, .72); line(left, bottom, right, top, '#d1dcba', .9, .72);
        }
      }
      for (let ornamentIndex = 0; ornamentIndex < preset.ornaments.length; ++ornamentIndex) {
        const ornament = preset.ornaments[ornamentIndex];
        context.save(); context.translate(ornament.x, ornament.y); context.rotate(ornament.quarter * Math.PI / 2);
        if (ornament.kind === 0) {
          for (let lamp = 0; lamp < ornament.a; ++lamp) {
            const seed = structure.kind * 37 + ornamentIndex * 11 + lamp * 7;
            const dead = seed % 9 === 0 || (structure.kind === 3 && seed % 4 !== 0);
            const dim = !dead && seed % 17 === 0 && Math.sin(time * 1.3 + seed) > .94;
            line(lamp * ornament.b - 1.6, 0, lamp * ornament.b + 1.6, 0,
              dead ? '#849e8d' : '#d8eaa6', dead ? 1.25 : 1.8, dead ? .16 : dim ? .28 : .78);
          }
        } else if (ornament.kind === 1) {
          const x = ornament.a / 2, y = ornament.b / 2;
          const points = [[-x+2,-y],[x-2,-y],[x,-y+2],[x,y-2],[x-2,y],[-x+2,y],[-x,y-2],[-x,-y+2]];
          for (let point = 0; point < points.length; ++point) {
            const a = points[point], b = points[(point + 1) % points.length];
            line(a[0],a[1],b[0],b[1],'#849e8d',.8,.65);
          }
        } else if (ornament.kind === 2) {
          const r = ornament.a;
          let previousX = -r, previousY = 0;
          for (let step = 1; step <= 8; ++step) {
            const x = -r + 2 * r * step / 8, y = .42 * r * (1 - (x / r) ** 2);
            line(previousX, previousY, x, y, '#c4d7cd', 1.15, .9);
            previousX = x; previousY = y;
          }
          line(-r,0,r,0,'#849e8d',.8,.65);
          line(-.85*r,.12*r,0,-.55*r,'#a4c5b4',.85,.75); line(.85*r,.12*r,0,-.55*r,'#a4c5b4',.85,.75);
          line(-.13*r,-.55*r,.13*r,-.55*r,ornament.b ? '#d8eaa6' : '#849e8d',1.5,ornament.b ? .9 : .55);
          line(0,.42*r,0,1.15*r,'#c4d7cd',1.5,.85); line(-.35*r,1.15*r,.35*r,1.15*r,'#c4d7cd',1.3,.85);
          if (ornament.b && Math.sin(time * 1.15 + ornamentIndex) > .86) line(-1,-.55*r,1,-.55*r,'#e5f6b1',2);
        }
        context.restore();
      }
      if (structure.kind < 2) {
        const phase = Math.sin(time * 2.3 + structure.kind * 2);
        context.globalAlpha = phase > .65 ? 1 : .28; context.fillStyle = '#e5f6b1';
        context.beginPath(); context.arc(structure.kind === 0 ? 0 : -84, structure.kind === 0 ? -62 : -90, phase > .65 ? 1.25 : .8, 0, TAU); context.fill();
      }
      context.restore();
    }
  }
  function draw() {
    const scale = canvas.width / 240;
    ctx.setTransform(scale, 0, 0, scale, 0, 0); ctx.clearRect(0, 0, 240, 240);
    ctx.save(); ctx.beginPath(); ctx.arc(120, 120, 119, 0, TAU); ctx.clip();
    ctx.fillStyle = '#050c10'; ctx.fillRect(0, 0, 240, 240);
    const glow = ctx.createRadialGradient(120, 120, 0, 120, 120, 126);
    glow.addColorStop(0, '#0c171a'); glow.addColorStop(1, '#050a0e');
    ctx.fillStyle = glow; ctx.fillRect(0,0,240,240);
    drawStars();
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    drawStructures();
    for (const rock of game.asteroids) {
      const x = 120 + rock.x - game.camera.x, y = 120 + rock.y - game.camera.y;
      if (Math.hypot(x - 120, y - 120) > 120 + rock.radius) continue;
      ctx.save(); ctx.translate(x, y); ctx.rotate(rock.angle);
      ctx.beginPath();
      for (let i = 0; i < rock.vertices.length; i++) {
        const a = i / rock.vertices.length * TAU, r = rock.radius * rock.vertices[i];
        const vx = Math.cos(a) * r, vy = Math.sin(a) * r;
        if (i === 0) ctx.moveTo(vx, vy); else ctx.lineTo(vx, vy);
      }
      ctx.closePath(); ctx.fillStyle = '#0b1417'; ctx.fill();
      ctx.strokeStyle = rock.tier === 3 ? '#c4d7cd' : rock.tier === 2 ? '#a4c5b4' : '#d1dcba';
      ctx.lineWidth = rock.tier === 3 ? 1.15 : .95; ctx.stroke(); ctx.restore();
    }
    for (const bullet of game.bullets) {
      const x = 120 + bullet.x - game.camera.x, y = 120 + bullet.y - game.camera.y;
      ctx.beginPath(); ctx.arc(x, y, 1.05, 0, TAU);
      ctx.fillStyle = '#e5f6b1'; ctx.shadowColor = '#c7ef77'; ctx.shadowBlur = actual ? 2 : 5; ctx.fill(); ctx.shadowBlur = 0;
    }
    for (const p of game.particles) {
      const x = 120 + p.x - game.camera.x, y = 120 + p.y - game.camera.y;
      ctx.globalAlpha = Math.max(0, Math.min(1, p.life / p.maxLife));
      ctx.strokeStyle = '#d8eaa6'; ctx.lineWidth = .7;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - p.vx * .035, y - p.vy * .035); ctx.stroke();
    }
    ctx.globalAlpha = 1;
    if (game.state !== 'gameover') {
      ctx.save(); ctx.translate(120, 120); ctx.rotate(game.ship.angle);
      if (game.ship.thrust > .02 && game.state === 'playing') {
        const length = 5 + game.ship.thrust * 8 + Math.sin(game.time * 52) * 2;
        ctx.beginPath(); ctx.moveTo(-6, -3); ctx.lineTo(-7 - length, 0); ctx.lineTo(-6, 3);
        ctx.strokeStyle = '#aacb79'; ctx.lineWidth = .9; ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-5,-1.6); ctx.lineTo(-11,0); ctx.lineTo(-5,1.6);
        ctx.strokeStyle = '#eef4c0'; ctx.lineWidth = .8; ctx.stroke();
      }
      if (game.ship.invulnerable > 0 || game.invulnerable) {
        ctx.beginPath(); ctx.arc(0,0,15,0,TAU); ctx.setLineDash([2,4]);
        ctx.strokeStyle = game.invulnerable ? '#829d6266' : '#c4dda877';
        ctx.lineWidth = .65; ctx.stroke(); ctx.setLineDash([]);
      }
      shipPath(1); ctx.strokeStyle = '#f1f4dd'; ctx.lineWidth = 1.2;
      ctx.shadowColor = '#d9ecc5'; ctx.shadowBlur = actual ? 1 : 3;
      ctx.fillStyle = '#10201b'; ctx.fill(); ctx.stroke(); ctx.shadowBlur = 0;
      ctx.restore();
    }
    // The pendant view is entirely world art. Diagnostics stay outside it.
    ctx.restore(); ctx.beginPath(); ctx.arc(120,120,119,0,TAU); ctx.strokeStyle='#46605255';ctx.lineWidth=.5;ctx.stroke();
  }
  function drawGallery() {
    document.querySelectorAll('[data-structure-kind]').forEach(card => {
      const kind = Number(card.dataset.structureKind), surface = card.querySelector('canvas');
      const context = surface.getContext('2d');
      context.setTransform(1, 0, 0, 1, 0, 0); context.clearRect(0, 0, 240, 240);
      context.save(); context.beginPath(); context.arc(120,120,119,0,TAU); context.clip();
      context.fillStyle = '#050c10'; context.fillRect(0,0,240,240);
      context.lineCap = 'round'; context.lineJoin = 'round';
      const camera = { x: kind === 2 ? 152 : 0, y: 0 };
      drawStructures(context, [{ kind, x: 0, y: 0, quarter: 0, broken: 0 }], camera, 1.1);
      context.restore();
    });
  }
  function updateHud() {
    const heading = ((game.ship.angle * 180 / Math.PI + 90) % 360 + 360) % 360;
    const speed = Math.hypot(game.ship.vx, game.ship.vy);
    const strength = game.tilt.strength || 0;
    $('score-value').textContent = String(game.score).padStart(6,'0');
    $('lives-value').textContent = game.lives ? Array(game.lives).fill('△').join(' ') : '—';
    $('lives-value').setAttribute('aria-label', game.lives + ' ships remaining');
    $('heading-value').textContent = String(Math.round(heading) % 360).padStart(3,'0') + '°';
    $('speed-value').innerHTML = String(Math.round(speed)).padStart(2,'0') + ' <small>px/s</small>';
    $('distance-value').innerHTML = String(Math.round(game.distance || 0)).padStart(4,'0') + ' <small>px</small>';
    $('speed-fill').style.width = Math.min(100, speed / SimCircleAsteroids.MAX_SPEED * 100) + '%';
    $('tilt-value').textContent = strength > .08 ? Math.round(strength * 100) + '% TILT' : 'LEVEL';
    $('pad-knob').style.transform = 'translate(' + (game.tilt.x * 43) + 'px,' + (game.tilt.y * 43) + 'px)';
    const state = paused ? 'paused' : game.state;
    $('status').dataset.state = state;
    $('status-text').textContent = paused ? 'Flight paused' : demo ? 'Demo flight · shield on' : game.state === 'playing' ? (game.boostSeconds > 0 ? 'Speed boost · ' + game.boostSeconds.toFixed(1) + 's' : 'Exploring the field') : game.state === 'gameover' ? 'Flight ended' : 'Ready for launch';
    $('launch-label').textContent = demo ? 'Take the controls' : game.state === 'gameover' ? 'Fly again' : paused ? 'Resume flight' : game.state === 'playing' ? 'Flight in progress' : 'Launch flight';
    $('pause').disabled = game.state !== 'playing';
    $('pause').textContent = paused ? '▷' : 'Ⅱ'; $('pause').setAttribute('aria-label', paused ? 'Resume game' : 'Pause game');
    $('screen-message').hidden = !paused && game.state !== 'gameover';
    $('screen-message').textContent = paused ? 'PAUSED · PRESS P TO RESUME' : 'FLIGHT ENDED · ' + game.score + ' POINTS';
    $('flight-caption').textContent = demo ? 'Watch the field move. Drag to take over.' : game.state === 'gameover' ? 'A new flight is one tap away.' : game.state === 'playing' ? 'Shoot diamond gates. Slide along the silent hulls.' : 'Drag the screen or use the tilt pad to begin.';
    $('render-stat').textContent = Math.round(fps) + ' fps · browser';
  }
  function frame(timestamp) {
    const dt = lastFrame ? Math.min((timestamp - lastFrame) / 1000, .05) : 0;
    lastFrame = timestamp; elapsed += dt; frames++;
    if (elapsed > .75) { fps = frames / elapsed; frames = 0; elapsed = 0; }
    if (!paused && game.state === 'playing') {
      if (demo) { demoClock += dt; const a = -Math.PI / 2 + Math.sin(demoClock * .24) * 1.8 + demoClock * .17; game.setTilt(Math.cos(a) * .72, Math.sin(a) * .72); }
      game.step(dt);
      if (game.state === 'gameover') { clearInput(); stopDemo(); updateHud(); }
    }
    draw();
    if (timestamp - hudAt > 90) { updateHud(); hudAt = timestamp; }
    requestAnimationFrame(frame);
  }
  // Ready is deliberately still, including for reduced-motion preferences.
  window.asteroidsLab = {
    game, draw, updateHud, launch,
    showStructure(kind) { $('sector').value = String(kind); launch(false); },
    get paused() { return paused; }, get demo() { return demo; },
    setPaused(value) { paused = !!value; if (paused) clearInput(); updateHud(); draw(); },
    step(seconds) { const n = Math.ceil(seconds * 120); for(let i=0;i<n;i++)game.step(seconds/n); updateHud(); draw(); },
    get reducedMotion() { return reducedMotion.matches; }
  };
  drawGallery(); updateHud(); draw(); requestAnimationFrame(frame);
})();
