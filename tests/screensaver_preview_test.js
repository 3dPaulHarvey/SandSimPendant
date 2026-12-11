'use strict';

// Local visual prototype checks. These exercise the preview model, not the
// firmware's pressure solver, IMU hardware, or ESP32 frame rate.
const assert = require('node:assert/strict');
const { Engine, EFFECTS, DEVICE_EFFECTS } = require('../previews/screensavers/engine.js');
const geometry = require('../previews/screensavers/geometric-scenes.js');
const visualizers = require('../previews/screensavers/visualizer-scenes.js');
const fish = require('../previews/screensavers/fish-scenes.js');
const illusions = require('../previews/screensavers/illusion-scenes.js');

let checks = 0;
function test(name, run) {
  run();
  ++checks;
  console.log(`PASS ${name}`);
}
function advance(engine, seconds, dt = 1 / 120) {
  const whole = Math.floor(seconds / dt);
  for (let i = 0; i < whole; ++i) engine.step(dt);
  const remainder = seconds - whole * dt;
  if (remainder > 1e-10) engine.step(remainder);
}
function visibleState(engine) {
  return engine.particles.map(({ id, x, y, vx, vy, radius, angle, angularVelocity, shape, color }) =>
    ({ id, x, y, vx, vy, radius, angle, angularVelocity, shape, color }));
}
function healthy(engine) {
  assert(engine.particles.length >= 5 && engine.particles.length <= 120);
  assert.equal(new Set(engine.particles.map(p => p.id)).size, engine.particles.length, 'duplicate particle IDs');
  for (const p of engine.particles) {
    for (const field of ['x', 'y', 'vx', 'vy', 'radius', 'angle', 'angularVelocity', 'opacity'])
      assert(Number.isFinite(p[field]), `particle ${p.id}: invalid ${field}`);
    assert(p.radius >= 1.99 && p.radius <= 22.01, `radius outside preview bounds: ${p.radius}`);
    assert(p.opacity >= -1e-5 && p.opacity <= 1.00001);
    assert(Math.abs(p.x) < 1000 && Math.abs(p.y) < 1000, 'escaped preview coordinates');
    assert(['circle', 'triangle', 'square', 'star'].includes(p.shape));
    assert(Number.isInteger(p.color) && p.color >= 0 && p.color < 5);
    if (p.shapeWeights) {
      assert(p.shapeWeights.every(w => Number.isFinite(w) && w >= -1e-5 && w <= 1.00001));
      assert(Math.abs(p.shapeWeights.reduce((sum, w) => sum + w, 0) - 1) < 1e-4);
    }
  }
}
const effectIds = Array.isArray(EFFECTS) ? EFFECTS.map(effect => effect.id) : Object.keys(EFFECTS);
assert.deepEqual([...effectIds].sort(), ['spiral', 'stack', 'tunnel', 'constellation', 'meteors', 'ocean', 'breakers', 'ripples', 'ribbons', 'breathing', 'kaleidoscope', 'equalizer', 'helix', 'vortex',
  'illusion-wheel', 'illusion-sphere', 'illusion-cube', 'illusion-weave', 'illusion-pyramid',
  'geometry-gyroscope', 'geometry-torus-knot', 'visualizer-jellyfish', 'visualizer-magnetic-storm',
  'visualizer-liquid-mirror', 'visualizer-supernova', 'fish-koi-triplet',
  'fish-manta-glide', 'fish-seahorse-waltz', 'fish-lanternfish'].sort());

test('Two approved enlarged geometric scenes preserve exact entry/wake geometry', () => {
  assert.equal(geometry.EFFECTS.length, 2);
  assert.equal(DEVICE_EFFECTS.length, 29);
  assert(DEVICE_EFFECTS.every(effect => !effect.previewOnly));
  assert.deepEqual(geometry.EFFECTS.map(effect => effect.count), [96, 108]);
  for (const effect of geometry.EFFECTS) {
    assert(!effect.previewOnly && effect.group === 'geometry');
    const engine = new Engine({ seed: 443, count: 36 });
    const start = visibleState(engine);
    const original = new Map(engine.particles.map(p => [p.id, { color: p.color, shape: p.shape }]));
    engine.setEffect(effect.id).forceSaver();
    assert.deepEqual(visibleState(engine), start);
    advance(engine, 21);
    assert.equal(engine.particles.length, effect.count);
    healthy(engine);
    for (const p of engine.particles) {
      assert(Math.hypot(p.x, p.y) + p.radius <= 110, effect.id + ' escapes the visible circle');
      if (original.has(p.id)) assert.deepEqual({ color: p.color, shape: p.shape }, original.get(p.id));
    }
    const handoff = visibleState(engine);
    engine.wake();
    assert.deepEqual(visibleState(engine), handoff);
    advance(engine, .2); healthy(engine);
  }
});

