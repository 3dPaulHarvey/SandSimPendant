# Final power layout review

This review describes the [staged PCB](../../simcircle_lcd_mate.kicad_pcb), SHA-256 `4421d687e41116fdd43971fb7f5d8cf55c563bce94a360f695bf3af871f8d024`. Component/net contracts, approved GPIO mappings and added button links pass; the outline is preserved. The staged native DRC has zero violations, zero unconnected items and zero schematic-parity differences. All five specific critical-power geometry checks pass. These are prototype design checks, not measured hardware qualification.

The negative battery path remains CELL_N → Q4 → Q5 → R25 → R26 → system GND. Raw CELL_N has no direct component-net tie to system GND. The reviewed main copper widths are 0.8 mm for the battery-negative feed, 1.0 mm between FET drains, 0.6 mm from Q5 to R25, and 1.2 mm between the two 33 milliohm shunts. The 0.3 mm Q5 source fingers are short local pad links; the main source neck is 0.6 mm.

Using the actual final trace lengths, 35 micrometre copper and illustrative 20 micrometre via plating, the selected negative copper path is **20.284 milliohm**. This includes the explicitly routed R26 ground tail and its three-via network. Copper plus the 66 milliohm shunts dissipates approximately **3.45 mW at 0.2 A** and **31.06 mW at 0.6 A** battery current. The model excludes FETs, solder, cell ESR, positive-path loss and ground spreading; it cannot establish ampacity or short-circuit survival. Full geometry and assumptions are in [the measurement](negative_copper_measurement.json).

U6's raw-negative reference branches at Q4 source, excluding the upstream battery-feed copper from its sensed voltage. R20's return shares the ground pour and is not an isolated Kelvin connection. The roughly 1.1-1.2 A nominal protection-trip estimate requires hot/cold threshold and complete gate-turnoff measurements. A 0.6 A, 3.3 V load would draw about 0.832 A from a 2.8 V battery at an assumed 85% converter efficiency, before the separately powered LCD load. Protection thresholds and MOSFET pulse data do not qualify that operating point. See the primary [BQ2970](https://www.ti.com/lit/ds/symlink/bq2970.pdf) and [SiSA40DN](https://www.vishay.com/docs/76681/sisa40dn.pdf) references.

Both switch-node routes remain entirely rear copper with no vias, about 4.78/4.95 mm total copper per node, using 0.6 mm runs and short 0.24 mm pin escapes. U4 FB has a separate 3.675 mm, 0.18 mm rear takeoff into the C22 output-capacitor land. C19 retains its explicit 2.43 mm, 0.3 mm ground route into U4's exposed-pad boundary. [The topology record](thermal_and_switch_geometry.json) and [TPS63021 layout guidance](https://www.ti.com/lit/ds/symlink/tps63021.pdf) support review of these local loops; stability and ripple remain unmeasured.

| Converter capacitor | Screened GND path to U4 EP centre, mm | Plated transitions |
|---|---:|---:|
| C19 | 3.157 | 0 |
| C20 | 11.241 | 2 |
| C21 | 10.454 | 2 |
| C22 | 12.694 | 2 |
| C23 | 11.541 | 2 |
| C24 | 12.230 | 2 |

All **64 GND pads form one connected filled-copper component**. The ground-path screen follows a 0.10 mm corridor through actual copper on a 0.05 mm grid and includes 1.6 mm per plated transition. It is not an impedance or current-distribution solution. The system ground return is still circuitous: **R26 to U4 is 47.57 mm and R26 to U3 is 65.98 mm** by this screen, versus direct planar spacings of 17.97/27.25 mm. Native connectivity alone does not resolve the resulting ground-drop and transient-noise uncertainty. Check battery-to-regulator ground drop, startup/load-step droop, false protection trips and IMU/display behavior on prototypes. The DC loss estimate above excludes these spreading paths. See [filled-ground connectivity](ground_islands.json) and [actual screened paths](ground_return_paths.json).

| Charger capacitor | Explicit positive trace path, mm | GND path to U3 EP centre, mm |
|---|---:|---:|
| C16 | 3.547 | 7.778 |
| C17 | 5.701 | 9.508 |
| C18 | 3.013 | 13.503 |

C16 and C17 exceed the mechanical review's 3 mm pad-centre locality screen. Their actual paths are tabulated above; all three ground paths use two plated transitions. The U3 exposed-pad projection retains **100% front GND coverage**, excluding nominal thermal-drill apertures, and all four thermal holes use solid zone connections. That does not remove the capacitor-loop compromise or determine temperature. TI recommends short IN/OUT-to-capacitor/EP loops and separation of low-current ground from charging paths; prototype input/output transients and temperature need checking. [BQ24074, sections 12.1-12.3](https://www.ti.com/lit/ds/symlink/bq24074.pdf)

Charging remains **100.34 mA nominal** through R13 = 8.87 kohm. The IC programming-factor range gives about 89.85-109.92 mA before resistor tolerance. Firmware selects **100 mA total USB input**, so operation can reduce charging to zero or require battery supplementation. This design does not yet satisfy a guarantee of charging faster than it consumes: actual operating current has not been measured, and no higher input-current policy was introduced. The battery's 25C marking is a discharge rating. Keep the external NTC insulated and in thermal contact with the pouch; confirm the exact cell's allowed charge current and temperature. [BQ24074 power-path/current programming](https://www.ti.com/lit/ds/symlink/bq24074.pdf)

For planning only, a healthy 500 mAh cell charging with adequate source current, negligible system load and valid temperature would take roughly 6-7 h at 100 mA, 3-4 h at 200 mA, or 2.5-3.5 h at 250 mA, including a typical constant-voltage taper. The latter two settings are **not implemented**. A simple linear-charger loss example at 5 V input, 3.7 V cell, 4.4 V system output and 120 mA system current gives 0.202/0.332/0.397 W at 100/200/250 mA charging. These hypothetical rates require adequate input-current allowance; the example cannot operate within the current 100 mA input default. Junction and pouch temperatures cannot be inferred from these watts without the assembled thermal environment.

USB length and return-ground results are in [the USB review](usb_layout_review.md). The pair is short but not length matched or impedance-qualified. Filled/capped thermal-hole fabrication, actual copper thickness, enclosure cooling, assembled LCD clearances and physical startup/charging/fault tests remain required before treating this as a qualified production design.
