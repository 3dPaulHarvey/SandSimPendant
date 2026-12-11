#ifndef SIMCIRCLE_ICM42670_MOTION_H
#define SIMCIRCLE_ICM42670_MOTION_H

#include "MotionPipeline.h"

namespace motion {

// Rev B's soldered-down ICM-42670-P, not an MPU-compatible register device.
// Register definitions/scales: TDK DS-000451 rev 1.1, pp.10-11, 23, 47, 56-60,
// 67-70. https://product.tdk.com/system/files/dam/doc/product/sensor/
// mortion-inertial/imu/data_sheet/ds-000451-icm-42670-p.pdf
class ICM42670Backend : public MotionRegisterBus {
 public:
  explicit ICM42670Backend(TwoWire &wire, uint8_t = 0) : MotionRegisterBus(wire) {}
  bool acceptIdentity(uint8_t identity) const { return identity == 0x67; }
  bool compatibilityMode(uint8_t) const { return false; }
  static const char *calibrationNamespace() {
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
    return "motion-mate";
#else
    return "motion-icm";
#endif
  }
  static uint8_t invalidStatusMask() { return 0xFE; }

  bool initialize(uint8_t device, ResponseMode mode) {
    // A reset also restores the status-read DRDY clearing policy, FIFO bypass,
    // and disabled auxiliary features. Never configure an unrecognized chip.
    if (!writeRegister(device, 0x02, 0x10)) return false;
    delay(10);
    uint8_t reset = 0, status = 0;
    if (!readRegisters(device, 0x02, &reset, 1) || (reset & 0x10) ||
        !readRegisters(device, 0x3A, &status, 1) || !(status & 0x10)) return false;
    return configure(device, mode);
  }

  bool configure(uint8_t device, ResponseMode mode) {
    const uint8_t rateAndRange = mode == motion::Legacy ? 0x49 : 0x48;
    const uint8_t bandwidth = mode == motion::Legacy ? 7 : 4;
    // Both sensors use LN mode and its non-bypassable, fixed anti-alias filter.
    // Fast/Raw: 200Hz, 53Hz UI LPF; Legacy: 100Hz, 16Hz UI LPF.
    // Raw disables application smoothing only, retaining hardware filtering.
    // FS_SEL=2: +/-4g (8192LSB/g), +/-500dps (65.5LSB/dps).
    // Keep gyro on >=45ms before a later mode change; each enable waits 50ms.
    if (!updateBits(device, 0x1F, 0x0F, 0x00) ||
        !updateBits(device, 0x35, 0x10, 0x10) || // Big-endian sensor words.
        !updateBits(device, 0x36, 0x0F, 0x01) || // I2C only; PLL if available.
        !updateBits(device, 0x20, 0x6F, rateAndRange) ||
        !updateBits(device, 0x21, 0x6F, rateAndRange) ||
        !updateBits(device, 0x23, 0x07, bandwidth) ||
        !updateBits(device, 0x24, 0x07, bandwidth) ||
        !updateBits(device, 0x1F, 0x0F, 0x0F)) return false;
    // Exceeds the 200us no-register-write interval after OFF->ON and allows
    // startup/filter settling. No old-range samples can escape a mode change.
    delay(50);
    if (!verifyBits(device, 0x1F, 0x0F, 0x0F) ||
        !verifyBits(device, 0x35, 0x10, 0x10) ||
        !verifyBits(device, 0x36, 0x0F, 0x01) ||
        !verifyBits(device, 0x20, 0x6F, rateAndRange) ||
        !verifyBits(device, 0x21, 0x6F, rateAndRange) ||
        !verifyBits(device, 0x23, 0x07, bandwidth) ||
        !verifyBits(device, 0x24, 0x07, bandwidth)) return false;
    uint8_t discarded = 0;
    return readRegisters(device, 0x39, &discarded, 1) && !(discarded & 0xFE);
  }

  bool readPacket(uint8_t device, uint8_t (&bytes)[15]) {
    uint8_t ready = 0, after = 0, data[14];
    if (!readRegisters(device, 0x39, &ready, 1)) return false;
    bytes[0] = ready;
    if (!(ready & 1)) return true;
    for (uint8_t attempt = 0; attempt < 2; ++attempt) {
      // Hardware order: temperature, acceleration, gyro. Read all 14 data
      // bytes in one burst; status is separate on this part, unlike the MPU.
      if (!readRegisters(device, 0x09, data, sizeof(data)) ||
          !readRegisters(device, 0x39, &after, 1)) return false;
      memcpy(bytes + 1, data + 2, 6);
      memcpy(bytes + 7, data, 2);
      memcpy(bytes + 9, data + 8, 6);
      bytes[0] |= after & 0xFE;
      if (!(after & 1) || (bytes[0] & 0xFE)) return true;
      // A conversion overlapping this burst makes attribution ambiguous.
      // Its new ready latch was just read/cleared: fetch that conversion once
      // more. This avoids starvation when 200Hz polling repeatedly overlaps
      // the sensor's 200Hz boundary. Reserved bits still diagnose bad buses.
    }
    // Bound bus work. If even the retry overlaps another conversion, drop the
    // ambiguous result and wait for a new latch; never count a sample twice.
    bytes[0] = 0;
    return true;
  }

 private:
  bool updateBits(uint8_t device, uint8_t reg, uint8_t mask, uint8_t value) {
    uint8_t previous = 0;
    return readRegisters(device, reg, &previous, 1) &&
           writeRegister(device, reg, (previous & ~mask) | (value & mask));
  }
  bool verifyBits(uint8_t device, uint8_t reg, uint8_t mask, uint8_t value) {
    uint8_t actual = 0;
    return readRegisters(device, reg, &actual, 1) && (actual & mask) == value;
  }
};

using ICM42670Motion = MotionPipeline<ICM42670Backend>;

}  // namespace motion

#endif
