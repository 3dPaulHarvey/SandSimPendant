#include "../Gravity_Sand/FluidMorphControl.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

using sand::render::MorphControl;
using sand::render::Shape;

int main() {
  unsigned cases = 0;
  for (unsigned from = 0; from < 4; ++from) {
    for (unsigned to = 0; to < 4; ++to) {
      if (from == to) continue;
      for (unsigned odd = 0; odd < 4; ++odd) {
        if (odd == from) continue;
        MorphControl control;
        assert(control.start(static_cast<Shape>(from), static_cast<Shape>(odd),
                             static_cast<Shape>(to), 100));
        assert(control.frame().oddTo != control.frame().to);
        assert(control.frame().oddTo != control.frame().oddFrom);
        assert(control.frame().progress == 0);
        assert(!control.start(static_cast<Shape>(from), static_cast<Shape>(odd),
                              static_cast<Shape>(to), 200)); // Same target is not a new morph.
        uint16_t previous = 0;
        for (uint32_t time = 100; time < 700; time += 13) {
          assert(!control.update(time));
          assert(control.active());
          assert(control.frame().progress >= previous);
          previous = control.frame().progress;
        }
        assert(control.update(700));
        assert(!control.active() && control.frame().progress == 65535);
        assert(!control.update(701));
        assert(control.frame().to == static_cast<Shape>(to));
        ++cases;
      }
    }
  }
  MorphControl control;
  assert(!control.start(Shape::Circle, Shape::Star, Shape::Circle, 0));
  assert(!control.start(Shape::Circle, Shape::Circle, Shape::Star, 0));
  assert(!control.start(Shape::Count, Shape::Star, Shape::Square, 0));
  assert(!control.start(Shape::Circle, Shape::Count, Shape::Square, 0));
  assert(!control.start(Shape::Circle, Shape::Star, Shape::Count, 0));
  const uint32_t start = UINT32_MAX - 200;
  assert(control.start(Shape::Circle, Shape::Star, Shape::Square, start));
  assert(!control.update(start + 300));
  assert(control.frame().progress >= 32767 && control.frame().progress <= 32768);
  assert(control.update(start + 600));
  assert(control.start(Shape::Square, Shape::Triangle, Shape::Star, 1000));
  control.cancel();
  assert(!control.active() && !control.update(1700));
  assert(control.start(Shape::Triangle, Shape::Star, Shape::Circle, 2000));
  assert(control.update(10000)); // A delayed frame completes once, without backlog.
  printf("Morph timing passed: %u main/odd transitions, reentry, cancel, and timer wrap.\n", cases);
}
