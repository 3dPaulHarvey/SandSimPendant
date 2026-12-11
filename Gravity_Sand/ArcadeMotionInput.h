#ifndef SIMCIRCLE_ARCADE_MOTION_INPUT_H
#define SIMCIRCLE_ARCADE_MOTION_INPUT_H

#include <math.h>
#include <stdint.h>
#include "../shared/MotionCalibration.h"

namespace sand { namespace arcade {

// Games need responsive accepted samples, not the long quiet recovery used
// by optional fluid shake effects. Invalid packets remain rejected upstream.
// One missed/clipped packet cannot stop the game or become a steering command.
class MotionInput {
 public:
  static constexpr uint32_t kFreshnessUs = 150000;

  void reset() { *this = MotionInput(); }

  // sampleUs identifies the last *accepted* sensor sample. A fresh flag with
  // the same timestamp is ignored, so polling cannot replace accepted input.
  // Tilt arguments already use each game's axes/scale. Tetris keeps raw g;
  // each game's own center zone and movement mapping remain independent.
  void update(uint32_t nowUs, bool online, bool ready, bool fresh,
              uint32_t sampleUs, motion::Vec3 accel, motion::Vec3 gyro,
              float mountedTiltX, float mountedTiltY) {
    if (!online || !ready) {
      reset();
      return;
    }
    online_ = true;
    if (!fresh || (haveSample_ && sampleUs == lastSampleUs_)) {
      return;
    }
    if (static_cast<uint32_t>(nowUs - sampleUs) > kFreshnessUs ||
        !motion::isFinite(accel) || !motion::isFinite(gyro) ||
        !isfinite(mountedTiltX) || !isfinite(mountedTiltY)) return;
    const float acceleration = motion::norm(accel), rotation = motion::norm(gyro);
    if (!isfinite(acceleration) || !isfinite(rotation) || acceleration > 8 || rotation > 4000) return;

    haveSample_ = true;
    lastSampleUs_ = sampleUs;
    // Every accepted tilt immediately becomes the game's command, including
    // rapid movement. There is no shake action or transient steering freeze.
    tiltX_ = clamp(mountedTiltX);
    tiltY_ = clamp(mountedTiltY);
  }

  bool paused(uint32_t nowUs) const {
    return !online_ || !haveSample_ ||
           static_cast<uint32_t>(nowUs - lastSampleUs_) > kFreshnessUs;
  }
  float tiltX(uint32_t nowUs) const { return paused(nowUs) ? 0 : tiltX_; }
  float tiltY(uint32_t nowUs) const { return paused(nowUs) ? 0 : tiltY_; }

 private:
  uint32_t lastSampleUs_ = 0;
  float tiltX_ = 0, tiltY_ = 0;
  bool online_ = false, haveSample_ = false;
  static float clamp(float value) { return value < -1 ? -1 : value > 1 ? 1 : value; }
};

} } // namespace sand::arcade
#endif
