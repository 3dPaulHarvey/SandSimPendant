#ifndef SIMCIRCLE_BULLET_HELL_GAME_H
#define SIMCIRCLE_BULLET_HELL_GAME_H

#include <math.h>
#include <stdint.h>
#include "BulletHellFrame.h"

namespace sand { namespace bullethell {

// Fixed arrays and a fixed simulation step; no allocation during a flight.
// Only the input core mutates Game; the renderer receives a copied Frame.
class Game {
 public:
  struct Enemy {
    float x, y, prevX, prevY, baseX, speed, phase, age, cooldown, flash;
    uint32_t id;
    uint8_t kind, hp, volley, reserved;
  };
  struct Bullet { float x, y, vx, vy, life; };
  struct Particle { float x, y, vx, vy, life, maxLife; };
  struct Boss {
    float x, y, prevX, prevY, age, cooldown, morph, flash;
    uint16_t volley;
    uint8_t stage, stages, hp[kMaxBossTargets];
  };
  struct Stats {
    uint32_t spawned, retired, shots, enemyShots, hits, kills, collisions, steps;
    uint32_t bossHits, bossStages, bosses;
  };

  Game() = default;

  // Standalone studies default to three lives; the pendant arena selects one.
  void start(uint32_t seed, uint8_t initialLives = 3) {
    randomState_ = seed;
    nextId_ = 1;
    enemyCount_ = bulletCount_ = shotCount_ = particleCount_ = 0;
    score_ = wave_ = 0;
    lives_ = initialLives < 1 ? 1 : (initialLives > 3 ? 3 : initialLives);
    active_ = true;
    gameOver_ = manualFire_ = false;
    accumulator_ = time_ = scrollY_ = fireCooldown_ = 0;
    tiltX_ = tiltY_ = forward_ = shipX_ = 0;
    positionTiltX_ = positionTiltY_ = 0;
    shipY_ = kNeutralRadius;
    shipAngle_ = -kPi * .5f;
    shieldSeconds_ = 2.4f;
    nextWave_ = .35f;
    stats_ = {};
    boss_ = {};
    bossesStarted_ = 0;
  }

  // Inputs have already passed the physical sensor deadzone. Axes are
  // independent: diagonal tilt must not weaken the forward movement control.
  void setTilt(float x, float y) {
    tiltX_ = isfinite(x) ? clamp(x, -1, 1) : 0;
    tiltY_ = isfinite(y) ? clamp(y, -1, 1) : 0;
    forward_ = maximum(0, -tiltY_);
  }
  void setFiring(bool held) { manualFire_ = held; }
  // Standalone studies retain tilt fire; the pendant arena selects manual fire.
  void setTiltFire(bool enabled) { tiltFire_ = enabled; }
  void setInvulnerable(bool enabled) { invulnerable_ = enabled; }
  bool bomb() {
    if (!active_ || gameOver_) return false;
    particleCount_ = 0;
    spark(shipX_, shipY_, 16);
    // Destroy visible enemies only. Every hostile/player projectile retains
    // its position, velocity and lifetime; existing bullets remain dangerous.
    for (int i = enemyCount_ - 1; i >= 0; --i) {
      const Enemy &enemy = enemies_[i];
      const float limit = kViewRadius + enemyRadius(enemy.kind) + 3;
      if (enemy.x * enemy.x + enemy.y * enemy.y <= limit * limit) {
        ++stats_.hits;
        destroyEnemy(i);
      }
    }
    return true;
  }
  void step(float dt) {
    if (!active_ || !isfinite(dt) || dt <= 0) return;
    accumulator_ += minimum(dt, .1f);
    for (int i = 0; i < 12 && accumulator_ + 1e-7f >= kStep; ++i) {
      accumulator_ = maximum(0, accumulator_ - kStep);
      stepFixed();
    }
  }

