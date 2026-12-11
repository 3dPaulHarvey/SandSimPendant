#define SIMCIRCLE_REV_B 1
#define ARDUINO_USB_MODE 1
#define ARDUINO_USB_CDC_ON_BOOT 1
#include "../shared/RevBPower.h"
#include <assert.h>
#include <stdio.h>
#include <vector>

struct Event { char operation; int pin, value; };
static std::vector<Event> events;
static uint32_t now;
static bool pressed, usb, hold;
uint32_t millis() { return now; }
bool HWCDC::isPlugged() { return usb; }
int gpio_set_level(gpio_num_t pin, unsigned level) {
  assert(pin == 6 && level == 1);
  events.push_back({'p', pin, int(level)});
  hold = level;
  return 0;
}
void pinMode(uint8_t pin, uint8_t mode) {
  assert((pin == 6 && mode == OUTPUT && hold) || (pin == 5 && mode == INPUT_PULLUP));
  events.push_back({'m', pin, mode});
}
void digitalWrite(uint8_t pin, uint8_t value) {
  assert(pin == 6);
  events.push_back({'w', pin, value});
  hold = value == HIGH;
}
int digitalRead(uint8_t pin) { assert(pin == 5); return pressed ? HIGH : LOW; }
static bool update(RevBPower &power, uint32_t time, bool button, bool host = false) {
  now = time; pressed = button; usb = host;
  const bool permitted = power.update();
  assert(permitted == hold); // Loop's render gate follows the actual HOLD command.
  return permitted;
}

int main() {
  RevBPower battery;
  now = 0; pressed = true; usb = false; hold = true; // CORE hook has run.
  battery.begin();
  assert(events.size() == 4);
  assert(events[0].operation == 'p' && events[0].pin == 6);
  assert(events[1].operation == 'm' && events[1].pin == 6);
  assert(events[2].operation == 'w' && events[2].value == HIGH);
  assert(events[3].operation == 'm' && events[3].pin == 5);
  assert(update(battery, 3000, true));
  assert(update(battery, 3010, false));
  assert(update(battery, 3012, false)); // Startup release arms without shutting down.
  assert(update(battery, 900000, false)); // No diagnostic auto-off timer.
  assert(update(battery, 900010, true));
  assert(update(battery, 900012, true));
  assert(update(battery, 900020, false));
  assert(!update(battery, 900022, false));
  assert(!update(battery, 900030, true)); // No accidental relatch after cutoff.

  RevBPower connected;
  now = 0; pressed = false; usb = true;
  connected.begin();
  assert(update(connected, 3, false, true));
  assert(update(connected, 10, true, true));
  assert(update(connected, 12, true, true));
  assert(update(connected, 20, false, true));
  assert(update(connected, 22, false, true)); // OFF deferred while host active.
  assert(update(connected, 2021, false));
  assert(!update(connected, 2022, false)); // Exact existing two-second USB grace.
  puts("PASS: RevB GPIO5/6 adapter, preloaded HOLD, startup release, no timer, button cutoff, USB grace and render gate.");
}
