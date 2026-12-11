#include <Arduino.h>
#include "../shared/BoardConfig.h"

constexpr uint8_t POWER_HOLD_PIN = 6;
constexpr uint8_t POWER_BUTTON_PIN = 5;
constexpr uint8_t BRIGHTNESS = 16;

void setup() {
  // Assert the latch first; hold the physical button through startup.
  pinMode(POWER_HOLD_PIN, OUTPUT);
  digitalWrite(POWER_HOLD_PIN, HIGH);
  pinMode(POWER_BUTTON_PIN, INPUT_PULLUP);

  rgbLedWrite(hardware::kRgbLed, 0, 0, 0);
  Serial.begin(115200);
  // Never wait for USB/Serial: this sketch must boot on battery alone.
}

void loop() {
  static bool ledOn = false;
  ledOn = !ledOn;
  rgbLedWrite(hardware::kRgbLed, 0, ledOn ? BRIGHTNESS : 0, 0);

  if (Serial) {
    Serial.printf("BATTERY_BLINK uptime=%lu ms led=%s hold6=HIGH\n",
                  static_cast<unsigned long>(millis()), ledOn ? "ON" : "OFF");
  }
  delay(1000);
}
