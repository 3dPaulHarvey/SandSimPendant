/* Mixed-radius browser extension of Gravity_Sand/SandSimulation.h.
 * Same integration, double-density relaxation, viscosity and wall response in
 * the equal-radius limit. This JS extension is not uploaded device firmware.
 * Distances are pixels; a drawn radius is twice its circular physical radius.
 */
(function (host, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else host.FluidLabPhysics = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const constants = Object.freeze({
    acceleration: 1800, maxSpeed: 1200, restDensity: 2.2,
    pressure: 20000, nearPressure: 35000, maxAttraction: 6000,
    viscosity: 5, airDamping: .55, iterations: 2,
    wallRestitution: .32, wallFriction: .005, wallBounceMinSpeed: 35,
    maxSubstepSeconds: 1 / 240, maxFrameSeconds: .05,
    maxSubsteps: 96, travelFraction: .95, physicalRadiusScale: .5
  });
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  class Solver {
    constructor(options = {}) {
      this.boundaryRadius = options.boundaryRadius || 116;
      this.pressureScale = options.pressureScale === undefined ? 1 : options.pressureScale;
      this.stats = { candidatePairs: 0, neighborPairs: 0, substeps: 0,
        maxDensity: 0, maxOverlap: 0, simulatedSeconds: 0, invalidInput: false };
    }

    _valid(particles) {
      return Array.isArray(particles) && particles.length <= 120 && particles.every(p =>
        Number.isFinite(p.x) && Number.isFinite(p.y) && Number.isFinite(p.vx) &&
        Number.isFinite(p.vy) && Number.isFinite(p.radius) && p.radius >= 2 && p.radius <= 22);
    }

    _properties(particles) {
      return particles.map(p => {
        const radius = p.radius * constants.physicalRadiusScale;
        return { radius, mass: radius * radius, scale: radius / 2.5,
          wallLimit: this.boundaryRadius - radius };
      });
    }

    _pairs(particles, properties) {
      if (!particles.length) return { pairs: [], candidates: 0 };
      // A pair's support is 3(ri+rj), hence at most 6*rmax. A 3x3 search
      // with that cell width cannot omit a supported pair, even for 11:1 radii.
      const cell = 6 * Math.max(...properties.map(p => p.radius));
      const bins = new Map();
      const locations = particles.map((p, i) => {
        const x = Math.floor(p.x / cell), y = Math.floor(p.y / cell), key = x + ',' + y;
        if (!bins.has(key)) bins.set(key, []);
        bins.get(key).push(i);
        return { x, y };
      });
      const pairs = [];
      let candidates = 0;
      for (let i = 0; i < particles.length; i++) {
        const { x, y } = locations[i];
        for (let row = y - 1; row <= y + 1; row++) for (let col = x - 1; col <= x + 1; col++) {
          const members = bins.get(col + ',' + row);
          if (!members) continue;
          for (const j of members) {
            if (j <= i) continue;
            candidates++;
            const dx = particles[j].x - particles[i].x, dy = particles[j].y - particles[i].y;
            const sumRadius = properties[i].radius + properties[j].radius;
            const support = 3 * sumRadius;
            if (dx * dx + dy * dy < support * support) pairs.push({ i, j,
              support, separation: .9 * sumRadius, distance: Math.hypot(dx, dy) });
          }
        }
      }
      return { pairs, candidates };
    }

    _measure(properties, pairs) {
      const scale = Number.isFinite(this.pressureScale) ? clamp(this.pressureScale, 0, 2) : 1;
      const measured = properties.map(p => ({ density: 0, nearDensity: 0,
        pressure: 0, nearPressure: 0, physicalRadius: p.radius, wallLimit: p.wallLimit }));
      for (const pair of pairs) {
        const { i, j, distance, support } = pair;
        const q = 1 - distance / support, q2 = q * q, q3 = q2 * q;
        const sumRadius = properties[i].radius + properties[j].radius;
        // Neighbor area / squared pair-mean radius. Equal-size neighbors weigh
        // one; many tiny neighbors cannot masquerade as equally large bodies.
        const weightI = 4 * properties[j].mass / (sumRadius * sumRadius);
        const weightJ = 4 * properties[i].mass / (sumRadius * sumRadius);
        measured[i].density += q2 * weightI; measured[j].density += q2 * weightJ;
        measured[i].nearDensity += q3 * weightI; measured[j].nearDensity += q3 * weightJ;
      }
      for (let i = 0; i < measured.length; i++) {
        const p = measured[i], sizeScale = properties[i].scale;
        p.pressure = Math.max(-constants.maxAttraction * sizeScale,
          constants.pressure * sizeScale * (p.density - constants.restDensity)) * scale;
        p.nearPressure = constants.nearPressure * sizeScale * p.nearDensity * scale;
      }
      return measured;
    }

    // Geometry-only inspection: no particle state or solver counters change.
    neighbors(particles) {
      if (!this._valid(particles)) return [];
      return this._pairs(particles, this._properties(particles)).pairs;
    }

    diagnostics(particles) {
      if (!this._valid(particles)) return [];
      const properties = this._properties(particles);
      return this._measure(properties, this._pairs(particles, properties).pairs);
    }

    inspect(particles, index) {
      if (!this._valid(particles) || !Number.isInteger(index) || !particles[index]) return null;
      const properties = this._properties(particles), { pairs } = this._pairs(particles, properties);
      const measured = this._measure(properties, pairs);
      const neighborDetails = pairs.filter(pair => pair.i === index || pair.j === index).map(pair => ({
        index: pair.i === index ? pair.j : pair.i, support: pair.support,
        separation: pair.separation, distance: pair.distance
      }));
      return { ...measured[index],
        supportRadius: 3 * (properties[index].radius + Math.max(...properties.map(p => p.radius))),
        neighbors: neighborDetails.map(pair => pair.index), neighborDetails };
    }

    _project(p, property) {
      const distance = Math.hypot(p.x, p.y);
      if (distance > property.wallLimit) {
        p.x *= property.wallLimit / distance;
        p.y *= property.wallLimit / distance;
      }
    }

    _limit(p) {
      const speed = Math.hypot(p.vx, p.vy);
      if (speed > constants.maxSpeed) {
        p.vx *= constants.maxSpeed / speed; p.vy *= constants.maxSpeed / speed;
      }
    }

    _relax(particles, properties, dt) {
      const { pairs } = this._pairs(particles, properties);
      const measured = this._measure(properties, pairs);
      const deltas = particles.map(() => ({ x: 0, y: 0 }));
      const timeScale = .5 * dt * dt / constants.iterations;
      for (const pair of pairs) {
        const { i, j, distance, support, separation } = pair;
        const a = particles[i], b = particles[j], q = 1 - distance / support;
        let nx, ny;
        if (distance > .0001) { nx = (b.x - a.x) / distance; ny = (b.y - a.y) / distance; }
        else { nx = (i + j) % 2 ? 1 : 0; ny = nx ? 0 : 1; }
        let displacement = timeScale * ((measured[i].pressure + measured[j].pressure) * q +
          (measured[i].nearPressure + measured[j].nearPressure) * q * q);
        if (distance < separation) displacement = Math.max(displacement, (separation - distance) * .5);
        // Equal sizes reproduce the firmware's equal/opposite displacement.
        // Unequal sizes preserve sum(m_i * delta_i), with m proportional to area.
        const totalMass = properties[i].mass + properties[j].mass;
        const moveI = displacement * 2 * properties[j].mass / totalMass;
        const moveJ = displacement * 2 * properties[i].mass / totalMass;
        deltas[i].x -= nx * moveI; deltas[i].y -= ny * moveI;
        deltas[j].x += nx * moveJ; deltas[j].y += ny * moveJ;
      }
      // One shared factor preserves that mass-weighted symmetry while respecting
      // every body's size-dependent correction bound (0.6*r, as in firmware).
      let correctionScale = 1;
      for (let i = 0; i < deltas.length; i++) {
        const length = Math.hypot(deltas[i].x, deltas[i].y);
        if (length > 0) correctionScale = Math.min(correctionScale, .6 * properties[i].radius / length);
      }
      for (let i = 0; i < particles.length; i++) {
        particles[i].x += deltas[i].x * correctionScale;
        particles[i].y += deltas[i].y * correctionScale;
        this._project(particles[i], properties[i]);
      }
    }

    _advance(particles, properties, gx, gy, dt) {
      const damping = 1 / (1 + constants.airDamping * dt), predicted = [];
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        p.vx = (p.vx + gx * constants.acceleration * dt) * damping;
        p.vy = (p.vy + gy * constants.acceleration * dt) * damping;
        this._limit(p);
        p.x += p.vx * dt; p.y += p.vy * dt;
        predicted.push({ x: p.x, y: p.y });
        this._project(p, properties[i]);
      }
      for (let pass = 0; pass < constants.iterations; pass++) this._relax(particles, properties, dt);
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        let vx = p.vx + (p.x - predicted[i].x) / dt, vy = p.vy + (p.y - predicted[i].y) / dt;
        const distance = Math.hypot(p.x, p.y);
        if (distance >= properties[i].wallLimit - .01) {
          const nx = p.x / distance, ny = p.y / distance;
          const incoming = p.vx * nx + p.vy * ny, normal = vx * nx + vy * ny;
          const bounce = incoming > constants.wallBounceMinSpeed ? -constants.wallRestitution * incoming : 0;
          if (normal > bounce) { vx += (bounce - normal) * nx; vy += (bounce - normal) * ny; }
          const radial = vx * nx + vy * ny;
          vx -= (vx - radial * nx) * constants.wallFriction;
          vy -= (vy - radial * ny) * constants.wallFriction;
        }
        p.vx = vx; p.vy = vy;
      }
      const { pairs, candidates } = this._pairs(particles, properties);
      const deltas = particles.map(() => ({ x: 0, y: 0 }));
      for (const { i, j, distance, support } of pairs) {
        const q = 1 - distance / support;
        const amount = Math.min(.025, constants.viscosity * dt * q * .5);
        const dx = (particles[j].vx - particles[i].vx) * amount;
        const dy = (particles[j].vy - particles[i].vy) * amount;
        const totalMass = properties[i].mass + properties[j].mass;
        const shareI = 2 * properties[j].mass / totalMass, shareJ = 2 * properties[i].mass / totalMass;
        deltas[i].x += dx * shareI; deltas[i].y += dy * shareI;
        deltas[j].x -= dx * shareJ; deltas[j].y -= dy * shareJ;
      }
      for (let i = 0; i < particles.length; i++) {
        particles[i].vx += deltas[i].x; particles[i].vy += deltas[i].y;
        this._limit(particles[i]);
      }
      const measured = this._measure(properties, pairs);
      this.stats.candidatePairs = candidates;
      this.stats.neighborPairs = pairs.length;
      this.stats.maxDensity = measured.reduce((maximum, p) => Math.max(maximum, p.density), 0);
      this.stats.maxOverlap = pairs.reduce((maximum, p) => Math.max(maximum, p.separation - p.distance), 0);
    }

    step(particles, gx, gy, seconds) {
      this.stats = { candidatePairs: 0, neighborPairs: 0, substeps: 0,
        maxDensity: 0, maxOverlap: 0, simulatedSeconds: 0, invalidInput: false };
      if (!this._valid(particles) || !Number.isFinite(gx) || !Number.isFinite(gy) || !Number.isFinite(seconds)) {
        this.stats.invalidInput = true; return this;
      }
      if (seconds <= 0 || !particles.length) return this;
      const magnitude = Math.hypot(gx, gy);
      if (magnitude > 2) { gx *= 2 / magnitude; gy *= 2 / magnitude; }
      if (magnitude < .012) gx = gy = 0;
      const properties = this._properties(particles);
      // Two fast bodies may approach at twice the largest individual speed.
      // Half the firmware travel bound prevents the smallest pair crossing
      // each other in one tick; 96 ticks cover the supported worst case.
      const travel = .5 * 1.8 * Math.min(...properties.map(p => p.radius)) * constants.travelFraction;
      let left = Math.min(seconds, constants.maxFrameSeconds);
      while (left > 1e-9 && this.stats.substeps < constants.maxSubsteps) {
        let fastest = 0;
        for (const p of particles) fastest = Math.max(fastest, Math.min(constants.maxSpeed, Math.hypot(p.vx, p.vy)));
        const predictedSpeed = Math.min(constants.maxSpeed, fastest + Math.hypot(gx, gy) * constants.acceleration * constants.maxSubstepSeconds);
        const dt = Math.min(left, constants.maxSubstepSeconds, travel / Math.max(1, predictedSpeed));
        this._advance(particles, properties, gx, gy, dt);
        this.stats.substeps++; this.stats.simulatedSeconds += dt;
        left -= dt;
      }
      return this;
    }
  }
  return { Solver, constants };
});
