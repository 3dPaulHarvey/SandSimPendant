#define ASTEROIDS_TESTING
#define BULLET_HELL_TESTING
#include "../Gravity_Sand/ArcadeGames.h"
#include <assert.h>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <limits>
#include <new>
#include <stdio.h>
#include <type_traits>

static size_t heapAllocations = 0;
void *operator new(size_t bytes) {
  ++heapAllocations;
  if (void *memory = std::malloc(bytes)) return memory;
  throw std::bad_alloc();
}
void operator delete(void *memory) noexcept { std::free(memory); }
void *operator new[](size_t bytes) { return ::operator new(bytes); }
void operator delete[](void *memory) noexcept { ::operator delete(memory); }

using sand::arcade::Arena;
using sand::arcade::Frame;
using sand::arcade::Mode;
using sand::arcade::randomizeMode;

static void policyChecks() {
  using namespace sand::arcade;
  assert(randomizeMode(Mode::Fluid, 0) == Mode::Asteroids);
  assert(randomizeMode(Mode::Fluid, kAsteroidsThreshold - 1) == Mode::Asteroids);
  assert(randomizeMode(Mode::Fluid, kAsteroidsThreshold) == Mode::BulletHell);
  assert(randomizeMode(Mode::Fluid, kBulletHellThreshold - 1) == Mode::BulletHell);
  assert(randomizeMode(Mode::Fluid, kBulletHellThreshold) == Mode::Fluid);
  assert(randomizeMode(Mode::Fluid, kTetrisLowerInclusive-1) == Mode::Fluid);
  assert(randomizeMode(Mode::Fluid, kTetrisLowerInclusive) == Mode::Tetris);
  assert(randomizeMode(Mode::Fluid, kTetrisUpperExclusive-1) == Mode::Tetris);
  assert(randomizeMode(Mode::Fluid, kTetrisUpperExclusive) == Mode::Fluid);
  assert(randomizeMode(Mode::Fluid, UINT32_MAX) == Mode::Fluid);
  for (Mode active : {Mode::Asteroids, Mode::BulletHell}) {
    for (uint32_t bits : {0u, kAsteroidsThreshold - 1, kAsteroidsThreshold,
                          kBulletHellThreshold - 1, kBulletHellThreshold, UINT32_MAX})
      assert(randomizeMode(active, bits) == Mode::Fluid);
  }
  puts("PASS Exact disjoint randomize ranges and guaranteed exit from either game");

  uint32_t random = 0x174A6F23u;
  uint32_t counts[4] = {};
  for (int i = 0; i < 1000000; ++i) {
    random ^= random << 13;
    random ^= random >> 17;
    random ^= random << 5;
    ++counts[static_cast<unsigned>(randomizeMode(Mode::Fluid, random))];
  }
  assert(counts[0] > 748000 && counts[0] < 752000);
  assert(counts[1] > 99000 && counts[1] < 101000);
  assert(counts[2] > 99000 && counts[2] < 101000);
  assert(counts[3] > 49000 && counts[3] < 51000);
  printf("PASS Million independent rolls: fluid %.3f%%, Asteroids %.3f%%, Bullet Hell %.3f%%, Tetris %.3f%% (Rickroll is coordinated separately)\n",
         counts[0] / 10000.0, counts[1] / 10000.0, counts[2] / 10000.0, counts[3] / 10000.0);
}

