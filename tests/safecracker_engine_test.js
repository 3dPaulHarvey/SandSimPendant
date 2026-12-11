'use strict';

// Pure browser-model checks: no firmware, IMU, renderer, or real score access.
const assert = require('node:assert/strict');
const { Game, entryForRoll, ENTRY_CHANCE, HOLD_SECONDS, ROUND_SECONDS,
  APPROACH_SECONDS, OPENED_SECONDS, ESCAPED_SECONDS, DEADZONE } = require('../previews/safecracker/engine.js');

let checks = 0;
function test(name, run) { run(); ++checks; console.log(`PASS ${name}`); }
function advance(game, seconds, input = {x: 0, y: 0}) {
  const count = Math.floor(seconds * 120 + 1e-8);
  for (let i = 0; i < count; ++i) game.update(1 / 120, input);
  const rest = seconds - count / 120;
  if (rest > 1e-9) game.update(rest, input);
}
function cracking(seed = 4103) {
  const game = new Game({seed}).start();
  advance(game, APPROACH_SECONDS);
  assert.equal(game.state, 'cracking');
  return game;
}
function toward(angle, strength = 1) { return {x: Math.cos(angle) * strength, y: Math.sin(angle) * strength}; }
function unlock(game) {
  for (let lock = 0; lock < 3; ++lock) {
    const input = toward(game.targets[lock]);
    let frames = 0;
    while (game.state === 'cracking' && game.stage === lock && frames++ < 480) game.update(1 / 120, input);
    assert.equal(game.stage, lock + 1, `lock ${lock + 1} did not open with sustained aligned tilt`);
  }
}

test('Entry is exactly a valid independent 1% Randomize draw', () => {
  assert.equal(ENTRY_CHANCE, .01);
  for (const roll of [0, .001, .009999999]) assert.equal(entryForRoll(roll), true);
  for (const roll of [-1, -.000001, .01, .5, 1, 2, NaN, Infinity, -Infinity, undefined, null, '0']) assert.equal(entryForRoll(roll), false);
  assert.equal(Array.from({length: 10000}, (_, i) => entryForRoll(i / 10000)).filter(Boolean).length, 100);
  assert.equal(entryForRoll(0), true);
  assert.equal(entryForRoll(0), true, 'draws unexpectedly share a cooldown');
  for (let i = 0; i < 1000; ++i) assert.equal(entryForRoll(.2), false, 'misses accumulated a chance');
});

test('Seeded locks are reproducible and distinct; start/reset have clear states', () => {
  const a = new Game({seed: 17}), b = new Game({seed: 17}), other = new Game({seed: 18});
  assert.equal(a.state, 'ready');
  a.update(1, {x: 1, y: 0});
  assert.equal(a.time, 0);
  assert.deepEqual(a.targets, b.targets);
  assert.notDeepEqual(a.targets, other.targets);
  assert.equal(new Set(a.targets).size, 3);
  a.action();
  assert.equal(a.state, 'approach');
  advance(a, APPROACH_SECONDS - .01);
  assert.equal(a.state, 'approach');
  advance(a, .01);
  assert.equal(a.state, 'cracking');
  a.start(18);
  assert.deepEqual(a.targets, other.targets);
  a.reset();
  assert.equal(a.state, 'ready');
  assert.equal(a.stage, 0);
  assert.equal(a.bonus, 0);
});

test('Three deliberate locks open the safe and return after three seconds', () => {
  const game = cracking();
  unlock(game);
  assert.equal(game.state, 'opened');
  assert.equal(game.bonus, 1000);
  assert(game.elapsed < ROUND_SECONDS);
  advance(game, OPENED_SECONDS - .01);
  assert.equal(game.state, 'opened');
  advance(game, .01);
  assert.equal(game.state, 'complete');
  assert.equal(game.bonus, 1000);
  const time = game.time;
  advance(game, 1);
  assert.equal(game.time, time);
  game.action();
  assert.equal(game.state, 'approach');
  assert.equal(game.bonus, 0);
});

test('Idle or deadzone tilt never locks, even with a perfectly aligned pointer', () => {
  for (const strength of [0, DEADZONE / 2, DEADZONE]) {
    const game = cracking();
    game.pointer = game.targets[0];
    const pointer = game.pointer;
    // Use an exact axis value at the boundary to avoid trig rounding past it.
    advance(game, 2, {x: strength, y: 0});
    assert.equal(game.pointer, pointer);
    assert.equal(game.hold, 0);
    assert.equal(game.stage, 0);
    assert.equal(game.aligned, false);
  }
});

test('Wrong-angle and neutral tilt decay partial progress; taps cannot cheat', () => {
  const game = cracking();
  game.pointer = game.targets[0];
  advance(game, .3, toward(game.targets[0]));
  const hold = game.hold;
  assert(hold > .29 && hold < HOLD_SECONDS);
  for (let i = 0; i < 500; ++i) game.action();
  assert.equal(game.hold, hold);
  assert.equal(game.stage, 0);
  advance(game, .4, toward(game.targets[0] + Math.PI));
  assert(game.hold < hold);
  assert.equal(game.stage, 0);
  game.pointer = game.targets[0];
  advance(game, .2, toward(game.targets[0]));
  assert(game.hold > 0);
  advance(game, .2);
  assert.equal(game.hold, 0);
});

test('Twenty-second timeout escapes, then completes after the return animation', () => {
  const game = cracking();
  advance(game, ROUND_SECONDS - .01);
  assert.equal(game.state, 'cracking');
  advance(game, .01);
  assert.equal(game.state, 'escaped');
  assert.equal(game.bonus, 0);
  assert.equal(game.hold, 0);
  assert(Math.abs(game.elapsed - ROUND_SECONDS) < 1e-8);
  advance(game, ESCAPED_SECONDS - .01);
  assert.equal(game.state, 'escaped');
  advance(game, .01);
  assert.equal(game.state, 'complete');
});

test('Explicit escape works during approach and cracking without rewarding', () => {
  for (const game of [new Game({seed: 4}).start(), cracking()]) {
    game.escape();
    assert.equal(game.state, 'escaped');
    assert.equal(game.bonus, 0);
    advance(game, ESCAPED_SECONDS);
    assert.equal(game.state, 'complete');
  }
});

test('The last lock wins when it clicks exactly at the deadline', () => {
  const game = cracking();
  game.stage = 2;
  game.pointer = game.targets[2];
  game.hold = HOLD_SECONDS - .01;
  game.elapsed = game.phaseTime = ROUND_SECONDS - .01;
  game.update(.01, toward(game.targets[2]));
  assert.equal(game.state, 'opened');
  assert.equal(game.stage, 3);
  assert.equal(game.bonus, 1000);
});

test('Invalid input stays finite and long callbacks advance at most 100ms', () => {
  const game = cracking();
  const before = game.time;
  for (const dt of [NaN, Infinity, -1, 0]) game.update(dt, {x: NaN, y: Infinity});
  assert.equal(game.time, before);
  game.update(100, {x: NaN, y: Infinity});
  assert(Math.abs(game.time - before - .1) < 1e-8);
  assert.equal(game.hold, 0);
  game.update(.1, {x: 1000, y: -1000});
  for (const value of [game.time, game.phaseTime, game.elapsed, game.pointer, game.hold, ...game.targets]) assert(Number.isFinite(value));
  assert(Math.hypot(game.tilt.x, game.tilt.y) <= 1 + 1e-9);
});

console.log(`${checks} Safecracker model checks passed.`);
