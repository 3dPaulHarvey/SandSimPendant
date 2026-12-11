#ifndef SIMCIRCLE_ASTEROIDS_GAME_H
#define SIMCIRCLE_ASTEROIDS_GAME_H

#include <math.h>
#include <stdint.h>
#include <string.h>
#include "AsteroidsFrame.h"

namespace sand {
namespace asteroids {

// A bounded, allocation-free port of previews/asteroids/engine.js. Only the
// physics core mutates this object; the LCD receives a copied Frame.
class Game {
 public:
  struct Rock {
    float x, y, prevX, prevY, vx, vy, angle, spin;
    uint32_t id;
    uint8_t tier, radius, vertices[10];
    bool seen;
  };
  struct Bullet { float x, y, vx, vy, life; uint32_t id; };
  struct Particle { float x, y, vx, vy, life, maxLife; };
  struct Structure {
    float x, y;
    uint16_t broken;
    uint8_t kind, quarter;
    uint32_t id;
  };
  struct Stats {
    uint32_t spawned, culled, shots, hits, collisions, rebases, steps;
    uint32_t structuresSpawned, structuresCulled, gatesOpened, cargoDestroyed;
  };

  Game() = default;

  // Standalone studies default to three lives; the pendant arena selects one.
  void start(uint32_t seed, uint8_t initialLives = 3) {
    randomState_ = seed;
    structureRandomState_ = seed ^ 0x91E10DA5u;
    nextStructureId_ = 1;
    nextId_ = 1;
    rockCount_ = bulletCount_ = particleCount_ = structureCount_ = 0;
    structureDistance_ = 0;
    accumulator_ = fireCooldown_ = spawnDistance_ = 0;
    time_ = speed_ = cameraX_ = cameraY_ = velocityX_ = velocityY_ = 0;
    originX_ = originY_ = distance_ = 0;
    starOffsetX_ = starOffsetY_ = 0;
    tiltX_ = tiltY_ = thrust_ = targetSpeed_ = 0;
    heading_ = desiredHeading_ = -kPi * .5f;
    headingCos_ = 0;
    headingSin_ = -1;
    shieldSeconds_ = 2.4f;
    boostSeconds_ = 0;
    score_ = 0;
    lives_ = initialLives < 1 ? 1 : (initialLives > 3 ? 3 : initialLives);
    firing_ = gameOver_ = tiltEngaged_ = false;
    active_ = true;
    stats_ = {};
    makeStructure(150, -100, Relay, 0);
    makeStructure(0, -360, Station, 0);
    seedField();
  }

  void setTilt(float x, float y) {
    if (!isfinite(x) || !isfinite(y)) x = y = 0;
    // Bound before squaring, including a corrupt sensor or test input.
    x = clamp(x, -1000.0f, 1000.0f);
    y = clamp(y, -1000.0f, 1000.0f);
    const float length = sqrtf(x * x + y * y);
    if (length > 1) { x /= length; y /= length; }
    if (x == tiltX_ && y == tiltY_) return;
    tiltX_ = x;
    tiltY_ = y;
    // A wide radial rest zone holds the heading still. Separate engage/release
    // thresholds keep small movements around the edge from toggling flight.
    const float magnitude = minimum(length, 1.0f);
    if (tiltEngaged_) {
      if (magnitude <= kTiltRelease) tiltEngaged_ = false;
    } else if (magnitude >= kTiltEngage) tiltEngaged_ = true;
    thrust_ = tiltEngaged_ ? clamp((magnitude - kTiltRelease) / (1 - kTiltRelease), 0.0f, 1.0f) : 0;
    targetSpeed_ = kMaxSpeed * powf(thrust_, 1.2f);
    if (thrust_ > 0) desiredHeading_ = atan2f(y, x);
  }

  void setFiring(bool held) { firing_ = held; }
  void setAutoFire(bool enabled) { autoFire_ = enabled; }
  void setInvulnerable(bool enabled) { invulnerable_ = enabled; }

  // A fresh press refreshes one timed burst; it never stacks speed or duration.
  // Neutral tilt keeps the current heading, so boost also works from rest.
  bool boost() {
    if (!active_ || gameOver_) return false;
    boostSeconds_ = kBoostDuration;
    return true;
  }

