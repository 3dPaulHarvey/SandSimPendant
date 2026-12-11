#define SIMCIRCLE_REV_B 1
#include "../Gravity_Sand/SandConfig.h"
#include "../shared/TiltRgbLed.h"

#include <assert.h>
#include <stdio.h>

static uint32_t clockUs = 1000000;
static unsigned writes = 0;
uint32_t micros() { return clockUs; }
uint32_t millis() { return clockUs / 1000; }
void delay(uint32_t ms) { clockUs += ms * 1000U; }
void rgbLedWriteOrdered(uint8_t, rgb_led_color_order_t, uint8_t, uint8_t, uint8_t) {
  ++writes;
}

int main() {
  motion::TiltRgbLed led;
  led.begin();
  for (int i = 0; i < 4; ++i) {
    clockUs += 50000;
    led.update(clockUs, i & 1 ? 1 : -1, i & 2 ? 1 : -1, true, clockUs);
  }
  led.setOverride(true, motion::TiltRgb(32, 0, 0));
  led.setOverride(false);
  led.begin();
  assert(writes == 0 && led.writes == 0);
  puts("Rev B RGB: initialization, tilt and override paths never allocate/write the NC LED pin.");
}
