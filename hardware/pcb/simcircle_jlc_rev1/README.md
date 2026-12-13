# SimCircle JLC-01 — routed controller prototype

The cheaper JLCPCB component selection is implemented and routed. This is a two-copper-layer, 37 × 45.5mm keyhole controller with **72 SMT components on the rear face**, using **41 exact JLC part codes**. The purchased LCD, battery, external NTC and three remote buttons are fitted locally. No purchase has been made.

Open [the KiCad project](simcircle_jlc_rev1.kicad_pro). Its matching schematic and PCB are in this directory. Use KiCad 10 with its standard libraries, plus the included local symbol/footprint libraries. The original routed project and firmware are preserved.

## What changed

- TPS63802 buck-boost regulator, its inductor/capacitors/feedback network, and the JLC-selected protection MOSFETs and current-sense resistors have their actual reviewed footprints and new copper connections.
- The four formerly front-mounted resistors are now on the rear. The LCD-facing face has no factory-fitted components.
- The measured outline, direct 7-pin LCD row at 2.54mm pitch, battery connection, three remote-button hole pairs, mounting holes, ESP32 and IMU placements are retained.
- J2 is GCT USB4110-GF-A / C5143397. Its contacts and shell anchors are surface mount. The former USB4085 land pattern could not meet JLC's component-through-hole annular-ring and clearance rules without incompatible geometry. This change removes factory through-hole soldering.
- USB still exits at 12 o'clock, but its metal mouth now extends approximately **0.325mm** beyond the circular PCB radius, versus about 2.45mm previously. The wider shell anchors required moving the charger and shrinking C26/R23/R24 to qualified 0402 parts. Check this changed opening against the enclosure and real cable.
- The routing preserves 1123 of 1874 original trace segments, or **52.5% of original trace length at identical geometry**. This conservative comparison does not count reused routes that were split or shortened. Most redevelopment is around the power circuit and USB connector.

## Files for review and quotation

| File | Purpose |
|---|---|
| [Gerber/drill ZIP](fabrication/simcircle_jlc_rev1_gerbers.zip) | Two copper layers, mask, silk, outline and plated/non-plated drills |
| [JLC BOM](assembly/jlc_bom.csv) | Exact manufacturer parts and JLC codes; 72 fitted references |
| [JLC CPL](assembly/jlc_cpl.csv) | Native KiCad positions/rotations; all fitted parts on Bottom |
| [Rear assembly drawing](assembly/rear_assembly.pdf) | Component identification and orientation review |
| [Assembly instructions](review/ASSEMBLY_README.md) | Factory scope and local wiring |
| [Manufacturing instructions](review/MANUFACTURER_INSTRUCTIONS.md) | Process details for JLC review |
| [Firmware instructions](README_FIRMWARE.md) | Existing matching LCD-mate profile |

The proposed service remains JLCPCB Standard PCBA, one assembly face, 1.6mm FR-4, 1oz copper and green mask. OSP is the cost-review finish candidate. Factory rails/panel handling and the IMU's required X-ray remain part of the quotation. No filled/capped vias are requested. Preserve the supplied thermal mask and paste geometry; prefer a reviewed 0.10mm stencil. The native CPL still needs its ordinary JLC placement-preview/orientation review.

Fresh public-catalog estimates are about **$11.12 / $10.94 / $9.92 fitted materials per board at 10 / 25 / 50 boards**. These are not delivered prices: fabrication, assembly/setup, overages, panel/stencil, X-ray, shipping and tax are additional. See the exact inputs in [material estimates](review/material_cost_estimate.csv). Stock and order prices are not reserved.

## Checks and remaining physical work

Native KiCad checking reports **0 DRC violations, 0 unconnected items, 0 schematic-parity issues and 0 ERC findings**. Checks include all-track-errors and refilled copper zones. An independent audit matches every fitted reference, footprint, pin/net, MPN and JLC code. Gerber/drill origin and drill inventory checks are included. No PCB DRC exclusions are used.

The images in [preview](preview/) use the real placed PCB. Replacement component bodies are dimensioned approximations; the LCD body comes from the supplied measured model. LCD pin cross-section and the 2.5mm stack gap are illustrative. Verify solder-tail length, actual hole fit, spacing, cable access and insulation with the physical parts.

CAD checks do not establish factory acceptance or hardware performance. JLC must review the thermal mask/paste process and final placements. A first assembled prototype still needs supply/load, USB, memory, LCD/IMU, latch, charger, battery protection and heat testing before a larger production order.

Inherited connection legends use 0.7mm text with 0.10mm strokes, below JLC's published 1.0mm/0.15mm legibility guidance. Their readability needs CAM review; the larger assembly drawing and connection table provide the reference labels independently.

R13 = 8.66k sets approximately **103mA nominal battery charge current**. Existing firmware leaves the charger at **100mA total USB input**, shared with the load. Charging while running may therefore be slow or absent. The unidentified cell's 25C discharge marking does not authorize a higher charge rate. No higher charge rate or runtime current measurement is claimed by this revision.

## Reproducibility

[Export manifest](fabrication/export_manifest.json), [routing reuse](checks/routing_reuse.json), [source preservation](checks/source_preservation.json), and [final identity audit](review/final_integrated_identity_audit.json) record the checked revision. Package hashes are in `package_manifest.json`. Intermediate routing boards and lock files are intentionally excluded from the editable-project ZIP.