  // A bomb clears every rock intersecting the visible circle without leaving
  // fragments. Distant field rocks and travel/spawn progress remain intact.
  bool bomb() {
    if (!active_ || gameOver_) return false;
    particleCount_ = 0; // Reserve the bounded debris pool for this blast.
    burst(cameraX_, cameraY_, 16);
    for (int i = rockCount_ - 1; i >= 0; --i) {
      const float x = rocks_[i].x - cameraX_, y = rocks_[i].y - cameraY_;
      const float limit = kViewRadius + rocks_[i].radius + 5;
      if (x * x + y * y <= limit * limit) destroyRock(i, false);
    }
    return true;
  }

  void step(float dt) {
    if (!active_ || !isfinite(dt) || dt <= 0) return;
    accumulator_ += minimum(dt, .1f);
    for (int steps = 0; steps < 12 && accumulator_ + 1e-7f >= kStep; ++steps) {
      accumulator_ = maximum(0.0f, accumulator_ - kStep);
      stepFixed();
    }
  }

  bool gameOver() const { return gameOver_; }
  bool active() const { return active_; }
  uint32_t score() const { return score_; }
  uint8_t lives() const { return lives_; }
  uint8_t rockCount() const { return rockCount_; }
  uint8_t bulletCount() const { return bulletCount_; }
  uint8_t particleCount() const { return particleCount_; }
  uint8_t structureCount() const { return structureCount_; }
  float speed() const { return speed_; }
  float boostSeconds() const { return boostSeconds_; }
  float heading() const { return heading_; }
  double distance() const { return distance_; }
  float time() const { return time_; }
  float cameraX() const { return cameraX_; }
  float cameraY() const { return cameraY_; }
  double originX() const { return originX_; }
  double originY() const { return originY_; }
  float velocityX() const { return velocityX_; }
  float velocityY() const { return velocityY_; }
  float tiltStrength() const { return thrust_; }
  const Stats &stats() const { return stats_; }
  const Rock &rock(int index) const { return rocks_[index]; }
  const Bullet &bullet(int index) const { return bullets_[index]; }
  const Particle &particle(int index) const { return particles_[index]; }
  const Structure &structure(int index) const { return structures_[index]; }

  void fillFrame(Frame &frame, bool sensorPaused = false) const {
    frame.rockCount = frame.bulletCount = frame.particleCount = frame.structureCount = 0;
    for (int i = 0; i < structureCount_; ++i) {
      const Structure &structure = structures_[i];
      const float x = structure.x - cameraX_, y = structure.y - cameraY_;
      const float range = kViewRadius + structureRadius(structure.kind);
      if (x * x + y * y > range * range) continue;
      frame.structures[frame.structureCount++] = {x, y, structure.broken, structure.kind, structure.quarter};
    }
    for (int i = 0; i < rockCount_; ++i) {
      const Rock &rock = rocks_[i];
      const float x = rock.x - cameraX_, y = rock.y - cameraY_;
      const float limit = kViewRadius + rock.radius + 5;
      if (x * x + y * y > limit * limit) continue;
      RockFrame &out = frame.rocks[frame.rockCount++];
      out.x = x; out.y = y; out.angle = rock.angle;
      out.tier = rock.tier; out.radius = rock.radius;
      memcpy(out.vertices, rock.vertices, sizeof(out.vertices));
    }
    for (int i = 0; i < bulletCount_; ++i) {
      const float x = bullets_[i].x - cameraX_, y = bullets_[i].y - cameraY_;
      if (x * x + y * y > 123.0f * 123.0f) continue;
      frame.bullets[frame.bulletCount++] = {x, y};
    }
    for (int i = 0; i < particleCount_; ++i) {
      const Particle &particle = particles_[i];
      const float x = particle.x - cameraX_, y = particle.y - cameraY_;
      if (x * x + y * y > 125.0f * 125.0f) continue;
      ParticleFrame &out = frame.particles[frame.particleCount++];
      out.x = static_cast<int16_t>(lroundf(x * 4));
      out.y = static_cast<int16_t>(lroundf(y * 4));
      out.dx = static_cast<int8_t>(clamp(roundf(particle.vx * .035f * 16), -127.0f, 127.0f));
      out.dy = static_cast<int8_t>(clamp(roundf(particle.vy * .035f * 16), -127.0f, 127.0f));
      out.alpha = static_cast<uint8_t>(clamp(particle.life / particle.maxLife, 0.0f, 1.0f) * 255 + .5f);
      out.reserved = 0;
    }
    frame.lives = lives_; frame.score = score_;
    frame.heading = heading_;
    frame.thrust = gameOver_ || sensorPaused ? 0 : (boostSeconds_ > 0 ? 1 : thrust_);
    frame.shieldSeconds = invulnerable_ ? 1 : shieldSeconds_;
    frame.time = time_;
    frame.starOffsetX = starOffsetX_; frame.starOffsetY = starOffsetY_;
    frame.gameOver = gameOver_; frame.sensorPaused = sensorPaused;
  }

