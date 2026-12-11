(function (root, factory) {
  const api = factory();
  root.SafecrackerEngine = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  // One independent draw per ordinary Randomize, supplied by the caller.
  // This helper neither draws randomness nor checks on animation frames.
  const ENTRY_CHANCE = 0.01;
  const HOLD_SECONDS = 0.7;
  const ROUND_SECONDS = 20;
  const APPROACH_SECONDS = 1.7;
  const OPENED_SECONDS = 3;
  const ESCAPED_SECONDS = 1.5;
  const DEADZONE = 0.12;
  const ANGLE_TOLERANCE = 0.16;
  const MAX_STEP = 0.1;
  const SUBSTEP = 1 / 120;
  const TAU = Math.PI * 2;
  const EPSILON = 1e-9;

  function entryForRoll(roll) {
    return Number.isFinite(roll) && roll >= 0 && roll < ENTRY_CHANCE;
  }
  function clamp(value, lo, hi) { return Math.max(lo, Math.min(hi, value)); }
  function wrapAngle(value) { return Math.atan2(Math.sin(value), Math.cos(value)); }

  class Game {
    constructor(options) {
      options = options || {};
      this.seed = (options.seed === undefined ? 0x5AFE240 : options.seed) >>> 0;
      this.reset();
    }

    random() {
      // Mulberry32, matching the Asteroids preview's reproducible model.
      let x = this._randomState += 0x6D2B79F5;
      x = Math.imul(x ^ (x >>> 15), x | 1);
      x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
      this._randomState >>>= 0;
      return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
    }

    reset() {
      this._randomState = this.seed;
      this.state = 'ready';
      this.time = 0;
      this.phaseTime = 0;
      this.elapsed = 0;
      this.pointer = -Math.PI / 2;
      this.stage = 0;
      this.hold = 0;
      this.flash = 0;
      this.bonus = 0;
      this.aligned = false;
      this.tilt = { x: 0, y: 0, strength: 0 };
      const base = this.random() * TAU - Math.PI;
      const direction = this.random() < 0.5 ? -1 : 1;
      // Separated notches prevent one sustained tilt from solving two locks.
      this.targets = [base,
        wrapAngle(base + direction * (TAU / 3 + (this.random() - 0.5) * 0.3)),
        wrapAngle(base + direction * (2 * TAU / 3 + (this.random() - 0.5) * 0.3))];
      return this;
    }

    start(seed) {
      if (seed !== undefined) this.seed = seed >>> 0;
      this.reset();
      this._enter('approach');
      return this;
    }

    _enter(state) {
      this.state = state;
      this.phaseTime = 0;
      this.aligned = false;
    }

    update(dt, input) {
      if (!Number.isFinite(dt) || dt <= 0 || this.state === 'ready' || this.state === 'complete') return this;
      input = input || {};
      let x = Number.isFinite(input.x) ? clamp(input.x, -1, 1) : 0;
      let y = Number.isFinite(input.y) ? clamp(input.y, -1, 1) : 0;
      const length = Math.hypot(x, y);
      if (length > 1) { x /= length; y /= length; }
      this.tilt.x = x;
      this.tilt.y = y;
      this.tilt.strength = Math.min(length, 1);

      // A suspended tab cannot consume a round in one callback. Substeps keep
      // hold/timeout behavior stable at ordinary browser frame rates.
      let remaining = Math.min(dt, MAX_STEP);
      for (let count = 0; remaining > EPSILON && count < 16 && this.state !== 'complete'; ++count) {
        let step = Math.min(remaining, SUBSTEP);
        const phaseLimit = this.state === 'approach' ? APPROACH_SECONDS :
          this.state === 'opened' ? OPENED_SECONDS : this.state === 'escaped' ? ESCAPED_SECONDS : ROUND_SECONDS;
        step = Math.min(step, Math.max(0, phaseLimit - this.phaseTime));
        if (step <= EPSILON) {
          this._finishPhase();
          continue;
        }
        this._step(step);
        remaining -= step;
      }
      return this;
    }

    _step(dt) {
      this.time += dt;
      this.phaseTime += dt;
      this.flash = Math.max(0, this.flash - dt);
      if (this.state === 'cracking') {
        this.elapsed = Math.min(ROUND_SECONDS, this.elapsed + dt);
        const engaged = this.tilt.strength > DEADZONE;
        if (engaged) {
          const targetAngle = Math.atan2(this.tilt.y, this.tilt.x);
          this.pointer = wrapAngle(this.pointer + wrapAngle(targetAngle - this.pointer) * (1 - Math.exp(-9 * dt)));
        }
        this.aligned = engaged && Math.abs(wrapAngle(this.pointer - this.targets[this.stage])) <= ANGLE_TOLERANCE;
        this.hold = this.aligned ? Math.min(HOLD_SECONDS, this.hold + dt) : Math.max(0, this.hold - dt * 2);
        if (this.hold + EPSILON >= HOLD_SECONDS) {
          ++this.stage;
          this.hold = 0;
          this.flash = 0.4;
          this.aligned = false;
          if (this.stage === 3) {
            this.bonus = 1000; // Cosmetic preview reward; never touches Asteroids.
            this._enter('opened');
            return; // A third click at the deadline wins before timeout.
          }
        }
      }
      this._finishPhase();
    }

    _finishPhase() {
      if (this.state === 'approach' && this.phaseTime + EPSILON >= APPROACH_SECONDS) this._enter('cracking');
      else if (this.state === 'cracking' && this.elapsed + EPSILON >= ROUND_SECONDS) this.escape();
      else if ((this.state === 'opened' && this.phaseTime + EPSILON >= OPENED_SECONDS) ||
               (this.state === 'escaped' && this.phaseTime + EPSILON >= ESCAPED_SECONDS)) this._enter('complete');
    }

    action() {
      if (this.state === 'ready' || this.state === 'opened' || this.state === 'escaped' || this.state === 'complete') return this.start();
      // A reassuring tap is visual only: button spam cannot advance a lock.
      if (this.state === 'cracking' && this.aligned) this.flash = Math.max(this.flash, 0.12);
      return this;
    }

    escape() {
      if (this.state === 'approach' || this.state === 'cracking') {
        this.hold = 0;
        this.bonus = 0;
        this._enter('escaped');
      }
      return this;
    }
  }

  return { Game, entryForRoll, ENTRY_CHANCE, HOLD_SECONDS, ROUND_SECONDS,
    APPROACH_SECONDS, OPENED_SECONDS, ESCAPED_SECONDS, DEADZONE, ANGLE_TOLERANCE };
});
