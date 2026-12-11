#pragma once

// Include from exactly one sketch .cpp; keeps the audited early register hook shared.
#include "PowerHoldStartup.h"

#include <esp_arduino_version.h>
#include <esp_cpu.h>
#include <esp_idf_version.h>
#include <esp_private/startup_internal.h>
#include <esp_timer.h>
#include <soc/gpio_reg.h>
#include <soc/gpio_sig_map.h>
#include <soc/io_mux_reg.h>
#include <soc/rtc_io_reg.h>
#include <soc/soc.h>
#include "BoardConfig.h"

// This intentionally uses a private startup hook and S3-specific registers.
// Re-audit startup ordering/registers before changing the board or SDK version.
#if !defined(CONFIG_IDF_TARGET_ESP32S3) || \
    ESP_IDF_VERSION != ESP_IDF_VERSION_VAL(5, 5, 5) || \
    ESP_ARDUINO_VERSION != ESP_ARDUINO_VERSION_VAL(3, 3, 12)
#error "Revalidate direct power-hold startup for this board/SDK before building."
#endif
static_assert(hardware::kPowerHold == 6, "Direct register path requires GPIO6");
static_assert(CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ == 240, "Revalidate startup cycle timing");

namespace {
bool earlyAsserted = false;
bool heldAtConstructor = false;
uint32_t earlyHoldCycles = 0;
uint32_t coreToConstructorUs = 0;
uint32_t constructorUs = 0;

// First CORE component hook on CPU0, ahead of heap, esp_timer, all C++
// constructors, Arduino initialization, and setup(). The ROM, bootloader and
// IDF port/clock initialization still precede it. No drivers, locks or heap here.
ESP_SYSTEM_INIT_FN(assert_power_hold, CORE, BIT(0), 0) {
  REG_SET_BIT(GPIO_CLOCK_GATE_REG, GPIO_CLK_EN);
  REG_WRITE(GPIO_OUT_W1TS_REG, BIT(6));  // Preload HIGH; never write the whole port.
  REG_CLR_BIT(GPIO_PIN6_REG, GPIO_PIN6_PAD_DRIVER | GPIO_PIN6_INT_ENA_M |
      GPIO_PIN6_INT_TYPE_M | GPIO_PIN6_WAKEUP_ENABLE);
  REG_WRITE(GPIO_FUNC6_OUT_SEL_CFG_REG, SIG_GPIO_OUT_IDX);

  uint32_t mux = REG_READ(IO_MUX_GPIO6_REG);
  mux &= ~(MCU_SEL_M | FUN_PU | FUN_PD | SLP_SEL);
  mux |= (PIN_FUNC_GPIO << MCU_SEL_S) | FUN_IE;
  REG_WRITE(IO_MUX_GPIO6_REG, mux);
  REG_CLR_BIT(RTC_IO_TOUCH_PAD6_REG, RTC_IO_TOUCH_PAD6_MUX_SEL);
  REG_WRITE(GPIO_ENABLE_W1TS_REG, BIT(6));
  earlyHoldCycles = esp_cpu_get_cycle_count();

  // Configuration readback only; physical voltage still needs measurement.
  earlyAsserted = (REG_READ(GPIO_OUT_REG) & BIT(6)) &&
      (REG_READ(GPIO_ENABLE_REG) & BIT(6)) &&
      REG_GET_FIELD(IO_MUX_GPIO6_REG, MCU_SEL) == PIN_FUNC_GPIO &&
      !(REG_READ(RTC_IO_TOUCH_PAD6_REG) & RTC_IO_TOUCH_PAD6_MUX_SEL);
  return ESP_OK;
}

// esp_timer is unavailable in CORE priority 0. This later checkpoint runs on
// the same CPU0 at the same 240 MHz; unsigned cycle subtraction handles wrap.
// It measures CORE-to-constructor lead, assuming normal startup <17.9 seconds.
// The link map places this checkpoint just before the sketch's global objects.
void __attribute__((constructor(101))) recordPowerHoldCheckpoint() {
  const uint32_t constructorCycles = esp_cpu_get_cycle_count();
  constructorUs = static_cast<uint32_t>(esp_timer_get_time());
  coreToConstructorUs = (constructorCycles - earlyHoldCycles) / CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ;
  heldAtConstructor = earlyAsserted && (REG_READ(GPIO_OUT_REG) & BIT(6)) &&
      (REG_READ(GPIO_ENABLE_REG) & BIT(6)) && (REG_READ(GPIO_IN_REG) & BIT(6));
}
}  // namespace

namespace powerhold {
bool earlyStartupAsserted() { return earlyAsserted; }
bool heldAtConstructorCheckpoint() { return heldAtConstructor; }
uint32_t coreToConstructorMicros() { return coreToConstructorUs; }
uint32_t constructorCheckpointMicros() { return constructorUs; }
}  // namespace powerhold
