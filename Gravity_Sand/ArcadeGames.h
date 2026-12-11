#ifndef SIMCIRCLE_ARCADE_GAMES_H
#define SIMCIRCLE_ARCADE_GAMES_H

#include <assert.h>
#include <math.h>
#include <new>
#include <stdint.h>
#include <type_traits>
#include "AsteroidsGame.h"
#include "BulletHellGame.h"
#include "TetrisGame.h"

namespace sand { namespace arcade {

enum class Mode : uint8_t { Fluid, Asteroids, BulletHell, Tetris };
constexpr uint8_t kLivesPerRun = 1;

// One uniform draw: 10% Asteroids, 10% Bullet Hell, 5% Tetris.
// [20%,30%) is reserved for Rickroll by the calling mode coordinator.
// Completing an active game returns to fluid without drawing another game.
constexpr uint32_t kAsteroidsThreshold = 429496730u;
constexpr uint32_t kBulletHellThreshold = 858993460u;
constexpr uint32_t kTetrisLowerInclusive = 1288490189u;
constexpr uint32_t kTetrisUpperExclusive = 1503238554u;
inline Mode randomizeMode(Mode active, uint32_t randomBits) {
  if (active != Mode::Fluid) return Mode::Fluid;
  if (randomBits < kAsteroidsThreshold) return Mode::Asteroids;
  if (randomBits < kBulletHellThreshold) return Mode::BulletHell;
  if (randomBits >= kTetrisLowerInclusive && randomBits < kTetrisUpperExclusive) return Mode::Tetris;
  return Mode::Fluid;
}

struct TiltInput { float x, y; };
inline float bulletHellAxisFromGravity(float value) {
  if (!isfinite(value)) return 0;
  const float magnitude = fabsf(value);
  if (magnitude <= .10f) return 0;
  if (magnitude >= .65f) return value < 0 ? -1.0f : 1.0f;
  const float strength = (magnitude - .10f) / .55f;
  return value < 0 ? -strength : strength;
}

// Independent axes let lateral steering coexist with forward movement. Screen
// Y is positive down: negative Y advances toward the field.
inline TiltInput bulletHellTiltFromGravity(float x, float y) {
  return {bulletHellAxisFromGravity(x), bulletHellAxisFromGravity(y)};
}

// The assembled pendant's upright games render 90 degrees counterclockwise:
// local up points toward panel left. Apply the inverse turn to physical tilt
// so steering and forward actions agree with that rendered orientation.
inline TiltInput mountedGameTiltFromGravity(float x, float y) {
  return bulletHellTiltFromGravity(-y, x);
}

// Tetris owns its deadzones and proportional movement/fall rates. Preserve raw
// mounted g on both axes so input is not deadzoned and amplified twice.
inline TiltInput mountedTetrisTiltFromGravity(float x, float y) {
  const float lateral = isfinite(y) ? fmaxf(-1, fminf(1, -y)) : 0;
  const float vertical = isfinite(x) ? fmaxf(-1, fminf(1, x)) : 0;
  return {lateral, vertical};
}

// All snapshots contain only values. Their mutually exclusive payloads share
// the largest game's snapshot space in each render-mailbox copy.
union Frame {
  asteroids::Frame asteroids;
  bullethell::Frame bulletHell;
  tetris::Frame tetris;
  Frame() : asteroids{} {}
};
static_assert(std::is_trivially_copyable<Frame>::value,
              "Arcade snapshots must remain safe to copy through the mailbox");
static_assert(std::is_trivially_destructible<asteroids::Frame>::value &&
              std::is_trivially_destructible<bullethell::Frame>::value &&
              std::is_trivially_destructible<tetris::Frame>::value,
              "Snapshot members must not own resources");
static_assert(sizeof(Frame) == sizeof(asteroids::Frame),
              "Asteroids bounds the shared render snapshots");
static_assert(sizeof(bullethell::Game) <= sizeof(asteroids::Game),
              "Additional games must fit the existing Asteroids memory arena");
static_assert(sizeof(tetris::Game) <= sizeof(asteroids::Game), "Tetris must fit the existing game arena");

class Arena {
 public:
  Arena() = default;
  ~Arena() { stop(); }
  Arena(const Arena &) = delete;
  Arena &operator=(const Arena &) = delete;
  Arena(Arena &&) = delete;
  Arena &operator=(Arena &&) = delete;

  void start(Mode requested, uint32_t seed) {
    stop();
    if (requested == Mode::Asteroids) {
      ::new (static_cast<void *>(&storage_.asteroids)) asteroids::Game;
      mode_ = Mode::Asteroids;
      storage_.asteroids.setAutoFire(false);
      storage_.asteroids.setInvulnerable(false);
      storage_.asteroids.start(seed, kLivesPerRun);
    } else if (requested == Mode::BulletHell) {
      ::new (static_cast<void *>(&storage_.bulletHell)) bullethell::Game;
      mode_ = Mode::BulletHell;
      storage_.bulletHell.setTiltFire(false);
      storage_.bulletHell.setInvulnerable(false);
      storage_.bulletHell.start(seed, kLivesPerRun);
    } else if (requested == Mode::Tetris) {
      ::new (static_cast<void *>(&storage_.tetris)) tetris::Game;
      mode_ = Mode::Tetris;
      storage_.tetris.start(seed);
    }
  }

