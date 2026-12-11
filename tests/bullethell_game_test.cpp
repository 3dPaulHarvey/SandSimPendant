#define BULLET_HELL_TESTING
#include "../Gravity_Sand/BulletHellGame.h"
#include "../Gravity_Sand/AsteroidsFrame.h"
#include "../Gravity_Sand/AsteroidsGame.h"
#include <assert.h>
#include <cmath>
#include <limits>
#include <set>
#include <stdio.h>
#include <string.h>

using sand::bullethell::Game;
using sand::bullethell::Frame;
namespace bh = sand::bullethell;
static const float kStep = 1.0f / 120.0f;
static int checks = 0;
static void pass(const char *message) { ++checks; printf("PASS %s\n", message); }
static bool near(float a, float b, float tolerance = .01f) { return std::fabs(a - b) <= tolerance; }
static void advance(Game &game, float seconds) {
  for (int i = 0; i < static_cast<int>(std::round(seconds * 120)); ++i) game.step(kStep);
}
static void clean(Game &game) {
  game.start(7193);
  game.setInvulnerable(true);
  game.testClearWorld();
}
static void healthy(const Game &game) {
  assert(game.enemyCount() <= bh::kMaxEnemies);
  assert(game.enemyBulletCount() <= bh::kMaxEnemyBullets);
  assert(game.shotCount() <= bh::kMaxShots);
  assert(game.particleCount() <= bh::kMaxParticles);
  assert(game.lives() <= 3);
  assert(std::isfinite(game.time()) && game.time() >= 0 && game.time() < 1024);
  assert(std::isfinite(game.shipX()) && std::isfinite(game.shipY()) && std::isfinite(game.shipAngle()));
  assert(std::isfinite(game.travelBoost()) && game.travelBoost() >= 1 && game.travelBoost() <= bh::kMaxTravelBoost);
  const float radius = std::hypot(game.shipX(), game.shipY());
  assert(radius >= bh::kForwardRadius - .01f && radius <= bh::kBackRadius + .01f);
  assert(game.shipY() >= bh::kForwardRadius * std::cos(bh::kMaxArcAngle) - .01f);
  // Check the entire banked outline, not just its center, against the circle.
  const float corners[][2] = {{10,0},{-6.5f,-6.5f},{-3.4f,0},{-6.5f,6.5f}};
  const float c = std::cos(game.shipAngle()), s = std::sin(game.shipAngle());
  for (const auto &corner : corners) {
    const float x = game.shipX() + corner[0] * c - corner[1] * s;
    const float y = game.shipY() + corner[0] * s + corner[1] * c;
    assert(x*x + y*y <= bh::kViewRadius * bh::kViewRadius + .01f);
  }
  std::set<uint32_t> ids;
  for (int i = 0; i < game.enemyCount(); ++i) {
    const auto &e = game.enemy(i);
    assert(ids.insert(e.id).second && e.hp > 0 && e.kind <= 2);
    assert(std::isfinite(e.x) && std::isfinite(e.y) && std::isfinite(e.age));
    assert(e.age <= 20 && e.y <= 142.1f && e.y > -220 && std::fabs(e.x) < 120);
  }
  for (int i = 0; i < game.enemyBulletCount(); ++i) {
    const auto &b = game.enemyBullet(i);
    assert(std::isfinite(b.x) && std::isfinite(b.y) && std::isfinite(b.vx) && std::isfinite(b.vy));
    assert(b.life > 0 && b.x*b.x + b.y*b.y <= 148.01f * 148.01f);
  }
  for (int i = 0; i < game.shotCount(); ++i) {
    const auto &b = game.shot(i);
    assert(std::isfinite(b.x) && std::isfinite(b.y) && b.life > 0);
  }
  for (int i = 0; i < game.particleCount(); ++i) {
    const auto &p = game.particle(i);
    assert(std::isfinite(p.x) && std::isfinite(p.y) && p.life > 0 && p.maxLife > 0);
  }
  Frame frame = {};
  game.fillFrame(frame);
  assert(frame.enemyCount <= game.enemyCount() && frame.enemyBulletCount <= game.enemyBulletCount());
  assert(frame.shotCount <= game.shotCount() && frame.particleCount <= game.particleCount());
  assert(frame.score == game.score() && frame.lives == game.lives());
  assert(frame.gameOver == game.gameOver() && frame.firing == game.firing());
  assert(near(frame.shipX, game.shipX()) && near(frame.shipY, game.shipY()));
  assert(std::isfinite(frame.scrollY) && frame.scrollY >= 0 && frame.scrollY < 240);
  assert(frame.boss.stage == game.bossStage() && frame.boss.stages == game.bossStages());
  if (game.bossActive()) {
    const auto &boss = game.boss();
    assert(boss.stage >= 1 && boss.stage <= boss.stages && boss.stages <= bh::kMaxBossStages);
    assert(std::isfinite(boss.x) && std::isfinite(boss.y) && std::isfinite(boss.age));
    assert(std::fabs(boss.x) <= 12.01f && boss.y >= -153 && boss.y <= -57);
    for (int i = 0; i < bh::bossTargetCount(boss.stage); ++i) {
      assert(boss.hp[i] <= bh::bossTargetHealth(boss.stage));
      assert(frame.boss.hp[i] == boss.hp[i]);
      // All weakpoints can be reached even with the forward-most player arc.
      assert(std::fabs(boss.x + bh::bossTargetX(boss.stage, i)) <
          bh::kForwardRadius * std::sin(bh::kMaxArcAngle));
    }
  }
}