  // Circle contact over an entire fixed tick, in relative moving coordinates.
  static float segmentCircleHit(float ax, float ay, float bx, float by, float radius) {
    const float c = ax * ax + ay * ay - radius * radius;
    if (c <= 0) return 0;
    const float dx = bx - ax, dy = by - ay;
    const float a = dx * dx + dy * dy;
    if (a < 1e-12f) return INFINITY;
    const float b = 2 * (ax * dx + ay * dy);
    const float discriminant = b * b - 4 * a * c;
    if (discriminant < 0) return INFINITY;
    const float t = (-b - sqrtf(discriminant)) / (2 * a);
    return t >= 0 && t <= 1 ? t : INFINITY;
  }

#ifdef ASTEROIDS_TESTING
  void testClearWorld() {
    rockCount_ = bulletCount_ = particleCount_ = structureCount_ = 0;
    spawnDistance_ = structureDistance_ = 0;
  }
  Structure *testAddStructure(float x, float y, uint8_t kind, uint8_t quarter = 0) {
    return makeStructure(x, y, kind, quarter);
  }
  void testSpawnStructureAhead() { spawnStructureAhead(); }
  void testSetStructureSpawning(bool enabled) { structureSpawning_ = enabled; }
  Rock *testAddRock(float x, float y, uint8_t tier, bool seen = true, float vx = 0, float vy = 0) {
    return makeRock(x, y, tier, seen, true, vx, vy);
  }
  Bullet *testAddBullet(float x, float y, float vx, float vy, float life = 1) {
    if (bulletCount_ == kMaxBullets) return nullptr;
    Bullet &bullet = bullets_[bulletCount_++];
    bullet = {x, y, vx, vy, life, nextId_++};
    return &bullet;
  }
  void testSetCamera(float x, float y) { cameraX_ = x; cameraY_ = y; }
  void testSetShield(float seconds) { shieldSeconds_ = seconds; }
  void testSetLives(uint8_t count) { lives_ = count; }
  void testSetScore(uint32_t score) { score_ = score; }
  void testRebase() { rebase(); }
#endif

 private:
  static constexpr float kPi = 3.14159265358979323846f;
  static constexpr float kTau = 6.28318530717958647692f;
  static constexpr float kStep = 1.0f / 120.0f;
  static float minimum(float a, float b) { return a < b ? a : b; }
  static float maximum(float a, float b) { return a > b ? a : b; }
  static float clamp(float value, float lo, float hi) { return maximum(lo, minimum(value, hi)); }
  static float wrapAngle(float value) {
    if (value > kPi) value -= kTau;
    else if (value < -kPi) value += kTau;
    return value;
  }
  static float wrapStar(float value) {
    if (value < 0) value += 240;
    else if (value >= 240) value -= 240;
    return value;
  }
  static uint8_t radiusForTier(uint8_t tier) { return tier == 3 ? 22 : tier == 2 ? 14 : 7; }

  float random() {
    // Mulberry32 matches the preview's integer stream. Convert the top 24 bits
    // to float so the result is strictly below one even on single precision.
    uint32_t value = (randomState_ += 0x6D2B79F5u);
    value = (value ^ (value >> 15)) * (value | 1u);
    value ^= value + ((value ^ (value >> 7)) * (value | 61u));
    return static_cast<float>((value ^ (value >> 14)) >> 8) * (1.0f / 16777216.0f);
  }

  float structureRandom() {
    uint32_t value = (structureRandomState_ += 0x6D2B79F5u);
    value = (value ^ (value >> 15)) * (value | 1u);
    value ^= value + ((value ^ (value >> 7)) * (value | 61u));
    return static_cast<float>((value ^ (value >> 14)) >> 8) * (1.0f / 16777216.0f);
  }

  Structure *makeStructure(float x, float y, uint8_t kind, uint8_t quarter) {
    if (structureCount_ >= kMaxStructures || kind > Wreck) return nullptr;
    Structure &structure = structures_[structureCount_++];
    structure = {x, y, 0, kind, static_cast<uint8_t>(quarter & 3), nextStructureId_++};
    ++stats_.structuresSpawned;
    return &structure;
  }

