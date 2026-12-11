# SimCircle measured LCD mating board

**UNROUTED PLACEMENT SAMPLE. This is an editable PCB and mechanical study, not a working-board or fabrication release. No Gerbers are included.**

Open [the KiCad project](simcircle_lcd_mate.kicad_pro), [the preview](preview/sample_board.png), or [the sandwich STEP assembly](mechanical/simcircle_sandwich.step). The STEP can be opened in SolidWorks or FreeCAD. The KiCad board shows the controller alone; the assembly STEP and stack previews include the LCD.

All 69 SMT components and the USB connector fit on the motherboard rear. The front has no fitted components, but through-hole leads and solder can project into the gap. Two populated faces would provide more placement freedom; one populated face is geometrically feasible here and supports the closer display sandwich. Complete two-layer routing has not yet been established.

## Mechanical construction

The outline follows the analytic geometry of the owner's measured STEP, corroborated against the STL. Its circle is **37.00 mm**, despite the filename saying38mm. It has a **23.00 mm-wide lower neck/tab** and **45.50 mm overall height**. Two2.00mm nonplated holes match the LCD model at X=+/-9.625mm,Y=21.15mm relative to the circle center. Select mounting hardware and final hole clearance before manufacturing; a2mm modeled hole is not a qualified M2 fastener clearance specification.

The motherboard remains two copper layers and nominal1.6mm finished thickness. The model's display PCB is1.4mm thick, its front display body extends to3mm from the LCD PCB underside, and its two rear component blocks protrude1mm.

The working assembly has **2.5mm between PCB faces**, leaving1.5mm under the modeled LCD rear blocks. This is provisional: actual header plastic, pin lengths, lead trimming, solder, spacers and tolerances can require more. Use enclosure supports or appropriate spacers to support the display and cable loads. Do not rely on the seven soldered electrical pins alone.

The nominal CAD envelope including rear components and USB is about37mm wide,47.95mm long and10.59mm thick. It excludes the battery, wires, enclosure, mounting hardware and mating USB plug/cable. Several package bodies are approximate; these are not final enclosure tolerances. KiCad's STEP exporter emits a1.51mm dielectric body; the sandwich CAD adds a symmetric0.045mm envelope on each face to represent the nominal1.6mm copper/mask stack.

USB exits at12o'clock in the screen's front view. The GCT USB4085 body extends **2.45mm** beyond the circle. The approximate3.5mm request was reduced to keep all mounting lands and drills supported: the checked minimum copper-edge clearance is0.411mm and drill-edge clearance0.561mm. Physical cable housing and enclosure mating are still unverified.

The original SolidWorks, STEP and STL files are preserved in `reference/user_models/`. `reference/lcd_mechanical_contract.json` identifies measured geometry and uncertain features. The derived LCD body model removes the dummy header bars; preview pins are illustrative0.64mm squares, not measured pin dimensions.

## LCD header and remote wiring

J3 uses seven plated **1.10mm holes at2.54mm pitch**, consistent with the reported breadboard fit. The row center is provisionally X=0,Y=24.75mm; pin1 is X=-7.62mm and pin7 is X=+7.62mm. Its absolute location comes from the dummy-header region and must be checked on the actual module.

Viewed from the screen/front, left to right:

| J3 pin | LCD label | Motherboard net / GPIO |
|---|---|---|
| 1, square | RST | LCD_RST / GPIO8 |
| 2 | CS | LCD_CS / GPIO1 |
| 3 | DC | LCD_DC / GPIO2 |
| 4 | SDA | LCD_MOSI / GPIO9 |
| 5 | SCL | LCD_SCK / GPIO7 |
| 6 | GND | system GND |
| 7 | VCC | SYS_SW, switched module supply |

VCC is not regulated3.3V. The retained circuit assumes the purchased3-5V display module; do not substitute a bare panel on this rail. No extra display RAM chip is needed; ESP32-S3FH4R2 retains its in-package4MB flash and2MB QSPI PSRAM.

Three remote-button wire pairs sit at the lower left in the screen's front view. Rear views mirror their apparent position. Each normally-open switch connects its red and black wires when pressed:

| Button | Header | Red, square pad1 | Black, round pad2 |
|---|---|---|---|
| POWER | J5 | GATE | system GND |
| GAME1 | J6 | GAME1 / GPIO10 | system GND |
| GAME2 | J7 | GAME2 / GPIO11 | system GND |

Black button wires must not connect to raw battery negative CELL_N. J1 is raw cell BAT_POS/CELL_N; its square pad1 is positive. J4 connects the cell-mounted103AT-2 thermistor; J8 is UART TX/RX/systemGND. No onboard user pushbuttons or status/RGB LEDs are fitted. D1 is a required latch Schottky diode, not an LED; the screen's backlight remains.

Print [the mating template](mechanical/mating_fit_template.pdf) at100%/Actual Size and verify its50mm scale before comparing the real module. It checks nominal XY alignment, not solder or manufacturing tolerances.

## Verification and remaining work

Fresh native KiCad checks: **0 geometric violations,0 schematic-parity findings and0 ERC findings**. The design has82 references:80 preserved electrical references plus two mounting holes, with56 active nets and38 singleton NC nets. There are **201 unconnected items and no routed tracks/copper pours**. This is deliberately an unrouted sample.

Independent review checks native geometry, all80 retained value/MPN/footprint/pad/net contracts, mounting holes, header order/pitch, component faces, package overlaps, copper/drill edge clearance and14 quiet-ground reserve checks. It reports0 issues/0 warnings; its22 negative-mutation tests reject representative corruptions. These checks do not establish electrical operation or routing feasibility.

The MCU/clock and IMU clusters retain their relative geometry. The converter input capacitors were improved to approximately2.197mm and1.493mm from VIN. FET gate bleeders were moved near their FETs. **Protection routing remains a significant constraint:** battery negative to the FET pair spans about30.9mm and a FET-to-shunt connection about33.6mm. Wide current paths, voltage drop, thermal behavior and Kelvin sensing need review during routing; placement may need to change. Keep the front reference ground continuous under the reserved MCU/clock/IMU/converter/USB regions.

All28 thermal holes under U1/U3/U4 retain their requirement for filled, planarized, copper-capped vias. Vendor acceptance and cost for that two-layer process, stencil/hidden-joint inspection and final silkscreen capability remain manufacturing checks. Charging remains approximately100mA for the500mAh cell; the battery's25C discharge marking is not a charge-current rating.

The new opt-in firmware profile accounts for U2 on B.Cu at0degrees. Both sketches compile and targeted mapping/calibration regressions pass. See [firmware instructions](README_FIRMWARE.md). Actual PSRAM, heap, four-direction tilt, startup/latch, USB, charging/protection and display operation still require a built prototype. No device was flashed.

Reproduction tools are in the repository's `tools/`: `stage_simcircle_lcd_mate.py`, `render_simcircle_lcd_mate.py`, `export_simcircle_lcd_mate.py`, `build_simcircle_sandwich_step.py`, `make_lcd_mating_template.py` and `package_simcircle_lcd_mate.py`. The placement workflow and exact review evidence are under `placement_review/`. Earlier PCB projects and original user models were not overwritten.
