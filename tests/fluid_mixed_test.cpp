#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <limits>
#include <initializer_list>
#include "../Gravity_Sand/SandConfig.h"
#include "../Gravity_Sand/FluidVariation.h"
#include "../Gravity_Sand/FluidImpact.h"
// Inspect the actual spatial index rather than testing a duplicate search.
#define private public
#include "../Gravity_Sand/SandSimulation.h"
#undef private

using sand::Simulation;
using Seed = Simulation::SceneParticle;
static Seed dot(float dx, float dy, float radius, float vx = 0, float vy = 0, uint8_t color = 0) {
  return {Simulation::kCenter + dx, Simulation::kCenter + dy, vx, vy, radius, color};
}
static void healthy(const Simulation &sim) {
  for (int i = 0; i < sim.particleCount(); ++i) {
    const auto &p = sim.particle(i);
    const float r = sim.particleRadius(i), limit = Simulation::kCircleRadius - r;
    const float x = p.x - Simulation::kCenter, y = p.y - Simulation::kCenter;
    assert(isfinite(p.x) && isfinite(p.y) && isfinite(p.vx) && isfinite(p.vy));
    assert(r >= 1 && r <= 25);
    assert(x * x + y * y <= (limit + .001f) * (limit + .001f));
    assert(p.vx * p.vx + p.vy * p.vy < 1200.01f * 1200.01f);
  }
}
static void same(const Simulation &a, const Simulation &b) {
  assert(a.particleCount() == b.particleCount() && a.mixedSizes() == b.mixedSizes());
  assert(a.dotRadius() == b.dotRadius() && a.sizeScale() == b.sizeScale());
  for (int i = 0; i < a.particleCount(); ++i) {
    const auto &p = a.particle(i), &q = b.particle(i);
    assert(p.x == q.x && p.y == q.y && p.vx == q.vx && p.vy == q.vy && p.color == q.color);
    assert(a.particleRadius(i) == b.particleRadius(i));
  }
}

static void adoption() {
  Simulation sim;
  Seed scene[] = {dot(-25, -15, 1, 50, -25, 1), dot(-4, 10, 3, -10, 20, 2),
                  dot(20, 15, 8, 0, 0, 3), dot(35, -10, 11, 50, 40, 4)};
  assert(sim.adoptScene(scene, 4));
  assert(sim.particleCount() == 4 && sim.mixedSizes());
  assert(fabsf(sim.dotRadius() - sqrtf((1 + 9 + 64 + 121) / 4.0f)) < .00001f);
  for (int i = 0; i < 4; ++i) {
    assert(sim.particle(i).x == scene[i].x && sim.particle(i).y == scene[i].y);
    assert(sim.particle(i).vx == scene[i].vx && sim.particle(i).vy == scene[i].vy);
    assert(sim.particle(i).color == scene[i].color && sim.particleRadius(i) == scene[i].radius);
  }
  const Simulation before = sim;
  assert(!sim.adoptScene(nullptr, 4)); assert(!sim.adoptScene(scene, 0));
  assert(!sim.adoptScene(scene, 121)); same(sim, before);
  const Seed original = scene[2];
  scene[2].radius = .5f; assert(!sim.adoptScene(scene, 4)); same(sim, before); scene[2] = original;
  scene[2].radius = 26; assert(!sim.adoptScene(scene, 4)); same(sim, before); scene[2] = original;
  scene[2].x = 240; assert(!sim.adoptScene(scene, 4)); same(sim, before); scene[2] = original;
  scene[2].vx = 1201; assert(!sim.adoptScene(scene, 4)); same(sim, before); scene[2] = original;
  scene[2].color = 8; assert(!sim.adoptScene(scene, 4)); same(sim, before); scene[2] = original;
  scene[2].y = std::numeric_limits<float>::quiet_NaN();
  assert(!sim.adoptScene(scene, 4)); same(sim, before);
  const float rms = sim.dotRadius(); sim.reset(23);
  assert(!sim.mixedSizes());
  for (int i = 0; i < sim.particleCount(); ++i) assert(sim.particleRadius(i) == rms);
  healthy(sim);
  assert(sim.configure(2, 20, 1) && !sim.mixedSizes());
}

static void uniformPath() {
  Simulation original, adopted;
  assert(original.configure(2.2f, 16, 314159));
  Seed scene[16];
  for (int i = 0; i < 16; ++i) {
    const auto &p = original.particle(i);
    scene[i] = {p.x, p.y, p.vx, p.vy, original.dotRadius(), p.color};
  }
  assert(adopted.adoptScene(scene, 16));
  assert(!adopted.mixedSizes() && !adopted.variableSolver_);
  for (int tick = 0; tick < 240; ++tick) {
    original.step(.18f, .29f, 1.0f / 240);
    adopted.step(.18f, .29f, 1.0f / 240);
    same(original, adopted);
  }
}

