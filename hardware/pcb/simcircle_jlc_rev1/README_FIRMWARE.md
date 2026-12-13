# Firmware for the JLC-01 controller

Build the existing SimCircle application with both `SIMCIRCLE_REV_B=1` and
`SIMCIRCLE_LCD_MATE=1`. U2 remains rear-mounted at native KiCad 0 degrees.
The routed LCD profile uses RST GPIO9, CS GPIO8, DC GPIO7, MOSI GPIO4 and SCK GPIO2.
Charger EN1/EN2 use GPIO36/GPIO37 with the existing 100k external pulldowns.
I2C SDA/SCL use GPIO33/GPIO34 with the existing external pull-ups.

| Signal | Routed GPIO | U1 pad |
|---|---:|---:|
| LCD_RST | 9 | 14 |
| LCD_CS | 8 | 13 |
| LCD_DC | 7 | 12 |
| LCD_MOSI | 4 | 9 |
| LCD_SCK | 2 | 7 |
| USB_EN1 | 36 | 41 |
| USB_EN2 | 37 | 42 |
| IMU_SDA | 33 | 38 |
| IMU_SCL | 34 | 39 |

Earlier wired/RevB profiles retain their original GPIO assignments. Use firmware
built from the matching routed profile; the earlier LCD placement binary differs.
The LCD-mate IMU mapping is swap=true, flipX=false, flipY=true; its flat calibration
expects the display facing upward. Verify all four tilt directions on hardware.

From the surrounding repository, the compile-only helper is:

```powershell
.\build-lcd-mate-firmware.ps1 -Sketch Gravity_Sand
.\build-lcd-mate-firmware.ps1 -Sketch MPU_Visualizer
```

Use the 4 MB flash / 2 MB QSPI PSRAM configuration for ESP32-S3FH4R2.
Both applications were freshly compiled with the routed GPIO profile; see
the original routed project's `reference/firmware_routed_validation.json` for source/build hashes and tests.
Gravity_Sand uses 1,066,064 bytes of its 1,310,720-byte app slot. Its internal DRAM linker margin is 1,664 bytes (340,096/341,760 used/reserved). That is a static linker limit, not a measurement of runtime free heap. MPU_Visualizer uses 366,624 bytes flash and 29,792 bytes reported static RAM.
Build success does not measure runtime heap, DMA buffers or PSRAM initialization.
This staging step does not compile or flash firmware; no hardware was flashed.

Saved LCD mapping uses `gravity-mate`; raw ICM calibration uses `motion-mate`.
The default prototype and older Rev B profiles are separate. Native USB uses
the ESP32 hardware; no external USB/serial bridge is fitted. The charger GPIOs
still leave the total USB input limit at 100 mA until a power-source policy exists.

TP1 EN, TP2 BOOT (marked B) and TP3 GND are flat rear service contacts. ROM programming
requires holding the remote POWER switch because the ROM does not assert the
application's power latch. There are no onboard BOOT/RESET switches.

Application sources and firmware images are not part of this PCB package.
Actual display, IMU orientation, memory, button, latch, USB and charging operation
must be verified on the assembled prototype.

This JLC-01 revision preserves the MCU, IMU and GPIO assignments. It does not change or rebuild the application firmware; the build measurements above belong to the preceding routed revision.
