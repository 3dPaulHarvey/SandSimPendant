#define ASTEROIDS_TESTING
#define BULLET_HELL_TESTING
#define TETRIS_TESTING
#include "../Gravity_Sand/GameButtonActions.h"
#include "../shared/PendantButtons.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

using sand::arcade::Arena;
using sand::arcade::Mode;
using sand::arcade::SecondaryAction;
using sand::arcade::triggerSecondaryAction;
using sand::arcade::PrimaryAction;
using sand::arcade::triggerPrimaryAction;
using sand::arcade::shooterFireHeld;

static sand::tetris::Frame tetrisFrame(Arena &arena) {
  sand::tetris::Frame frame;
  arena.tetris().fillFrame(frame);
  return frame;
}

static void shooterActionAndNaturalExit(Mode mode) {
  Arena arena;
  arena.start(mode, 123);
  if (mode == Mode::Asteroids) {
    arena.asteroids().testClearWorld();
    arena.asteroids().setAutoFire(false);
  } else arena.bulletHell().testClearWorld();
  bool pulse = false;
  uint32_t until = 999;
  assert(triggerSecondaryAction(arena, false, 1000, pulse, until) == SecondaryAction::Ignored);
  assert(!pulse && until == 999 && arena.mode() == mode);
  assert(triggerSecondaryAction(arena, true, 1000, pulse, until) == SecondaryAction::FirePulse);
  assert(pulse && until == 1220 && arena.mode() == mode && arena.lives() == 1);
  arena.setFiring(pulse); arena.step(1.0f / 120);
  const uint32_t shots = mode == Mode::Asteroids ? arena.asteroids().stats().shots
                                                : arena.bulletHell().stats().shots;
  assert(shots > 0 && arena.active() && !arena.gameOver());
  assert(triggerSecondaryAction(arena, true, 1100, pulse, until) == SecondaryAction::FirePulse);
  assert(until == 1320 && arena.mode() == mode); // Repeated presses extend only the pulse.
  const uint32_t wrapped = UINT32_MAX - 50;
  assert(triggerSecondaryAction(arena, true, wrapped, pulse, until) == SecondaryAction::FirePulse);
  assert(static_cast<int32_t>((wrapped + 219) - until) < 0);
  assert(static_cast<int32_t>((wrapped + 220) - until) == 0);

  arena.setFiring(false); pulse = false;
  if (mode == Mode::Asteroids) {
    auto &game = arena.asteroids(); game.testClearWorld(); game.testSetShield(0);
    assert(game.testAddRock(game.cameraX(), game.cameraY(), 1));
  } else {
    auto &game = arena.bulletHell(); game.testClearWorld(); game.testSetShield(0);
    assert(game.testAddBullet(game.shipX(), game.shipY(), 0, 0));
  }
  arena.step(1.0f / 120);
  assert(arena.gameOver() && arena.lives() == 0 && arena.mode() == mode);
  assert(triggerSecondaryAction(arena, true, 2000, pulse, until) == SecondaryAction::Ignored);
  assert(!pulse && arena.gameOver() && arena.mode() == mode);
  // The natural-completion coordinator still sees the active mode and chooses
  // fluid, even for a random number that would otherwise enter another game.
  const Mode destination = sand::arcade::randomizeMode(arena.mode(), 0);
  assert(destination == Mode::Fluid);
  arena.start(destination, 123);
  assert(!arena.active());
}

