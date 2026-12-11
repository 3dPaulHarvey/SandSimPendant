#ifndef SIMCIRCLE_ASTEROIDS_FRAME_H
#define SIMCIRCLE_ASTEROIDS_FRAME_H

#include <stdint.h>
#include "AsteroidsStructures.h"

namespace sand {
namespace asteroids {

constexpr int kMaxRocks = 64;
constexpr int kMaxBullets = 32;
constexpr int kMaxParticles = 96;
constexpr float kViewRadius = 116.0f;
constexpr float kMaxSpeed = 48.0f;
constexpr float kBoostSpeed = kMaxSpeed * 2;
constexpr float kBoostDuration = 2.0f;
constexpr float kTiltFullScaleG = 0.65f;
constexpr float kTiltEngageG = 0.22f;
constexpr float kTiltReleaseG = 0.18f;
constexpr float kTiltEngage = kTiltEngageG / kTiltFullScaleG;
constexpr float kTiltRelease = kTiltReleaseG / kTiltFullScaleG;

// Positions are relative to the ship. The renderer adds the display center.
// Outlines have seven vertices for tier 1 and ten otherwise. Each byte is
// a radial multiplier in units of 1/255, not a palette index or angle.
struct RockFrame {
  float x, y, angle;
  uint8_t tier, radius, vertices[10];
};
struct BulletFrame { float x, y; };
struct ParticleFrame {
  int16_t x, y; // Quarter-pixel coordinates: divide by four.
  int8_t dx, dy; // Backward streak delta: divide by sixteen, subtract from x/y.
  uint8_t alpha, reserved;
};
struct StructureFrame {
  float x, y;
  uint16_t broken;
  uint8_t kind, quarter;
};

// Copied through the existing one-frame mailbox. It owns no pointers and can
// safely outlive the physics tick that produced it. Only counts are populated.
struct Frame {
  RockFrame rocks[kMaxRocks];
  BulletFrame bullets[kMaxBullets];
  ParticleFrame particles[kMaxParticles];
  StructureFrame structures[kMaxStructures];
  uint8_t rockCount, bulletCount, particleCount, lives, structureCount;
  uint32_t score;
  float heading, thrust, shieldSeconds, time;
  float starOffsetX, starOffsetY; // Parallax displacement, wrapped to [0,240).
  bool gameOver, sensorPaused;
};

static_assert(sizeof(RockFrame) == 24, "Keep asteroid snapshots compact");
static_assert(sizeof(ParticleFrame) == 8, "Keep debris snapshots compact");
static_assert(sizeof(StructureFrame) == 12, "Keep structure snapshots compact");
static_assert(sizeof(Frame) <= 2700, "Bound mailbox storage for the game");

} // namespace asteroids
} // namespace sand

#endif