test('Geometric meshes stay smooth, bounded and distinct through long-running rotations', () => {
  const signatures = new Set();
  for (const effect of geometry.EFFECTS) {
    const shape = { shape: 'star' };
    const first = geometry.target(effect.id, 0, 0, shape);
    const later = geometry.target(effect.id, 0, 4, shape);
    assert(Math.hypot(first.x - later.x, first.y - later.y) > 1, effect.id + ' does not move');
    const points = [];
    for (const time of [0, 3, 18, 47, 120, 8 * 3600]) for (let slot = 0; slot < effect.count; slot++) {
      const a = geometry.target(effect.id, slot, time, shape);
      const b = geometry.target(effect.id, slot, time + 1 / 120, shape);
      for (const key of ['x', 'y', 'radius', 'angle', 'opacity']) assert(Number.isFinite(a[key]));
      assert(a.radius >= 4 && a.radius < 7 && a.opacity === 1 && a.shape === 'star');
      assert(Math.hypot(a.x, a.y) + a.radius < 110);
      assert(Math.hypot(a.x - b.x, a.y - b.y) < .3, effect.id + ' jumps during a turn');
      if (time === 3) points.push([a.x.toFixed(2), a.y.toFixed(2)]);
    }
    signatures.add(JSON.stringify(points));
  }
  assert.equal(signatures.size, 2);
  assert.equal(geometry.target('not-a-scene', 0, 0, { shape: 'circle' }), null);
});

test('Four approved visualizers preserve shapes, colors and exact fluid handoffs', () => {
  assert.equal(visualizers.EFFECTS.length, 4);
  assert.deepEqual(visualizers.EFFECTS.map(effect => effect.count), [108, 112, 120, 120]);
  assert.deepEqual(EFFECTS.filter(effect => effect.previewOnly), []);
  assert.equal(visualizers.target('visualizer-signal-glitch', 0, 0, { shape: 'circle' }), null);
  for (const effect of visualizers.EFFECTS) {
    assert(!effect.previewOnly && effect.group === 'visualizers');
    const engine = new Engine({ seed: 812, count: 36 });
    const entry = visibleState(engine);
    const identities = new Map(engine.particles.map(p => [p.id, { shape: p.shape, color: p.color }]));
    engine.setEffect(effect.id).forceSaver();
    assert.deepEqual(visibleState(engine), entry);
    advance(engine, 24);
    healthy(engine);
    assert.equal(engine.particles.length, effect.count);
    for (const p of engine.particles) {
      assert(Math.hypot(p.x, p.y) + p.radius < 115, effect.id + ' clips the circular screen');
      if (identities.has(p.id)) assert.deepEqual({ shape: p.shape, color: p.color }, identities.get(p.id));
    }
    const current = visibleState(engine);
    engine.wake();
    assert.deepEqual(visibleState(engine), current);
    advance(engine, .2); healthy(engine);
  }
});

test('Approved visualizer motion stays continuous and inside the screen through eight hours', () => {
  const signatures = new Set(), shape = { shape: 'triangle' };
  for (const effect of visualizers.EFFECTS) {
    const points = [];
    let motion = 0;
    for (const time of [0, 3, 18, 47, 120, 8 * 3600]) for (let slot = 0; slot < effect.count; slot++) {
      const a = visualizers.target(effect.id, slot, time, shape);
      const b = visualizers.target(effect.id, slot, time + 1 / 120, shape);
      for (const key of ['x', 'y', 'radius', 'angle', 'opacity']) assert(Number.isFinite(a[key]));
      assert(a.shape === 'triangle' && a.radius >= 3 && a.radius < 6);
      assert(a.opacity >= .24 && a.opacity <= 1);
      assert(Math.hypot(a.x, a.y) + a.radius < 115, effect.id + ' escaped after ' + time + 's');
      assert(Math.hypot(a.x - b.x, a.y - b.y) < .8, effect.id + ' teleported');
      const later = visualizers.target(effect.id, slot, time + 4, shape);
      motion += Math.hypot(a.x - later.x, a.y - later.y);
      if (time === 3) points.push([a.x.toFixed(2), a.y.toFixed(2)]);
    }
    assert(motion / (effect.count * 6) > 4, effect.id + ' has little visible movement over four seconds');
    signatures.add(JSON.stringify(points));
  }
  assert.equal(signatures.size, 4);
  assert.equal(visualizers.target('not-a-scene', 0, 0, shape), null);
});

test('Jellyfish has a pulsing bell above six separately waving tendrils', () => {
  const shape = { shape: 'circle' }, id = 'visualizer-jellyfish';
  const bell = Array.from({ length: 36 }, (_, i) => visualizers.target(id, i, 0, shape));
  const tips = Array.from({ length: 6 }, (_, i) => visualizers.target(id, 36 + i * 12 + 11, 0, shape));
  assert(Math.max(...bell.map(p => p.y)) < Math.min(...tips.map(p => p.y)) - 60);
  assert(new Set(tips.map(p => p.x.toFixed(1))).size === 6);
  const before = visualizers.target(id, 0, 0, shape), after = visualizers.target(id, 0, 2, shape);
  assert(Math.abs(Math.hypot(before.x, before.y) - Math.hypot(after.x, after.y)) > 2);
});

test('Magnetic fields fan between poles while liquid mirror retains bilateral symmetry', () => {
  const shape = { shape: 'star' };
  const magnetic = Array.from({ length: 7 }, (_, i) => visualizers.target('visualizer-magnetic-storm', i * 16 + 7, 0, shape));
  assert(Math.max(...magnetic.map(p => p.y)) - Math.min(...magnetic.map(p => p.y)) > 100);
  for (const time of [0, 7, 71]) for (let pair = 0; pair < 60; pair++) {
    const a = visualizers.target('visualizer-liquid-mirror', pair * 2, time, shape);
    const b = visualizers.target('visualizer-liquid-mirror', pair * 2 + 1, time, shape);
    const c = Math.cos(a.angle), s = Math.sin(a.angle);
    assert(Math.abs((a.x + b.x) * c + (a.y + b.y) * s) < 1e-10);
    assert(Math.abs(-(a.x - b.x) * s + (a.y - b.y) * c) < 1e-10);
  }
});

