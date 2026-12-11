#define ASTEROIDS_TESTING
#include "../Gravity_Sand/AsteroidsGame.h"
#include <assert.h>
#include <cmath>
#include <limits>
#include <set>
#include <stdio.h>

using sand::asteroids::Game;
using sand::asteroids::Frame;
using sand::asteroids::Rock;

static int checks = 0;
static const float kStep = 1.0f / 120.0f;
static void passed(const char *name) { ++checks; printf("PASS %s\n", name); }
static bool near(double a, double b, double epsilon = 0.001) { return std::fabs(a - b) <= epsilon; }
static float angleDifference(float a, float b) { return std::fabs(std::atan2(std::sin(a-b), std::cos(a-b))); }
static void advance(Game &game, float seconds) {
  const int steps = static_cast<int>(std::round(seconds * 120));
  for (int i = 0; i < steps; ++i) game.step(kStep);
}
static void flight(Game &game, uint32_t seed = 4103) {
  game.start(seed);
  game.setInvulnerable(true);
  game.setAutoFire(false);
}
static const Rock *findRock(const Game &game, uint32_t id) {
  for (int i = 0; i < game.rockCount(); ++i) if (game.rock(i).id == id) return &game.rock(i);
  return nullptr;
}
static void healthy(const Game &game) {
  assert(game.rockCount() >= 0 && game.rockCount() <= sand::asteroids::kMaxRocks);
  assert(game.bulletCount() >= 0 && game.bulletCount() <= sand::asteroids::kMaxBullets);
  assert(game.particleCount() >= 0 && game.particleCount() <= sand::asteroids::kMaxParticles);
  assert(game.structureCount() <= sand::asteroids::kMaxStructures);
  assert(game.lives() <= 3);
  assert(std::isfinite(game.speed()) && game.speed() >= 0 && game.speed() <= sand::asteroids::kMaxSpeed + .01f);
  assert(std::isfinite(game.time()) && std::isfinite(game.distance()));
  assert(std::isfinite(game.heading()) && std::isfinite(game.cameraX()) && std::isfinite(game.cameraY()));
  assert(std::isfinite(game.originX()) && std::isfinite(game.originY()));
  assert(std::isfinite(game.velocityX()) && std::isfinite(game.velocityY()));
  std::set<uint32_t> ids;
  for (int i = 0; i < game.rockCount(); ++i) {
    const auto &r = game.rock(i);
    assert(ids.insert(r.id).second);
    assert(std::isfinite(r.x) && std::isfinite(r.y) && std::isfinite(r.vx) && std::isfinite(r.vy));
    assert(std::isfinite(r.angle) && std::isfinite(r.spin) && r.radius > 0);
    assert(r.tier >= 1 && r.tier <= 3);
    const int count = r.tier == 1 ? 7 : 10;
    for (int vertex = 0; vertex < count; ++vertex) assert(r.vertices[vertex] > 0);
  }
  for (int i = 0; i < game.bulletCount(); ++i) {
    const auto &b = game.bullet(i);
    assert(std::isfinite(b.x) && std::isfinite(b.y) && std::isfinite(b.vx) && std::isfinite(b.vy));
    assert(b.life > 0 && std::isfinite(b.life));
  }
  for (int i = 0; i < game.particleCount(); ++i) {
    const auto &p = game.particle(i);
    assert(std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.vx) && std::isfinite(p.vy));
    assert(p.life > 0 && p.maxLife > 0 && std::isfinite(p.life));
  }
  Frame frame = {};
  game.fillFrame(frame);
  assert(frame.rockCount <= game.rockCount());
  assert(frame.bulletCount <= game.bulletCount());
  assert(frame.particleCount <= game.particleCount());
  assert(frame.structureCount <= game.structureCount());
  assert(frame.lives == game.lives() && frame.score == game.score());
  assert(frame.gameOver == game.gameOver());
  assert(std::isfinite(frame.heading) && std::isfinite(frame.thrust) && std::isfinite(frame.time));
  for (int i = 0; i < frame.rockCount; ++i) {
    assert(std::isfinite(frame.rocks[i].x) && std::isfinite(frame.rocks[i].y) && std::isfinite(frame.rocks[i].angle));
  }
}