  bool active() const { return active_; }
  bool gameOver() const { return gameOver_; }
  bool firing() const { return !gameOver_ && (manualFire_ || (tiltFire_ && forward_ > .035f)); }
  uint32_t score() const { return score_; }
  uint8_t lives() const { return lives_; }
  uint8_t enemyCount() const { return enemyCount_; }
  uint8_t enemyBulletCount() const { return bulletCount_; }
  uint8_t shotCount() const { return shotCount_; }
  uint8_t particleCount() const { return particleCount_; }
  uint16_t wave() const { return wave_; }
  float shipX() const { return shipX_; }
  float shipY() const { return shipY_; }
  float shipAngle() const { return shipAngle_; }
  float forwardTilt() const { return forward_; }
  float travelBoost() const { return 1 + (kMaxTravelBoost - 1) * forward_; }
  float time() const { return time_; }
  float shieldSeconds() const { return shieldSeconds_; }
  const Stats &stats() const { return stats_; }
  const Enemy &enemy(int index) const { return enemies_[index]; }
  const Bullet &enemyBullet(int index) const { return bullets_[index]; }
  const Bullet &shot(int index) const { return shots_[index]; }
  const Particle &particle(int index) const { return particles_[index]; }
  bool bossActive() const { return boss_.stage != 0; }
  uint8_t bossStage() const { return boss_.stage; }
  uint8_t bossStages() const { return boss_.stages; }
  uint32_t bossesStarted() const { return bossesStarted_; }
  const Boss &boss() const { return boss_; }

  void fillFrame(Frame &frame, bool sensorPaused = false) const {
    frame.enemyCount = frame.enemyBulletCount = frame.shotCount = frame.particleCount = 0;
    for (int i = 0; i < enemyCount_; ++i) {
      const Enemy &enemy = enemies_[i];
      const uint8_t radius = enemyRadius(enemy.kind);
      const float limit = kViewRadius + radius + 3;
      if (enemy.x * enemy.x + enemy.y * enemy.y > limit * limit) continue;
      EnemyFrame &out = frame.enemies[frame.enemyCount++];
      out.x = enemy.x; out.y = enemy.y;
      out.angle = cosf(enemy.age * 1.35f + enemy.phase) * .14f;
      out.kind = enemy.kind; out.radius = radius;
      out.hitFlash = enemy.flash > 0 ? 255 : 0;
      out.reserved = 0;
    }
    for (int i = 0; i < bulletCount_; ++i) {
      const Bullet &bullet = bullets_[i];
      if (bullet.x * bullet.x + bullet.y * bullet.y <= 121.0f * 121.0f)
        frame.bullets[frame.enemyBulletCount++] = {bullet.x, bullet.y};
    }
    for (int i = 0; i < shotCount_; ++i) {
      const Bullet &shot = shots_[i];
      if (shot.x * shot.x + shot.y * shot.y <= 123.0f * 123.0f)
        frame.shots[frame.shotCount++] = {shot.x, shot.y};
    }
    for (int i = 0; i < particleCount_; ++i) {
      const Particle &particle = particles_[i];
      if (particle.x * particle.x + particle.y * particle.y > 126.0f * 126.0f) continue;
      ParticleFrame &out = frame.particles[frame.particleCount++];
      out.x = static_cast<int16_t>(lroundf(particle.x * 4));
      out.y = static_cast<int16_t>(lroundf(particle.y * 4));
      out.dx = static_cast<int8_t>(clamp(roundf(particle.vx * .035f * 16), -127, 127));
      out.dy = static_cast<int8_t>(clamp(roundf(particle.vy * .035f * 16), -127, 127));
      out.alpha = static_cast<uint8_t>(clamp(particle.life / particle.maxLife, 0, 1) * 255 + .5f);
      out.reserved = 0;
    }
    frame.score = score_; frame.lives = lives_; frame.wave = wave_;
    frame.boss = {};
    if (bossActive()) {
      frame.boss.x = boss_.x; frame.boss.y = boss_.y; frame.boss.age = boss_.age;
      frame.boss.morph = boss_.morph; frame.boss.stage = boss_.stage; frame.boss.stages = boss_.stages;
      frame.boss.hitFlash = boss_.flash > 0 ? 255 : 0;
      for (int i = 0; i < kMaxBossTargets; ++i) frame.boss.hp[i] = boss_.hp[i];
    }
    frame.shipX = shipX_; frame.shipY = shipY_; frame.shipAngle = shipAngle_;
    frame.forwardTilt = gameOver_ || sensorPaused ? 0 : forward_;
    frame.shieldSeconds = invulnerable_ ? 1 : shieldSeconds_;
    frame.time = time_; frame.scrollY = scrollY_;
    frame.firing = firing() && !sensorPaused;
    frame.gameOver = gameOver_; frame.sensorPaused = sensorPaused;
  }