  bool clearOfStructures(float x, float y, float radius) const {
    for (int i = 0; i < structureCount_; ++i) {
      const Structure &structure = structures_[i];
      const float dx = x - structure.x, dy = y - structure.y;
      const float limit = structureRadius(structure.kind) + radius + 8;
      if (dx * dx + dy * dy < limit * limit) return false;
    }
    return true;
  }

  void spawnStructureAhead() {
    if (structureCount_ >= kMaxStructures) return;
    const float travelHeading = speed_ > .5f ? atan2f(velocityY_, velocityX_) : heading_;
    for (int attempt = 0; attempt < 8; ++attempt) {
      const uint8_t kind = static_cast<uint8_t>(structureRandom() * 4);
      const uint8_t quarter = static_cast<uint8_t>(structureRandom() * 4);
      const float angle = travelHeading + (structureRandom() - .5f);
      const float range = kViewRadius + structureRadius(kind) + 24;
      const float x = cameraX_ + cosf(angle) * range, y = cameraY_ + sinf(angle) * range;
      bool clear = true;
      for (int j = 0; j < structureCount_; ++j) {
        const float dx = x - structures_[j].x, dy = y - structures_[j].y;
        const float limit = structureRadius(kind) + structureRadius(structures_[j].kind) + 40;
        if (dx * dx + dy * dy < limit * limit) { clear = false; break; }
      }
      if (!clear) continue;
      // Already-existing rocks may occupy the new sector. Keep the station
      // interior empty at creation; new rocks are also excluded by spawning.
      const float clearRadius = structureRadius(kind) + 30;
      for (int j = rockCount_ - 1; j >= 0; --j) {
        const float dx = rocks_[j].x - x, dy = rocks_[j].y - y;
        if (dx * dx + dy * dy < clearRadius * clearRadius) {
          removeAt(rocks_, rockCount_, j); ++stats_.culled;
        }
      }
      makeStructure(x, y, kind, quarter);
      return;
    }
  }

  static float capsuleHit(float ax, float ay, float bx, float by,
                          const StructureSegment &segment, float radius) {
    const float dx = segment.bx - segment.ax, dy = segment.by - segment.ay;
    const float length = sqrtf(dx * dx + dy * dy);
    if (length <= 0) return INFINITY;
    const float tx = dx / length, ty = dy / length;
    const float alongA = (ax - segment.ax) * tx + (ay - segment.ay) * ty;
    const float normalA = (ay - segment.ay) * tx - (ax - segment.ax) * ty;
    const float alongB = (bx - segment.ax) * tx + (by - segment.ay) * ty;
    const float normalB = (by - segment.ay) * tx - (bx - segment.ax) * ty;
    if (alongA >= 0 && alongA <= length && fabsf(normalA) <= radius) return 0;
    float hit = minimum(segmentCircleHit(ax - segment.ax, ay - segment.ay,
                         bx - segment.ax, by - segment.ay, radius),
                        segmentCircleHit(ax - segment.bx, ay - segment.by,
                         bx - segment.bx, by - segment.by, radius));
    const float change = normalB - normalA;
    if (fabsf(change) > 1e-8f) {
      for (int side = -1; side <= 1; side += 2) {
        const float t = (side * radius - normalA) / change;
        const float along = alongA + (alongB - alongA) * t;
        if (t >= 0 && t <= 1 && along >= 0 && along <= length) hit = minimum(hit, t);
      }
    }
    return hit;
  }