static void startAndControls() {
  Game game;
  game.start(4103);
  assert(!game.gameOver() && game.lives() == 3 && game.score() == 0);
  assert(game.rockCount() > 0 && game.bulletCount() == 0 && game.particleCount() == 0);
  assert(game.cameraX() == 0 && game.cameraY() == 0 && game.distance() == 0);
  game.setInvulnerable(true);
  game.setAutoFire(false);
  game.setTilt(1, 0);
  advance(game, 1.5f);
  assert(game.cameraX() > 20);
  assert(angleDifference(game.heading(), 0) < .03f);
  const float settledY = game.cameraY();
  advance(game, .5f);
  assert(near(game.cameraY(), settledY, .02));
  game.setTilt(0, -1);
  advance(game, 1.5f);
  assert(game.cameraY() < -20);
  assert(angleDifference(game.heading(), -1.57079632679f) < .03f);
  healthy(game);
  passed("Launch gives three lives; tilt rotates the centered view and navigates the world");
}

static void tiltStrengthAndNeutral() {
  Game gentle, full;
  flight(gentle); flight(full);
  gentle.setTilt(.4f, 0); full.setTilt(1, 0);
  advance(gentle, 2); advance(full, 2);
  assert(full.speed() > gentle.speed() * 1.6f);
  const float heading = full.heading();
  full.setTilt(.05f, -.03f);
  advance(full, 2);
  assert(full.speed() < .1f && full.tiltStrength() == 0);
  assert(angleDifference(full.heading(), heading) < .00001f);
  full.setTilt(1, 0); advance(full, 1);
  full.setTilt(0, 0); advance(full, 2);
  assert(full.speed() < .1f);
  full.setTilt(std::numeric_limits<float>::quiet_NaN(), std::numeric_limits<float>::infinity());
  full.step(std::numeric_limits<float>::quiet_NaN());
  full.step(std::numeric_limits<float>::infinity());
  full.step(-1);
  healthy(full);
  passed("Tilt strength changes speed; deadzone, neutral and invalid inputs stop safely");
}

static void relaxedFlightAndResponsiveBraking() {
  Game game;
  flight(game);
  game.setTilt(0, -1); // Start aligned, measuring thrust rather than turning.
  advance(game, .25f);
  assert(game.speed() > 45 && game.speed() <= 48.01f);
  advance(game, .75f);
  assert(near(game.speed(), 48.0f, .01f));
  assert(game.distance() > 44 && game.distance() < 48);
  const double distance = game.distance();
  const float heading = game.heading();
  game.setTilt(0, 0); advance(game, .25f);
  assert(game.speed() < .6f);
  assert(game.distance() - distance < 2.5);
  assert(game.heading() == heading && game.stats().shots == 0);
  advance(game, .25f); assert(game.speed() == 0);
  // Normalized .4 is .26g: just beyond the broad rest zone, still gentle.
  game.setTilt(0, -.4f); advance(game, 1);
  assert(game.speed() > 5.6f && game.speed() < 5.9f);
  healthy(game);
  passed("Full tilt caps at 48px/s; broad-center gentle travel and sub-2.5px braking retain manual control");
}

