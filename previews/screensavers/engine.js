/* Local visual prototype. Mixed fluid extends the firmware's relaxation math;
 * it is a browser experiment, not an uploaded replacement for device firmware. */
(function (host, factory) {
  const physics = typeof module === 'object' && module.exports
    ? require('./fluid-solver.js') : host.FluidLabPhysics;
  const illusions = typeof module === 'object' && module.exports
    ? require('./illusion-scenes.js') : host.SimCircleIllusions;
  const geometry = typeof module === 'object' && module.exports
    ? require('./geometric-scenes.js') : host.SimCircleGeometry;
  const visualizers = typeof module === 'object' && module.exports
    ? require('./visualizer-scenes.js') : host.SimCircleVisualizers;
  const fish = typeof module === 'object' && module.exports
    ? require('./fish-scenes.js') : host.SimCircleFish;
  const api = factory(physics, illusions, geometry, visualizers, fish);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else host.ScreensaverLab = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (physics, illusions, geometry, visualizers, fish) {
  'use strict';
  const TAU = Math.PI * 2, GOLDEN = 2.399963229728653;
  const SHAPES = ['circle', 'triangle', 'square', 'star'];
  const EFFECTS = [
    { id: 'spiral', title: 'Spiral garden', subtitle: 'Three winding streams', description: 'The resting dots unfurl into three slow, expanding spiral arms.' },
    { id: 'stack', title: 'Soft architecture', subtitle: 'A little gravity machine', description: 'The pile becomes square blocks. New pieces fall and stack along the captured down direction.' },
    { id: 'tunnel', title: 'Through the looking glass', subtitle: 'Travel into the screen', description: 'A stream of dots grows out of a distant vanishing point and passes the circular rim.' },
    { id: 'constellation', title: 'Giant star', subtitle: 'One star made of dots', description: 'The current shapes trace one large five-point star that slowly turns, breathes, and twinkles.' },
    { id: 'meteors', title: 'Meteor shower', subtitle: 'Shooting trails across the sky', description: 'Five staggered meteor trails cross the screen, with smaller shapes following each bright head.' },
    { id: 'ocean', title: 'Ocean rollers', subtitle: 'Layers of rolling surf', description: 'Four rows become traveling wave crests, aligned with the down direction captured at rest.' },
    { id: 'breakers', title: 'Traveling breakers', subtitle: 'Waves rolling into the edge', description: 'Three wavy lines flow left to right, rise into curling crests, and fade as they crash at the right edge before returning from the left.' },
    { id: 'ripples', title: 'Ripple tide', subtitle: 'Expanding rings on water', description: 'Three ripples expand from a drifting center and dissolve softly near the rim.' },
    { id: 'ribbons', title: 'Wave loom', subtitle: 'Interlacing sine waves', description: 'Three strands of dots weave over and under one another in a rolling figure eight.' },
    { id: 'breathing', title: 'Breathing constellation', subtitle: 'Expand, pause, return', description: 'Three rings breathe at different phases, making a gently turning mandala.' },
    { id: 'kaleidoscope', title: 'Kaleidoscope bloom', subtitle: 'Six mirrored petals', description: 'Six mirrored arms breathe and twist into a turning kaleidoscope of the current shapes.' },
    { id: 'equalizer', title: 'Cosmic equalizer', subtitle: 'Nine waves of imagined sound', description: 'Nine columns pulse to an internal rhythm along the captured down direction. This is animated motion, not microphone input.' },
    { id: 'helix', title: 'DNA drive', subtitle: 'Two strands in depth', description: 'Twin strands twist through each other, with changing sizes suggesting a rotating helix.' },
    { id: 'vortex', title: 'Grand spiral', subtitle: 'One sweeping whirlpool', description: 'One large spiral fills the screen, carrying the current shapes outward from a single central whirlpool.' }
  ].concat(illusions.EFFECTS, geometry.EFFECTS, visualizers.EFFECTS, fish.EFFECTS);
  const DEVICE_EFFECTS = EFFECTS.filter(effect => !effect.previewOnly);
  const illusionCounts = Object.fromEntries(illusions.EFFECTS.map(effect => [effect.id, effect.count]));
  const geometryCounts = Object.fromEntries(geometry.EFFECTS.map(effect => [effect.id, effect.count]));
  const visualizerCounts = Object.fromEntries(visualizers.EFFECTS.map(effect => [effect.id, effect.count]));
  const fishCounts = Object.fromEntries(fish.EFFECTS.map(effect => [effect.id, effect.count]));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const mix = (a, b, t) => a + (b - a) * t;
  const smooth = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  const fraction = v => v - Math.floor(v);
  const norm = (x, y, fallback) => {
    const length = Math.hypot(x, y);
    return length > 0.00001 ? { x: x / length, y: y / length } : { ...fallback };
  };
  const angleDifference = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));
  const weightsFor = shape => SHAPES.map(s => s === shape ? 1 : 0);

  class Engine {
    constructor(options = {}) {
      this.screenRadius = 116;
      this.restSeconds = 3;
      this.seed = (options.seed || 12345) >>> 0;
      this.effect = options.effect || 'spiral';
      this.sizePolicy = options.sizePolicy || 'mixed';
      this.physicsModel = options.physicsModel === 'contacts' ? 'contacts' : 'fluid';
      this.fluidSolver = new physics.Solver({ boundaryRadius: this.screenRadius });
      this.gravity = { x: 0, y: 1 };
      this.lastGravity = { x: 0, y: 1 };
      this.down = { x: 0, y: 1 };
      this.time = 0;
      this._nextId = 1;
      this.reset(options.count === undefined ? 28 : options.count);
    }

    random() {
      let x = this.seed;
      x ^= x << 13; x ^= x >>> 17; x ^= x << 5;
      this.seed = x >>> 0;
      return this.seed / 4294967296;
    }

    _particle(x, y, radius, shape, opacity = 1) {
      return { id: this._nextId++, x, y, vx: 0, vy: 0,
        radius: clamp(radius, 2, 22), angle: 0, angularVelocity: 0,
        shape, color: Math.floor(this.random() * 5), opacity,
        shapeWeights: weightsFor(shape), bornAt: this.time };
    }

    reset(count = 28) {
      count = clamp(Math.round(count), 5, 120);
      const radius = clamp(11 * Math.sqrt(28 / count), 5, 17);
      this.particles = [];
      for (let i = 0; i < count; i++) {
        const angle = i * GOLDEN + this.random() * 0.15;
        const distance = 66 * Math.sqrt((i + 0.5) / count);
        this.particles.push(this._particle(Math.cos(angle) * distance,
          Math.sin(angle) * distance - 12, radius, i === count - 1 ? 'star' : 'circle'));
      }
      this.state = 'play';
      this.restProgress = 0;
      this._restElapsed = 0;
      this._restCenter = { x: 0, y: 0 };
      this._saverTime = 0;
      this._sizeBlend = null;
      this._starts = new Map();
      return this;
    }

    setResting(still) {
      if (!still) return this.wake();
      if (this.state === 'play') {
        this.state = 'resting';
        this._restElapsed = this.restProgress = 0;
        this._restCenter = this._centroid();
      }
      return this;
    }

    setGravity(x, y) {
      if (!Number.isFinite(x) || !Number.isFinite(y)) return this;
      const magnitude = Math.hypot(x, y);
      if (magnitude > 1) { x /= magnitude; y /= magnitude; }
      const changed = Math.hypot(x - this.gravity.x, y - this.gravity.y) > 0.035;
      this.gravity = { x, y };
      if (Math.hypot(x, y) > 0.04) this.lastGravity = norm(x, y, this.lastGravity);
      if (changed && this.state !== 'play') this.wake();
      return this;
    }

    setEffect(effect) {
      if (!EFFECTS.some(item => item.id === effect)) return this;
      if (effect === this.effect) return this;
      this.effect = effect;
      if (this.state === 'saver') this._enterSaver(false);
      return this;
    }

    setSizePolicy(policy) {
      if (policy === 'mixed' || policy === 'average') {
        this.sizePolicy = policy;
        // Switching back to mixed sizes keeps the radii visible right now.
        if (policy === 'mixed') this._sizeBlend = null;
      }
      return this;
    }

    setPhysicsModel(model) {
      if (model === 'fluid' || model === 'contacts') this.physicsModel = model;
      return this;
    }

    wake() {
      const wasSaver = this.state === 'saver';
      this.state = 'play';
      this._restElapsed = this.restProgress = 0;
      // No particles are replaced, discarded, projected, or resized here.
      // Physics resumes on the next step from exactly the current picture.
      if (wasSaver && this.sizePolicy === 'average' && this.particles.length) {
        const target = Math.sqrt(this.particles.reduce((sum, p) => sum + p.radius * p.radius, 0) / this.particles.length);
        this._sizeBlend = { elapsed: 0, target, starts: new Map(this.particles.map(p => [p.id, p.radius])) };
      } else if (wasSaver) this._sizeBlend = null;
      for (const p of this.particles) { p._removing = false; p._stackSettled = false; }
      return this;
    }

    forceSaver() {
      if (this.state !== 'saver') {
        this._restCenter = this._centroid();
        this._enterSaver(true);
      }
      return this;
    }

    _centroid() {
      let x = 0, y = 0, weight = 0;
      for (const p of this.particles) {
        const area = p.radius * p.radius * Math.max(0.05, p.opacity);
        x += p.x * area; y += p.y * area; weight += area;
      }
      return weight ? { x: x / weight, y: y / weight } : { x: 0, y: 0 };
    }

    _enterSaver(captureDown, chooseRandom = false) {
      // Each timed rest gets one independent draw. Manual previews stay chosen.
      // Repeats are allowed; there is no automatic scene change while resting.
      if (chooseRandom) this.effect = DEVICE_EFFECTS[Math.floor(this.random() * DEVICE_EFFECTS.length)].id;
      if (captureDown) {
        const center = this._restCenter;
        this.down = Math.hypot(center.x, center.y) > 6 ? norm(center.x, center.y, this.lastGravity) : { ...this.lastGravity };
      }
      this.state = 'saver'; this.restProgress = 1;
      this._saverTime = 0; this._populationClock = 0; this._sizeBlend = null;
      this._starts = new Map();
      this._nextSlot = 0;
      for (let i = 0; i < this.particles.length; i++) {
        const p = this.particles[i];
        p._slot = i; p._removing = false;
        this._captureStart(p);
      }
      this._nextSlot = this.particles.length;
      if (this.effect === 'stack') this._arrangeStack();
    }

    _captureStart(p) {
      this._starts.set(p.id, { x: p.x, y: p.y, radius: p.radius,
        angle: p.angle, opacity: p.opacity, weights: p.shapeWeights.slice(), at: this._saverTime });
    }

    _arrangeStack() {
      const order = [4, 3, 5, 2, 6, 1, 7, 0, 8];
      const counts = new Array(9).fill(0);
      for (let i = 0; i < this.particles.length; i++) {
        const p = this.particles[i];
        const column = order[i % 9];
        p._column = column; p._level = counts[column]++;
        p._stackSettled = true;
      }
    }

    _stackPosition(p) {
      const u = (p._column - 4) * 18;
      const floor = Math.sqrt(104 * 104 - u * u) - 7;
      return { u, v: floor - p._level * 18 };
    }

    _addParticle() {
      const id = this._nextSlot++;
      let x = 0, y = 0, radius = 2, shape = 'circle';
      if (this.effect === 'stack') {
        const counts = new Array(9).fill(0);
        for (const p of this.particles) if (!p._removing) counts[p._column]++;
        let column = 4;
        for (const c of [4, 3, 5, 2, 6, 1, 7, 0, 8]) if (counts[c] < counts[column]) column = c;
        const u = (column - 4) * 18;
        const v = -Math.sqrt(103 * 103 - u * u);
        x = this.down.y * u + this.down.x * v;
        y = -this.down.x * u + this.down.y * v;
        radius = 11.1; shape = 'square';
        const p = this._particle(x, y, radius, shape, 0);
        p._slot = id; p._column = column; p._level = counts[column];
        p._stackV = v; p._fallSpeed = 12; p._stackSettled = false;
        p.angle = Math.atan2(this.down.y, this.down.x) - Math.PI / 2;
        this.particles.push(p); this._captureStart(p);
        return;
      }
      const source = this.particles[id % this.particles.length];
      const p = this._particle(x, y, radius, source ? source.shape : shape, 0);
      if (source) p.shapeWeights = source.shapeWeights.slice();
      p._slot = id;
      this.particles.push(p); this._captureStart(p);
    }

    _population(dt) {
      if (this._saverTime < 1.2) return;
      const targets = { spiral: 44, stack: 63, tunnel: 60, constellation: 40, meteors: 40,
        ocean: 48, breakers: 45, ripples: 48, ribbons: 45, breathing: 36,
        kaleidoscope: 48, equalizer: 54, helix: 48, vortex: 48 };
      const target = targets[this.effect] || illusionCounts[this.effect] || geometryCounts[this.effect] || visualizerCounts[this.effect] || fishCounts[this.effect];
      this._populationClock += dt;
      const interval = this.effect === 'stack' ? 0.65 : 0.22;
      if (this._populationClock >= interval) {
        this._populationClock -= interval;
        const active = this.particles.filter(p => !p._removing);
        if (active.length < target && this.particles.length < 120) this._addParticle();
        else if (active.length > target) active[active.length - 1]._removing = true;
        else if (this.effect === 'stack' && active.length >= target) {
          // Remove one old bottom block; its column then drops one level.
          const bottom = active.find(p => p._level === 0 && p._stackSettled);
          if (bottom) bottom._removing = true;
        }
      }
      const removed = this.particles.filter(p => p._removing && p.opacity < 0.015);
      if (removed.length) {
        for (const gone of removed) {
          this._starts.delete(gone.id);
          if (this.effect === 'stack') for (const p of this.particles) {
            if (p._column === gone._column && p._level > gone._level) {
              p._level--; p._stackSettled = false;
              p._stackV = p.x * this.down.x + p.y * this.down.y;
              p._fallSpeed = 0;
            }
          }
        }
        this.particles = this.particles.filter(p => !removed.includes(p));
      }
    }

    _target(p, dt) {
      const t = this._saverTime, i = p._slot;
      if (illusionCounts[this.effect]) return illusions.target(this.effect, i, t, p);
      if (geometryCounts[this.effect]) return geometry.target(this.effect, i, t, p);
      if (visualizerCounts[this.effect]) return visualizers.target(this.effect, i, t, p);
      if (fishCounts[this.effect]) return fish.target(this.effect, i, t, p);
      if (this.effect === 'stack') {
        const slot = this._stackPosition(p);
        let v = slot.v;
        if (!p._stackSettled) {
          p._fallSpeed = (p._fallSpeed || 0) + 190 * dt;
          p._stackV += p._fallSpeed * dt;
          if (p._stackV >= slot.v) { p._stackV = slot.v; p._fallSpeed = 0; p._stackSettled = true; }
          v = p._stackV;
        }
        return { x: this.down.y * slot.u + this.down.x * v,
          y: -this.down.x * slot.u + this.down.y * v, radius: 11.1,
          angle: Math.atan2(this.down.y, this.down.x) - Math.PI / 2, opacity: 1, shape: 'square' };
      }
      if (this.effect === 'spiral') {
        const phase = fraction(i / 44 + t * 0.042);
        const arm = i % 3;
        const a = phase * TAU * 1.6 + t * 0.52 + arm * TAU / 3;
        const r = 8 + 97 * phase;
        return { x: Math.cos(a) * r, y: Math.sin(a) * r,
          radius: 5.4 + 5.5 * phase, angle: a, shape: p.shape,
          opacity: smooth(phase / 0.09) * smooth((1 - phase) / 0.09) };
      }
      if (this.effect === 'tunnel') {
        // Perspective expansion, with a hidden recycle through the vanishing point.
        const phase = fraction(i / 60 + t * 0.105);
        const z = 1.08 - phase;
        const scale = 1 / z;
        const a = i * GOLDEN + t * 0.20;
        const r = 8.5 * scale;
        return { x: Math.cos(a) * r + 8 * Math.sin(t * 0.19),
          y: Math.sin(a) * r + 7 * Math.cos(t * 0.23),
          radius: clamp(2.4 * scale, 3.4, 22), angle: a + t * 0.18,
          opacity: smooth(phase / 0.08) * smooth((1 - phase) / 0.07), shape: p.shape };
      }
      if (this.effect === 'constellation') {
        const point = i % 40, edge = Math.floor(point / 4), u = (point % 4) / 4;
        const a = edge * TAU / 10 - TAU / 4 + t * .12, b = a + TAU / 10;
        const r0 = edge % 2 ? 40 : 94, r1 = edge % 2 ? 94 : 40;
        const breathe = .96 + .04 * Math.sin(t * .65);
        return { x: mix(r0 * Math.cos(a), r1 * Math.cos(b), u) * breathe,
          y: mix(r0 * Math.sin(a), r1 * Math.sin(b), u) * breathe,
          radius: 3 * (3.5 + 1.3 * Math.sin(t * 1.7 + i * GOLDEN)),
          angle: a + TAU / 4, opacity: 1, shape: p.shape };
      }
      if (this.effect === 'meteors') {
        const lane = Math.floor(i / 8) % 5, tail = i % 8, phase = fraction(t * .14 + lane * .19);
        return { x: -110 + phase * 220 - tail * 5, y: -80 + lane * 32 + phase * 45 - tail,
          radius: 2.5 * Math.max(2, 8 - tail * .75), angle: .2 + t * .2,
          opacity: smooth(phase / .12) * smooth((1 - phase) / .12) * (1 - tail * .1), shape: p.shape };
      }
      if (this.effect === 'ocean') {
        const row = Math.floor(i / 12) % 4, col = i % 12, x = -100 + col * 200 / 11;
        const phase = x * .035 - t * 1.1 + row * .5;
        const u = x + 5 * Math.cos(phase), v = -15 + row * 26 + 16 * Math.sin(phase);
        const radius = 6 + row * .7 + .8 * Math.sin(phase), angle = phase * .2;
        return { x: this.down.y * u + this.down.x * v, y: -this.down.x * u + this.down.y * v,
          radius, angle, opacity: 1, shape: p.shape };
      }
      if (this.effect === 'breakers') {
        const row = Math.floor(i / 15) % 3, col = i % 15;
        const phase = fraction(t * .09 + col / 15 + row * .21);
        const wave = phase * TAU * 1.5 - t * .8 + row * .6;
        const crest = smooth((phase - .55) / .18), crash = smooth((phase - .78) / .18);
        return { x: -116 + 232 * phase + 8 * Math.sin(wave) * crest * (1 - crash),
          y: (row - 1) * 42 + (12 + 16 * crest * (1 - crash)) * Math.sin(wave) + 24 * crash,
          radius: 7.5 + 1.2 * Math.sin(wave) + 1.6 * crest * (1 - crash), angle: .25 * Math.cos(wave),
          opacity: smooth(phase / .08) * smooth((1 - phase) / .12) * (1 - .45 * crash), shape: p.shape };
      }
      if (this.effect === 'ripples') {
        const ring = Math.floor(i / 16) % 3, point = i % 16, phase = fraction(t * .1 + ring / 3);
        const r = 10 + 94 * phase, a = point * TAU / 16 + ring * .11 + t * .1;
        return { x: r * Math.cos(a) + 8 * Math.sin(t * .2), y: r * Math.sin(a) + 8 * Math.cos(t * .17),
          radius: 5.5 + 4 * phase, angle: a, opacity: smooth(phase / .08) * smooth((1 - phase) / .08), shape: p.shape };
      }
      if (this.effect === 'ribbons') {
        const strand = i % 3, a = Math.floor(i / 3) * TAU / 15 + t * 0.46;
        return { x: 89 * Math.sin(a + strand * 0.20),
          y: 55 * Math.sin(2 * a + strand * 0.42) + (strand - 1) * 9,
          radius: 2 * (5.3 + 1.3 * Math.cos(a)), angle: a * 0.5, opacity: 1, shape: p.shape };
      }
      if (this.effect === 'kaleidoscope') {
        const arm = i % 6, bead = Math.floor(i / 6) % 8, u = bead / 7;
        const phase = t * .75 + u * TAU;
        const a = arm * TAU / 6 + t * .16 + (arm % 2 ? 1 : -1) * (.22 + .22 * Math.sin(phase));
        const r = 24 + 68 * u + 8 * Math.sin(t * .9 - u * 3);
        return { x: r * Math.cos(a), y: r * Math.sin(a),
          radius: 7.5 + 3 * u + 1.2 * Math.sin(phase + arm * TAU / 6),
          angle: a + t * .4, opacity: 1, shape: p.shape };
      }
      if (this.effect === 'equalizer') {
        const col = i % 9, level = Math.floor(i / 9) % 6;
        const phase = t * 1.8 + col * .72, pulse = .5 + .5 * Math.sin(phase);
        const h = 18 + 65 * (.65 * pulse + .35 * (.5 + .5 * Math.sin(t * .9 - col * .49)));
        const u = (col - 4) * 19, v = 69 - Math.abs(col - 4) * 5 - level * h * .31;
        return { x: this.down.y * u + this.down.x * v, y: -this.down.x * u + this.down.y * v,
          radius: 7.5 + level * .5 + 1.2 * pulse, angle: .08 * Math.sin(phase), opacity: 1, shape: p.shape };
      }
      if (this.effect === 'helix') {
        const strand = i % 2, point = Math.floor(i / 2) % 24;
        const twist = point * .48 - t * 1.4 + strand * TAU / 2;
        const u = 41 * Math.sin(twist), v = -96 + 192 * point / 23, turn = .22 * Math.sin(t * .25);
        return { x: u * Math.cos(turn) - v * Math.sin(turn), y: u * Math.sin(turn) + v * Math.cos(turn),
          radius: 7 + 4 * (.5 + .5 * Math.cos(twist)), angle: twist * .3 + turn, opacity: 1, shape: p.shape };
      }
      if (this.effect === 'vortex') {
        const point = i % 48, phase = fraction(point / 48 + t * .055);
        const a = phase * TAU * 2.2 - t * .65, r = 8 + 94 * phase;
        return { x: r * Math.cos(a), y: r * Math.sin(a),
          radius: 7 + 5 * (1 - phase), angle: a,
          opacity: smooth(phase / .06) * smooth((1 - phase) / .08), shape: p.shape };
      }
      const ring = Math.floor(i / 12) % 3;
      const a = (i % 12) * TAU / 12 + t * (ring % 2 ? -0.12 : 0.12) + ring * 0.16;
      const breath = 0.86 + 0.13 * Math.sin(t * 0.82 - ring * 0.65);
      const r = (27 + ring * 31) * breath;
      return { x: r * Math.cos(a), y: r * Math.sin(a),
        radius: 7.2 + 2 * (0.5 + 0.5 * Math.sin(t * 0.82 - ring * 0.65)),
        angle: a + Math.PI / 2, opacity: 1, shape: p.shape };
    }

    _saverStep(dt) {
      this._saverTime += dt;
      this._population(dt);
      for (const p of this.particles) {
        const start = this._starts.get(p.id), target = this._target(p, dt);
        const blend = smooth((this._saverTime - start.at) / (p.bornAt >= this.time - 1.2 && start.opacity === 0 ? 0.35 : 1.1));
        const oldX = p.x, oldY = p.y, oldAngle = p.angle;
        p.x = mix(start.x, target.x, blend); p.y = mix(start.y, target.y, blend);
        p.radius = clamp(mix(start.radius, target.radius, blend), 2, 22);
        p.angle = start.angle + angleDifference(start.angle, target.angle) * blend;
        p.opacity = p._removing ? Math.max(0, p.opacity - dt * 2.5) : mix(start.opacity, target.opacity, blend);
        const goal = this.effect === 'stack' ? weightsFor('square') : start.weights;
        for (let j = 0; j < 4; j++) p.shapeWeights[j] = mix(start.weights[j], goal[j], blend);
        if (blend === 1) p.shape = target.shape;
        this._contain(p, false);
        p.vx = clamp((p.x - oldX) / dt, -420, 420);
        p.vy = clamp((p.y - oldY) / dt, -420, 420);
        p.angularVelocity = clamp(angleDifference(oldAngle, p.angle) / dt, -3, 3);
      }
    }

    saverOverlayAlpha() {
      const t = this.time % 24;
      if (t < 7 || t >= 13) return 0;
      return (112 / 255) * (t < 8.5 ? smooth((t - 7) / 1.5) : t > 11.5 ? smooth((13 - t) / 1.5) : 1);
    }

    _contain(p, bounce) {
      const limit = this.screenRadius - p.radius * 0.52;
      const distance = Math.hypot(p.x, p.y);
      if (distance > limit) {
        const nx = p.x / distance, ny = p.y / distance;
        p.x = nx * limit; p.y = ny * limit;
        const normal = p.vx * nx + p.vy * ny;
        if (bounce && normal > 0) { p.vx -= normal * 1.28 * nx; p.vy -= normal * 1.28 * ny; }
      }
    }

    _fluidStep(dt) {
      if (this._sizeBlend) {
        const b = this._sizeBlend;
        b.elapsed += dt;
        const t = smooth(b.elapsed / 0.45);
        for (const p of this.particles) p.radius = mix(b.starts.get(p.id), b.target, t);
        if (b.elapsed >= 0.45) this._sizeBlend = null;
      }
      for (const p of this.particles) {
        p.angle += p.angularVelocity * dt;
        p.angularVelocity *= Math.exp(-0.8 * dt);
        p.opacity = Math.min(1, p.opacity + dt * 4);
      }
      if (this.physicsModel === 'fluid') {
        this.fluidSolver.step(this.particles, this.gravity.x, this.gravity.y, dt);
        return;
      }
      const drag = Math.exp(-0.65 * dt);
      for (const p of this.particles) {
        p.vx = (p.vx + this.gravity.x * 360 * dt) * drag;
        p.vy = (p.vy + this.gravity.y * 360 * dt) * drag;
        const speed = Math.hypot(p.vx, p.vy);
        if (speed > 600) { p.vx *= 600 / speed; p.vy *= 600 / speed; }
        p.x += p.vx * dt; p.y += p.vy * dt;
        this._contain(p, true);
      }
      // Small preview populations use bounded pairwise contacts. The experiment
      // handles each radius/mass independently, preserving the pendant's visual
      // overlap (physical radius ~half the drawn radius). Firmware differs.
      for (let pass = 0; pass < 2; pass++) {
        for (let i = 0; i < this.particles.length; i++) for (let j = i + 1; j < this.particles.length; j++) {
          const a = this.particles[i], b = this.particles[j];
          let dx = b.x - a.x, dy = b.y - a.y;
          const contact = (a.radius + b.radius) * 0.52;
          const distance2 = dx * dx + dy * dy;
          if (distance2 >= contact * contact) continue;
          let distance = Math.sqrt(distance2);
          if (distance < 0.0001) { dx = (i + j) % 2 ? 1 : 0; dy = dx ? 0 : 1; distance = 1; }
          const nx = dx / distance, ny = dy / distance;
          const shareA = b.radius * b.radius / (a.radius * a.radius + b.radius * b.radius);
          const shareB = 1 - shareA;
          const correction = Math.max(0, contact - Math.sqrt(distance2)) * 0.65;
          a.x -= nx * correction * shareA; a.y -= ny * correction * shareA;
          b.x += nx * correction * shareB; b.y += ny * correction * shareB;
          const closing = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny;
          if (closing < 0) {
            const impulse = -closing * 0.92;
            a.vx -= nx * impulse * shareA; a.vy -= ny * impulse * shareA;
            b.vx += nx * impulse * shareB; b.vy += ny * impulse * shareB;
          }
        }
        for (const p of this.particles) this._contain(p, true);
      }
    }

    step(seconds) {
      if (!Number.isFinite(seconds) || seconds <= 0) return this;
      let left = Math.min(seconds, 0.1);
      while (left > 0.000001) {
        const dt = Math.min(left, 1 / 120);
        this.time += dt;
        if (this.state === 'saver') this._saverStep(dt);
        else {
          this._fluidStep(dt);
          if (this.state === 'resting') {
            this._restElapsed += dt;
            this.restProgress = Math.min(1, this._restElapsed / this.restSeconds);
            const center = this._centroid(), blend = 1 - Math.exp(-dt * 3);
            this._restCenter.x = mix(this._restCenter.x, center.x, blend);
            this._restCenter.y = mix(this._restCenter.y, center.y, blend);
            if (this._restElapsed + 1e-9 >= this.restSeconds) this._enterSaver(true, true);
          }
        }
        left -= dt;
      }
      return this;
    }

    snapshot() {
      return { state: this.state, effect: this.effect, time: this.time,
        restProgress: this.restProgress, down: { ...this.down }, gravity: { ...this.gravity },
        sizePolicy: this.sizePolicy, physicsModel: this.physicsModel, saverTime: this._saverTime,
        particles: this.particles.map(p => ({ id: p.id, x: p.x, y: p.y,
          vx: p.vx, vy: p.vy, radius: p.radius, angle: p.angle,
          angularVelocity: p.angularVelocity, color: p.color, shape: p.shape,
          opacity: p.opacity, shapeWeights: p.shapeWeights.slice() })) };
    }
  }
  return { Engine, EFFECTS, DEVICE_EFFECTS, SHAPES };
});
