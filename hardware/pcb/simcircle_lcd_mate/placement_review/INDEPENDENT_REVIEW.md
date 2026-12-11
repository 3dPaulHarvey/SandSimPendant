# Independent LCD/controller placement review

The placement candidate `tmp/simcircle_mating_board/placement_candidate.kicad_pcb`, SHA-256 `d400bb3ed62f07bb1b65f1f857e0865bd06262cc2330a14d21f36ca4e19da640`, passes the independent geometry and electrical-preservation checks with **0 issues and 0 warnings**. This is an **unrouted placement sample**, not a fabrication release or runtime qualification.

The review uses native KiCad pad/courtyard geometry extracted from unique private project copies, then independent general-polygon checks. It leaves the candidate, published remote variant, Rev B board and user models unchanged. The audit does not substitute a circular boundary for the actual model outline.

## Verified on this candidate

- Two copper layers; 1.6 mm controller PCB. The outline matches the user STEP's 37 mm circular body with a 23 mm-wide lower extension, giving a 37 × 45.5 mm overall PCB envelope. The native outline has two arcs and three straight lines. This is not a 36 or 38 mm disk.
- All 80 existing electrical references retain their values, MPNs, footprint identities, net assignments, drill sizes, pad dimensions and local pad geometry under the appropriate rotations/reflections. Added H1/H2 are the only additional footprints, making 82 total.
- All 69 SMT packages, the through-hole USB connector, wire interfaces and flat service pads are on the rear. The two mechanical holes are non-assembly features. U2 is at rear-side 0°, requiring the new LCD-mate firmware profile.
- H1/H2 are Ø2.0 mm NPTH at model centers (−9.625, 21.15) and (+9.625, 21.15) mm relative to the display center. Their actual screw/standoff fit remains unqualified.
- J3 has seven through-hole pads at 2.54 mm pitch, centered at (0, 24.75) mm. Front-view left-to-right nets are LCD_RST, LCD_CS, LCD_DC, LCD_MOSI, LCD_SCK, GND, SYS_SW. The pitch is the accepted breadboard-fit assumption; the row center comes from dummy geometry and still needs a real mating check.
- The three remote button pairs are at the lower left in the display-front view. Pad 1 is the red signal wire and pad 2 is black system GND. POWER uses GATE; GAME1/GAME2 retain their names. Black is not raw battery negative.
- USB is centered at the display top. Its native fabrication body extends 2.45 mm past the PCB's top. All copper and holes remain inside: minimum copper-edge distance 0.411 mm; minimum drilled-hole-edge distance 0.561 mm. Cable and enclosure mating remain unverified.
- No collisions in 2,415 same-side package-pair checks or 4,852 through-hole/land projections. Fourteen opposite-side quiet regions are free of non-ground pads; the MCU/clock transform and thermal-pad counts are preserved. Quiet-plane continuity cannot be established until routing exists.
- C20/C21 VIN-pad distances improved to 2.197/1.493 mm. IMU C13/C14/C15 distances remain 1.188/1.338/1.746 mm. R27/R28 gate-bleeder distances improved to 3.891/3.995 mm. These distances are placement evidence, not manufacturer-qualified parasitic-inductance limits.

## Material work still outstanding

There are no routed tracks or vias in this candidate. The protection FETs remain separated from the lower shunts/protector: the Q5.1-to-R25.1 span is 33.550 mm, and the nearest J1 battery-negative-to-Q4 source-pad span is 30.918 mm. These are straight-line lower bounds, not trace lengths. Wide power copper, sensing topology, voltage drop, protection-trip behavior and uninterrupted quiet grounds need routing and verification.

The model's real underside features extend 1 mm beneath its PCB. A conceptual 2.5 mm PCB-to-PCB gap leaves 1.5 mm clearance to those features, but no supplier connector stack, solder fillets, deflection or tolerance stack has been qualified. The source model contains continuous dummy header bars, not seven validated pins. The supplied no-dummy-header STEP is a derived assembly aid, not a new supplier part.

The dedicated firmware build requires both `SIMCIRCLE_REV_B=1` and `SIMCIRCLE_LCD_MATE=1`; use `build-lcd-mate-firmware.ps1`. Legacy Rev B IMU-axis defaults do not match the rear-mounted sensor. Compilation is separate from display, sensor-axis, button, power-latch and memory behavior on assembled hardware.

## Reproduction and evidence

Run from the repository root:

```powershell
python tmp/simcircle_lcd_mechanical/check_integrated_candidate.py tmp/simcircle_mating_board/placement_candidate.kicad_pcb --placement-spec tmp/simcircle_mating_board/placements.json
python tmp/simcircle_lcd_mechanical/test_candidate_checker.py
```

`candidate_review.json` contains the candidate/source/checker hashes, measured geometry, preserved electrical contract, locality distances and remaining limits. `candidate_native_geometry.json` is the native snapshot used by the independent predicates. `checker_mutation_tests.json` records rejection of 22 deliberate negative mutations. `mechanical_contract.json` binds the extracted model dimensions to the original STEP/STL hashes. `model_orthographic.png` is the inspected model drawing.

Native DRC/ERC/schematic-parity results are produced independently by the parent staging workflow; this report makes no replacement claim for those checks.