test('Supernova pulses along ordered radial jets', () => {
  const shape = { shape: 'square' };
  for (let arm = 0; arm < 10; arm++) {
    let previous = 0;
    for (let slot = 0; slot < 12; slot++) {
      const p = visualizers.target('visualizer-supernova', arm * 12 + slot, 4, shape);
      const r = Math.hypot(p.x, p.y);
      assert(r > previous + 4); previous = r;
      if (!slot) assert(r < 20);
    }
    assert(previous > 92);
  }
});

test('Four approved fish preserve every shape and exact fluid picture within the 120-dot capacity', () => {
  assert.equal(fish.EFFECTS.length, 4);
  assert.deepEqual(fish.EFFECTS.map(effect => effect.count), [120, 98, 63, 65]);
  assert(fish.EFFECTS.every(effect => !effect.previewOnly && effect.group === 'fish'));
  assert(fish.EFFECTS.every(effect => DEVICE_EFFECTS.some(device => device.id === effect.id)));
  assert.equal(fish.target('fish-koi-duet', 0, 0, { shape: 'circle' }), null);
  assert.equal(fish.target('fish-silver-shoal', 0, 0, { shape: 'circle' }), null);
  const visual = engine => engine.particles.map(p => ({ id: p.id, x: p.x, y: p.y, radius: p.radius,
    angle: p.angle, opacity: p.opacity, shape: p.shape, color: p.color, weights: p.shapeWeights }));
  for (const effect of fish.EFFECTS) for (const shape of ['circle', 'triangle', 'square', 'star']) {
    const engine = new Engine({ seed: 531, count: 36 });
    for (const p of engine.particles) {
      p.shape = shape;
      p.shapeWeights = ['circle', 'triangle', 'square', 'star'].map(item => item === shape ? 1 : 0);
    }
    const identities = new Map(engine.particles.map(p => [p.id, { shape: p.shape, color: p.color }]));
    const entry = visual(engine);
    engine.setEffect(effect.id).forceSaver();
    assert.deepEqual(visual(engine), entry);
    advance(engine, 30); healthy(engine);
    assert.equal(engine.particles.length, effect.count);
    for (const p of engine.particles) {
      assert.equal(p.shape, shape);
      assert(Math.hypot(p.x, p.y) + p.radius < 115);
      if (identities.has(p.id)) assert.deepEqual({ shape: p.shape, color: p.color }, identities.get(p.id));
    }
    const picture = visual(engine);
    engine.wake(); assert.deepEqual(visual(engine), picture);
    advance(engine, .15); healthy(engine);
  }
});

test('Fish silhouettes move visibly without teleporting or clipping through eight hours', () => {
  const signatures = new Set(), shape = { shape: 'star' };
  for (const effect of fish.EFFECTS) {
    let motion = 0;
    const times = [0, 3, 18, 47, 120, 3600, 8 * 3600];
    for (const time of times) for (let slot = 0; slot < effect.count; slot++) {
      const a = fish.target(effect.id, slot, time, shape);
      const b = fish.target(effect.id, slot, time + 1 / 120, shape);
      const later = fish.target(effect.id, slot, time + 4, shape);
      for (const key of ['x', 'y', 'radius', 'angle', 'opacity']) assert(Number.isFinite(a[key]));
      assert(a.shape === 'star' && a.radius >= 2.3 && a.radius <= 7);
      assert(a.opacity >= .5 && a.opacity <= 1);
      assert(Math.hypot(a.x, a.y) + a.radius < 115, effect.id + ' clips the round screen');
      assert(Math.hypot(a.x - b.x, a.y - b.y) < .5, effect.id + ' has a motion discontinuity');
      motion += Math.hypot(a.x - later.x, a.y - later.y);
    }
    assert(motion / (times.length * effect.count) > 4, effect.id + ' needs visible movement');
    signatures.add(JSON.stringify(Array.from({ length: effect.count }, (_, slot) => {
      const p = fish.target(effect.id, slot, 3, shape); return [p.x.toFixed(2), p.y.toFixed(2)];
    })));
  }
  assert.equal(signatures.size, 4);
  assert.equal(fish.target('not-a-scene', 0, 0, shape), null);
});

test('Koi triplet keeps three complete original-size fish spaced evenly around the same pond', () => {
  const shape = { shape: 'circle' };
  const center = points => ({ x: points.reduce((sum, p) => sum + p.x, 0) / points.length,
    y: points.reduce((sum, p) => sum + p.y, 0) / points.length });
  for (const time of [0, 7, 24, 93]) {
    const koi = [0, 1, 2].map(which => Array.from({ length: 40 }, (_, i) => fish.target('fish-koi-triplet', which * 40 + i, time, shape)));
    const centers = koi.map(center);
    for (let a = 0; a < 3; a++) for (let b = a + 1; b < 3; b++)
      assert(Math.hypot(centers[a].x - centers[b].x, centers[a].y - centers[b].y) > 80);
    for (let which = 0; which < 3; which++) {
      const points = koi[which], orbit = time * .14 + which * Math.PI * 2 / 3;
      const heading = orbit + Math.PI * .5;
      const cx = 52 * Math.cos(orbit), cy = 52 * Math.sin(orbit);
      const local = points.map(p => ({
        x: (p.x - cx) * Math.cos(heading) + (p.y - cy) * Math.sin(heading),
        y: -(p.x - cx) * Math.sin(heading) + (p.y - cy) * Math.cos(heading)
      }));
      // Sampling is lighter, but the original geometry and dot sizes remain.
      assert(Math.abs(local[0].x - 31) < 1e-10 && Math.abs(local[0].y) < 1e-10);
      assert(Math.abs(Math.max(...local.map(p => p.x)) - Math.min(...local.map(p => p.x)) - 69) < 1e-10);
      assert.deepEqual(points.map(p => p.radius), [...Array(32).fill(3.9), ...Array(4).fill(3.5), 3.2, 3.2, 3.4, 3.4]);
      assert(Math.abs(local[36].x - 20) < 1e-10 && Math.abs(local[37].x - 20) < 1e-10);
      assert(Math.abs(local[38].x + 2) < 1e-10 && Math.abs(local[39].x + 2) < 1e-10);
      const extent = Math.hypot(Math.max(...points.map(p => p.x)) - Math.min(...points.map(p => p.x)),
        Math.max(...points.map(p => p.y)) - Math.min(...points.map(p => p.y)));
      assert(extent > 60, 'each koi needs a full body and tail');
    }
  }
});