static void broadCenterAndHysteresis() {
  Game game;
  flight(game);
  const float fullScale = sand::asteroids::kTiltFullScaleG;
  const float heading = game.heading();
  // Radial neutral motion includes diagonals, not only each individual axis.
  for (int i = 0; i < 240; ++i) {
    const float angle = i * .17f;
    game.setTilt(.219f * std::cos(angle) / fullScale,
                 .219f * std::sin(angle) / fullScale);
    game.step(kStep);
  }
  assert(game.distance() == 0 && game.speed() == 0 && game.tiltStrength() == 0);
  assert(game.heading() == heading && game.stats().shots == 0);
  game.setTilt(0, -sand::asteroids::kTiltEngage);
  advance(game, .5f);
  assert(game.speed() > 2 && game.speed() < 3); // A gentle onset, no large jump.
  for (int i = 0; i < 120; ++i) {
    game.setTilt(0, -(i % 2 ? .19f : .219f) / fullScale);
    game.step(kStep);
    assert(game.tiltStrength() > 0); // Remain engaged below the entry threshold.
  }
  game.setTilt(0, -sand::asteroids::kTiltRelease);
  advance(game, .5f);
  assert(game.tiltStrength() == 0 && game.speed() == 0);
  const double stoppedDistance = game.distance();
  game.setTilt(.21f / fullScale, 0); advance(game, 1);
  assert(game.distance() == stoppedDistance && game.heading() == heading);

  // Restart and corrupt samples forget the prior engagement state.
  game.setTilt(0, -1); advance(game, .2f);
  game.start(4103);
  game.setTilt(0, -.21f / fullScale); advance(game, .5f);
  assert(game.distance() == 0 && game.tiltStrength() == 0);
  game.setTilt(0, -1); advance(game, .2f);
  game.setTilt(std::numeric_limits<float>::quiet_NaN(), 1);
  advance(game, .5f);
  assert(game.speed() == 0 && game.tiltStrength() == 0);
  game.setTilt(0, -.21f / fullScale); advance(game, .5f);
  assert(game.speed() == 0 && game.tiltStrength() == 0);
  healthy(game);
  passed("Radial .22g entry/.18g release holds center and heading quiet; restart and invalid input reset hysteresis");
}

static void predictableRampAndPartitioning() {
  Game game;
  flight(game);
  float priorSpeed = 0;
  const float rawTilts[] = {.23f, .30f, .40f, .50f, .65f, 1.0f};
  for (float raw : rawTilts) {
    game.setTilt(0, -raw / sand::asteroids::kTiltFullScaleG);
    advance(game, 1);
    assert(game.speed() >= priorSpeed && game.speed() <= 48.01f);
    priorSpeed = game.speed();
  }
  assert(near(game.speed(), 48, .01));

  Game fine, coarse;
  flight(fine, 92); flight(coarse, 92);
  const float commands[] = {0, .21f, .23f, .20f, .18f, .21f, .65f, 0};
  for (float raw : commands) {
    fine.setTilt(0, -raw / sand::asteroids::kTiltFullScaleG);
    coarse.setTilt(0, -raw / sand::asteroids::kTiltFullScaleG);
    for (int i = 0; i < 60; ++i) fine.step(kStep);
    for (int i = 0; i < 10; ++i) coarse.step(.05f);
  }
  assert(fine.stats().steps == coarse.stats().steps);
  assert(fine.cameraX() == coarse.cameraX() && fine.cameraY() == coarse.cameraY());
  assert(fine.speed() == coarse.speed() && fine.distance() == coarse.distance());
  assert(fine.rockCount() == coarse.rockCount() && fine.stats().shots == 0);
  healthy(fine); healthy(coarse);
  passed("Travel ramp increases predictably up to 48px/s and identical input timing is independent of frame partitioning");
}

static void persistentWorldAndSnapshot() {
  Game game;
  flight(game); game.testClearWorld();
  Rock *rock = game.testAddRock(70, 70, 2, true, 0, 0);
  assert(rock); const uint32_t id = rock->id;
  game.setTilt(1, 0); advance(game, .4f);
  const Rock *retained = findRock(game, id);
  assert(retained && retained->x == 70 && retained->y == 70);
  assert(retained->x - game.cameraX() < 70);
  Frame frame = {};
  game.fillFrame(frame);
  bool found = false;
  for (int i = 0; i < frame.rockCount; ++i) {
    if (near(frame.rocks[i].x, retained->x-game.cameraX()) &&
        near(frame.rocks[i].y, retained->y-game.cameraY())) found = true;
  }
  assert(found);
  game.fillFrame(frame, true); assert(frame.sensorPaused);
  game.fillFrame(frame, false); assert(!frame.sensorPaused);
  healthy(game);
  passed("Existing rocks keep world identity while immutable snapshots scroll around center");
}

