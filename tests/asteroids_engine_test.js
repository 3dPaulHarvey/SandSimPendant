'use strict';

// Browser gameplay checks. These do not measure ESP32 performance or exercise
// the pendant IMU. The browser supplies normalized tilt to this world model.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { Game, VIEW_RADIUS, MAX_SPEED, BOOST_SPEED, BOOST_DURATION, TILT_ENGAGE, TILT_RELEASE } = require('../previews/asteroids/engine.js');
const structureData = require('../previews/asteroids/structures.js');

let checks = 0;
function test(name, run) {
  run();
  ++checks;
  console.log(`PASS ${name}`);
}
function advance(game, seconds) {
  const dt = 1 / 120;
  for (let i = 0; i < Math.floor(seconds / dt); ++i) game.step(dt);
  const remainder = seconds - Math.floor(seconds / dt) * dt;
  if (remainder > 1e-10) game.step(remainder);
}
function flight(seed = 4103) {
  const game = new Game({ seed, invulnerable: true });
  game.start();
  game.autoFire = false;
  return game;
}
function angularDistance(a, b) {
  return Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
}
function pose(game) {
  return { camera: { ...game.camera }, ship: { ...game.ship },
    rocks: game.asteroids.map(rock => ({ ...rock, vertices: [...rock.vertices] })),
    bullets: game.bullets.map(bullet => ({ ...bullet })),
    structures: game.structures.map(structure => ({ ...structure })), score: game.score, lives: game.lives };
}
function healthy(game) {
  assert.equal(game.ship.x, 0, 'ship translated horizontally on the screen');
  assert.equal(game.ship.y, 0, 'ship translated vertically on the screen');
  assert(game.speed >= 0 && game.speed <= MAX_SPEED + 1e-8, 'travel exceeded its speed cap');
  assert(game.asteroids.length <= 64, 'unbounded asteroid population');
  assert(game.bullets.length <= 32, 'unbounded bullet population');
  assert(game.particles.length <= 120, 'unbounded debris population');
  assert(game.structures.length <= 6, 'unbounded structure population');
  for (const structure of game.structures) {
    assert(Number.isFinite(structure.x) && Number.isFinite(structure.y));
    assert(structure.kind >= 0 && structure.kind < 4 && structure.quarter >= 0 && structure.quarter < 4);
  }
  assert.equal(new Set(game.asteroids.map(rock => rock.id)).size, game.asteroids.length);
  for (const value of [game.time, game.score, game.distance, game.speed,
    game.ship.angle, game.ship.vx, game.ship.vy, game.camera.x, game.camera.y]) {
    assert(Number.isFinite(value), 'nonfinite gameplay state');
  }
  for (const body of [...game.asteroids, ...game.bullets, ...game.particles]) {
    for (const key of ['x', 'y', 'vx', 'vy']) assert(Number.isFinite(body[key]), `${key} is not finite`);
  }
  for (const rock of game.asteroids) {
    assert(rock.radius > 0 && Number.isFinite(rock.radius));
    assert(Number.isFinite(rock.angle) && Number.isFinite(rock.spin));
    assert(rock.vertices.every(Number.isFinite));
  }
}

test('Ready state waits for launch, then starts a three-life game', () => {
  const game = new Game({ seed: 4103 });
  assert.equal(game.state, 'ready');
  const before = pose(game);
  game.setTilt(1, 0);
  advance(game, 1);
  assert.deepEqual(pose(game), before);
  game.start();
  assert.equal(game.state, 'playing');
  assert.equal(game.lives, 3);
  assert.equal(game.score, 0);
  assert(game.asteroids.length > 0);
  healthy(game);
});