test('Manta has broad flapping wings and a narrow tail; seahorse retains its curl and snout', () => {
  const shape = { shape: 'triangle' };
  const manta = Array.from({ length: 98 }, (_, i) => fish.target('fish-manta-glide', i, 0, shape));
  assert(Math.max(...manta.map(p => p.x)) - Math.min(...manta.map(p => p.x)) > 155);
  const tail = manta.slice(80, 96);
  assert(tail[15].y > 95 && Math.abs(tail[15].x) < 11);
  assert(tail[15].y - tail[0].y > 59);
  const laterWing = Array.from({ length: 56 }, (_, i) => fish.target('fish-manta-glide', i, 3, shape));
  assert(Math.max(...laterWing.map(p => p.x)) - Math.min(...laterWing.map(p => p.x)) < 145);
  const horse = Array.from({ length: 63 }, (_, i) => fish.target('fish-seahorse-waltz', i, 0, shape));
  const curl = horse.slice(32, 50), head = horse.slice(0, 32);
  assert(Math.max(...curl.map(p => p.y)) - Math.min(...curl.map(p => p.y)) > 40);
  assert(Math.max(...curl.map(p => p.x)) - Math.min(...curl.map(p => p.x)) > 40);
  const eye = horse[62];
  const snout = head.filter(p => p.y < -40).map(p =>
    (p.x - eye.x) * Math.cos(eye.angle) + (p.y - eye.y) * Math.sin(eye.angle));
  assert(eye.y < -55 && Math.max(...snout) > 25, 'seahorse keeps its eye behind a long snout');
});

test('Lanternfish keeps a separate eye, forked tail and a softly pulsing lure', () => {
  const shape = { shape: 'square' }, id = 'fish-lanternfish';
  const eye = fish.target(id, 36, 0, shape), lamp = fish.target(id, 64, 0, shape);
  assert(Math.hypot(eye.x - lamp.x, eye.y - lamp.y) > 65);
  const outline = Array.from({ length: 30 }, (_, i) => fish.target(id, i, 0, shape));
  assert(Math.min(...outline.map(p => p.x)) < -65 && Math.max(...outline.map(p => p.x)) > 55);
  const glow = [0, 2, 5, 7].map(time => fish.target(id, 64, time, shape).opacity);
  assert(Math.max(...glow) - Math.min(...glow) > .35);
});

test('Chunky seahorse and lanternfish use one-third fewer dots with substantially larger body dots', () => {
  const shape = { shape: 'circle' };
  for (const [id, previousCount, outlineCount, bodyRadius] of [
    ['fish-seahorse-waltz', 98, 32, 6.5], ['fish-lanternfish', 104, 30, 6.6]
  ]) {
    const effect = fish.EFFECTS.find(effect => effect.id === id);
    assert(effect.count < previousCount * .67, id + ' should use visibly fewer dots');
    const points = Array.from({ length: effect.count }, (_, slot) => fish.target(id, slot, 0, shape));
    assert(points.slice(0, outlineCount).every(p => p.radius === bodyRadius && p.radius > 4.5 * 1.4));
    assert(points.reduce((sum, p) => sum + p.radius, 0) / points.length > 5.7,
      id + ' should remain chunky beyond its main outline');
  }
});

test('Seahorse and lanternfish swim visibly with active fins and unchanged body dimensions', () => {
  const span = values => Math.max(...values) - Math.min(...values);
  const shape = { shape: 'circle' };
  for (const id of ['fish-seahorse-waltz', 'fish-lanternfish']) {
    const horse = id === 'fish-seahorse-waltz', count = horse ? 63 : 65;
    const eyeX = [], eyeY = [], heading = [], fin = [], tail = [], lure = [];
    let baseline;
    for (let time = 0; time <= 30; time += .125) {
      const points = Array.from({ length: count }, (_, slot) => fish.target(id, slot, time, shape));
      const eye = points[horse ? 62 : 36], c = Math.cos(eye.angle), s = Math.sin(eye.angle);
      eyeX.push(eye.x); eyeY.push(eye.y); heading.push(eye.angle);
      // Removing the swim translation and tilt isolates articulation from drift.
      const local = points.map(p => ({ x: (p.x - eye.x) * c + (p.y - eye.y) * s,
        y: -(p.x - eye.x) * s + (p.y - eye.y) * c }));
      const body = local.slice(0, horse ? 32 : 30).map(p => horse ? p.y : p.x);
      baseline ??= body;
      assert(body.every((value, i) => Math.abs(value - baseline[i]) < 1e-10), id + ' changed body size');
      assert(points.slice(0, horse ? 32 : 30).every(p => p.radius === (horse ? 6.5 : 6.6)));
      if (horse) {
        fin.push(local[53].x);
        tail.push(span(local.slice(32, 50).map(p => p.y)));
      } else {
        fin.push(local[39].y); tail.push(local[13].y); lure.push(local[64].x);
      }
    }
    assert(span(eyeX) > (horse ? 45 : 24), id + ' needs a visible sideways swim');
    assert(span(eyeY) > 25, id + ' needs a visible rise and fall');
    assert(span(heading) > (horse ? .45 : .34), id + ' needs visible rocking');
    assert(span(fin) > (horse ? 16 : 9), id + ' fin should paddle independently');
    assert(span(tail) > 12, id + ' tail should visibly articulate');
    if (!horse) assert(span(lure) > 17, 'lantern should swing independently of the fish');
  }
});