static void arcControls() {
  Game game;
  clean(game);
  assert(game.lives() == 3 && game.score() == 0 && !game.gameOver());
  assert(near(game.shipX(), 0) && near(game.shipY(), 80));
  assert(!game.firing());
  game.setTilt(1, 0); advance(game, .8f);
  assert(near(game.shipX(), 73.021f));
  assert(near(game.shipY(), 32.679f));
  const float rightX = game.shipX();
  advance(game, 3);
  assert(near(rightX, game.shipX())); // A positional arc, not endless drift.
  game.setTilt(-1, 0); advance(game, .8f);
  assert(near(game.shipX(), -rightX));
  game.setTilt(0, -1); advance(game, .8f);
  assert(near(game.shipX(), 0) && near(game.shipY(), bh::kForwardRadius));
  assert(game.firing());
  game.setTilt(0, 1); advance(game, .8f);
  assert(near(game.shipY(), bh::kBackRadius) && !game.firing());
  game.setTilt(0, 0); advance(game, .8f);
  assert(near(game.shipY(), 80) && !game.firing());
  healthy(game);
  pass("Neutral stays in the lower quarter; lateral tilt follows a bounded arc, forward advances, backward meets the wall");
}

static void inputAndFiring() {
  Game game;
  clean(game);
  game.setTilt(1, 0); advance(game, .5f);
  assert(game.stats().shots == 0);
  game.setTilt(-1, 1); advance(game, .5f);
  assert(game.stats().shots == 0);
  game.setTilt(1, -.7f); advance(game, .5f);
  assert(game.stats().shots >= 3 && game.shotCount() > 0);
  for (int i = 0; i < game.shotCount(); ++i) assert(game.shot(i).vx == 0 && game.shot(i).vy < 0);
  const uint32_t fired = game.stats().shots;
  game.setTilt(0, 0); advance(game, .5f);
  assert(game.stats().shots == fired);
  game.setFiring(true); advance(game, .5f);
  assert(game.stats().shots > fired);
  game.setFiring(false);
  game.setTilt(std::numeric_limits<float>::infinity(), std::numeric_limits<float>::quiet_NaN());
  advance(game, .8f);
  assert(!game.firing() && near(game.shipX(), 0) && near(game.shipY(), 80));
  const float x = game.shipX(), y = game.shipY();
  game.step(std::numeric_limits<float>::quiet_NaN()); game.step(-2);
  assert(game.shipX() == x && game.shipY() == y);
  game.setTilt(100000, -100000); advance(game, .8f);
  assert(game.firing()); healthy(game);
  pass("Only forward tilt auto-fires straight upward; manual fire works level and invalid inputs stay safe");
}

static void completeHullBounds() {
  Game game;
  clean(game);
  for (int i = 0; i < 18000; ++i) {
    const float t = i * kStep;
    game.setTilt(std::sin(t*2.1f), std::sin(t*1.7f));
    game.step(kStep);
    healthy(game);
  }
  for (float x : {-1.0f, 0.0f, 1.0f}) {
    for (float y : {-1.0f, 0.0f, 1.0f}) {
      game.setTilt(x,y); advance(game, 1); healthy(game);
    }
  }
  pass("The full banked ship outline stays inside the circular wall through 150 seconds of two-axis motion");
}

static void spawnRetirement() {
  Game game;
  clean(game);
  game.testSpawnWave();
  assert(game.enemyCount() == 2);
  uint32_t firstIds[2] = {game.enemy(0).id, game.enemy(1).id};
  for (int i = 0; i < game.enemyCount(); ++i) {
    const auto &e = game.enemy(i);
    assert(e.y < 0 && std::hypot(e.x,e.y) > bh::kViewRadius + 9);
  }
  const float initialY = game.enemy(0).y;
  advance(game, .5f);
  assert(game.enemy(0).id == firstIds[0] && game.enemy(0).y > initialY);
  advance(game, 21);
  for (int i = 0; i < game.enemyCount(); ++i)
    assert(game.enemy(i).id != firstIds[0] && game.enemy(i).id != firstIds[1]);
  assert(game.stats().retired >= 2);
  game.testClearWorld();
  game.testAddBullet(147, 0, 200, 0);
  game.step(kStep);
  assert(game.enemyBulletCount() == 0);
  pass("Enemies enter beyond the top edge and retire without wrapping; hostile shots retire outside the circle");
}

