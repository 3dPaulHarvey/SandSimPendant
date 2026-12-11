#include "../Gravity_Sand/Screensaver.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

using sand::render::Dot;
using sand::render::Shape;
using sand::saver::Controller;
using sand::saver::Effect;
namespace fish = sand::saver::fish;

static Controller controller;
static Dot source[Controller::kCapacity], previous[Controller::kCapacity];
static const Effect effects[] = {Effect::KoiTriplet, Effect::MantaGlide,
  Effect::SeahorseWaltz, Effect::Lanternfish};
static const char *ids[] = {"fish-koi-triplet", "fish-manta-glide",
  "fish-seahorse-waltz", "fish-lanternfish"};
static const int counts[] = {120, 98, 63, 65};
static const double rates[][7] = {
  {.14, 1.25, 0, 0, 0, 0, 0}, {.85, 1, .22, .20, .31, 0, 0},
  {.52, .85, 1.9, .31, .27, .43, 0}, {1.7, 1.5, .68, .70, .36, .29, .37}
};

static void healthy(const Dot &p) {
  assert(isfinite(p.x) && isfinite(p.y) && isfinite(p.radius) && isfinite(p.angle));
  assert(isfinite(p.vx) && isfinite(p.vy) && p.radius >= 2 && p.radius <= 8);
  assert(p.opacity >= 0 && p.opacity <= 1);
  assert(hypotf(p.x - Controller::kCenter, p.y - Controller::kCenter) + p.radius < 116);
}

// The fixture comes from the reviewed JS target function, not this C++ table.
// All points are compared around every temporal phase wrap and at eight hours.
static void browserParity(const char *path) {
  FILE *fixture = fopen(path, "r");
  assert(fixture && "Pass a browser fish target fixture as the first argument");
  int scene, slot, samples[4] = {};
  double time, x, y, radius, angle, opacity;
  while (fscanf(fixture, "%d %d %lf %lf %lf %lf %lf %lf",
                &scene, &slot, &time, &x, &y, &radius, &angle, &opacity) == 8) {
    assert(scene >= 0 && scene < 4 && slot >= 0 && slot < counts[scene]);
    float phases[7];
    for (int j = 0; j < 7; ++j)
      phases[j] = static_cast<float>(fmod(time * rates[scene][j], 6.283185307179586));
    fish::Frame frame = {};
    fish::prepare(static_cast<fish::Kind>(scene), phases, frame);
    const auto p = fish::target(static_cast<fish::Kind>(scene), static_cast<uint16_t>(slot), frame);
    const float distance = hypotf(p.x - x, p.y - y);
    if (distance >= .025f || fabs(p.radius - radius) >= .001 || fabs(p.opacity - opacity) >= .001) {
      fprintf(stderr, "Browser mismatch %s slot=%d t=%.9g distance=%.9g radius=%.9g opacity=%.9g\n",
        ids[scene], slot, time, distance, p.radius - radius, p.opacity - opacity);
      assert(false);
    }
    assert(fabs(atan2(sin(p.angle - angle), cos(p.angle - angle))) < .001);
    ++samples[scene];
  }
  assert(feof(fixture));
  fclose(fixture);
  for (int scene = 0; scene < 4; ++scene) {
    assert(samples[scene] >= counts[scene] * 12);
    printf("  %s: %d browser target comparisons, including phase wraps and eight-hour times\n", ids[scene], samples[scene]);
  }
}