test('Livelier seahorse and lanternfish stay inside the rim throughout a dense eight-hour sweep', () => {
  const shape = { shape: 'star' };
  for (const effect of fish.EFFECTS.filter(e => ['fish-seahorse-waltz', 'fish-lanternfish'].includes(e.id))) {
    let outermost = 0;
    for (let time = 0; time <= 8 * 3600; time += .25) for (let slot = 0; slot < effect.count; slot++) {
      const p = fish.target(effect.id, slot, time, shape);
      outermost = Math.max(outermost, Math.hypot(p.x, p.y) + p.radius);
    }
    assert(outermost < 116, effect.id + ' clips the rim during its swimming cycle: ' + outermost);
  }
});

test('The cube makes a complete slow revolution with unchanged depth-neutral dots', () => {
  const period = 2 * Math.PI / .14, shape = { shape: 'triangle' };
  for (let slot = 0; slot < 68; slot++) {
    const a = illusions.target('illusion-cube', slot, 0, shape);
    const b = illusions.target('illusion-cube', slot, period, shape);
    assert(Math.hypot(a.x - b.x, a.y - b.y) < 1e-10);
    assert(a.radius === 6 && b.radius === 6 && a.opacity === 1 && b.opacity === 1);
    assert(a.shape === 'triangle' && b.shape === 'triangle');
  }
  const start = illusions.target('illusion-cube', 0, 0, shape);
  const halfway = illusions.target('illusion-cube', 0, period / 2, shape);
  assert(Math.abs(start.x + halfway.x) < 1e-10 && Math.abs(start.x - halfway.x) > 100);
});

test('Isometric weave visibly bends and rocks while retaining its dots through hours of motion', () => {
  const shape = { shape: 'square' }, id = 'illusion-weave';
  let travel = 0, visiblyMoving = 0;
  for (let slot = 0; slot < 98; slot++) {
    const a = illusions.target(id, slot, 2, shape), b = illusions.target(id, slot, 6, shape);
    const distance = Math.hypot(a.x - b.x, a.y - b.y);
    travel += distance; if (distance > 6) visiblyMoving++;
    assert(a.radius === b.radius && a.opacity === 1 && b.opacity === 1);
    assert(a.shape === 'square' && b.shape === 'square');
  }
  assert(travel / 98 > 7 && visiblyMoving > 60, 'weave motion is too subtle at pendant size');
  // A traveling wave changes the junction relationships, not only translation.
  const gap = time => {
    const a = illusions.target(id, 0, time, shape), b = illusions.target(id, 4, time, shape);
    return Math.hypot(a.x - b.x, a.y - b.y);
  };
  assert(Math.abs(gap(2) - gap(6)) > 1);
  for (const time of [0, 2, 6, 24, 60, 179, 8 * 3600]) for (let slot = 0; slot < 98; slot++) {
    const a = illusions.target(id, slot, time, shape), b = illusions.target(id, slot, time + 1 / 60, shape);
    assert(Math.hypot(a.x, a.y) + a.radius < 114, 'flowing weave clips the circular screen');
    assert(Math.hypot(a.x - b.x, a.y - b.y) < .35, 'flowing weave jumps');
    assert(Math.abs(a.angle - b.angle) < .002);
  }
  const engine = new Engine({ seed: 617, count: 98 });
  engine.setEffect(id).forceSaver(); advance(engine, 24);
  const identities = engine.particles.map(p => [p.id, p.shape, p.color, p.radius]);
  advance(engine, 4);
  assert.deepEqual(engine.particles.map(p => [p.id, p.shape, p.color, p.radius]), identities);
  const handoff = visibleState(engine);
  engine.wake(); assert.deepEqual(visibleState(engine), handoff);
});

test('Optical device scenes keep entry geometry, remain bounded, and return current dots to fluid', () => {
  const experiments = EFFECTS.filter(effect => effect.group === 'illusions');
  assert.equal(experiments.length, 5);
  assert.equal(EFFECTS.filter(effect => !effect.previewOnly).length, 29);
  for (const effect of experiments) {
    assert.equal(effect.previewOnly, false);
    assert(effect.count >= 5 && effect.count <= 120);
    const engine = new Engine({ seed: 813, count: 36 });
    const before = visibleState(engine);
    const original = new Map(engine.particles.map(p => [p.id, { color: p.color, shape: p.shape }]));
    engine.setEffect(effect.id).forceSaver();
    assert.deepEqual(visibleState(engine), before, effect.id + ' changed dots on entry');
    advance(engine, 20);
    assert.equal(engine.effect, effect.id);
    assert.equal(engine.particles.length, effect.count);
    healthy(engine);
    for (const p of engine.particles) {
      assert(Math.hypot(p.x, p.y) <= engine.screenRadius - p.radius * .52 + 1e-6);
      if (original.has(p.id)) assert.deepEqual({ color: p.color, shape: p.shape }, original.get(p.id));
    }
    const current = visibleState(engine);
    engine.wake();
    assert.deepEqual(visibleState(engine), current, effect.id + ' changed dots on wake');
    advance(engine, .3);
    healthy(engine);
  }
});