  // Resolve the small fixed-tick displacement against static wall capsules.
  // Tangential motion survives contact; harmless hulls never cost a life.
  bool resolveStructures(float &x, float &y, float &vx, float &vy, float radius) const {
    bool touched = false;
    for (int pass = 0; pass < 3; ++pass) {
      bool corrected = false;
      for (int i = 0; i < structureCount_; ++i) {
        const Structure &structure = structures_[i];
        float lx = x - structure.x, ly = y - structure.y;
        const float reach = structureRadius(structure.kind) + radius;
        if (lx * lx + ly * ly > reach * reach) continue;
        turnStructure(lx, ly, static_cast<uint8_t>(4 - structure.quarter));
        float lvx = vx, lvy = vy;
        turnStructure(lvx, lvy, static_cast<uint8_t>(4 - structure.quarter));
        int count = 0;
        const StructureSegment *segments = structureSegments(structure.kind, count);
        for (int j = 0; j < count; ++j) {
          const StructureSegment &segment = segments[j];
          if (segment.kind == Detail || !segmentPresent(segment, structure.broken)) continue;
          const float dx = segment.bx - segment.ax, dy = segment.by - segment.ay;
          const float lengthSquared = dx * dx + dy * dy;
          const float t = clamp(((lx - segment.ax) * dx + (ly - segment.ay) * dy) / lengthSquared, 0, 1);
          float nx = lx - (segment.ax + dx * t), ny = ly - (segment.ay + dy * t);
          const float distanceSquared = nx * nx + ny * ny;
          if (distanceSquared >= radius * radius) continue;
          float distance = sqrtf(distanceSquared);
          if (distance < .0001f) {
            const float length = sqrtf(lengthSquared);
            nx = -dy / length; ny = dx / length;
            if (nx * lvx + ny * lvy > 0) { nx = -nx; ny = -ny; }
            distance = 0;
          } else { nx /= distance; ny /= distance; }
          lx += nx * (radius - distance + .001f); ly += ny * (radius - distance + .001f);
          const float inward = lvx * nx + lvy * ny;
          if (inward < 0) { lvx -= inward * nx; lvy -= inward * ny; }
          touched = corrected = true;
        }
        turnStructure(lx, ly, structure.quarter);
        turnStructure(lvx, lvy, structure.quarter);
        x = structure.x + lx; y = structure.y + ly; vx = lvx; vy = lvy;
      }
      if (!corrected) break;
    }
    return touched;
  }

  Rock *makeRock(float x, float y, uint8_t tier, bool seen,
                 bool useVelocity = false, float vx = 0, float vy = 0) {
    if (rockCount_ >= kMaxRocks) return nullptr;
    if (tier < 1) tier = 1;
    if (tier > 3) tier = 3;
    Rock &rock = rocks_[rockCount_++];
    rock.x = rock.prevX = x; rock.y = rock.prevY = y;
    rock.tier = tier; rock.radius = radiusForTier(tier);
    const int vertices = tier == 1 ? 7 : 10;
    for (int i = 0; i < vertices; ++i)
      rock.vertices[i] = static_cast<uint8_t>((.69f + random() * .31f) * 255 + .5f);
    for (int i = vertices; i < 10; ++i) rock.vertices[i] = 0;
    const float drift = random() * kTau, driftSpeed = .8f + random() * 2.7f;
    rock.vx = useVelocity ? vx : cosf(drift) * driftSpeed;
    rock.vy = useVelocity ? vy : sinf(drift) * driftSpeed;
    rock.angle = wrapAngle(random() * kTau);
    rock.spin = (random() - .5f) * .60f;
    rock.id = nextId_++; rock.seen = seen;
    ++stats_.spawned;
    return &rock;
  }

  void seedField() {
    for (int i = 0; i < 28; ++i) {
      const uint8_t tier = random() < .64f ? 3 : (random() < .70f ? 2 : 1);
      float x = 0, y = 0;
      bool placed = false;
      for (int attempt = 0; attempt < 35; ++attempt) {
        const float angle = random() * kTau;
        const float distance = sqrtf(66 * 66 + random() * (198 * 198 - 66 * 66));
        x = cosf(angle) * distance; y = sinf(angle) * distance;
        placed = clearOfStructures(x, y, radiusForTier(tier));
        if (!placed) continue;
        for (int j = 0; j < rockCount_; ++j) {
          const float dx = x - rocks_[j].x, dy = y - rocks_[j].y;
          const float limit = radiusForTier(tier) + rocks_[j].radius + 7;
          if (dx * dx + dy * dy <= limit * limit) { placed = false; break; }
        }
        if (placed) break;
      }
      if (placed) makeRock(x, y, tier, false);
    }
  }

  void spawnAhead() {
    if (rockCount_ >= 42) return;
    const float travelHeading = speed_ > .5f ? atan2f(velocityY_, velocityX_) : heading_;
    const uint8_t tier = random() < .72f ? 3 : 2;
    for (int attempt = 0; attempt < 8; ++attempt) {
      const float angle = travelHeading + (random() - .5f) * 2.05f;
      const float range = kViewRadius + radiusForTier(tier) + 14 + random() * 28;
      const float x = cameraX_ + cosf(angle) * range;
      const float y = cameraY_ + sinf(angle) * range;
      bool clear = clearOfStructures(x, y, radiusForTier(tier));
      if (!clear) continue;
      for (int j = 0; j < rockCount_; ++j) {
        const float dx = x - rocks_[j].x, dy = y - rocks_[j].y;
        const float limit = (radiusForTier(tier) + rocks_[j].radius) * .9f;
        if (dx * dx + dy * dy < limit * limit) { clear = false; break; }
      }
      if (clear) { makeRock(x, y, tier, false); return; }
    }
  }