test('Temporary boost works at neutral, expires, refreshes without stacking and resets on death/restart', () => {
  const game = new Game({ seed: 4103, invulnerable: true });
  assert.equal(game.boost(), false);
  game.start(); game.structures.length = 0;
  game._spawnStructure = () => {}; // Keep timer/speed checks clear of new walls.
  const before = pose(game);
  assert(game.boost());
  assert.deepEqual(pose(game), before, 'boost should not destroy rocks or change score');
  assert.equal(game.boostSeconds, BOOST_DURATION);
  game.step(0); game.step(NaN); game.step(-1);
  assert.equal(game.boostSeconds, BOOST_DURATION);
  advance(game, .5);
  assert(game.speed > 95 && game.speed <= BOOST_SPEED);
  assert(game.camera.y < -35 && game.ship.angle === before.ship.angle);
  assert.equal(game.stats.shots, 0);
  advance(game, 1.5);
  assert.equal(game.boostSeconds, 0);
  assert(game.speed > 95);
  advance(game, .5); assert.equal(game.speed, 0);
  game.setTilt(1, 0); advance(game, .5);
  assert(game.speed > 47 && game.speed <= MAX_SPEED);
  assert(game.boost()); advance(game, 1);
  for (let i = 0; i < 5; ++i) assert(game.boost());
  assert.equal(game.boostSeconds, BOOST_DURATION);
  advance(game, 1.5);
  assert(Math.abs(game.boostSeconds - .5) < .00001 && game.speed > 95 && game.speed <= BOOST_SPEED);
  advance(game, 1.5);
  assert.equal(game.boostSeconds, 0);
  assert(Math.abs(game.speed - MAX_SPEED) < .001);
  assert(game.boost()); game.start();
  assert.equal(game.boostSeconds, 0); assert.equal(game.speed, 0);
  game.lives = 1; game.invulnerable = false; game.ship.invulnerable = 0;
  const rock = game.asteroids[0];
  Object.assign(rock, { x: 0, y: 0, vx: 0, vy: 0 });
  assert(game.boost()); game.step(1 / 120);
  assert.equal(game.state, 'gameover'); assert.equal(game.boostSeconds, 0);
  assert.equal(game.boost(), false);
});

test('Tilt rotates the centered ship and moves the world camera in that direction', () => {
  const game = flight();
  game.setTilt(1, 0);
  advance(game, 1.5);
  assert(game.camera.x > 20, 'right tilt did not advance into the field');
  assert(angularDistance(game.ship.angle, 0) < .03);
  const settledY = game.camera.y;
  advance(game, .5);
  assert(Math.abs(game.camera.y - settledY) < .01, 'settled rightward flight kept drifting vertically');
  healthy(game);
  game.setTilt(0, -1);
  advance(game, 1.5);
  assert(game.camera.y < -20, 'up tilt did not advance upward');
  assert(angularDistance(game.ship.angle, -Math.PI / 2) < .03);
  healthy(game);
});

test('Tilt strength controls speed, while neutral tilt brakes and retains heading', () => {
  const gentle = flight(), full = flight();
  gentle.setTilt(.4, 0);
  full.setTilt(1, 0);
  advance(gentle, 2);
  advance(full, 2);
  assert(full.speed > gentle.speed * 1.6, 'tilt magnitude did not change flight speed');
  const heading = full.ship.angle;
  full.setTilt(0, 0);
  advance(full, 3);
  assert(full.speed < .5, 'level input did not brake');
  assert(angularDistance(full.ship.angle, heading) < 1e-8, 'neutral input changed heading');
  healthy(full);
});

test('Slower travel stays capped at 48px/s and brakes within a short distance', () => {
  const game = flight();
  game.setTilt(0, -1);
  advance(game, .25);
  assert(game.speed > 45 && game.speed <= 48, 'full tilt should reach near cruising speed within 250ms');
  advance(game, .75);
  assert(Math.abs(game.speed - 48) < .01, 'full tilt should settle at 48px/s');
  assert(game.distance > 44 && game.distance < 48);
  const distance = game.distance, heading = game.ship.angle;
  game.setTilt(0, 0); advance(game, .25);
  assert(game.speed < .6 && game.distance - distance < 2.6, 'neutral should brake promptly without long coasting');
  assert.equal(game.ship.angle, heading);
  assert.equal(game.stats.shots, 0);
  advance(game, .25); assert.equal(game.speed, 0);
  game.setTilt(0, -.4); advance(game, 1);
  assert(game.speed > 5.6 && game.speed < 5.9, 'gentle tilt should advance slowly above the wider center zone');
  healthy(game);
});