test('Ambiguous depth scenes keep dots at a common size and opacity without depth shading', () => {
  for (const id of ['illusion-sphere', 'illusion-cube', 'illusion-pyramid']) {
    const count = EFFECTS.find(effect => effect.id === id).count;
    const engine = new Engine({ seed: 814, count });
    engine.setEffect(id).forceSaver();
    advance(engine, 2);
    const radius = engine.particles[0].radius;
    for (let frame = 0; frame < 120; ++frame) {
      engine.step(1 / 60);
      for (const p of engine.particles) {
        assert(Math.abs(p.radius - radius) < 1e-6, id + ' introduced a depth size cue');
        assert.equal(p.opacity, 1, id + ' introduced a depth brightness cue');
      }
    }
  }
});

test('The rolling wheel is made from distinct dots moving on fixed straight lines', () => {
  const count = EFFECTS.find(effect => effect.id === 'illusion-wheel').count;
  const engine = new Engine({ seed: 815, count });
  engine.setEffect('illusion-wheel').forceSaver();
  advance(engine, 2);
  const before = engine.particles.map(p => ({ id: p.id, x: p.x, y: p.y }));
  assert.equal(new Set(before.map(p => p.x.toFixed(4) + ',' + p.y.toFixed(4))).size, count);
  let moving = 0;
  advance(engine, .4);
  for (let i = 0; i < count; ++i) {
    const a = before[i], b = engine.particles[i];
    assert.equal(a.id, b.id);
    assert(Math.abs(a.x * b.y - a.y * b.x) < .001, 'dot left its radial straight line');
    if (Math.hypot(a.x - b.x, a.y - b.y) > 1) moving++;
  }
  assert(moving > count * .6);
});

test('Spinning pyramid continues through both sides of its turn while retaining its apex', () => {
  const count = EFFECTS.find(effect => effect.id === 'illusion-pyramid').count;
  const engine = new Engine({ seed: 816, count });
  engine.setEffect('illusion-pyramid').forceSaver();
  advance(engine, 2);
  const apex = { x: engine.particles[0].x, y: engine.particles[0].y };
  let minBaseX = Infinity, maxBaseX = -Infinity;
  for (let frame = 0; frame < 1800; ++frame) {
    engine.step(1 / 60);
    const tip = engine.particles[0], corner = engine.particles[1];
    assert(Math.hypot(tip.x - apex.x, tip.y - apex.y) < 1e-6, 'apex wandered from the spin axis');
    minBaseX = Math.min(minBaseX, corner.x);
    maxBaseX = Math.max(maxBaseX, corner.x);
    if (frame % 60 === 0) healthy(engine);
  }
  assert(minBaseX < -40 && maxBaseX > 40, 'pyramid only rocks instead of spinning across the axis');
});

test('Three seconds of rest are required; movement cancels and rest must restart', () => {
  const engine = new Engine({ seed: 11, count: 28 });
  engine.setResting(true);
  advance(engine, 2.8);
  assert.notEqual(engine.state, 'saver');
  assert(engine.restProgress > 0.8);
  engine.wake();
  assert.equal(engine.state, 'play');
  assert.equal(engine.restProgress, 0);
  engine.setResting(true);
  advance(engine, 2.8);
  assert.notEqual(engine.state, 'saver');
  advance(engine, 0.3);
  assert.equal(engine.state, 'saver');
});

test('A tilted but stable device can sleep, with down following the resting pile', () => {
  const engine = new Engine({ seed: 12, count: 24 });
  engine.setGravity(1, 0);
  engine.setResting(true);
  advance(engine, 3.2);
  assert.equal(engine.state, 'saver');
  assert(engine.down.x > 0.7, `expected rightward settled down, got ${JSON.stringify(engine.down)}`);
  assert(Math.abs(Math.hypot(engine.down.x, engine.down.y) - 1) < 1e-5);
});

test('Timed rest chooses once at random, loops until wake, and manual previews stay selected', () => {
  const engine = new Engine({ seed: 123, count: 28 });
  const realRandom = engine.random.bind(engine);
  let draws = 0;
  engine.random = () => { draws++; return .999; };
  engine.setEffect('constellation').forceSaver();
  assert.equal(engine.effect, 'constellation'); assert.equal(draws, 0);
  engine.wake().setResting(true); advance(engine, 3);
  assert.equal(draws, 1); assert.equal(engine.effect, DEVICE_EFFECTS[DEVICE_EFFECTS.length - 1].id);
  engine.random = realRandom;
  const chosen = engine.effect;
  for (let second = 0; second < 60; ++second) {
    advance(engine, 1); assert.equal(engine.effect, chosen); assert.equal(engine.state, 'saver');
  }
  draws = 0; engine.random = () => { draws++; return .001; };
  engine.wake().setResting(true); advance(engine, 3);
  assert.equal(draws, 1); assert.equal(engine.effect, effectIds[0]);
});