  void shoot() {
    if (bulletCount_ >= kMaxBullets) return;
    Bullet &bullet = bullets_[bulletCount_++];
    bullet = {cameraX_ + headingCos_ * 10, cameraY_ + headingSin_ * 10,
      headingCos_ * 190 + velocityX_, headingSin_ * 190 + velocityY_, .95f, nextId_++};
    ++stats_.shots;
  }

  void burst(float x, float y, int count) {
    for (int i = 0; i < count && particleCount_ < kMaxParticles; ++i) {
      const float angle = random() * kTau, speed = 14 + random() * 46;
      const float life = .28f + random() * .45f;
      particles_[particleCount_++] = {x, y, cosf(angle) * speed, sinf(angle) * speed, life, life};
    }
  }

  template <class Body> static void removeAt(Body *bodies, uint8_t &count, int index) {
    --count;
    // Keep insertion order for repeatable collision priority. These pools are
    // small and movement is bounded; no allocator or vector growth is involved.
    if (index < count) memmove(bodies + index, bodies + index + 1, (count - index) * sizeof(Body));
  }

  void destroyRock(int index, bool split = true) {
    const Rock rock = rocks_[index];
    removeAt(rocks_, rockCount_, index);
    const uint32_t points = rock.tier == 3 ? 20 : rock.tier == 2 ? 50 : 100;
    score_ = score_ > UINT32_MAX - points ? UINT32_MAX : score_ + points;
    ++stats_.hits;
    burst(rock.x, rock.y, rock.tier * 5 + 3);
    if (!split || rock.tier <= 1) return;
    const float angle = random() * kTau, dx = cosf(angle), dy = sinf(angle);
    const uint8_t tier = rock.tier - 1;
    for (int direction = -1; direction <= 1; direction += 2) {
      // Match the browser's independent per-axis fragment impulses.
      const float vx = rock.vx + dx * direction * (9 + random() * 7);
      const float vy = rock.vy + dy * direction * (9 + random() * 7);
      makeRock(rock.x + dx * direction * radiusForTier(tier) * .5f,
        rock.y + dy * direction * radiusForTier(tier) * .5f, tier, true, true, vx, vy);
    }
  }

  void rebase() {
    const float dx = cameraX_, dy = cameraY_;
    if (dx == 0 && dy == 0) return;
    originX_ += dx; originY_ += dy;
    for (int i = 0; i < rockCount_; ++i) {
      rocks_[i].x -= dx; rocks_[i].prevX -= dx;
      rocks_[i].y -= dy; rocks_[i].prevY -= dy;
    }
    for (int i = 0; i < bulletCount_; ++i) { bullets_[i].x -= dx; bullets_[i].y -= dy; }
    for (int i = 0; i < particleCount_; ++i) { particles_[i].x -= dx; particles_[i].y -= dy; }
    for (int i = 0; i < structureCount_; ++i) { structures_[i].x -= dx; structures_[i].y -= dy; }
    cameraX_ = cameraY_ = 0;
    ++stats_.rebases;
  }