test('The wider neutral zone is radial and holds both position and heading still', () => {
  for (const angle of [0, Math.PI / 4, Math.PI / 2, -Math.PI / 4, Math.PI]) {
    const game = flight();
    game.autoFire = true;
    const heading = game.ship.angle;
    for (const magnitude of [0, .17 / .65, .20 / .65, .219 / .65]) {
      game.setTilt(Math.cos(angle) * magnitude, Math.sin(angle) * magnitude);
      advance(game, .25);
      assert.equal(game.tilt.strength, 0, 'sub-threshold tilt engaged flight');
      assert.equal(game.ship.angle, heading, 'neutral tilt changed aim');
      assert.equal(game.distance, 0, 'neutral tilt moved the field');
      assert.equal(game.stats.shots, 0, 'neutral tilt triggered optional auto-fire');
    }
    healthy(game);
  }
});

test('Separate engage and release thresholds prevent chatter near the center boundary', () => {
  const game = flight();
  assert.equal(TILT_ENGAGE, .22 / .65);
  assert.equal(TILT_RELEASE, .18 / .65);
  game.setTilt(TILT_ENGAGE, 0);
  assert(game.tilt.strength > 0, 'flight did not engage at .22g');
  for (let sample = 0; sample < 160; ++sample) {
    const magnitude = (sample % 2 ? .181 : .219) / .65;
    game.setTilt(magnitude, 0);
    assert(game.tilt.strength > 0, 'engaged flight chattered off inside the hysteresis band');
    game.step(1 / 120);
  }
  game.setTilt(TILT_RELEASE, 0);
  assert.equal(game.tilt.strength, 0, 'flight did not disengage at .18g');
  const heading = game.ship.angle;
  for (let sample = 0; sample < 160; ++sample) {
    const magnitude = (sample % 2 ? .181 : .219) / .65;
    game.setTilt(0, magnitude);
    assert.equal(game.tilt.strength, 0, 'rest chattered on inside the hysteresis band');
    game.step(1 / 120);
  }
  assert.equal(game.speed, 0);
  assert.equal(game.ship.angle, heading);
  game.setTilt(0, TILT_ENGAGE);
  assert(game.tilt.strength > 0, 'a new deliberate tilt failed to engage');
  healthy(game);
});

test('A deliberate lean ramps steadily from gentle travel to the capped speed in every direction', () => {
  let previousSpeed = 0;
  for (const gravity of [.22, .24, .30, .40, .50, .65]) {
    const magnitude = gravity / .65;
    const thrust = (magnitude - TILT_RELEASE) / (1 - TILT_RELEASE);
    const expectedSpeed = 48 * Math.pow(thrust, 1.2);
    const game = flight();
    game.setTilt(0, -magnitude); advance(game, 1);
    assert(Math.abs(game.speed - expectedSpeed) < .001, 'tilt-to-speed ramp changed shape');
    assert(game.speed > previousSpeed, 'more tilt failed to increase travel speed');
    previousSpeed = game.speed;
    for (const angle of [0, Math.PI / 4, Math.PI / 2, Math.PI]) {
      // Stay just beyond the engage threshold to avoid roundoff exactly on it.
      const radial = Math.max(magnitude, TILT_ENGAGE + 1e-10);
      const diagonal = flight();
      diagonal.setTilt(Math.cos(angle) * radial, Math.sin(angle) * radial);
      assert(Math.abs(diagonal.tilt.strength - thrust) < 1e-8, 'radial response depends on direction');
    }
    healthy(game);
  }
  const game = flight();
  game.setTilt(Number.MAX_VALUE, Number.MAX_VALUE); advance(game, 2);
  assert(game.speed <= 48 && game.speed > 47.99);
  healthy(game);
});

