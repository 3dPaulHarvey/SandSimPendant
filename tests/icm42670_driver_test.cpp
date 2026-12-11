#define SIMCIRCLE_REV_B 1
#include "../shared/BoardMotion.h"
#include "../shared/MPU6050Motion.h"

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <type_traits>

TwoWire Wire;
static uint64_t fakeTimeUs = 1000000;
uint32_t micros() { return static_cast<uint32_t>(fakeTimeUs); }
uint32_t millis() { return static_cast<uint32_t>(fakeTimeUs / 1000); }
void delay(uint32_t ms) { fakeTimeUs += ms * uint64_t(1000); }
static void tick(uint32_t us = 5000) { fakeTimeUs += us; }
static bool near(float a, float b) { return fabsf(a - b) < 0.0001f; }
static_assert(std::is_same<motion::BoardMotion, motion::ICM42670Motion>::value,
              "Rev B must select the ICM driver");

static void identityAndConfiguration() {
  for (uint8_t id : {uint8_t(0), uint8_t(0x68), uint8_t(0x75), uint8_t(0xFF)}) {
    TwoWire wrong(id);
    motion::BoardMotion sensor(wrong, id); // MPU compatibility does not apply.
    assert(!sensor.begin() && !sensor.online && wrong.dataWrites == 0);
  }
  for (uint8_t address : {uint8_t(0x68), uint8_t(0x69)}) {
    TwoWire bus(0x67, address);
    motion::BoardMotion sensor(bus);
    assert(sensor.begin() && sensor.address == address && sensor.identity == 0x67);
    assert(!sensor.compatibilityMode());
    assert(bus.registers[0x20] == 0x48 && bus.registers[0x21] == 0x48);
    assert(bus.registers[0x23] == 0x34 && bus.registers[0x24] == 0x44);
    assert(bus.registers[0x35] == 0x30 && bus.registers[0x36] == 0x41);
    assert(bus.registers[0x1F] == 0x0F && !bus.startupTimingViolated);
    assert(sensor.setMode(motion::Legacy));
    assert(bus.registers[0x20] == 0x49 && bus.registers[0x21] == 0x49);
    assert(bus.registers[0x23] == 0x37 && bus.registers[0x24] == 0x47);
    assert(sensor.setMode(motion::Raw) && bus.registers[0x20] == 0x48);
    assert(!bus.startupTimingViolated);
    assert(!sensor.setMode(static_cast<motion::ResponseMode>(99)));
  }
  TwoWire badReset;
  badReset.failReset = true;
  motion::BoardMotion resetFailure(badReset);
  assert(!resetFailure.begin() && !resetFailure.online);
  for (int reg : {0x1F, 0x20, 0x21, 0x23, 0x24, 0x35, 0x36}) {
    TwoWire bus;
    bus.rejectWriteRegister = reg;
    motion::BoardMotion sensor(bus);
    assert(!sensor.begin() && !sensor.online);
  }
  TwoWire badSettings;
  badSettings.corruptReadRegister = 0x21;
  motion::BoardMotion mismatch(badSettings);
  assert(!mismatch.begin());
}