static void primaryHardDropAndTopOut() {
  Arena arena; arena.start(Mode::Tetris, 99);
  arena.tetris().testSetPiece(0, 0, 2, 2);
  bool pulse = false; uint32_t until = 0;
  const auto before = tetrisFrame(arena);
  assert(triggerPrimaryAction(arena, false) == PrimaryAction::Ignored);
  const auto paused = tetrisFrame(arena);
  assert(!memcmp(&before, &paused, sizeof(before)));
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::HardDrop);
  assert(arena.mode() == Mode::Tetris && !arena.gameOver() && !pulse && until == 0);
  const auto dropped = tetrisFrame(arena);
  // The horizontal I lands on the bottom row immediately, earns two points
  // per dropped row, locks all four cells, and advances the next-piece queue.
  assert(before.ghostY == sand::tetris::kRows - 2);
  for (int y = 0; y < sand::tetris::kRows; ++y)
    for (int x = 0; x < sand::tetris::kColumns; ++x)
      assert(dropped.board[y][x] == (y == sand::tetris::kRows-1 && x >= 2 && x <= 5 ? 1 : 0));
  assert(dropped.score == before.score + 2u*(before.ghostY-before.y));
  assert(dropped.kind == before.next && dropped.rotation == 0 && dropped.y == -1);
  assert(dropped.time == before.time && dropped.clearMask == 0);
  assert(arena.tetris().fallRate() == 1.25f);

  arena.start(Mode::Tetris, 99);
  auto &game = arena.tetris(); game.testSetPiece(0, 1, 2, 0);
  for (int y = sand::tetris::kRows-4; y < sand::tetris::kRows; ++y)
    for (int x = 0; x < sand::tetris::kColumns; ++x) if (x != 4) game.testSetCell(x, y, 3);
  const uint8_t nextAfterClear = tetrisFrame(arena).next;
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::HardDrop);
  const auto clearing = tetrisFrame(arena);
  assert(clearing.clearMask != 0);
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  assert(triggerSecondaryAction(arena, true, 201, pulse, until) == SecondaryAction::Ignored);
  const auto stillClearing = tetrisFrame(arena);
  assert(!memcmp(&clearing, &stillClearing, sizeof(clearing)));
  for (int i = 0; i < 30; ++i) arena.step(1.0f/120);
  const auto cleared = tetrisFrame(arena);
  assert(cleared.clearMask == 0 && cleared.lines == 4 && cleared.kind == nextAfterClear && cleared.y == -1);
  for (const auto &row : cleared.board) for (uint8_t value : row) assert(value == 0);
  assert(cleared.score == clearing.score + 800); // Ignored presses were not queued.

  arena.start(Mode::Tetris, 31);
  game.testSetPiece(1, 0, 3, -1); game.testSetCell(4, 1, 5);
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::HardDrop); // Immediate lock-out.
  assert(arena.gameOver() && arena.mode() == Mode::Tetris);
  const auto topOut = tetrisFrame(arena);
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  assert(triggerSecondaryAction(arena, true, 301, pulse, until) == SecondaryAction::Ignored);
  const auto dead = tetrisFrame(arena);
  assert(!memcmp(&topOut, &dead, sizeof(topOut)));
  const Mode destination = sand::arcade::randomizeMode(arena.mode(), 0);
  assert(destination == Mode::Fluid);
  arena.start(destination, 88);
  assert(!arena.active());
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  assert(triggerSecondaryAction(arena, true, 302, pulse, until) == SecondaryAction::Ignored);
  puts("PASS Primary hard-drop lands, scores, locks and spawns immediately; pause/clear/dead inputs are ignored and top-out still selects fluid");
}

static void debouncedTetrisButtonsAndChord() {
  Arena arena; arena.start(Mode::Tetris, 77);
  arena.tetris().testSetPiece(0, 0, 2, 0);
  input::PendantButtons buttons;
  bool pulse = false; uint32_t until = 0; int rotations = 0, drops = 0;
  const auto sample = [&](uint32_t now, bool primary, bool secondary) {
    const auto actions = buttons.update(primary, secondary, now);
    if (actions.randomize || actions.morph) {
      assert(triggerSecondaryAction(arena, true, now, pulse, until) == SecondaryAction::Rotate);
      ++rotations;
    }
    if (actions.explode) {
      assert(triggerPrimaryAction(arena, true) == PrimaryAction::HardDrop);
      ++drops;
    }
    assert(arena.mode() == Mode::Tetris);
  };
  sample(0, false, false);
  sample(10, false, true); sample(20, false, false); // Bounce does nothing.
  sample(30, false, true); sample(55, false, true);
  for (uint32_t now = 56; now <= 1000; now += 10) sample(now, false, true);
  assert(rotations == 1 && drops == 0 && tetrisFrame(arena).rotation == 1);
  // Holding Randomize does not rotate repeatedly, drop, or lock the piece.
  for (const auto &row : tetrisFrame(arena).board) for (uint8_t value : row) assert(value == 0);
  sample(1010, false, false); sample(1035, false, false);
  sample(1040, true, false); sample(1050, false, false); // Primary bounce cannot drop.
  assert(drops == 0);
  sample(1060, true, false); sample(1085, true, false);
  const auto afterPrimary = tetrisFrame(arena);
  int occupied = 0;
  for (const auto &row : afterPrimary.board) for (uint8_t value : row) occupied += value != 0;
  assert(drops == 1 && occupied == 4 && afterPrimary.rotation == 0 && afterPrimary.y == -1 && afterPrimary.score == 12);
  for (uint32_t now = 1090; now <= 1500; now += 10) sample(now, true, false);
  const auto heldPrimary = tetrisFrame(arena);
  assert(drops == 1 && !memcmp(&afterPrimary, &heldPrimary, sizeof(afterPrimary)));
  // Holding primary across real physics ticks leaves the successor un-dropped.
  for (int i = 0; i < 60; ++i) {
    arena.setFiring(shooterFireHeld(Mode::Tetris, false, false));
    arena.step(1.0f/120);
  }
  const auto nextStillFalling = tetrisFrame(arena);
  assert(nextStillFalling.y == -1 && nextStillFalling.score == afterPrimary.score);
  assert(!memcmp(nextStillFalling.board, afterPrimary.board, sizeof(afterPrimary.board)));
  // Select a rotatable successor explicitly so the seven-bag's square cannot
  // turn a correct ignored rotation into a nondeterministic assertion failure.
  arena.tetris().testSetPiece(0, 0, 0, 0);
  sample(1510, true, true); sample(1535, true, true); // The chord rotates too.
  sample(1550, false, false); sample(1575, false, false);
  const auto released = tetrisFrame(arena);
  assert(rotations == 2 && drops == 1 && released.rotation == 1 && !pulse && until == 0);
  assert(released.score == afterPrimary.score && !memcmp(released.board, afterPrimary.board, sizeof(afterPrimary.board)));
  // A fresh primary press is required to drop another piece.
  sample(1600, true, false); sample(1625, true, false);
  const auto secondDrop = tetrisFrame(arena);
  occupied = 0;
  for (const auto &row : secondDrop.board) for (uint8_t value : row) occupied += value != 0;
  assert(drops == 2 && rotations == 2 && occupied == 8 && secondDrop.score == 24 && secondDrop.y == -1);
  assert(arena.tetris().fallRate() == 1.25f);
  puts("PASS Debounced Explode drops once per press; holds/releases leave the successor alone, while Randomize and its held-primary chord rotate");
}