static void sweptHitsAndScore() {
  Game game;
  clean(game);
  auto *enemy = game.testAddEnemy(0, 0, 2);
  enemy->hp = 1; enemy->phase = 0;
  game.testAddShot(0, 30, 0, -7000);
  game.step(kStep);
  assert(game.enemyCount() == 0 && game.shotCount() == 0 && game.score() == 250);
  assert(game.stats().kills == 1 && game.stats().hits == 1 && game.particleCount() > 0);
  game.testSetScore(UINT32_MAX - 1);
  enemy = game.testAddEnemy(0, 0, 0); enemy->hp = 1; enemy->phase = 0;
  game.testAddShot(0, 30, 0, -7000);
  game.step(kStep);
  assert(game.score() == UINT32_MAX);
  assert(std::isfinite(Game::segmentCircleHit(-20,0,20,0,3)));
  assert(!std::isfinite(Game::segmentCircleHit(-20,10,20,10,3)));
  pass("Swept relative collision catches fast player shots; enemy kills score and score addition saturates");
}

static void livesAndRestart() {
  Game game;
  clean(game); game.setInvulnerable(false); game.testSetShield(0);
  game.testAddBullet(game.shipX(), game.shipY() - 30, 0, 7200);
  game.step(kStep);
  assert(game.lives() == 2 && game.shieldSeconds() > 2 && game.stats().collisions == 1);
  assert(game.enemyBulletCount() == 0);
  game.testAddBullet(game.shipX(), game.shipY(), 0, 0);
  game.step(kStep);
  assert(game.lives() == 2);
  game.testClearWorld(); game.testSetShield(0);
  auto *enemy = game.testAddEnemy(game.shipX(), game.shipY()); enemy->phase = 0;
  game.step(kStep); assert(game.lives() == 1);
  game.testClearWorld(); game.testSetShield(0); game.testSetScore(1234);
  game.testAddBullet(game.shipX(), game.shipY(), 0, 0);
  game.step(kStep); assert(game.lives() == 0 && game.gameOver());
  const float x = game.shipX(), y = game.shipY();
  game.setTilt(1,-1); game.setFiring(true); advance(game, 4);
  assert(game.score() == 1234 && game.shipX() == x && game.shipY() == y);
  assert(game.enemyBulletCount() == 0 && game.shotCount() == 0 && game.particleCount() == 0);
  assert(!game.firing());
  game.start(29);
  assert(!game.gameOver() && game.lives() == 3 && game.score() == 0);
  assert(game.shipX() == 0 && game.shipY() == 80 && !game.firing());
  pass("Swept hostile hits and body collisions cost one life; shields prevent burst damage, final score freezes, restart resets");
}

static void smallHitboxAndPauseFrame() {
  Game game;
  clean(game); game.setInvulnerable(false); game.testSetShield(0);
  // This crosses a wing but safely misses the marked central hitbox.
  game.testAddBullet(game.shipX()+6.5f, game.shipY()-30, 0, 7200);
  game.step(kStep); assert(game.lives() == 3);
  game.setTilt(0,-1);
  Frame frame = {};
  const auto before = game.stats().steps;
  game.fillFrame(frame, true);
  assert(frame.sensorPaused && !frame.firing && frame.forwardTilt == 0);
  assert(game.stats().steps == before && game.firing());
  pass("A small central hitbox permits wing grazing, and paused snapshots suppress fire without mutating simulation");
}

static void determinismAndBoundedFlight() {
  Game a,b;
  a.start(9182); b.start(9182); a.setInvulnerable(true); b.setInvulnerable(true);
  unsigned maxEnemies = 0, maxBullets = 0, maxShots = 0, maxParticles = 0;
  for (int i = 0; i < 72000; ++i) {
    const float t = i * kStep;
    const float x = std::sin(t*.73f), y = -.6f + std::sin(t*.29f)*.4f;
    a.setTilt(x,y); b.setTilt(x,y);
    a.step(kStep); b.step(kStep);
    if (i % 60 == 0) {
      healthy(a); healthy(b);
      Frame fa = {}, fb = {};
      a.fillFrame(fa); b.fillFrame(fb);
      assert(memcmp(&fa,&fb,sizeof(fa)) == 0);
      assert(a.score() == b.score() && a.stats().shots == b.stats().shots);
    }
    if (a.enemyCount() > maxEnemies) maxEnemies = a.enemyCount();
    if (a.enemyBulletCount() > maxBullets) maxBullets = a.enemyBulletCount();
    if (a.shotCount() > maxShots) maxShots = a.shotCount();
    if (a.particleCount() > maxParticles) maxParticles = a.particleCount();
  }
  assert(a.stats().spawned > 20 && a.stats().enemyShots > 1000 && a.stats().kills >= 10);
  assert(a.bossesStarted() > 0);
  printf("  600 seconds: max enemies=%u hostile=%u shots=%u debris=%u; spawned=%u hostileFired=%u kills=%u score=%u\n",
      maxEnemies,maxBullets,maxShots,maxParticles,a.stats().spawned,a.stats().enemyShots,a.stats().kills,a.score());
  pass("Identical seeds replay exactly and ten minutes of changing tilt stay finite with all populations bounded");
}

