#include "../Gravity_Sand/ScreensaverPowerTimer.h"
#include "../shared/LatchController.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

using sand::power::ScreensaverTimer;
using Reason = LatchController::Reason;

// Model the application boundary: process input/mode changes first, update
// USB/manual-button state, then allow only a battery-powered expired saver to
// submit an automatic request. The shared latch's global timer is disabled.
static void service(LatchController &latch, ScreensaverTimer &timer,
                    uint32_t now, bool saver, bool usb, bool pressed = false) {
  latch.update(now, pressed, usb);
  if (timer.update(now, saver) && !latch.usbGuard())
    latch.requestOff(Reason::Timer);
}

static void activeUseAndExactDeadline() {
  LatchController latch(0);
  ScreensaverTimer timer(60000);
  latch.begin(0, false);
  for (uint32_t now = 0; now < 300000; now += 1000) {
    service(latch, timer, now, false, false);
    assert(latch.holdPower() && latch.reason() == Reason::None);
    assert(!timer.active() && timer.elapsedMs(now) == 0);
    assert(timer.remainingMs(now) == 60000);
  }
  service(latch, timer, 300000, true, false);
  assert(timer.active() && timer.remainingMs(300000) == 60000);
  service(latch, timer, 359999, true, false);
  assert(latch.holdPower() && !timer.expired());
  assert(timer.elapsedMs(359999) == 59999 && timer.remainingMs(359999) == 1);
  service(latch, timer, 360000, true, false);
  assert(timer.expired() && timer.remainingMs(360000) == 0);
  assert(!latch.holdPower() && latch.reason() == Reason::Timer);
  puts("PASS Five minutes of normal use cannot auto-off; saver expires exactly at 60000 ms");
}

static void interruptedEpisodeAndDeadlineWake() {
  LatchController latch(0);
  ScreensaverTimer timer(60000);
  latch.begin(0, false);
  service(latch, timer, 10000, true, false);
  service(latch, timer, 69999, true, false);
  // A wake processed at the deadline wins over the elapsed timeout.
  service(latch, timer, 70000, false, false);
  assert(latch.holdPower() && latch.reason() == Reason::None);
  assert(!timer.active() && !timer.expired() && timer.remainingMs(70000) == 60000);
  service(latch, timer, 71000, true, false);
  service(latch, timer, 130999, true, false);
  assert(latch.holdPower() && timer.remainingMs(130999) == 1);
  service(latch, timer, 131000, true, false);
  assert(!latch.holdPower() && latch.reason() == Reason::Timer);
  puts("PASS Wake at deadline cancels expiry and every new saver receives a full minute");
}

static void sceneChangesAndSameLoopWake() {
  ScreensaverTimer timer(60000);
  assert(!timer.update(10000, true));
  assert(!timer.update(45000, true)); // A different saver effect is still this episode.
  assert(timer.remainingMs(45000) == 25000);
  assert(timer.update(70000, true));

  timer.reset();
  assert(!timer.update(100000, true));
  assert(!timer.update(159999, true));
  // A command batch can wake and re-enter before the next periodic update.
  timer.reset(); // Explicit wake hook must not be replaced by bool edge polling.
  assert(!timer.update(160000, true));
  assert(timer.remainingMs(160000) == 60000 && !timer.expired());
  assert(!timer.update(219999, true));
  assert(timer.update(220000, true));

  timer.reset(); // Serial R restarts the interval if the saver remains active.
  assert(!timer.update(220001, true));
  assert(timer.remainingMs(220001) == 60000);
  puts("PASS Scene-only changes preserve countdown; same-loop wake/re-entry and explicit reset restart it");
}