static void retirementAndForwardSpawning() {
  Game game;
  flight(game); game.testClearWorld();
  Rock *rock = game.testAddRock(-sand::asteroids::kViewRadius - 2, 0, 2, true, 0, 0);
  assert(rock); const uint32_t id = rock->id; const float x = rock->x;
  advance(game, .1f);
  assert(findRock(game, id));
  game.setTilt(1, 0);
  bool retired = false;
  std::set<uint32_t> known; known.insert(id);
  int arrivals = 0;
  for (int i = 0; i < 1200; ++i) {
    game.step(kStep);
    const Rock *retained = findRock(game, id);
    if (!retained) retired = true;
    if (retired) assert(!retained);
    else assert(retained->x == x);
    for (int j = 0; j < game.rockCount(); ++j) {
      const Rock &r = game.rock(j);
      if (!known.insert(r.id).second) continue;
      ++arrivals;
      const float dx = r.x-game.cameraX(), dy = r.y-game.cameraY();
      assert(std::hypot(dx,dy) > sand::asteroids::kViewRadius+r.radius);
      assert(dx * game.velocityX() + dy * game.velocityY() > 0);
    }
  }
  assert(retired && arrivals > 5);
  healthy(game);
  passed("Edge-straddling rocks persist then retire; replacements spawn offscreen ahead without wrapping");
}

static void firingAndSplitting() {
  Game game;
  flight(game); game.testClearWorld();
  game.setFiring(true); advance(game, .06f);
  assert(game.bulletCount() > 0);
  game.setFiring(false); advance(game, 3);
  assert(game.bulletCount() == 0);
  game.setAutoFire(true); advance(game, 1);
  assert(game.bulletCount() == 0);
  game.setTilt(1, 0); advance(game, .3f);
  assert(game.bulletCount() > 0);
  passed("Manual fire works at rest; auto-fire requires meaningful tilt");
  const uint32_t points[] = {0,100,50,20};
  for (uint8_t tier = 1; tier <= 3; ++tier) {
    flight(game, 920+tier); game.testClearWorld();
    Rock *parent = game.testAddRock(0, -70, tier, true, 0, 0);
    assert(parent); const uint32_t parentId = parent->id;
    assert(game.testAddBullet(-30, -70, 9000, 0, 1));
    game.step(kStep);
    assert(game.score() == points[tier]);
    assert(!findRock(game, parentId) && game.bulletCount() == 0);
    assert(game.rockCount() == (tier > 1 ? 2 : 0));
    for (int j = 0; j < game.rockCount(); ++j) assert(game.rock(j).tier == tier-1);
    healthy(game);
  }
  passed("Swept shots hit between endpoints, award scores, and split each rock tier correctly");
}

static void collide(Game &game) {
  game.testClearWorld();
  assert(game.testAddRock(game.cameraX(), game.cameraY(), 1, true, 0, 0));
  game.testSetShield(0);
  game.step(kStep);
}
static void livesAndFinalScore() {
  Game game;
  game.start(3021); game.setAutoFire(false);
  collide(game);
  assert(game.lives() == 2 && !game.gameOver());
  advance(game, .1f); assert(game.lives() == 2);
  Frame frame = {}; game.fillFrame(frame); assert(frame.shieldSeconds > 0);
  collide(game); assert(game.lives() == 1 && !game.gameOver());
  collide(game); assert(game.lives() == 0 && game.gameOver());
  const float cameraX = game.cameraX(), cameraY = game.cameraY(), heading = game.heading();
  game.setTilt(1,0); game.setFiring(true); advance(game, 1);
  assert(game.cameraX() == cameraX && game.cameraY() == cameraY && game.heading() == heading);
  assert(game.bulletCount() == 0);
  game.start(3021);
  assert(!game.gameOver() && game.lives() == 3 && game.score() == 0 && game.distance() == 0);
  assert(game.cameraX() == 0 && game.cameraY() == 0);
  healthy(game);
  passed("Collisions cost one life with temporary protection; game over stops control and restart resets");

  game.testClearWorld(); game.setAutoFire(false); game.testSetLives(1);
  game.testSetShield(0); game.testSetScore(350);
  assert(game.testAddRock(0,0,1,true,0,0));
  assert(game.testAddRock(70,-70,1,true,0,0));
  assert(game.testAddBullet(0,-70,70,0,3));
  game.step(kStep);
  assert(game.gameOver());
  advance(game, 1.2f);
  assert(game.score() == 350 && game.bulletCount() == 0);
  passed("Game-over score freezes even when a shot was already in flight");
}

