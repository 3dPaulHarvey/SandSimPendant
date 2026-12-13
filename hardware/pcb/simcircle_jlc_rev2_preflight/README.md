# SimCircle JLC-02 • Pre-routing review

**Prototype selection dated December 12, 2026.** The recommended path is 37 × 45.5 mm, two layers, 1.6 mm FR-4, 1 oz, green mask, OSP, single assembly face on the rear, JLCPCB Standard. The existing JLC-01 schematic, board, firmware, Gerbers, placement files and both unpaid drafts remain unchanged. No new order or upload was made.

[Open the filterable sourcing report](SimCircle_JLC02.html) · [Full parts and prices](procurement/parts_and_prices.csv) · [BOM for quotation only](procurement/JLC02_BOM_quote_only.csv) · [Procurement results](procurement/summary.json)

**Do not mix the candidate list with JLC-01 fabrication or placement files.** This is a planning package. It deliberately has no CPL, editable PCB, drill files or Gerbers. Regenerate them together from the new revision after the checks below. No actual battery, screen or assembled prototype has been tested in this study.

**Follow-up bench observation.** The purchased display powered on at 3.3 V. See the [USB charging and momentary power proposal](POWER_BUTTON_PROPOSAL.md) for the remaining display checks, proposed J3.7 supply change and optional charger input sensing. Those changes are outside the quoted BOM and geometry tests below.

## Decisions to carry forward

