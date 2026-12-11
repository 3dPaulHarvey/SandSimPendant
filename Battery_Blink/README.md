# Battery blink test

Separate basic test for the ESP32-S3 Super Mini and the proposed battery latch.
The onboard addressable LED on GPIO48 blinks green: one second on, one second
off, at brightness 16/255. GPIO6 is driven HIGH at the start of setup and stays
HIGH to hold the latch on. GPIO5 uses INPUT_PULLUP, matching the button circuit.

There is no timer or button-triggered shutdown in this test. It does not start
the display, IMU, Wi-Fi, or Bluetooth, so its battery runtime does not represent
the full pendant application. Connected peripheral hardware can still draw power.
Serial heartbeat output at 115200 is optional; the sketch never waits for USB.

Uploaded to COM32 on 2026-12-04. Flash hash verification passed, followed by nine
consecutive alternating ON/OFF serial records with increasing uptime. These
checks confirm the running sketch over USB; battery-only operation remains a
physical test.

```powershell
.\Battery_Blink\upload.ps1 -BuildOnly
.\Battery_Blink\upload.ps1 -Port COM32
```

For a battery-only check, unplug USB and hold the power button through startup
until the LED starts blinking, then release. This sketch holds power continuously.
USB can independently power the ESP, so a USB-powered blink does not establish
that the battery latch or charging path works. Pinout and LP0701 voltage-drop
checks remain as described in the wiring notes.

Build/upload settings come from the shared uploader. Logs are saved in the
ignored `build/Battery_Blink` folder. A pre-test flash backup was attempted on
2026-12-04: the first read failed, and a much slower retry was cancelled before
completion to proceed with the upload. There is no usable pre-test backup. The
main application source remains separate; use `upload-sand.ps1` to build and
restore the current fluid/game application when done.
