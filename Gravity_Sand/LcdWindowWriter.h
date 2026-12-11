#ifndef GRAVITY_SAND_LCD_WINDOW_WRITER_H
#define GRAVITY_SAND_LCD_WINDOW_WRITER_H

#include <stdint.h>

#if defined(ARDUINO_ARCH_ESP32) && defined(CONFIG_IDF_TARGET_ESP32S3)
#include <SPI.h>
#include <soc/gpio_struct.h>
#include "../shared/BoardConfig.h"
#endif

namespace sand {
namespace render {

// The caller owns an active MSB-first SPI transaction with CS asserted, and
// supplies a valid nonempty window. Each bus write must finish before returning:
// DC changes here delimit command bytes and their parameters. Leave DC high for
// the following RGB565 pixels. Send both axes every time; no cached LCD state.
template <class Bus>
inline void writeGc9a01Window(Bus &bus, uint16_t x, uint16_t y,
                              uint16_t width, uint16_t height) {
  const uint16_t right = static_cast<uint16_t>(x + width - 1);
  const uint16_t bottom = static_cast<uint16_t>(y + height - 1);
  bus.dataMode(false);
  bus.write8(0x2A); // CASET: inclusive first and last columns.
  bus.dataMode(true);
  bus.write32((static_cast<uint32_t>(x) << 16) | right);
  bus.dataMode(false);
  bus.write8(0x2B); // RASET: inclusive first and last rows.
  bus.dataMode(true);
  bus.write32((static_cast<uint32_t>(y) << 16) | bottom);
  bus.dataMode(false);
  bus.write8(0x2C); // RAMWR: the next data byte is the first pixel.
  bus.dataMode(true);
}

#if defined(ARDUINO_ARCH_ESP32) && defined(CONFIG_IDF_TARGET_ESP32S3)
// Runtime frame windows only. Adafruit still initializes the panel/GPIOs and
// owns startWrite/endWrite and pixel transfers. The renderer is the sole LCD
// owner; this adapter uses that same SPIClass and does not change its settings.
class Esp32S3LcdWindowWriter {
 public:
  explicit Esp32S3LcdWindowWriter(SPIClass &spi) : spi_(spi) {}

  void setAddrWindow(uint16_t x, uint16_t y, uint16_t width, uint16_t height) {
    writeGc9a01Window(*this, x, y, width, height);
  }

  // ESP32-S3's write-one registers atomically affect only the configured DC
  // pin. This is the same register operation used by its gpio_ll_set_level.
  void dataMode(bool data) {
    if (data) GPIO.out_w1ts = kDcMask;
    else GPIO.out_w1tc = kDcMask;
  }
  void write8(uint8_t value) { spi_.write(value); }
  void write32(uint32_t value) { spi_.write32(value); }

 private:
  static_assert(hardware::kLcdDC >= 0 && hardware::kLcdDC < 32,
                "Direct LCD DC access requires an ESP32-S3 GPIO below 32");
  static constexpr uint32_t kDcMask = uint32_t(1) << hardware::kLcdDC;
  SPIClass &spi_;
};
#endif

} // namespace render
} // namespace sand

#endif
