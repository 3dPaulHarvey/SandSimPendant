# SimCircle power review before routing

12 December 2026 · JLC-01 baseline · Proposed revision only

**Select TI BQ24232RGTR for prototype costing. Change R14 to the 4.7 kΩ part already used at R11/R12.** This keeps the charger pin assignments and default USB input mode and reduces the feeder count by one. The electrical limits below still need verification before a production order. No source PCB, schematic, firmware, assembly files or order was changed.

## Parts to carry into the schematic

| Position | Selection | Reason |
|---|---|---|
| U3 | [BQ24232RGTR, C528622](https://jlcpcb.com/partdetail/C528622) | TI RGT 3 × 3 mm 16-pin + exposed pad, 4.2 V battery and 4.4 V system output, power sharing, charging with the switch off, safety timer, external NTC and USB input control. [TI orderable part](https://www.ti.com/product/BQ24232/part-details/BQ24232RGTR). |
| R14 ILIM | [0603WAF4701T5E, C23162](https://jlcpcb.com/partdetail/C23162), 4.7 kΩ 1%, 0603 | Same land pattern as 3.24 kΩ C22994. Merge with R11/R12 to order three per controller. Limits the optional resistor-selected input mode to a sensible range for this charger. |
| R13 ISET | RC0603FR-078K66L, C141682, 8.66 kΩ 1% | Retain the nominal 100 mA charge request. 10 kΩ would reduce the request to 87 mA, an undesirable compromise for one feeder. |
| R15 TMR | RT0402BRD0771K5L, C852906, 71.5 kΩ 0.1% | Preserve the long timer. Its 25 ppm/°C rating and tight tolerance keep the calculated maximum below 72 kΩ. |
| R16/R17 EN1/EN2 | 0402WGF1003TCE, C25741, 100 kΩ each | Both pins low by default. Verify at cold boot, reset, flashing, application startup and sleep. |
| C16/C17/C18 | C59782 1 µF at IN, C86038 10 µF each at BAT and OUT | Keep existing nominal values. Verify capacitance at bias, temperature and tolerance. C16 is at TI's nominal lower endpoint. C26 is across VBUS elsewhere and is not a substitute for local bypass. |
| U4, L1, C20–C23, R31/R32 | Retain TPS63802DLAR, DFE201612E-R47M=P2, converter capacitors and 56 kΩ/10 kΩ divider | Regulated 3.3 V, switched by Q1. Leave the converter and other capacitors unchanged. |
| U6, Q4/Q5, R25/R26 and associated parts | Retain BQ29700DSER, two CSD13202Q2 and two 15 mΩ shunts | Independent cell protection remains necessary. Preserve the quiet sense connection from R20 to R26 ground and separate CELL_N return at Q4. |
| J4 | External Semitec 103AT-2, thermally attached to the pouch, insulated and wired separately | Keep the real sensor. Never bypass with a fixed resistor. |

The [BQ24232 data sheet](https://www.ti.com/lit/ds/symlink/bq24232.pdf), §§6–8, and [BQ24074 data sheet](https://www.ti.com/lit/ds/symlink/bq24074.pdf) match the 17 existing U3 pad assignments. Pin 1 is TS, 2/3 BAT, 4 CE low, 5/6 EN2/EN1, 7 PGOOD open, 8 VSS grounded, 9 CHG open, 10/11 OUT, 12 ILIM, 13 IN, 14 TMR, 15 ITERM open, 16 ISET and 17 thermal ground. Update the part identity, symbol metadata, footprint identification and assembly mapping together. Retain the original U3 location if thermal review permits. The same copper can accommodate the original BQ24074 fallback after BOM and placement revalidation.

The PCB uses a custom 1.60 mm square central copper land versus TI's 1.68 mm nominal exposed pad. Preserve the four 0.30 mm thermal holes, 0.05 mm nominal mask margin and segmented paste with 53.44% coverage. Confirm mask registration, voiding, pin 1, paste release and 0.10 mm stencil with JLCPCB. The 0.18 mm narrow aperture warrants checking even at 0.12 mm stencil thickness. Keep these thermal holes separate from the general routing-via decision. See [thermal measurements](../../simcircle_jlc_rev1/review/final_thermal_geometry_measurements.json) and [prior mechanical study](../../simcircle_jlc_rev1/power_library/README.md).

## Charge and temperature limits

The [LCD-mate firmware profile](../../../../shared/BoardConfig.h) leaves GPIO36 and GPIO37 as inputs with external pulldowns. Retain that policy. A USB data connection alone does not enable more input current.

| Calculated quantity | Low | Typical | High |
|---|---:|---:|---:|
| Shared USB100 input limit | 90 mA | 95 mA | 100 mA |
| Fast charge request at R13, before limiting | 91.1 mA | 100.5 mA | 113.7 mA |
| Precharge request | 8.00 mA | 10.16 mA | 12.36 mA |
| USB100 termination threshold when enabled | 2.46 mA | 3.32 mA | 4.55 mA |
| Fast timer before automatic extension | 7.14 h | 9.53 h | 11.93 h |
| Optional ILIM with original R14, extrapolated | 422 mA | 472 mA | 524 mA |
| Optional ILIM with proposed R14 | 291 mA | 326 mA | 361 mA |

Calculations use TI's electrical characteristics, §§7.5–7.6, with nominal-temperature resistor tolerance. The 524 mA result exceeds the specified 500 mA range and signals insufficient design margin. Only EN2 high and EN1 low uses R14. USB500 remains a separate control mode. With 60°C departure from 25°C and the stated resistor temperature coefficients, the proposed ILIM screen reaches 363 mA and R15 reaches 71.68 kΩ. The charger’s USB100 termination multiplier is 3.3% typical. Power sharing can reduce charging, temporarily inhibit termination and extend the timer.

U3 provides 4.16–4.23 V battery regulation. TI's 103AT-2 example gives a **nominal 0–50°C** charging window. Combining the threshold and 72–78 µA source tolerances gives about 3.46–4.58 kΩ for hot cutoff and 25.64–30.56 kΩ for cold cutoff, before sensor and attachment errors. Test both hot and cold limits, an open lead and a shorted lead. If the pack requires a narrower window, revise the temperature control before approval. The 500 mAh, 25C label cannot establish permissible charge current, voltage or charging temperatures. Obtain the exact cell limits and protection status before charging an actual pouch.

## LCD supply decision before routing

The current [J3 pin 7](../../simcircle_jlc_rev1/design.json) is on SYS_SW. The [purchased display](../../../../HARDWARE.md) is specified for 3–5 V input. With no USB, SYS_SW follows the falling battery voltage minus path losses. Even an ideal path cannot keep it above 3 V down to U6's nominal 2.8 V cutoff. The previous [prototype observations](../../../../FINAL_WIRING.md) document flicker on a weak development-board rail and improvement with switched battery power at one operating point.

**Prefer J3 pin 7 on switched, regulated 3V3 for the new layout, contingent on verifying the actual display.** This changes one supply net and keeps the header locations, SPI signals and button positions. Check the purchased module on a regulated supply before routing. Check its minimum operating voltage, regulator dropout, backlight current, any pull-ups, level conversion, input-high requirements and sequencing with the ESP32. For the bare [GC9A01A, pp. 182–183](https://cdn-learn.adafruit.com/assets/assets/000/135/078/original/GC9A01A.pdf?1738962643=), input absolute maximum is IOVCC + 0.3 V. A module may have different input circuitry. Verify that no signal back-powers an unpowered or lower-voltage panel, even at startup or shutdown. If the actual interface requires translation, specify it before layout. If retaining SYS_SW, define and validate a cutoff above the display's minimum under load. There is no validated low-voltage cutoff for this display in the current firmware.

The [TPS63802 data sheet](https://www.ti.com/lit/ds/symlink/tps63802.pdf) gives a 500 mV feedback reference. Combining ±1% PWM reference and both ±1% divider resistors yields **3.212–3.390 V** before PFM variation, bias, temperature, wiring and transients. Check 4 µF minimum effective converter input capacitance and 7 µF minimum output at this rail. The existing 0.47 µH inductor family appears in TI table 10-2. At the representative heavy-load condition below, TI's boost equation gives approximately 1.41 A peak at 2.1 MHz and 0.376 µH. This estimate does not cover inrush, mode changes or saturation during faults.

## Current, thermal and protection screens

These are **illustrative calculations**. No physical current, temperature, stability or fault testing has occurred.

| Loaded cell | Controller + assumed LCD, both on 3V3 | Estimated battery current | SYS_SW into regulator | U3 dissipation |
|---|---:|---:|---:|---:|
| 3.7 V | 120 + 80 mA | 0.218 A | 3.645 V | 6 mW |
| 3.0 V | 120 + 80 mA | 0.270 A | 2.932 V | 9 mW |
| 2.8 V | 120 + 80 mA | 0.290 A | 2.728 V | 10 mW |
| 2.8 V | 600 + 80 mA | 1.045 A | 2.539 V | 136 mW |
| 2.8 V adverse sensitivity | 600 + 80 mA | 1.180 A | 2.387 V | 244 mW |

At 3.0 V loaded, the current J3 supply would deliver approximately **2.94 V** to the LCD for the 120 + 80 mA case. The low-cell cases are for supply-emulator analysis. They do not establish allowed cell operation. TI specifies charge-path dropout at a different operating point. The model uses 125 mΩ from typical BAT-to-OUT dropout of 62.5 mV at 500 mA and VBAT above 3 V, 62 mΩ for [Q1](https://uploadcdn.oneyac.com/attachments/userfile/3c/50/1595409088771_8893.pdf), 63.2 mΩ for protection and sensed copper, 85% conversion efficiency and 5 mA other load. The adverse case assumes 175, 100 and 75.28 mΩ respectively and 80% efficiency. Extrapolations are not guaranteed device limits. The 600 mA controller load is a stress scenario, not a measurement. At 2.8 V, nominal 0.1 V Q2 saturation and the R1/R4 divider give Q1 about 1.64–1.70 V gate drive under stress. This is below its 1.8 V resistance test point. Verify latch hold and release, on-resistance, display surge and brownout recovery with a current-limited emulator. Preserve R4 for now because changing it also shifts the button-sense margin.

With regulated LCD power, 95 mA total input, 5 mA overhead, 4.4 V system voltage and 85% efficiency, the initial break-even 3V3 load is roughly **102 mA**. A combined 80 mA load leaves about 19 mA for charging. A 120 mA load exceeds the nominal input budget and can draw down the cell while plugged in. The voltage changes when power sharing begins. Measure actual signed battery current during the games, startup and flashing. In the off state, 5 V to 3 V at 95 mA dissipates about 0.19 W in U3. The data sheet's 44.5°C/W test board implies 8.5°C reference rise. Check actual package and cell temperature inside the LCD sandwich. Do not increase charging or assume USB-only operation from these figures.

**Fault margin remains open.** BQ24232's recommended 1.5 A OUT/BAT limit and 1.7 A absolute continuous limit are lower than BQ24074's 4.5 A recommended limit. [BQ29700](https://www.ti.com/lit/ds/symlink/bq2970.pdf) senses the shunts, both [CSD13202Q2](https://www.ti.com/lit/ds/symlink/csd13202q2.pdf) FETs and copper. Its 85–115 mV discharge threshold yields illustrative trips of 1.13, 1.58 and 2.17 A for the three resistance examples in the script. These are not bounds. Neither the shunts nor U6 guarantee protection of a 1.5 A path. A sustained overload can exceed U3’s limits before cutoff. The adverse example also crosses the 85 mV threshold and could trip during a sustained heavy load.

TI specifies an overcurrent delay of 16–24 ms and a 250 µs short detector with up to 375 µs delay before gate turnoff. At an assumed 40 A for 375 µs, each shunt would absorb 9 mJ. The 3 W label does not establish pulse survival. U3 separately turns off the battery path at about 250 mV of BAT-to-OUT drop for about 250 µs, with automatic restart after about 60 ms. This is not a precise 1.5 A limiter. Quantify peak and persistent overloads, minimum loop resistance, inductive transients, hot FET safe operating area, shunt pulse rating and restart behavior with qualified equipment and a protected supply emulator. Do not short the pouch. If the fault or thermal margin cannot be verified, retain BQ24074 or redesign the limiting path before release. The original charger still requires independent cell, protection and assembly qualification.

## Optional latch revision if margin is inadequate

**Keep R1, R4, D1 and the existing switch wiring for the main candidate.** This study does not introduce a J5 net change. With the existing R1/R4 divider, a hypothetical 2.50 V SYS_RAW and 0.10 V Q2 saturation give 1.63 V across Q1 gate to source after release. Reducing R4 alone also moves the released gate toward ground. D1 may then clamp Q3's base and create a false button press. A pin-compatible Q1 with adequate guaranteed resistance at weaker drive is preferable if its other ratings and stock are suitable.

### Same-footprint experiment before adding a new topology

R4 could reuse R19's 330 Ω 0603 part ([C23138](https://jlcpcb.com/partdetail/C23138)) on a sample, with no trace changes. At 2.60 V SYS_RAW and 0.10 V Q2 saturation, Q1 drive improves from 1.70 to 1.88 V. In the adverse 1% divider corner with 0.20 V Q2 saturation, drive falls to 1.796 V, and 1.721 V at 2.50 V SYS_RAW. These voltages exclude any D1 loading. In the opposite corner, an ideal Q2 and 1% resistors yield a minimum released gate of 0.635 V versus 0.820 V originally, falling to 0.611 V with the 330 Ω option at 2.50 V SYS_RAW.

The [firmware](../../../../shared/RevBPower.h) enables GPIO5's internal pull-up. At 3.30 V and the [ESP32-S3 data sheet](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) typical 45 kΩ, Q3 must sink at least 55 µA to stay below 0.25 × VDD when released. On press the sense voltage must reach at least 0.75 × VDD. An illustrative cold 0.85 V Q3 base requirement and 3.21 V supply leave about 106 µA via R5 at its 1% high corner. Assuming forced beta 10, roughly 100 µA is available for D1 before compromising the base margin. The 330 Ω case can then put 0.215–0.239 V across D1. A guaranteed minimum Schottky forward voltage at that current and a guaranteed cold Q3 operating point are unavailable. Probe actual released and pressed levels over temperature, cable length, supply and bounce, verify boot hold, shutdown and latch release, and check Q1 losses during supply dips before accepting this alternative. The 330 Ω value alone cannot establish compliance.

An alternative requiring a local trace change is to separate the gate-hold path from the button-sense path. The following parts are **outside the main candidate BOM**.

* Use [CJ BAT54C, C2135](https://jlcpcb.com/partdetail/2492-BAT54C/C2135), a dual common-cathode SOT-23 diode, in place of BAT54W. Its catalog snapshot was $0.0236 each at 25/50, with five extras in the loss field. Use one anode on GATE, the other on Q3_BASE, and the shared cathode on a separate button wire to J5.1. Verify the exact package terminals and reverse-leakage limits against the maker’s drawing before implementing.
* **Disconnect J5.1 from the direct GATE connection** in that alternative. J5.2 remains ground. A press then pulls both anodes low through independent Schottky junctions. With the button released, Q2 can hold GATE low without a direct forward-diode path from Q3_BASE to GATE.
* In that topology alone, use [2.2 kΩ R1, C4190](https://jlcpcb.com/partdetail/C4190) shared with R20 and [0 Ω R4, C21189](https://jlcpcb.com/partdetail/C21189) shared with R29/R30. Two fewer feeder types offset the higher diode price. With Q2 at 0.10 V saturation and SYS_RAW = 2.50 V, illustrative held gate drive rises from 1.63 to 2.40 V. Typical Q2 collector current falls from 1.63 to 1.09 mA. While starting, gate drive instead depends on D1 forward drop and the remote wire/switch resistance.
* Validate startup at low cell, Q2 saturation, turnoff and hold timing, Q3 input thresholds across temperature, shared-cathode leakage after release, unpowered leakage into 3V3, wire ESD sensitivity, contact bounce and both short/long presses before considering this branch. The existing firmware's logical button behavior is the target.

The present firmware has no direct cell-voltage measurement or validated proxy for a software cutoff. The regulated MCU rail can remain healthy while the cell is depleted. A brownout reset cannot reliably detect a specific battery voltage. A deliberate earlier cutoff would require sensing or hardware changes.

## Reproduction

Run `python -B hardware/pcb/simcircle_jlc_rev2_preflight/power/check_power.py` at the repository root. It checks the baseline PCB digest, 32 part identities and pin mappings in the baseline design manifest, selected firmware constants and the U3 thermal report. It prints the calculations to standard output. It does not run a native PCB rule check, emulate the hardware or alter project files.