static void tiltChecks() {
  using namespace sand::arcade;
  for (float quiet : {-.10f, -.05f, 0.0f, .05f, .10f}) {
    const auto input = bulletHellTiltFromGravity(quiet, quiet);
    assert(input.x == 0 && input.y == 0);
  }
  const auto halfway = bulletHellTiltFromGravity(.375f, -.375f);
  assert(std::fabs(halfway.x - .5f) < .00001f);
  assert(std::fabs(halfway.y + .5f) < .00001f);
  const auto diagonal = bulletHellTiltFromGravity(.65f, -.65f);
  assert(diagonal.x == 1 && diagonal.y == -1);
  const auto downward = bulletHellTiltFromGravity(-2, 2);
  assert(downward.x == -1 && downward.y == 1);
  for (float invalid : {std::numeric_limits<float>::quiet_NaN(),
                        std::numeric_limits<float>::infinity(),
                        -std::numeric_limits<float>::infinity()}) {
    const auto xInvalid = bulletHellTiltFromGravity(invalid, -.65f);
    assert(xInvalid.x == 0 && xInvalid.y == -1);
    const auto yInvalid = bulletHellTiltFromGravity(.65f, invalid);
    assert(yInvalid.x == 1 && yInvalid.y == 0);
  }
  const auto extreme = bulletHellTiltFromGravity(std::numeric_limits<float>::max(),
                                                -std::numeric_limits<float>::max());
  assert(extreme.x == 1 && extreme.y == -1);
  puts("PASS Independent physical tilt axes retain forward movement while steering and clamp safely");

  const auto left = mountedGameTiltFromGravity(-.65f, 0);
  const auto right = mountedGameTiltFromGravity(.65f, 0);
  const auto up = mountedGameTiltFromGravity(0, -.65f);
  const auto down = mountedGameTiltFromGravity(0, .65f);
  assert(left.x == 0 && left.y == -1); // Toward the displayed game top: advance/drop.
  assert(right.x == 0 && right.y == 1);
  assert(up.x == 1 && up.y == 0); // Local right renders toward panel up.
  assert(down.x == -1 && down.y == 0);
  Arena mounted; mounted.start(Mode::BulletHell, 23);
  mounted.setTilt(left.x, left.y); mounted.step(1.0f / 120.0f);
  assert(!mounted.bulletHell().firing() && mounted.bulletHell().shotCount() == 0);
  mounted.setFiring(true); mounted.step(1.0f / 120.0f);
  assert(mounted.bulletHell().firing() && mounted.bulletHell().shotCount() > 0);
  const auto bad = mountedGameTiltFromGravity(std::numeric_limits<float>::quiet_NaN(), -.65f);
  assert(bad.x == 1 && bad.y == 0);
  puts("PASS Mounted CCW controls preserve movement; tilt alone never fires and manual fire works");

  for(float value:{-.9f,-.65f,-.36f,-.07f,0.0f,.07f,.36f,.65f,.9f}) {
    const auto tetris=mountedTetrisTiltFromGravity(-.375f,value);
    assert(std::fabs(tetris.x+value)<.000001f && std::fabs(tetris.y+.375f)<.000001f);
    assert(mountedTetrisTiltFromGravity(value,0).y==value);
  }
  assert(mountedTetrisTiltFromGravity(-.65f,0).y==-.65f);
  assert(mountedTetrisTiltFromGravity(0,-.07f).x==.07f);
  assert(mountedTetrisTiltFromGravity(0,.07f).x==-.07f);
  assert(mountedTetrisTiltFromGravity(0,-2).x==1);
  assert(mountedTetrisTiltFromGravity(0,2).x==-1);
  assert(mountedTetrisTiltFromGravity(-2,0).y==-1);
  assert(mountedTetrisTiltFromGravity(2,0).y==1);
  const auto invalidTetris=mountedTetrisTiltFromGravity(INFINITY,NAN);
  assert(invalidTetris.x==0 && invalidTetris.y==0);
  puts("PASS Tetris receives raw g on both mounted CCW axes; shooter mappings remain independent");
}

static void simulate(Arena &arena, int ticks) {
  for (int i = 0; i < ticks; ++i) {
    arena.setTilt(std::sin(i * .013f), -.7f + std::sin(i * .017f) * .25f);
    arena.setFiring(i % 71 < 23);
    arena.step(1.0f / 120.0f);
  }
}

