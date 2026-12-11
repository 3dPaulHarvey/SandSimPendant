(function (root, factory) {
  const structures = typeof module === 'object' && module.exports
    ? require('./structures.js') : root.SimCircleStructures;
  const api = factory(structures);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SimCircleAsteroids = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (structures) {
  'use strict';

  const SIZE = 240;
  const VIEW_RADIUS = 116;
  const FIXED_STEP = 1 / 120;
  const MAX_SPEED = 48;
  const BOOST_SPEED = MAX_SPEED * 2;
  const BOOST_DURATION = 2;
  const MAX_ASTEROIDS = 64;
  const MAX_BULLETS = 32;
  const MAX_PARTICLES = 120;
  const MAX_STRUCTURES = 6;
  const SHIP_WALL_RADIUS = 10;
  // Normalized tilt 1 represents .65g; flight starts at .22g and stops at .18g.
  const TILT_ENGAGE = .22 / .65;
  const TILT_RELEASE = .18 / .65;
  const TAU = Math.PI * 2;
  const RADII = [0, 7, 14, 22];
  const SCORE = [0, 100, 50, 20];

  function clamp(value, lo, hi) { return Math.max(lo, Math.min(hi, value)); }
  function wrapAngle(value) {
    value = (value + Math.PI) % TAU;
    if (value < 0) value += TAU;
    return value - Math.PI;
  }

  // Relative swept contact: moving bullets cannot tunnel through moving rocks.
  function segmentCircleHit(ax, ay, bx, by, radius) {
    const c = ax * ax + ay * ay - radius * radius;
    if (c <= 0) return 0;
    const dx = bx - ax, dy = by - ay;
    const a = dx * dx + dy * dy;
    if (a < 1e-12) return Infinity;
    const b = 2 * (ax * dx + ay * dy);
    const discriminant = b * b - 4 * a * c;
    if (discriminant < 0) return Infinity;
    const t = (-b - Math.sqrt(discriminant)) / (2 * a);
    return t >= 0 && t <= 1 ? t : Infinity;
  }

  function rotateQuarter(x, y, quarter) {
    switch (quarter & 3) {
      case 1: return { x: -y, y: x };
      case 2: return { x: -x, y: -y };
      case 3: return { x: y, y: -x };
      default: return { x, y };
    }
  }

  function nearestPoint(px, py, ax, ay, bx, by) {
    const dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
    const t = length2 > 0 ? clamp(((px - ax) * dx + (py - ay) * dy) / length2, 0, 1) : 0;
    return { x: ax + t * dx, y: ay + t * dy };
  }

  // Swept point against the line's rounded collision envelope. Both endpoint
  // circles and the connecting strip participate, so fast shots cannot tunnel.
  function capsuleHit(ax, ay, bx, by, wall, radius) {
    const nearest = nearestPoint(ax, ay, wall.ax, wall.ay, wall.bx, wall.by);
    if ((ax - nearest.x) ** 2 + (ay - nearest.y) ** 2 <= radius * radius) return 0;
    let hit = Math.min(
      segmentCircleHit(ax - wall.ax, ay - wall.ay, bx - wall.ax, by - wall.ay, radius),
      segmentCircleHit(ax - wall.bx, ay - wall.by, bx - wall.bx, by - wall.by, radius));
    const dx = wall.bx - wall.ax, dy = wall.by - wall.ay, length = Math.hypot(dx, dy);
    if (length < 1e-9) return hit;
    const ux = dx / length, uy = dy / length;
    const normal0 = -(ax - wall.ax) * uy + (ay - wall.ay) * ux;
    const normal1 = -(bx - wall.ax) * uy + (by - wall.ay) * ux;
    if (Math.abs(normal1 - normal0) > 1e-9) for (const side of [-1, 1]) {
      const t = (side * radius - normal0) / (normal1 - normal0);
      if (t < 0 || t > 1) continue;
      const along = (ax + (bx - ax) * t - wall.ax) * ux + (ay + (by - ay) * t - wall.ay) * uy;
      if (along >= 0 && along <= length) hit = Math.min(hit, t);
    }
    return hit;
  }

  class Game {
    constructor(options) {
      options = options || {};
      this.seed = (options.seed === undefined ? 0xA57E201D : options.seed) >>> 0;
      this.invulnerable = !!options.invulnerable;
      this.autoFire = false;
      this.reset();
    }

    random() {
      // Mulberry32: seeded replay has no dependence on wall time or Math.random.
      let x = this._randomState += 0x6D2B79F5;
      x = Math.imul(x ^ (x >>> 15), x | 1);
      x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
      this._randomState >>>= 0;
      return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
    }

    reset() {
      this._randomState = this.seed;
      this._nextId = 1;
      this._accumulator = 0;
      this._fireCooldown = 0;
      this._spawnDistance = 0;
      this._structureDistance = 0;
      this._structureRandomState = (this.seed ^ 0x91E10DA5) >>> 0;
      this._nextStructureId = 1;
      this._firing = false;
      this._tiltEngaged = false;
      this.state = 'ready';
      this.time = 0;
      this.score = 0;
      this.lives = 3;
      this.distance = 0;
      this.speed = 0;
      this.boostSeconds = 0;
      this.camera = { x: 0, y: 0 };
      this.ship = { x: 0, y: 0, angle: -Math.PI / 2, vx: 0, vy: 0,
        invulnerable: 2.4, thrust: 0 };
      this.tilt = { x: 0, y: 0, strength: 0 };
      this.asteroids = [];
      this.structures = [];
      this.bullets = [];
      this.particles = [];
      this.events = [];
      this.stats = { spawned: 0, culled: 0, shots: 0, hits: 0, collisions: 0 };
      this._addStructure(150, -100, 0, 0);
      this._addStructure(0, -360, 1, 0);
      this._seedField();
      return this;
    }

    start() {
      this.reset();
      this.state = 'playing';
      this._event('start', { x: 0, y: 0 });
      return this;
    }

    setTilt(x, y) {
      if (!Number.isFinite(x) || !Number.isFinite(y)) x = y = 0;
      x = clamp(x, -1000, 1000);
      y = clamp(y, -1000, 1000);
      const length = Math.hypot(x, y);
      if (length > 1) { x /= length; y /= length; }
      this.tilt.x = x;
      this.tilt.y = y;
      const magnitude = Math.min(length, 1);
      if (this._tiltEngaged) {
        if (magnitude <= TILT_RELEASE) this._tiltEngaged = false;
      } else if (magnitude >= TILT_ENGAGE) this._tiltEngaged = true;
      this.tilt.strength = this._tiltEngaged
        ? clamp((magnitude - TILT_RELEASE) / (1 - TILT_RELEASE), 0, 1) : 0;
      return this;
    }

    setFiring(active) { this._firing = !!active; return this; }

    boost() {
      if (this.state !== 'playing') return false;
      this.boostSeconds = BOOST_DURATION;
      return true;
    }

    bomb() {
      if (this.state !== 'playing') return false;
      this.particles.length = 0;
      this._burst(this.camera.x, this.camera.y, 16, true);
      for (let i = this.asteroids.length - 1; i >= 0; --i) {
        const rock = this.asteroids[i];
        if (Math.hypot(rock.x - this.camera.x, rock.y - this.camera.y) > VIEW_RADIUS + rock.radius + 5) continue;
        this.score += SCORE[rock.tier];
        ++this.stats.hits;
        this._burst(rock.x, rock.y, rock.tier * 5 + 3, false);
        this.asteroids.splice(i, 1);
      }
      return true;
    }

    _addStructure(x, y, kind, quarter = 0) {
      if (this.structures.length >= MAX_STRUCTURES) return null;
      const structure = { id: this._nextStructureId++, x, y, kind: kind & 3, quarter: quarter & 3, broken: 0 };
      this.structures.push(structure);
      return structure;
    }

    structureSegments(structure) {
      const preset = structures.presets[structure.kind];
      return preset.segments.filter(segment => segment.kind < 1 || segment.kind > 2 || !(structure.broken & (1 << segment.bit)))
        .map(segment => {
          const a = rotateQuarter(segment.ax, segment.ay, structure.quarter);
          const b = rotateQuarter(segment.bx, segment.by, structure.quarter);
          return { ax: a.x + structure.x, ay: a.y + structure.y,
            bx: b.x + structure.x, by: b.y + structure.y, kind: segment.kind, bit: segment.bit };
        });
    }

    previewStructure(kind) {
      // The selector places the ship at an entrance; normal flight stays endless.
      kind = clamp(kind | 0, 0, 3);
      this.structures.length = this.bullets.length = this.particles.length = 0;
      this._structureDistance = this._spawnDistance = 0;
      this.camera.x = this.camera.y = 0;
      this.ship.vx = this.ship.vy = this.speed = 0;
      this.boostSeconds = 0;
      this.ship.angle = -Math.PI / 2;
      this.setTilt(0, 0);
      const positions = [[0,-85],[0,-125],[-152,-45],[0,-65]];
      const structure = this._addStructure(positions[kind][0], positions[kind][1], kind, 0);
      this.asteroids = this.asteroids.filter(rock => Math.hypot(rock.x, rock.y) > 94 && this._clearOfStructures(rock.x, rock.y, rock.radius));
      return structure;
    }

    _structureRandom() {
      let x = this._structureRandomState += 0x6D2B79F5;
      x = Math.imul(x ^ (x >>> 15), x | 1);
      x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
      this._structureRandomState >>>= 0;
      return ((x ^ (x >>> 14)) >>> 8) / 16777216;
    }

    _spawnStructure() {
      if (this.structures.length >= MAX_STRUCTURES) return;
      const heading = this.speed > .5 ? Math.atan2(this.ship.vy, this.ship.vx) : this.ship.angle;
      for (let attempt = 0; attempt < 8; ++attempt) {
        const kind = Math.floor(this._structureRandom() * 4);
        const quarter = Math.floor(this._structureRandom() * 4);
        const radius = structures.presets[kind].radius;
        const angle = heading + (this._structureRandom() - .5);
        const range = VIEW_RADIUS + radius + 24;
        const x = this.camera.x + Math.cos(angle) * range, y = this.camera.y + Math.sin(angle) * range;
        if (this.structures.some(other => Math.hypot(x - other.x, y - other.y) < radius + structures.presets[other.kind].radius + 40)) continue;
        this.asteroids = this.asteroids.filter(rock => {
          if (Math.hypot(rock.x - x, rock.y - y) >= radius + 30) return true;
          ++this.stats.culled;
          return false;
        });
        this._addStructure(x, y, kind, quarter);
        break;
      }
    }

    _resolveWalls(body, radius) {
      // Boosted substeps move at most 0.8px, within the 10px hull envelope.
      // Project out of overlap and remove only inward velocity: the ship slides.
      for (let pass = 0; pass < 3; ++pass) {
        let contact = false;
        for (const structure of this.structures) {
          if (Math.hypot(body.x - structure.x, body.y - structure.y) > structures.presets[structure.kind].radius + radius) continue;
          for (const wall of this.structureSegments(structure)) {
            if (wall.kind === 3) continue;
            const nearest = nearestPoint(body.x, body.y, wall.ax, wall.ay, wall.bx, wall.by);
            let nx = body.x - nearest.x, ny = body.y - nearest.y;
            const length = Math.hypot(nx, ny);
            if (length >= radius) continue;
            if (length > 1e-4) { nx /= length; ny /= length; }
            else {
              nx = wall.ay - wall.by; ny = wall.bx - wall.ax;
              const size = Math.hypot(nx, ny) || 1; nx /= size; ny /= size;
              if (nx * body.vx + ny * body.vy > 0) { nx = -nx; ny = -ny; }
            }
            body.x = nearest.x + nx * (radius + .001);
            body.y = nearest.y + ny * (radius + .001);
            const into = body.vx * nx + body.vy * ny;
            if (into < 0) { body.vx -= into * nx; body.vy -= into * ny; }
            contact = true;
          }
        }
        if (!contact) break;
      }
    }

    _clearOfStructures(x, y, radius) {
      return this.structures.every(structure => Math.hypot(x - structure.x, y - structure.y) >= structures.presets[structure.kind].radius + radius + 8);
    }

    step(dt) {
      if (!Number.isFinite(dt) || dt <= 0 || this.state === 'ready') return;
      this._accumulator += Math.min(dt, 0.1);
      let steps = 0;
      while (this._accumulator + 1e-10 >= FIXED_STEP && steps < 12) {
        this._accumulator = Math.max(0, this._accumulator - FIXED_STEP);
        this._stepFixed(FIXED_STEP);
        ++steps;
      }
    }

    _event(type, details) {
      if (this.events.length >= 64) this.events.shift();
      this.events.push(Object.assign({ type: type, time: this.time }, details));
    }

    _makeAsteroid(x, y, tier, reason, velocity) {
      if (this.asteroids.length >= MAX_ASTEROIDS) return null;
      tier = clamp(tier | 0, 1, 3);
      const count = tier === 1 ? 7 : 10;
      const vertices = [];
      for (let i = 0; i < count; ++i) vertices.push(0.69 + this.random() * 0.31);
      const drift = this.random() * TAU;
      const driftSpeed = 0.8 + this.random() * 2.7;
      const asteroid = {
        id: this._nextId++, x: x, y: y, prevX: x, prevY: y,
        radius: RADII[tier], tier: tier, angle: this.random() * TAU,
        spin: (this.random() - 0.5) * 0.60,
        vx: velocity ? velocity.x : Math.cos(drift) * driftSpeed,
        vy: velocity ? velocity.y : Math.sin(drift) * driftSpeed,
        vertices: vertices, seen: reason === 'split', initial: reason === 'initial'
      };
      this.asteroids.push(asteroid);
      ++this.stats.spawned;
      this._event('spawn', { id: asteroid.id, x: x, y: y, radius: asteroid.radius,
        reason: reason, cameraX: this.camera.x, cameraY: this.camera.y,
        travelX: this.ship.vx, travelY: this.ship.vy });
      return asteroid;
    }

    _seedField() {
      for (let i = 0; i < 28; ++i) {
        const tier = this.random() < 0.64 ? 3 : (this.random() < 0.70 ? 2 : 1);
        let x = 0, y = 0, placed = false;
        for (let attempt = 0; attempt < 35; ++attempt) {
          const angle = this.random() * TAU;
          const distance = Math.sqrt(66 * 66 + this.random() * (198 * 198 - 66 * 66));
          x = Math.cos(angle) * distance;
          y = Math.sin(angle) * distance;
          placed = this._clearOfStructures(x, y, RADII[tier]) && this.asteroids.every(function (other) {
            return Math.hypot(x - other.x, y - other.y) > RADII[tier] + other.radius + 7;
          });
          if (placed) break;
        }
        if (placed) this._makeAsteroid(x, y, tier, 'initial');
      }
    }

    _spawnAhead() {
      if (this.asteroids.length >= 42) return;
      const heading = this.speed > 0.5 ? Math.atan2(this.ship.vy, this.ship.vx) : this.ship.angle;
      const tier = this.random() < 0.72 ? 3 : 2;
      for (let attempt = 0; attempt < 8; ++attempt) {
        const angle = heading + (this.random() - 0.5) * 2.05;
        const radius = VIEW_RADIUS + RADII[tier] + 14 + this.random() * 28;
        const x = this.camera.x + Math.cos(angle) * radius;
        const y = this.camera.y + Math.sin(angle) * radius;
        if (!this._clearOfStructures(x, y, RADII[tier])) continue;
        if (this.asteroids.some(function (other) {
          return Math.hypot(x - other.x, y - other.y) < (RADII[tier] + other.radius) * 0.9;
        })) continue;
        this._makeAsteroid(x, y, tier, 'field');
        break;
      }
    }

    _shoot() {
      if (this.bullets.length >= MAX_BULLETS) return;
      const dx = Math.cos(this.ship.angle), dy = Math.sin(this.ship.angle);
      const bullet = { id: this._nextId++,
        x: this.camera.x + dx * 10, y: this.camera.y + dy * 10,
        vx: dx * 190 + this.ship.vx, vy: dy * 190 + this.ship.vy,
        life: 0.95, maxLife: 0.95 };
      this.bullets.push(bullet);
      ++this.stats.shots;
      this._event('shot', { x: bullet.x, y: bullet.y, angle: this.ship.angle });
    }

    _burst(x, y, count, bright) {
      for (let i = 0; i < count && this.particles.length < MAX_PARTICLES; ++i) {
        const angle = this.random() * TAU;
        const speed = 14 + this.random() * 46;
        const life = 0.28 + this.random() * 0.45;
        this.particles.push({ x: x, y: y, vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed, life: life, maxLife: life, bright: !!bright });
      }
    }

    _destroyAsteroid(index) {
      const asteroid = this.asteroids[index];
      this.asteroids.splice(index, 1);
      this.score += SCORE[asteroid.tier];
      ++this.stats.hits;
      this._burst(asteroid.x, asteroid.y, asteroid.tier * 5 + 3, false);
      this._event('destroy', { id: asteroid.id, x: asteroid.x, y: asteroid.y,
        tier: asteroid.tier, score: SCORE[asteroid.tier] });
      if (asteroid.tier > 1) {
        const axis = this.random() * TAU;
        const dx = Math.cos(axis), dy = Math.sin(axis);
        const childTier = asteroid.tier - 1;
        for (const direction of [-1, 1]) {
          this._makeAsteroid(asteroid.x + dx * direction * RADII[childTier] * 0.5,
            asteroid.y + dy * direction * RADII[childTier] * 0.5, childTier, 'split', {
              x: asteroid.vx + dx * direction * (9 + this.random() * 7),
              y: asteroid.vy + dy * direction * (9 + this.random() * 7)
            });
        }
      }
    }

    _stepFixed(dt) {
      this.time += dt;
      const previousCameraX = this.camera.x, previousCameraY = this.camera.y;
      if (this.state === 'playing') {
        if (this.tilt.strength > 0) {
          const desired = Math.atan2(this.tilt.y, this.tilt.x);
          const change = clamp(wrapAngle(desired - this.ship.angle), -8 * dt, 8 * dt);
          this.ship.angle = wrapAngle(this.ship.angle + change);
        }
        const boosting = this.boostSeconds > 0;
        this.ship.thrust = boosting ? 1 : this.tilt.strength;
        const targetSpeed = boosting ? BOOST_SPEED : MAX_SPEED * Math.pow(this.tilt.strength, 1.2);
        this.boostSeconds = Math.max(0, this.boostSeconds - dt);
        if (this.boostSeconds < 1e-5) this.boostSeconds = 0;
        const damping = 1 - Math.exp(-(targetSpeed > 0 ? 12 : 18) * dt);
        this.ship.vx += (Math.cos(this.ship.angle) * targetSpeed - this.ship.vx) * damping;
        this.ship.vy += (Math.sin(this.ship.angle) * targetSpeed - this.ship.vy) * damping;
        this.speed = Math.hypot(this.ship.vx, this.ship.vy);
        if (!targetSpeed && this.speed < 0.05) this.ship.vx = this.ship.vy = this.speed = 0;
        this.camera.x += this.ship.vx * dt;
        this.camera.y += this.ship.vy * dt;
        const shipBody = { x: this.camera.x, y: this.camera.y, vx: this.ship.vx, vy: this.ship.vy };
        this._resolveWalls(shipBody, SHIP_WALL_RADIUS);
        this.camera.x = shipBody.x; this.camera.y = shipBody.y;
        this.ship.vx = shipBody.vx; this.ship.vy = shipBody.vy;
        this.speed = Math.hypot(this.ship.vx, this.ship.vy);
        const travelled = Math.hypot(this.camera.x - previousCameraX, this.camera.y - previousCameraY);
        this.distance += travelled;
        this._spawnDistance += travelled;
        this._structureDistance += travelled;
        this.ship.invulnerable = Math.max(0, this.ship.invulnerable - dt);
        this._fireCooldown = Math.max(0, this._fireCooldown - dt);
        if ((this._firing || (this.autoFire && this.tilt.strength > 0)) && this._fireCooldown <= 0) {
          this._shoot();
          this._fireCooldown = 0.18;
        }
      }

      for (let i = this.asteroids.length - 1; i >= 0; --i) {
        const asteroid = this.asteroids[i];
        asteroid.prevX = asteroid.x;
        asteroid.prevY = asteroid.y;
        asteroid.x += asteroid.vx * dt;
        asteroid.y += asteroid.vy * dt;
        this._resolveWalls(asteroid, asteroid.radius * .86 + 1.1);
        asteroid.angle = wrapAngle(asteroid.angle + asteroid.spin * dt);
        const distance = Math.hypot(asteroid.x - this.camera.x, asteroid.y - this.camera.y);
        if (distance < VIEW_RADIUS + asteroid.radius) asteroid.seen = true;
        const outerEdge = distance - asteroid.radius;
        if ((asteroid.seen && outerEdge > VIEW_RADIUS + 8) || outerEdge > VIEW_RADIUS + 92) {
          this.asteroids.splice(i, 1);
          ++this.stats.culled;
          this._event('despawn', { id: asteroid.id, x: asteroid.x, y: asteroid.y });
        }
      }

      if (this.state === 'playing') {
        while (this._spawnDistance >= 21) {
          this._spawnDistance -= 21;
          this._spawnAhead();
        }
        this.structures = this.structures.filter(structure => Math.hypot(structure.x - this.camera.x, structure.y - this.camera.y) <= structures.presets[structure.kind].radius + 520);
        while (this._structureDistance >= 240) {
          this._structureDistance -= 240;
          this._spawnStructure();
        }
      }

      for (let i = this.bullets.length - 1; i >= 0; --i) {
        const bullet = this.bullets[i];
        const nextX = bullet.x + bullet.vx * dt, nextY = bullet.y + bullet.vy * dt;
        let earliest = Infinity, hitIndex = -1, hitStructure = null, hitWall = null;
        for (let j = 0; j < this.asteroids.length; ++j) {
          const asteroid = this.asteroids[j];
          const contact = segmentCircleHit(bullet.x - asteroid.prevX, bullet.y - asteroid.prevY,
            nextX - asteroid.x, nextY - asteroid.y, asteroid.radius * 0.86 + 1);
          if (contact < earliest) { earliest = contact; hitIndex = j; }
        }
        for (const structure of this.structures) {
          for (const wall of this.structureSegments(structure)) {
            if (wall.kind === 3) continue;
            const contact = capsuleHit(bullet.x, bullet.y, nextX, nextY, wall, 2);
            if (contact < earliest) { earliest = contact; hitIndex = -1; hitStructure = structure; hitWall = wall; }
          }
        }
        bullet.life -= dt;
        if (hitStructure) {
          if (hitWall.kind === 1 || hitWall.kind === 2) hitStructure.broken |= 1 << hitWall.bit;
          this._burst(bullet.x + (nextX - bullet.x) * earliest, bullet.y + (nextY - bullet.y) * earliest, hitWall.kind ? 10 : 2, false);
          this.bullets.splice(i, 1);
        } else if (hitIndex >= 0) {
          this._destroyAsteroid(hitIndex);
          this.bullets.splice(i, 1);
        } else {
          bullet.x = nextX;
          bullet.y = nextY;
          if (bullet.life <= 0 || Math.hypot(nextX - this.camera.x, nextY - this.camera.y) > VIEW_RADIUS + 18) {
            this.bullets.splice(i, 1);
          }
        }
      }

      if (this.state === 'playing' && !this.invulnerable && this.ship.invulnerable <= 0) {
        for (const asteroid of this.asteroids) {
          const contact = segmentCircleHit(previousCameraX - asteroid.prevX,
            previousCameraY - asteroid.prevY, this.camera.x - asteroid.x,
            this.camera.y - asteroid.y, asteroid.radius * 0.82 + 4);
          if (contact !== Infinity) {
            --this.lives;
            ++this.stats.collisions;
            this.ship.invulnerable = 2.4;
            this._burst(this.camera.x, this.camera.y, 30, true);
            this._event('collision', { x: this.camera.x, y: this.camera.y, lives: this.lives });
            if (this.lives <= 0) {
              this.state = 'gameover';
              this.ship.vx = this.ship.vy = this.ship.thrust = this.speed = 0;
              this.boostSeconds = 0;
              this.bullets.length = 0; // Final score stays fixed while the impact fades.
              this._event('gameover', { score: this.score, distance: this.distance });
            }
            break;
          }
        }
      }

      for (let i = this.particles.length - 1; i >= 0; --i) {
        const particle = this.particles[i];
        particle.life -= dt;
        particle.x += particle.vx * dt;
        particle.y += particle.vy * dt;
        if (particle.life <= 0) this.particles.splice(i, 1);
      }
      // World motion belongs to the camera; the vessel never leaves screen center.
      this.ship.x = this.ship.y = 0;
    }

    snapshot() {
      return { state: this.state, time: this.time, score: this.score, lives: this.lives,
        distance: this.distance, speed: this.speed, camera: Object.assign({}, this.camera),
        ship: Object.assign({}, this.ship), tilt: Object.assign({}, this.tilt),
        asteroids: this.asteroids.map(function (a) { return Object.assign({}, a, { vertices: a.vertices.slice() }); }),
        structures: this.structures.map(function (structure) { return Object.assign({}, structure); }),
        bullets: this.bullets.map(function (b) { return Object.assign({}, b); }),
        stats: Object.assign({}, this.stats) };
    }
  }

  return { Game: Game, SIZE: SIZE, VIEW_RADIUS: VIEW_RADIUS, FIXED_STEP: FIXED_STEP,
    MAX_SPEED: MAX_SPEED, BOOST_SPEED: BOOST_SPEED, BOOST_DURATION: BOOST_DURATION,
    MAX_ASTEROIDS: MAX_ASTEROIDS, MAX_BULLETS: MAX_BULLETS,
    MAX_PARTICLES: MAX_PARTICLES, MAX_STRUCTURES: MAX_STRUCTURES,
    structurePresets: structures.presets, capsuleHit,
    TILT_ENGAGE: TILT_ENGAGE, TILT_RELEASE: TILT_RELEASE };
});
