#include "../Gravity_Sand/ArcadeMotionInput.h"
#include "../Gravity_Sand/AsteroidsGame.h"
#include "../Gravity_Sand/GameButtonActions.h"
#include "../shared/MotionHealth.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

using sand::arcade::MotionInput;
using motion::Vec3;
static uint32_t nowUs = 1000000;
static MotionInput input;
static void sample(Vec3 accel = Vec3(0, 0, 1), Vec3 gyro = Vec3(),
                   float x = .30f, float y = -.40f) {
  nowUs += 5000;
  input.update(nowUs, true, true, true, nowUs, accel, gyro, x, y);
}

int main() {
  assert(input.paused(nowUs));
  sample();
  const uint32_t accepted = nowUs;
  for (int i = 1; i <= 30; ++i) {
    const uint32_t poll = accepted + i * 5000;
    input.update(poll, true, true, false, accepted, Vec3(4, 4, 4), Vec3(500, 0, 0), 1, 1);
    assert(!input.paused(poll));
    assert(input.tiltX(poll) == .30f && input.tiltY(poll) == -.40f);
  }
  nowUs = accepted + 150001;
  assert(input.paused(nowUs));
  assert(input.tiltX(nowUs) == 0 && input.tiltY(nowUs) == 0);
  sample(Vec3(0, 0, 1), Vec3(), -.6f, .2f);
  assert(!input.paused(nowUs) && input.tiltX(nowUs) == -.6f && input.tiltY(nowUs) == .2f);
  puts("PASS Rejected packets retain position command; sustained loss pauses and the next accepted sample resumes immediately");

  // Abrupt accepted motion is a direct position command, without any shake
  // gesture, calm rearming interval or temporary steering hold.
  for (int i = 0; i < 400; ++i) {
    const float x = i % 2 ? -1.f : 1.f;
    sample(Vec3(x * 1.6f, 0, 1), Vec3(0, 300, 0), x, -x);
    assert(!input.paused(nowUs));
    assert(input.tiltX(nowUs) == x && input.tiltY(nowUs) == -x);
  }
  sample(Vec3(0, 0, 1), Vec3(), .15f, -.23f);
  assert(input.tiltX(nowUs) == .15f && input.tiltY(nowUs) == -.23f);
  puts("PASS Rapid motion, reversals and return to neutral update the command on every accepted sample without settling");

  const uint32_t last = nowUs;
  input.update(nowUs + 1000, true, true, true, nowUs, Vec3(0, 0, 1), Vec3(), 1, 1);
  assert(input.tiltX(nowUs + 1000) == .15f);
  input.update(nowUs + 5000, true, true, true, nowUs + 5000, Vec3(NAN, 0, 1), Vec3(), 1, 1);
  input.update(nowUs + 10000, true, true, true, nowUs + 10000, Vec3(0, 0, 1), Vec3(INFINITY, 0, 0), 1, 1);
  input.update(nowUs + 15000, true, true, true, nowUs + 15000, Vec3(0, 0, 1), Vec3(), NAN, 1);
  input.update(nowUs + 20000, true, true, true, nowUs + 20000, Vec3(9, 0, 1), Vec3(), 1, 1);
  assert(input.tiltX(nowUs + 20000) == .15f && input.tiltY(nowUs + 20000) == -.23f);
  assert(input.paused(last + 150001));
  input.update(nowUs, false, false, false, nowUs, Vec3(), Vec3(), 0, 0);
  assert(input.paused(nowUs));
  sample(Vec3(0, 0, 1), Vec3(), 4, -4);
  assert(input.tiltX(nowUs) == 1 && input.tiltY(nowUs) == -1);
  input.reset();
  assert(input.paused(nowUs));
  puts("PASS Duplicate, invalid, disconnected and old data cannot replace accepted commands; finite inputs clamp to bounds");

  nowUs = UINT32_MAX - 2000;
  sample();
  assert(!input.paused(nowUs + 150000));
  assert(input.paused(nowUs + 150001));
  sample(Vec3(0, 0, 1), Vec3(), -.2f, .6f);
  assert(input.tiltX(nowUs) == -.2f && input.tiltY(nowUs) == .6f);
  printf("PASS Freshness and direct recovery across micros rollover; fixed state=%zu bytes.\n", sizeof(MotionInput));

  sand::asteroids::Game game;
  game.start(19, 1);
  game.setInvulnerable(true);
  game.setAutoFire(false);
  input.reset();
  uint32_t lastAccepted = nowUs;
  for (int i = 0; i < 600; ++i) {
    nowUs += 5000;
    const bool fresh = i % 20 != 19; // Repeated isolated rejected conversions.
    if (fresh) lastAccepted = nowUs;
    const float x = i % 2 ? -.7f : .7f;
    input.update(nowUs, true, true, fresh, lastAccepted,
      Vec3(x * 2, .7f, 1), Vec3(200, 100, -300), x, -.7f);
    assert(!input.paused(nowUs));
    game.setTilt(input.tiltX(nowUs), input.tiltY(nowUs));
    game.step(.005f);
  }
  assert(game.time() > 2.99f && game.stats().steps >= 359);
  assert(game.stats().shots == 0 && game.speed() > 0);
  puts("PASS Asteroids keeps running through rapid tilt, shake-like accepted motion and repeated isolated rejected packets without enabling fire");

  sand::arcade::Arena arena;
  sand::tetris::Frame before, after;
  for (uint32_t seed = 1; seed < 10; ++seed) {
    arena.start(sand::arcade::Mode::Tetris, seed);
    arena.tetris().fillFrame(before);
    if (before.kind != 1) break; // Square has no visible rotation.
  }
  assert(before.kind != 1);
  motion::MotionHealth fluidHealth;
  input.reset();
  uint32_t errors = 0, fireUntil = 0;
  bool firePulse = false;
  lastAccepted = nowUs;
  // Shake-like accepted motion plus one rejected conversion every100ms.
  // The fluid gate never recovers, but Tetris must keep falling and both
  // rotation/drop buttons must work immediately using the fresh input gate.
  for (int i = 0; i < 600; ++i) {
    nowUs += 5000;
    const bool fresh = i % 20 != 19;
    if (fresh) lastAccepted = nowUs;
    else ++errors;
    fluidHealth.update(nowUs, errors, true, true, fresh);
    assert(!fluidHealth.trusted(nowUs));
    const auto raw = sand::arcade::mountedTetrisTiltFromGravity(-.20f, i % 2 ? -.07f : .07f);
    input.update(nowUs, true, true, fresh, lastAccepted,
      Vec3(i % 2 ? -1.6f : 1.6f, .7f, 1), Vec3(200, 100, -300), raw.x, raw.y);
    const bool qualified = !input.paused(nowUs);
    assert(qualified);
    assert(fabsf(input.tiltX(nowUs)) == .07f && input.tiltY(nowUs) == -.20f);
    arena.setTilt(input.tiltX(nowUs), input.tiltY(nowUs));
    if (i == 40 || i == 80)
      assert(sand::arcade::triggerSecondaryAction(arena, qualified, nowUs / 1000, firePulse, fireUntil) ==
        sand::arcade::SecondaryAction::Rotate);
    arena.step(.005f);
    assert(arena.tetris().lateralRate() == 0); // Preserve Tetris's own raw-g center zone.
  }
  arena.tetris().fillFrame(after, input.paused(nowUs));
  assert(after.time > 2.99f && !after.sensorPaused && !after.gameOver);
  assert(after.y > before.y && after.rotation == ((before.rotation + 2) & 3));
  assert(!firePulse && after.kind == before.kind && after.x == before.x);
  const uint32_t scoreBeforeDrop = after.score;
  const int dropDistance = after.ghostY - after.y;
  assert(dropDistance > 0 && !fluidHealth.trusted(nowUs));
  assert(sand::arcade::triggerPrimaryAction(arena, !input.paused(nowUs)) == sand::arcade::PrimaryAction::HardDrop);
  arena.tetris().fillFrame(after, input.paused(nowUs));
  int occupied = 0;
  for (const auto &row : after.board) for (uint8_t value : row) occupied += value != 0;
  assert(occupied == 4 && after.score == scoreBeforeDrop + 2u * dropDistance);
  assert(!after.gameOver && after.y < 1);
  puts("PASS Tetris keeps falling, Randomize rotates and Explode hard-drops through shake-like motion/rejected samples while the fluid recovery gate remains closed; raw-g neutral zone retained");

  const auto pausedState = after;
  nowUs = lastAccepted + MotionInput::kFreshnessUs + 1;
  assert(input.paused(nowUs));
  // The production loop does not advance a game during genuine sensor loss.
  if (!input.paused(nowUs)) arena.step(.01f);
  arena.tetris().fillFrame(after, input.paused(nowUs));
  assert(after.sensorPaused && after.time == pausedState.time && after.y == pausedState.y);
  assert(sand::arcade::triggerPrimaryAction(arena, false) == sand::arcade::PrimaryAction::Ignored);
  sample(Vec3(0, 0, 1), Vec3(), .07f, -.20f);
  assert(!input.paused(nowUs));
  arena.setTilt(input.tiltX(nowUs), input.tiltY(nowUs));
  arena.step(.01f);
  arena.tetris().fillFrame(after, input.paused(nowUs));
  assert(!after.sensorPaused && after.time > pausedState.time);
  puts("PASS Real Tetris sensor loss still pauses safely; the first valid sample resumes play without a 750ms shake cooldown");
}