test('Automatic rest can choose every approved scene including the four selected fish', () => {
  assert.equal(EFFECTS.length, 29);
  assert.deepEqual(EFFECTS, DEVICE_EFFECTS);
  const engine = new Engine({ seed: 445, count: 5 });
  for (let pick = 0; pick < DEVICE_EFFECTS.length; pick++) {
    engine.random = () => (pick + .5) / DEVICE_EFFECTS.length;
    engine.setEffect('fish-lanternfish').forceSaver();
    assert.equal(engine.effect, 'fish-lanternfish');
    engine.wake().setResting(true); advance(engine, 3);
    assert.equal(engine.effect, DEVICE_EFFECTS[pick].id);
    assert(!EFFECTS.find(effect => effect.id === engine.effect).previewOnly);
  }
});

test('Giant star forms one centered five-point outline spanning most of the screen', () => {
  const engine = new Engine({ seed: 124, count: 40 });
  engine.setEffect('constellation').forceSaver(); advance(engine, 8);
  const radii = engine.particles.map(p => Math.hypot(p.x, p.y));
  assert.equal(engine.particles.length, 40);
  assert.equal(radii.filter(r => r > 85).length, 5, 'expected five large outer tips');
  const centerX = engine.particles.reduce((sum, p) => sum + p.x, 0) / 40;
  const centerY = engine.particles.reduce((sum, p) => sum + p.y, 0) / 40;
  assert(Math.hypot(centerX, centerY) < 1e-6, 'star outline is not centered');
});

test('Traveling breakers flow left to right and fade at the recycle edges', () => {
  const engine = new Engine({ seed: 125, count: 45 });
  engine.setEffect('breakers').forceSaver(); advance(engine, 2);
  const before = engine.particles.filter(p => p.opacity > .9 && p.x < -20).map(p => ({ id: p.id, x: p.x }));
  assert(before.length > 5);
  advance(engine, .2);
  for (const old of before) assert(engine.particles.find(p => p.id === old.id).x > old.x + 2);
  advance(engine, 30);
  assert(engine.particles.some(p => p.opacity < .15), 'no dots fade around the recycle edge');
  assert(engine.particles.some(p => p.opacity > .9), 'wave line is never fully visible');
  assert.equal(engine.effect, 'breakers'); healthy(engine);
});

test('Entering a saver uses the current particles without teleporting them', () => {
  const engine = new Engine({ seed: 13, count: 28 });
  advance(engine, 0.8);
  const before = visibleState(engine);
  engine.forceSaver();
  assert.equal(engine.state, 'saver');
  assert.deepEqual(visibleState(engine), before);
  advance(engine, 0.02);
  for (let i = 0; i < before.length; ++i)
    assert(Math.hypot(engine.particles[i].x - before[i].x, engine.particles[i].y - before[i].y) < 15,
      'first animation step jumps across the display');
});

test('Every effect stays finite and bounded, and wakes from exactly its current picture', () => {
  for (const effect of effectIds) {
    const engine = new Engine({ seed: 140, count: 28 });
    engine.setEffect(effect);
    engine.setSizePolicy('mixed');
    engine.forceSaver();
    for (let second = 0; second < 45; ++second) {
      advance(engine, 1);
      healthy(engine);
    }
    const before = visibleState(engine);
    engine.wake();
    assert.equal(engine.state, 'play');
    assert.deepEqual(visibleState(engine), before, `${effect} reset the population on wake`);
    advance(engine, 1);
    healthy(engine);
    assert.deepEqual(engine.particles.map(p => p.id), before.map(p => p.id));
    for (let i = 0; i < before.length; ++i)
      assert(Math.abs(engine.particles[i].radius - before[i].radius) < 1e-6, 'mixed-size wake resized a dot');
  }
});

test('Average-size wake blends to an area-preserving mean without moving dots at the handoff', () => {
  const engine = new Engine({ seed: 15, count: 28 });
  engine.setEffect('tunnel');
  engine.setSizePolicy('average');
  engine.forceSaver();
  advance(engine, 5);
  const before = visibleState(engine);
  const mean = Math.sqrt(before.reduce((sum, p) => sum + p.radius * p.radius, 0) / before.length);
  assert(Math.max(...before.map(p => p.radius)) - Math.min(...before.map(p => p.radius)) > 2);
  engine.wake();
  assert.deepEqual(visibleState(engine), before);
  advance(engine, 0.15);
  assert(engine.particles.some(p => Math.abs(p.radius - mean) > 1e-3), 'average size snapped in one step');
  advance(engine, 0.5);
  for (const p of engine.particles) assert(Math.abs(p.radius - mean) < 1e-5);
  assert.deepEqual(engine.particles.map(p => p.id), before.map(p => p.id));
  healthy(engine);
});

test('Tunnel has perspective depth and retains its current population on pickup', () => {
  const engine = new Engine({ seed: 16, count: 24 });
  const initialIds = new Set(engine.particles.map(p => p.id));
  engine.setEffect('tunnel');
  engine.forceSaver();
  advance(engine, 12);
  healthy(engine);
  const radii = engine.particles.map(p => p.radius);
  assert(Math.max(...radii) / Math.min(...radii) > 2, 'perspective sizes are not distinct');
  const added = engine.particles.filter(p => !initialIds.has(p.id)).map(p => p.id);
  assert(added.length > 0, 'tunnel never introduced new dots');
  const before = visibleState(engine);
  engine.wake();
  assert.deepEqual(visibleState(engine), before);
  assert(added.every(id => engine.particles.some(p => p.id === id)), 'new saver dots were discarded on wake');
});

