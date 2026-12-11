#ifndef SIMCIRCLE_REST_DETECTOR_H
#define SIMCIRCLE_REST_DETECTOR_H

#include <stdint.h>
#include <math.h>

namespace motion {
// Call sample only for an accepted fresh conversion. poll handles silence and
// error/requalification intervals; neither a frozen register nor a failed read
// can advance the quiet window. Stable tilt counts as rest, not only level.
class RestDetector {
 public:
  struct Result { bool enter, wake; Result(bool e = false, bool w = false) : enter(e), wake(w) {} };
  static constexpr uint32_t kRestUs = 3000000, kFreshUs = 50000;

  Result sample(uint32_t nowUs, bool qualified, float ax, float ay, float az,
                float gx, float gy, float gz) {
    if (!qualified || !finite(ax, ay, az) || !finite(gx, gy, gz)) {
      poll(nowUs, false); return Result();
    }
    if (haveSample_ && nowUs == lastSampleUs_) return Result();
    if (haveSample_ && static_cast<uint32_t>(nowUs - lastSampleUs_) > kFreshUs) quiet_ = false;
    lastSampleUs_ = nowUs; haveSample_ = true;
    const float gyro2 = gx * gx + gy * gy + gz * gz;
    const float magnitude2 = ax * ax + ay * ay + az * az;
    if (!baseline_) { setBaseline(ax, ay, az); }
    const float dx = ax - baseX_, dy = ay - baseY_, dz = az - baseZ_;
    const float deviation2 = dx * dx + dy * dy + dz * dz;
    if (active_) {
      if (deviation2 > .065f * .065f || gyro2 > 6.0f * 6.0f ||
          magnitude2 < .65f * .65f || magnitude2 > 1.35f * 1.35f) {
        reset();
        lastSampleUs_ = nowUs; haveSample_ = true; setBaseline(ax, ay, az);
        return Result(false, true);
      }
      return Result();
    }
    const bool quiet = deviation2 <= .035f * .035f && gyro2 <= 3.0f * 3.0f &&
                       magnitude2 >= .65f * .65f && magnitude2 <= 1.35f * 1.35f;
    if (!quiet) { quiet_ = false; setBaseline(ax, ay, az); return Result(); }
    if (!quiet_) { quiet_ = true; quietSinceUs_ = nowUs; setBaseline(ax, ay, az); }
    if (static_cast<uint32_t>(nowUs - quietSinceUs_) >= kRestUs) {
      active_ = true;
      return Result(true, false);
    }
    return Result();
  }

  void poll(uint32_t nowUs, bool qualified) {
    if (!qualified || (haveSample_ && static_cast<uint32_t>(nowUs - lastSampleUs_) > kFreshUs)) {
      quiet_ = false;
      // Keep the last valid rest orientation during a sensor outage so the
      // first fresh movement can still wake an active saver.
      if (!active_) baseline_ = false;
      haveSample_ = false;
    }
  }
  void reset() { active_ = quiet_ = baseline_ = haveSample_ = false; }
  // Manual scene entry shares the same movement exit, using the most recent
  // valid orientation when available rather than waiting another quiet window.
  void setActive(bool active = true) { active_ = active; quiet_ = false; }
  bool active() const { return active_; }
  float quietProgress() const {
    if (active_) return 1;
    if (!quiet_ || !haveSample_) return 0;
    const float value = static_cast<uint32_t>(lastSampleUs_ - quietSinceUs_) / static_cast<float>(kRestUs);
    return value < 1 ? value : 1;
  }

 private:
  bool active_ = false, quiet_ = false, baseline_ = false, haveSample_ = false;
  uint32_t lastSampleUs_ = 0, quietSinceUs_ = 0;
  float baseX_ = 0, baseY_ = 0, baseZ_ = 1;
  static bool finite(float x, float y, float z) { return isfinite(x) && isfinite(y) && isfinite(z); }
  void setBaseline(float x, float y, float z) { baseX_ = x; baseY_ = y; baseZ_ = z; baseline_ = true; }
};
} // namespace motion
#endif