static void manualFireAndScreenBomb() {
  Game game;
  assert(!game.bomb());
  game.setTiltFire(false);
  clean(game);
  game.setTilt(1, -1); advance(game, 1);
  assert(!game.firing() && game.stats().shots == 0);
  game.setFiring(true); advance(game, .5f);
  const auto manualShots = game.stats().shots;
  assert(game.firing() && manualShots > 0);
  game.setFiring(false); advance(game, .5f);
  assert(!game.firing() && game.stats().shots == manualShots);

  clean(game);
  assert(game.testAddEnemy(-50, -20, 0));
  assert(game.testAddEnemy(0, -20, 1));
  assert(game.testAddEnemy(50, -20, 2));
  assert(game.testAddEnemy(0, -(bh::kViewRadius + 9 + 3), 0));
  const auto *incoming = game.testAddEnemy(0, -190, 2);
  assert(incoming);
  const uint32_t incomingId = incoming->id;
  assert(game.testAddBullet(-50, 20, 0, 10));
  assert(game.testAddBullet(0, -140, 0, 10)); // Incoming edge projectiles survive too.
  assert(game.testAddShot(20, 40, 0, -100));
  const auto stats = game.stats();
  const Game::Bullet bulletsBefore[] = {game.enemyBullet(0), game.enemyBullet(1)};
  const Game::Bullet shotBefore = game.shot(0);
  Frame before = {}; game.fillFrame(before);
  assert(before.enemyCount == 4);
  assert(game.bomb());
  Frame after = {}; game.fillFrame(after);
  assert(after.enemyCount == 0 && after.enemyBulletCount == before.enemyBulletCount && after.particleCount > 0);
  assert(game.enemyCount() == 1 && game.enemy(0).id == incomingId);
  assert(game.enemyBulletCount() == 2 && game.shotCount() == 1);
  for (int i = 0; i < 2; ++i)
    assert(memcmp(&game.enemyBullet(i), &bulletsBefore[i], sizeof(Game::Bullet)) == 0);
  assert(memcmp(&game.shot(0), &shotBefore, sizeof(Game::Bullet)) == 0);
  assert(game.score() == 600 && game.stats().kills == stats.kills + 4);
  assert(game.stats().spawned == stats.spawned && game.stats().shots == stats.shots);
  assert(after.lives == before.lives && after.time == before.time && after.wave == before.wave);
  assert(after.shipX == before.shipX && after.shipY == before.shipY);
  assert(after.shieldSeconds == before.shieldSeconds && !game.gameOver());
  assert(game.bomb() && game.score() == 600 && game.enemyCount() == 1);
  assert(game.enemyBulletCount() == 2);
  for (int i = 0; i < 2; ++i)
    assert(memcmp(&game.enemyBullet(i), &bulletsBefore[i], sizeof(Game::Bullet)) == 0);
  healthy(game);

  game.testSetScore(UINT32_MAX - 5);
  assert(game.testAddEnemy(20, -20, 2));
  assert(game.bomb() && game.score() == UINT32_MAX);
  game.testSpawnWave();
  assert(game.wave() == 1 && game.enemyCount() > 1);
  for (int blast = 0; blast < 30; ++blast) {
    game.testClearWorld();
    for (int i = 0; i < bh::kMaxEnemies; ++i)
      assert(game.testAddEnemy(-50 + i * 4, 0, i % 3));
    for (int i = 0; i < bh::kMaxEnemyBullets; ++i)
      assert(game.testAddBullet(i % 10, i / 10, 0, 0));
    assert(game.bomb() && game.enemyCount() == 0 && game.enemyBulletCount() == bh::kMaxEnemyBullets);
    assert(game.particleCount() == bh::kMaxParticles);
    healthy(game);
  }
  game.testClearWorld();
  game.setInvulnerable(false); game.testSetShield(0); game.testSetLives(1);
  assert(game.testAddBullet(game.shipX(), game.shipY(), 0, 0));
  assert(game.testAddEnemy(0, -30, 2));
  assert(game.bomb() && game.enemyCount() == 0 && game.enemyBulletCount() == 1);
  assert(game.shieldSeconds() == 0 && !game.gameOver());
  game.step(kStep);
  assert(game.gameOver());
  const auto finalScore = game.score();
  assert(!game.bomb() && game.score() == finalScore && game.lives() == 0);
  pass("Manual-only fire ignores tilt; bombs kill visible enemies while preserving all projectiles and their damage, without adding a shield or resetting the run");
}

