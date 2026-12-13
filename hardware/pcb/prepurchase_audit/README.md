**Use the existing routed keyhole board as the starting point for JLCPCB. The mechanical arrangement and much of the signal-routing work are useful; the low-cost power and assembly changes require a targeted revision. A wholesale routing restart is not justified by this audit.** Checked December 10, 2026, before any new routing.

The current PCB is internally consistent: fresh KiCad 10.0.6 DRC with in-memory zone refill found **0 violations, 0 unconnected items and 0 schematic-parity differences**. Fresh schematic ERC reported **0 findings under the existing project rules**. ERC retains four ignored categories (single global label, four-way junction, simulation model and footprint-filter checks); no checking policy was changed. These results validate the current CAD, not the proposed replacements or physical operation. [DRC](current_board_drc.json), [ERC](current_schematic_erc.json)

![Existing routed board and LCD sandwich](../simcircle_lcd_mate_routed/preview/sample_board.png)

**What can be retained**

| Existing work | Assessment |
|---|---|
| 37 × 45.5 mm keyhole outline and mounting arrangement | Preserve. The circular option is no longer active. |
| J3 seven-hole LCD landing, 2.54 mm pitch and pin order | Preserve the direct-mating arrangement and current alignment. This is already an empty plated-hole landing, not a factory-fitted socket. |
| J5/J6/J7 remote-button connections | Preserve all three through-hole pairs and their lower-left position. Factory supplies the holes; user solders remote switch wires locally. |
| ESP32-S3, IMU, firmware pin map and memory choice | Retain the selected devices and interface assignments. Their existing signal fanout is a strong reuse candidate. |
| LCD and IMU routes | Preserve where the revised power layout and one-face placement allow. The five LCD signal nets contain 188.76 mm of tracks; the two IMU I2C nets contain 59.72 mm. |
| MCU support and service routes | A further 68.55 mm across eleven support/service nets is a reuse candidate, subject to crystal, decoupling and thermal changes. |
| Most resistor/capacitor lands | A cheaper exact part in the same validated land pattern usually does not require rerouting solely because the manufacturer changes. Ratings and body dimensions still matter. |
| Existing GCT USB connector | Keep as the working fallback to preserve the established top exit and footprint. The cheaper candidate's 0.8 mm drawing has not been qualified for this 1.6 mm board. |

The board has 1,096.33 mm of track centerline in total. The signal lengths above identify existing work worth protecting; they are **not a promised retained-copper percentage**. Net routing can still move when nearby components, pad patterns or ground returns change. A reliable final reuse fraction can only be measured after the revised placement. [Full routing inventory](routing_reuse.md)

The LCD landing remains RST, CS, DC, MOSI/SDA, SCK/SCL, GND and switched display supply. J5 is power; J6/J7 are the game buttons. Their black returns are system GND, separate from raw battery negative. The user-facing connections already match the requested assembly split. The existing model supports the sandwich arrangement; the recorded dummy-pin basis means physical pin/solder/enclosure fit remains part of prototype verification, without reopening the chosen LCD interface. [Mechanical/interface audit](mechanical_interfaces.md)

**Where local layout work is necessary**

| Area | Why it changes |
|---|---|
| U4/L1 3.3 V converter and support parts | TPS63021 to TPS63802 changes pinout, inductor, feedback and current loops. This is the clearest useful component saving: the saved ten-board comparison was about $5 for the old IC plus coil versus about $1.32 for the proposed complete converter. |
| Q4/Q5 battery protection and R25/R26 shunts | New FETs have different pin maps and thermal lands; shunt values change the protection trip. This requires new local copper and operating/fault qualification, not only a BOM substitution. |
| Four LCD-facing resistors | R3/R4 perform power-button functions and should move to the rear. R29/R30 are internal zero-ohm crossovers; move them or replace their function with revised copper. They are distinct from J5/J6/J7 and cannot simply be omitted without reconnecting their nets. |
| Thermal pads and ground copper | The old board specifies 28 filled/capped thermal holes. The ordinary-via cost target requires valid revised heat, ground and solder paths. Removing the process checkbox on unchanged holes is not sufficient. |
| USB ESD, if its cheaper package is adopted | U5's proposed package is larger and needs a local reroute. It saves only about $0.108 per device at the saved ten-board tier. Retaining the original U5 is a reasonable routing-preservation choice for prototypes; its cost difference is small. |

Keeping GCT J2 leaves five proposed new-land-pattern references: U4, L1, Q4, Q5 and U5. Keeping the original U5 as well leaves four. This does not mean only four placements move: converter support parts, the four front resistors and thermal/ground geometry also need work. [Exact BOM transition and part mapping](bom_transition.md), [reference-by-reference CSV](bom_transition_by_reference.csv)

The existing power review already identified circuitous ground returns and charger-capacitor loops. Although all GND pads connect, the conservative screened R26-to-converter/charger return paths are 47.57/65.98 mm. Those are reasons to improve the power section while changing its parts. They are not measured current paths or an impedance solution. The short USB pair likewise has favorable reference-ground coverage but is neither length-matched nor impedance-qualified; retaining it does not waive that check. [Existing power review](../simcircle_lcd_mate_routed/reference/power_layout_review/power_layout_review.md), [USB review](../simcircle_lcd_mate_routed/reference/power_layout_review/usb_layout_review.md), [Espressif layout guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html)

**Plain JLCPCB manufacturing target**

Use JLCPCB Standard for the currently selected IMU; target one component placement face, two copper layers, 1.6 mm FR-4, 1 oz copper, green mask and ordinary turnaround. OSP is the low-cost flat-finish candidate, subject to final job acceptance and timely local soldering. Keep ordinary tented vias where suitable. Do not add premium via filling unless the final pad/thermal design requires it. [JLC capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), [via process definitions](https://jlcpcb.com/help/article/pcb-via-covering)

Keep factory fitting of every controller electronic part, including the USB and small resistors. LCD, three remote buttons, battery, external temperature sensor, wires, firmware flashing and functional testing remain local. Omit optional rush service, storage, a separately shipped stencil and factory firmware programming. The working assembly stencil, required inspection, rails and fiducials are part of making the assembly, not decorative extras. Single-face placement remains a target; the actual current PCB still has four front parts.

The quoted low-cost BOM is **not yet implemented in the routed board**. Existing Gerbers therefore cannot be paired with its cheaper BOM/CPL. A final matched export follows the targeted schematic/footprint/placement changes, routing and checks. Current budget allowances already include the original GCT connector fallback and ordinary-via goal; do not subtract those savings again.

One functional issue remains independent of the factory choice: the existing firmware defaults to a 100 mA total USB input limit. Approximately 100 mA programmed battery charging does not guarantee net charging while the system operates. Real load measurement and a suitable input-current policy remain needed to satisfy that earlier goal; this audit did not change charging or firmware.

Recommended implementation order: preserve the outline, J3 and J5–J7 coordinates and firmware map; qualify the actual replacement footprints and thermal approach; place only affected power/front-side parts; then reroute those regions and any adjoining tracks needed for sound ground returns. Keep the useful existing signal routing wherever it still meets the revised design. No new copper routing was performed in this audit.

Source integrity is recorded in [before hashes](source_hashes_before.json) and [after hashes](source_hashes_after.json). The original PCB, schematic, project, BOMs, design contract and BoardConfig were unchanged. The audit and purchasing direction do not represent an order or a physically qualified production release.
