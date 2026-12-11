# USB geometry review

Source: [staged PCB](../../simcircle_lcd_mate.kicad_pcb)

SHA-256: `4421d687e41116fdd43971fb7f5d8cf55c563bce94a360f695bf3af871f8d024`

R21/R22 remain 22 ohm and now use stock 0603 lands. All USB traces are 0.15 mm wide. The existing connector crossover and ESD topology are unchanged. D+ has 11.0634 mm of trace and D- has 13.4370 mm, a 2.3736 mm centerline difference, excluding pads, components and via barrels. D+ has one through-via; D- has none.

Actual front-ground coverage beneath the rear ESD-to-MCU trace/series-resistor footprint is 100.000%; with a 0.25 mm surrounding margin it is 99.935%. These are geometric-area measurements; they do not establish impedance or return-current distribution.

[Espressif's USB layout guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#usb) calls for parallel equal-length traces, continuous reference ground and 90 ohm differential impedance +/-10%. This short two-layer sample has not been field-solved or qualified to that impedance target, and is not length-matched. Do not label it USB-compliant or manufacturing-qualified solely from DRC.
