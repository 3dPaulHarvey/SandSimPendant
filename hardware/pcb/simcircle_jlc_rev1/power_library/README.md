# SimCircle JLC power implementation

This library implements the selected lower-cost parts as prototype engineering geometry. It contains six native KiCad footprints, an exact electrical contract, and a native readback validation. It does not certify the completed board, cell protection, or assembly process.

Use `SimCircle_JLC.pretty/` and `power_contract.json`. `validation.json` records 24 passing native geometry checks. `power_footprints.png` and `.pdf` show the loaded pad geometry. Generator scripts reproduce these artifacts without editing the main PCB or schematic.

## Manufacturer land patterns

| References | MPN / JLC part | Footprint | Important geometry |
|---|---|---|---|
| U4 | TPS63802DLAR / C2845237 | TPS63802_DLA10 | Asymmetric 10-pad HotRod, 2 × 3 mm body; no central exposed pad. Left pads 0.60 × 0.25 mm; right pads 0.90 × 0.25 except pin 8 at 1.30 × 0.25. Pin 8 has split paste apertures. |
| L1 | DFE201612E-R47M=P2 / C668312 | Murata_DFE201612E | Two 0.55 × 1.60 mm lands, 0.90 mm gap, 2.00 mm total span. |
| Q4/Q5 | CSD13202Q2 / C187839 | CSD13202Q2_2x2 | Six peripheral lands plus two separate inner lands. Gate 3, source 4/7, drain 1/2/5/6/8. |
| R25/R26 | HoLLR2512-3W-15mR-1% / C2985715 | HoLLR2512_3W | Two 2.10 × 4.00 mm lands, 4.10 mm gap, 8.30 mm total span. This is larger than the previous WSL2512 pad pattern. |

Source drawings were visually reviewed, including top-view orientation: [TI TPS63802 DLA drawing and stencil](https://www.ti.com/lit/ds/symlink/tps63802.pdf), [TI CSD13202Q2 package/land drawing](https://www.ti.com/lit/ds/symlink/csd13202q2.pdf), [Murata/Toko DFE201612E sheet distributed by CODICO](https://downloads.codico.com/misc/Newsletter_Passive/2016/Inductors/Murata_DFE_Serie/dfe201612e.pdf), and [Milliohm Ho-A2 2023-09-08 shunt sheet, page 8](https://atta.szlcsc.com/upload/public/pdf/source/20240531/A254BF4AE89F9A5B5173C176DFCFC547.pdf). Saved source PDFs and drawing images are in `evidence/`.

## Converter and protection connections

U4 EN and VIN connect to SYS_SW. MODE connects to GND for automatic light-load PFM/PWM. AGND connects through a quiet local return to GND; it is not a separate floating net. PG remains unconnected. R31 = 56 kΩ from 3V3 to REG_FB; R32 = 10 kΩ from REG_FB to GND, giving a nominal 3.3 V setpoint. L1 is 0.47 µH between SW_L1 and SW_L2. C20/C21 are input capacitors and C22/C23 output capacitors. C19/C24 and the old converter VINA node are removed. Keep feedback away from the switch nodes and power-current return.

The retained BQ29700 controls Q4/Q5 back-to-back with their drains joined at FET_MID. Q4 source is CELL_N; Q5 source is SENSE_IN. R25 and R26 form the 30 mΩ series path from SENSE_IN to system GND. R20 must sense the GND end of R26 through a quiet Kelvin connection; U6 VSS returns to the Q4-source/cell-negative end. Connecting CELL_N directly to GND defeats protection. The JSON is authoritative for individual pin numbers.

## Ordinary thermal-via construction

U1 and U3 keep their original perimeter lands exactly. The continuous exposed copper pads remain. U1 keeps nine thermal holes; U3 keeps four. Each uses a 0.30 mm finished plated drill and 0.60 mm copper annulus, solidly connected to the exposed-pad net. There is no resin fill, copper cap, or deleted thermal path. Component-side mask islands are 0.40 × 0.40 mm; opposite-side holes are tented. Paste apertures avoid the holes.

U1 exposed-pad paste is 57.97% coverage. U3 is 53.44%. At a 0.10 mm stencil, the smallest U3 aperture has area ratio 0.804 and aspect ratio 1.8. Preserve mask-only aperture sizes with zero solder-mask expansion; an automatic positive mask expansion can erode the islands. Component-side labels here refer to the footprint's F layers before it is flipped onto the chosen assembly face.

Use a standard 0.10 mm stencil if possible; 0.12 mm gives the smallest U3 aperture area ratio 0.670, while 0.15 mm gives only 0.536 and should not be used unchanged. Keep the thermal mask openings exactly as supplied: a +0.05 mm aperture expansion consumes the entire nominal 0.05 mm mask coverage beyond each drill radius.

This follows the ordinary-hole/top-mask approach discussed in [TI SLUA271C, sections 3.4.1 and 4.4](https://www.ti.com/lit/an/slua271c/slua271c.pdf). The note supports 0.30 mm starting drills, top tents extending 0.10 mm beyond drill diameter, and typical 50–70% exposed-pad paste. Back tents can trap air; actual reflow, mask retention and voiding require the assembler's process review. This is a low-cost prototype proposal, **not evidence that JLC has already accepted these particular apertures**. Retain copper spreading and inspect first-article exposed-pad joints/temperature. Do not replace this with one thermal hole or remove the exposed-pad connection to save cost.

## Protection engineering limits

Keep the selected TI FETs for this prototype: their normal-load resistance and package geometry are suitable candidates, and the available operating requirements do not establish that a larger replacement is necessary. However, the unknown cell/wiring impedance prevents a complete worst-case fault determination.

The [BQ29700 configuration](https://www.ti.com/lit/ds/symlink/bq2970.pdf) has nominal 100 mV discharge-overcurrent sensing, 20 ms delay, and 500 mV short-circuit sensing. Its fixed 250 µs short detector permits +50% delay, giving 375 µs **before gate turnoff time**. Extreme overcurrent threshold is 85–115 mV. Therefore:

`Itrip = VOCD / (0.030 Ω + RdsQ4 + RdsQ5 + sensed copper resistance)`

The previous layout's approximate 1.56 A figure is not a guaranteed value for the rerouted board. For illustration, with each FET at 11.6 mΩ and 10 mΩ sensed copper, nominal trip is 1.58 A; with each FET increased 40% and copper increased 25%, the 85 mV lower threshold gives about 1.13 A. Those thermal multipliers are sensitivity assumptions, not guaranteed limits. A 600 mA/3.3 V rail at 2.8 V and 85% efficiency needs approximately 0.832 A before additional external loads; final LCD demand and copper resistance still matter.

The [CSD13202Q2 datasheet](https://www.ti.com/lit/ds/symlink/csd13202q2.pdf) specifies 12 V drain and ±8 V gate limits. Its 76 A headline pulse rating applies to only 10 µs. Figure 10 includes a 1 ms SOA curve, but this typical 25°C graph is not proof of surviving an unknown hot-cell fault and inductive turnoff. At 40 A for 375 µs each 15 mΩ shunt absorbs 9 mJ; at 50 A, 14.1 mJ, excluding gate delay. The 3 W continuous rating alone does not qualify those pulses.

The cell's 25C label implies 12.5 A rated discharge at 500 mAh, **not** a short-current ceiling or charging permission. Before release, bound minimum cell/cable resistance and loop inductance; examine FET current/voltage during complete cutoff, shunt pulse capability, hot/depleted-cell operating margin, and actual enclosure temperature. Keep the existing conservative charging setting until a cell charge specification supports an increase. These qualification limits do not prevent completing the prototype PCB layout now.
