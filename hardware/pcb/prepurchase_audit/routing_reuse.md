**The existing board is a useful routing baseline, but it is not yet the low-cost single-face JLCPCB design. Preserve the LCD, IMU and MCU signal work where practical; redesign the converter, protection and thermal/ground regions deliberately.** An exact percentage of reusable copper cannot be established before the replacement footprints and one-face placement are implemented.

This is a read-only audit of `simcircle_lcd_mate_routed` against `cost_optimization/candidate_bom.json`. No source PCB, schematic, BOM or firmware was edited. Board SHA-256: `4421d687e41116fdd43971fb7f5d8cf55c563bce94a360f695bf3af871f8d024`. No applicable AGENTS.md was found in the checked workspace/hardware ancestors.

**Measured existing work**

The board contains 84 footprints, **1,874 track segments, 152 via objects, 24 zones and 1,096.33 mm of track centerline across 58 routed nets**. Its 28 thermal holes are plated pads inside IC footprints, additional to the 152 via objects. Track length excludes pads, via barrels and zone spreading. The track/via count reconciles with the earlier 2,026-object copper-preservation audit.

| Existing route group | Segments | Via objects | Track length | Reuse assessment |
|---|---:|---:|---:|---|
| Five LCD signal nets | 274 | 19 | 188.76 mm | Strong preservation target: direct header, ESP32 and mapping retained |
| Two IMU I2C nets | 153 | 10 | 59.72 mm | Strong preservation target if U1/U2 and pullups stay positioned |
| Eleven MCU support/service nets | 205 | 11 | 68.55 mm | Mostly compatible circuitry; crystal, decoupling and thermal changes require local review |
| USB data and CC nets | 49 | 5 | 43.69 mm | Connector/ESD footprint choice determines local reuse |
| Game-button and selected latch nets | 240 | 12 | 122.11 mm | Moving four front resistors or removing crossover links requires local rerouting |

These are **inventories of candidate nets, not guaranteed retained lengths**. The first two groups alone contain about 248.48 mm of existing signal routing worth attempting to preserve. Their physical paths can still conflict with relocated components or revised ground paths.

The parent ran fresh KiCad 10.0.6 checks with an in-memory zone refill: **zero DRC violations, zero unconnected items, zero schematic-parity differences and zero ERC findings**. Evidence is in `current_board_drc.json` and `current_schematic_erc.json`. Those checks establish the present design's CAD consistency; they do not qualify the proposed replacement parts or thermal performance.

**Part compatibility and actual work required**

The proposed 72 fitted references comprise 14 exact-MPN retentions, 43 nominally same-package parametric substitutions, six proposed footprint replacements, seven other conditional changes and two new resistors. C19 and C24 are removed. Four of the 43 same-package substitutions are also the front parts that must move for a one-face assembly. Thus, **57 candidate entries keep an exact part or nominal package, but that is not 57 placements guaranteed unchanged**: several are converter capacitors or ICs whose thermal pads need revision.

| Region | What can stay | What needs revision before low-cost production |
|---|---|---|
| Mechanical/LCD | Original 37 × 45.5 mm keyhole, J3 seven-hole 2.54 mm landing, current pin order and GPIO map | Physical pin-row position, tails, solder and sandwich gap still require actual-display verification; CAD pins were dummy geometry |
| Remote buttons | J5/J6/J7 are already two-hole solder-wire connections; no factory-installed button or jumper shunt is necessary | Preserve their system-GND return and positions; route local signals when moving/removing front crossover resistors |
| ESP32/IMU | U1 ESP32-S3FH4R2 and U2 ICM-42670-P unchanged; current firmware mapping and most local support topology remain useful | U1's nine filled/capped thermal holes cannot simply become untreated holes; replacement crystal/RF feed candidates need qualification |
| Charger | U3 BQ24074, controls and basic circuit remain | Four thermal holes; shorter capacitor/ground loops desirable. R13 is a same-size value/tolerance change, not a reason to redraw the entire charger |
| 3.3 V converter | Input/output net destinations and nearby system partitioning are useful | U4 TPS63021→TPS63802 and L1 change footprint/topology; new feedback R31/R32, removal C19/C24; input/output/switch/feedback loops require fresh local placement and copper |
| Battery protection | U6 BQ29700 and general topology remain | Q4/Q5 new packages and pin maps; R25/R26 new parts/value and possibly revised lands; rework high-current path and sensing/return geometry, qualify current margin and fault pulses |
| USB | Original GCT connector geometry can remain if the budget fallback is retained | Cheap J2 candidate is unqualified for 1.6 mm board; U5 SOT-666→SOT-23-6 footprint change means rerouting protection/data locally |
| Four front passives | Their electrical functions remain needed | R3/R4 move to rear; R29/R30 zero-ohm routing links move or are eliminated by improved copper. They are not the user's remote-button connection holes |
| Ground/thermal copper | Existing quiet-region intent and measurement work remain useful | Refill and recheck all zones after changes; improve the power returns and design a valid affordable thermal-pad construction |

The six footprint-change references are U4, L1, Q4, Q5, U5 and J2. Keeping the original GCT removes J2 from that list. Keeping the original U5 could also preserve more USB work: the saved study prices its replacement's component saving at only about $0.108 per device ($1.08 at ten); this is an optional cost/routing tradeoff, not a recommendation to waive USB verification.

**Existing weaknesses that should not be preserved blindly**

The source-bound power review already records one connected ground system but circuitous conservative screened paths: **R26→U4 47.57 mm and R26→U3 65.98 mm**, versus direct planar distances of 17.97/27.25 mm. This is not a field-solved return-current model, but it is reason to improve power-ground layout during the converter/protection work. Converter capacitor ground paths were about 10.45–12.69 mm for C20–C24; charger capacitor ground paths were 7.78–13.50 mm with two plated transitions. DRC does not establish good high-frequency or thermal performance.

The USB pair has about 11.06 mm D+ and 13.44 mm D− trace, with one D+ via and no D− via. Existing ground coverage is favorable in the reviewed corridor, but the pair is not length matched or impedance-qualified. Retaining the short routes is a starting option, not evidence of USB compliance.

The old process calls for 28 filled, planarized and copper-capped holes: nine at U1, four at U3 and fifteen at the old U4. Ordinary soldermask tenting is not an equivalent solderable exposed-pad surface. The quote proxy omitted those holes for price exploration; its acceptance does not validate that thermal design. The current single-face cost target also requires moving the four front resistors. Those two issues alone prevent ordering the old Gerbers at the new low-cost quote.

**Recommended approach before rerouting**

Retain the original routed project as the baseline and preserve the header/button geometry and firmware map. Qualify the actual power/USB/thermal package choices, then replace only the affected footprints and make a one-face placement. Start routing changes in the converter/protection and front-resistor areas; allow related ground and adjacent tracks to move. Preserve the existing LCD/IMU/MCU routes wherever they remain electrically and mechanically sound. This should be a targeted revision, not a wholesale discard of the old layout, but no defensible final reuse percentage exists yet.

[Reproducible metrics](routing_reuse_metrics.json) · [Read-only measurement script](measure_routing_reuse.py) · [Original power review](../simcircle_lcd_mate_routed/reference/power_layout_review/power_layout_review.md) · [Original USB review](../simcircle_lcd_mate_routed/reference/power_layout_review/usb_layout_review.md) · [Candidate BOM](../cost_optimization/candidate_bom.json)