static float commandX(const Game &game) {
  return std::atan2(game.shipX(), game.shipY()) / bh::kMaxArcAngle;
}

static void lightlySmoothedPositionControl() {
  Game game;
  clean(game); game.setTiltFire(false);
  game.setTilt(1, 0);
  game.step(kStep);
  assert(commandX(game) > .27f && commandX(game) < .30f);
  advance(game, 2*kStep);
  assert(commandX(game) > .62f && commandX(game) < .65f); // 25 ms response.
  advance(game, 6*kStep);
  assert(commandX(game) > .94f && commandX(game) < .96f); // 75 ms: almost settled.
  advance(game, 6*kStep);
  assert(commandX(game) > .99f && commandX(game) < 1);
  // Reversals respond on the very next tick and never overshoot the command.
  float previous = commandX(game);
  game.setTilt(-1, 0);
  for (int i = 0; i < 40; ++i) {
    game.step(kStep);
    assert(commandX(game) < previous && commandX(game) >= -1);
    previous = commandX(game);
  }
  for (float x : {-1.0f, 1.0f, -.4f, .7f, 0.0f}) {
    for (float y : {1.0f, -1.0f, .25f, -.65f, 0.0f}) {
      game.setTilt(x,y); advance(game, .4f);
      const float radius = y < 0 ? bh::kNeutralRadius + y * (bh::kNeutralRadius - bh::kForwardRadius)
                                 : bh::kNeutralRadius + y * (bh::kBackRadius - bh::kNeutralRadius);
      assert(near(game.shipX(), std::sin(x * bh::kMaxArcAngle) * radius, .0001f));
      assert(near(game.shipY(), std::cos(x * bh::kMaxArcAngle) * radius, .0001f));
      const float atX = game.shipX(), atY = game.shipY();
      advance(game, .4f);
      assert(near(game.shipX(), atX, .0001f) && near(game.shipY(), atY, .0001f));
      healthy(game);
    }
  }
  game.setTilt(0,0);
  advance(game, 1);
  assert(near(game.shipX(), 0, .0001f) && near(game.shipY(), bh::kNeutralRadius, .0001f));
  assert(game.stats().shots == 0);
  game.setTilt(1,-1); advance(game, .1f); game.start(7193);
  game.step(kStep);
  assert(game.shipX() == 0 && game.shipY() == bh::kNeutralRadius);
  pass("25 ms smoothing responds immediately, reaches 99% in 125 ms, preserves the full tilt range and resets without drift");
}

static void stationaryJitterAndTimeStep() {
  Game game;
  clean(game); game.setTiltFire(false);
  // Small alternating noise is damped both at level and at a held position.
  for (float center : {0.0f, .4f}) {
    game.setTilt(center, 0); advance(game, .4f);
    for (int i = 0; i < 120; ++i) {
      game.setTilt(center + (i%2 ? -.006f : .006f), 0);
      game.step(kStep);
      assert(std::fabs(commandX(game) - center) < .0018f);
    }
  }
  game.setTilt(0, 0); advance(game, .4f);
  game.setTilt(.0005f, 0); game.step(kStep);
  assert(commandX(game) > .0001f); // No extra deadband can swallow a fine adjustment.
  advance(game, .125f);
  assert(near(commandX(game), .0005f, .000005f));

  Game whole, half, grouped;
  clean(whole); clean(half); clean(grouped);
  whole.setTiltFire(false); half.setTiltFire(false); grouped.setTiltFire(false);
  for (int block = 0; block < 20; ++block) {
    const float x = std::sin(block*.71f), y = std::cos(block*.53f);
    whole.setTilt(x,y); half.setTilt(x,y); grouped.setTilt(x,y);
    for (int tick = 0; tick < 12; ++tick) {
      whole.step(kStep);
      half.step(kStep*.5f); half.step(kStep*.5f);
    }
    grouped.step(.1f);
    assert(whole.shipX() == half.shipX() && whole.shipY() == half.shipY());
    assert(whole.shipX() == grouped.shipX() && whole.shipY() == grouped.shipY());
    assert(whole.stats().steps == grouped.stats().steps);
  }
  pass("Stationary jitter is reduced without a sticky deadband, and smoothing is identical across frame-rate partitions");
}

