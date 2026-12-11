# Measured LCD motherboard placement study

`placement_candidate.kicad_pcb` is an **unrouted** placement candidate. It is not a fabrication release.

The measured analytic outline comes from `../simcircle_lcd_mechanical/mechanical_contract.json`: radius 18.5 mm, neck width 23 mm, join at y = 14.491376746 mm and bottom edge y = 27 mm. Coordinates here use the display front view: +x right and +y down. Add (100,100) mm for native KiCad coordinates. The motherboard remains 1.6 mm thick; the supplied display PCB model is 1.4 mm thick.

The 80 electrical references retain their baseline values, MPNs, footprint IDs, pad sizes/drills and pin-net assignments. All 69 installed SMT parts and USB are on B.Cu. Three unpopulated service pads and all wire-pad features are also on B.Cu. H1/H2 add two mechanical, excluded-from-BOM 2.0 mm NPTH holes. No installed LEDs or onboard buttons were added.

The seven-pin LCD landing has a working row at y = 24.75 mm, 2.54 mm pitch, pin 1 at x = -7.62 mm. The model's simplified pins do not prove the actual header pitch, row datum, pin order or solder fit. Those remain assembly checks. The USB mouth faces the top and overhangs the circle by nominally 2.45 mm; the original approximate 3.5 mm target was reduced to retain supported copper. The three remote button pairs occupy the lower left in the display front view. Rear views mirror their apparent positions.

## Reproduction

Use KiCad 10 bundled Python. These scripts only write this scratch folder and use private native board copies:

1. `prepare.py` extracts native front/rear footprint variants from the preserved remote-button project.
2. `pack.py` performs the initial rear-side placement using complete critical groups where possible.
3. `polish.py` fixes the lower button edge margin, establishes U2 B0 orientation, and locates USB series resistors and local bypassing.
4. `local_revision.py` puts C20/C21 beside the converter VIN, moves the protection gate bleeders near their FETs and defines interface captions.
5. `build_candidate.py` generates the native board, two analytic arcs and three outline segments, mounting holes and labels. It also transforms the opposite-layer ground-reserve metadata.

The native board UUIDs are regenerated; compare physical geometry, contracts and placement metadata rather than expecting a byte-identical hash from a rebuild.

## Validation and limits

Final graphics-cleaned candidate SHA-256:

`d400bb3ed62f07bb1b65f1f857e0865bd06262cc2330a14d21f36ca4e19da640`

The preceding candidate `04ad0cf90a3ed130d58aa5992216cbcf9242ae363d7d158848c43abb57f774d7` passed independent review with zero issues and zero warnings. Final graphics cleanup removed only three front service captions because the service pads exist on the rear. The parent workflow reruns native project staging/DRC and independent checks against the final hash; consult `../simcircle_lcd_mechanical/candidate_review.json` for its bound hash. Packaging is performed separately by the parent workflow.

The MCU/clock and IMU groups preserve their relative geometry through rigid transforms. C20/C21 intentionally differ from the previous regulator group: their SYS_SW pad-to-VIN distances are now 2.197 mm and 1.493 mm. U2 is B.Cu, native 0 degrees. Front copper under MCU, clock, IMU, converter and USB is reserved for quiet ground.

The FET pair, protector and current shunts are spatially separated. Final routing must establish low-resistance wide current paths and clean Kelvin sensing; area fit and zero geometric violations do not establish current-loop, voltage-drop, thermal or production qualification. LCD spacing, solder-tail trimming, mounting hardware and connector cable clearance also require mechanical confirmation. Support the display and cable loads with mechanical features rather than relying on the seven soldered electrical pins.