test('Restart and invalid input clear engagement, and stopped flight has no residual drift', () => {
  const game = flight();
  game.setTilt(1, 0); advance(game, 1);
  game.start(); game.setTilt(.20 / .65, 0); advance(game, .5);
  assert.equal(game.distance, 0, 'restart retained engagement');
  for (const [x, y] of [[NaN, 1], [1, Infinity], [-Infinity, -.8]]) {
    game.setTilt(1, 0); advance(game, .5);
    const heading = game.ship.angle;
    game.setTilt(x, y);
    assert.deepEqual(game.tilt, { x: 0, y: 0, strength: 0 }, 'invalid pair did not become neutral');
    game.setTilt(.20 / .65, 0); advance(game, .5);
    assert.equal(game.tilt.strength, 0, 'invalid input retained the engagement latch');
    assert.equal(game.speed, 0);
    assert.equal(game.ship.angle, heading);
    const camera = { ...game.camera };
    advance(game, 1);
    assert.deepEqual(game.camera, camera, 'stopped flight retained camera drift');
  }
  healthy(game);
});

test('The same asteroid stays in world space while the ship navigates past it', () => {
  const game = flight();
  const rock = { ...game.asteroids[0], id: -1, x: 70, y: 70, vx: 0, vy: 0 };
  game.asteroids = [rock];
  game.setTilt(1, 0);
  advance(game, .4);
  const retained = game.asteroids.find(body => body.id === rock.id);
  assert(retained, 'asteroid was replaced during an ordinary camera movement');
  assert.equal(retained.x, 70);
  assert.equal(retained.y, 70);
  assert(retained.x - game.camera.x < 70, 'world did not scroll opposite flight');
  healthy(game);
});

test('An edge-straddling rock persists, then retires instead of wrapping', () => {
  const game = flight();
  const rock = { ...game.asteroids[0], id: -2, x: -VIEW_RADIUS - 2,
    y: 0, vx: 0, vy: 0, radius: 16 };
  game.asteroids = [rock];
  advance(game, .1);
  assert(game.asteroids.some(body => body.id === rock.id), 'partially visible rock vanished');
  game.setTilt(1, 0);
  let retired = false;
  for (let i = 0; i < 1200; ++i) {
    game.step(1 / 120);
    const current = game.asteroids.find(body => body.id === rock.id);
    if (!current) retired = true;
    if (retired) assert(!current, 'retired asteroid reappeared across an edge');
    else assert.equal(current.x, rock.x, 'asteroid wrapped in world space');
  }
  assert(retired, 'offscreen rock was never retired');
  healthy(game);
});

test('Travel introduces new asteroids outside the viewport and ahead of the ship', () => {
  const game = flight();
  game.setTilt(1, 0);
  const known = new Set(game.asteroids.map(rock => rock.id));
  let arrivals = 0;
  for (let i = 0; i < 1800; ++i) {
    game.step(1 / 120);
    for (const rock of game.asteroids) {
      if (known.has(rock.id)) continue;
      known.add(rock.id);
      ++arrivals;
      const dx = rock.x - game.camera.x, dy = rock.y - game.camera.y;
      assert(Math.hypot(dx, dy) > VIEW_RADIUS + rock.radius, 'new rock popped into view');
      assert(dx > 0, 'travel spawned a new rock behind the ship');
    }
    healthy(game);
  }
  assert(arrivals > 5, 'forward travel did not replenish the field');
});

test('Manual fire works at rest, while tilt-only auto-fire waits for meaningful tilt', () => {
  const game = flight();
  game.asteroids = [];
  game.setFiring(true);
  advance(game, .06);
  assert(game.bullets.length > 0, 'manual fire at rest produced no shot');
  game.setFiring(false);
  advance(game, 3);
  assert.equal(game.bullets.length, 0, 'expired bullets were retained');
  game.autoFire = true;
  advance(game, 1);
  assert.equal(game.bullets.length, 0, 'neutral tilt fired automatically');
  game.setTilt(1, 0);
  advance(game, .3);
  assert(game.bullets.length > 0, 'flight with auto-fire produced no shots');
  healthy(game);
});

