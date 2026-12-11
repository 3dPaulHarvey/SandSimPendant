'use strict';

// Browser mixed-radius DDR extension tests. These are numerical/behavioral
// checks, not an ESP32 timing claim or a substitute for hardware validation.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { Solver } = require('../previews/screensavers/fluid-solver.js');
const { Engine } = require('../previews/screensavers/engine.js');
let checks = 0, failures = 0;
function test(name, run) {
  try { run(); ++checks; console.log('PASS ' + name); }
  catch (error) { ++failures; console.error('FAIL ' + name + '\n' + error.stack); }
}
function particle(id, x, y, radius, vx = 0, vy = 0) { return { id, x, y, radius, vx, vy }; }
function clone(value) { return JSON.parse(JSON.stringify(value)); }
function random(seed = 9181) {
  return () => { seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5; return (seed >>> 0) / 4294967296; };
}
function distribution(count, seed = 7181) {
  const rand = random(seed);
  return Array.from({ length: count }, (_, i) => {
    const a = i * 2.399963229728653, r = 89 * Math.sqrt((i + .5) / count);
    return particle(i + 1, Math.cos(a) * r, Math.sin(a) * r - 4,
      i % 7 === 0 ? 2 : i % 11 === 0 ? 22 : 4 + 12 * rand());
  });
}
function verifyBounds(particles, boundary = 116) {
  for (const p of particles) {
    for (const field of ['x', 'y', 'vx', 'vy', 'radius']) assert(Number.isFinite(p[field]), `${p.id}: ${field} became nonfinite`);
    assert(Math.hypot(p.x, p.y) <= boundary - p.radius * .5 + 1e-6, `particle ${p.id} ignored its own wall radius`);
    assert(Math.hypot(p.vx, p.vy) <= 1200.001, `particle ${p.id} exceeded the firmware speed bound`);
  }
}

test('Conservative spatial neighbors match brute force for mixed radii and bin edges', () => {
  const solver = new Solver();
  for (let seed = 1; seed <= 12; ++seed) {
    const particles = distribution(120, seed * 173);
    // Include pairs on a bin edge and near a largest-smallest support threshold.
    particles[0] = particle(1, -33.1, 0, 22);
    particles[1] = particle(2, 2.8, 0, 2);
    const expected = [];
    for (let i = 0; i < particles.length; ++i) for (let j = i + 1; j < particles.length; ++j) {
      const a = particles[i], b = particles[j];
      const support = 1.5 * (a.radius + b.radius);
      if ((b.x - a.x) ** 2 + (b.y - a.y) ** 2 < support ** 2) expected.push(`${i}:${j}`);
    }
    const before = clone(particles);
    const pairs = solver.neighbors(particles);
    const actual = pairs.map(pair => `${Math.min(pair.i, pair.j)}:${Math.max(pair.i, pair.j)}`);
    assert.equal(new Set(actual).size, actual.length, 'duplicate neighbor pair');
    assert.deepEqual(actual.sort(), expected.sort());
    assert.deepEqual(particles, before, 'diagnostic query moved particles');
    for (const pair of pairs) {
      assert.equal(pair.support, 1.5 * (particles[pair.i].radius + particles[pair.j].radius));
      assert(Math.abs(pair.separation - .45 * (particles[pair.i].radius + particles[pair.j].radius)) < 1e-10);
    }
  }
});

test('Every size uses its own circular wall clearance', () => {
  const solver = new Solver({ boundaryRadius: 116, pressureScale: 0 });
  for (const radius of [2, 4, 8, 14, 22]) {
    const particles = [particle(1, 120, 0, radius, 200, 0)];
    solver.step(particles, 0, 0, 1 / 240);
    verifyBounds(particles);
    assert(Math.abs(particles[0].x - (116 - radius * .5)) < 1e-5);
    assert(particles[0].vx <= 0, 'wall contact retained outward motion');
  }
});

test('Mixed-size separation preserves area-weighted momentum and moves the small body farther', () => {
  const solver = new Solver({ boundaryRadius: 116, pressureScale: 0 });
  const particles = [particle(1, -1, 0, 4), particle(2, 1, 0, 12)];
  const oldCenter = (particles[0].x * 16 + particles[1].x * 144) / 160;
  solver.step(particles, 0, 0, 1 / 240);
  const da = -1 - particles[0].x, db = particles[1].x - 1;
  assert(da > 0 && db > 0, 'coincident contacts failed to separate');
  assert(Math.abs(da / db - 9) < 1e-6, 'contact failed inverse-area mass sharing');
  const center = (particles[0].x * 16 + particles[1].x * 144) / 160;
  assert(Math.abs(center - oldCenter) < 1e-7, 'internal correction drifted center of mass');
  assert(Math.abs(particles[0].vx * 16 + particles[1].vx * 144) < 1e-5, 'internal correction created net momentum');
});