  void stepFixed() {
    ++stats_.steps;
    // Cosmetic flame phase stays bounded. Gameplay timers are elapsed counters.
    time_ += kStep;
    if (time_ >= 4096) time_ -= 4096;
    const float oldCameraX = cameraX_, oldCameraY = cameraY_;
    if (!gameOver_) {
      if (thrust_ > 0) {
        const float delta = clamp(wrapAngle(desiredHeading_ - heading_), -8 * kStep, 8 * kStep);
        heading_ = wrapAngle(heading_ + delta);
        headingCos_ = cosf(heading_); headingSin_ = sinf(heading_);
      }
      // 1-exp(-12/120) and 1-exp(-18/120), precomputed for responsive thrust
      // and braking without adding per-tick exponential calculations.
      const float flightSpeed = boostSeconds_ > 0 ? kBoostSpeed : targetSpeed_;
      boostSeconds_ = maximum(0.0f, boostSeconds_ - kStep);
      if (boostSeconds_ < 1e-5f) boostSeconds_ = 0;
      const float damping = flightSpeed > 0 ? .09516258196f : .13929202357f;
      velocityX_ += (headingCos_ * flightSpeed - velocityX_) * damping;
      velocityY_ += (headingSin_ * flightSpeed - velocityY_) * damping;
      speed_ = sqrtf(velocityX_ * velocityX_ + velocityY_ * velocityY_);
      if (flightSpeed == 0 && speed_ < .05f) velocityX_ = velocityY_ = speed_ = 0;
      cameraX_ += velocityX_ * kStep; cameraY_ += velocityY_ * kStep;
      resolveStructures(cameraX_, cameraY_, velocityX_, velocityY_, 10);
      speed_ = sqrtf(velocityX_ * velocityX_ + velocityY_ * velocityY_);
      const float dx = cameraX_ - oldCameraX, dy = cameraY_ - oldCameraY;
      starOffsetX_ = wrapStar(starOffsetX_ + dx * .24f);
      starOffsetY_ = wrapStar(starOffsetY_ + dy * .24f);
      const float travelled = sqrtf(dx * dx + dy * dy);
      distance_ += travelled; spawnDistance_ += travelled;
      structureDistance_ += travelled;
      shieldSeconds_ = maximum(0.0f, shieldSeconds_ - kStep);
      fireCooldown_ = maximum(0.0f, fireCooldown_ - kStep);
      if ((firing_ || (autoFire_ && thrust_ > 0)) && fireCooldown_ <= 0) {
        shoot(); fireCooldown_ = .18f;
      }
    }
    for (int i = rockCount_ - 1; i >= 0; --i) {
      Rock &rock = rocks_[i];
      rock.prevX = rock.x; rock.prevY = rock.y;
      rock.x += rock.vx * kStep; rock.y += rock.vy * kStep;
      resolveStructures(rock.x, rock.y, rock.vx, rock.vy, rock.radius * .86f + 1.1f);
      rock.angle = wrapAngle(rock.angle + rock.spin * kStep);
      const float dx = rock.x - cameraX_, dy = rock.y - cameraY_;
      const float distanceSquared = dx * dx + dy * dy;
      const float visible = kViewRadius + rock.radius;
      if (distanceSquared < visible * visible) rock.seen = true;
      const float limit = kViewRadius + rock.radius + (rock.seen ? 8 : 92);
      if (distanceSquared > limit * limit) { removeAt(rocks_, rockCount_, i); ++stats_.culled; }
    }
    if (!gameOver_) {
      for (int i = structureCount_ - 1; i >= 0; --i) {
        const float dx = structures_[i].x - cameraX_, dy = structures_[i].y - cameraY_;
        const float limit = structureRadius(structures_[i].kind) + 520;
        if (dx * dx + dy * dy > limit * limit) {
          removeAt(structures_, structureCount_, i); ++stats_.structuresCulled;
        }
      }
      while (structureDistance_ >= 240) {
        structureDistance_ -= 240;
        if (structureSpawning_) spawnStructureAhead();
      }
      while (spawnDistance_ >= 21) { spawnDistance_ -= 21; spawnAhead(); }
    }
    for (int i = bulletCount_ - 1; i >= 0; --i) {
      Bullet &bullet = bullets_[i];
      const float nextX = bullet.x + bullet.vx * kStep, nextY = bullet.y + bullet.vy * kStep;
      float earliest = INFINITY;
      int hit = -1;
      int hitStructure = -1, hitSegment = -1;
      for (int j = 0; j < rockCount_; ++j) {
        const Rock &rock = rocks_[j];
        const float contact = segmentCircleHit(bullet.x - rock.prevX, bullet.y - rock.prevY,
          nextX - rock.x, nextY - rock.y, rock.radius * .86f + 1);
        if (contact < earliest) { earliest = contact; hit = j; }
      }
      for (int j = 0; j < structureCount_; ++j) {
        const Structure &structure = structures_[j];
        float ax = bullet.x - structure.x, ay = bullet.y - structure.y;
        float bx = nextX - structure.x, by = nextY - structure.y;
        if (!isfinite(segmentCircleHit(ax, ay, bx, by, structureRadius(structure.kind) + 2))) continue;
        turnStructure(ax, ay, static_cast<uint8_t>(4 - structure.quarter));
        turnStructure(bx, by, static_cast<uint8_t>(4 - structure.quarter));
        int count = 0;
        const StructureSegment *segments = structureSegments(structure.kind, count);
        for (int s = 0; s < count; ++s) {
          if (segments[s].kind == Detail || !segmentPresent(segments[s], structure.broken)) continue;
          const float contact = capsuleHit(ax, ay, bx, by, segments[s], 2);
          if (contact < earliest) { earliest = contact; hit = -1; hitStructure = j; hitSegment = s; }
        }
      }
      bullet.life -= kStep;
      if (hitStructure >= 0) {
        Structure &structure = structures_[hitStructure];
        int count = 0;
        const StructureSegment &segment = structureSegments(structure.kind, count)[hitSegment];
        const bool removable = segment.kind == Gate || segment.kind == Cargo;
        if (removable) {
          structure.broken |= static_cast<uint16_t>(1u << segment.bit);
          if (segment.kind == Gate) ++stats_.gatesOpened;
          else ++stats_.cargoDestroyed;
        }
        burst(bullet.x + (nextX - bullet.x) * earliest, bullet.y + (nextY - bullet.y) * earliest,
              removable ? 10 : 2);
        removeAt(bullets_, bulletCount_, i);
      } else if (hit >= 0) {
        destroyRock(hit); removeAt(bullets_, bulletCount_, i);
      } else {
        bullet.x = nextX; bullet.y = nextY;
        const float dx = nextX - cameraX_, dy = nextY - cameraY_;
        if (bullet.life <= 0 || dx * dx + dy * dy > 134.0f * 134.0f)
          removeAt(bullets_, bulletCount_, i);
      }
    }
    if (!gameOver_ && !invulnerable_ && shieldSeconds_ <= 0) {
      for (int i = 0; i < rockCount_; ++i) {
        const Rock &rock = rocks_[i];
        const float contact = segmentCircleHit(oldCameraX - rock.prevX, oldCameraY - rock.prevY,
          cameraX_ - rock.x, cameraY_ - rock.y, rock.radius * .82f + 4);
        if (!isfinite(contact)) continue;
        if (lives_) --lives_;
        ++stats_.collisions; shieldSeconds_ = 2.4f;
        burst(cameraX_, cameraY_, 30);
        if (!lives_) {
          gameOver_ = true;
          velocityX_ = velocityY_ = speed_ = thrust_ = targetSpeed_ = boostSeconds_ = 0;
          firing_ = false;
          bulletCount_ = 0; // Freeze final score while particles dissipate.
        }
        break;
      }
    }
    for (int i = particleCount_ - 1; i >= 0; --i) {
      Particle &particle = particles_[i];
      particle.life -= kStep;
      particle.x += particle.vx * kStep; particle.y += particle.vy * kStep;
      if (particle.life <= 0) removeAt(particles_, particleCount_, i);
    }
    // Shifting all bodies together preserves identity and screen positions.
    if (fabsf(cameraX_) > 1024 || fabsf(cameraY_) > 1024) rebase();
  }

