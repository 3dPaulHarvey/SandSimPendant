#ifndef SIMCIRCLE_RICKROLL_CONTROL_H
#define SIMCIRCLE_RICKROLL_CONTROL_H

#include <stdint.h>

namespace sand { namespace rickroll {

constexpr uint32_t kDurationMs = 3000u;
// The preceding two disjoint ranges belong to Asteroids and Bullet Hell.
// Use the same uniform draw as those games, only on ordinary Randomize.
constexpr uint32_t kChanceLowerInclusive = 858993460u;
constexpr uint32_t kChanceUpperExclusive = 1288490189u;

class Controller {
 public:
  static bool shouldEnter(uint32_t randomBits) {
    return randomBits >= kChanceLowerInclusive &&
           randomBits < kChanceUpperExclusive;
  }

  bool active() const { return active_; }

  // A repeated entry request must not extend the interruption.
  bool start(uint32_t nowMs) {
    if (active_) return false;
    startedMs_ = nowMs;
    active_ = true;
    return true;
  }

  // Button skip and timeout both leave without performing a random draw.
  bool stop() {
    const bool wasActive = active_;
    active_ = false;
    return wasActive;
  }

  // Called regularly by the input loop, independently of IMU health.
  // Unsigned subtraction also handles millis() wrapping during playback.
  bool update(uint32_t nowMs) {
    if (!active_ || elapsedMs(nowMs) < kDurationMs) return false;
    return stop();
  }

  // Stopped players report zero; an active overdue player reports the limit.
  uint32_t elapsedMs(uint32_t nowMs) const {
    if (!active_) return 0;
    const uint32_t elapsed = nowMs - startedMs_;
    return elapsed < kDurationMs ? elapsed : kDurationMs;
  }

 private:
  uint32_t startedMs_ = 0;
  bool active_ = false;
};

} } // namespace sand::rickroll

#endif
