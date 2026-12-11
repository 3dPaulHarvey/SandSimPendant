# SimCircle component and power review

Reviewed 2026-12-10 against the current LCD-mating circuit and routed-profile firmware. This is a design estimate; the custom board has not been built and no trustworthy whole-system current measurement is recorded for the wired prototype.

## What the custom board contains

| Subsystem | Main parts | What changed |
|---|---|---|
| Processor and memory | ESP32-S3FH4R2 | Replaces the development board. This package contains 4 MB flash and 2 MB PSRAM; separate memory ICs are unnecessary. |
| Processor support | 40 MHz crystal, clock network, bypass capacitors, boot/reset resistors | These surrounding parts were provided by the development board and must be fitted on our PCB. |
| Motion sensor | ICM-42670-P, bypass capacitors, I2C pull-ups | Replaces the GY-521 with a different sensor and its corresponding firmware driver. |
| Shared 3.3 V supply | TPS63021, inductor, capacitors | Provides regulated power to both processor and IMU, stepping battery voltage down or up as needed. A separate IMU regulator is unnecessary. |
| Charging and load sharing | BQ24074 and programming components | Provides separate battery and system connections, including charging while the system latch is off. |
| Cell protection | BQ29700, two MOSFETs, two 33 milliohm resistors | Adds explicit voltage/current protection; protection on the existing pouch is unconfirmed. |
| Battery temperature sensing | External 103AT-2 thermistor | Requires a sensor thermally attached and electrically insulated from the battery pouch, with two wires to J4. |
| Power button and latch | DMP2035U, two MMBT3904, BAT54GW and resistors | Recreates the existing latch with surface-mount parts. The diode is not an LED. |
| USB | USB-C connector, ESD protection, CC and data resistors | Supports native ESP32 USB programming/data without a separate USB-to-serial IC. |
| External interfaces | LCD mating holes and three remote-button pairs | Retains the purchased LCD PCB, driver and backlight. POWER/GAME1/GAME2 remain remote switches. |
| Routing crossovers | R29/R30, fitted zero-ohm resistors | Lets the two game-button traces cross other copper on the two-layer board. These are fixed assembly parts; the user buttons remain at J6/J7. |