static void manualPowerRemainsIndependent() {
  LatchController latch(0);
  ScreensaverTimer timer(60000);
  latch.begin(0, false);
  service(latch, timer, 3000, false, false);
  assert(latch.armed());
  service(latch, timer, 4000, false, false, true);
  service(latch, timer, 4002, false, false, true);
  assert(latch.holdPower());
  service(latch, timer, 4010, false, false);
  service(latch, timer, 4012, false, false);
  assert(!latch.holdPower() && latch.reason() == Reason::Button);

  latch.begin(5000, false);
  service(latch, timer, 8000, false, false);
  latch.requestOff(Reason::Serial);
  assert(!latch.holdPower() && latch.reason() == Reason::Serial);
  service(latch, timer, 8001, false, true);
  assert(latch.holdPower() && latch.reason() == Reason::Serial);
  timer.reset();
  assert(latch.reason() == Reason::Serial); // Idle reset cannot undo manual OFF.
  puts("PASS Button and explicit serial OFF still work independently of screensaver timing");
}

static void usbExpiryDoesNotQueueShutdown() {
  LatchController latch(0);
  ScreensaverTimer timer(60000);
  latch.begin(0, false);
  service(latch, timer, 0, true, true);
  for (uint32_t now = 1000; now <= 120000; now += 1000) {
    service(latch, timer, now, true, true);
    assert(latch.holdPower() && latch.reason() == Reason::None);
  }
  assert(timer.expired() && timer.elapsedMs(120000) == 60000);
  assert(timer.remainingMs(120000) == 0);
  service(latch, timer, 120001, false, false); // Wake while USB grace still protects HOLD.
  service(latch, timer, 122000, false, false);
  assert(!latch.usbGuard() && latch.holdPower() && latch.reason() == Reason::None);
  assert(!timer.active() && !timer.expired());
  puts("PASS USB permits expiry telemetry without queuing OFF; later wake and unplug remain on");
}

static void unplugExpiredEpisode() {
  LatchController latch(0);
  ScreensaverTimer timer(60000);
  latch.begin(0, false);
  service(latch, timer, 0, true, true);
  service(latch, timer, 60000, true, true);
  assert(timer.expired() && latch.reason() == Reason::None);
  service(latch, timer, 61999, true, false);
  assert(latch.usbGuard() && latch.holdPower() && latch.reason() == Reason::None);
  service(latch, timer, 62000, true, false);
  assert(!latch.usbGuard() && !latch.holdPower() && latch.reason() == Reason::Timer);
  puts("PASS An unchanged expired saver may shut down when unplugged after USB grace");
}

static void rolloverAndLongExpiredEpisode() {
  ScreensaverTimer timer(60000);
  const uint32_t start = UINT32_MAX - 1000;
  assert(!timer.update(start, true));
  assert(!timer.update(start + 59999, true));
  assert(timer.remainingMs(start + 59999) == 1);
  assert(timer.update(start + 60000, true));
  // After another clock wrap, elapsed subtraction can look small. Expiry must
  // stay latched until explicit wake, including while USB prevents power-off.
  assert(timer.update(UINT32_MAX - 50, true));
  assert(timer.update(25, true));
  assert(timer.update(start + 10, true));
  assert(timer.expired() && timer.elapsedMs(start + 10) == 60000);
  assert(timer.remainingMs(start + 10) == 0);
  assert(!timer.update(start + 20, false));
  assert(!timer.update(start + 21, true));
  assert(timer.remainingMs(start + 21) == 60000);

  ScreensaverTimer disabled(0);
  assert(!disabled.update(0, true) && !disabled.active());
  assert(!disabled.update(UINT32_MAX, true));
  assert(disabled.elapsedMs(UINT32_MAX) == 0 && disabled.remainingMs(UINT32_MAX) == 0);
  puts("PASS Millis rollover, latched long-USB expiry, reset and disabled timer");
}

int main() {
  activeUseAndExactDeadline();
  interruptedEpisodeAndDeadlineWake();
  sceneChangesAndSameLoopWake();
  manualPowerRemainsIndependent();
  usbExpiryDoesNotQueueShutdown();
  unplugExpiredEpisode();
  rolloverAndLongExpiredEpisode();
  puts("PASS All screensaver-only shutdown timing checks");
}
