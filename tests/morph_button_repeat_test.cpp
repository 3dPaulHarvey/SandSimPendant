#include "../shared/PendantButtons.h"
#include "../Gravity_Sand/FluidMorphControl.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

using sand::render::MorphControl;
using sand::render::Shape;

static void continuousRetargets() {
  MorphControl morph;
  assert(morph.start(Shape::Circle, Shape::Star, Shape::Triangle, 100));
  uint32_t now = 100;
  for (int i = 0; i < 1000; ++i) {
    now += 55;
    assert(!morph.update(now));
    float before[4], oddBefore[4], after[4], oddAfter[4];
    sand::render::captureMorphWeights(morph.frame(), before, oddBefore);
    const Shape target = static_cast<Shape>((static_cast<unsigned>(morph.frame().to) + 1) % 4);
    assert(morph.start(Shape::Circle, Shape::Star, target, now));
    assert(morph.frame().blendedSource && morph.frame().progress == 0);
    assert(morph.frame().from == Shape::Circle && morph.frame().oddFrom == Shape::Star);
    assert(morph.frame().to != morph.frame().oddTo);
    sand::render::captureMorphWeights(morph.frame(), after, oddAfter);
    float total = 0, oddTotal = 0;
    for (int j = 0; j < 4; ++j) {
      assert(fabsf(before[j] - after[j]) < 0.000001f);
      assert(fabsf(oddBefore[j] - oddAfter[j]) < 0.000001f);
      assert(isfinite(after[j]) && after[j] >= 0 && after[j] <= 1);
      assert(isfinite(oddAfter[j]) && oddAfter[j] >= 0 && oddAfter[j] <= 1);
      total += after[j]; oddTotal += oddAfter[j];
    }
    assert(fabsf(total - 1) < 0.00001f && fabsf(oddTotal - 1) < 0.00001f);
  }
  assert(!morph.update(now + 599));
  assert(morph.update(now + 600));
  assert(!morph.update(now + 601));
  morph.cancel();
  assert(!morph.active() && !morph.frame().blendedSource);
}

static void heldButtonSpam(uint32_t base) {
  input::PendantButtons buttons;
  MorphControl morph;
  unsigned explosions = 0, randomizations = 0, morphs = 0;
  const Shape source = Shape::Circle, oddSource = Shape::Star;
  Shape lastTarget = source;
  auto sample = [&](bool primary, bool secondary, uint32_t time) {
    const input::PendantButtonActions actions = buttons.update(primary, secondary, base + time);
    explosions += actions.explode;
    randomizations += actions.randomize;
    if (actions.morph) {
      const Shape previous = morph.active() ? morph.frame().to : source;
      lastTarget = static_cast<Shape>((static_cast<unsigned>(previous) + 1) % 4);
      assert(morph.start(source, oddSource, lastTarget, base + time));
      ++morphs;
    }
  };
  sample(false, false, 0);
  sample(true, false, 10);
  sample(true, false, 35);
  for (unsigned tap = 0; tap < 12; ++tap) {
    const uint32_t time = 40 + tap * 70;
    sample(true, true, time);
    sample(true, true, time + 25);
    assert(!morph.update(base + time + 25));
    sample(true, false, time + 30);
    sample(true, false, time + 55);
  }
  assert(explosions == 1 && morphs == 12 && randomizations == 0);
  assert(lastTarget == source); // Taps4/8/12 legitimately retarget to the original shape.
  sample(false, false, 900);
  sample(false, false, 925);
  assert(explosions == 1 && morphs == 12 && randomizations == 0);
  const uint32_t finalPress = base + 40 + 11 * 70 + 25;
  assert(!morph.update(finalPress + 599));
  assert(morph.update(finalPress + 600));
  assert(morph.frame().to == lastTarget && morph.frame().oddTo != lastTarget);
}

int main() {
  continuousRetargets();
  heldButtonSpam(0);
  heldButtonSpam(UINT32_MAX - 500);
  puts("Rapid morphs:1000continuous retargets;12held-modifier taps accept12morphs,1explosion,0randomizations; timer wrap passes.");
}
