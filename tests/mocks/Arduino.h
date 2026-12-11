#ifndef SIMCIRCLE_TEST_ARDUINO_H
#define SIMCIRCLE_TEST_ARDUINO_H

#include <stdint.h>

// Deterministic clock, supplied by the driver test translation unit.
uint32_t millis();
uint32_t micros();
void delay(uint32_t milliseconds);

// GPIO calls supplied by the Rev B power-adapter test.
#define LOW 0
#define HIGH 1
#define OUTPUT 3
#define INPUT_PULLUP 5
void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t level);
int digitalRead(uint8_t pin);

// Match the ESP32 core's ordered RGB API for the LED adapter host tests.
enum rgb_led_color_order_t {
  LED_COLOR_ORDER_RGB, LED_COLOR_ORDER_BGR, LED_COLOR_ORDER_BRG,
  LED_COLOR_ORDER_RBG, LED_COLOR_ORDER_GBR, LED_COLOR_ORDER_GRB
};
#define RGB_BUILTIN_LED_COLOR_ORDER LED_COLOR_ORDER_GRB
void rgbLedWriteOrdered(uint8_t pin, rgb_led_color_order_t order,
                        uint8_t red, uint8_t green, uint8_t blue);

#endif