  Rock rocks_[kMaxRocks] = {};
  Bullet bullets_[kMaxBullets] = {};
  Particle particles_[kMaxParticles] = {};
  Structure structures_[kMaxStructures] = {};
  uint32_t randomState_ = 1, nextId_ = 1, score_ = 0;
  uint32_t structureRandomState_ = 1, nextStructureId_ = 1;
  Stats stats_ = {};
  double originX_ = 0, originY_ = 0, distance_ = 0;
  float accumulator_ = 0, fireCooldown_ = 0, spawnDistance_ = 0, time_ = 0;
  float structureDistance_ = 0;
  float cameraX_ = 0, cameraY_ = 0, velocityX_ = 0, velocityY_ = 0, speed_ = 0;
  float tiltX_ = 0, tiltY_ = 0, thrust_ = 0, targetSpeed_ = 0;
  float heading_ = -kPi * .5f, desiredHeading_ = -kPi * .5f, headingCos_ = 0, headingSin_ = -1;
  float shieldSeconds_ = 0, boostSeconds_ = 0, starOffsetX_ = 0, starOffsetY_ = 0;
  uint8_t rockCount_ = 0, bulletCount_ = 0, particleCount_ = 0, lives_ = 0;
  uint8_t structureCount_ = 0;
  bool active_ = false, gameOver_ = false, firing_ = false, autoFire_ = true, invulnerable_ = false;
  bool tiltEngaged_ = false;
  bool structureSpawning_ = true;
};

static_assert(sizeof(Game) <= 8192, "Keep game state within the firmware RAM budget");

using Rock = Game::Rock;
using Bullet = Game::Bullet;
using Particle = Game::Particle;

} // namespace asteroids
} // namespace sand

#endif