static void forwardTravelBoost() {
  Game normal, boosted;
  clean(normal); clean(boosted);
  normal.setTiltFire(false); boosted.setTiltFire(false);
  for (float x : {-1.0f, 0.0f, 1.0f}) {
    for (float y : {-1.0f, -.5f, 0.0f, 1.0f}) {
      boosted.setTilt(x,y);
      assert(near(boosted.travelBoost(), 1 + .8f * std::fmax(0.0f,-y), .00001f));
    }
  }
  boosted.setTilt(0,-1000);
  assert(near(boosted.travelBoost(), 1.8f, .00001f));
  for (Game *game : {&normal, &boosted}) {
    auto *enemy = game->testAddEnemy(40,-80);
    enemy->speed = 20; enemy->cooldown = 5; enemy->flash = 1;
    assert(game->testAddBullet(-40,-40,10,20));
    assert(game->testAddShot(80,0,0,-30));
    advance(*game, .1f);
  }
  assert(near((boosted.enemy(0).y+80)/(normal.enemy(0).y+80), 1.8f, .0001f));
  assert(near((boosted.enemyBullet(0).x+40)/(normal.enemyBullet(0).x+40), 1.8f, .0001f));
  assert(near((boosted.enemyBullet(0).y+40)/(normal.enemyBullet(0).y+40), 1.8f, .0001f));
  assert(normal.enemy(0).age == boosted.enemy(0).age);
  assert(normal.enemy(0).cooldown == boosted.enemy(0).cooldown);
  assert(normal.enemy(0).flash == boosted.enemy(0).flash);
  assert(normal.shot(0).y == boosted.shot(0).y && normal.shot(0).life == boosted.shot(0).life);
  assert(normal.enemyBullet(0).life == boosted.enemyBullet(0).life);
  assert(normal.time() == boosted.time() && normal.shieldSeconds() == boosted.shieldSeconds());
  Frame slow = {}, fast = {}; normal.fillFrame(slow); boosted.fillFrame(fast);
  assert(near(fast.scrollY/slow.scrollY, 1.8f, .00001f));
  assert(normal.stats().shots == 0 && boosted.stats().shots == 0);
  normal.testClearWorld(); boosted.testClearWorld();
  normal.setFiring(true); boosted.setFiring(true);
  advance(normal,.5f); advance(boosted,.5f);
  assert(normal.stats().shots == boosted.stats().shots && normal.stats().shots >= 3);
  assert(normal.shot(0).vy == boosted.shot(0).vy);
  boosted.setTilt(0,std::numeric_limits<float>::quiet_NaN());
  assert(boosted.travelBoost() == 1);
  boosted.start(7193); assert(boosted.travelBoost() == 1);
  pass("Forward tilt proportionally boosts enemy, hostile bullet and scenery travel up to 1.8x; firing and gameplay clocks stay unchanged");
}

static void boostedAndMovingShipSweeps() {
  Game game;
  clean(game); game.setTiltFire(false); game.setTilt(0,-1); advance(game,.4f);
  game.setInvulnerable(false); game.testSetShield(0);
  // The projectile crosses the entire hitbox in one accelerated tick.
  assert(game.testAddBullet(-40,game.shipY(),7200,0));
  game.step(kStep);
  assert(game.lives() == 2 && game.stats().collisions == 1);

  clean(game); game.setTilt(-1,0); advance(game,.4f);
  game.setTilt(1,0);
  Game next = game; next.step(kStep);
  const float x = (game.shipX()+next.shipX())*.5f, y = (game.shipY()+next.shipY())*.5f;
  assert(std::hypot(x-game.shipX(),y-game.shipY()) > bh::kShipHitRadius+1.7f);
  assert(std::hypot(x-next.shipX(),y-next.shipY()) > bh::kShipHitRadius+1.7f);
  game.setInvulnerable(false); game.testSetShield(0);
  assert(game.testAddBullet(x,y,0,0)); game.step(kStep);
  assert(game.lives() == 2 && game.stats().collisions == 1);
  pass("Relative collision sweeps catch accelerated hostile bullets and ship motion across stationary projectiles");
}

static void killRegulars(Game &game, int count) {
  for (int i = 0; i < count; ++i) {
    auto *enemy = game.testAddEnemy(0, 30);
    assert(enemy); enemy->phase = 0; enemy->hp = 1;
    assert(game.testAddShot(0, 40, 0, -1200));
    game.step(kStep);
  }
}

static void shootBossTarget(Game &game, int target) {
  const auto &boss = game.boss();
  const float x = boss.x + bh::bossTargetX(boss.stage, target);
  const float y = boss.y + bh::bossTargetY(boss.stage, target);
  assert(game.testAddShot(x, y + 15, 0, -7200));
  game.step(kStep);
}

static void finishBoss(Game &game) {
  int steps = 0;
  while (game.bossActive() && ++steps < 6000) {
    const auto &boss = game.boss();
    if (boss.morph > 0 || boss.y < -57) { game.step(kStep); continue; }
    for (int target = 0; target < bh::bossTargetCount(boss.stage); ++target) {
      if (boss.hp[target]) { shootBossTarget(game, target); break; }
    }
  }
  assert(steps < 6000 && !game.bossActive());
}

