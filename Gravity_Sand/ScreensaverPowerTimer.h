#ifndef SIMCIRCLE_SCREENSAVER_POWER_TIMER_H
#define SIMCIRCLE_SCREENSAVER_POWER_TIMER_H

#include <stdint.h>

namespace sand { namespace power {

// Counts one uninterrupted screensaver episode, independently of USB power.
// The caller decides when an expired episode may release the hardware latch.
// Reset explicitly on a wake, even if another saver starts before update().
class ScreensaverTimer {
 public:
  explicit ScreensaverTimer(uint32_t intervalMs) : intervalMs_(intervalMs) {}

  void reset() {
    startedMs_ = 0;
    active_ = expired_ = false;
  }

  bool update(uint32_t nowMs, bool saverActive) {
    if (!saverActive || intervalMs_ == 0) {
      reset();
      return false;
    }
    if (!active_) {
      startedMs_ = nowMs;
      active_ = true;
    }
    // Latch expiry until wake/reset: a very long USB-connected saver must not
    // become unexpired when millis() eventually wraps around its start time.
    if (!expired_ && static_cast<uint32_t>(nowMs - startedMs_) >= intervalMs_)
      expired_ = true;
    return expired_;
  }

  bool active() const { return active_; }
  bool expired() const { return expired_; }

  // Saturated elapsed/remaining values are stable after expiry and across wrap.
  uint32_t elapsedMs(uint32_t nowMs) const {
    if (!active_) return 0;
    if (expired_) return intervalMs_;
    const uint32_t elapsed = nowMs - startedMs_;
    return elapsed < intervalMs_ ? elapsed : intervalMs_;
  }

  uint32_t remainingMs(uint32_t nowMs) const {
    return intervalMs_ - elapsedMs(nowMs);
  }

 private:
  const uint32_t intervalMs_;
  uint32_t startedMs_ = 0;
  bool active_ = false, expired_ = false;
};

} } // namespace sand::power
#endif
