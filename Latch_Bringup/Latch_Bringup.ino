#include <Arduino.h>
#include "driver/gpio.h"
#include "../shared/BoardConfig.h"

// Diagnostic only: GPIO6 is ALWAYS HIGH. Nothing in this sketch requests OFF.
// Stage 1: disconnect Q3/R5 and verify Q2 keeps power after button release.
// Stage 2: add Q3/R5; its input changes only the LED/status, never the hold pin.
constexpr uint8_t HOLD_PIN = 6;
constexpr uint8_t SENSE_PIN = 5;
constexpr uint8_t BRIGHTNESS = 16;
constexpr uint32_t DEBOUNCE_MS = 5;
// The earlier GRB-order green command appeared red on the owner's board.
// Use RGB order here; confirm the actual displayed green during the bench test.
constexpr rgb_led_color_order_t LED_ORDER = LED_COLOR_ORDER_RGB;

bool candidateHigh = true;
bool stableHigh = true;
bool senseSettled = false;
bool senseLowSeen = false;
uint32_t candidateSince = 0;
uint32_t lastReport = 0;
uint32_t senseEdges = 0;

void sampleInputPull(const char* label, uint8_t mode) {
  // Weak internal input pulls only. Never drive GPIO5 as an output.
  pinMode(SENSE_PIN, mode);
  delay(50);
  uint32_t lows = 0, highs = 0;
  const uint32_t started = millis();
  while (static_cast<uint32_t>(millis() - started) < 400) {
    if (digitalRead(SENSE_PIN) == HIGH) ++highs;
    else ++lows;
    delay(2);
  }
  if (Serial) {
    Serial.printf("Q3_AUTO phase=%s lows=%lu highs=%lu hold6_read=%d\n", label,
                  static_cast<unsigned long>(lows), static_cast<unsigned long>(highs),
                  digitalRead(HOLD_PIN));
  }
}

void runInputDiagnostics() {
  digitalWrite(HOLD_PIN, HIGH);
  if (Serial) Serial.println("Q3_AUTO_BEGIN keep_button_released=1 hold6_cmd=HIGH");
  sampleInputPull("PULLUP_BEFORE", INPUT_PULLUP);
  sampleInputPull("PULLDOWN", INPUT_PULLDOWN);
  sampleInputPull("PULLUP_RESTORED", INPUT_PULLUP);
  // Do not count deliberate pull changes as physical button events.
  candidateHigh = stableHigh = digitalRead(SENSE_PIN) == HIGH;
  candidateSince = millis();
  senseSettled = senseLowSeen = false;
  senseEdges = 0;
  if (Serial) Serial.println("Q3_AUTO_END input_mode=PULLUP hold6_cmd=HIGH manual_edges=0");
}

void setup() {
  // Set the output latch before enabling the GPIO driver. The user must keep
  // the physical switch held through boot until the button indicator appears.
  gpio_set_level(static_cast<gpio_num_t>(HOLD_PIN), 1);
  pinMode(HOLD_PIN, OUTPUT);
  digitalWrite(HOLD_PIN, HIGH);
  pinMode(SENSE_PIN, INPUT_PULLUP);
  candidateHigh = stableHigh = digitalRead(SENSE_PIN) == HIGH;
  candidateSince = millis();
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);
  // No USB wait, display, IMU, radio, shutdown timer, or shutdown commands.
}

void loop() {
  digitalWrite(HOLD_PIN, HIGH);
  // Explicit USB serial command; never runs automatically during battery boot.
  if (Serial.available() && Serial.read() == 't') runInputDiagnostics();
  const uint32_t now = millis();
  const bool rawHigh = digitalRead(SENSE_PIN) == HIGH;
  if (rawHigh != candidateHigh) {
    candidateHigh = rawHigh;
    candidateSince = now;
  }
  bool senseChanged = false;
  if (static_cast<uint32_t>(now - candidateSince) >= DEBOUNCE_MS &&
      (!senseSettled || stableHigh != candidateHigh)) {
    if (senseSettled) ++senseEdges;
    stableHigh = candidateHigh;
    senseSettled = true;
    senseChanged = true;
    if (!stableHigh) senseLowSeen = true;
  }

  // Immediate button feedback after 5 ms debounce; no blink/long-press timing.
  // An unconnected input also reads HIGH, so green alone does not prove a press.
  const uint8_t brightness = (senseSettled && stableHigh) ? BRIGHTNESS : 0;
  static int previousBrightness = -1;
  if (brightness != previousBrightness) {
    rgbLedWriteOrdered(hardware::kRgbLed, LED_ORDER, 0, brightness, 0);
    previousBrightness = brightness;
  }

  if (senseChanged || static_cast<uint32_t>(now - lastReport) >= 1000) {
    lastReport = now;
    if (Serial) {
      Serial.printf("LATCH_BRINGUP version=3 ms=%lu hold6_cmd=HIGH hold6_read=%d raw5=%d stable5=%d low_seen=%d edges=%lu indicator=%s led_order=RGB debounce_ms=%lu\n",
                    static_cast<unsigned long>(now), digitalRead(HOLD_PIN),
                    rawHigh, stableHigh, senseLowSeen,
                    static_cast<unsigned long>(senseEdges),
                    stableHigh ? "GREEN_HIGH" : "OFF_LOW",
                    static_cast<unsigned long>(DEBOUNCE_MS));
    }
  }
  delay(2);
}