static void ownershipChecks() {
  static_assert(std::is_trivially_copyable<Frame>::value, "Mailbox must copy snapshots");
  static_assert(!std::is_copy_constructible<Arena>::value, "Live arena must not be copied");
  static_assert(!std::is_move_constructible<Arena>::value, "Live arena must not be moved");
  assert(sizeof(Frame) == sizeof(sand::asteroids::Frame));
  assert(sizeof(Arena) <= sizeof(sand::asteroids::Game) + 8);
  printf("PASS Shared storage: Asteroids=%zuB BulletHell=%zuB Arena=%zuB snapshot=%zuB\n",
         sizeof(sand::asteroids::Game), sizeof(sand::bullethell::Game),
         sizeof(Arena), sizeof(Frame));

  const size_t allocationsBefore = heapAllocations;
  Arena arena;
  assert(!arena.active() && arena.mode() == Mode::Fluid);
  assert(arena.score() == 0 && arena.lives() == 0 && !arena.gameOver());
  arena.setFiring(true);
  arena.setTilt(1, -1);
  arena.step(1);
  arena.stop();

  for (Mode mode : {Mode::Asteroids, Mode::BulletHell}) {
    arena.start(mode, 0x1451a2c3u);
    assert(arena.active() && arena.mode() == mode && arena.lives() == 1);
    simulate(arena, 600);
    Frame expected;
    arena.fillFrame(expected, true);
    const uint32_t expectedScore = arena.score();
    const uint8_t expectedLives = arena.lives();
    if (mode == Mode::Asteroids) {
      assert(expected.asteroids.sensorPaused);
      assert(expected.asteroids.thrust == 0);
      // Snapshot value ownership: continuing simulation cannot change this.
      assert(arena.asteroids().score() == expectedScore);
    } else {
      assert(expected.bulletHell.sensorPaused);
      assert(arena.bulletHell().score() == expectedScore);
    }
    unsigned char copiedSnapshot[sizeof(Frame)];
    std::memcpy(copiedSnapshot, &expected, sizeof(Frame));
    simulate(arena, 40);
    assert(std::memcmp(copiedSnapshot, &expected, sizeof(Frame)) == 0);

    // Reuse the same bytes for the other game before replaying the first.
    arena.start(mode == Mode::Asteroids ? Mode::BulletHell : Mode::Asteroids, 77);
    simulate(arena, 240);
    arena.start(mode, 0x1451a2c3u);
    simulate(arena, 600);
    Frame replay;
    arena.fillFrame(replay, true);
    assert(arena.score() == expectedScore && arena.lives() == expectedLives);
    assert(std::memcmp(&replay, &expected, sizeof(Frame)) == 0);

    // A raw mailbox copy must preserve the active payload without references.
    Frame mailbox;
    std::memcpy(&mailbox, &replay, sizeof(Frame));
    assert(std::memcmp(&mailbox, &replay, sizeof(Frame)) == 0);
    arena.stop();
    assert(!arena.active() && arena.mode() == Mode::Fluid);
    assert(arena.score() == 0 && arena.lives() == 0 && !arena.gameOver());
  }
  puts("PASS Both games replay identically after switching and snapshots own their values");

  for (int i = 0; i < 1000; ++i) {
    arena.start(i % 2 ? Mode::Asteroids : Mode::BulletHell, 121u + i);
    arena.setFiring(true);
    arena.setTilt(.5f, -.75f);
    arena.step(1.0f / 120.0f);
    Frame frame;
    arena.fillFrame(frame);
    assert(arena.lives() == 1);
  }
  arena.start(Mode::Fluid, 88);
  assert(!arena.active());
  arena.start(static_cast<Mode>(255), 88);
  assert(!arena.active() && arena.mode() == Mode::Fluid);
  assert(heapAllocations == allocationsBefore);
  puts("PASS One thousand game switches, steps and snapshots perform no heap allocations");
}

static void lifeConfigurationChecks() {
  sand::asteroids::Game asteroids;
  sand::bullethell::Game bulletHell;
  for (uint8_t requested : {0, 1, 2, 3, 4, 255}) {
    const uint8_t expected = requested < 1 ? 1 : (requested > 3 ? 3 : requested);
    asteroids.start(17, requested);
    bulletHell.start(17, requested);
    assert(asteroids.lives() == expected && bulletHell.lives() == expected);
    assert(!asteroids.gameOver() && !bulletHell.gameOver());
  }
  asteroids.start(17);
  bulletHell.start(17);
  assert(asteroids.lives() == 3 && bulletHell.lives() == 3);
  puts("PASS Standalone engines retain three-life defaults and clamp explicit lives to 1..3");
}

