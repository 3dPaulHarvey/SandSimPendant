#include <Arduino.h>
#include <HWCDC.h>
#include "driver/gpio.h"
#include "../shared/BoardConfig.h"
#include "LatchController.h"

#if !ARDUINO_USB_MODE || !ARDUINO_USB_CDC_ON_BOOT
#error "Use the supplied uploader: hardware USB CDC must be enabled."
#endif

constexpr uint8_t POWER_HOLD_PIN = 6;
constexpr uint8_t POWER_BUTTON_PIN = 5;
constexpr uint32_t AUTO_OFF_MINUTES = 1;  // Set to 0 to disable the timer.
constexpr uint32_t AUTO_OFF_MS = AUTO_OFF_MINUTES * 60UL * 1000UL;
constexpr uint8_t BRIGHTNESS = 16;
// RGB order was visually confirmed green on this board in Latch_Bringup.
constexpr rgb_led_color_order_t LED_ORDER = LED_COLOR_ORDER_RGB;

LatchController latch(AUTO_OFF_MS);
uint32_t lastReport = 0;
bool lastHold = true;

const char* reasonName() {
  switch (latch.reason()) {
    case LatchController::Reason::Button: return "button";
    case LatchController::Reason::Timer: return "timer";
    case LatchController::Reason::Serial: return "serial";
    default: return "none";
  }
}

const char* stateName() {
  if (latch.reason() != LatchController::Reason::None)
    return latch.usbGuard() ? "OFF_WAIT_USB" : "HOLD_RELEASED";
  if (!latch.armed()) return "WAIT_RELEASE";
  return latch.pressed() ? "BUTTON_HELD" : "RUN";
}

void reportStatus(uint32_t now) {
  if (!Serial) return;
  Serial.printf("SOFT_LATCH version=2 ms=%lu state=%s raw5=%d hold6=%s usb_guard=%d remaining_ms=%lu reason=%s debounce_ms=%lu auto_off_ms=%lu led_order=RGB\n",
                static_cast<unsigned long>(now), stateName(),
                digitalRead(POWER_BUTTON_PIN), latch.holdPower() ? "HIGH" : "LOW",
                latch.usbGuard(), static_cast<unsigned long>(latch.remainingMs(now)),
                reasonName(), static_cast<unsigned long>(LatchController::kDebounceMs),
                static_cast<unsigned long>(AUTO_OFF_MS));
}

void updateLed() {
  uint8_t red = 0, green = 0, blue = 0;
  if (latch.holdPower()) {
    if (latch.reason() != LatchController::Reason::None) {
      red = blue = BRIGHTNESS;  // Purple: OFF request waiting for USB removal.
    } else if (latch.pressed()) {
      green = BRIGHTNESS;  // Immediate feedback, including the startup press.
    } else if (latch.armed()) {
      blue = BRIGHTNESS;  // Steady blue: running, ready for the next press.
    }
  }
  const uint32_t color = (red << 16) | (green << 8) | blue;
  static uint32_t previous = UINT32_MAX;
  if (color != previous) {
    rgbLedWriteOrdered(hardware::kRgbLed, LED_ORDER, red, green, blue);
    previous = color;
  }
}

void setup() {
  // Preload the output latch before enabling the driver; no startup LOW pulse
  // from configuring this GPIO. Hold the physical button through ROM boot.
  gpio_set_level(static_cast<gpio_num_t>(POWER_HOLD_PIN), 1);
  pinMode(POWER_HOLD_PIN, OUTPUT);
  digitalWrite(POWER_HOLD_PIN, HIGH);
  pinMode(POWER_BUTTON_PIN, INPUT_PULLUP);
  latch.begin(millis(), digitalRead(POWER_BUTTON_PIN) == HIGH);
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);  // Serial diagnostics must never delay battery control.
  // No wait for a USB host. No display, IMU, radio, ADC, or GPIO3 setup.
}

void loop() {
  const uint32_t now = millis();
  // Detects an awake USB data host, NOT a wall charger or all VBUS sources.
  latch.update(now, digitalRead(POWER_BUTTON_PIN) == HIGH, HWCDC::isPlugged());
  bool report = false;
  for (uint8_t count = 0; count < 8 && Serial.available(); ++count) {
    const char command = Serial.read();
    if (command == 'o') latch.requestOff(LatchController::Reason::Serial);
    if (command == 'r') latch.begin(now, digitalRead(POWER_BUTTON_PIN) == HIGH);
    if (command == 's' || command == 'o' || command == 'r') report = true;
  }

  // Apply the command before logging. Never delay a cutoff for USB output.
  const bool hold = latch.holdPower();
  digitalWrite(POWER_HOLD_PIN, hold ? HIGH : LOW);
  if (hold != lastHold) { lastHold = hold; report = true; }
  updateLed();
  if (report || static_cast<uint32_t>(now - lastReport) >= 1000) {
    reportStatus(now);
    lastReport = now;
  }
  delay(2);
}
