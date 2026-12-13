# U2 preflight for ICM-42607-C

**Choose TDK ICM-42607-C, [JLCPCB C2879807](https://jlcpcb.com/partdetail/C2879807), for the prototype candidate.** Keep Standard bottom-side assembly, U2 position, routing, axis mapping, pull-ups and bypass parts. Physical qualification and the real firmware change are pending. The existing production profile would reject this sensor.

## Hardware fit

The [candidate datasheet DS-000398 rev. 1.0](https://atta.szlcsc.com/upload/public/pdf/source/20210820/C2879807_61BF821874ACAC6762CAFA3579D953BD.pdf) and the [archived baseline DS-000451 rev. 1.0](../../simcircle_rev_b/reference/icm42670_datasheet_v1.0_mirror.pdf) agree on the electrical interface and package. Compare pages 10–13 and 18–20 in both, then pages 35–37 in the candidate and 36–38 in the baseline. The live driver cites a later DS-000451 revision. The automated comparison uses the archived revision identified by its digest in the [results](imu_results.json).

- The native JLC-01 board has 14 matching contacts, 0.50 mm pitch, 0.475 × 0.25 mm lands and a central copper keepout. Both devices have nominal 3.00 × 2.50 × 0.76 mm bodies. Keep the current rear orientation at the KiCad position (91.410, 93.115) mm. Confirm actual pin 1 on JLC's bottom-side placement view and verify the proposed part marking I426C if visible. The old part marking is I460P.
- Pin 1 selects the 7-bit I²C address 0x68. Pins 5, 8 and 12 connect to 3.3 V, 6 and 7 to ground, 13 to SCL, 14 to SDA. Pins 2, 3, 4, 9, 10 and 11 remain unused. The firmware polls data-ready status over I²C. The interrupts are unwired, so wake behavior relies on the existing host polling scheme.
- Keep C13 at 10 nF, C14 at 100 nF and C15 at 2.2 µF, plus R11 and R12 at 4.7 kΩ. Verify 400 kHz bus rise times on the prototype. Retain the copper keepout and current paste geometry pending assembly review.
- The embedded KiCad footprint description still points to an ST LGA example. In the new revision replace that metadata and update the symbol, value, MPN, JLC code, datasheet, footprint name and placement review materials. The numeric comparison used the actual copper and nets.

Both sensors specify typical 100 µg/√Hz accelerometer noise and 0.007 °/s/√Hz gyro noise at 10 Hz. Both quote 0.55 mA typical six-axis low-noise current at the datasheet test conditions of 1.8 V and 25 °C. Expect similar performance for the same operating settings. Verify at the actual 3.3 V supply.

## Driver compatibility and host checks

All 25 bank-0 register addresses used by the SimCircle driver match in name and access mode. Of those, 24 have identical documented reset values. The sole reset difference is the identity at 0x75. The [per-address results](imu_results.json) include the page references and hashes of both documents.

| Register | Firmware setting or interpretation |
|---|---|
| 0x75 | Require 0x61 for the new profile. The original profile requires 0x67. |
| 0x02 and 0x3A | Soft reset with bit 4, wait 10 ms and check the reset-complete flag |
| 0x1F | Low-noise accel and gyro, lower nibble 0x0F. The 50 ms startup delay covers the documented 200 µs write exclusion and 45 ms minimum gyro-on period. |
| 0x20 and 0x21 | ±500 °/s, ±4 g at 200 Hz (0x48) or 100 Hz (0x49) |
| 0x23 and 0x24 | Low-pass filter fields 4 and 7 select 53 Hz and 16 Hz respectively |
| 0x35 and 0x36 | Big-endian sensor words, I²C only, PLL when available |
| 0x39 | Read-to-clear data-ready flag in bit 0 |
| 0x09–0x16 | 14-byte burst in temperature, accelerometer and gyroscope order. Scales are 8,192 LSB/g and 65.5 LSB per °/s. |

The [verification script](check_imu.py) copied the necessary source files into an isolated temporary tree. Both the baseline and the candidate passed the driver and LCD-mate suites, **four runs total**. Only the expected sensor identity, diagnostic name and calibration namespace changed in the copied firmware. Tests used the existing simulated I²C device with the candidate ID and adapted expectations. They covered wrong-ID rejection before writes, reset and register readback, startup timing, range and filter selection, stale or corrupt data, conversion races, reconnect, calibration isolation, four-direction mapping and shake calculations. Input hashes were unchanged.

For the eventual implementation, keep the old profile selectable. Add a distinct candidate profile in `shared/BoardMotion.h` and `shared/ICM42670Motion.h`, use a separate calibration namespace such as `motion-607-mate`, adjust diagnostics and add regression coverage for both IDs. Never load the previous unit's offsets into a new sensor. Build and flash only after selecting the matching board version.

Run the following from the repository root with Python, PyMuPDF, network access and a C++11-capable g++ compiler. Omit `--datasheets` for offline host and board checks. Use `--compiler PATH` to override the compiler.

```powershell
python -B hardware/pcb/simcircle_jlc_rev2_preflight/imu/check_imu.py --datasheets
```

## Remaining checks

The simulation exercises host logic with a register model. The ESP32 firmware has not been rebuilt or flashed. Verify I²C identity and register readback on first power-up, then calibrate with the display face up. Check signs and scale in four tilt directions, stationary drift, shake versus rotation, game input, wake from rest and reconnection after power cycling. Inspect assembly orientation and verify inspection fees in the actual JLCPCB order.
