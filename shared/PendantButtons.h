#ifndef SIMCIRCLE_PENDANT_BUTTONS_H
#define SIMCIRCLE_PENDANT_BUTTONS_H

#include "ButtonInput.h"

namespace input {

struct PendantButtonActions {
  bool explode, randomize, morph;

  PendantButtonActions(bool explode = false, bool randomize = false, bool morph = false)
      : explode(explode), randomize(randomize), morph(morph) {}
};

// Explode keeps its immediate press action. While that accepted press remains
// held, a new Randomize press becomes Morph. Releasing either button is silent.
class PendantButtons {
 public:
  explicit PendantButtons(uint32_t debounceMs = 25)
      : explosion_(debounceMs), randomize_(debounceMs) {}

  PendantButtonActions update(bool explodeDown, bool randomizeDown, uint32_t nowMs) {
    // Debounce both first, so simultaneous press/release edges use one snapshot.
    const bool explode = explosion_.update(explodeDown, nowMs);
    const bool secondary = randomize_.update(randomizeDown, nowMs);
    const bool morph = secondary && explosion_.held();
    return PendantButtonActions(explode, secondary && !morph, morph);
  }

  bool explosionHeld() const { return explosion_.held(); }
  bool randomizeHeld() const { return randomize_.held(); }
  void reset() { explosion_.reset(); randomize_.reset(); }

 private:
  ButtonInput explosion_, randomize_;
};

}  // namespace input

#endif
