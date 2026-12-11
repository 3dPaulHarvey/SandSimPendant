#ifndef SIMCIRCLE_TEST_ICM_WIRE_H
#define SIMCIRCLE_TEST_ICM_WIRE_H

#include <array>
#include <stddef.h>
#include <stdint.h>
#include <vector>
#include <Arduino.h>

// Independent register device model: reset defaults, read-to-clear status,
// multi-byte data, transport failures, and a conversion racing a data read.
class TwoWire {
 public:
  std::array<uint8_t, 128> registers{};
  uint8_t deviceAddress = 0x68;
  bool present = true, failReads = false, failReset = false;
  unsigned conversionsDuringDataReads = 0;
  int corruptReadRegister = -1, rejectWriteRegister = -1;
  int underflowDataAfter = -1;
  uint8_t corruptReadValue = 0;
  unsigned dataWrites = 0, dataReads = 0;
  uint32_t enabledAt = 0;
  bool startupTimingViolated = false;

  explicit TwoWire(uint8_t identity = 0x67, uint8_t address = 0x68)
      : deviceAddress(address) {
    resetDefaults(); registers[0x75] = identity;
  }
  void beginTransmission(uint8_t address) {
    txAddress_ = address; tx_.clear(); repeated_ = false;
  }
  size_t write(uint8_t value) { tx_.push_back(value); return 1; }
  uint8_t endTransmission(bool stop = true) {
    if (!stop) { repeated_ = true; return 0; }
    return commitWrite();
  }
  size_t requestFrom(uint8_t address, uint8_t count) {
    rx_.clear(); rxIndex_ = 0; dataRead_ = false;
    if (repeated_) {
      repeated_ = false;
      if (address != txAddress_ || commitWrite() != 0) return 0;
    }
    if (!present || address != deviceAddress || failReads) return 0;
    dataRead_ = pointer_ == 0x09;
    if (dataRead_) ++dataReads;
    for (uint8_t i = 0; i < count; ++i) {
      const uint8_t reg = pointer_++ & 0x7F;
      rx_.push_back(reg == corruptReadRegister ? corruptReadValue : registers[reg]);
      if (reg == 0x39 || reg == 0x3A) registers[reg] = 0;
    }
    if (dataRead_ && conversionsDuringDataReads) {
      --conversionsDuringDataReads;
      publish(123, 456, 789, 1, 2, 3);
    }
    return rx_.size();
  }
  int available() { return static_cast<int>(rx_.size() - rxIndex_); }
  int read() {
    if (dataRead_ && underflowDataAfter >= 0 &&
        rxIndex_ >= static_cast<size_t>(underflowDataAfter)) return -1;
    return rxIndex_ < rx_.size() ? rx_[rxIndex_++] : -1;
  }
  void publish(int16_t ax, int16_t ay, int16_t az,
               int16_t gx = 0, int16_t gy = 0, int16_t gz = 0, int16_t temp = 0) {
    putWord(0x09, temp); putWord(0x0B, ax); putWord(0x0D, ay); putWord(0x0F, az);
    putWord(0x11, gx); putWord(0x13, gy); putWord(0x15, gz);
    registers[0x39] = 1;
  }

 private:
  uint8_t txAddress_ = 0, pointer_ = 0;
  bool repeated_ = false, dataRead_ = false;
  std::vector<uint8_t> tx_, rx_;
  size_t rxIndex_ = 0;

  void resetDefaults() {
    const uint8_t identity = registers[0x75];
    registers.fill(0);
    registers[0x75] = identity;
    registers[0x20] = registers[0x21] = 0x06;
    registers[0x23] = 0x31; registers[0x24] = 0x41;
    registers[0x35] = 0x30; registers[0x36] = 0x4D;
    registers[0x3A] = 0x10;
    enabledAt = 0;
  }
  uint8_t commitWrite() {
    if (!present || txAddress_ != deviceAddress) return 2;
    if (tx_.empty()) return 0;
    pointer_ = tx_[0];
    if (tx_.size() > 1 && pointer_ == rejectWriteRegister) return 3;
    for (size_t i = 1; i < tx_.size(); ++i) {
      const uint8_t reg = pointer_++ & 0x7F;
      if (enabledAt && micros() - enabledAt < 200) startupTimingViolated = true;
      if (reg == 0x1F) {
        if (enabledAt && !(tx_[i] & 0x0C) && micros() - enabledAt < 45000)
          startupTimingViolated = true;
        if (!(registers[reg] & 0x0C) && (tx_[i] & 0x0C)) enabledAt = micros();
      }
      if (reg != 0x75) registers[reg] = tx_[i];
      if (reg == 0x02 && (tx_[i] & 0x10) && !failReset) resetDefaults();
      ++dataWrites;
    }
    return 0;
  }
  void putWord(uint8_t reg, int16_t value) {
    const uint16_t bits = static_cast<uint16_t>(value);
    registers[reg] = static_cast<uint8_t>(bits >> 8);
    registers[reg + 1] = static_cast<uint8_t>(bits);
  }
};
extern TwoWire Wire;

#endif
