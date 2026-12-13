# Final native-board manufacturer capability screen

The completed native PCB was independently checked at SHA-256 `11023303943d5fde38ba463a6ef055ecb54f5f6834578beebf9ce03849100948`. The earlier USB component-PTH ring deficiency is resolved by the all-SMT USB4110, and the H2 NPTH clearance is corrected. Final KiCad DRC reports zero violations, zero unconnected items and zero schematic-parity issues, with no ignored checks or exclusions. This remains an engineering screen, not JLCPCB production acceptance.

| Final native observation | Result |
|---|---|
| 2 copper layers, 1.6mm thickness | Matches requested construction. |
| Minimum routed trace width 0.15mm; native clearance rule 0.10mm | Passes the selected 1oz rule set. |
| 88 routing vias: 0.45mm pad / 0.20mm drill | 0.125mm radial ring; meets the separate via rule. |
| 83 routing vias: 0.60mm pad / 0.30mm drill | 0.15mm radial ring. |
| One DOUT via: 0.55mm pad / 0.30mm drill | 0.125mm radial ring. |
| 13 U1/U3 thermal holes: 0.60mm pad / 0.30mm drill | Thermal-via rule applies; exact mask/paste process review remains necessary. |
| 15 external plated connection holes: 1.10mm drill / 1.90mm pad | 0.40mm ring; all pass the separate 0.28mm unrelated-copper screen. |
| Four NPTH holes | Two 2.0mm mounting holes and two 0.65mm USB locators; final 0.20mm hole-clearance rule passes. |
| USB4110-GF-A | All contacts and four shell anchors are SMT. No component insertion holes or plated slots remain at J2. |
| 285 SMD copper pads | No different-net pad pair falls below 0.15mm spacing. |
| 204 unique drill operations | 200 PTH round + 4 NPTH round; no duplicate operations or slots. |

The 0.28mm screen uses native shapes on both copper layers, including pads, straight/arc tracks, vias and actual filled zones. Same-net copper is excluded. Component/wire PTHs are distinguished from ordinary routing and thermal vias. The outline and J1/J3/J5–J7/H1/H2 geometry and nets match the original source board exactly.

Current JLC rules distinguish via geometry from component insertion holes. The retained 0.45/0.20mm vias do not meet the listed extra-charge condition for 0.20/0.25mm drills with pads below 0.45mm; final job pricing still controls. Do not treat the earlier estimated small-hole surcharge as an established charge. [JLC fabrication capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)

U1/U3 match their local thermal libraries at the final placements. They retain 0.30mm ordinary plated thermal holes, mask islands/tenting, and segmented paste without fill/cap. Native aperture expansions are zero; nominal mask coverage beyond the drill edge is only 0.05mm. U1/U3 paste coverage is about 58.0%/53.4%; U3's narrowest paste aperture is 0.18mm. Request 0.10mm stencil thickness, with 0.12mm the reviewed upper alternative, and obtain CAM/assembly-process review of mask registration and paste release. These geometry checks do not establish voiding or thermal performance. [Stencil capabilities](https://jlcpcb.com/capabilities/pcb-stencil-manufacturing)

One cosmetic limit remains: 21 visible board legends use 0.7mm text height and 0.10mm strokes. JLC's current published legibility guidance is 1.0mm and 0.15mm. Copper and mating geometry need no change for this issue; use the supplied assembly drawing for connection identification and resolve any legend adjustment in CAM. Do not claim those small legends are guaranteed legible.

Evidence: [identity/BOM audit](final_integrated_identity_audit.json), [native DRC](final_independent_drc.json), [component PTH screen](final_component_pth_audit.json), [SMD spacing](final_smd_pad_spacing_audit.json), [native drill inventory](final_native_drills.json), [dimensional audit](final_manufacturer_capability_audit.json), [thermal library comparison](final_thermal_native_audit.json), [thermal measurements](final_thermal_geometry_measurements.json), [mechanical preservation](final_mechanical_audit.json). Earlier `manufacturer_seed` and `thermal_seed` reports are historical and are superseded by these final reports.