static void rebasePreservesGeometry() {
  Game game;
  flight(game); game.testClearWorld(); game.testSetCamera(2000,-3000);
  Rock *r = game.testAddRock(2070,-2930,3,true,1,-2);
  assert(r); const uint32_t id = r->id;
  assert(game.testAddBullet(2030,-3010,80,-20,1));
  Frame before = {}, after = {};
  game.fillFrame(before);
  const double rockWorldX = game.originX() + r->x;
  const double rockWorldY = game.originY() + r->y;
  const double cameraWorldX = game.originX() + game.cameraX();
  const double cameraWorldY = game.originY() + game.cameraY();
  game.testRebase();
  r = const_cast<Rock *>(findRock(game,id)); assert(r);
  game.fillFrame(after);
  assert(before.rockCount == after.rockCount && before.bulletCount == after.bulletCount);
  assert(near(before.rocks[0].x,after.rocks[0].x) && near(before.rocks[0].y,after.rocks[0].y));
  assert(near(before.bullets[0].x,after.bullets[0].x) && near(before.bullets[0].y,after.bullets[0].y));
  assert(near(game.originX()+r->x,rockWorldX) && near(game.originY()+r->y,rockWorldY));
  assert(near(game.originX()+game.cameraX(),cameraWorldX) && near(game.originY()+game.cameraY(),cameraWorldY));
  assert(game.stats().rebases > 0);
  healthy(game);
  passed("World rebasing preserves visible geometry, identity and absolute navigation coordinates");
}

static void deterministicReplayAndBoundedRun() {
  Game a,b;
  flight(a,812); flight(b,812); a.setAutoFire(true); b.setAutoFire(true);
  for (int i = 0; i < 1800; ++i) {
    const float x = std::sin(i/240.0f), y = -std::cos(i/240.0f);
    a.setTilt(x,y); b.setTilt(x,y); a.step(kStep); b.step(kStep);
  }
  assert(a.cameraX() == b.cameraX() && a.cameraY() == b.cameraY());
  assert(a.score() == b.score() && a.rockCount() == b.rockCount());
  for (int i = 0; i < a.rockCount(); ++i) {
    const auto &ra=a.rock(i), &rb=b.rock(i);
    assert(ra.id==rb.id && ra.x==rb.x && ra.y==rb.y && ra.vx==rb.vx && ra.vy==rb.vy);
  }
  passed("The same seed and controls reproduce the same native flight");

  // Retain the original long open-space precision test. Real walls correctly
  // stop unsteered travel, so this fixture disables only structure generation.
  flight(a,20261127); a.testClearWorld(); a.testSetStructureSpawning(false); a.setAutoFire(true);
  int maxRocks=0,maxBullets=0,maxParticles=0;
  for (int tick=0;tick<600*120;++tick) {
    const float phase=tick<240*120?0.0f:static_cast<float>(tick-240*120)/(120*17);
    a.setTilt(std::cos(phase),std::sin(phase)); a.step(kStep);
    if(a.rockCount()>maxRocks)maxRocks=a.rockCount();
    if(a.bulletCount()>maxBullets)maxBullets=a.bulletCount();
    if(a.particleCount()>maxParticles)maxParticles=a.particleCount();
    if(tick%120==0) {
      healthy(a);
      assert(std::fabs(a.cameraX())<1100 && std::fabs(a.cameraY())<1100);
    }
  }
  healthy(a);
  assert(a.distance()>10000 && a.stats().rebases>5);
  assert(a.stats().spawned>100 && a.stats().culled>100 && a.stats().shots>100);
  printf("  600 seconds: max rocks=%d bullets=%d debris=%d; spawned=%lu culled=%lu hits=%lu rebases=%lu\n",
    maxRocks,maxBullets,maxParticles,(unsigned long)a.stats().spawned,(unsigned long)a.stats().culled,
    (unsigned long)a.stats().hits,(unsigned long)a.stats().rebases);
  passed("Ten simulated minutes remain finite and bounded through repeated world rebasing");
}

