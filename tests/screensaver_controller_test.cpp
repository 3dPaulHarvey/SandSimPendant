#include "../Gravity_Sand/Screensaver.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

using sand::saver::Controller;
using sand::saver::Effect;
using sand::render::Dot;
using sand::render::Shape;

static Controller controller;
static Dot source[Controller::kCapacity];
struct VisualizerReference { float x, y, radius, angle, opacity; };
// Direct equations from the reviewed JavaScript: independent of the flash
// coefficient tables and cached trigonometry used by the device projection.
static VisualizerReference visualizerReference(Effect effect, int i, float t) {
  const float tau = 6.28318530718f;
  float x, y, radius, opacity = 1, roll = 0;
  if (effect == Effect::Jellyfish) {
    const float pulse = .92f + .08f * sinf(t * .85f);
    if (i < 36) {
      const int shell = i / 12;
      const float u = (i % 12) * tau * .5f / 11, r = (70 - shell * 13) * pulse;
      x = cosf(u) * r; y = -19 - sinf(u) * r * .67f + shell * 4;
      radius = 5.1f - shell * .35f;
    } else {
      const int n = i - 36, tendril = n / 12;
      const float u = (n % 12 + .5f) / 12;
      x = (tendril - 2.5f) * 18 * pulse + sinf(u * 8 - t * .9f + tendril * .65f) * 15 * u;
      y = -12 + 94 * u + cosf(t * .85f) * 3 * u;
      radius = 5.3f - 1.3f * u;
    }
    y += 5 * sinf(t * .31f); roll = .17f * sinf(t * .19f);
  } else if (effect == Effect::MagneticStorm) {
    const int line = i / 16;
    const float u = (i % 16 + .5f) / 16;
    x = (2 * u - 1) * 86;
    y = sinf(tau * .5f * u) * ((line - 3) * 21 + 15 * sinf(t * .43f + u * tau + line * .9f));
    y += 9 * sinf(t * .26f) * (2 * u - 1);
    const float pulse = .5f + .5f * sinf(u * tau - t * 1.1f + line);
    radius = 4.1f + .8f * pulse * pulse;
    roll = t * .14f + .20f * sinf(t * .22f);
  } else if (effect == Effect::LiquidMirror) {
    const int pair = i / 2, layer = pair / 12;
    const float u = (pair % 12 + .5f) / 12, side = i % 2 ? 1.0f : -1.0f;
    x = side * (5 + sinf(tau * .5f * u) * (18 + layer * 16 + 10 * sinf(2 * tau * u + t * .65f + layer * .55f)));
    y = -90 + 180 * u + 4 * sinf(t * .42f + u * tau);
    radius = 4 + .8f * (.5f + .5f * sinf(t * .65f - u * 5 + layer));
    roll = .10f * sinf(t * .17f);
  } else {
    const int arm = i / 12;
    const float u = (i % 12 + .5f) / 12;
    const float pulse = .5f + .5f * sinf(t * 1.2f - u * tau + arm * .4f);
    const float r = 11 + 91 * u + 5 * sinf(t * .9f - u * tau);
    const float angle = arm * tau / 10 + t * .08f + .7f * sinf(t * .27f + u * 2.3f) * u;
    x = cosf(angle) * r; y = sinf(angle) * r;
    radius = 3.1f + 2 * pulse * pulse; opacity = .48f + .52f * pulse;
  }
  return {x * cosf(roll) - y * sinf(roll), x * sinf(roll) + y * cosf(roll), radius, roll, opacity};
}
static void projected(float x, float y, float z, float yaw, float pitch, float roll,
                      float &screenX, float &screenY, float &depth) {
  const float side = x * cosf(yaw) + z * sinf(yaw);
  const float back = -x * sinf(yaw) + z * cosf(yaw);
  const float vertical = y * cosf(pitch) - back * sinf(pitch);
  depth = y * sinf(pitch) + back * cosf(pitch);
  screenX = side * cosf(roll) - vertical * sinf(roll);
  screenY = side * sinf(roll) + vertical * cosf(roll);
}
static void health() {
  assert(controller.count() >= 1 && controller.count() <= Controller::kCapacity);
  for (int i = 0; i < controller.count(); ++i) {
    const Dot &p = controller.dot(i);
    assert(isfinite(p.x) && isfinite(p.y) && isfinite(p.vx) && isfinite(p.vy));
    assert(p.vx * p.vx + p.vy * p.vy <= 1200.0f * 1200.0f);
    assert(isfinite(p.radius) && p.radius >= 2 && p.radius <= 50);
    assert(isfinite(p.angle) && p.opacity >= 0 && p.opacity <= 1.00001f);
    assert(sand::render::validShape(p.shape));
    const float x = p.x - 119.5f, y = p.y - 119.5f;
    const float limit = 117 - p.radius * .5f - .02f;
    assert(x * x + y * y <= limit * limit + .001f);
  }
}
int main() {
  for (int i = 0; i < Controller::kCapacity; ++i) {
    source[i] = Dot(119.5f + (i % 10 - 4.5f) * 8, 119.5f + (i / 10 - 5.5f) * 8, i % 5);
    source[i].radius = 4 + i % 18;
    source[i].shape = static_cast<Shape>(i % 4);
    source[i].angle = i * .13f;
  }
  for (int effect = 0; effect < static_cast<int>(Effect::Count); ++effect) {
    assert(controller.begin(source, 28, 12, static_cast<Effect>(effect), 1, 0));
    for (int i = 0; i < 28; ++i) {
      assert(controller.dot(i).x == source[i].x && controller.dot(i).y == source[i].y);
      assert(controller.dot(i).radius == source[i].radius && controller.dot(i).angle == source[i].angle);
      assert(controller.dot(i).shape == source[i].shape);
    }
    for (int frame = 0; frame < 2400; ++frame) {
      controller.update(1.0f / 60);
      assert(controller.effect() == static_cast<Effect>(effect));
      if (frame % 30 == 0) health();
    }
    health();
    assert(controller.count() <= Controller::kCapacity);
    for (int i = 0; i < 28; ++i) {
      if (static_cast<Effect>(effect) == Effect::Stack) assert(controller.dot(i).shape == Shape::Square);
      else {
        assert(controller.dot(i).shape == source[i].shape);
        assert(controller.dot(i).color == source[i].color);
      }
    }
    printf("  %s: bounded motion and shape preservation\n", sand::saver::effectId(static_cast<Effect>(effect)));
  }
  // Optical studies retain uniform foreground size/brightness where depth is
  // deliberately ambiguous. They also suppress the ambient collision rings.
  const Effect opticalEffects[] = {Effect::Wheel, Effect::Sphere, Effect::Cube, Effect::Weave, Effect::Pyramid};
  const int opticalCounts[] = {48, 72, 68, 98, 61};
  const float opticalRadii[] = {5.0f, 5.8f, 6.0f, 0, 6.6f};
  for (int effect = 0; effect < static_cast<int>(Effect::Count); ++effect)
    assert(sand::saver::isOptical(static_cast<Effect>(effect)) ==
      (effect >= static_cast<int>(Effect::Wheel) && effect <= static_cast<int>(Effect::Pyramid)));
  assert(!sand::saver::isOptical(Effect::Count));
  for (int scene = 0; scene < 5; ++scene) {
    assert(controller.begin(source, opticalCounts[scene], 12, opticalEffects[scene], 0, 1));
    for (int frame = 0; frame < 90; ++frame) controller.update(1.0f / 60);
    float cornerMinX = 1000, cornerMaxX = -1000;
    const float apexY = controller.dot(0).y;
    for (int frame = 0; frame < 1800; ++frame) {
      controller.update(1.0f / 60);
      assert(controller.count() == opticalCounts[scene] && controller.overlayAlpha() == 0);
      for (int i = 0; i < controller.count(); ++i) {
        const Dot &p = controller.dot(i);
        assert(p.opacity == 1);
        if (opticalEffects[scene] == Effect::Weave)
          assert(fabsf(p.radius - 7.8f) < .00001f || fabsf(p.radius - 7.0f) < .00001f);
        else assert(fabsf(p.radius - opticalRadii[scene]) < .00001f);
        if (opticalEffects[scene] == Effect::Wheel) {
          const float theta = i * 3.14159265359f / 48;
          const float x = p.x - 119.5f, y = p.y - 119.5f;
          assert(fabsf(x * sinf(theta) - y * cosf(theta)) < .001f);
          const float centerX = (controller.dot(0).x - 119.5f) * .5f;
          const float centerY = (controller.dot(24).y - 119.5f) * .5f;
          assert(fabsf((x - centerX) * (x - centerX) + (y - centerY) * (y - centerY) - 49 * 49) < .02f);
        }
        if (opticalEffects[scene] == Effect::Sphere)
          assert(fabsf(p.y - (119.5f + 88 * (-1 + 2 * (i + .5f) / 72))) < .0001f);
      }
      if (opticalEffects[scene] == Effect::Pyramid) {
        assert(fabsf(controller.dot(0).x - 119.5f) < .0001f && fabsf(controller.dot(0).y - apexY) < .0001f);
        const float x = controller.dot(1).x - 119.5f;
        cornerMinX = fminf(cornerMinX, x); cornerMaxX = fmaxf(cornerMaxX, x);
      }
      if (frame % 30 == 0) health();
    }
    if (opticalEffects[scene] == Effect::Pyramid) assert(cornerMinX < -80 && cornerMaxX > 80);
  }
  // The cube completes slow full turns, rather than oscillating around one
  // face. The analytic projection also locks firmware to the browser's rate.
  assert(controller.begin(source, 68, 12, Effect::Cube, 0, 1));
  float cubeMinX = 1000, cubeMaxX = -1000;
  for (int frame = 0; frame < 3000; ++frame) {
    controller.update(1.0f / 60);
    if (frame < 90) continue; // Entry morph must finish before comparing.
    const float time = static_cast<float>(controller.elapsed());
    const float yaw = .58f + time * .14f;
    const float expectedX = 119.5f - 44 * (cosf(yaw) + sinf(yaw));
    assert(fabsf(controller.dot(0).x - expectedX) < .02f);
    const float x = controller.dot(0).x - 119.5f;
    cubeMinX = fminf(cubeMinX, x); cubeMaxX = fmaxf(cubeMaxX, x);
    if (frame % 60 == 0) health();
  }
  assert(cubeMinX < -61 && cubeMaxX > 61);
  // The weave now has traveling bends, not only a near-static global drift.
  // Compare the cached wave projection with independent browser equations.
  assert(controller.begin(source, 98, 12, Effect::Weave, 0, 1));
  Dot weaveAtTwo[98];
  for (int frame = 0; frame < 10000; ++frame) {
    controller.update(1.0f / 60);
    if (frame == 119)
      for (int i = 0; i < 98; ++i) weaveAtTwo[i] = controller.dot(i);
    if (frame == 359) {
      float travel = 0; int visiblyMoving = 0;
      for (int i = 0; i < 98; ++i) {
        const float distance = hypotf(controller.dot(i).x - weaveAtTwo[i].x,
                                     controller.dot(i).y - weaveAtTwo[i].y);
        travel += distance; if (distance > 6) ++visiblyMoving;
      }
      assert(travel / 98 > 7 && visiblyMoving > 60);
    }
    if (frame < 90 || frame % 31) continue;
    const float t = static_cast<float>(controller.elapsed());
    const float scale = .94f + .025f * sinf(t * .52f), roll = .12f * sinf(t * .35f);
    assert(controller.count() == 98 && controller.overlayAlpha() == 0);
    for (int slot = 0; slot < 98; ++slot) {
      const auto &base = sand::saver::optics::kWeave[slot];
      const float x = base.x * scale + 6 * sinf(t * .70f + base.y * .035f);
      const float y = base.y * scale + 4 * sinf(t * .53f + base.x * .035f);
      const Dot &p = controller.dot(slot);
      assert(fabsf(p.x - Controller::kCenter - (x * cosf(roll) - y * sinf(roll))) < .06f);
      assert(fabsf(p.y - Controller::kCenter - (x * sinf(roll) + y * cosf(roll))) < .06f);
      const float angleError = p.angle - (base.angle + roll);
      assert(fabsf(atan2f(sinf(angleError), cosf(angleError))) < .002f);
      assert(p.radius == base.radius && p.opacity == 1);
      assert(p.shape == source[slot].shape && p.color == source[slot].color);
      assert(hypotf(p.x - Controller::kCenter, p.y - Controller::kCenter) + p.radius < 114);
    }
    health();
  }
  for (int frame = 0; frame < 576000; ++frame) controller.update(.05f);
  for (int i = 0; i < 98; ++i) weaveAtTwo[i] = controller.dot(i);
  for (int frame = 0; frame < 600; ++frame) {
    controller.update(1.0f / 60);
    for (int i = 0; i < 98; ++i) {
      const Dot &p = controller.dot(i);
      assert(hypotf(p.x - weaveAtTwo[i].x, p.y - weaveAtTwo[i].y) < .35f);
      const float delta = p.angle - weaveAtTwo[i].angle;
      assert(fabsf(atan2f(sinf(delta), cosf(delta))) < .002f);
      weaveAtTwo[i] = p;
    }
    if (frame % 30 == 0) health();
  }
  puts("  flowing weave: visible travel, browser parity, unchanged identity and eight-hour smoothness");
  // Approved geometry uses the browser's original analytic motion, now at
  // 120% scale. Sample every dot across all phase wraps; projection tables
  // and cached matrices must agree with independent direct trigonometry.
  const Effect geometryEffects[] = {Effect::Gyroscope, Effect::TorusKnot};
  const int geometryCounts[] = {96, 108};
  for (int scene = 0; scene < 2; ++scene) {
    const Effect effect = geometryEffects[scene];
    assert(sand::saver::isGeometric(effect) && !sand::saver::isOptical(effect));
    assert(controller.begin(source, geometryCounts[scene], 12, effect, 0, 1));
    float farthest = 0, smallestDot = 100, largestDot = 0;
    for (int frame = 0; frame < 10000; ++frame) {
      controller.update(1.0f / 60);
      if (frame < 90 || frame % 31) continue;
      const float t = static_cast<float>(controller.elapsed());
      assert(controller.count() == geometryCounts[scene] && controller.overlayAlpha() == 0);
      for (int slot = 0; slot < controller.count(); ++slot) {
        float x, y, depth;
        if (scene == 0) {
          const int ring = slot / 32;
          const float u = (slot % 32) * 6.28318530718f / 32 + t * .10f;
          const float radius = (87 - ring * 17) * 1.2f;
          projected(radius * cosf(u), radius * sinf(u), 0,
            ring * .7f + t * (.09f + ring * .045f),
            .35f + ring * .7f + t * (ring == 1 ? -.12f : .08f), ring * .28f, x, y, depth);
        } else {
          const float u = slot * 6.28318530718f / 108;
          const float r = (53 + 22 * cosf(3 * u)) * 1.2f;
          projected(r * cosf(2 * u), r * sinf(2 * u), 26.4f * sinf(3 * u),
            .35f + t * .14f, .70f + .16f * sinf(t * .09f), t * .045f, x, y, depth);
        }
        const Dot &p = controller.dot(slot);
        assert(fabsf(p.x - Controller::kCenter - x) < .12f);
        assert(fabsf(p.y - Controller::kCenter - y) < .12f);
        assert(fabsf(p.radius - (scene == 0 ? 5.1f : 5.0f + .8f * depth / 96)) < .002f);
        assert(p.opacity == 1 && p.shape == source[slot].shape && p.color == source[slot].color);
        farthest = fmaxf(farthest, hypotf(x, y));
        smallestDot = fminf(smallestDot, p.radius); largestDot = fmaxf(largestDot, p.radius);
      }
      health();
    }
    assert(farthest > (scene == 0 ? 104.3f : 89.8f));
    if (scene == 1) assert(smallestDot < 4.5f && largestDot > 5.5f);
    // After eight hours the bounded clocks still produce smooth, contained
    // motion. Check every dot rather than only the first knot/ring sample.
    for (int frame = 0; frame < 576000; ++frame) controller.update(.05f);
    Dot previous[108];
    for (int i = 0; i < controller.count(); ++i) previous[i] = controller.dot(i);
    for (int frame = 0; frame < 600; ++frame) {
      controller.update(1.0f / 60);
      for (int i = 0; i < controller.count(); ++i) {
        const Dot &p = controller.dot(i);
        assert(hypotf(p.x - previous[i].x, p.y - previous[i].y) < 1);
        previous[i] = p;
      }
      if (frame % 30 == 0) health();
    }
  }
  assert(!sand::saver::isGeometric(Effect::Count));
  // Four approved visualizers are part of the device's random catalog. Their
  // cached projections must reproduce all reviewed motion, including opacity.
  const Effect visualizerEffects[] = {Effect::Jellyfish, Effect::MagneticStorm, Effect::LiquidMirror, Effect::Supernova};
  const int visualizerCounts[] = {108, 112, 120, 120};
  assert(static_cast<int>(Effect::Count) == 29);
  for (int scene = 0; scene < 4; ++scene) {
    const Effect effect = visualizerEffects[scene];
    assert(sand::saver::isVisualizer(effect));
    assert(!sand::saver::isOptical(effect) && !sand::saver::isGeometric(effect));
    assert(controller.begin(source, visualizerCounts[scene], 12, effect, 0, 1));
    Dot previous[120];
    float minOpacity = 1, maxOpacity = 0;
    for (int frame = 0; frame < 10000; ++frame) {
      controller.update(1.0f / 60);
      if (frame == 119)
        for (int i = 0; i < controller.count(); ++i) previous[i] = controller.dot(i);
      if (frame == 359) {
        float travel = 0;
        for (int i = 0; i < controller.count(); ++i)
          travel += hypotf(controller.dot(i).x - previous[i].x, controller.dot(i).y - previous[i].y);
        assert(travel / controller.count() > 4);
      }
      if (frame < 90 || frame % 31) continue;
      assert(controller.count() == visualizerCounts[scene] && controller.overlayAlpha() == 0);
      for (int i = 0; i < controller.count(); ++i) {
        const auto reference = visualizerReference(effect, i, static_cast<float>(controller.elapsed()));
        const Dot &p = controller.dot(i);
        assert(fabsf(p.x - Controller::kCenter - reference.x) < .2f);
        assert(fabsf(p.y - Controller::kCenter - reference.y) < .2f);
        assert(fabsf(p.radius - reference.radius) < .004f);
        assert(fabsf(p.opacity - reference.opacity) < .005f);
        const float angle = p.angle - reference.angle;
        assert(fabsf(atan2f(sinf(angle), cosf(angle))) < .005f);
        assert(p.shape == source[i].shape && p.color == source[i].color);
        assert(hypotf(p.x - Controller::kCenter, p.y - Controller::kCenter) + p.radius < 115);
        minOpacity = fminf(minOpacity, p.opacity); maxOpacity = fmaxf(maxOpacity, p.opacity);
      }
      health();
    }
    if (effect == Effect::Supernova) assert(minOpacity < .49f && maxOpacity > .99f);
    else assert(minOpacity == 1 && maxOpacity == 1);
    for (int frame = 0; frame < 576000; ++frame) controller.update(.05f);
    for (int i = 0; i < controller.count(); ++i) previous[i] = controller.dot(i);
    for (int frame = 0; frame < 600; ++frame) {
      controller.update(1.0f / 60);
      for (int i = 0; i < controller.count(); ++i) {
        const Dot &p = controller.dot(i);
        assert(hypotf(p.x - previous[i].x, p.y - previous[i].y) < 1.6f);
        assert(fabsf(p.radius - previous[i].radius) < .06f);
        assert(fabsf(p.opacity - previous[i].opacity) < .02f);
        const float angle = p.angle - previous[i].angle;
        assert(fabsf(atan2f(sinf(angle), cosf(angle))) < .01f);
        assert(hypotf(p.x - Controller::kCenter, p.y - Controller::kCenter) + p.radius < 115);
        previous[i] = p;
      }
      if (frame % 30 == 0) health();
    }
    printf("  %s: browser parity, full footprint, visible motion and eight-hour continuity\n", sand::saver::effectId(effect));
  }
  assert(!sand::saver::isVisualizer(Effect::Count));
  // All existing dots can enter; reductions happen gradually, not on begin.
  assert(controller.begin(source, Controller::kCapacity, 12, Effect::Spiral, 0, 1));
  assert(controller.count() == Controller::kCapacity);
  for (int frame = 0; frame < 1800; ++frame) controller.update(1.0f / 60, false);
  health(); assert(controller.count() == 44);
  const Dot before = controller.dot(0);
  controller.setEffect(Effect::Ocean);
  assert(controller.dot(0).x == before.x && controller.dot(0).y == before.y);
  assert(controller.dot(0).radius == before.radius && controller.dot(0).angle == before.angle);
  for (int frame = 0; frame < 1000; ++frame) controller.update(1.0f / 60, true);
  assert(controller.effect() == Effect::Ocean); // Even a legacy opt-in no longer cycles.
  health();
  // A single centered five-point outline has five outer and five inner corners.
  assert(controller.begin(source, 40, 12, Effect::Constellation, 0, 1));
  for (int frame = 0; frame < 300; ++frame) controller.update(1.0f / 60);
  float centroidX = 0, centroidY = 0;
  for (int i = 0; i < 40; ++i) {
    const Dot &p = controller.dot(i);
    const float x = p.x - 119.5f, y = p.y - 119.5f;
    centroidX += x; centroidY += y;
    if (i % 8 == 0) assert(x * x + y * y > 85 * 85);
    if (i % 8 == 4) assert(x * x + y * y < 45 * 45);
  }
  assert(fabsf(centroidX) < .01f && fabsf(centroidY) < .01f);
  // Keep a scene running for eight simulated hours, then check a whole recycle.
  assert(controller.begin(source, 45, 12, Effect::Breakers, 1, 0));
  for (int frame = 0; frame < 576000; ++frame) controller.update(.05f);
  assert(controller.effect() == Effect::Breakers && controller.elapsed() > 28799);
  health();
  bool sawLeftFade = false, sawRightFade = false, sawBrightWave = false, sawInvisibleRecycle = false;
  Dot previousWave = controller.dot(0);
  for (int frame = 0; frame < 900; ++frame) {
    controller.update(1.0f / 60);
    const Dot &p = controller.dot(0);
    if (p.x < 35 && p.opacity < .03f) sawLeftFade = true;
    if (p.x > 205 && p.opacity < .03f) sawRightFade = true;
    if (p.opacity > .8f && p.x > 65 && p.x < 175) sawBrightWave = true;
    if (previousWave.x - p.x > 100) {
      assert(previousWave.opacity < .03f && p.opacity < .03f);
      sawInvisibleRecycle = true;
    } else if (p.opacity > .2f && previousWave.opacity > .2f) assert(p.x >= previousWave.x);
    previousWave = p;
  }
  assert(sawLeftFade && sawRightFade && sawBrightWave && sawInvisibleRecycle);
  // Fractional shape rotations stay smooth when their position clocks wrap.
  const Effect rotating[] = {Effect::Ocean, Effect::Ribbons, Effect::Helix};
  for (Effect effect : rotating) {
    assert(controller.begin(source, 28, 12, effect, 0, 1));
    for (int frame = 0; frame < 90; ++frame) controller.update(1.0f / 60);
    float previousAngle = controller.dot(0).angle;
    for (int frame = 0; frame < 1800; ++frame) {
      controller.update(1.0f / 60);
      const float angle = controller.dot(0).angle;
      assert(fabsf(atan2f(sinf(angle - previousAngle), cosf(angle - previousAngle))) < .02f);
      previousAngle = angle;
    }
  }
  // A huge original shape eases down within the supported raster capacity.
  source[0].radius = 50;
  assert(controller.begin(source, 28, 12, Effect::Tunnel, 0, 1));
  assert(controller.dot(0).radius == 50);
  for (int frame = 0; frame < 80; ++frame) controller.update(1.0f / 60, false);
  health(); assert(controller.dot(0).radius <= 22);
  // Initial exact morph weights survive ordinary scene entry and retarget.
  source[0].radius = 12; source[0].shapeWeights[0] = .4f; source[0].shapeWeights[3] = .6f;
  assert(controller.begin(source, 28, 12, Effect::Ocean, 0, 1));
  controller.update(.01f, false);
  assert(controller.dot(0).shapeWeights[0] == .4f && controller.dot(0).shapeWeights[3] == .6f);
  bool sawOverlay = false, sawOff = false;
  for (int frame = 0; frame < 720; ++frame) {
    controller.update(1.0f / 60, false);
    if (controller.overlayAlpha()) sawOverlay = true; else sawOff = true;
  }
  assert(sawOverlay && sawOff);
  controller.stop(); assert(!controller.active());
  // Square input and every square born later stay square in all scenes.
  source[0] = Dot(119.5f, 119.5f, 4);
  source[0].shape = Shape::Square; source[0].radius = 12;
  for (int effect = 0; effect < static_cast<int>(Effect::Count); ++effect) {
    assert(controller.begin(source, 1, 12, static_cast<Effect>(effect), 0, 1));
    for (int frame = 0; frame < 480; ++frame) controller.update(1.0f / 60, false);
    health(); assert(controller.count() > 8);
    for (int i = 0; i < controller.count(); ++i) assert(controller.dot(i).shape == Shape::Square);
  }
  // New colors are seeded independently of parents, not rerolled each frame.
  uint8_t expectedColors[44];
  unsigned seenColors = 0;
  controller.setRandomSeed(0x12345678u);
  assert(controller.begin(source, 1, 12, Effect::Spiral, 0, 1));
  for (int frame = 0; frame < 780; ++frame) controller.update(1.0f / 60, false);
  assert(controller.count() == 44 && controller.dot(0).color == source[0].color);
  for (int i = 0; i < 44; ++i) {
    expectedColors[i] = controller.dot(i).color;
    assert(expectedColors[i] < 5);
    if (i) seenColors |= 1u << expectedColors[i];
  }
  assert(seenColors == 31u);
  controller.setRandomSeed(0x12345678u);
  assert(controller.begin(source, 1, 12, Effect::Spiral, 0, 1));
  for (int frame = 0; frame < 260; ++frame) controller.update(.05f, false);
  assert(controller.count() == 44);
  for (int i = 0; i < 44; ++i) assert(controller.dot(i).color == expectedColors[i]);
  controller.setRandomSeed(17);
  assert(controller.begin(source, 1, 12, Effect::Spiral, 0, 1));
  for (int frame = 0; frame < 260; ++frame) controller.update(.05f, false);
  bool differentSeedChangesColors = false;
  for (int i = 1; i < 44; ++i)
    if (controller.dot(i).color != expectedColors[i]) differentSeedChangesColors = true;
  assert(differentSeedChangesColors);
  // Automatic selection is seeded, covers the complete catalog, and only draws
  // a candidate: forcing a scene remains a separate caller decision.
  Effect expectedEffects[256];
  unsigned seenEffects = 0;
  controller.setRandomSeed(0x87654321u);
  const Effect runningEffect = controller.effect();
  const Dot runningDot = controller.dot(0);
  for (int i = 0; i < 256; ++i) {
    const Effect selected = controller.randomEffect();
    assert(sand::saver::validEffect(selected));
    expectedEffects[i] = selected;
    seenEffects |= 1u << static_cast<unsigned>(selected);
  }
  assert(seenEffects == (1u << static_cast<unsigned>(Effect::Count)) - 1);
  assert(controller.effect() == runningEffect && controller.dot(0).x == runningDot.x && controller.dot(0).y == runningDot.y);
  controller.setRandomSeed(0x87654321u);
  for (int i = 0; i < 256; ++i) assert(controller.randomEffect() == expectedEffects[i]);
  printf("Screensaver controller: %d scenes, approved 120%% geometry/browser parity, optical geometry and full cube/pyramid spin, continuity, mixed sizes, square inheritance, seeded colors/random scenes, eight-hour looping and invisible wave recycle passed.\n",
         static_cast<int>(Effect::Count));
}
