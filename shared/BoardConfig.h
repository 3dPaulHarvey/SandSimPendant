#ifndef SIMCIRCLE_BOARD_CONFIG_H
#define SIMCIRCLE_BOARD_CONFIG_H

#include <stdint.h>

#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
#if !defined(SIMCIRCLE_REV_B) || !SIMCIRCLE_REV_B
#error "SIMCIRCLE_LCD_MATE requires SIMCIRCLE_REV_B=1 for the ICM, power latch and charger profile"
#endif
#endif

// The wired Super Mini prototype is the default. SIMCIRCLE_REV_B selects the
// bare ESP32-S3FH4R2 PCB with regulated-3V3 ICM-42670-P, BQ24074 charger and
// remote button wire pads. Shared display/button/latch numbers are raw GPIOs.
namespace hardware {

#if defined(SIMCIRCLE_REV_B) && SIMCIRCLE_REV_B
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
constexpr const char *kBoardName = "SimCircle LCD Mate / ESP32-S3FH4R2";
#else
constexpr const char *kBoardName = "SimCircle Rev B / ESP32-S3FH4R2";
#endif
constexpr bool kRgbLedPresent = false; // GPIO48 is NC; no RGB LED is fitted.
constexpr uint8_t kImuCompatibilityId = 0; // ICM driver strictly requires 0x67.
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
// Routed LCD mate: upper-side GPIOs remain free on the exact FH4R2 Quad memories.
constexpr int kChargerEn1 = 36;
constexpr int kChargerEn2 = 37;
#else
constexpr int kChargerEn1 = 14;
constexpr int kChargerEn2 = 15;
#endif
constexpr unsigned kChargerInputLimitMa = 100;
// EN1/EN2 each have a 100k external pulldown. Leave both pins as inputs:
// LOW/LOW selects the BQ24074's 100mA USB input limit. An attached HWCDC host
// does not authorize more current. No USB power-contract policy exists here.
constexpr bool chargerControlPin(int pin) { return pin == kChargerEn1 || pin == kChargerEn2; }
#else
constexpr const char *kBoardName = "Aideepen ESP32-S3 Super Mini";
constexpr bool kRgbLedPresent = true;
// This replacement GY-521 reports undocumented ID 0x75. Only that explicit
// compatibility ID is permitted after readback; genuine MPU identity 0x68 works.
constexpr uint8_t kImuCompatibilityId = 0x75;
constexpr bool chargerControlPin(int) { return false; }
#endif

#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
// Match the MCU escape order to the fixed LCD header without crossing bundles.
constexpr int kLcdCS = 8;
constexpr int kLcdDC = 7;
constexpr int kLcdReset = 9;
constexpr int kLcdClock = 2;
constexpr int kLcdMosi = 4;
#else
constexpr int kLcdCS = 1;
constexpr int kLcdDC = 2;
constexpr int kLcdReset = 8; // GPIO4 remains unused, preserving the prototype's map.
constexpr int kLcdClock = 7;
constexpr int kLcdMosi = 9;
#endif
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
// Short upper-side I2C route. These GPIOs are free with FH4R2 Quad memories.
constexpr int kI2cSda = 33;
constexpr int kI2cScl = 34;
constexpr bool routedImuPin(int pin) { return pin == 33 || pin == 34; }
#else
constexpr int kI2cSda = 12;
constexpr int kI2cScl = 13;
constexpr bool routedImuPin(int) { return false; }
#endif
constexpr int kButtonPrimary = 10;
constexpr int kButtonSecondary = 11; // Randomize button.
constexpr int kPowerButton = 5; // Q3 collector: HIGH when the latch button is pressed.
constexpr int kPowerHold = 6;   // R2 -> Q2 base: HIGH holds the battery latch on.
constexpr int kRgbLed = 48;
constexpr int kDisplaySize = 240;
constexpr uint32_t kLcdSpiHz = 20000000; // Shared conservative SPI rate.
constexpr uint32_t kI2cHz = 400000;

// Mapping acts only on screen projection; raw accel/gyro stay in chip axes.
// Confirm physical LCD orientation with four-direction tilt after assembly.
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
// U2 B.Cu at native 0deg: (x,y,z) becomes (x,-y,-z) versus RevB F.Cu 0deg.
// This preserves the established screen response (old ay,-old ax).
constexpr bool kImuSwapAxes = true;
constexpr bool kImuFlipX = false;
constexpr bool kImuFlipY = true;
constexpr bool kImuCalibrationFaceDown = true; // LCD up; rear chip faces down.
constexpr const char *kMountPreferencesNamespace = "gravity-mate";
#else
// Existing prototype/RevB defaults and saved adjustments remain unchanged.
constexpr bool kImuSwapAxes = true;
constexpr bool kImuFlipX = true;
constexpr bool kImuFlipY = true;
constexpr bool kImuCalibrationFaceDown = false; // Legacy diagnostic chip-up pose.
constexpr const char *kMountPreferencesNamespace = "gravity-sand";
#endif

// Display/button/latch peripherals stay within header GPIOs 1..13. Routed LCD
// Mate I2C uses 33/34; charger controls use 36/37 (14/15 on legacy RevB). GPIO3 is
// strapping; native USB remains reserved. The wired prototype is unchanged.
constexpr bool usableHeaderPin(int pin) { return pin >= 1 && pin <= 13 && pin != 3; }
constexpr int kPeripheralPins[] = {kLcdCS, kLcdDC, kLcdReset, kLcdClock,
                                 kLcdMosi, kI2cSda, kI2cScl,
                                 kButtonPrimary, kButtonSecondary,
                                 kPowerButton, kPowerHold
#if defined(SIMCIRCLE_REV_B) && SIMCIRCLE_REV_B
                                 , kChargerEn1, kChargerEn2
#endif
};
constexpr int kPeripheralPinCount = sizeof(kPeripheralPins) / sizeof(kPeripheralPins[0]);
constexpr bool validPins(int index = 0) {
  return index == kPeripheralPinCount ||
         ((usableHeaderPin(kPeripheralPins[index]) || routedImuPin(kPeripheralPins[index]) ||
           chargerControlPin(kPeripheralPins[index])) && validPins(index + 1));
}
constexpr bool differentFromRest(int first, int second) {
  return second == kPeripheralPinCount ||
         (kPeripheralPins[first] != kPeripheralPins[second] &&
          differentFromRest(first, second + 1));
}
constexpr bool uniquePins(int index = 0) {
  return index == kPeripheralPinCount ||
         (differentFromRest(index, index + 1) && uniquePins(index + 1));
}
static_assert(validPins(), "Use the selected board profile's non-strapping peripheral GPIOs");
static_assert(uniquePins(), "LCD, IMU, buttons, latch and charger controls must have distinct GPIOs");

}  // namespace hardware

#endif
