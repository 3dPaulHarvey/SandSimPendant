#ifndef SIMCIRCLE_TILT_RGB_LED_H
#define SIMCIRCLE_TILT_RGB_LED_H

#include <Arduino.h>
#include "BoardConfig.h"
#include "TiltColorWheel.h"

namespace motion {

// Loop-core only. The portable wheel limits work to 25 Hz and skips identical
// colors. Arduino's existing RGB driver uses hardware RMT, independent of SPI.
class TiltRgbLed {
 public:
  static constexpr uint32_t kFreshnessUs = 150000;

  explicit TiltRgbLed(rgb_led_color_order_t order = RGB_BUILTIN_LED_COLOR_ORDER)
      : order_(order) {}

  void begin() {
    // Initialize the RMT channel before normal input/physics scheduling.
    if (hardware::kRgbLedPresent) rgbLedWriteOrdered(hardware::kRgbLed, order_, 0, 0, 0);
    wheel_ = TiltColorWheel();
    wheel_.update(micros(), 0, 0, false);
    displayed_ = overrideColor_ = TiltRgb();
    overridden_ = false;
    resetStats();
  }

  void update(uint32_t nowUs, float x, float y, bool ready, uint32_t sampleUs) {
    const bool fresh = ready && static_cast<uint32_t>(nowUs - sampleUs) <= kFreshnessUs;
    // Keep the wheel current while an indicator owns the physical LED.
    wheel_.update(nowUs, x, y, fresh);
    applyColor();
  }

  void setOverride(bool enabled, const TiltRgb &color = TiltRgb()) {
    overridden_ = enabled;
    overrideColor_ = color;
    // Clearing restores the latest cached wheel color even if the next wheel
    // update would be unchanged or not due yet. Repeated requests do not write.
    applyColor();
  }

  const TiltRgb &color() const { return displayed_; }
  void resetStats() { writes = totalWriteUs = maxWriteUs = 0; }
  uint32_t writes = 0, totalWriteUs = 0, maxWriteUs = 0;

 private:
  void applyColor() {
    if (!hardware::kRgbLedPresent) return; // Rev B: GPIO48 is NC; allocate no RMT channel.
    const TiltRgb &rgb = overridden_ ? overrideColor_ : wheel_.color();
    if (rgb == displayed_) return;
    const uint32_t began = micros();
    rgbLedWriteOrdered(hardware::kRgbLed, order_, rgb.r, rgb.g, rgb.b);
    const uint32_t duration = micros() - began;
    displayed_ = rgb;
    ++writes;
    totalWriteUs += duration;
    if (duration > maxWriteUs) maxWriteUs = duration;
  }

  const rgb_led_color_order_t order_;
  TiltColorWheel wheel_;
  TiltRgb displayed_, overrideColor_;
  bool overridden_ = false;
};

} // namespace motion
#endif