static void firstHitChecks() {
  const size_t allocationsBefore = heapAllocations;
  for (Mode mode : {Mode::Asteroids, Mode::BulletHell}) {
    Arena arena;
    arena.start(mode, 0x1783a411u);
    assert(arena.lives() == sand::arcade::kLivesPerRun && arena.lives() == 1);
    Frame snapshot;
    arena.fillFrame(snapshot);
    const float shield = mode == Mode::Asteroids ? snapshot.asteroids.shieldSeconds
                                                : snapshot.bulletHell.shieldSeconds;
    assert(std::fabs(shield - 2.4f) < .00001f);
    if (mode == Mode::Asteroids) {
      auto &game = arena.asteroids();
      game.testClearWorld();
      assert(game.testAddRock(game.cameraX(), game.cameraY(), 1, true, 0, 0));
    } else {
      auto &game = arena.bulletHell();
      game.testClearWorld();
      assert(game.testAddBullet(game.shipX(), game.shipY(), 0, 0));
    }
    // An overlapping hazard cannot end the run during its launch protection.
    arena.step(1.0f / 120.0f);
    assert(arena.lives() == 1 && !arena.gameOver());
    if (mode == Mode::Asteroids) arena.asteroids().testSetShield(0);
    else arena.bulletHell().testSetShield(0);
    arena.step(1.0f / 120.0f);
    assert(arena.lives() == 0 && arena.gameOver());
    assert(arena.mode() == mode); // The loop must randomize while still active.
    const uint32_t finalScore = arena.score();
    // Remaining overlapping hazards cannot create another life-loss event.
    for (int tick = 0; tick < 360; ++tick) arena.step(1.0f / 120.0f);
    assert(arena.gameOver() && arena.lives() == 0 && arena.score() == finalScore);
    const uint32_t collisions = mode == Mode::Asteroids ? arena.asteroids().stats().collisions
                                                      : arena.bulletHell().stats().collisions;
    assert(collisions == 1);
    arena.fillFrame(snapshot);
    if (mode == Mode::Asteroids)
      assert(snapshot.asteroids.gameOver && snapshot.asteroids.lives == 0);
    else assert(snapshot.bulletHell.gameOver && snapshot.bulletHell.lives == 0);
    // Model the firmware's immediate same-button-path handoff. Even a roll in
    // either game's entry range must select fluid while this run is active.
    for (uint32_t roll : {0u, sand::arcade::kAsteroidsThreshold,
                          sand::arcade::kBulletHellThreshold, UINT32_MAX})
      assert(randomizeMode(arena.mode(), roll) == Mode::Fluid);
    const Mode next = randomizeMode(arena.mode(), 0);
    arena.start(next, 999);
    assert(arena.mode() == Mode::Fluid && !arena.active() && !arena.gameOver());
  }
  assert(heapAllocations == allocationsBefore);
  puts("PASS Both one-life arena games preserve launch shield, end on the first real hit and select fluid");
}

static void manualFireAndBombChecks() {
  const size_t before = heapAllocations;
  Arena arena;
  assert(!arena.bomb());
  for (Mode mode : {Mode::Asteroids, Mode::BulletHell}) {
    arena.start(mode, 123);
    if (mode == Mode::Asteroids) arena.asteroids().setInvulnerable(true);
    else arena.bulletHell().setInvulnerable(true);
    for (int phase = 0; phase < 3; ++phase) {
      arena.setTilt(phase == 0 ? 0 : 1, phase == 0 ? 0 : -1);
      for (int tick = 0; tick < 120; ++tick) arena.step(1.0f / 120);
    }
    const auto shots = [&]() { return mode == Mode::Asteroids ? arena.asteroids().stats().shots : arena.bulletHell().stats().shots; };
    assert(shots() == 0);
    arena.setFiring(true);
    for (int tick = 0; tick < 60; ++tick) arena.step(1.0f / 120);
    const uint32_t manualShots = shots();
    assert(manualShots > 0);
    arena.setFiring(false);
    for (int tick = 0; tick < 60; ++tick) arena.step(1.0f / 120);
    assert(shots() == manualShots);
    sand::bullethell::Game::Bullet hostile[2] = {}, playerShot = {};
    if (mode == Mode::BulletHell) {
      auto &game = arena.bulletHell();
      game.testClearWorld();
      assert(game.testAddEnemy(65, 0, 2));
      assert(game.testAddEnemy(200, 0, 1)); // Outside the bomb's visible area.
      assert(game.testAddBullet(-40, 20, 11, 17, 5));
      assert(game.testAddBullet(160, -30, -19, 23, 6));
      assert(game.testAddShot(-50, -20, 0, -230, 1.2f));
      hostile[0] = game.enemyBullet(0); hostile[1] = game.enemyBullet(1);
      playerShot = game.shot(0);
    }
    assert(arena.bomb() && arena.mode() == mode && arena.lives() == 1 && !arena.gameOver());
    assert(shots() == manualShots);
    Frame frame; arena.fillFrame(frame);
    if (mode == Mode::Asteroids) assert(frame.asteroids.rockCount == 0 && frame.asteroids.particleCount > 0);
    else {
      const auto &game = arena.bulletHell();
      assert(frame.bulletHell.enemyCount == 0 && frame.bulletHell.particleCount > 0);
      assert(game.enemyCount() == 1 && game.enemy(0).x == 200);
      assert(game.enemyBulletCount() == 2 && frame.bulletHell.enemyBulletCount == 1);
      assert(game.shotCount() == 1 && frame.bulletHell.shotCount == 1);
      const auto unchanged = [](const sand::bullethell::Game::Bullet &a,
                                const sand::bullethell::Game::Bullet &b) {
        return a.x == b.x && a.y == b.y && a.vx == b.vx && a.vy == b.vy && a.life == b.life;
      };
      assert(unchanged(game.enemyBullet(0), hostile[0]) && unchanged(game.enemyBullet(1), hostile[1]));
      assert(unchanged(game.shot(0), playerShot));
    }
  }
  arena.start(Mode::Tetris, 42);
  const uint32_t score = arena.score();
  assert(!arena.bomb() && arena.mode() == Mode::Tetris && arena.score() == score);
  arena.stop();
  assert(!arena.bomb() && heapAllocations == before);
  puts("PASS Both arena shooters require manual fire; Bullet Hell bombs preserve hostile/player shots and offscreen enemies; bombs retain the run without allocating");
}

