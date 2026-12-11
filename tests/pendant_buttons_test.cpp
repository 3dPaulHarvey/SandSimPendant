#include <assert.h>
#include <stdint.h>
#include <stdio.h>

#include "../shared/PendantButtons.h"

enum Action { None = 0, Explode = 1, Randomize = 2, Morph = 4 };

static void expect(input::PendantButtons &buttons, bool explodeDown, bool randomizeDown,
                   uint32_t now, int expected) {
  const input::PendantButtonActions action = buttons.update(explodeDown, randomizeDown, now);
  const int actual = (action.explode ? Explode : 0) |
                     (action.randomize ? Randomize : 0) | (action.morph ? Morph : 0);
  assert(actual == expected);
  assert(!(action.randomize && action.morph));
}

static void independentPressesAndReleases() {
  input::PendantButtons buttons;
  expect(buttons, false, false, 0, None);
  expect(buttons, true, false, 10, None);
  expect(buttons, true, false, 34, None);
  expect(buttons, true, false, 35, Explode);
  assert(buttons.explosionHeld());
  expect(buttons, true, false, 1000, None);
  expect(buttons, false, false, 1010, None);
  expect(buttons, false, false, 1035, None);
  assert(!buttons.explosionHeld());
  expect(buttons, false, true, 1040, None);
  expect(buttons, false, true, 1065, Randomize);
  assert(buttons.randomizeHeld());
  expect(buttons, false, true, 2000, None);
  expect(buttons, false, false, 2010, None);
  expect(buttons, false, false, 2035, None);
  assert(!buttons.randomizeHeld());
}

static void orderedComboAndRepeatedSecondary() {
  input::PendantButtons buttons;
  expect(buttons, false, false, 0, None);
  expect(buttons, true, false, 10, None);
  expect(buttons, true, false, 35, Explode);
  expect(buttons, true, true, 40, None);
  expect(buttons, true, true, 65, Morph);
  expect(buttons, true, true, 1000, None);
  // Brief secondary release bounce cannot create another morph.
  expect(buttons, true, false, 1010, None);
  expect(buttons, true, true, 1020, None);
  expect(buttons, true, true, 1050, None);
  expect(buttons, true, false, 1060, None);
  expect(buttons, true, false, 1085, None);
  expect(buttons, true, true, 1090, None);
  expect(buttons, true, true, 1115, Morph);
  // Primary-first release must not turn the still-held secondary into randomize.
  expect(buttons, false, true, 1120, None);
  expect(buttons, false, true, 1145, None);
  expect(buttons, false, false, 1150, None);
  expect(buttons, false, false, 1175, None);
  expect(buttons, false, true, 1180, None);
  expect(buttons, false, true, 1205, Randomize);
}

static void reverseOrderAndSimultaneousEdges() {
  input::PendantButtons buttons;
  expect(buttons, false, false, 0, None);
  expect(buttons, false, true, 10, None);
  expect(buttons, false, true, 35, Randomize);
  expect(buttons, true, true, 40, None);
  expect(buttons, true, true, 65, Explode);
  expect(buttons, true, true, 500, None);
  expect(buttons, false, false, 510, None);
  expect(buttons, false, false, 535, None);
  // When both new presses settle together, Explode still fires and Randomize
  // sees the newly accepted modifier. The randomize action is suppressed.
  expect(buttons, true, true, 540, None);
  expect(buttons, true, true, 565, Explode | Morph);
  expect(buttons, true, false, 570, None);
  expect(buttons, true, false, 595, None);
  expect(buttons, false, false, 600, None);
  expect(buttons, false, false, 625, None);
  // A debounced release and secondary press in the same update are randomize.
  expect(buttons, true, false, 630, None);
  expect(buttons, true, false, 655, Explode);
  expect(buttons, false, true, 660, None);
  expect(buttons, false, true, 685, Randomize);
}

static void bootHeldAndReset() {
  input::PendantButtons buttons;
  expect(buttons, true, true, 0, None);
  expect(buttons, true, true, 1000, None);
  assert(!buttons.explosionHeld() && !buttons.randomizeHeld());
  expect(buttons, true, false, 1010, None);
  expect(buttons, true, false, 1035, None);
  expect(buttons, true, true, 1040, None);
  expect(buttons, true, true, 1065, Randomize);
  // The primary must be released stably and pressed anew to be a modifier.
  expect(buttons, false, false, 1070, None);
  expect(buttons, true, false, 1080, None);
  expect(buttons, true, false, 1105, None);
  assert(!buttons.explosionHeld());
  expect(buttons, false, false, 1110, None);
  expect(buttons, false, false, 1135, None);
  expect(buttons, true, false, 1140, None);
  expect(buttons, true, false, 1165, Explode);
  expect(buttons, true, true, 1170, None);
  expect(buttons, true, true, 1195, Morph);
  buttons.reset();
  assert(!buttons.explosionHeld() && !buttons.randomizeHeld());
  expect(buttons, true, true, 1200, None);
  expect(buttons, true, true, 1400, None);
  assert(!buttons.explosionHeld() && !buttons.randomizeHeld());
}

static void bounceQuickTapsAndWrap() {
  input::PendantButtons buttons;
  expect(buttons, false, false, 0, None);
  expect(buttons, true, false, 10, None);
  expect(buttons, false, false, 20, None); // Too short to explode.
  expect(buttons, false, false, 50, None);
  expect(buttons, true, false, 60, None);
  expect(buttons, false, false, 65, None);
  expect(buttons, true, false, 70, None);
  expect(buttons, true, false, 95, Explode);
  expect(buttons, true, true, 100, None);
  expect(buttons, true, false, 110, None); // Too short to morph.
  expect(buttons, true, false, 140, None);
  expect(buttons, true, true, 150, None);
  expect(buttons, true, false, 155, None);
  expect(buttons, true, true, 160, None);
  expect(buttons, true, true, 184, None);
  expect(buttons, true, true, 185, Morph);

  input::PendantButtons wrapping;
  expect(wrapping, false, false, UINT32_MAX - 70, None);
  expect(wrapping, true, false, UINT32_MAX - 60, None);
  expect(wrapping, true, false, UINT32_MAX - 35, Explode);
  expect(wrapping, true, true, UINT32_MAX - 10, None);
  expect(wrapping, true, true, 13, None);
  expect(wrapping, true, true, 14, Morph);
  expect(wrapping, false, false, 20, None);
  expect(wrapping, false, false, 45, None);
  assert(!wrapping.explosionHeld());

  input::PendantButtons immediate(0);
  expect(immediate, false, false, 0, None);
  expect(immediate, true, true, 1, Explode | Morph);
  expect(immediate, false, false, 2, None);
}

int main() {
  independentPressesAndReleases();
  orderedComboAndRepeatedSecondary();
  reverseOrderAndSimultaneousEdges();
  bootHeldAndReset();
  bounceQuickTapsAndWrap();
  puts("Pendant buttons: press actions, morph modifier, bounce, boot-held, release order and wrap pass.");
  return 0;
}