static void bossKillProgression() {
  Game game; clean(game); game.setTiltFire(false);
  killRegulars(game, 4);
  game.step(kStep);
  assert(!game.bossActive() && game.bossesStarted() == 0);
  killRegulars(game, 1); game.step(kStep);
  assert(game.bossActive() && game.bossStage() == 1 && game.bossStages() == 1);
  const uint16_t wave = game.wave();
  game.testSpawnWave(); advance(game, 7);
  assert(game.wave() == wave && game.enemyCount() == 0);
  const auto score = game.score();
  finishBoss(game);
  assert(game.stats().kills == 5 && game.stats().bosses == 1 && game.stats().bossStages == 1);
  assert(game.score() == score + 1000);
  for (int encounter = 2; encounter <= 7; ++encounter) {
    game.testSetKills(encounter * 5 - 1);
    game.step(kStep); assert(!game.bossActive());
    killRegulars(game, 1); game.step(kStep);
    assert(game.bossStages() == (encounter < 5 ? encounter : 5));
    assert(game.bossStage() == 1 && game.bossesStarted() == static_cast<uint32_t>(encounter));
    finishBoss(game);
    assert(game.stats().bosses == static_cast<uint32_t>(encounter));
    healthy(game);
  }
  advance(game, 1.6f);
  assert(game.wave() > wave && game.enemyCount() > 0);
  game.start(319, 1);
  assert(game.bossesStarted() == 0 && game.stats().bosses == 0 && !game.bossActive());
  assert(game.stats().kills == 0 && game.stats().bossStages == 0);
  pass("Bosses appear at 5/10/15/20/25 kills, cap at five stages thereafter, suspend waves, reward completion and reset cleanly");
}

static void sparseRegularPatterns() {
  const uint32_t maxShotsInTenSeconds[] = {12, 4, 20};
  for (int kind = 0; kind < 3; ++kind) {
    Game game; clean(game); game.setTiltFire(false);
    auto *enemy = game.testAddEnemy(0, -40, kind);
    assert(enemy); enemy->cooldown = 0;
    advance(game, 10);
    assert(game.stats().enemyShots > 0 && game.stats().enemyShots <= maxShotsInTenSeconds[kind]);
    healthy(game);
  }
  pass("Regular fans, aimed shots and alternating flower/curtain bursts leave fewer bullets and longer pauses");
}

static void bossTargetsAndMorph() {
  Game game; clean(game); game.setTiltFire(false);
  game.testStartBoss(5);
  const uint8_t hp = game.boss().hp[0];
  shootBossTarget(game, 0);
  assert(game.boss().hp[0] == hp && game.stats().bossHits == 0);
  advance(game, 3);
  assert(game.boss().morph == 0);
  // The plated hull absorbs a fast shot with no health or kill reward.
  const float x = game.boss().x + 14;
  assert(game.testAddShot(x, game.boss().y + 6, 0, -7200));
  game.step(kStep);
  assert(game.shotCount() == 0 && game.boss().hp[0] == hp && game.stats().bossHits == 0);
  shootBossTarget(game, 0);
  assert(game.boss().hp[0] == hp - 1 && game.stats().bossHits == 1);
  // Fire a bank of overlapping shots at the final stage-one hit. Only that
  // stage can take damage; the new targets are protected for the full morph.
  for (int i = 1; i < hp - 1; ++i) shootBossTarget(game, 0);
  for (int i = 0; i < 12; ++i)
    assert(game.testAddShot(game.boss().x, game.boss().y + 30, 0, -7200));
  game.step(kStep);
  assert(game.bossStage() == 2 && game.boss().morph > .8f);
  assert(game.boss().hp[0] == bh::bossTargetHealth(2) && game.boss().hp[1] == bh::bossTargetHealth(2));
  for (int i = 0; i < 4; ++i) shootBossTarget(game, i & 1);
  assert(game.boss().hp[0] == bh::bossTargetHealth(2) && game.boss().hp[1] == bh::bossTargetHealth(2));
  advance(game, 1);
  for (int i = 0; i < bh::bossTargetHealth(2); ++i) shootBossTarget(game, 0);
  assert(game.bossStage() == 2 && game.boss().hp[0] == 0 && game.boss().hp[1] > 0);
  const auto hits = game.stats().bossHits;
  shootBossTarget(game, 0);
  assert(game.stats().bossHits == hits && game.bossStage() == 2);
  finishBoss(game);
  assert(game.stats().bossStages == 5 && game.stats().bosses == 1 && game.stats().kills == 0);
  pass("Only exposed reactors take damage; swept shots hit accurately, all targets must break, and morph time prevents instant stage skipping");
}

