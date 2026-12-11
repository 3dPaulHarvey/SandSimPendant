#pragma once

#include <Arduino.h>
#include <HWCDC.h>
#include <driver/gpio.h>
#include "BoardConfig.h"
#include "LatchController.h"

#if !defined(SIMCIRCLE_REV_B) || !SIMCIRCLE_REV_B
#error "RevBPower is only for the post-charger Rev B soft latch."
#endif
#if !ARDUINO_USB_MODE || !ARDUINO_USB_CDC_ON_BOOT
#error "Rev B power guard requires hardware USB CDC with CDC on boot enabled."
#endif

// Diagnostic application adapter. The shared CORE startup hook must also be
// linked so GPIO6 is already HIGH before global constructors run.
class RevBPower {
 public:
  void begin() {
    // Preserve early HOLD and preload HIGH before Arduino claims the output.
    gpio_set_level(static_cast<gpio_num_t>(hardware::kPowerHold), 1);
    pinMode(hardware::kPowerHold, OUTPUT);
    digitalWrite(hardware::kPowerHold, HIGH);
    pinMode(hardware::kPowerButton, INPUT_PULLUP);
    latch_.begin(millis(), digitalRead(hardware::kPowerButton) == HIGH);
  }

  bool update() {
    latch_.update(millis(), digitalRead(hardware::kPowerButton) == HIGH,
                  HWCDC::isPlugged());
    const bool hold = latch_.holdPower();
    digitalWrite(hardware::kPowerHold, hold ? HIGH : LOW);
    return hold;
  }

 private:
  // No diagnostic timeout. Ignore the power-on press; a fresh press/release
  // requests OFF. An active USB data host defers it until the USB grace ends.
  LatchController latch_{0};
};