  static float segmentCircleHit(float ax, float ay, float bx, float by, float radius) {
    const float c = ax * ax + ay * ay - radius * radius;
    if (c <= 0) return 0;
    const float dx = bx - ax, dy = by - ay;
    const float a = dx * dx + dy * dy;
    if (a < 1e-12f) return INFINITY;
    const float b = 2 * (ax * dx + ay * dy);
    const float d = b * b - 4 * a * c;
    if (d < 0) return INFINITY;
    const float t = (-b - sqrtf(d)) / (2 * a);
    return t >= 0 && t <= 1 ? t : INFINITY;
  }

#ifdef BULLET_HELL_TESTING
  void testClearWorld() {
    enemyCount_ = bulletCount_ = shotCount_ = particleCount_ = 0; nextWave_ = 1000;
    boss_ = {}; bossesStarted_ = stats_.kills / kKillsPerBoss;
  }
  Enemy *testAddEnemy(float x, float y, uint8_t kind = 0) { return addEnemy(x, y, kind, 0); }
  Bullet *testAddBullet(float x, float y, float vx, float vy, float life = 8) {
    return addBullet(x, y, vx, vy, life);
  }
  Bullet *testAddShot(float x, float y, float vx, float vy, float life = 2) {
    if (shotCount_ >= kMaxShots) return nullptr;
    Bullet &shot = shots_[shotCount_++]; shot = {x, y, vx, vy, life}; return &shot;
  }
  void testSetShield(float seconds) { shieldSeconds_ = seconds; }
  void testSetLives(uint8_t lives) { lives_ = lives; }
  void testSetScore(uint32_t score) { score_ = score; }
  void testSpawnWave() { spawnWave(); }
  void testSetKills(uint32_t kills) { stats_.kills = kills; }
  void testStartBoss(uint8_t stages) {
    startBoss(stages < 1 ? 1 : stages > kMaxBossStages ? kMaxBossStages : stages);
  }
  void testStartEncounter(uint8_t stages) {
    stages = stages < 1 ? 1 : stages > kMaxBossStages ? kMaxBossStages : stages;
    stats_.kills = stages * kKillsPerBoss; bossesStarted_ = stages; startBoss(stages);
  }
  void testSetBossStage(uint8_t stage) {
    if (bossActive() && stage >= 1 && stage <= boss_.stages) {
      boss_.stage = stage; resetBossTargets(); boss_.morph = 0;
      boss_.y = boss_.prevY = -57; boss_.x = boss_.prevX = 0; boss_.age = 0;
    }
  }
#endif

