# Approximate package-body models for the 36 mm study

These six VRML models fill missing native KiCad preview bodies. They are **approximate package bodies, not manufacturer-qualified mechanical CAD**. XY uses nominal package dimensions and Z uses the verified maximum package height. Simplified terminals, flat faces, colors, and index markers are visual approximations. Do not use the nominal XY model alone for tolerance or enclosure clearance; `model_manifest.json` records maximum package envelopes separately. Solder-joint height and assembly tolerances remain additional mechanical considerations except where the manufacturer explicitly specifies a mounted height.

Attach each model at the footprint origin with **offset (0,0,0), rotation (0,0,0), scale (1,1,1)**. The six original footprint body centers coincide with their local origins; the offset PowerPAK drain pad does not offset the body. On a bottom-side footprint, let KiCad perform the footprint flip; do not manually invert the model.

Coordinates are authored in legacy KiCad VRML units: **1 model unit = 2.54 mm**. The generator divides every millimeter coordinate by 2.54. Do not apply a second 0.3937 scale. Unit convention was cross-checked against the official KiCad R_0603_1608Metric VRML (its 0.630-unit length corresponds to 1.6002 mm) and checked by rendering these models on the matching footprints in KiCad 10.0.6. `model_check.png` is that native render; `check_models.py` independently verifies every vertex bounding box and creates the disposable check board. No RevB board was modified.

| Reference | Approximate body model | Nominal XY | Verified maximum Z |
|---|---|---:|---:|
| U3 | BQ24074_RGT16_APPROX.wrl | 3 x 3 mm | 1.00 mm |
| U4 | TPS63021_DSJ14_APPROX.wrl | 3 x 4 mm | 1.00 mm |
| U6 | BQ29700_DSE6_APPROX.wrl | 1.5 x 1.5 mm | 0.80 mm |
| L1 | XFL4020_APPROX.wrl | 4 x 4 mm | 2.10 mm |
| Q4, Q5 | SiSA40DN_PowerPAK1212_APPROX.wrl | 3.3 x 3.3 mm outer package | 1.12 mm |
| R25, R26 | WSL2512_33mR_APPROX.wrl | 6.35 x 3.18 mm | 0.889 mm |

The BQ29700 headline 0.75 mm is nominal; the mechanical drawing specifies 0.80 mm maximum. The selected 33 milliohm WSL2512...18 belongs to the 7–40 milliohm row; its height is 0.635 ± 0.254 mm, not a generic ceramic 2512 model. The XFL4020 E termination is standard tin-silver over copper; the optional T/S termination note does not change this model.

Primary dimensional references, downloaded and mechanically inspected in this directory:

- [BQ24074 TI datasheet, PDF page 52](https://www.ti.com/lit/ds/symlink/bq24074.pdf): RGT0016C, drawing 4222419/E.
- [TPS63021 TI datasheet, PDF page 31](https://www.ti.com/lit/ds/symlink/tps63021.pdf): DSJ, drawing 4208212-3/C.
- [BQ2970 TI datasheet, PDF page 32](https://www.ti.com/lit/ds/symlink/bq2970.pdf): DSE0006A, drawing 4220552/B.
- [Coilcraft XFL4020 datasheet, PDF page 3](https://www.coilcraft.com/getmedia/50632d43-da1b-4cdb-8ab4-3029cab51df3/xfl4020.pdf): document 745-3, revised March 10, 2026.
- [Vishay SiSA40DN datasheet, PDF page 7](https://www.vishay.com/docs/76681/sisa40dn.pdf): PowerPAK1212-8 drawing 5882, 09-Jan-2017.
- [Vishay WSL...18 datasheet, PDF page 2](https://www.vishay.com/docs/31057/wslhigh.pdf): document 31057, revised September 9, 2024.
- [Official KiCad VRML unit cross-check](https://raw.githubusercontent.com/KiCad/kicad-packages3D/master/Resistor_SMD.3dshapes/R_0603_1608Metric.wrl).

Installed library alternatives were examined. The exact referenced VQFN-16 EP1.6 and PowerPAK1212 STEP files are absent. WQFN16 EP1.6, WSON6 1.5x1.5, generic DFN14 3x4, ceramic R2512, and Coilcraft **XAL**4020 STEP files exist, but generic body/terminal variants were not presented as the exact selected manufacturer package. Manufacturer model portals may require further registration/download work. The present assets are self-contained native KiCad preview geometry with explicit approximation labels and dimensional provenance.

## Independent placement validator

`check_candidate_placement.py` accepts a candidate `.kicad_pcb` and `--output` audit path. It runs native extraction on copies in a fresh temporary directory for each invocation; it never loads or saves either source PCB directly. The extraction process exits before cleanup. Shape-specific native getters are guarded by actual shape type.

System Python requires Shapely 2.1.2 (installed locally in `_validator_deps` for this task); native extraction uses the installed KiCad Python. Recreate the isolated dependency folder if needed:

```powershell
python -m pip install --target tmp/revc36_models/_validator_deps shapely==2.1.2
python tmp/revc36_models/check_candidate_placement.py tmp/revc36_feasibility/placement_candidate.kicad_pcb --output tmp/revc36_models/placement_audit.json
```

The check preserves the 81 electrical references (only H1–H4 omitted), values, MPNs, physical pad/net contracts, and 37 singleton NC nets. It checks the exact 36 mm native circle, 0.35 mm copper-edge minimum, 0.25 mm drill-edge minimum, same-side SMT body/courtyard collisions, and every through-hole or plated land projected against other SMT bodies, courtyards, and copper pads on both sides. Native polygons use 0.001 mm conservative outer approximation. Body checks use convex fabrication-graphic envelopes, which are explicitly distinct from courtyard boundaries. Courtyard-only projection warnings are reported separately from physical collisions.

U1 thermal pad57 requires nine 0.30 mm filled/capped holes; U3 pad17 requires four 0.20 mm; U4 pad15 requires fifteen 0.20 mm. Fill/cap identification grants no blanket opposite-side placement exemption. Opposite-side non-GND pads and switching/power package bodies are excluded from the native MCU body envelope, transformed documented oscillator boxes, and the IMU 4.2 mm square reserve. The MCU island transform is derived from actual matched native pad coordinates; oscillator locations are checked against it. Routed traces, uninterrupted ground, current handling, thermal performance, and enclosure/clip clearances require later qualification.

`test_placement_predicates.py` supplies 15 geometry/net corruption cases, including USB NPTH projection, courtyard-only distinction, thermal-pad conflict, circular-edge clearance, non-GND/GND quiet-area handling, and rotated clock reserve mapping. It writes `placement_predicate_tests.json`. These are checker tests, not physical hardware tests.
