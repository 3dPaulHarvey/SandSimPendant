#ifndef SIMCIRCLE_MPU6050_MOTION_H
#define SIMCIRCLE_MPU6050_MOTION_H

#include "MotionPipeline.h"

namespace motion {

// Original MPU-6050 transport. Keep its opt-in compatibility-ID policy and
// register configuration unchanged for the existing wired prototype.
class MPU6050Backend : public MotionRegisterBus {
 public:
  explicit MPU6050Backend(TwoWire &wire, uint8_t compatibilityId)
      : MotionRegisterBus(wire), compatibilityId_(compatibilityId) {}
  bool acceptIdentity(uint8_t identity) const {
    return identity == 0x68 || (compatibilityId_ && identity == compatibilityId_);
  }
  bool compatibilityMode(uint8_t identity) const { return identity != 0x68; }
  static const char *calibrationNamespace() { return "motion-cal"; }
  static uint8_t invalidStatusMask() { return 0x06; }
  bool initialize(uint8_t device, ResponseMode mode) {
    if (!writeRegister(device, 0x6B, 0x01)) return false;
    delay(100);  // Wake/PLL stabilization only after an MPU actually responds.
    return configure(device, mode);
  }
  bool readPacket(uint8_t device, uint8_t (&bytes)[15]) {
    // INT_STATUS + accel + temperature + gyro in one coherent burst.
    return readRegisters(device, 0x3A, bytes, sizeof(bytes));
  }
  bool configure(uint8_t device, ResponseMode requested) {
    const uint8_t divider = requested == motion::Legacy ? 9 : 4;
    const uint8_t filter = requested == motion::Legacy ? 4 : 2;
    if (!writeRegister(device, 0x6C, 0x00) ||
        !writeRegister(device, 0x1A, filter) ||
        !writeRegister(device, 0x19, divider) ||
        !writeRegister(device, 0x1B, 0x08) ||
        !writeRegister(device, 0x1C, 0x08) ||
        !writeRegister(device, 0x38, 0x01)) return false;
    uint8_t settings[4], power[2], interrupt = 0;
    if (!readRegisters(device, 0x19, settings, sizeof(settings)) ||
        !readRegisters(device, 0x6B, power, sizeof(power)) ||
        !readRegisters(device, 0x38, &interrupt, 1)) return false;
    if (settings[0] != divider || (settings[1] & 0x07) != filter ||
        (settings[2] & 0x18) != 0x08 || (settings[3] & 0x18) != 0x08 ||
        (power[0] & 0x47) != 0x01 || (power[1] & 0x3F) != 0 ||
        (interrupt & 0x01) == 0) return false;
    // Discard any pre-configuration DATA_RDY latch. The next accepted sample
    // then belongs to the selected sample rate and range configuration.
    uint8_t status = 0;
    return readRegisters(device, 0x3A, &status, 1);
  }
 private:
  const uint8_t compatibilityId_;
};

using MPU6050Motion = MotionPipeline<MPU6050Backend>;

}  // namespace motion

#endif
