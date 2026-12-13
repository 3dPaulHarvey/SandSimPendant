# J2 • centered USB-C feasibility for SimCircle

**Preferred candidate is HOAUC HYCW445-USBC16-730B, [JLCPCB C42400246](https://jlcpcb.com/partdetail/C42400246).** Keep the port centered. Move its locating holes 0.050 mm toward the top. The trial pattern passed KiCad 10.0.6 with all 1,825 routed segments unchanged. Hold the production footprint until dimensions, plug access and factory alignment are confirmed.

![Native bottom-layer land comparison in top-view coordinates](J2_overlay.svg)

## Sourcing and design boundary

The December 12, 2026 [JLC catalog record](https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode=C42400246) showed 2,020 available, Extended SMT, Economic and Standard eligible, no X-ray flag, no placement-loss addition, $0.1293 at 25 and $0.1033 at 50. The [current GCT C5143397](https://jlcpcb.com/partdetail/C5143397) price of $1.1240/$0.9802 makes the potential saving $24.87/$43.85 per batch. Both designs use one connector code, retaining the same Standard feeder count. No inventory is reserved.

The [HOAUC drawing](https://atta.szlcsc.com/upload/public/pdf/source/20241127/35FCB545C39DE4A1C88F133406ABA95A.pdf) and [JLC part page](https://jlcpcb.com/partdetail/HOAUC-Type_C/C42400246) support four SMT shell feet, two unplated pegs and USB 2.0 data with CC1 and CC2. The project uses a 5 V sink and native USB data. Retain R23/R24, R21/R22, U5 and all capacitors. No firmware or outline change is expected. The connector's catalog rating of 3 A does not authorize the controller to draw 3 A.

## Proposed dimensions for a later CAD revision

Use native KiCad board coordinates in millimeters, viewing the bottom copper from above. X increases rightward and Y toward the display header. The J2 body center is (100.000, 84.805), bottom, native 0°, mouth up. Relative to the 37 mm circle centerline the lateral move is **zero**. The mouth sits at Y = 81.155 mm, giving 0.345 mm nominal projection beyond the top tangent. A machine-library origin may differ from this body reference.

| Feature | X offset about 100 | Y center | Width × length |
|---|---:|---:|---:|
| Locator pair | ±2.89 | 87.405 | Ø0.65 NPTH |
| Front shell lands | ±5.17 | 83.925 | 1.80 × 1.60 |
| Rear shell lands | ±5.17 | 87.905 | 1.80 × 1.50 |
| Four shared GND/VBUS lands | ±3.20, ±2.40 | 88.555 | 0.60 × 1.10 |
| Eight single signal lands | ±1.75, ±1.25, ±0.75, ±0.25 | 88.555 | 0.30 × 1.10 |

Reuse the original logical pin order and X centers. From left to right in native board coordinates the row is A1/B12 GND, A4/B9 VBUS, B8 NC, A5 CC1, B7 D−, A6 D+, A7 D−, B6 D+, A8 NC, B5 CC2, A9/B4 VBUS, A12/B1 GND. Each shared contact pair remains one physical land. Preserve all four grounded shell connections. The proposed signal rear edges are at the current Y = 89.105. Trial corner-radius ratios are 0.25 on electrical pads and 0.125 on the shell. The modeled rear courtyard reaches Y = 89.605.

**The signal land length is inferred.** The manufacturer's recommended artwork omits an explicit length. The vector rectangle length of 11.04 PDF points scaled by the 104.16-point span between shell centers at 10.34 mm implies 1.096 mm. Trial length is 1.10 mm. The drawing also has a hatch/rectangle discrepancy around B6. Use the explicitly dimensioned symmetric centerlines and pin identifiers for review. Do not generate manufacturing copper by tracing raster art. Original drawing SHA-256 is `217a580166e0707243d8da5dbcf256673f05814ae89873ec46bc2589be7eccc8`.

## Geometry and native checks

[Independent screen](geometry.json) against the original copper found 0.622 mm minimum to the top arc, 0.213 mm to other-net tracks, 0.280 mm to other-net vias, 0.200 mm between electrical lands and 0.257 mm from locator edge to fixed copper. All old track contacts remain and each shell land fits within its old copper envelope. The old ground pour is 0.1505 mm from the new locator holes at four locations across both faces. Refilling the pours resolves these stale clearances.

[Native DRC results](native_drc.json) use isolated KiCad copies, scratch local footprint geometry synchronized with J2, all severities, all track errors, zone refill, schematic parity, no ignored checks. The 0.127 mm net-class clearance and 0.20 mm minimum hole clearance remain active.

| Trial | Result after refill |
|---|---|
| Current board control | Pass |
| Centered, pegs 0.05 mm forward, 1.10 mm lands, original vias and rules | Pass |
| Same pattern, 88 small vias changed to 0.30 drill / 0.45 pad | Pass with explicit 0.075 mm minimum ring |
| Same larger-drill trial with 1.15 mm lands | Pass |
| Same larger-drill trial with 1.20 mm lands | Fail, four hole-clearance reports |
| Original peg positions, 1.10 mm lands, larger drills | Pass |
| 0.10 mm left or right of preferred center, larger drills | Fail on either side, one or four violations respectively |

The larger-drill trials deliberately change the minimum via ring from 0.125 to 0.075 mm in scratch. That fabrication decision is separate from J2. Neither the source PCB nor the project settings were edited. Original identifiers stay in the temporary files, so parity only verifies the preserved connectivity. Native checks do not validate a future part number, footprint release, electrical performance or the placement machine.

Run `python -B check_usb.py` with Shapely 2.1 and `python -B check_native.py` with KiCad 10.0.6 to reproduce the checks from this directory. The latter removes its scratch projects automatically.

## Before ordering

1. Confirm the supplier's land length, peg tolerance, mounted height and suitability for continuous 5 V operation. The drawing shows nominal Ø0.50 pegs with Ø0.65 holes, giving 0.075 mm nominal radial play. Its broad general tolerances do not establish worst-case fit. The AC withstand figure is a separate test. Allow shell width up to 11.60 mm and check real cable insertion in the enclosure. [LCSC listing](https://www.lcsc.com/product-detail/C42400246.html)
2. Use a new, correctly named footprint with updated body, courtyard, silk and assembly datum. Verify mask expansion, underside insulation and paste over the reduced anchors. Refill copper, rerun DRC and verify continuity through the shield and ground pads.
3. Check the exact C42400246 bottom-side placement against both locating pegs, all 12 physical electrical lands and all four shell lands. Require an upward-facing opening and correct translation. Do not copy the GCT offset or assume the library marker is pin 1. [JLC assembly FAQ](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2)
4. Check both plug orientations for power, USB enumeration and flashing on a prototype. Verify cable retention and joint integrity. If the supplier cannot resolve fit before the build, the existing [GCT USB4110-GF-A](https://gct.co/files/drawings/usb4110.pdf) remains the routed fallback, still subject to its own placement review.

