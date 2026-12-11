# SimCircle 36 mm remote-button placement sample

**PLACEMENT SAMPLE - UNROUTED. This is an editable placement study, not a working-board or fabrication release. No Gerbers are supplied.**

This revision has exactly **three remote normally-open buttons, no onboard pushbuttons and no LEDs**. The controller occupies both faces of a 36 mm circular, two-copper-layer PCB; the display remains separate and the USB connector body intentionally overhangs the circle. There are 80 references: 69 SMT components, one through-hole USB connector, seven wire interfaces and three flat service contacts; 56 active nets and 38 isolated NC nets. Placement counts are {'Top': 50, 'Bottom': 30}.

Intentional changes are explicit: remove onboard RESET/BOOT switches S1/S2; remove D2, the green charge-status LED, and its series resistor R18; leave U3 charger status output pin9 NC; add TP1 EN, TP2 BOOT and TP3 GND as flat 1 mm SMD service contacts without drill holes, solder paste or fitted connectors; replace USB4105 with the longer-body **GCT USB4085-GF-A through-hole USB-C connector**, keeping the same logical USB pin assignments. ENIG gold finish is intended for the exposed service contacts. **D1 BAT54GW is a required Schottky latch diode, not an LED, and remains fitted.** All other ICs, protection parts, capacitors, values, MPNs and pin nets are checked against Rev B. Four prior mounting holes remain omitted; clip mounting is provisional.

Open `simcircle_36mm_remote.kicad_pro` with its matching PCB/schematic and local libraries. The outline is a native circle of exactly **36.000 mm diameter**, centered at [100.0, 100.0] mm in KiCad. Manifest placement coordinates use the upper-left of its bounding square, [82.0, 82.0] mm, with X right and Y down; angles are native KiCad counterclockwise degrees. The circle centerline defines the finished outline. `candidate_preservation_audit.json` records source hashes, geometry preservation and the USB body-envelope check. `placement_checks.json` is a fresh placement check: 0 rule findings, 201 unconnected items, 0 schematic-parity findings. These counts are not a fabrication pass.

Each remote button uses one red/black wire pair. The switches are dry contacts; colors identify the PCB nets rather than switch polarity.

| Remote button | Red wire: pad 1 | Black wire: pad 2 |
|---|---|---|
| POWER | J5.1 GATE | J5.2 system GND |
| GAME1 | J6.1 GAME1 | J6.2 system GND |
| GAME2 | J7.1 GAME2 | J7.2 system GND |

**Black button wires connect to system GND, never raw battery negative CELL_N.** Red button wires are control signals, not VBAT. The 20 plated wire terminals remain: J1 battery (2), J3 LCD (7), J4 thermistor (2), J5/J6/J7 buttons (6), J8 UART (3). The three additional TP contacts are flat service pads, not extra remote buttons or jumper headers. J3 VCC is SYS_SW, not regulated 3.3 V. See `remote_button_wiring.csv` for the wire-pair map and `design.json` for every pin net.

ROM USB programming remains available without onboard switches: keep remote POWER held; connect TP2 BOOT to TP3 GND, briefly connect TP1 EN to TP3 GND to reset, then release TP2 after entering ROM download. Keep POWER held through flashing because the ROM cannot assert the firmware latch. Use service probes or a fixture, not a fitted jumper/header. Normal POWER button/latch behavior and the SIMCIRCLE_REV_B firmware profile are unchanged. No firmware depends on the removed charge LED.

The LCD, battery, three buttons and cell-mounted NTC are external. The existing LCD module is 38 x 45.5 mm; this is outside the controller-PCB diameter. USB body overhang is authorized, while its copper and drills stay inside the circular outline. J2's origin is local Y=29.750 mm; its marked PCB-edge line is Y=35.850 mm. The circle ends at Y=36.000 mm and the nominal body front is Y=38.360 mm, giving 2.360 mm of intentional axial body overhang. This is a drawing-based placement measurement, not a physical mating test. Native conservative copper/drill polygons give minimum radial edge clearances of 0.483/0.632 mm respectively, using 0.001 mm polygon error. Cable housing, plug seating, enclosure openings, bottom-part clearance, wire bends and clip stress still require physical review. Do not infer the whole-product dimensions from the bare PCB diameter.

Six local package-body models in `3d_models/` fill missing preview geometry. They are explicitly approximate, not manufacturer-qualified mechanical CAD. Nominal XY and maximum Z are recorded separately from maximum package tolerances in the model manifest; do not use the rendered nominal body alone for enclosure clearance. Model references are portable `${KIPRJMOD}/3d_models/...` paths. Their addition changes only 3D metadata, which the physical copper/pad/outline preservation hash excludes.

All clock, MCU/IMU ground, USB return-plane, power-loop, thermal and battery-protection requirements remain. Two-sided placement must not interrupt the reserved reference ground beneath sensitive circuits. Retain filled, copper-capped and planarized thermal vias for U1/U3/U4, reviewed paste apertures and hidden-joint inspection. Compact placement is not proof of electrical performance or routing feasibility.

`README_FIRMWARE.md` and the firmware/memory/startup reports in `reference/` describe the unchanged SIMCIRCLE_REV_B profile and build/runtime limits. The service-pad procedure here supersedes former S1/S2 instructions. Successful firmware builds are not measurements on this circular board. Inherited research notes may describe the original LED/switch implementation; `design.json`, the current schematic and the explicit revision contract define this sample. No prior-board DRC or fabrication-pass report was reused.

Before manufacturing: finish all routing, review actual power/clock/USB/ground geometry, require fresh native DRC and schematic parity with no unresolved connections, and generate/audit new Gerber, drill, IPC and two-sided assembly files from the same final board. Prototype clock, PSRAM, supply/load, USB, charger/protection, IMU and enclosure tests remain necessary.

Reproduce this staging step from the repository root with system Python and KiCad 10:

```powershell
python tools/stage_simcircle_36mm_remote.py --candidate <explicit-placement-candidate.kicad_pcb> --output <new-empty-project-directory>
```

The helper does not overwrite an existing project and never modifies the input candidate or Rev B production files.