test('A seeded flight is reproducible for identical inputs', () => {
  const a = flight(812), b = flight(812);
  a.autoFire = b.autoFire = true;
  for (let i = 0; i < 1800; ++i) {
    const x = Math.sin(i / 240), y = -Math.cos(i / 240);
    a.setTilt(x, y); b.setTilt(x, y);
    a.step(1 / 120); b.step(1 / 120);
  }
  assert.deepEqual(pose(a), pose(b));
});

test('Swept shots hit between frame endpoints, split larger rocks and award classic scores', () => {
  for (const [tier, radius, points] of [[3, 22, 20], [2, 14, 50], [1, 7, 100]]) {
    const game = flight(920 + tier);
    const rock = { ...game.asteroids[0], id: -3, x: 0, y: -70,
      vx: 0, vy: 0, tier, radius };
    game.asteroids = [];
    game.setFiring(true);
    advance(game, .03);
    game.setFiring(false);
    assert(game.bullets.length > 0, 'shot fixture could not be created');
    const bullet = { ...game.bullets[0], id: -4, x: -30, y: -70,
      vx: 9000, vy: 0, life: 1 };
    game.asteroids = [rock];
    game.bullets = [bullet];
    // In one fixed step the bullet crosses the whole rock, with both
    // endpoints outside it. Endpoint-only collision would miss this hit.
    game.step(1 / 120);
    assert.equal(game.score, points, `tier ${tier} hit did not award expected points`);
    assert(!game.asteroids.some(body => body.id === rock.id), 'destroyed parent survived');
    assert(!game.bullets.some(body => body.id === bullet.id), 'hit bullet survived');
    assert.equal(game.asteroids.length, tier > 1 ? 2 : 0, 'incorrect fragment count');
    for (const child of game.asteroids) {
      assert.equal(child.tier, tier - 1);
      assert(child.radius < radius);
    }
    healthy(game);
  }
});

test('Collisions cost one life, grant protection, and end the run after three hits', () => {
  const game = new Game({ seed: 3021 });
  game.start();
  game.autoFire = false;
  const template = { ...game.asteroids[0], id: -5, x: 0, y: 0, vx: 0, vy: 0 };
  const hit = () => {
    game.asteroids = [{ ...template, x: game.camera.x, y: game.camera.y }];
    game.ship.invulnerable = 0;
    game.step(1 / 120);
  };
  hit();
  assert.equal(game.lives, 2);
  assert.equal(game.state, 'playing');
  assert(game.ship.invulnerable > 0, 'hit did not grant temporary protection');
  game.asteroids = [{ ...template }];
  advance(game, .1);
  assert.equal(game.lives, 2, 'one overlapping rock consumed multiple lives during protection');
  hit();
  assert.equal(game.lives, 1);
  hit();
  assert.equal(game.lives, 0);
  assert.equal(game.state, 'gameover');
  const before = pose(game);
  game.setTilt(1, 0);
  game.setFiring(true);
  advance(game, 1);
  assert.deepEqual(game.camera, before.camera, 'game-over state continued flying');
  assert.deepEqual(game.ship, before.ship, 'game-over state still accepted flight input');
  assert.equal(game.score, before.score);
  assert.equal(game.bullets.length, 0, 'game-over state still accepted fire input');
  game.start();
  assert.equal(game.state, 'playing');
  assert.equal(game.lives, 3);
  assert.equal(game.score, 0);
  assert.equal(game.bullets.length, 0);
  assert.equal(game.camera.x, 0);
  assert.equal(game.camera.y, 0);
  healthy(game);
  game.reset();
  assert.equal(game.state, 'ready');
});

test('The final score stays fixed after game over even with a shot in flight', () => {
  const game = new Game({ seed: 2907 });
  game.start();
  game.autoFire = false;
  const template = { ...game.asteroids[0], vx: 0, vy: 0, radius: 7, tier: 1 };
  game.asteroids = [];
  game.setFiring(true);
  advance(game, .03);
  game.setFiring(false);
  game.bullets = [{ ...game.bullets[0], x: 0, y: -70, vx: 70, vy: 0, life: 3 }];
  game.asteroids = [{ ...template, id: -6, x: 0, y: 0 },
    { ...template, id: -7, x: 70, y: -70 }];
  game.lives = 1;
  game.ship.invulnerable = 0;
  game.step(1 / 120);
  assert.equal(game.state, 'gameover');
  const finalScore = game.score;
  advance(game, 1.2);
  assert.equal(game.score, finalScore, 'an in-flight shot changed the final score after game over');
});

