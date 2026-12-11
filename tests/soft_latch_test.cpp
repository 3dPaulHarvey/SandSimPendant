#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include "../Soft_Latch_Test/LatchController.h"

using Reason = LatchController::Reason;

static void startupAndBouncingButton() {
  LatchController latch(60000);
  latch.begin(0, true);
  latch.update(3000, true, false);
  assert(!latch.armed() && latch.holdPower());
  latch.update(3010, false, false);
  latch.update(3011, true, false);  // A 1 ms startup release bounce must not arm.
  assert(!latch.armed() && latch.holdPower());
  latch.update(3016, false, false);
  latch.update(3017, false, false); // One stable ms is not enough.
  assert(!latch.armed());
  latch.update(3018, false, false); // Two stable ms arms, but does not shut off.
  assert(latch.armed() && latch.reason() == Reason::None);

  latch.update(4000, true, false);
  latch.update(4001, false, false);  // A sampled 1 ms pulse must be rejected.
  latch.update(4003, false, false);
  assert(!latch.pressed() && latch.holdPower() && latch.reason() == Reason::None);

  latch.update(5000, true, false);
  latch.update(5001, true, false);
  assert(!latch.pressed() && latch.holdPower());
  latch.update(5002, true, false);
  assert(latch.pressed() && latch.holdPower());
  latch.update(5500, true, false);
  assert(latch.holdPower() && latch.reason() == Reason::None); // Press alone is not OFF.

  latch.update(6000, false, false);
  latch.update(6001, true, false);  // A sampled 1 ms release bounce must not cut power.
  latch.update(6003, true, false);
  assert(latch.pressed() && latch.holdPower() && latch.reason() == Reason::None);
  latch.update(6010, false, false);
  latch.update(6011, false, false);
  assert(latch.pressed() && latch.holdPower());
  latch.update(6012, false, false);
  assert(!latch.holdPower() && latch.reason() == Reason::Button);
  latch.update(7000, true, false);
  latch.update(7005, true, false);
  assert(!latch.holdPower());  // A held/repeated button must not re-latch.
}

static void timeoutAndHeldButton() {
  LatchController latch(60000);
  latch.begin(0, true);
  for (uint32_t now = 0; now < 61990; now += 10) latch.update(now, true, false);
  assert(latch.holdPower());
  latch.update(61990, true, false);
  assert(!latch.holdPower() && latch.reason() == Reason::Timer);
  // The hardware button may still supply power; release cannot re-latch it.
  latch.update(62000, false, false);
  latch.update(62005, false, false);
  assert(!latch.holdPower());
}

static void usbDefersOffAndResumesCharging() {
  LatchController latch(60000);
  latch.begin(0, false);
  for (uint32_t now = 0; now <= 120000; now += 10) latch.update(now, false, true);
  assert(latch.armed() && latch.reason() == Reason::None && latch.remainingMs(120000) == 60000);
  latch.update(120010, true, true);
  latch.update(120015, true, true);
  latch.update(120020, false, true);
  latch.update(120025, false, true);
  assert(latch.reason() == Reason::Button && latch.holdPower());
  latch.update(122024, false, false);
  assert(latch.holdPower());
  latch.update(122025, false, false);
  assert(!latch.holdPower());
  latch.update(123000, false, true);
  assert(latch.holdPower());  // USB returning keeps charge path enabled.
  latch.update(125000, false, false);
  assert(!latch.holdPower());  // Pending request survives, no accidental restart.
}

static void timerAfterUsbRemoval() {
  LatchController latch(60000);
  latch.begin(0, false);
  for (uint32_t now = 0; now < 71990; now += 10) latch.update(now, false, now <= 10000);
  assert(latch.holdPower());
  latch.update(71990, false, false);
  assert(!latch.holdPower() && latch.reason() == Reason::Timer);
}

static void rolloverAndReset() {
  LatchController latch(60000);
  const uint32_t start = UINT32_MAX - 3000;
  latch.begin(start, false);
  for (uint32_t elapsed = 0; elapsed < 61990; elapsed += 10)
    latch.update(start + elapsed, false, false);
  assert(latch.holdPower());
  latch.update(start + 61990, false, false);
  assert(!latch.holdPower() && latch.reason() == Reason::Timer);
  latch.begin(start + 62000, true);
  assert(latch.holdPower() && !latch.armed() && latch.reason() == Reason::None);
}

static void disabledTimerAndSerialOff() {
  LatchController latch(0);
  latch.begin(0, false);
  latch.update(10000000, false, false);
  assert(latch.holdPower() && latch.armed());
  latch.requestOff(Reason::Serial);
  assert(!latch.holdPower() && latch.reason() == Reason::Serial);
}

int main() {
  startupAndBouncingButton();
  timeoutAndHeldButton();
  usbDefersOffAndResumesCharging();
  timerAfterUsbRemoval();
  rolloverAndReset();
  disabledTimerAndSerialOff();
  puts("PASS: startup suppression, debounce, button cutoff, timer, USB deferral/reconnect, rollover, reset, disabled timer.");
}
