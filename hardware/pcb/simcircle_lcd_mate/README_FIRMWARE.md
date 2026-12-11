# LCD-mate firmware profile

This board uses the same electrical GPIO assignments as RevB, but its IMU is mounted on the rear at native KiCad0degrees. Build with **both** `SIMCIRCLE_REV_B=1` and `SIMCIRCLE_LCD_MATE=1`; the latter alone is rejected. Use the repository-root compile-only helper:

```powershell
.\build-lcd-mate-firmware.ps1 -Sketch Gravity_Sand
.\build-lcd-mate-firmware.ps1 -Sketch MPU_Visualizer
```

The existing prototype and RevB profiles retain their behavior. The new profile uses swap=true,flipX=false,flipY=true to preserve the baseline screen response when rear placement preserves chipX and reverses chipY/Z. Raw accelerometer and gyro vectors remain in the same physical chip frame. The visualizer's flat calibration expects DISPLAY UP (chip down). Confirm real LCD rotation with four-direction tilt after assembly.

Saved screen mapping uses `gravity-mate`; raw ICM calibration uses `motion-mate`, separate from existing profiles. Both sketches successfully compiled with4MB DIO flash and2MB QSPI PSRAM enabled. Native tests cover four-direction physical tilt equivalence, face-down flat calibration, unchanged raw axes and old profiles, GPIO/charger/no-RGB behavior and invalid profile rejection; existing motion and power regressions also pass. No hardware was flashed.

Gravity_Sand uses1,066,292 bytes of its1,310,720-byte app slot. Its exact remaining static `dram0_0_seg` linker margin is only **1,672 bytes** (340,088/341,760 used/reserved, including the IRAM-overlap reservation). Arduino's42,376-byte summary difference is not that linker margin or measured runtime heap. Runtime heap/DMA availability and PSRAM initialization remain unmeasured. MPU_Visualizer uses366,624 bytes flash and29,792 bytes reported static RAM. See `reference/firmware_validation.json` for exact source/binary/map hashes and limitations.

TP1 EN, TP2 BOOT and TP3 GND are flat rear-side service contacts. To enter ROM USB download, hold the remote POWER switch, short BOOT to GND, briefly short EN to GND, then release BOOT after ROM entry. Keep POWER held while flashing; the ROM does not assert the firmware power latch. There are no onboard boot/reset switches.

The full application source lives in the surrounding SimCircle repository, not this PCB ZIP. This is a build-tested orientation profile, not physical board validation. There is no firmware upload or production programming image in this package.