static void temporarySpeedBoost() {
  using namespace sand::asteroids;
  Game game;
  assert(!game.boost());
  flight(game);
  game.testClearWorld(); game.testSetStructureSpawning(false);
  assert(game.testAddRock(70, 0, 1));
  const uint32_t rockId = game.rock(0).id;
  const float heading = game.heading();
  assert(game.boost() && game.boostSeconds() == kBoostDuration);
  assert(game.rockCount() == 1 && game.rock(0).id == rockId && game.score() == 0);
  Frame frame;
  game.fillFrame(frame); assert(frame.thrust == 1);
  game.fillFrame(frame, true); assert(frame.thrust == 0);
  game.step(0); game.step(NAN); game.step(-1);
  assert(game.boostSeconds() == kBoostDuration);
  advance(game, .5f);
  assert(game.speed() > 95 && game.speed() <= kBoostSpeed);
  assert(game.cameraY() < -35 && near(game.heading(), heading));
  assert(near(game.boostSeconds(), 1.5f) && game.stats().shots == 0);
  advance(game, 1.5f);
  assert(game.boostSeconds() == 0 && game.speed() > 95);
  advance(game, .5f);
  assert(game.speed() == 0);
  game.setTilt(1, 0); advance(game, .5f);
  assert(game.speed() > 47 && game.speed() <= kMaxSpeed);
  assert(game.boost()); advance(game, 1);
  for (int i = 0; i < 5; ++i) assert(game.boost());
  assert(game.boostSeconds() == kBoostDuration);
  advance(game, 1.5f);
  assert(near(game.boostSeconds(), .5f) && game.speed() > 95 && game.speed() <= kBoostSpeed);
  advance(game, 1.5f);
  assert(game.boostSeconds() == 0 && near(game.speed(), kMaxSpeed));
  assert(game.boost()); game.start(99);
  assert(game.boostSeconds() == 0 && game.speed() == 0);
  game.testClearWorld(); game.testSetShield(0); game.testSetLives(1);
  game.setInvulnerable(false);
  assert(game.testAddRock(0, 0, 1) && game.boost());
  game.step(kStep);
  assert(game.gameOver() && game.boostSeconds() == 0 && !game.boost());
  passed("Two-second boost reaches double speed at neutral, preserves the world, refreshes without stacking, expires and resets safely");
}

static void screenBomb() {
  Game game;
  assert(!game.bomb());
  flight(game);
  game.testClearWorld();
  game.testSetCamera(1000, -300);
  assert(game.testAddRock(950, -330, 3));
  assert(game.testAddRock(1040, -340, 2));
  const float edge = 1000 + sand::asteroids::kViewRadius + 7 + 5;
  assert(game.testAddRock(edge, -300, 1)); // The visible rim intersects this rock.
  const auto *distant = game.testAddRock(edge + 1, -300, 1, false);
  assert(distant);
  const uint32_t distantId = distant->id;
  assert(game.testAddBullet(1000, -350, 0, -100));
  const auto stats = game.stats();
  Frame before = {}; game.fillFrame(before);
  assert(before.rockCount == 3);
  assert(game.bomb());
  Frame after = {}; game.fillFrame(after);
  assert(after.rockCount == 0 && after.particleCount > 0);
  assert(game.rockCount() == 1 && findRock(game, distantId));
  assert(game.stats().spawned == stats.spawned); // No fragments replace targets.
  assert(game.stats().hits == stats.hits + 3 && game.score() == 170);
  assert(game.stats().shots == stats.shots && game.bulletCount() == 1);
  assert(after.lives == before.lives && after.time == before.time);
  assert(after.shieldSeconds == before.shieldSeconds && !game.gameOver());
  assert(game.cameraX() == 1000 && game.cameraY() == -300);
  assert(game.bomb() && game.score() == 170 && game.rockCount() == 1);
  healthy(game);

  game.testSetScore(UINT32_MAX - 5);
  assert(game.testAddRock(1030, -300, 3));
  assert(game.bomb() && game.score() == UINT32_MAX);
  for (int blast = 0; blast < 30; ++blast) {
    game.testClearWorld();
    for (int i = 0; i < sand::asteroids::kMaxRocks; ++i)
      assert(game.testAddRock(1000 + i % 10, -300 + i / 10, 3));
    assert(game.bomb() && game.rockCount() == 0);
    assert(game.particleCount() == sand::asteroids::kMaxParticles);
    healthy(game);
  }
  game.testClearWorld();
  game.setInvulnerable(false); game.testSetShield(0); game.testSetLives(1);
  assert(game.testAddRock(game.cameraX(), game.cameraY(), 1));
  game.step(kStep);
  assert(game.gameOver());
  const auto finalScore = game.score();
  assert(!game.bomb() && game.score() == finalScore && game.lives() == 0);
  passed("Bomb removes every visible rock without fragments, preserves distant world/shots/lives, and stays bounded");
}