The original development board's exact regulator and charger ICs, and the GY-521's complete supporting circuit, have not been traced. These are standard IC application circuits integrated on our board. See the [current BOM](simcircle_lcd_mate_routed/bom.csv), [Espressif datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf), [TPS63021 datasheet](https://www.ti.com/lit/ds/symlink/tps63021.pdf) and [BQ2970 protection overview](https://www.ti.com/product/BQ2970).

There is no fuel gauge, MCU battery-voltage divider, current monitor, or firmware charging-status connection. Charger CHG/PGOOD outputs are unconnected. The protection resistors do not provide a software current reading. No indicator LEDs or antenna circuitry are fitted; the screen backlight remains. Its seven-pin interface does not expose an independent backlight control.

The routed firmware profile changes the LCD, I2C and charger-control GPIO assignments to suit the layout. GAME1 and GAME2 retain GPIO10 and GPIO11. Both applications compile with this profile; assembled operation is still untested. Four resistors (R3, R4, R29 and R30) occupy the LCD-facing side; the other 67 SMT parts and USB occupy the rear. This adds a second assembly-side operation and requires checking the provisional display gap. Package and placement changes do not raise the charging-current setting or add memory chips.

## Charging and operating simultaneously

Charging current is measured in **mA**; the battery's capacity is **500 mAh**. R13 currently requests about **100 mA**, while firmware also selects a **100 mA total USB input limit**. The charger prioritizes the system load, reducing charging when necessary; the battery can supplement an insufficient source. Thus the current configuration does not establish that the device charges while running. See [BoardConfig.h](../../shared/BoardConfig.h) and [TI's power-path overview](https://www.ti.com/product/BQ24074).

The adapter must cover **system demand plus charging**, not simply a charge-current number larger than the processor's current. For example, 120 mA at the charger's system output plus 250 mA into the cell requires approximately 371 mA at USB, including charger overhead. A properly authorized 500 mA input setting could cover this example. Raising R13's charge setting alone cannot overcome the present input limit. The CC resistors alone do not implement a higher-current policy.

| Battery charging current | Rate for 500 mAh | Capacity/current minimum | Rough full-charge planning allowance |
|---|---:|---:|---:|
| 100 mA | 0.2C | 5 hours | 6–7 hours |
| 200 mA | 0.4C | 2.5 hours | 3–4 hours |
| 250 mA | 0.5C | 2 hours | 2.5–3.5 hours |

These are calculations and provisional allowances, not measured charge times. They assume a nearly empty healthy cell, adequate input power and moderate temperature. Lithium charging tapers near full, and input/thermal limiting can extend the time. The current USB100 mode typically limits total input to about 95 mA, so even system-off charging will be somewhat below the nominal 100 mA request. See the [charger specification](https://www.ti.com/lit/ds/symlink/bq24074.pdf) and [Microchip's lithium charging discussion](https://ww1.microchip.com/downloads/en/Appnotes/01293b.pdf).

## Current draw and runtime

Actual system current remains unknown. Espressif lists roughly 51–108 mA at 3.3 V across several active, radio-off, 240 MHz test workloads; memory activity can add consumption. The new IMU is about 0.55 mA typical in six-axis low-noise mode. Sources: [Espressif electrical characteristics](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf), [TDK ICM-42670-P](https://www.invensense.tdk.com/en-us/products/6-axis/icm-42670-p).

A provisional budget of roughly **100–200 mA from the battery with the screen on** is useful for planning, but is not an established specification. A calculation using 60–120 mA for the 3.3 V loads, an **unverified** LCD allowance of 20–80 mA, 85–92% converter efficiency, a 3.7 V cell and 4–5 mA other overhead gives about 80–210 mA. Peaks and low-battery draw may be higher. The actual LCD/backlight current is the largest missing input.

| Average current measured at battery | Ideal 500 mAh runtime |
|---:|---:|
| 100 mA | 5 hours |
| 150 mA | 3 hours 20 minutes |
| 200 mA | 2 hours 30 minutes |

Real runtime depends on usable capacity, voltage cutoff, workload, temperature and aging. Battery-port measurements already include converter losses; do not subtract efficiency twice.

## Heat and battery life

Calculated charger heat, using 5 V USB, 3.7 V battery, 4.4 V system output and 120 mA system-output load:

| Charge current | Charger dissipation |
|---:|---:|
| 100 mA | 0.20 W |
| 200 mA | 0.33 W |
| 250 mA | 0.40 W |

Calculation: `(5 − Vbattery) × Icharge + (5 − 4.4) × Isystem`. At a 3.0 V battery, the 250 mA case becomes about 0.57 W. These are heat generated in the charger, not battery temperature predictions. Copper area, thermal vias, the LCD sandwich and enclosure determine temperature rise. Thermal regulation should be a fallback rather than the normal operating condition. [TI thermal guidance](https://www.ti.com/lit/ds/symlink/bq24074.pdf).

The **25C marking specifies discharge capability, not the allowed charging rate**. A 200–250 mA target remains conditional on the actual cell specification. Account for charger tolerance: a nominal 250 mA setting can exceed 250 mA. The present thermistor circuit has an approximately 0–50°C nominal charging window; it does not enforce a 45°C cell limit. That needs matching to the chosen cell before release.

Lower heat and moderate charging generally help cell life; precise cycle-life differences cannot be predicted for an unidentified pouch. Renata's guidance gives an example of 0.5C charging and a 0–45°C window, but does not qualify this particular battery. [Renata rechargeable LiPo guidelines](https://www.renata.com/en/downloadfile/renata-rechargeable-lipo-guidelines/?fileid=f871fff174d88fe997723e20ed).

Recommended next electrical work: measure battery current during startup, demanding animation and screen-on idle; verify USB input and net battery charging while running; measure charger and cell temperatures inside the assembled sandwich. Then select the final charging resistor, input-current policy and battery-temperature limits. No charge setting was changed by this review.