test('Browser derelict geometry is generated from the current native geometry', () => {
  const header = fs.readFileSync(path.join(__dirname, '../Gravity_Sand/AsteroidsStructures.h'));
  assert.equal(structureData.sourceSha256, crypto.createHash('sha256').update(header).digest('hex'),
    'Native geometry changed; run python previews/asteroids/sync-structures.py');
  assert.equal(structureData.presets.length, 4);
  for (const preset of structureData.presets) assert(preset.segments.length > 0 && preset.radius > 50);
});

test('Closed gates stop the ship harmlessly and open even when fired against at point blank', () => {
  const game = flight();
  game.structures = []; game.asteroids = [];
  const relay = game._addStructure(0, -60, 0);
  game.setTilt(0, -1); advance(game, .6);
  assert(Math.abs(game.camera.y + 3.999) < .01, 'ship crossed the closed entrance');
  assert.equal(game.lives, 3, 'hull contact cost a life');
  assert(game.speed < .01, 'inward velocity survived a wall contact');
  assert.equal(relay.broken, 0);
  assert(game.boost()); advance(game, 2.1);
  assert(Math.abs(game.camera.y + 3.999) < .01, 'boost crossed the closed entrance');
  assert(game.speed < .01 && game.lives === 3 && relay.broken === 0);
  game.setFiring(true); advance(game, .05); game.setFiring(false);
  assert.equal(relay.broken & 1, 1, 'muzzle skipped the gate when pressed against it');
  advance(game, .55);
  assert(game.camera.y < -20, 'ship could not pass through the opened gate');
  assert.equal(relay.x, 0); assert.equal(relay.y, -60, 'station drifted');
  healthy(game);
});

test('The hull slides the ship along it and remains solid under fire', () => {
  const game = flight(); game.structures = []; game.asteroids = [];
  const relay = game._addStructure(0, -60, 0);
  game.camera.x = 28; game.camera.y = -3.999;
  game.ship.angle = -Math.PI / 4;
  game.setTilt(1, -1); advance(game, .25);
  assert(game.camera.x > 31, 'contact removed tangential movement');
  assert(game.camera.y > -4.01, 'ship penetrated the permanent hull');
  game.setTilt(0, 0); game.ship.vx = game.ship.vy = 0;
  game.bullets = [{ x: 40, y: 0, vx: 0, vy: -9000, life: 1 }];
  game.step(1 / 120);
  assert.equal(game.bullets.length, 0);
  assert.equal(relay.broken, 0, 'ordinary hull was destroyed by a shot');
  assert.equal(game.lives, 3);
});

test('A nearer hull shields rocks and rotated gate capsules retain the same behavior', () => {
  const game = flight();
  const template = { ...game.asteroids[0], id: -50, x: 40, y: -40, prevX: 40, prevY: -40,
    radius: 7, tier: 1, vx: 0, vy: 0 };
  game.structures = []; game.asteroids = [template];
  game._addStructure(0, -60, 0);
  game.bullets = [{ x: 40, y: 0, vx: 0, vy: -9000, life: 1 }];
  game.step(1 / 120);
  assert.equal(game.score, 0); assert.equal(game.asteroids.length, 1);
  for (let quarter = 0; quarter < 4; ++quarter) {
    const g = flight(); g.asteroids = []; g.structures = [];
    const relay = g._addStructure(0, 0, 0, quarter);
    const angle = quarter * Math.PI / 2;
    const x = -Math.sin(angle), y = Math.cos(angle);
    g.camera.x = x * 75; g.camera.y = y * 75;
    g.bullets = [{ x: x * 75, y: y * 75, vx: -x * 9000, vy: -y * 9000, life: 1 }];
    g.step(1 / 120);
    assert.equal(relay.broken & 1, 1, `quarter ${quarter} gate did not open`);
  }
});