test('Pressure changes motion beyond hard contact and remains radius dependent', () => {
  const initial = [particle(1, -7, 0, 10), particle(2, 7, 0, 10), particle(3, 0, 12, 6)];
  const pressure = clone(initial), contacts = clone(initial);
  const on = new Solver({ pressureScale: 1 }), off = new Solver({ pressureScale: 0 });
  on.step(pressure, 0, 0, 1 / 240); off.step(contacts, 0, 0, 1 / 240);
  const difference = pressure.reduce((sum, p, i) => sum + Math.hypot(p.x - contacts[i].x, p.y - contacts[i].y), 0);
  assert(difference > 1e-5, 'pressure toggle changed no forces beyond contact');
  const diagnostics = on.diagnostics(initial);
  assert(diagnostics.every(d => Number.isFinite(d.density) && Number.isFinite(d.nearDensity) && Number.isFinite(d.pressure)));
  assert(diagnostics.some(d => d.density > 0));
  const inspect = on.inspect(initial, 0);
  assert.equal(inspect.physicalRadius, 5);
  assert.equal(inspect.wallLimit, 111);
  assert.deepEqual(inspect.neighbors.slice().sort((a, b) => a - b), [1, 2]);
});

test('Small fast particles use safe substeps instead of passing through each other', () => {
  const solver = new Solver({ pressureScale: 0 });
  const particles = [particle(1, -8, 0, 2, 1000), particle(2, 8, 0, 2, -1000)];
  solver.step(particles, 0, 0, .025);
  assert(particles[0].x < particles[1].x, 'fast small particles crossed through one another');
  assert(solver.stats.substeps > 6, 'small fast bodies did not increase solver cadence');
  verifyBounds(particles);
});

test('Crowded heterogeneous fluid remains finite, bounded, and retains radii over long motion', () => {
  const solver = new Solver();
  const particles = distribution(120);
  const original = particles.map(p => p.radius);
  let cappedSamples = 0, samples = 0;
  for (let frame = 0; frame < 3600; ++frame) {
    const t = frame / 120;
    const gx = t < 12 ? Math.sin(t * .5) * .7 : 0;
    const gy = t < 12 ? Math.cos(t * .5) * .7 : 1;
    solver.step(particles, gx, gy, 1 / 120);
    if (frame % 120 === 0) {
      verifyBounds(particles);
      if (frame > 2400) for (const p of particles) { ++samples; if (Math.hypot(p.vx, p.vy) > 1100) ++cappedSamples; }
    }
  }
  assert.deepEqual(particles.map(p => p.radius), original, 'fluid solver changed the particles sizes');
  assert(cappedSamples / samples < .05, 'settled fluid repeatedly saturated the speed cap');
});

test('Fluid handoff preserves every dot and common-size blending still conserves circular area', () => {
  for (const policy of ['mixed', 'average']) {
    const engine = new Engine({ seed: 8891, count: 28, sizePolicy: policy });
    engine.setPhysicsModel('fluid').setEffect('tunnel').forceSaver();
    for (let i = 0; i < 600; ++i) engine.step(1 / 120);
    const before = engine.snapshot().particles;
    const target = Math.sqrt(before.reduce((sum, p) => sum + p.radius ** 2, 0) / before.length);
    engine.wake();
    assert.deepEqual(engine.snapshot().particles, before);
    for (let i = 0; i < 120; ++i) engine.step(1 / 120);
    assert.deepEqual(engine.particles.map(p => p.id), before.map(p => p.id));
    engine.particles.forEach((p, i) => assert(Math.abs(p.radius - (policy === 'mixed' ? before[i].radius : target)) < 1e-7));
    verifyBounds(engine.particles);
  }
});

test('Choosing mixed sizes during the common-size blend preserves the current radii', () => {
  const engine = new Engine({ seed: 8181, count: 28, sizePolicy: 'average' });
  engine.setEffect('tunnel').forceSaver();
  for (let i = 0; i < 600; ++i) engine.step(1 / 120);
  engine.wake();
  for (let i = 0; i < 18; ++i) engine.step(1 / 120);
  const before = engine.snapshot().particles;
  engine.setSizePolicy('mixed');
  assert.deepEqual(engine.snapshot().particles, before);
  for (let i = 0; i < 90; ++i) engine.step(1 / 120);
  assert.deepEqual(engine.particles.map(p => p.radius), before.map(p => p.radius));
});

const fixture = path.join(__dirname, '../build/screensaver-preview/uniform-oracle.json');
if (fs.existsSync(fixture)) test('Uniform-size browser integration agrees with the actual firmware solver over short trajectories', () => {
  const oracles = JSON.parse(fs.readFileSync(fixture, 'utf8').replace(/^\uFEFF/, '')).cases;
  let maxPosition = 0, maxVelocity = 0;
  for (const oracle of oracles) {
    const particles = clone(oracle.snapshots[0]);
    const solver = new Solver({ boundaryRadius: oracle.boundaryRadius });
    for (let frame = 1; frame < oracle.snapshots.length; ++frame) {
      solver.step(particles, oracle.gx, oracle.gy, oracle.dt);
      particles.forEach((p, i) => {
        const q = oracle.snapshots[frame][i];
        maxPosition = Math.max(maxPosition, Math.hypot(p.x - q.x, p.y - q.y));
        maxVelocity = Math.max(maxVelocity, Math.hypot(p.vx - q.vx, p.vy - q.vy));
      });
    }
  }
  console.log(`  Native oracle maximum difference: ${maxPosition.toFixed(6)} px, ${maxVelocity.toFixed(6)} px/s`);
  assert(maxPosition < .03 && maxVelocity < .75, 'uniform solver departed from firmware equations');
});
else console.log('SKIP native uniform oracle: run tests/run-screensaver-preview.ps1 with a C++ compiler to generate it.');

console.log(`${checks} mixed-fluid checks passed; ${failures} failed.`);
if (failures) process.exitCode = 1;