test('Effect switches do not replace or teleport the current dots', () => {
  const engine = new Engine({ seed: 17, count: 28 });
  engine.forceSaver();
  for (let cycle = 0; cycle < 3; ++cycle) for (const effect of effectIds) {
    const before = visibleState(engine);
    engine.setEffect(effect);
    assert.deepEqual(visibleState(engine), before);
    advance(engine, 2.3);
    healthy(engine);
  }
});

test('Falling blocks use a captured sideways down direction and accumulate', () => {
  const engine = new Engine({ seed: 18, count: 24 });
  engine.setEffect('stack');
  engine.setGravity(1, 0);
  engine.setResting(true);
  advance(engine, 3.2);
  assert.equal(engine.state, 'saver');
  // Automatic rest chooses randomly; manually preview stacking on its captured down.
  engine.setEffect('stack');
  const down = { ...engine.down };
  let seenFalling = false;
  for (let frame = 0; frame < 1200; ++frame) {
    engine.step(1 / 120);
    if (engine.particles.some(p => p.vx * down.x + p.vy * down.y > 15)) seenFalling = true;
  }
  healthy(engine);
  assert(seenFalling, 'blocks never fall along the captured direction');
  const stacked = engine.particles.filter(p => p.x * down.x + p.y * down.y > 15 &&
    Math.hypot(p.vx, p.vy) < 30);
  assert(stacked.length >= 3, 'blocks did not accumulate toward captured down');
});

test('Identical seeds and inputs remain deterministic', () => {
  const a = new Engine({ seed: 19, count: 32 }), b = new Engine({ seed: 19, count: 32 });
  for (const effect of effectIds) {
    a.setEffect(effect); b.setEffect(effect);
    a.forceSaver(); b.forceSaver();
    advance(a, 1.25); advance(b, 1.25);
    assert.deepEqual(visibleState(a), visibleState(b));
    a.wake(); b.wake();
    advance(a, 0.5); advance(b, 0.5);
    assert.deepEqual(visibleState(a), visibleState(b));
  }
});

test('All non-stack effects keep every shape, including newly introduced dots', () => {
  for (const effect of effectIds.filter(id => id !== 'stack')) {
    for (const shape of ['circle', 'triangle', 'square', 'star']) {
      const engine = new Engine({ seed: 71, count: 12 });
      const shapeIndex = ['circle', 'triangle', 'square', 'star'].indexOf(shape);
      for (const p of engine.particles) {
        p.shape = shape; p.shapeWeights = [0, 0, 0, 0]; p.shapeWeights[shapeIndex] = 1;
      }
      engine.setEffect(effect).forceSaver(); advance(engine, 8);
      assert(engine.particles.length > 12, 'scene should introduce some dots');
      for (const p of engine.particles) {
        assert.equal(p.shape, shape, effect + ' changed the selected shape');
        assert.equal(p.shapeWeights[shapeIndex], 1);
      }
    }
  }
});

test('New saver dots get varied random palette colors without recoloring existing dots', () => {
  const engine = new Engine({ seed: 731, count: 12 });
  const original = new Set(engine.particles.map(p => p.id));
  for (const p of engine.particles) p.color = 0;
  engine.setEffect('kaleidoscope').forceSaver(); advance(engine, 12);
  for (const p of engine.particles.filter(p => original.has(p.id))) assert.equal(p.color, 0);
  const newColors = engine.particles.filter(p => !original.has(p.id)).map(p => p.color);
  assert(newColors.length > 20);
  assert(new Set(newColors).size >= 4, 'new dots copied one old color instead of drawing varied colors');
});

test('Wave loom doubles its dot radius while enlarged star and meteor sizes remain intact', () => {
  const engine = new Engine({ seed: 73, count: 28 });
  for (const effect of ['ribbons', 'constellation', 'meteors']) {
    engine.setEffect(effect).forceSaver(); advance(engine, 2.5);
    for (const p of engine.particles) {
      const t = engine._saverTime, i = p._slot;
      const expected = effect === 'ribbons' ? 2 * (5.3 + 1.3 * Math.cos(Math.floor(i / 3) * Math.PI * 2 / 15 + t * .46))
        : effect === 'constellation' ? 3 * (3.5 + 1.3 * Math.sin(t * 1.7 + i * 2.399963229728653))
        : 2.5 * Math.max(2, 8 - (i % 8) * .75);
      // Newly arriving dots still ease from a small birth radius.
      if (t - engine._starts.get(p.id).at >= 1.2) assert(Math.abs(p.radius - expected) < 1e-6);
    }
  }
});

test('Automatic collision-circle pulse fades in and out with long quiet intervals', () => {
  const engine = new Engine({ seed: 72, count: 20 }); engine.forceSaver();
  advance(engine, 6); assert.equal(engine.saverOverlayAlpha(), 0);
  advance(engine, 1.75); const rising = engine.saverOverlayAlpha();
  assert(rising > 0 && rising < 112 / 255);
  advance(engine, 1.75); assert(Math.abs(engine.saverOverlayAlpha() - 112 / 255) < 1e-6);
  advance(engine, 2.5); assert(engine.saverOverlayAlpha() > 0 && engine.saverOverlayAlpha() < 112 / 255);
  advance(engine, 1.5); assert.equal(engine.saverOverlayAlpha(), 0);
});

console.log(`All ${checks} screensaver preview checks passed.`);
