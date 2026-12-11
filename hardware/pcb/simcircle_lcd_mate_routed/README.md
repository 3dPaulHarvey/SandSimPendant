# SimCircle LCD mate routed prototype

**ROUTED PROTOTYPE.** Native routing, schematic-parity and electrical-rule checks
passed for this staged board. Physical mating and operation have not been tested.
Prototype Gerbers and drills are included in `fabrication/`. Review its process notes before ordering; this board has not been built or qualified.

Open `simcircle_lcd_mate.kicad_pro` with its matching board, schematic and local
libraries. The measured outline is 37 mm wide and 45.5 mm tall: a 37 mm circular
body with a 23 mm-wide lower extension. Copper remains two layers, nominal 1.6 mm
finished thickness. 67 SMT parts and USB on the rear; 4 small SMT parts on the LCD-facing side.
Front components, through-hole tails and solder occupy part of the LCD gap.

The circuit retains the existing LCD-mate component values. The listed U1 signal
assignments change only in the matching LCD_MATE firmware profile. LCD signals
follow the fixed header order; upper pins provide shorter I2C and charger routes.
Exact affected pads are listed in `design.json`. The button crossover links
below split only the stated button nets. Legacy wired and RevB profiles remain unchanged.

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

Authorized same-value package replacements and added links are listed below;
all other component identities are preserved. This revision changes placement and copper
routing. Exact component and copper contracts are recorded in the audit.

- J4: NTC 103AT-2; WirePads_1x2_P2.54 to NTC_WirePads_1x2_P1.50_SMD; no fitted component.
- J8: UART TX RX GND; WirePads_1x3_P2.54 to UART_ProbePads_1x3_P1.27_SMD; no fitted component.
- R10: 10k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-0710KL.
- R16: 100k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-07100KL.
- R17: 100k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-07100KL.
- R2: 4.7k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-074K7L.
- R21: 22; R_0402_1005Metric to R_0603_1608Metric; MPN RC0603FR-0722RL.
- R22: 22; R_0402_1005Metric to R_0603_1608Metric; MPN RC0603FR-0722RL.
- R3: 100k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-07100KL; mounted on front.
- R4: 470; R_0603_1608Metric retained; MPN RC0603FR-07470RL; mounted on front.
- R7: 10k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-0710KL.
- R8: 10k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-0710KL.
- R9: 10k; R_0603_1608Metric to R_0402_1005Metric; MPN RC0402FR-0710KL.
- TP2: BOOT SERVICE; TestPoint_Pad_D1.0mm to BOOT_ProbePad_D0.8mm; no fitted component.

R29 and R30 are fitted zero-ohm crossover links, not user-operated jumpers. J6 remains the primary GAME1 button and J7 the secondary GAME2 button. Their pad-1 nets GAME1_BUTTON/GAME2_BUTTON connect through the links to the original GPIO10/GPIO11 inputs. The front passives add a second assembly-side operation; they can be hand fitted for prototypes. Front fitted references: R3, R4, R29, R30.