static void samplesAndFreshness() {
  TwoWire bus;
  motion::BoardMotion sensor(bus);
  assert(sensor.begin());
  tick();
  assert(!sensor.update() && bus.dataReads == 0);
  bus.publish(8192, -4096, 2048, 655, -1310, 1965, 1234);
  tick(); assert(sensor.update());
  assert(near(sensor.rawAccel.x, 1) && near(sensor.rawAccel.y, -.5f));
  assert(near(sensor.rawAccel.z, .25f));
  assert(near(sensor.rawGyro.x, 10) && near(sensor.rawGyro.y, -20));
  assert(near(sensor.rawGyro.z, 30) && !sensor.motionReady);
  tick(); assert(!sensor.update() && sensor.samples == 1);
  for (int i = 0; i < 2; ++i) {
    bus.publish(8192, -4096, 2048); tick(); assert(sensor.update());
  }
  assert(sensor.motionReady && near(sensor.motionAccel.x, 1));
  const uint32_t accepted = sensor.samples;
  bus.publish(8192, 0, 0);
  bus.conversionsDuringDataReads = 1;
  tick(); assert(sensor.update()); // Retry accepts the newly completed conversion.
  assert(near(sensor.rawAccel.x, 123 / 8192.0f) && sensor.samples == accepted + 1);
  tick(); assert(!sensor.update() && sensor.samples == accepted + 1);
  bus.publish(8192, 0, 0);
  bus.conversionsDuringDataReads = 2;
  const unsigned beforeReads = bus.dataReads;
  tick(); assert(!sensor.update()); // Work is bounded even if the retry races.
  assert(bus.dataReads == beforeReads + 2);
  tick(); assert(!sensor.update() && sensor.samples == accepted + 1);
  bus.publish(0, 0, 8192); tick(); assert(sensor.update());
  bus.underflowDataAfter = 4;
  bus.publish(100, 200, 8192); tick(); assert(!sensor.update());
  bus.underflowDataAfter = -1;
  tick(); assert(!sensor.update()); // Failed burst consumed its ready latch.
  tick(250000); assert(!sensor.update() && !sensor.online);
  tick(2000000); assert(!sensor.update() && sensor.online);
  assert(!sensor.motionReady);
}

static void rejectedPackets() {
  TwoWire bus;
  motion::BoardMotion sensor(bus);
  assert(sensor.begin());
  bus.publish(0, 0, 0); tick(); assert(!sensor.update());
  assert(sensor.lastRejectReason & sensor.kRejectUniformPacket);
  bus.publish(-1, -1, -1, 0, 0, 0); tick(); assert(!sensor.update());
  assert(sensor.lastRejectReason & sensor.kRejectFloatingVector);
  bus.publish(INT16_MIN, 1, 2); tick(); assert(!sensor.update());
  assert(sensor.lastRejectReason & sensor.kRejectClippedAxis);
  bus.publish(0, 0, 8192); bus.registers[0x39] = 0x81;
  tick(); assert(!sensor.update());
  assert(sensor.lastRejectReason & sensor.kRejectInterruptStatus);
  assert(sensor.lastRejectedPacket[0] == 0x81 && sensor.samples == 0);
  bus.publish(0, 0, 0, 0, 0, 0, 1); // Freefall with valid temperature is allowed.
  tick(); assert(sensor.update());
  bus.publish(-1, 0, 8192, 0, -1, 0); tick(); assert(sensor.update());
}

static void separateCalibration() {
  Preferences::clearAll();
  TwoWire bus;
  motion::MPU6050Motion previousBoard(bus);
  const motion::Calibration mpuOffset(motion::Vec3(.1f, 0, 0), motion::Vec3(1, 0, 0), true);
  assert(previousBoard.saveCalibration(mpuOffset));
  motion::BoardMotion newBoard(bus);
  assert(!newBoard.loadCalibration() && !newBoard.calibration.valid);
  const motion::Calibration icmOffset(motion::Vec3(0, .2f, 0), motion::Vec3(0, 2, 0), true);
  assert(newBoard.saveCalibration(icmOffset));
  motion::BoardMotion reboot(bus);
  assert(reboot.loadCalibration() && near(reboot.calibration.accelBias.y, .2f));
  assert(newBoard.clearCalibration());
  assert(previousBoard.loadCalibration() && near(previousBoard.calibration.accelBias.x, .1f));
}

int main() {
  identityAndConfiguration(); samplesAndFreshness(); rejectedPackets(); separateCalibration();
  puts("ICM: identity, reset/readback, reserved-bit preservation, startup timing, rates/ranges,");
  puts("big-endian scaled data, freshness/racing conversions, corrupt data, stale reconnect,");
  puts("median warmup, Rev B selection and calibration isolation passed.");
}