test('Shooting fragile debris removes its entire outline while bombs leave derelicts intact', () => {
  const game = flight();
  const template = { ...game.asteroids[0], x: 80, y: 30, vx: 0, vy: 0 };
  game.structures = []; game.asteroids = [];
  const wreck = game._addStructure(0, -60, 3);
  game.bullets = [{ x: 27, y: 0, vx: 0, vy: -9000, life: 1 }];
  game.step(1 / 120);
  assert.equal(wreck.broken & 1, 1);
  assert(game.structureSegments(wreck).every(segment => segment.kind !== 2));
  const relay = game._addStructure(90, 30, 0);
  game.asteroids = [{ ...template }, { ...template, x: 400 }];
  game.bullets = [{ x: -40, y: -40, vx: 0, vy: -190, life: 1 }];
  const bullets = game.bullets.map(b => ({ ...b }));
  assert(game.bomb());
  assert.equal(game.asteroids.length, 1); assert.equal(game.asteroids[0].x, 400);
  assert.equal(relay.broken, 0); assert.equal(wreck.broken, 1);
  assert.equal(game.structures.length, 2); assert.deepEqual(game.bullets, bullets);
});

test('New derelicts appear beyond the viewport, stay separated and keep rooms clear of new rocks', () => {
  const game = flight(90210); game.structures = []; game.asteroids = [];
  for (let i = 0; i < 40; ++i) {
    game.camera.x = i * 260;
    game.ship.angle = 0;
    game.structures = game.structures.filter(structure => Math.hypot(structure.x - game.camera.x, structure.y - game.camera.y) <= structureData.presets[structure.kind].radius + 520);
    const previous = new Set(game.structures.map(structure => structure.id));
    game._spawnStructure();
    for (const structure of game.structures) {
      if (!previous.has(structure.id)) assert(Math.hypot(structure.x - game.camera.x, structure.y - game.camera.y) > VIEW_RADIUS + structureData.presets[structure.kind].radius);
      for (const other of game.structures) if (structure.id !== other.id) {
        assert(Math.hypot(structure.x - other.x, structure.y - other.y) >= structureData.presets[structure.kind].radius + structureData.presets[other.kind].radius + 39.99);
      }
    }
    game._spawnAhead();
    for (const rock of game.asteroids) assert(game._clearOfStructures(rock.x, rock.y, rock.radius));
    game.asteroids = [];
    healthy(game);
  }
  assert(game._nextStructureId > 10, 'exploration did not replenish derelicts');
});

test('Ten minutes of navigation and shooting keep populations bounded and every body finite', () => {
  const game = flight(20261127);
  game.autoFire = true;
  let highestRocks = 0, highestBullets = 0, highestDebris = 0;
  for (let frame = 0; frame < 600 * 120; ++frame) {
    const phase = frame / (120 * 17);
    game.setTilt(Math.cos(phase), Math.sin(phase));
    game.step(1 / 120);
    highestRocks = Math.max(highestRocks, game.asteroids.length);
    highestBullets = Math.max(highestBullets, game.bullets.length);
    highestDebris = Math.max(highestDebris, game.particles.length);
    if (frame % 120 === 0) healthy(game);
  }
  healthy(game);
  console.log(`  Exploration distance=${Math.round(game.distance)}px; retained derelicts=${game.structures.length}`);
  assert(game.distance > 5000, 'long run did not navigate the derelict field');
  assert(game.stats.spawned > 100, 'long run did not replenish asteroids');
  assert(game.stats.culled > 100, 'offscreen asteroids accumulated instead of retiring');
  assert(game.stats.shots > 100, 'long run did not exercise shooting');
  console.log(`  600 simulated seconds: max rocks=${highestRocks}, bullets=${highestBullets}, debris=${highestDebris}; ` +
    `spawned=${game.stats.spawned}, culled=${game.stats.culled}, hits=${game.stats.hits}`);
});

console.log(`DONE ${checks} Asteroids engine checks passed.`);
