#ifndef SIMCIRCLE_RICKROLL_ORIENTATION_H
#define SIMCIRCLE_RICKROLL_ORIENTATION_H

#include <math.h>
#include <stdint.h>

namespace sand { namespace rickroll {

// Keep the picture's bottom aligned with filtered screen gravity. Screen X
// points right and Y down; angle is clockwise from the original video. Near
// flat there is no reliable in-plane down direction, so retain the last one.
class Orientation {
 public:
  static constexpr float kPi = 3.14159265358979323846f;
  static constexpr float kDefaultAngle = -kPi * .5f; // Physical top is panel left.
  static constexpr uint32_t kFreshUs = 50000, kUpdateUs = 16667;

  bool update(uint32_t nowUs, float x, float y, bool qualified, uint32_t sampleUs) {
    if (!qualified || static_cast<uint32_t>(nowUs - sampleUs) > kFreshUs ||
        !isfinite(x) || !isfinite(y) || fabsf(x) > 4 || fabsf(y) > 4) {
      tracking_ = haveUpdate_ = false;
      return false;
    }
    const float tilt2 = x*x + y*y;
    const float threshold = tracking_ ? .06f : .08f;
    if (tilt2 < threshold*threshold) {
      tracking_ = haveUpdate_ = false;
      return false;
    }
    tracking_ = true;
    const uint32_t elapsed = haveUpdate_ ? static_cast<uint32_t>(nowUs - lastUpdateUs_) : kUpdateUs;
    if (haveUpdate_ && elapsed < kUpdateUs) return false;
    lastUpdateUs_ = nowUs; haveUpdate_ = true;
    const float target = atan2f(-x, y);
    const float old = angle_;
    if (!haveHeading_) {
      angle_ = target;
      haveHeading_ = true;
    } else {
      const float dt = elapsed < 100000 ? elapsed * .000001f : .1f;
      // First-order smoothing follows the shortest arc through +/-pi and
      // bounds recovery after pauses instead of jumping across the display.
      angle_ = wrap(angle_ + difference(target, angle_) * (dt / (.12f + dt)));
    }
    return angle_ != old;
  }

  float angle() const { return angle_; }
  static float difference(float to, float from) {
    if (!isfinite(to) || !isfinite(from)) return 0;
    return wrap(to - from);
  }

 private:
  float angle_ = kDefaultAngle;
  uint32_t lastUpdateUs_ = 0;
  bool haveHeading_ = false, tracking_ = false, haveUpdate_ = false;

  static float wrap(float value) {
    // Inputs from atan2 and stored angles are bounded, but keep the public
    // difference helper safe for any finite angle as well.
    if (!isfinite(value)) return 0;
    value = fmodf(value + kPi, 2*kPi);
    if (value < 0) value += 2*kPi;
    return value - kPi;
  }
};

} } // namespace sand::rickroll
#endif