  void stop() {
    if (mode_ == Mode::Asteroids) storage_.asteroids.~Game();
    else if (mode_ == Mode::BulletHell) storage_.bulletHell.~Game();
    else if (mode_ == Mode::Tetris) storage_.tetris.~Game();
    mode_ = Mode::Fluid;
  }

  Mode mode() const { return mode_; }
  bool active() const { return mode_ != Mode::Fluid; }
  uint32_t score() const {
    if (mode_ == Mode::Asteroids) return storage_.asteroids.score();
    if (mode_ == Mode::BulletHell) return storage_.bulletHell.score();
    if (mode_ == Mode::Tetris) return storage_.tetris.score();
    return 0;
  }
  uint8_t lives() const {
    if (mode_ == Mode::Asteroids) return storage_.asteroids.lives();
    if (mode_ == Mode::BulletHell) return storage_.bulletHell.lives();
    if (mode_ == Mode::Tetris) return storage_.tetris.lives();
    return 0;
  }
  bool gameOver() const {
    if (mode_ == Mode::Asteroids) return storage_.asteroids.gameOver();
    if (mode_ == Mode::BulletHell) return storage_.bulletHell.gameOver();
    if (mode_ == Mode::Tetris) return storage_.tetris.gameOver();
    return false;
  }

  void setTilt(float x, float y) {
    if (mode_ == Mode::Asteroids) storage_.asteroids.setTilt(x, y);
    else if (mode_ == Mode::BulletHell) storage_.bulletHell.setTilt(x, y);
    else if (mode_ == Mode::Tetris) storage_.tetris.setTilt(x, y);
  }
  void setFiring(bool held) {
    if (mode_ == Mode::Asteroids) storage_.asteroids.setFiring(held);
    else if (mode_ == Mode::BulletHell) storage_.bulletHell.setFiring(held);
    else if (mode_ == Mode::Tetris) storage_.tetris.setFiring(held);
  }
  bool bomb() {
    if (mode_ == Mode::Asteroids) return storage_.asteroids.bomb();
    if (mode_ == Mode::BulletHell) return storage_.bulletHell.bomb();
    return false;
  }
  void step(float dt) {
    if (mode_ == Mode::Asteroids) storage_.asteroids.step(dt);
    else if (mode_ == Mode::BulletHell) storage_.bulletHell.step(dt);
    else if (mode_ == Mode::Tetris) storage_.tetris.step(dt);
  }

  void fillFrame(Frame &frame, bool sensorPaused = false) const {
    // Default initialization of a POD member starts its lifetime without
    // clearing unused capacity. fillFrame writes every field consumed by the
    // renderer, including the valid element counts. No live state is shared.
    if (mode_ == Mode::Asteroids) {
      ::new (static_cast<void *>(&frame.asteroids)) asteroids::Frame;
      storage_.asteroids.fillFrame(frame.asteroids, sensorPaused);
    } else if (mode_ == Mode::BulletHell) {
      ::new (static_cast<void *>(&frame.bulletHell)) bullethell::Frame;
      storage_.bulletHell.fillFrame(frame.bulletHell, sensorPaused);
    } else if (mode_ == Mode::Tetris) {
      ::new (static_cast<void *>(&frame.tetris)) tetris::Frame;
      storage_.tetris.fillFrame(frame.tetris, sensorPaused);
    } else {
      ::new (static_cast<void *>(&frame.asteroids)) asteroids::Frame{};
    }
  }

  asteroids::Game &asteroids() {
    assert(mode_ == Mode::Asteroids);
    return storage_.asteroids;
  }
  const asteroids::Game &asteroids() const {
    assert(mode_ == Mode::Asteroids);
    return storage_.asteroids;
  }
  bullethell::Game &bulletHell() {
    assert(mode_ == Mode::BulletHell);
    return storage_.bulletHell;
  }
  const bullethell::Game &bulletHell() const {
    assert(mode_ == Mode::BulletHell);
    return storage_.bulletHell;
  }

  tetris::Game &tetris() { assert(mode_ == Mode::Tetris); return storage_.tetris; }
  const tetris::Game &tetris() const { assert(mode_ == Mode::Tetris); return storage_.tetris; }

 private:
  union Storage {
    asteroids::Game asteroids;
    bullethell::Game bulletHell;
    tetris::Game tetris;
    Storage() {} // No game is constructed until start().
    ~Storage() {} // Arena::stop explicitly destroys the selected member.
  } storage_;
  Mode mode_ = Mode::Fluid;
};

static_assert(sizeof(Arena) <= sizeof(asteroids::Game) + alignof(asteroids::Game),
              "Only a small active-mode tag may grow the game arena");

} } // namespace sand::arcade
#endif
