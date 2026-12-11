#ifndef SIMCIRCLE_BULLET_HELL_RENDERER_H
#define SIMCIRCLE_BULLET_HELL_RENDERER_H

#include <math.h>
#include "BulletHellFrame.h"
#include "AsteroidsRenderer.h"

namespace sand { namespace bullethell {

namespace detail {
using Ray = asteroids::detail::Ray;

inline void enemy(render::FluidRaster &raster, const EnemyFrame &enemy) {
  if (!isfinite(enemy.x) || !isfinite(enemy.y) || !isfinite(enemy.angle) ||
      enemy.kind > 2 || enemy.radius == 0 || enemy.radius > 30) return;
  // All three silhouettes face down at angle zero. Geometry and glyphs stay
  // in flash; a frame needs no temporary polygons or extra image buffers.
  static constexpr Ray diamond[4] = {{0,-8},{8,0},{0,10},{-8,0}};
  static constexpr Ray wings[8] = {{-11,-5},{-4,-2},{0,-6},{4,-2},
                                  {11,-5},{7,4},{0,9},{-7,4}};
  static constexpr Ray cruiser[8] = {{-7,-8},{7,-8},{11,-3},{11,3},
                                    {6,8},{-6,8},{-11,3},{-11,-3}};
  const Ray *points = enemy.kind == 0 ? diamond : (enemy.kind == 1 ? wings : cruiser);
  const int count = enemy.kind == 0 ? 4 : 8;
  const float scale = enemy.radius / 10.0f;
  const float c = cosf(enemy.angle) * scale, s = sinf(enemy.angle) * scale;
  const float x = 119.5f + enemy.x, y = 119.5f + enemy.y;
  const uint8_t color = enemy.hitFlash ? 3 : (enemy.kind == 2 ? 1 : 0);
  float px = x + points[count-1].x*c - points[count-1].y*s;
  float py = y + points[count-1].x*s + points[count-1].y*c;
  for (int i = 0; i < count; ++i) {
    const float nx = x + points[i].x*c - points[i].y*s;
    const float ny = y + points[i].x*s + points[i].y*c;
    raster.vectorLine(px, py, nx, ny, color, 1, 1.05f);
    px = nx; py = ny;
  }
  if (enemy.kind == 2) {
    raster.vectorLine(x-5*c+3*s, y-5*s-3*c, x+5*c+3*s, y+5*s-3*c, color, .8f, .85f);
    raster.vectorLine(x-5*c-3*s, y-5*s+3*c, x+5*c-3*s, y+5*s+3*c, color, .8f, .85f);
  } else {
    raster.vectorPoint(x, y, 6, .9f, 2.2f);
  }
}

inline void boss(render::FluidRaster &raster, const BossFrame &boss) {
  if (boss.stage < 1 || boss.stage > kMaxBossStages || boss.stages < boss.stage ||
      boss.stages > kMaxBossStages || !isfinite(boss.x) || !isfinite(boss.y) ||
      !isfinite(boss.age) || !isfinite(boss.morph)) return;
  const float x = 119.5f + boss.x, y = 119.5f + boss.y;
  const float width = 18 + boss.stage * 7.0f;
  const uint8_t hullColor = boss.hitFlash ? 3 : 0;
  // A broad plated silhouette unfolds a new wing set at each transformation.
  // All reactors project below this armor so their approach lanes stay open.
  const Ray outline[] = {{0,-25},{width*.45f,-18},{width,-10},{width*.90f,1},
      {width*.45f,4},{0,-1},{-width*.45f,4},{-width*.90f,1},{-width,-10},{-width*.45f,-18}};
  for (int i = 0; i < 10; ++i) {
    const Ray &a = outline[i], &b = outline[(i + 1) % 10];
    raster.vectorLine(x+a.x, y+a.y, x+b.x, y+b.y, hullColor, .95f, 1.6f);
  }
  raster.vectorLine(x-width*.7f, y-10, x, y-18, 1, .8f, 1.0f);
  raster.vectorLine(x, y-18, x+width*.7f, y-10, 1, .8f, 1.0f);
  raster.vectorLine(x-width*.7f, y-10, x-width*.45f, y+4, 1, .8f, 1.0f);
  raster.vectorLine(x+width*.7f, y-10, x+width*.45f, y+4, 1, .8f, 1.0f);
  if (boss.stage >= 3) {
    for (int side = -1; side <= 1; side += 2) {
      const float sx = side * width;
      raster.vectorLine(x+sx*.50f, y-18, x+sx*.85f, y-28, hullColor, .9f, 1.3f);
      raster.vectorLine(x+sx*.85f, y-28, x+sx, y-10, hullColor, .9f, 1.3f);
    }
  }
  if (boss.stage >= 4) {
    const float phase = boss.age * .55f;
    const float c = cosf(phase), s = sinf(phase);
    const Ray *ring = asteroids::detail::kShield;
    for (int i = 0; i < 16; ++i) {
      const Ray &a = ring[i], &b = ring[(i+1)%16];
      raster.vectorLine(x+(a.x*c-a.y*s)*17, y-11+(a.x*s+a.y*c)*9,
                        x+(b.x*c-b.y*s)*17, y-11+(b.x*s+b.y*c)*9, 6, .75f, 1);
    }
  }
  if (boss.stage == 5) {
    for (int side = -1; side <= 1; side += 2) {
      raster.vectorLine(x+side*14, y-23, x+side*8, y-36, 3, 1, 1.3f);
      raster.vectorLine(x+side*8, y-36, x, y-29, 3, 1, 1.3f);
    }
  }
  const uint8_t count = bossTargetCount(boss.stage);
  const float alpha = boss.morph > 0 ? .35f + .25f * (sinf(boss.age * 24) + 1) : 1;
  for (int target = 0; target < count; ++target) {
    const float tx = x + bossTargetX(boss.stage, target), ty = y + bossTargetY(boss.stage, target);
    raster.vectorLine(tx, y, tx, ty-8, 1, .7f, 1.4f);
    if (!boss.hp[target]) {
      raster.vectorLine(tx-3, ty-3, tx+3, ty+3, 7, .45f, 1);
      raster.vectorLine(tx+3, ty-3, tx-3, ty+3, 7, .45f, 1);
      continue;
    }
    // Octagonal aim rings and a bright core distinguish weakpoints from armor.
    const Ray *ring = asteroids::detail::kShield;
    for (int i = 0; i < 16; i += 2)
      raster.vectorLine(tx+ring[i].x*7.5f, ty+ring[i].y*7.5f,
                        tx+ring[(i+2)%16].x*7.5f, ty+ring[(i+2)%16].y*7.5f, 4, alpha, 1.35f);
    raster.vectorPoint(tx, ty, 3, alpha, 3.2f);
    const float health = fminf(1, boss.hp[target] / static_cast<float>(bossTargetHealth(boss.stage)));
    raster.vectorLine(tx-6, ty+11, tx-6+12*health, ty+11, 4, alpha, 1.5f);
  }
  // Stage pips communicate how many transformations remain without tiny text.
  for (int i = 0; i < boss.stages; ++i) {
    const float px = x + (i-(boss.stages-1)*.5f)*8;
    raster.vectorPoint(px, y-42, i < boss.stage ? 4 : 7, i < boss.stage ? 1 : .45f, 2.7f);
  }
}

inline void player(render::FluidRaster &raster, const Frame &frame) {
  if (!isfinite(frame.shipX) || !isfinite(frame.shipY) || !isfinite(frame.shipAngle)) return;
  const float x = 119.5f + frame.shipX, y = 119.5f + frame.shipY;
  if (frame.forwardTilt > .02f && !frame.sensorPaused) {
    const float tilt = fminf(1, frame.forwardTilt);
    const float flicker = isfinite(frame.time) ? sinf(frame.time * 52) : 0;
    const float length = 5 + tilt*6 + flicker*1.2f;
    const float c = cosf(frame.shipAngle), s = sinf(frame.shipAngle);
    raster.vectorLine(x-6*c+3*s, y-6*s-3*c, x-(7+length)*c, y-(7+length)*s, 5, 1, .9f);
    raster.vectorLine(x-(7+length)*c, y-(7+length)*s, x-6*c-3*s, y-6*s+3*c, 5, 1, .9f);
  }
  if (frame.shieldSeconds > 0) {
    const Ray *rays = asteroids::detail::kShield;
    for (int i = 0; i < 16; i += 2)
      raster.vectorLine(x+rays[i].x*14, y+rays[i].y*14,
                       x+rays[i+1].x*14, y+rays[i+1].y*14, 6, .7f, .8f);
  }
  asteroids::detail::ship(raster, x, y, frame.shipAngle, 1, 3, 1.2f);
  // A small bright core identifies the forgiving collision center.
  raster.vectorPoint(x, y, 4, 1, 1.8f);
}
} // namespace detail

inline void drawBulletHell(render::FluidRaster &raster, const Frame &frame,
                           bool rotateCounterclockwise = false) {
  raster.beginVectorFrame(rotateCounterclockwise);
  float scroll = isfinite(frame.scrollY) ? fmodf(frame.scrollY, 240) : 0;
  if (scroll < 0) scroll += 240;
  // Sparse downward drift gives a forward-flight cue without a dense backdrop.
  for (int i = 0; i < 24; ++i) {
    float y = asteroids::detail::kStars[i][1] + scroll;
    if (y >= 240) y -= 240;
    raster.vectorPoint(asteroids::detail::kStars[i][0], y, 7, .35f, .9f);
  }
  const int enemies = frame.enemyCount < kMaxEnemies ? frame.enemyCount : kMaxEnemies;
  for (int i = 0; i < enemies; ++i) detail::enemy(raster, frame.enemies[i]);
  detail::boss(raster, frame.boss);

  const int bullets = frame.enemyBulletCount < kMaxEnemyBullets ? frame.enemyBulletCount : kMaxEnemyBullets;
  for (int i = 0; i < bullets; ++i)
    raster.vectorPoint(119.5f + frame.bullets[i].x, 119.5f + frame.bullets[i].y, 2, 1, 3.1f);
  const int shots = frame.shotCount < kMaxShots ? frame.shotCount : kMaxShots;
  for (int i = 0; i < shots; ++i) {
    const float x = 119.5f + frame.shots[i].x, y = 119.5f + frame.shots[i].y;
    raster.vectorLine(x, y, x, y+5, 4, 1, 1.1f);
  }
  const int particles = frame.particleCount < kMaxParticles ? frame.particleCount : kMaxParticles;
  for (int i = 0; i < particles; ++i) {
    const ParticleFrame &p = frame.particles[i];
    const float x = 119.5f + p.x*.25f, y = 119.5f + p.y*.25f;
    raster.vectorLine(x, y, x-p.dx*.0625f, y-p.dy*.0625f, 5, p.alpha/255.0f, .8f);
  }
  if (!frame.gameOver) detail::player(raster, frame);

  char score[7];
  uint32_t value = frame.score > 999999 ? 999999 : frame.score;
  for (int i = 5; i >= 0; --i) { score[i] = static_cast<char>('0' + value % 10); value /= 10; }
  score[6] = 0;
  if (!frame.boss.stage) asteroids::detail::text(raster, score, 108, 20, 6);
  const int lives = frame.lives < 3 ? frame.lives : 3;
  for (int i = 0; i < lives && !frame.boss.stage; ++i)
    asteroids::detail::ship(raster, 110.5f+i*9, 34, -1.570796327f, .28f, 6, .7f);
  if (frame.gameOver) {
    asteroids::detail::text(raster, "GAME OVER", 102, 102, 3);
    asteroids::detail::text(raster, "FIRE TO RETRY", 94, 137, 6);
  } else if (frame.sensorPaused) {
    asteroids::detail::text(raster, "IMU PAUSED", 100, 147, 6);
  }
}

} } // namespace sand::bullethell
#endif