 private:
  static constexpr float kPi = 3.14159265358979323846f;
  static constexpr float kTau = 6.28318530717958647692f;
  static constexpr float kStep = 1.0f / 120.0f;
  // Precomputed 1 - exp(-kStep / kPositionSmoothingSeconds); no per-tick exp.
  static constexpr float kPositionBlend = .28346868943f;
  static float minimum(float a, float b) { return a < b ? a : b; }
  static float maximum(float a, float b) { return a > b ? a : b; }
  static float clamp(float a, float low, float high) { return maximum(low, minimum(a, high)); }
  static uint8_t enemyRadius(uint8_t kind) { return kind == 2 ? 12 : kind == 1 ? 10 : 9; }
  float random() {
    uint32_t value = (randomState_ += 0x6D2B79F5u);
    value = (value ^ (value >> 15)) * (value | 1u);
    value ^= value + ((value ^ (value >> 7)) * (value | 61u));
    return static_cast<float>((value ^ (value >> 14)) >> 8) * (1.0f / 16777216.0f);
  }
  float difficulty() const { return minimum(1, wave_ / 30.0f); }
  void addScore(uint32_t amount) {
    score_ = UINT32_MAX - score_ < amount ? UINT32_MAX : score_ + amount;
  }
  void destroyEnemy(int index) {
    const Enemy &enemy = enemies_[index];
    addScore(enemy.kind == 2 ? 250 : enemy.kind == 1 ? 150 : 100);
    spark(enemy.x, enemy.y, 10);
    enemies_[index] = enemies_[--enemyCount_];
    if (stats_.kills != UINT32_MAX) ++stats_.kills;
  }
  Enemy *addEnemy(float x, float y, uint8_t kind, float speed) {
    if (enemyCount_ >= kMaxEnemies) return nullptr;
    Enemy &enemy = enemies_[enemyCount_++];
    enemy.x = enemy.prevX = enemy.baseX = x;
    enemy.y = enemy.prevY = y;
    enemy.speed = speed;
    enemy.phase = random() * kTau;
    enemy.age = enemy.flash = 0;
    enemy.cooldown = 1.3f + random() * .6f;
    enemy.id = nextId_++;
    enemy.kind = kind % 3;
    enemy.hp = enemy.kind == 2 ? 5 : enemy.kind == 1 ? 3 : 2;
    enemy.volley = enemy.reserved = 0;
    ++stats_.spawned;
    return &enemy;
  }
  void spawnWave() {
    if (bossActive()) return;
    if (wave_ < UINT16_MAX) ++wave_;
    const int count = wave_ < 4 ? 2 : 3;
    const float center = (random() - .5f) * 35;
    for (int i = 0; i < count; ++i) {
      const float x = center + (i - (count - 1) * .5f) * 43;
      const uint8_t kind = static_cast<uint8_t>((wave_ + i - 1) % 3);
      const float outside = kViewRadius + enemyRadius(kind) + 8;
      const float y = -sqrtf(outside * outside - x * x) - i * 15;
      addEnemy(x, y, kind, 19 + difficulty() * 8 + random() * 4);
    }
    nextWave_ = 4.1f - difficulty();
  }
  Bullet *addBullet(float x, float y, float vx, float vy, float life = 8) {
    if (bulletCount_ >= kMaxEnemyBullets) return nullptr;
    Bullet &bullet = bullets_[bulletCount_++];
    bullet = {x, y, vx, vy, life};
    ++stats_.enemyShots;
    return &bullet;
  }
  void angledBullet(float x, float y, float angle, float speed) {
    addBullet(x, y, cosf(angle) * speed, sinf(angle) * speed);
  }
  void volley(Enemy &enemy) {
    const float speed = 32 + difficulty() * 13;
    if (enemy.kind == 0) {
      // Broad downward fan. The gaps stay wide enough for the small hitbox.
      for (int i = -1; i <= 1; ++i)
        angledBullet(enemy.x, enemy.y + 6, kPi * .5f + i * .42f, speed);
    } else if (enemy.kind == 1) {
      // Aim once, rather than homing: lateral movement opens an escape lane.
      const float aim = atan2f(shipY_ - enemy.y, shipX_ - enemy.x);
      angledBullet(enemy.x, enemy.y + 7, aim, speed + 4);
    } else if ((enemy.volley & 1) == 0) {
      // A slow radial flower with a different phase each burst.
      const float phase = enemy.phase + enemy.volley * .23f;
      for (int i = 0; i < 6; ++i)
        angledBullet(enemy.x, enemy.y, phase + i * (kTau / 6), speed * .85f);
    } else {
      // A sparse descending curtain; the missing center column is intentional.
      for (int i = -2; i <= 2; ++i) {
        if (i == 0) continue;
        const float x = enemy.x + i * 24;
        if (x * x + enemy.y * enemy.y < 112.0f * 112.0f)
          addBullet(x, enemy.y, i * 1.4f, speed * .9f);
      }
    }
    ++enemy.volley;
    enemy.cooldown = 3.2f - difficulty() * .5f + random() * .35f;
  }
  void resetBossTargets() {
    for (int i = 0; i < kMaxBossTargets; ++i)
      boss_.hp[i] = i < bossTargetCount(boss_.stage) ? bossTargetHealth(boss_.stage) : 0;
  }
  void startBoss(uint8_t stages) {
    boss_ = {};
    boss_.stage = 1; boss_.stages = stages;
    boss_.y = boss_.prevY = -153;
    boss_.morph = .85f; boss_.cooldown = 1;
    resetBossTargets();
  }
  void queueBoss() {
    if (bossActive() || bossesStarted_ >= stats_.kills / kKillsPerBoss) return;
    ++bossesStarted_;
    startBoss(static_cast<uint8_t>(bossesStarted_ < kMaxBossStages ? bossesStarted_ : kMaxBossStages));
  }
  void bossVolley() {
    const float x = boss_.x, y = boss_.y + 13;
    const float aim = atan2f(shipY_ - y, shipX_ - x);
    const float speed = 32 + boss_.stage * 3;
    if (boss_.stage == 1) {
      for (int i = -1; i <= 1; ++i) angledBullet(x, y, kPi * .5f + i * .42f, speed);
    } else if (boss_.stage == 2) {
      for (int side = -1; side <= 1; side += 2)
        for (int i = -1; i <= 1; i += 2)
          angledBullet(x + side * 22, y, kPi * .5f + i * .27f + sinf(boss_.age) * .12f, speed);
      if ((boss_.volley & 1) != 0)
        angledBullet(x, y, aim, speed + 4);
    } else if (boss_.stage == 3) {
      const float phase = boss_.volley * .21f;
      for (int i = 0; i < 8; ++i) angledBullet(x, y, phase + i * kTau / 8, speed * .9f);
      angledBullet(x, y + 10, aim, speed + 3);
    } else if (boss_.stage == 4) {
      // A readable gap travels across the curtain; two side cannons aim once.
      const int gap = static_cast<int>(boss_.volley % 5) - 2;
      for (int i = -3; i <= 3; ++i) {
        if (i == gap || i == gap + 1) continue;
        addBullet(x + i * 16, y + 12, i * 1.7f, speed);
      }
      for (int side = -1; side <= 1; side += 2) {
        const float sx = x + side * 34;
        const float direction = atan2f(shipY_ - y, shipX_ - sx);
        angledBullet(sx, y, direction, speed * .86f);
      }
    } else if ((boss_.volley & 1) == 0) {
      for (int i = 0; i < 10; ++i)
        angledBullet(x, y, boss_.volley * .17f + i * kTau / 10, speed * .9f);
    } else {
      for (int i = -2; i <= 2; ++i)
        angledBullet(x, y + 10, kPi * .5f + i * .36f + sinf(boss_.age) * .15f, speed);
      for (int side = -1; side <= 1; side += 2) {
        const float sx = x + side * 39;
        const float direction = atan2f(shipY_ - y, shipX_ - sx);
        angledBullet(sx, y, direction, speed + 5);
      }
    }
    ++boss_.volley;
    boss_.cooldown = 2.6f - boss_.stage * .15f;
  }
  void advanceBoss(float travelStep) {
    if (!bossActive()) return;
    boss_.prevX = boss_.x; boss_.prevY = boss_.y;
    boss_.age += kStep;
    boss_.flash = maximum(0, boss_.flash - kStep);
    boss_.x = sinf(boss_.age * .65f) * 12;
    if (boss_.y < -57) {
      boss_.y = minimum(-57, boss_.y + travelStep * 56);
      return;
    }
    if (boss_.morph > 0) { boss_.morph = maximum(0, boss_.morph - kStep); return; }
    boss_.cooldown -= kStep;
    if (boss_.cooldown <= 0) bossVolley();
  }
  void hitBossTarget(uint8_t target) {
    if (!bossActive() || boss_.morph > 0 || !boss_.hp[target]) return;
    ++stats_.hits; ++stats_.bossHits;
    boss_.flash = .09f;
    if (--boss_.hp[target]) return;
    spark(boss_.x + bossTargetX(boss_.stage, target), boss_.y + bossTargetY(boss_.stage, target), 12);
    for (int i = 0; i < bossTargetCount(boss_.stage); ++i) if (boss_.hp[i]) return;
    ++stats_.bossStages;
    if (boss_.stage < boss_.stages) {
      ++boss_.stage; resetBossTargets();
      boss_.morph = .85f; boss_.cooldown = .65f; boss_.volley = 0;
    } else {
      addScore(1000u * boss_.stages);
      spark(boss_.x, boss_.y, kMaxParticles);
      ++stats_.bosses;
      boss_ = {};
      nextWave_ = 1.5f;
    }
  }
  // An armored ellipse sits behind the exposed reactors. Its front ends at
  // y+4, leaving every target in front and reachable by a straight shot.
  float bossArmorHit(float px, float py, float x, float y) const {
    const float width = 18 + boss_.stage * 7.0f;
    return segmentCircleHit((px - boss_.prevX) / width,
        (py - boss_.prevY + 10) / 14, (x - boss_.x) / width,
        (y - boss_.y + 10) / 14, 1);
  }
  void spark(float x, float y, int count) {
    for (int i = 0; i < count && particleCount_ < kMaxParticles; ++i) {
      const float angle = random() * kTau, speed = 12 + random() * 39;
      Particle &particle = particles_[particleCount_++];
      particle.x = x; particle.y = y;
      particle.vx = cosf(angle) * speed; particle.vy = sinf(angle) * speed;
      particle.life = particle.maxLife = .22f + random() * .35f;
    }
  }
  void advanceParticles() {
    for (int i = particleCount_ - 1; i >= 0; --i) {
      Particle &particle = particles_[i];
      particle.life -= kStep;
      if (particle.life <= 0) { particles_[i] = particles_[--particleCount_]; continue; }
      particle.x += particle.vx * kStep; particle.y += particle.vy * kStep;
    }
  }
  void loseLife() {
    if (invulnerable_ || shieldSeconds_ > 0 || gameOver_) return;
    ++stats_.collisions;
    if (lives_) --lives_;
    spark(shipX_, shipY_, 20);
    shieldSeconds_ = 2.4f;
    // Clear nearby projectiles, preventing a burst from consuming all lives.
    for (int i = bulletCount_ - 1; i >= 0; --i) {
      const float dx = bullets_[i].x - shipX_, dy = bullets_[i].y - shipY_;
      if (dx * dx + dy * dy < 38 * 38) bullets_[i] = bullets_[--bulletCount_];
    }
    if (!lives_) {
      gameOver_ = true;
      manualFire_ = false;
      bulletCount_ = shotCount_ = 0;
    }
  }
  void stepFixed() {
    ++stats_.steps;
    time_ += kStep;
    if (time_ >= 1024) time_ -= 1024;
    advanceParticles();
    if (gameOver_) return;
    const float travelStep = kStep * travelBoost();
    scrollY_ += travelStep * 16;
    if (scrollY_ >= 240) scrollY_ -= 240;
    shieldSeconds_ = maximum(0, shieldSeconds_ - kStep);
    const float previousX = shipX_, previousY = shipY_;
    // A 25 ms command filter removes small stationary tremors without momentum
    // or a sticky deadband. Position remains a bounded function of tilt.
    positionTiltX_ += (tiltX_ - positionTiltX_) * kPositionBlend;
    positionTiltY_ += (tiltY_ - positionTiltY_) * kPositionBlend;
    const float radius = positionTiltY_ < 0
        ? kNeutralRadius + positionTiltY_ * (kNeutralRadius - kForwardRadius)
        : kNeutralRadius + positionTiltY_ * (kBackRadius - kNeutralRadius);
    const float angle = positionTiltX_ * kMaxArcAngle;
    shipX_ = sinf(angle) * radius;
    shipY_ = cosf(angle) * radius;
    shipAngle_ = -kPi * .5f + positionTiltX_ * .16f;

    queueBoss();
    advanceBoss(travelStep);
    if (!bossActive()) {
      nextWave_ -= kStep;
      if (nextWave_ <= 0) spawnWave();
    }
    for (int i = enemyCount_ - 1; i >= 0; --i) {
      Enemy &enemy = enemies_[i];
      enemy.prevX = enemy.x; enemy.prevY = enemy.y;
      enemy.age += kStep;
      enemy.flash = maximum(0, enemy.flash - kStep);
      enemy.y += enemy.speed * travelStep;
      enemy.x = enemy.baseX + (sinf(enemy.age * 1.35f + enemy.phase) - sinf(enemy.phase)) * 9;
      if (enemy.y > 142 || enemy.age > 20) {
        enemies_[i] = enemies_[--enemyCount_]; ++stats_.retired; continue;
      }
      enemy.cooldown -= kStep;
      // Shooting begins after entry and stops before enemies reach the ship.
      if (enemy.cooldown <= 0 && enemy.y > -100 && enemy.y < 35) volley(enemy);
    }

    fireCooldown_ = maximum(0, fireCooldown_ - kStep);
    if (firing() && fireCooldown_ <= 0 && shotCount_ < kMaxShots) {
      shots_[shotCount_++] = {shipX_, shipY_ - 10, 0, -230, 1.3f};
      fireCooldown_ = .14f;
      ++stats_.shots;
    }
    for (int i = shotCount_ - 1; i >= 0; --i) {
      Bullet &shot = shots_[i];
      const float px = shot.x, py = shot.y;
      shot.x += shot.vx * kStep; shot.y += shot.vy * kStep; shot.life -= kStep;
      int hit = -1; float earliest = INFINITY;
      for (int e = 0; e < enemyCount_; ++e) {
        const Enemy &enemy = enemies_[e];
        const float t = segmentCircleHit(px - enemy.prevX, py - enemy.prevY,
            shot.x - enemy.x, shot.y - enemy.y, enemyRadius(enemy.kind) * .77f + 1.2f);
        if (t < earliest) { earliest = t; hit = e; }
      }
      int bossTarget = -1;
      bool armor = false;
      if (bossActive()) {
        for (int target = 0; target < bossTargetCount(boss_.stage); ++target) {
          if (!boss_.hp[target]) continue;
          const float x = bossTargetX(boss_.stage, target), y = bossTargetY(boss_.stage, target);
          const float t = segmentCircleHit(px - boss_.prevX - x, py - boss_.prevY - y,
              shot.x - boss_.x - x, shot.y - boss_.y - y, kBossTargetRadius + 1.2f);
          if (t < earliest) { earliest = t; bossTarget = target; hit = -1; }
        }
        const float t = bossArmorHit(px, py, shot.x, shot.y);
        if (t < earliest) { earliest = t; armor = true; hit = bossTarget = -1; }
      }
      if (bossTarget >= 0 || armor) {
        if (bossTarget >= 0) hitBossTarget(static_cast<uint8_t>(bossTarget));
        shots_[i] = shots_[--shotCount_];
      } else if (hit >= 0) {
        Enemy &enemy = enemies_[hit];
        ++stats_.hits;
        enemy.flash = .09f;
        if (--enemy.hp == 0) {
          destroyEnemy(hit);
        }
        shots_[i] = shots_[--shotCount_];
      } else if (shot.life <= 0 || shot.y < -132 || fabsf(shot.x) > 132)
        shots_[i] = shots_[--shotCount_];
    }

    bool struck = false;
    for (int i = bulletCount_ - 1; i >= 0; --i) {
      Bullet &bullet = bullets_[i];
      const float px = bullet.x, py = bullet.y;
      bullet.x += bullet.vx * travelStep; bullet.y += bullet.vy * travelStep; bullet.life -= kStep;
      if (!invulnerable_ && shieldSeconds_ <= 0 &&
          isfinite(segmentCircleHit(px - previousX, py - previousY,
            bullet.x - shipX_, bullet.y - shipY_, kShipHitRadius + 1.7f))) struck = true;
      if (bullet.life <= 0 || bullet.x * bullet.x + bullet.y * bullet.y > 148.0f * 148.0f)
        bullets_[i] = bullets_[--bulletCount_];
    }
    if (!invulnerable_ && shieldSeconds_ <= 0) {
      for (int i = 0; i < enemyCount_; ++i) {
        const Enemy &enemy = enemies_[i];
        if (isfinite(segmentCircleHit(enemy.prevX - previousX, enemy.prevY - previousY,
              enemy.x - shipX_, enemy.y - shipY_, enemyRadius(enemy.kind) * .75f + kShipHitRadius)))
          struck = true;
      }
    }
    if (struck) loseLife();
  }

  Enemy enemies_[kMaxEnemies] = {};
  Bullet bullets_[kMaxEnemyBullets] = {}, shots_[kMaxShots] = {};
  Particle particles_[kMaxParticles] = {};
  Stats stats_ = {};
  Boss boss_ = {};
  uint32_t bossesStarted_ = 0;
  uint32_t randomState_ = 0, nextId_ = 1, score_ = 0;
  uint16_t wave_ = 0;
  uint8_t enemyCount_ = 0, bulletCount_ = 0, shotCount_ = 0, particleCount_ = 0, lives_ = 3;
  float accumulator_ = 0, time_ = 0, scrollY_ = 0, fireCooldown_ = 0, nextWave_ = 0;
  float tiltX_ = 0, tiltY_ = 0, forward_ = 0;
  float positionTiltX_ = 0, positionTiltY_ = 0;
  float shipX_ = 0, shipY_ = kNeutralRadius, shipAngle_ = -kPi * .5f, shieldSeconds_ = 0;
  bool active_ = false, gameOver_ = false, manualFire_ = false, invulnerable_ = false, tiltFire_ = true;
};

static_assert(sizeof(Game) <= 6560, "Share the existing arcade game arena");

} } // namespace sand::bullethell
#endif
