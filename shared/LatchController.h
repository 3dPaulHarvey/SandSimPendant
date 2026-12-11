#pragma once

#include <stdint.h>

// Proven timing/button logic shared by the bench test and main firmware.
// GPIO5 HIGH means pressed in the LP0701 + two-2N2222 circuit.
class LatchController {
 public:
  enum class Reason { None, Button, Timer, Serial };
  static constexpr uint32_t kDebounceMs = 2;

  explicit LatchController(uint32_t autoOffMs) : autoOffMs_(autoOffMs) {}

  void begin(uint32_t now, bool pressed) {
    candidate_ = stablePressed_ = pressed;
    candidateSince_ = lastUsbSeen_ = timerSince_ = now;
    settled_ = armed_ = sawPress_ = false;
    usbGuard_ = true;  // Allow USB enumeration before permitting cutoff.
    reason_ = Reason::None;
  }

  void update(uint32_t now, bool pressed, bool usbHostActive) {
    if (usbHostActive) lastUsbSeen_ = now;
    usbGuard_ = static_cast<uint32_t>(now - lastUsbSeen_) < kUsbGraceMs;
    if (usbGuard_) timerSince_ = now;

    if (pressed != candidate_) {
      candidate_ = pressed;
      candidateSince_ = now;
    }
    if (static_cast<uint32_t>(now - candidateSince_) >= kDebounceMs &&
        (!settled_ || stablePressed_ != candidate_)) {
      settled_ = true;
      stablePressed_ = candidate_;
      if (!armed_) {
        // The press that powered the board must never count as an OFF press.
        if (!stablePressed_) armed_ = true;
      } else if (stablePressed_) {
        sawPress_ = true;
      } else if (sawPress_) {
        requestOff(Reason::Button);
      }
    }

    if (!usbGuard_ && autoOffMs_ != 0 &&
        static_cast<uint32_t>(now - timerSince_) >= autoOffMs_) {
      requestOff(Reason::Timer);
    }
    // A timeout releases HOLD even with a held/stuck button. The physical
    // switch keeps Q1 on until released; software must not re-latch afterward.
  }

  void requestOff(Reason reason) {
    if (reason_ == Reason::None) reason_ = reason;
  }

  bool holdPower() const { return reason_ == Reason::None || usbGuard_; }
  bool usbGuard() const { return usbGuard_; }
  bool armed() const { return armed_; }
  bool pressed() const { return settled_ && stablePressed_; }
  Reason reason() const { return reason_; }

  uint32_t remainingMs(uint32_t now) const {
    if (autoOffMs_ == 0 || reason_ != Reason::None) return 0;
    const uint32_t elapsed = now - timerSince_;
    return elapsed >= autoOffMs_ ? 0 : autoOffMs_ - elapsed;
  }

 private:
  static constexpr uint32_t kUsbGraceMs = 2000;
  const uint32_t autoOffMs_;
  uint32_t candidateSince_ = 0, lastUsbSeen_ = 0, timerSince_ = 0;
  bool candidate_ = false, stablePressed_ = false, settled_ = false;
  bool armed_ = false, sawPress_ = false, usbGuard_ = true;
  Reason reason_ = Reason::None;
};