static void derelictWallsAndGates() {
  using namespace sand::asteroids;
  Game game;
  flight(game); game.testClearWorld(); game.testSetStructureSpawning(false);
  auto *station = game.testAddStructure(0, -125, Station);
  assert(station && game.structureCount() == 1);
  game.setInvulnerable(false); game.testSetShield(0);
  game.setTilt(0, -1); advance(game, 1);
  assert(game.cameraY() > -25.01f && game.cameraY() < -24.9f);
  assert(game.speed() < .01f && game.lives() == 3 && !game.gameOver());
  const double contactDistance = game.distance();
  advance(game, 1);
  assert(near(game.distance(), contactDistance, .01));
  assert(game.stats().gatesOpened == 0 && game.structure(0).broken == 0);
  assert(game.boost()); advance(game, 2.1f);
  assert(game.cameraY() > -25.01f && game.cameraY() < -24.9f);
  assert(game.speed() < .01f && game.lives() == 3 && game.structure(0).broken == 0);
  assert(game.bomb() && game.structure(0).broken == 0);

  // Contact puts the muzzle just before the door; no shot can spawn beyond it.
  game.setFiring(true); game.step(kStep); game.setFiring(false);
  assert(game.stats().gatesOpened == 1 && game.structure(0).broken == 1);
  advance(game, 1.5f);
  assert(game.cameraY() < -70 && game.cameraY() > -85.01f);
  advance(game, 1);
  assert(near(game.cameraY(), -85.0f, .02)); // First intact interior bulkhead.
  assert(game.structure(0).broken == 1 && game.lives() == 3);

  // The wall redirects movement along its face and the wide right-hand
  // corridor is navigable at full speed without losing lives.
  game.setTilt(1, -1); advance(game, 1.3f);
  assert(game.cameraX() > 35 && game.cameraY() < -85);
  assert(game.lives() == 3 && !game.gameOver());
  healthy(game);
  passed("Solid walls stop full-speed travel harmlessly; a shot opens the contacted gate and ship slides into a roomy corridor");
}

static void derelictShotsAndDebris() {
  using namespace sand::asteroids;
  Game game;
  flight(game); game.testClearWorld(); game.testSetStructureSpawning(false);
  assert(game.testAddStructure(0, -80, Relay));
  assert(game.testAddRock(0, -110, 1, true, 0, 0));
  assert(game.testAddBullet(0, 0, 0, -18000));
  game.step(kStep);
  assert(game.structure(0).broken == 1 && game.stats().gatesOpened == 1);
  assert(game.bulletCount() == 0 && game.rockCount() == 1 && game.score() == 0);
  // An open gate does not permit shooting through its intact inner wall.
  assert(game.testAddBullet(0, 0, 0, -18000));
  game.step(kStep);
  assert(game.bulletCount() == 0 && game.structure(0).broken == 1 && game.rockCount() == 1);
  assert(game.bomb() && game.structureCount() == 1 && game.structure(0).broken == 1);

  flight(game); game.testClearWorld(); game.testSetStructureSpawning(false);
  assert(game.testAddStructure(0, -70, Wreck));
  assert(game.testAddBullet(27, -50, 0, -2400));
  game.step(kStep);
  assert(game.structure(0).broken == 1 && game.stats().cargoDestroyed == 1 && game.stats().gatesOpened == 0);
  assert(game.bulletCount() == 0 && game.structureCount() == 1);
  assert(game.bomb() && game.structure(0).broken == 1);
  for (uint8_t q = 0; q < 4; ++q) {
    game.testClearWorld();
    assert(game.testAddStructure(0, 0, Relay, q));
    float x = 0, y = 65, vx = 0, vy = -4800;
    turnStructure(x, y, q); turnStructure(vx, vy, q);
    assert(game.testAddBullet(x, y, vx, vy));
    game.step(kStep);
    assert(game.structure(0).broken == 1 && game.bulletCount() == 0);
  }
  healthy(game);
  passed("Swept shots resolve nearest gates and walls in every rotation; removable cargo opens while hulls survive bombs");
}