static void expandedWorldOwnershipChecks() {
  const size_t before = heapAllocations;
  Arena arena;
  for (int repeat = 0; repeat < 64; ++repeat) {
    arena.start(Mode::Asteroids, 300 + repeat);
    auto &asteroids = arena.asteroids();
    asteroids.testClearWorld();
    auto *station = asteroids.testAddStructure(0, -80, sand::asteroids::Station);
    assert(station);
    station->broken = 1; // An opened gate must survive the snapshot handoff.
    Frame copied;
    arena.fillFrame(copied);
    assert(copied.asteroids.structureCount == 1 && copied.asteroids.structures[0].broken == 1);
    station->broken = 3;
    assert(arena.bomb() && asteroids.structureCount() == 1 && station->broken == 3);
    assert(copied.asteroids.structures[0].broken == 1);

    // The entire shared state is replaced by a five-stage boss run, and its
    // copied targets remain valid after subsequent simulation and mode reuse.
    arena.start(Mode::BulletHell, 901 + repeat);
    auto &shooter = arena.bulletHell();
    shooter.testClearWorld();
    shooter.setInvulnerable(true);
    shooter.testStartBoss(5);
    shooter.testSetBossStage(5);
    for (int i = 0; i < 240; ++i) arena.step(1.0f / 120);
    assert(shooter.bossActive() && shooter.enemyBulletCount() > 0);
    arena.fillFrame(copied);
    assert(copied.bulletHell.boss.stage == 5 && copied.bulletHell.boss.stages == 5);
    const auto savedBoss = copied.bulletHell.boss;
    const uint8_t bullets = shooter.enemyBulletCount();
    assert(arena.bomb() && shooter.enemyBulletCount() == bullets);
    for (int target = 0; target < 3; ++target)
      assert(shooter.boss().hp[target] == savedBoss.hp[target]);
    arena.start(Mode::Tetris, 42);
    for (int i = 0; i < 120; ++i) arena.step(1.0f / 120);
    assert(copied.bulletHell.boss.stage == 5 && copied.bulletHell.boss.hp[2] == savedBoss.hp[2]);
    assert(arena.active() && arena.mode() == Mode::Tetris);
  }
  arena.stop();
  assert(heapAllocations == before);
  puts("PASS Derelict gate state and five-stage boss targets own their snapshots through repeated shared-arena reuse; no runtime allocation");
}

int main() {
  policyChecks();
  tiltChecks();
  ownershipChecks();
  lifeConfigurationChecks();
  firstHitChecks();
  manualFireAndBombChecks();
  expandedWorldOwnershipChecks();
  {
    const size_t before = heapAllocations;
    Arena arena; arena.start(Mode::Tetris, 77);
    assert(arena.active() && arena.lives() == 1);
    for (int i=0;i<1000;++i) {
      simulate(arena, 20); Frame f; arena.fillFrame(f,true);
      assert(f.tetris.sensorPaused && f.tetris.level >= 1);
      for (uint32_t roll : {0u,sand::arcade::kTetrisLowerInclusive,UINT32_MAX})
        assert(randomizeMode(Mode::Tetris,roll)==Mode::Fluid);
      arena.start(i%2 ? Mode::Tetris : Mode::Asteroids, 77+i);
      if (arena.mode()!=Mode::Tetris) arena.start(Mode::Tetris,77+i);
    }
    assert(heapAllocations==before);
    puts("PASS Tetris shares storage, snapshots, no-reroll exit and heap-free lifecycle");
  }
  puts("DONE 11 arcade policy, input and shared-memory checks passed.");
}
