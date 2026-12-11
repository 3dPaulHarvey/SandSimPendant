'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { performance } = require('node:perf_hooks');
const { Engine } = require('../previews/screensavers/engine.js');

const STEP = 1 / 120;
const STEPS = 1800;
const ROUNDS = 7;
function make(count, policy) {
  const engine = new Engine({ seed: 0xabc123, count });
  engine.setPhysicsModel('fluid');
  engine.setSizePolicy(policy);
  // The common-size morph is a saver-to-play handoff, not a play-to-play wake.
  // Use that real transition so the two benchmark populations differ in size.
  engine.forceSaver();
  for (let i = 0; i < count; ++i) {
    const p = engine.particles[i];
    p.radius = 4 + (i * 17 % 41) / 4; // 4..14px; bounded heterogeneous handoff.
    p.vx = Math.cos(i * 2.39996323) * 70;
    p.vy = Math.sin(i * 2.39996323) * 70;
  }
  engine.wake();
  for (let i = 0; i < 120; ++i) engine.step(STEP);
  const radii = engine.particles.map(p => p.radius);
  const spread = Math.max(...radii) - Math.min(...radii);
  const rms = Math.sqrt(Array.from({ length: count }, (_, i) => (4 + (i * 17 % 41) / 4) ** 2)
    .reduce((sum, area) => sum + area, 0) / count);
  assert.equal(engine.state, 'play');
  assert.equal(engine.particles.length, count);
  if (policy === 'average') {
    assert(spread < 1e-9, 'Average policy must have uniform radii after warmup');
    assert(Math.abs(radii[0] - rms) < 1e-9, 'Uniform radius must preserve original circular area');
  } else {
    assert(spread > 8, 'Mixed policy must retain heterogeneous radii after warmup');
    radii.forEach((radius, i) => assert.equal(radius, 4 + (i * 17 % 41) / 4));
  }
  return engine;
}
function run(count, policy) {
  const engine = make(count, policy);
  const start = performance.now();
  for (let i = 0; i < STEPS; ++i) {
    // Rotate gravity slowly so this measures moving populations rather than
    // only a sleep optimization or a completely motionless pile.
    if (i % 24 === 0) {
      const phase = i * STEP * 0.7;
      engine.setGravity(Math.sin(phase), Math.cos(phase));
    }
    engine.step(STEP);
  }
  const elapsed = performance.now() - start;
  if (engine.particles.some(p => !Number.isFinite(p.x + p.y + p.radius)))
    throw new Error('non-finite particle state during benchmark');
  return elapsed * 1000 / STEPS;
}
const result = {
  runtime: process.version,
  model: 'fluid',
  scope: 'Host JavaScript mixed-radius double-density relaxation extension update time only; excludes canvas drawing, SPI, IMU, and ESP32 execution.',
  method: `${ROUNDS} alternating paired rounds, median of ${STEPS} steps at 120 Hz after 120 warmup steps; gravity rotates. Real saver-to-play handoff; post-warmup assertions verify average radii are uniform and mixed radii remain heterogeneous.`,
  cases: []
};
for (const count of [24, 60, 120]) {
  const samples = { average: [], mixed: [] };
  for (let round = 0; round < ROUNDS; ++round) {
    for (const policy of round % 2 ? ['mixed', 'average'] : ['average', 'mixed'])
      samples[policy].push(run(count, policy));
  }
  const median = values => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];
  const averageUs = median(samples.average), mixedUs = median(samples.mixed);
  result.cases.push({ count, average_us_per_step: averageUs, mixed_us_per_step: mixedUs,
    relative_difference_percent: (mixedUs / averageUs - 1) * 100,
    raw_samples_us: samples });
  console.log(`${count} dots: average ${averageUs.toFixed(2)}us; mixed ${mixedUs.toFixed(2)}us; ${(mixedUs / averageUs * 100 - 100).toFixed(1)}% difference`);
}
const artifactDir = path.resolve(__dirname, '../build/screensaver-preview');
fs.mkdirSync(artifactDir, { recursive: true });
fs.writeFileSync(path.join(artifactDir, 'preview-benchmark.json'), JSON.stringify(result, null, 2) + '\n');