- R29: RC0603JR-070RL, R_0603_1608Metric. [Part dimensions](https://www.yageogroup.com/component-documentation/download/specsheet/RC0603JR-070RL).
- R30: RC0603JR-070RL, R_0603_1608Metric. [Part dimensions](https://www.yageogroup.com/component-documentation/download/specsheet/RC0603JR-070RL).

USB exits at the top with approximately 2.45 mm body overhang. The three remote
button pairs remain at the lower left in the LCD front view. J5 POWER connects
GATE to system GND; J6 GAME1 and J7 GAME2 connect their GPIO inputs to system GND.
Each pair uses red pad 1 and black pad 2. Raw cell negative CELL_N is separate
from system GND; do not bridge the protection circuit. J1 is the raw cell input,
J4 the cell-mounted insulated 103AT-2 temperature sensor, and J8 the UART pads.
TP2 is a rear exposed 0.80 mm BOOT probe pad with no hole, paste or fitted part.
The rear `B` legend means BOOT and identifies TP2.
BAT/NTC/TX/RX/G silkscreen follows their updated connector positions. The rear
B/EN/GND service legends follow TP2/TP1/TP3; the LCD header's front GND label
stays in place. J8 provides three rear-facing 0.80 mm exposed UART probe/solder lands at 1.27 mm pitch, with no drill holes, paste apertures or fitted connector. J5-J7 remain through-hole remote-button wire pairs; J3 remains the seven-hole 2.54 mm LCD interface.

J3 retains seven 1.10 mm plated holes at 2.54 mm pitch. Front-view order is
RST, CS, DC, MOSI, SCK, GND, VCC. VCC is the switched module supply, not regulated
3.3 V; retain the purchased 3–5 V display module. Absolute header location comes
from the user's dummy-pin model and requires a real mating check. The conceptual
2.5 mm PCB-face gap also needs verification against pins, plastic, solder and
mechanical tolerances. Provide enclosure/spacer support for display and cable
loads rather than relying on the electrical header alone.

Charging is unchanged: approximately 100 mA into the 500 mAh 1S cell, subject to
input and temperature limits. Firmware still defaults to a 100 mA total USB
input limit. The charger prioritizes the system load, so available battery-charge
current falls as that load increases; the battery can still discharge while USB
is connected. Running charge current is not guaranteed. Charging while operating
is not qualified. See the [component and power review](reference/component_and_power_review.md),
a snapshot of `hardware/pcb/simcircle_power_review.md` in the repository. Its local
links open this package's BOM and a read-only `BoardConfig.h` source snapshot;
original and packaged hashes are recorded in `reference/portable_source_manifest.json`.
The 25C battery marking is a discharge rating; the pack's permitted charging rate
remains unconfirmed.
The regulator's 0.6 A design allowance is not a guaranteed system current rating.
Battery protection is approximately 1.1 A nominal, subject to copper, FET and
temperature effects; 0.6 A at 3.3 V plus the LCD can approach that limit at low
battery voltage. Measure startup, low-battery behavior, operating current and
temperatures before treating this as a working product.

All 28 filled, planarized, copper-capped thermal holes beneath U1/U3/U4 remain.
Confirm the fabricator's process, stencil/reflow and hidden-joint inspection.
Review actual copper current capacity, ground return paths, USB signal quality,
protection trip behavior and the enclosed thermal environment. Native DRC does
not qualify those properties. No indicator LEDs or onboard user buttons are
fitted; D1 is a functional diode and the purchased LCD retains its backlight.

Use the LCD-mate firmware profile described in `README_FIRMWARE.md`. U2 remains
on B.Cu at native 0 degrees. This staging step does not flash hardware or retest
firmware operation. Flash, PSRAM, sensor orientation, display, button, latch,
USB and charging behavior still require the assembled prototype.

`design.json` and `bom.csv` use native board positions relative to the stated
origin, with Y increasing downward. The native placement CSVs use KiCad's own
export convention; their rotations are not an assembly-vendor transform. Check
the assembler's bottom-side rotation convention before ordering assembly.
`routing_drc.json`, `schematic_erc.json`, `routing_preservation_audit.json` and
`stage_manifest.json` record the exact staged sources and checks. Old placement
previews, reports and assembly CAD are not represented as current validation.

J4 provides two rear 1.20 mm round solder lands at 1.50 mm pitch for thin insulated thermistor wires, with no holes, paste or fitted connector. Pad 1 is BAT_TS and pad 2 is system GND. Provide wire strain relief. The three user-button pad pairs retain their original through-holes and spacing.

Project outputs:

- [Board sample](preview/sample_board.png) and [copper routing](preview/copper_routing.png).
- [Schematic SVG](schematic_preview/simcircle_lcd_mate.svg).
- [LCD sandwich STEP](mechanical/simcircle_sandwich.step).
- [Gerber/drill ZIP](fabrication/simcircle_lcd_mate_prototype_fabrication.zip) and [fabrication requirements](fabrication/FABRICATION_README.txt).
- [Layout and model checks](reference/layout_review/README.md).
- Power, USB and return-path review: `reference/power_layout_review/`.