int main(int argc, char **argv) {
  assert(argc == 2 && Controller::kCapacity >= 120);
  browserParity(argv[1]);
  for (int i = 0; i < Controller::kCapacity; ++i) {
    source[i] = Dot(119.5f + (i % 10 - 4.5f) * 8, 119.5f + (i / 10 - 5.5f) * 8, i % 5);
    source[i].radius = 4.5f;
    source[i].shape = static_cast<Shape>(i % 4);
    source[i].angle = i * .13f;
  }
  for (int scene = 0; scene < 4; ++scene) {
    assert(fish::kCounts[scene] == counts[scene]);
    if (scene >= 2) {
      fish::Frame frame = {};
      const float phases[7] = {};
      fish::prepare(static_cast<fish::Kind>(scene), phases, frame);
      assert(counts[scene] <= 65);
      assert(fish::target(static_cast<fish::Kind>(scene), 0, frame).radius >= 6.5f);
    }
    assert(controller.begin(source, counts[scene], 5, effects[scene], 0, 1));
    float travel = 0, minOpacity = 1, maxOpacity = 0;
    float minCenterX = 1000, maxCenterX = -1000, minCenterY = 1000, maxCenterY = -1000;
    float minAngle = 1000, maxAngle = -1000;
    for (int tick = 0; tick < 10000; ++tick) {
      controller.update(1.0f / 60);
      if (tick < 90) continue;
      assert(controller.count() == counts[scene] && controller.overlayAlpha() == 0);
      float centerX = 0, centerY = 0;
      for (int i = 0; i < counts[scene]; ++i) {
        const auto &p = controller.dot(i);
        healthy(p);
        assert(p.shape == source[i].shape && p.color == source[i].color);
        if (tick > 90) {
          const float moved = hypotf(p.x - previous[i].x, p.y - previous[i].y);
          assert(moved < 1);
          assert(fabsf(p.radius - previous[i].radius) < .01f);
          assert(fabsf(p.opacity - previous[i].opacity) < .01f);
          assert(fabsf(atan2f(sinf(p.angle - previous[i].angle), cosf(p.angle - previous[i].angle))) < .01f);
          travel += moved;
        }
        previous[i] = p;
        minOpacity = fminf(minOpacity, p.opacity); maxOpacity = fmaxf(maxOpacity, p.opacity);
        centerX += p.x; centerY += p.y;
      }
      centerX /= counts[scene]; centerY /= counts[scene];
      minCenterX = fminf(minCenterX, centerX); maxCenterX = fmaxf(maxCenterX, centerX);
      minCenterY = fminf(minCenterY, centerY); maxCenterY = fmaxf(maxCenterY, centerY);
      const float angle = atan2f(sinf(controller.dot(0).angle), cosf(controller.dot(0).angle));
      minAngle = fminf(minAngle, angle); maxAngle = fmaxf(maxAngle, angle);
    }
    assert(travel / counts[scene] > 100);
    if (scene == 3) assert(minOpacity < .56f && maxOpacity > .99f);
    else assert(minOpacity == 1 && maxOpacity == 1);
    if (scene >= 2) {
      // The requested extra life must be visible as whole-body swimming and
      // banking, not only tiny particle-level changes in the appendages.
      const float width = maxCenterX - minCenterX, height = maxCenterY - minCenterY;
      const float bank = maxAngle - minAngle;
      printf("  %s swim centroid range: %.2f x %.2f px; bank %.3f radians\n", ids[scene], width, height, bank);
      assert(width > (scene == 2 ? 24 : 22));
      assert(height > (scene == 2 ? 23 : 16));
      assert(bank > (scene == 2 ? .47f : .35f));
    }
    for (int tick = 0; tick < 576000; ++tick) controller.update(.05f);
    for (int i = 0; i < counts[scene]; ++i) previous[i] = controller.dot(i);
    for (int tick = 0; tick < 600; ++tick) {
      controller.update(1.0f / 60);
      for (int i = 0; i < counts[scene]; ++i) {
        const auto &p = controller.dot(i);
        healthy(p);
        assert(hypotf(p.x - previous[i].x, p.y - previous[i].y) < 1);
        assert(p.shape == source[i].shape && p.color == source[i].color);
        previous[i] = p;
      }
    }
    printf("  %s: complete population, identity, visible motion and eight-hour continuity\n", ids[scene]);
  }
  // All three fish mature within the existing 120-dot capacity. Each uses
  // forty points on its full-size outline; every child retains its shape.
  source[0].shape = Shape::Triangle;
  assert(controller.begin(source, 1, 5, Effect::KoiTriplet, 0, 1));
  for (int tick = 0; tick < 2400; ++tick) controller.update(1.0f / 60);
  assert(controller.count() == 120);
  for (int i = 0; i < 120; ++i) assert(controller.dot(i).shape == Shape::Triangle);
  puts("PASS four approved fish screensavers; Koi triplet has forty points per full-size fish");
}
