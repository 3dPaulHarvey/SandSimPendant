# Soft latch bench test

Separate firmware for **LP0701N3-G + two 2N2222** using the
[tested breadboard wiring](../assets/wiring/fritzing-latch/README.md).
Main application and Battery_Blink remain separate. No display, IMU, or radios
are initialized; connected hardware may still draw power.

The owner confirmed battery startup, hold after release, and green button
feedback with Latch_Bringup on 2026-12-04. This shutdown test uses the same
wiring, confirmed RGB LED order, and **2 ms debounce** in the current shared
controller (reduced from the battery-tested 5 ms). The startup press is
ignored for shutdown; the next normal press/release requests OFF.
The owner subsequently confirmed that **manual ON/OFF and automatic shutdown
both passed on battery**. The same controller now lives in
[`shared/LatchController.h`](../shared/LatchController.h) and is integrated into
Gravity_Sand; full display/IMU battery operation was subsequently confirmed by
the owner. See the main application's README for the current supply routing.

## Connections

| Connection | Function |
| --- | --- |
| GPIO6 -> R2 4.7k -> Q2 base | HIGH holds power; LOW releases it |
| GPIO5 -> Q3 collector | INPUT_PULLUP: released LOW, pressed HIGH |
| Q1 source / drain | LiPo positive / ESP rear B+ |
| SPST momentary button | Q1 gate to common GND |
| R1 / R3 | 1k source-gate / 100k Q2 base-ground |
| R4 / R5 | 470 ohms gate-Q2 collector / 22k gate-Q3 base |
| Both NPN emitters | Directly to common GND |

All five resistors stay 1/8 W. GPIO6 drives Q2, not Q1's gate directly.
Match actual transistor lead order to the datasheet; diagram blocks show functions.

## Battery test

1. Unplug USB and connect the battery through the latch circuit. Press the
   momentary button through startup until the LED lights green, then release.
   This startup press is ignored for shutdown.
2. Steady blue means running; it should stay powered after release. Allow at
   least three seconds after startup before the manual shutdown check.
3. Press again: green means the new press was detected. Release: after 2 ms of
   stable release, GPIO6 goes LOW to let the latch cut battery power.
4. Start again and leave it alone. Automatic cutoff is approximately **one minute**
   plus a two-second startup/USB guard. A held physical button overrides cutoff;
   releasing it should then remove power without re-latching.

Edit `AUTO_OFF_MINUTES` near the top of the sketch to change the timer; 0 disables
it. This is an elapsed run timer, not an inactivity timer. It restarts while a USB
data host is detected, giving a full minute after the two-second disconnect guard.
There is no deep sleep or automatic wakeup.

Persistent green after release means GPIO5 has not settled LOW. Check Q3 wiring,
R4/R5, and actual GPIO5 voltage. The timer still releases GPIO6 if GPIO5 stays HIGH.
LED-off alone does not establish electrical cutoff: measure rear B+/3V3 and
off-state battery current. LP0701 load-drop checks in the wiring notes still apply.

## USB and serial

An awake computer connection keeps GPIO6 HIGH; released/running is steady blue
and pressed is green. An OFF
request then shows purple and waits until USB data activity has been absent for
two seconds. Pending requests survive USB reconnect; reset or serial `r` starts
a fresh test. If USB returns while shutdown is pending, GPIO6 goes HIGH again
to enable the charge path, then LOW when the host disappears.

**USB detection is limited to an awake data host.** `HWCDC::isPlugged()` uses USB
SOF packets, so a wall charger, power bank, power-only cable, or suspended host
without frames is not detected. Use battery alone for cutoff tests; this sketch
does not guarantee charging from those sources. GPIO3 remains untouched because
the board's factory divider is unconfirmed. See
[Espressif's connection API](https://github.com/espressif/esp-idf/blob/master/components/esp_driver_usb_serial_jtag/include/driver/usb_serial_jtag.h).

Serial at 115200 reports state, raw GPIO5, commanded GPIO6, USB guard, remaining
time, and reason once a second. Commands need no newline:

| Command | Action |
| --- | --- |
| `s` | Status |
| `o` | Request OFF through the USB guard |
| `r` | Reassert HOLD and restart test, including startup-release suppression |

`HOLD_RELEASED` reports a software command, not a measured voltage/current.
Serial never blocks startup and is not required on battery.

## Build and upload

```powershell
.\tests\run-soft-latch-native.ps1
.\Soft_Latch_Test\upload.ps1 -BuildOnly
.\Soft_Latch_Test\upload.ps1 -Port COM32
python .\tests\check-soft-latch-device.py --port COM32
```

The device check requires an awake USB host. It checks telemetry and a deferred
serial OFF request, then restarts the test for battery use. Physical button and
battery cutoff remain manual checks. Logs go in ignored `build/Soft_Latch_Test`.
Restore the main application with `.\upload-sand.ps1 -Port COM32`; it now uses
the same power controller. Its power serial commands are **uppercase `P/O/R`**,
because lowercase `s/o/r` already have other main-application functions. Main
operation retains the tilt LED, with green pressed and purple USB-pending
overrides; it does not use this standalone sketch's steady-blue running light.

## Verification on 2026-12-04

Current shared controller: native checks passed at 2 ms, including sampled 1 ms
bounce rejection and acceptance at exactly 2 ms on both press and release. Startup
suppression, timer, USB deferral/reconnect, rollover, and reset still pass. The
standalone sketch has not been reflashed at 2 ms; the following upload record is
the earlier 5 ms bench test.

Earlier version-2 upload at 5 ms: native checks passed with sampled 4 ms bounce rejection and
5 ms acceptance/cutoff, plus startup suppression, timer, held-button no-relatch,
USB deferral/reconnect, rollover, and reset. Build: 298430 bytes program, 22368
bytes global RAM. All four flash hashes and reset passed on COM32.

Live USB checks confirmed version 2, `debounce_ms=5`, `auto_off_ms=60000`, RGB
order, GPIO5 LOW, RUN state, GPIO6 HIGH command, a deferred serial OFF request,
and reset back to RUN with no pending shutdown. The serial port was closed.
Battery startup/hold/button sensing passed in Latch_Bringup, and the owner then
reported that this standalone sketch's **manual and timed shutdown both passed**
with USB disconnected. Off-current measurements and charging validation were
not part of that report. Evidence for the software/USB checks:
`build/Soft_Latch_Test/native-test.log`, `upload.log`,
`reset.log`, and `device-check.log`.

Earlier version-1 checkpoint:

Native logic checks passed for startup suppression, button bounce, fresh
press/release cutoff, timer cutoff with a held button, USB deferral/reconnect,
timer restart after USB, clock rollover, and reset. The ESP32 build used 298406
bytes of program storage and 22368 bytes of global RAM. Upload to COM32 passed
all flash hash checks and the reset sequence.

Live serial telemetry confirmed increasing uptime, GPIO6 commanded HIGH, active
USB guard, a deferred serial OFF request, and successful test reset. GPIO5 read
HIGH throughout, leaving the final state WAIT_RELEASE. Therefore physical button
release/detection, electrical latch hold, and battery cutoff were **not yet verified at that earlier checkpoint**.
If the switch is released, check Q3/R4/R5 and common ground; do not reverse the
software polarity to hide this reading. The serial port was closed after testing.