| Ref | Selected part | Impact on the current board |
|---|---|---|
| U3 | TI BQ24232RGTR · [C528622](https://jlcpcb.com/partdetail/C528622) | Match all 17 electrical/thermal pads. Keep the actual NTC and independent protection. Check current margins before release. |
| R14 | 0603WAF4701T5E · [C23162](https://jlcpcb.com/partdetail/C23162) | 4.7 kΩ 1% in the existing 0603 package. Share R11/R12’s feeder and remove C22994. Changes the optional input mode only. |
| U2 | TDK ICM-42607-C · [C2879807](https://jlcpcb.com/partdetail/C2879807) | Keep the 14 pads, five passives and I²C address 0x68. Use chip ID 0x61 in the new firmware profile. Retain the current profile for older devices. |
| J2 | HOAUC HYCW445-USBC16-730B · [C42400246](https://jlcpcb.com/partdetail/C42400246) | New centered lands and assembly origin. Hold GCT USB4110-GF-A as an alternate design if the drawing cannot be confirmed. Never substitute between these on an already fabricated footprint without checking it. |

Keep ESP32-S3FH4R2, U4, U6, Q1–Q5, all capacitors, crystal, display mating geometry, remote-button holes and the existing power-button behavior. The optional latch alternatives in the power study are excluded. Locally install the purchased LCD and header, LiPo, external 103AT-2 thermistor, three remote switches and wiring. Flash and test locally.

## What the checks establish

- [Power study](power/README.md) and [calculated limits](power/calculated_limits.json). Thirty-two baseline component checks. R13 still programs approximately 100.5 mA. GPIO36/37 remain inputs and both external pulls select USB100. USB supplies 90–100 mA **in total**, typically 95 mA. The system has priority. R14 limits a different, currently unused mode to roughly 291–361 mA at room-temperature resistor tolerance. The former 3.24 kΩ value could mathematically demand 524 mA outside the guaranteed range. Do not enable the alternate mode or raise charge current based on the 25C discharge label.
- [Motion study](imu/README.md). Twenty-five register addresses match, only the identity register differs at reset. Four desktop tests passed across isolated old/new profiles. The running application is unchanged and currently rejects the new ID. The test uses mock I²C, so it establishes software feasibility only.
- [USB study](usb/README.md) and [drawing comparison](usb/J2_overlay.svg). Keep X at 100.000 mm. Move the peg centers 0.050 mm toward the top, Y = 87.405 mm. Nominal shell center Y = 84.805 mm. Mouth extends roughly 0.345 mm over the outline. Rebuild the component-specific body, courtyard, metal, paste and origin. The supplier's undimensioned contact length was estimated at 1.10 mm from artwork. Native tests passed at 1.10 and 1.15 mm, failed at 1.20 mm. Test positions ±0.10 mm from center failed.
- [Via pricing and geometry](vias/README.md). Use actual 0.30 / 0.45 mm drill / pad for the 88 small vias if JLC accepts the nominal 0.075 mm ring. Original minimum 0.125 mm remains on the other vias. The [combined test](usb/native_drc.json) passed KiCad 10.0.6 after zone refill, including schematic parity, with all 1,825 existing track segments untouched. The test was for geometry, with original symbols and copper at U2 and U3. It did not include a change to the LCD supply. Earlier 0.49 and 0.50 mm pad estimates failed native checks.
- [Sourcing](procurement/catalog_snapshot.json). All 40 catalog MPNs matched and were eligible for Standard SMT. The only Standard-only component was U2. No listed part had the X-ray flag. JLC can still require inspection. Inventory was unreserved. The smallest stock margin was U6 [BQ29700DSER](https://jlcpcb.com/partdetail/C183096), 245 available versus 50 budgeted in the largest order.

## Procurement and economics

| Assembled | Fitted | Calculator purchase | Current material model | Proposed material model | Proposed per unit |
|---:|---:|---:|---:|---:|---:|
| 10 | 720 | 1,022 | $115.21 | $91.65 | $9.17 |
| 25 | 1,800 | 2,097 | $277.00 | $218.14 | $8.73 |
| 50 | 3,600 | 3,897 | $498.22 | $394.49 | $7.89 |

USD for fitted electronics plus modeled purchase losses and minimums, excluding bare PCB, feeders, assembly, packaging, shipping, duty and tax. Use the JLCPCB stock pool for all 40 codes, 18 Basic and 22 Extended. Match exact codes and manufacturers, one side, no substitutions. The BOM quantity is per controller. Enter the batch separately. Never multiply the BOM by the order quantity and then enter the batch again. The [purchase evidence](procurement/purchasing_details.csv) includes both scenarios, pricing tiers, extra count and links. Some parts can be billed with different allowances by the actual matcher. The current 25-unit model is $277.00 versus $277.77 previously billed in the saved quote.

The four changes reduce the 25-unit component model by $58.861. One fewer feeder saves about $1.55 using the prior order rate. JLC's [assembly price schedule](https://jlcpcb.com/help/article/pcb-assembly-price) can change. In a new dimension-only bare board quote, three surcharge lines totaled $51.30 with the small-drill preset and zero with the standard preset and optional Kelvin off. The privately saved 25-board PCBA draft has $54.66 on those lines and $20.75 X-ray. Count each line at most once.

| Planning scenario, 25 delivered to the quoted destination | Estimated delivered | Each |
|---|---:|---:|
| Old observed checkout | $707.25 | $28.29 |
| Substitute parts and remove one feeder only | $625.70 | $25.03 |
| Also remove the three old via-related charges | $551.90 | $22.08 |
| Also remove the previous X-ray fee | $523.89 | $20.96 |

Only the first row was observed at checkout. Estimates subtract the changes from the old checkout including its observed 35% duty relationship and keep $51.41 UPS shipping and $4.44 disbursement unchanged. This is sensitivity analysis, not a new tariff determination or fresh landed quote. Final amounts depend on the new Gerbers, panelization, matching, inspection and checkout. Do not apply both $51.30 and $54.66.

## Decisions that affect routing

1. **LCD VCC.** Target switched regulated 3V3 at J3.7 if the real module runs correctly from it. The existing SYS_SW path can fall below the module's 3 V listing while the ESP32 stays on. The model predicts about 2.94 V at a loaded 3.0 V cell in one example. A previous breadboard flickered on a weak 3.0 V rail. Verify a stable 3.3 V supply under startup and backlight load and check SPI voltage levels and sequencing. An existing 0.15 mm 3V3 conductor passes near the header, but the new load needs a checked supply and return path. Do not simply tap the closest thin trace. Keep the seven positions and five SPI nets unchanged. If the module requires a different voltage or level shifting, settle that before layout.
2. **Power margin.** The [new charger](https://www.ti.com/lit/ds/symlink/bq24232.pdf) allows 1.5 A recommended system output and battery discharge versus [4.5 A previously](https://www.ti.com/lit/ds/symlink/bq24074.pdf). The old approximately 1.56 A nominal protection estimate is not a guaranteed safe operating limit or a measured load. At high load and a depleted supply, the simulated demand approaches the illustrative hot protection threshold. Q1 may also lose its guaranteed gate drive. Verify the latch, startup, load steps, temperatures, short-circuit protection and idle/active net charging using suitable current-limited test equipment. Keep the original charger as a same-package fallback if margin fails. Do not use an unverified pouch for fault testing. Confirm the exact cell voltage, charge rating, temperature window and protection status before charging it.
3. **USB and factory process.** Confirm the mating shell, 5 V specification and pad tolerances. Confirm the via ring, solder-mask process on 13 thermal holes and 0.10 mm stencil. Any accepted manufacturing dimensions must be present in the actual project and exported CAM. See [factory questions](factory_review.md).

## Release sequence

1. Resolve the above checks before committing the new route. Capture the selected components, firmware variant and actual net decision in a separate revision. Re-run ERC, DRC, connectivity, schematic parity and the mechanical, thermal and protected-return checks after any edits.
2. Export fresh Gerbers, drills, bottom placements, exact BOM and bottom-side assembly drawing. Verify 72 references or reconcile every change. Keep the LCD, button and battery connections unpopulated. Do not copy or rotate from the old viewer correction table.
3. Use a fresh Standard bottom-only quote. Check drill, mask, Kelvin toggle, X-ray, loading, all positions, add-on fees, final quantity and UPS DDP before approval. Check J2 contact/peg registration and Q4/Q5 terminal mapping explicitly. Retain manual approval of files and placement.
4. After authorization, JLCPCB [Review Before Payment](https://jlcpcb.com/help/article/review-before-payment-service-for-pcba-orders) can provide factory review and reserve components for up to seven days after submission. Approved orders awaiting payment cannot be modified. Recheck the actual quote before payment. Prototype and measure before treating the revision as production-ready.

## Reproduction

Run the Python scripts in the project workspace with Python 3.13. The via and USB native checks require KiCad 10.0.6, and the IMU checks require the host compiler and dependencies in the corresponding review. Native trials use isolated temporary directories. The existing project and its lock files are never edited. Use `python -B procurement/check_stock.py` from this directory to replay the stored snapshot. The optional `--refresh` queries the public component catalog and anonymous calculator, which updates the study outputs. Reconcile dates and the text of this review after any refresh. Run `python -B build_report.py` to verify key report invariants and generate the offline HTML file.