static uint32_t shotTotal(Arena &arena) {
  return arena.mode() == Mode::Asteroids ? arena.asteroids().stats().shots : arena.bulletHell().stats().shots;
}

static unsigned bombTargets(Arena &arena) {
  return arena.mode() == Mode::Asteroids ? arena.asteroids().rockCount() :
    arena.bulletHell().enemyCount();
}

static void addVisibleThreat(Arena &arena) {
  if (arena.mode() == Mode::Asteroids)
    assert(arena.asteroids().testAddRock(arena.asteroids().cameraX() + 65, arena.asteroids().cameraY(), 2));
  else assert(arena.bulletHell().testAddEnemy(65, 0, 2));
}

static void bombPressAndManualFire(Mode mode) {
  Arena arena; arena.start(mode, 918);
  if (mode == Mode::Asteroids) arena.asteroids().testClearWorld();
  else arena.bulletHell().testClearWorld();
  addVisibleThreat(arena);
  assert(triggerPrimaryAction(arena, false) == PrimaryAction::Ignored);
  assert(bombTargets(arena) == 1 && shotTotal(arena) == 0);
  input::PendantButtons buttons;
  bool pulse = false; uint32_t until = 0;
  int bombs = 0, fires = 0;
  const auto sample = [&](uint32_t now, bool primary, bool secondary) {
    const auto actions = buttons.update(primary, secondary, now);
    if (actions.explode) {
      assert(triggerPrimaryAction(arena, true) == PrimaryAction::Bomb);
      ++bombs;
    }
    if (actions.randomize || actions.morph) {
      assert(triggerSecondaryAction(arena, true, now, pulse, until) == SecondaryAction::FirePulse);
      ++fires;
    }
    if (pulse && static_cast<int32_t>(now - until) >= 0) pulse = false;
    arena.setFiring(shooterFireHeld(mode, buttons.randomizeHeld(), pulse));
    arena.step(1.0f / 120);
    assert(arena.mode() == mode && !arena.gameOver());
  };
  sample(0, false, false);
  sample(10, true, false); sample(20, false, false); // Bounce is not an attack.
  sample(30, true, false); sample(55, true, false);
  assert(bombs == 1 && bombTargets(arena) == 0 && shotTotal(arena) == 0);
  addVisibleThreat(arena);
  for (uint32_t now = 60; now <= 1000; now += 10) sample(now, true, false);
  // New threats survive a held primary; it neither fires nor repeats a bomb.
  assert(bombs == 1 && bombTargets(arena) == 1 && shotTotal(arena) == 0);
  sample(1010, true, true); sample(1035, true, true);
  assert(fires == 1 && bombs == 1 && shotTotal(arena) > 0);
  const uint32_t firstShots = shotTotal(arena);
  for (uint32_t now = 1040; now <= 2040; now += 10) sample(now, true, true);
  assert(!pulse && buttons.randomizeHeld() && shotTotal(arena) > firstShots);
  sample(2050, false, false); sample(2075, false, false);
  const uint32_t stopped = shotTotal(arena);
  for (uint32_t now = 2080; now <= 2500; now += 10) sample(now, false, false);
  assert(shotTotal(arena) == stopped);
  addVisibleThreat(arena);
  sample(2510, true, false); sample(2535, true, false);
  assert(bombs == 2 && bombTargets(arena) == 0 && shotTotal(arena) == stopped);
  assert(arena.lives() == 1 && arena.mode() == mode);
  if (mode == Mode::Asteroids) {
    auto &game = arena.asteroids(); game.testClearWorld(); game.testSetShield(0);
    assert(game.testAddRock(game.cameraX(), game.cameraY(), 1));
  } else {
    auto &game = arena.bulletHell(); game.testClearWorld(); game.testSetShield(0);
    assert(game.testAddBullet(game.shipX(), game.shipY(), 0, 0));
  }
  arena.step(1.0f / 120);
  assert(arena.gameOver() && triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  arena.stop();
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
}

static void bulletHellBombPreservesDanger() {
  Arena arena; arena.start(Mode::BulletHell, 73);
  auto &game = arena.bulletHell();
  game.testClearWorld(); game.testSetShield(0);
  assert(game.testAddEnemy(65, 0, 2));
  // This existing projectile is already on the ship. Bombing its source must
  // not remove the shot or protect the player when physics next advances.
  assert(game.testAddBullet(game.shipX(), game.shipY(), 0, 0));
  assert(game.testAddShot(-60, -40, 0, -230));
  input::PendantButtons buttons;
  int bombs = 0;
  const auto sample = [&](uint32_t now, bool primary) {
    const auto actions = buttons.update(primary, false, now);
    if (actions.explode) {
      assert(triggerPrimaryAction(arena, true) == PrimaryAction::Bomb);
      ++bombs;
    }
    assert(!actions.randomize && !actions.morph);
  };
  sample(0, false);
  sample(10, true); sample(20, false); // Bounce preserves every object.
  assert(bombs == 0 && game.enemyCount() == 1 && game.enemyBulletCount() == 1);
  sample(30, true); sample(55, true);
  assert(bombs == 1 && game.enemyCount() == 0 && game.enemyBulletCount() == 1);
  assert(game.shotCount() == 1 && game.shot(0).x == -60 && game.shot(0).y == -40);
  assert(game.enemyBullet(0).x == game.shipX() && game.enemyBullet(0).y == game.shipY());
  assert(game.testAddEnemy(65, 0, 2));
  for (uint32_t now = 60; now <= 1000; now += 10) sample(now, true);
  sample(1010, false); sample(1035, false);
  assert(bombs == 1 && game.enemyCount() == 1 && game.enemyBulletCount() == 1);
  assert(game.shotCount() == 1 && game.shieldSeconds() == 0 && !game.gameOver());
  arena.step(1.0f / 120);
  assert(arena.gameOver() && arena.lives() == 0 && game.stats().collisions == 1);
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  puts("PASS Debounced Bullet Hell bomb preserves both projectile types; held primary never repeats, and the surviving hostile shot still ends the run");
}

static void asteroidsBoostPressAndManualFire() {
  Arena arena; arena.start(Mode::Asteroids, 918);
  auto &game = arena.asteroids();
  game.testClearWorld(); game.testSetStructureSpawning(false);
  game.setInvulnerable(true);
  assert(game.testAddRock(65, 0, 2));
  assert(triggerPrimaryAction(arena, false) == PrimaryAction::Ignored);
  assert(game.boostSeconds() == 0 && game.rockCount() == 1);
  input::PendantButtons buttons;
  bool pulse = false; uint32_t until = 0;
  int boosts = 0, fires = 0;
  const auto sample = [&](uint32_t now, bool primary, bool secondary) {
    const auto actions = buttons.update(primary, secondary, now);
    if (actions.explode) {
      const unsigned rocks = game.rockCount();
      const uint32_t score = game.score(), shots = game.stats().shots;
      assert(triggerPrimaryAction(arena, true) == PrimaryAction::Boost);
      assert(game.rockCount() == rocks && game.score() == score && game.stats().shots == shots);
      ++boosts;
    }
    if (actions.randomize || actions.morph) {
      assert(triggerSecondaryAction(arena, true, now, pulse, until) == SecondaryAction::FirePulse);
      ++fires;
    }
    if (pulse && static_cast<int32_t>(now - until) >= 0) pulse = false;
    arena.setFiring(shooterFireHeld(Mode::Asteroids, buttons.randomizeHeld(), pulse));
    arena.step(1.0f / 120);
    assert(arena.mode() == Mode::Asteroids && !arena.gameOver());
  };
  sample(0, false, false);
  sample(10, true, false); sample(20, false, false);
  assert(boosts == 0 && game.boostSeconds() == 0);
  sample(30, true, false); sample(55, true, false);
  assert(boosts == 1 && game.boostSeconds() > 1.9f && game.rockCount() == 1);
  for (uint32_t now = 60; now <= 3060; now += 10) sample(now, true, false);
  assert(boosts == 1 && game.boostSeconds() == 0 && game.stats().shots == 0);
  // Holding Explode cannot renew the boost; the held-button chord still fires.
  sample(3070, true, true); sample(3095, true, true);
  assert(fires == 1 && game.stats().shots > 0);
  const uint32_t firstShots = game.stats().shots;
  for (uint32_t now = 3100; now <= 3500; now += 10) sample(now, true, true);
  assert(!pulse && game.stats().shots > firstShots && boosts == 1 && game.boostSeconds() == 0);
  sample(3510, false, false); sample(3535, false, false);
  sample(3540, true, false); sample(3565, true, false);
  assert(boosts == 2 && game.boostSeconds() > 1.9f);
  game.setInvulnerable(false); game.testClearWorld(); game.testSetShield(0);
  assert(game.testAddRock(game.cameraX(), game.cameraY(), 1));
  arena.step(1.0f / 120);
  assert(arena.gameOver() && triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  arena.stop();
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::Ignored);
  puts("PASS Asteroids Explode boosts once per press without destroying rocks or firing; holds expire, fresh presses rearm, and Randomize still fires");
}

static void secondaryRotationStaysTetrisOnly() {
  Arena arena; arena.start(Mode::Tetris, 701);
  arena.tetris().testSetPiece(0, 0, 2, 0);
  bool pulse = false; uint32_t until = 912;
  const auto before = tetrisFrame(arena);
  assert(triggerSecondaryAction(arena, false, 100, pulse, until) == SecondaryAction::Ignored);
  const auto paused = tetrisFrame(arena);
  assert(!memcmp(&before, &paused, sizeof(before)));
  assert(triggerSecondaryAction(arena, true, 100, pulse, until) == SecondaryAction::Rotate);
  const auto rotated = tetrisFrame(arena);
  assert(rotated.rotation == 1 && rotated.score == before.score && arena.mode() == Mode::Tetris);
  // Physical press edges rotate. Shooter holds/pulses cannot rotate Tetris.
  assert(!shooterFireHeld(Mode::Tetris, true, true));
  assert(!shooterFireHeld(Mode::Fluid, true, true));
  for (int i = 0; i < 60; ++i) {
    arena.setFiring(shooterFireHeld(Mode::Tetris, true, true));
    arena.step(1.0f / 120);
  }
  assert(tetrisFrame(arena).rotation == 1);
  assert(triggerSecondaryAction(arena, true, 200, pulse, until) == SecondaryAction::Rotate);
  assert(tetrisFrame(arena).rotation == 2);
  arena.tetris().testSetPiece(1, 0, 3, 0);
  const auto square = tetrisFrame(arena);
  assert(triggerSecondaryAction(arena, true, 300, pulse, until) == SecondaryAction::Ignored);
  const auto unchangedSquare = tetrisFrame(arena);
  assert(!memcmp(&square, &unchangedSquare, sizeof(square)) && !pulse && until == 912);
  assert(triggerPrimaryAction(arena, true) == PrimaryAction::HardDrop);
  const auto droppedSquare = tetrisFrame(arena);
  int occupied = 0;
  for (const auto &row : droppedSquare.board) for (uint8_t value : row) occupied += value != 0;
  assert(occupied == 4 && droppedSquare.score == square.score + 2u*(square.ghostY-square.y));
  puts("PASS Secondary rotates Tetris once per press, ignores square rotation, and never supplies shooter hold input");
}

int main() {
  shooterActionAndNaturalExit(Mode::Asteroids);
  shooterActionAndNaturalExit(Mode::BulletHell);
  puts("PASS Both shooters retain their mode, fire a bounded pulse, reject paused/dead input and still exit naturally on first hit");
  primaryHardDropAndTopOut();
  debouncedTetrisButtonsAndChord();
  asteroidsBoostPressAndManualFire();
  bombPressAndManualFire(Mode::BulletHell);
  puts("PASS Bullet Hell Explode bombs once per debounced press, never shoots, and ignores paused/dead input; Randomize press/hold alone fires");
  bulletHellBombPreservesDanger();
  secondaryRotationStaysTetrisOnly();
}
