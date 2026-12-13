# Independent seed-board thermal and sourcing review

Reviewed 2026-12-10, America/Los_Angeles. This is a scoped review of U1/U3 replacement preservation, thermal mask/paste construction, and selected-part sourcing. Converter and lower-board routing were under active redevelopment and were not qualified here.

Snapshot: `thermal_seed.kicad_pcb`, SHA-256 `a6c83ad97f54793802246df672dc0f861d6b9e7efa40947c0af70b3bee89714e`. Later root edits must be checked in the final integrated files.

## Findings requiring integration/manufacturing attention

1. **Preserve the drawn thermal solder-mask openings.** The 0.40mm square mask islands over 0.30mm drills leave 0.05mm nominal coverage from a drill edge to the nearest opening. Increasing the mask openings by 0.05mm consumes that entire coverage margin. The current seed uses zero expansion and passes scoped thermal mask/clearance DRC. JLC's current guidance distinguishes standard 1/2-layer +0.05mm expansion and permits a “Do not modify original solder mask size” instruction. Include that instruction for these thermal constructions and obtain a production-file review; the clean CAD result is not manufacturing acceptance. [JLC mask guidance](https://jlcpcb.com/blog/basic-design-of-solder-mask)

2. **Use a suitable stencil thickness and preserve the no-paste-over-drill intent.** U3's narrowest aperture is 0.18×1.5mm. Its rectangular area ratio is 0.804 at 0.10mm thickness, 0.670 at 0.12mm, and 0.536 at 0.15mm. The first two meet JLC's published 0.66 area-ratio criterion; 0.15mm does not. Prefer 0.10mm for the complete fine-pitch board, or a reviewed equivalent. JLC lists >0.08mm minimum laser aperture and 0.10/0.12mm as standard thicknesses, so these dimensions do not inherently require a premium stencil. Default factory aperture optimization must not recreate openings over the thermal drills. [JLC aperture criteria](https://jlcpcb.com/blog/stencil-aperture-design-geometry-area-ratio-tips), [stencil capabilities and aperture modification policy](https://jlcpcb.com/capabilities/pcb-stencil-manufacturing)

3. **USB manual-solder issue is resolved by the selected replacement.** The snapshot originally used USB4085-GF-A / C7095263 (`manualWeld`), which also failed the later component-PTH annular-ring screen. J2 is now USB4110-GF-A / C5143397, with SMT contacts and SMT shell anchors. All 72 factory-fit references are now SMT. Keep the previously selected Standard assembly service because the IMU's earlier service eligibility was Standard-only. The full new land-pattern and mechanical review is in [USB_REPLACEMENT_REVIEW.md](USB_REPLACEMENT_REVIEW.md). [JLC assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)

4. **IMU X-ray is a catalog requirement, not an optional omitted extra.** C3288646 / ICM-42670-P reports `xrayFlag=true`. All other chosen catalog records report false for this flag. Include any resulting order charge.

5. **Thermal pad classification was incomplete in the reviewed seed.** U1/U3 thermal PTH lands lacked `pad_prop_heatsink`, causing two `footprint_type_mismatch` warnings. These are thermal vias, not component terminals. The power-library agent has corrected the generator and library; root is applying the corresponding embedded-pad classification. The component footprints must stay SMD for assembly. This corrects the object classification without suppressing a DRC rule.

## Geometry checks passed

U1's 56 and U3's 16 perimeter pads retain their original absolute positions, dimensions, angle, copper/mask/paste layers and net names. The new embedded pad geometry also matches the transformed power-library footprints exactly. The ordinary thermal construction preserves the continuous component-side copper EP, adds plated holes with no mask opening on the opposite side, and supplies mask-only/paste-only aperture geometry above that copper.

| Measurement | U1 ESP32-S3 | U3 BQ24074 |
|---|---:|---:|
| Ordinary thermal holes | 9 | 4 |
| Drill / pad diameter | 0.30 / 0.60mm | 0.30 / 0.60mm |
| Nominal annular ring | 0.15mm | 0.15mm |
| Mask opening area | 31.05mm² | 1.92mm² |
| Paste area / EP area | 57.97% | 53.44% |
| Minimum paste-to-drill edge distance | 0.161mm | 0.060mm |
| Minimum mask coverage past drill edge | 0.050mm | 0.050mm |

There are no U1/U3 electrical-clearance, solder-mask-bridge or hole-clearance violations in the snapshot DRC. The review copy intentionally has no final project library links, so its library-not-configured warnings are not integrated-project findings. Other DRC findings belong to the active routing regions and are not cleared by this review.

JLC describes ≤0.4mm holes as preferable for tenting; 0.30mm is within that size guidance. The mask is a liquid-applied coating, however, and tenting is not a filled/capped via guarantee. Thermal performance, solder loss/voiding, and factory CAM acceptance remain prototype qualification items. [JLC via-covering process](https://jlcpcb.com/help/article/pcb-via-covering)

## Exact-part sourcing check

All **41 distinct JLC codes / 72 factory-fit references** were refreshed through JLC's public component-detail API. Every returned MPN exactly matches the selected BOM MPN. All codes reported stock sufficient for 50-board usage; this is an unreserved snapshot, not a purchase guarantee. The least stocked selected type is BQ29700DSER / C183096 at 353 reported available versus 50 needed for 50 boards. The CSD13202Q2 pair reports 1,012 versus 100 needed. No footprint/package incompatibility was found in the reviewed exact-part mappings.

The initial C20526 query received HTTP 429 and succeeded on the later retry. Current and superseded individual response snapshots, prices, assembly flags, stock, loss quantities and minimum-order fields are saved under `catalog/`; `sourcing_audit.json` joins the 41 current codes to every fitted reference. `preMinPurchaseNum` is a component pre-purchase minimum and must not be confused with `minPurchaseNum` or `leastPatchNumber` for the assembly order.

C86038 has been merged into one BOM row containing C1/C17/C18/C20/C21. Its exact part is GRM21BR71A106KE51L, 10uF 10V X7R. C26 now shares the existing C1525 100nF 16V X7R 0402 code on 5V-only VBUS; both CC resistors use C25905 5.1k 1% 0402. C15 remains the original 2.2uF 10V X7R 0603 to retain its decoupling-capacitance basis. The builder groups identical MPN/code/footprint records independently of display-value wording; the upload now has 41 rows and 72 fitted references.

Artifacts: `thermal_native_audit.json`, `thermal_geometry_measurements.json`, `U1_thermal_apertures.svg`, `U3_thermal_apertures.svg`, `thermal_seed_drc.json`, and `sourcing_audit.json`. Audit scripts are included; they do not edit the integrated board.
