# SimCircle controller — assembly handoff

The intended order is a **factory-populated controller board**, using JLCPCB Standard assembly on the rear face. The LCD, 500mAh 1S cell, three remote buttons and battery-temperature sensor are installed locally, followed by flashing and functional testing. These notes accompany the final integrated board; they do not establish vendor acceptance or a completed hardware qualification.

## Factory scope

The BOM contains **72 SMT references / 41 exact JLC part codes**, including USB4110-GF-A / C5143397 with SMT contacts and four SMT shell anchors. The factory must include the IMU's required X-ray service. J3's LCD holes, the three button hole pairs J5/J6/J7, battery pads J1 and NTC pads J4 remain empty. Do not purchase header/socket bodies for those references. R29/R30 remain fitted internal zero-ohm links.

Use two copper layers, 1.6mm FR-4, green mask and 1oz copper. OSP is the cost-review finish candidate, not a confirmed assembly-process acceptance. Retain the keyhole outline and LCD pin alignment. Standard assembly may require a vendor panel, rails, fiducials and tooling holes; their cost belongs in the final order quotation.

The U1/U3 thermal treatment has 13 ordinary 0.30mm plated holes, mask islands/tenting and segmented paste, with no epoxy fill or copper cap. The supplied openings must survive CAM review unchanged in intent. Request a 0.10mm stencil where acceptable to the assembly process; 0.12mm is the reviewed upper alternative for U3's current apertures. See [manufacturer instructions](MANUFACTURER_INSTRUCTIONS.md) and [handoff review](HANDOFF_REVIEW.md).

Existing 0.45mm pad / 0.20mm drill signal vias are retained; new vias use 0.30mm drills with 0.60mm pads, plus one 0.55mm DOUT pad. The published surcharge condition for 0.20/0.25mm drills applies to pad diameters **below** 0.45mm. The retained sizes therefore do not establish a small-hole fee, and final job quotation determines any charge. Ordinary tenting does not require the filled/capped-via upgrade. [JLC fabrication capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)

## Local connections and stack clearance

| Connection | Local installation |
|---|---|
| J1 battery | Pin 1 BAT_POS; pin 2 CELL_N. Use the battery negative terminal here, not a convenient system-GND pad. |
| J3 LCD | Pins 1–7: RST, CS, DC, SDA/MOSI, SCL/SCK, GND, VCC/SYS_SW. Fit the purchased LCD's 2.54mm-pitch pins to the aligned row. |
| J4 temperature sensor | External specified 10k NTC, BAT_TS to GND; thermally couple it to the cell. It is not factory fitted. |
| J5 remote power button | Normally-open momentary contact between GATE and GND. |
| J6 remote game button 1 | Normally-open momentary contact between GAME1_BUTTON and GND. |
| J7 remote game button 2 | Normally-open momentary contact between GAME2_BUTTON and GND. |
| J8 / TP1–TP3 | Service/programming pads; no factory connector fitted. |

Use insulating standoffs/spacers in the LCD sandwich. The clear gap must accommodate the real LCD header/solder tails, USB locator geometry and all remaining protrusions on the facing surfaces. Do not clamp the two PCBs together merely because their outlines and pin row align. Verify the physical sample before fixing a final enclosure gap; the model's dummy pin geometry did not establish finished solder-tail height. The all-SMT USB's front anchors require a smaller overhang than the superseded connector; preserve its top exit while checking the final enclosure opening against the integrated board.

No firmware is programmed by this order. Inspect polarity and solder joints, verify supply rails and the protected battery path with a current-limited bring-up, then flash the project's compatible ESP32-S3 firmware and test LCD, IMU, USB and all three buttons. Verify the external NTC is connected before interpreting charging behaviour.

R13 = 8.66k programs approximately **103mA nominal charge current**. The default charger setting still limits **total USB input to 100mA**, shared with the operating load, so actual cell charging can be lower and is not guaranteed to outpace an active system. This revision does not approve a higher charging rate for the unidentified cell.

## Catalog material cost only

The following uses the freshly retrieved public JLC price tier at each exact fitted usage quantity. All 41 returned MPNs matched and stock covered 50-board usage when checked; stock is not reserved.

| Boards | Fitted materials per board | Batch fitted materials |
|---:|---:|---:|
| 10 | $11.1210 | $111.210 |
| 25 | $10.9446 | $273.615 |
| 50 | $9.9154 | $495.770 |

These are **not order totals or quotations**. They exclude PCB fabrication, assembly, setup/feeder costs, X-ray, stencil, tooling/panelization, any fabrication surcharges, purchasing overages/loss/minimums, shipping, duty and tax. Component pre-purchase minimums are distinct from assembly-order usage and must not be substituted blindly into the calculation.

At 25-board usage, the largest per-board material items are ESP32-S3 $3.0370, BQ24074 charger $1.8863, IMU $1.6558, USB4110 connector $1.1246 and TPS63802 regulator $0.8092. Exact inputs and calculations are in [material_cost_estimate.csv](material_cost_estimate.csv), [material_cost_estimate.json](material_cost_estimate.json) and `material_cost_from_catalog.py`.

Before ordering, check the final native CPL in JLC's placement preview, especially the replacement USB and every polarized or pin-1-dependent package. The USB4110 origin is at nominal body centre, but that does not confirm JLC machine coordinates. The CPL is an honest native export; it does not claim already-verified JLC machine rotations. No paid order is authorized or placed by these files.