static void derelictWorldAndRocks() {
  using namespace sand::asteroids;
  Game game;
  flight(game); game.testClearWorld(); game.testSetStructureSpawning(false);
  game.testSetCamera(2000, -3000);
  auto *structure = game.testAddStructure(2050, -3070, Relay, 1);
  assert(structure); structure->broken = 3;
  const uint32_t id = structure->id;
  Frame before = {}, after = {};
  game.fillFrame(before); assert(before.structureCount == 1);
  game.testRebase(); game.fillFrame(after);
  assert(after.structureCount == 1 && game.structure(0).id == id);
  assert(before.structures[0].x == after.structures[0].x && before.structures[0].y == after.structures[0].y);
  assert(after.structures[0].broken == 3 && after.structures[0].quarter == 1);
  assert(game.originX() + game.structure(0).x == 2050 && game.originY() + game.structure(0).y == -3070);

  game.testClearWorld(); game.testSetCamera(0, 0);
  assert(game.testAddStructure(0, -80, Relay));
  Rock *rock = game.testAddRock(30, -20, 1, true, 0, -30);
  assert(rock); const uint32_t rockId = rock->id;
  advance(game, .5f);
  const Rock *stopped = findRock(game, rockId); assert(stopped);
  assert(stopped->y > -27 && stopped->vy == 0); // Cannot drift through bottom hull.
  const float stationaryX = game.structure(0).x, stationaryY = game.structure(0).y;
  advance(game, 1);
  assert(game.structure(0).x == stationaryX && game.structure(0).y == stationaryY);

  // New structures are outside the whole circular view, bounded, and keep
  // adjacent hull footprints separate. Already-visited hulls retire far away.
  game.testClearWorld();
  game.testSpawnStructureAhead();
  assert(game.structureCount() == 1);
  const auto &spawned = game.structure(0);
  assert(std::hypot(spawned.x, spawned.y) > kViewRadius + structureRadius(spawned.kind));
  for (int attempt = 0; attempt < 100; ++attempt) game.testSpawnStructureAhead();
  assert(game.structureCount() <= kMaxStructures);
  for (int i = 0; i < game.structureCount(); ++i) for (int j = i + 1; j < game.structureCount(); ++j) {
    const auto &a = game.structure(i), &b = game.structure(j);
    assert(std::hypot(a.x - b.x, a.y - b.y) >= structureRadius(a.kind) + structureRadius(b.kind) + 39.99f);
  }
  game.testSetCamera(1000, 1000); game.step(kStep);
  assert(game.structureCount() == 0 && game.stats().structuresCulled > 0);
  healthy(game);
  passed("Static hulls survive snapshots and rebasing, stop drifting rocks, spawn beyond view without overlaps, and retire within bounds");
}

int main() {
  static_assert(sizeof(Game)<=8192,"Keep native game state below 8KiB");
  static_assert(sizeof(Frame)<=2700,"Keep immutable game snapshot below 2700 bytes");
  printf("Sizes: Game=%zu Frame=%zu bytes\n",sizeof(Game),sizeof(Frame));
  startAndControls();
  tiltStrengthAndNeutral();
  relaxedFlightAndResponsiveBraking();
  broadCenterAndHysteresis();
  predictableRampAndPartitioning();
  persistentWorldAndSnapshot();
  retirementAndForwardSpawning();
  firingAndSplitting();
  livesAndFinalScore();
  rebasePreservesGeometry();
  deterministicReplayAndBoundedRun();
  temporarySpeedBoost();
  screenBomb();
  derelictWallsAndGates();
  derelictShotsAndDebris();
  derelictWorldAndRocks();
  printf("DONE %d native Asteroids checks passed.\n",checks);
}