static void neighbors() {
  Simulation sim;
  Seed scene[120];
  bool seen[120][120];
  for (int seed = 0; seed < 12; ++seed) {
    for (int i = 0; i < 120; ++i) {
      const float radius = 1 + ((i * 37 + seed * 17) % 101) / 10.0f;
      const float a = i * 2.39996323f + seed * .17f;
      const float r = 95 * sqrtf((i + .5f) / 120);
      scene[i] = dot(cosf(a) * r, sinf(a) * r, radius);
      for (int j = 0; j < 120; ++j) seen[i][j] = false;
    }
    assert(sim.adoptScene(scene, 120));
    sim.findMixedNeighbors();
    for (int p = 0; p < sim.pairCount_; ++p) {
      const int i = sim.pairs_[p].a, j = sim.pairs_[p].b;
      assert(j > i && !seen[i][j]); seen[i][j] = true;
    }
    for (int i = 0; i < 120; ++i) for (int j = i + 1; j < 120; ++j) {
      const float dx = scene[j].x - scene[i].x, dy = scene[j].y - scene[i].y;
      const float support = 3 * (scene[i].radius + scene[j].radius);
      assert(seen[i][j] == (dx * dx + dy * dy < support * support));
    }
  }
  // Uniform minimum radii need the mixed-capable bounded grid (not 41x41 bins).
  for (int i = 0; i < 120; ++i) scene[i].radius = 1;
  assert(sim.adoptScene(scene, 120));
  assert(!sim.mixedSizes() && sim.variableSolver_ && sim.bins_ <= sim.kMaxBins);
  sim.step(0, 1, .02f); healthy(sim);
}

static void wallsAndMomentum() {
  for (float radius : {1.0f, 2.5f, 11.0f, 25.0f}) {
    Simulation sim;
    Seed p = dot(117 - radius - .1f, 0, radius, 300);
    assert(sim.adoptScene(&p, 1)); sim.step(0, 0, .005f); healthy(sim);
    assert(sim.particle(0).vx < 0);
  }
  Simulation sim;
  Seed pair[] = {dot(-1, 0, 2), dot(1, 0, 6)};
  assert(sim.adoptScene(pair, 2));
  const float center = (pair[0].x * 4 + pair[1].x * 36) / 40;
  sim.step(0, 0, 1.0f / 240);
  const auto &a = sim.particle(0), &b = sim.particle(1);
  assert(pair[0].x - a.x > 8.8f * (b.x - pair[1].x));
  assert(fabsf((a.x * 4 + b.x * 36) / 40 - center) < .0001f);
  assert(fabsf(a.vx * 4 + b.vx * 36) < .1f);
  healthy(sim);
  Seed distant[] = {dot(-10, 0, 4), dot(10, 0, 8)};
  assert(sim.adoptScene(distant, 2)); sim.step(0, 0, 1.0f / 240);
  assert(sim.particle(0).x != distant[0].x); // Pressure acts beyond hard contact.
}

static void tinyFast() {
  for (int variant = 0; variant < 2; ++variant) {
    Simulation sim;
    Seed pair[] = {dot(-8, 0, 1, 1000), dot(8, 0, variant ? 2 : 1, -1000)};
    assert(sim.adoptScene(pair, 2)); sim.step(0, 0, .025f);
    assert(sim.particle(0).x < sim.particle(1).x); healthy(sim);
  }
}

static void longRun() {
  Simulation sim;
  Seed scene[120];
  for (int i = 0; i < 120; ++i) {
    const float a = i * 2.39996323f, r = 90 * sqrtf((i + .5f) / 120);
    scene[i] = dot(cosf(a) * r, sinf(a) * r, 1 + (i * 17 % 101) / 10.0f);
  }
  assert(sim.adoptScene(scene, 120));
  for (int tick = 0; tick < 7200; ++tick) {
    const float t = tick / 240.0f;
    sim.step(t < 12 ? sinf(t * .5f) * .7f : 0, t < 12 ? cosf(t * .5f) * .7f : 1, 1.0f / 240);
    if (tick % 120 == 0) healthy(sim);
  }
  for (int i = 0; i < 120; ++i) assert(sim.particleRadius(i) == scene[i].radius);
  healthy(sim);
}

int main() {
  adoption(); uniformPath(); neighbors(); wallsAndMomentum(); tinyFast(); longRun();
  printf("Mixed-radius adoption, unchanged uniform path, exact neighbors, walls, momentum, tiny fast contacts and 30s stress passed.\n");
}
