# SimCircle 36 mm placement sample

**PLACEMENT SAMPLE - UNROUTED. This is an editable placement study, not a working-board or fabrication release. No Gerbers are supplied.**

The complete Rev B electrical circuit is retained: 81 electrical references (74 SMT parts and seven wire-pad interfaces), 58 active nets and 37 isolated no-connect nets. Exact values, MPNs, footprint identities and native pad-to-net assignments were checked against the saved Rev B board. As confirmed by the user, components occupy both faces and the display is separate. Placement counts are {'Top': 49, 'Bottom': 32}. Four mechanical mounting holes were omitted; clip mounting is a provisional enclosure assumption, not a qualified mounting design. No IC, protection shunt, capacitor, connector or electrical function was removed.

Open `simcircle_36mm.kicad_pro` with its matching PCB/schematic and local libraries. The outline is a native circle of exactly **36.000 mm diameter**, centered at [100.0, 100.0] mm in KiCad. Manifest placement coordinates use the upper-left of its bounding square, [82.0, 82.0] mm, with X right and Y down; angles are native KiCad counterclockwise degrees. The circle centerline defines the finished outline. `candidate_preservation_audit.json` records source hashes, geometry preservation and the USB body-envelope check. `placement_checks.json` is a fresh placement check: 0 rule findings, 205 unconnected items, 0 schematic-parity findings. These counts are not a fabrication pass.

The 20 plated wire terminals remain: J1 battery (2), J3 LCD (7), J4 cell thermistor (2), J5 remote power (2), J6 primary game button (2), J7 secondary game button (2), and J8 UART service (3). See `design.json` for exact pad nets and `offboard_parts.csv` for external items. Raw CELL_N must not be tied to system GND outside the protection path. J3 VCC is SYS_SW, not regulated 3.3 V.

The LCD is separate as requested. The battery, three remote buttons and cell-mounted NTC are also external. The existing LCD module is 38 x 45.5 mm; its dimensions are outside the confirmed 36 mm controller-PCB envelope. The USB fit check covers the native connector body envelope. In this placement J2's native origin is local Y=30.690 mm and its marked PCB-edge line is +3.675 mm, at Y=34.365 mm. The circle ends at Y=36.000 mm, leaving 1.635 mm of PCB ahead of the nominal connector mounting edge (1.06 mm at the body corners). **USB cable/housing mating clearance is unverified.** A physical fit check may require a local flat or notch within the 36 mm envelope; this placement sample keeps the full circular outline. Housing tolerances, enclosure openings, bottom-component clearance, wire bends/strain relief and clip contact/stress still require mechanical review. Do not infer whole-product dimensions from this PCB diameter.

Six local package-body models in `3d_models/` fill missing preview geometry. They are explicitly approximate, not manufacturer-qualified mechanical CAD. Nominal XY and maximum Z are recorded separately from maximum package tolerances in the model manifest; do not use the rendered nominal body alone for enclosure clearance. Model references are portable `${KIPRJMOD}/3d_models/...` paths. Their addition changes only 3D metadata, which the physical copper/pad/outline preservation hash excludes.

All clock, MCU/IMU ground, USB return-plane, power-loop, thermal and battery-protection requirements remain. Two-sided placement must not interrupt the reserved reference ground beneath sensitive circuits. Retain filled, copper-capped and planarized thermal vias for U1/U3/U4, reviewed paste apertures and hidden-joint inspection. Compact placement is not proof of electrical performance or routing feasibility.

`README_FIRMWARE.md` and the firmware/memory/startup reports in `reference/` describe the unchanged SIMCIRCLE_REV_B electrical profile and its build/runtime limits. Their successful firmware results are not measurements on this circular board. Research notes were inherited as circuit reference material; no Rev B board DRC or fabrication-pass report was copied into this project.

Before manufacturing: finish all routing, review actual power/clock/USB/ground geometry, require fresh native DRC and schematic parity with no unresolved connections, and generate/audit new Gerber, drill, IPC and two-sided assembly files from the same final board. Prototype clock, PSRAM, supply/load, USB, charger/protection, IMU and enclosure tests remain necessary.

Reproduce this staging step from the repository root with system Python and KiCad 10:

```powershell
python tools/stage_simcircle_36mm.py --candidate <explicit-placement-candidate.kicad_pcb> --output <new-empty-project-directory>
```

The helper does not overwrite an existing project and never modifies the input candidate or Rev B production files.
