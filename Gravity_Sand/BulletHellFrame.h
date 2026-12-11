#ifndef SIMCIRCLE_BULLET_HELL_FRAME_H
#define SIMCIRCLE_BULLET_HELL_FRAME_H

#include <stdint.h>

namespace sand { namespace bullethell {

constexpr int kMaxEnemies = 12;
constexpr int kMaxEnemyBullets = 96;
constexpr int kMaxShots = 24;
constexpr int kMaxParticles = 32;
constexpr float kViewRadius = 116.0f;
constexpr float kShipHitRadius = 3.2f;
constexpr float kNeutralRadius = 80.0f;
constexpr float kForwardRadius = 64.0f;
constexpr float kBackRadius = 106.0f; // Leaves the banked tail inside the 116px wall.
constexpr float kMaxArcAngle = 1.15f; // +/-66 degrees; 51% more horizontal travel.
constexpr float kPositionSmoothingSeconds = .025f;
constexpr float kMaxTravelBoost = 1.8f;
constexpr uint8_t kKillsPerBoss = 5;
constexpr uint8_t kMaxBossStages = 5;
constexpr uint8_t kMaxBossTargets = 3;
constexpr float kBossTargetRadius = 6.5f;

// One to three exposed reactors sit in front of the armored body. Keep this
// layout shared by simulation and drawing so a bright target is a true target.
inline uint8_t bossTargetCount(uint8_t stage) {
  return stage == 1 ? 1 : stage == 2 || stage == 4 ? 2 : 3;
}
inline uint8_t bossTargetHealth(uint8_t stage) { return 4 + stage; }
inline float bossTargetX(uint8_t stage, uint8_t target) {
  const uint8_t count = bossTargetCount(stage);
  const float spread = stage == 2 ? 22.0f : stage == 3 ? 27.0f : stage == 4 ? 34.0f : 39.0f;
  return count == 1 ? 0 : count == 2 ? (target ? spread : -spread) : (target - 1.0f) * spread;
}
inline float bossTargetY(uint8_t stage, uint8_t target) {
  return bossTargetCount(stage) == 3 && target == 1 ? 23.0f : 13.0f;
}

// Screen-center-relative positions; the renderer adds (119.5,119.5).
// Enemy angle is a small bank around a downward-facing outline. Ship angle
// follows the conventional zero-right convention, with -pi/2 pointing up.
struct EnemyFrame {
  float x, y, angle;
  uint8_t kind, radius, hitFlash, reserved;
};
struct BulletFrame { float x, y; };
struct ParticleFrame {
  int16_t x, y; // Quarter pixels.
  int8_t dx, dy; // Backward streak delta in sixteenths of a pixel.
  uint8_t alpha, reserved;
};
struct BossFrame {
  float x, y, age, morph;
  uint8_t stage, stages, hp[kMaxBossTargets], hitFlash;
};
struct Frame {
  EnemyFrame enemies[kMaxEnemies];
  BulletFrame bullets[kMaxEnemyBullets];
  BulletFrame shots[kMaxShots];
  ParticleFrame particles[kMaxParticles];
  BossFrame boss; // stage zero means no boss; all values are copied, never pointers.
  uint8_t enemyCount, enemyBulletCount, shotCount, particleCount, lives;
  uint16_t wave;
  uint32_t score;
  float shipX, shipY, shipAngle, forwardTilt, shieldSeconds, time, scrollY;
  bool firing, gameOver, sensorPaused;
};

static_assert(sizeof(EnemyFrame) == 16, "Keep enemy snapshots compact");
static_assert(sizeof(ParticleFrame) == 8, "Keep debris snapshots compact");
static_assert(sizeof(BossFrame) <= 24, "Boss geometry stays procedural");
static_assert(sizeof(Frame) <= 2596, "Share the existing arcade snapshot arena");

} } // namespace sand::bullethell

#endif