static void bossBombQueueAndPatterns() {
  Game game; clean(game); game.setTiltFire(false);
  game.testSetKills(4);
  for (int i = 0; i < bh::kMaxEnemies; ++i) assert(game.testAddEnemy(i * 3 - 18, 0));
  assert(game.testAddBullet(80, 0, 0, 0));
  assert(game.testAddShot(90, 20, 0, -1));
  const auto bullet = game.enemyBullet(0), shot = game.shot(0);
  game.bomb();
  assert(game.stats().kills == 16 && !game.bossActive());
  assert(!memcmp(&game.enemyBullet(0), &bullet, sizeof(bullet)));
  assert(!memcmp(&game.shot(0), &shot, sizeof(shot)));
  game.step(kStep);
  assert(game.bossStages() == 1 && game.bossesStarted() == 1);
  const auto boss = game.boss();
  const auto beforeBullet = game.enemyBullet(0), beforeShot = game.shot(0);
  game.bomb();
  assert(!memcmp(&game.boss(), &boss, sizeof(boss)));
  assert(!memcmp(&game.enemyBullet(0), &beforeBullet, sizeof(beforeBullet)));
  assert(!memcmp(&game.shot(0), &beforeShot, sizeof(beforeShot)));
  finishBoss(game); game.step(kStep);
  assert(game.bossStages() == 2 && game.bossesStarted() == 2);
  finishBoss(game); game.step(kStep);
  assert(game.bossStages() == 3 && game.bossesStarted() == 3);
  finishBoss(game); game.step(kStep);
  assert(!game.bossActive() && game.bossesStarted() == 3);

  const uint32_t maxShotsInTenSeconds[] = {15, 25, 45, 35, 50};
  for (int stage = 1; stage <= 5; ++stage) {
    clean(game); game.setTiltFire(false); game.testStartBoss(5); game.testSetBossStage(stage);
    advance(game, 10);
    healthy(game);
    assert(game.stats().enemyShots >= 3 && game.stats().enemyShots <= maxShotsInTenSeconds[stage - 1]);
    assert(game.enemyBulletCount() > 0 && game.enemyBulletCount() <= bh::kMaxEnemyBullets);
    const auto wave = game.wave();
    game.setTilt(.5f, -1); advance(game, 35); healthy(game);
    assert(game.wave() == wave && !game.gameOver());
  }
  pass("Bomb kills queue every crossed five-enemy threshold without damaging bosses or bullets; all five boss forms use sparse, slower volleys and remain bounded under boost");
}

static void bossManualFirePlaythrough() {
  Game game; clean(game); game.setTiltFire(false); game.testStartEncounter(5);
  game.setFiring(true);
  int steps = 0;
  while (game.bossActive() && ++steps <= 120 * 60) {
    const auto &boss = game.boss();
    for (int target = 0; target < bh::bossTargetCount(boss.stage); ++target) {
      if (!boss.hp[target]) continue;
      const float tx = boss.x + bh::bossTargetX(boss.stage, target);
      game.setTilt(std::asin(tx / bh::kNeutralRadius) / bh::kMaxArcAngle, 0);
      break;
    }
    game.step(kStep);
    if (steps % 120 == 0) healthy(game);
  }
  assert(!game.bossActive() && game.stats().bosses == 1 && game.stats().bossStages == 5);
  assert(game.stats().bossHits == 5 + 12 + 21 + 16 + 27);
  assert(game.stats().shots > game.stats().bossHits && game.score() == 5000);
  printf("  Five-form playthrough: %.2f seconds, %u regular-speed manual shots, %u reactor hits\n",
      steps / 120.0f, game.stats().shots, game.stats().bossHits);
  pass("A five-stage boss can be defeated using only actual smoothed tilt positioning and normal manual fire, with all reactors reachable");
}

int main() {
  static_assert(sizeof(Game) <= sizeof(sand::asteroids::Game), "Game must reuse the existing state arena");
  static_assert(sizeof(Frame) <= sizeof(sand::asteroids::Frame), "Frame must reuse the existing snapshot arena");
  printf("Bullet Hell Game=%zu bytes, Frame=%zu bytes; existing Asteroids budgets=%zu/%zu\n",
      sizeof(Game),sizeof(Frame),sizeof(sand::asteroids::Game),sizeof(sand::asteroids::Frame));
  arcControls(); inputAndFiring(); completeHullBounds(); spawnRetirement();
  sweptHitsAndScore(); livesAndRestart(); smallHitboxAndPauseFrame(); determinismAndBoundedFlight();
  manualFireAndScreenBomb();
  lightlySmoothedPositionControl(); stationaryJitterAndTimeStep(); forwardTravelBoost(); boostedAndMovingShipSweeps();
  bossKillProgression(); sparseRegularPatterns(); bossTargetsAndMorph(); bossBombQueueAndPatterns(); bossManualFirePlaythrough();
  printf("DONE %d Bullet Hell engine checks passed.\n", checks);
}
