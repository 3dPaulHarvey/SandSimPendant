#include "../Gravity_Sand/SandSimulation.h"
#include "../Gravity_Sand/Screensaver.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

using sand::Simulation;
using sand::render::Dot;
using sand::render::Shape;
using sand::saver::Controller;
using sand::saver::Effect;

// Match the production handoff's two owners: the simulation adopts physical
// circles, while the visual snapshot retains shape, rotation, morph and fades.
static Controller controller;
static Simulation simulation;
static Dot source[Controller::kCapacity], visualSnapshot[Controller::kCapacity];
static Simulation::SceneParticle seeds[Controller::kCapacity];
static int handoffs = 0;

static void sameVisual(const Dot &a, const Dot &b) {
  assert(a.x == b.x && a.y == b.y && a.vx == b.vx && a.vy == b.vy);
  assert(a.radius == b.radius && a.angle == b.angle && a.opacity == b.opacity);
  assert(a.shape == b.shape && a.color == b.color);
  for (int j = 0; j < 4; ++j) assert(a.shapeWeights[j] == b.shapeWeights[j]);
}

static void healthy() {
  for (int i = 0; i < simulation.particleCount(); ++i) {
    const auto &p = simulation.particle(i);
    const float radius = simulation.particleRadius(i);
    const float x = p.x - Simulation::kCenter, y = p.y - Simulation::kCenter;
    const float limit = Simulation::kCircleRadius - radius + .001f;
    assert(isfinite(p.x) && isfinite(p.y) && isfinite(p.vx) && isfinite(p.vy));
    assert(radius >= 1 && radius <= 25 && p.color <= 7);
    assert(x * x + y * y <= limit * limit);
    assert(p.vx * p.vx + p.vy * p.vy <= 1200.01f * 1200.01f);
  }
}

static void handoff(Effect effect, int initialCount, int frame) {
  const int count = controller.count();
  assert(count >= 1 && count <= Controller::kCapacity);
  for (int i = 0; i < count; ++i) {
    visualSnapshot[i] = controller.dot(i);
    const auto &dot = visualSnapshot[i];
    seeds[i] = {dot.x, dot.y, dot.vx, dot.vy, dot.radius * .5f, dot.color};
  }
  if (!simulation.adoptScene(seeds, count)) {
    fprintf(stderr, "Handoff rejected: effect=%s initialCount=%d frame=%d count=%d\n",
      sand::saver::effectId(effect), initialCount, frame, count);
    for (int i = 0; i < count; ++i) {
      const auto &p = seeds[i];
      const float x = p.x - Simulation::kCenter, y = p.y - Simulation::kCenter;
      const float wall = Simulation::kCircleRadius - p.radius;
      if (p.radius < 1 || p.radius > 25 || x * x + y * y > wall * wall + .01f)
        fprintf(stderr, "  dot %d radius=%.9g wallError=%.9g\n", i, p.radius, x*x+y*y-wall*wall);
    }
    assert(false);
  }
  ++handoffs;
  assert(simulation.particleCount() == count);
  for (int i = 0; i < count; ++i) {
    const auto &p = simulation.particle(i);
    const auto &input = seeds[i];
    assert(p.x == input.x && p.y == input.y && p.vx == input.vx && p.vy == input.vy);
    if (p.color != input.color || simulation.particleRadius(i) != input.radius)
      fprintf(stderr, "Adoption metadata changed: effect=%s initial=%d frame=%d dot=%d radius %.9g -> %.9g color %u -> %u\n",
        sand::saver::effectId(effect), initialCount, frame, i, input.radius, simulation.particleRadius(i),
        static_cast<unsigned>(input.color), static_cast<unsigned>(p.color));
    assert(p.color == input.color && simulation.particleRadius(i) == input.radius);
    sameVisual(controller.dot(i), visualSnapshot[i]);
  }
  healthy();
  for (int tick = 0; tick < 24; ++tick) {
    simulation.step(.4f, -.3f, 1.0f / 240);
    healthy();
  }
  for (int i = 0; i < count; ++i) {
    // Fluid motion cannot accidentally mutate the saver's retained visuals.
    sameVisual(controller.dot(i), visualSnapshot[i]);
    assert(simulation.particleRadius(i) == seeds[i].radius);
    assert(simulation.particle(i).color == seeds[i].color);
  }
}

static void seed(int count, int profile) {
  for (int i = 0; i < count; ++i) {
    const float a = i * 2.39996323f, distance = 82 * sqrtf((i + .5f) / count);
    source[i] = Dot(119.5f + distance * cosf(a), 119.5f + distance * sinf(a), i % 5,
                    cosf(a) * 70, sinf(a) * 70);
    source[i].radius = profile == 0 ? 2 : profile == 1 ? 50 :
      (i == 0 ? 2 : i == 1 ? 50 : 4 + i % 18);
    source[i].angle = i * .17f;
    source[i].opacity = .2f + (i % 5) * .2f;
    source[i].shape = static_cast<Shape>(i % 4);
    if (i % 7 == 0) {
      source[i].shapeWeights[0] = .4f;
      source[i].shapeWeights[3] = .6f;
    }
  }
}

int main() {
  const int counts[] = {3, 36, Controller::kCapacity};
  const int checkpoints[] = {0, 1, 18, 66, 73, 360, 960, 2100};
  for (int effect = 0; effect < static_cast<int>(Effect::Count); ++effect) {
    const Effect current = static_cast<Effect>(effect);
    for (int count : counts) for (int profile = count == 3 ? 0 : 2; profile <= 2; ++profile) {
      seed(count, profile);
      assert(controller.begin(source, count, 12, current, .6f, -.8f));
      for (int i = 0; i < count; ++i) sameVisual(controller.dot(i), source[i]);
      int checkpoint = 0;
      for (int frame = 0; frame <= 2100; ++frame) {
        if (frame > 0) controller.update(1.0f / 60, false);
        if (checkpoint < 8 && frame == checkpoints[checkpoint]) {
          handoff(current, count, frame); ++checkpoint;
        }
      }
      // All three complete koi wake into fluid without losing any dots.
      assert(controller.count() <= Controller::kCapacity);
      if (current == Effect::KoiTriplet) assert(controller.count() == 120);
      const int finalCount = controller.count();
      for (int i = 0; i < finalCount; ++i) visualSnapshot[i] = controller.dot(i);
      controller.stop(); controller.update(.05f);
      assert(!controller.active() && controller.count() == finalCount);
      for (int i = 0; i < finalCount; ++i) sameVisual(controller.dot(i), visualSnapshot[i]);
    }
    printf("  %s: low/high count, 2..50px visuals, transition and mature-scene wake passed\n",
      sand::saver::effectId(current));
  }
  printf("%d controller-to-fluid handoffs preserve complete geometry and visual metadata; physics remains bounded.\n", handoffs);
  printf("Static object sizes: Simulation=%zu bytes, Screensaver Controller=%zu bytes, Dot=%zu bytes.\n",
    sizeof(Simulation), sizeof(Controller), sizeof(Dot));
}
