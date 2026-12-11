# SimCircle Rev B

Rev B is a **65 x 50 mm, two-layer engineering prototype** with a soldered bare ESP32-S3FH4R2, onboard ICM-42670-P, surface-mount latch/power circuitry, USB-C and plated wire pads for remote buttons and the existing display. It replaces the wired Super Mini and GY-521 modules. No Rev B hardware has been built or measured.

**Release status: final routed engineering-prototype board and checked fabrication files.** Native KiCad DRC reports zero violations, zero unconnected items and zero schematic-parity issues, with no ignored checks. Schematic ERC, exact net/pin connectivity and fabrication-export audits pass. The design has 85 references: 74 SMT components and 11 PCB-only wire-pad/mounting features, with 58 active nets and 37 isolated schematic no-connect nets. This is a fabrication-file release, not an assembled-hardware or production qualification. `drc.json`, the export audits and `package_verification.json` identify the released saved-PCB hash; intermediate placement/routing reports are not release evidence.

| Requested feature | Rev B implementation | Verification or remaining work |
|---|---|---|
| Two copper layers | F.Cu and B.Cu, 1.6 mm FR4, 1 oz copper per side | Final routed DRC and fabrication-export audit pass |
| Bare onboard ESP32-S3 | ESP32-S3FH4R2 QFN with 4 MB flash and 2 MB QSPI PSRAM in-package | Pin/package reviewed; oscillator, supply startup and memory operation need hardware measurements |
| Surface-mount transistors and resistors | SMD latch, protection MOSFETs, chip resistors and shunts | Selected MPNs are integrated into `design.json`, `bom.csv` and grouped `assembly_bom.csv` |
| Remote game buttons instead of jumpers | J6/J7 two-hole wire pads for normally-open momentary buttons | No game-selection jumpers or fitted game switches |
| Integrated IMU | ICM-42670-P on regulated 3.3 V; SDA GPIO12, SCL GPIO13 | Separate driver and native tests pass; axes and calibration need the assembled display |
| PCB/Gerber/stencil deliverable | Editable KiCad project/schematic/PCB, local libraries and manufacturing archives | Copper, drill, paste, electrical-test and assembly exports are checked against the same saved PCB revision |
| Radio and RGB | No antenna/RF matching or RGB LED fitted; GPIO48 NC | Wi-Fi/Bluetooth must remain disabled; Rev B LED writes are disabled in firmware |

Open `simcircle_rev_b.kicad_pro` in KiCad 10 with this directory intact. The matching schematic, PCB, `SimCircleRevB.kicad_sym`, `SimCircle_RevB.pretty`, `sym-lib-table` and `fp-lib-table` are part of the editable design. `routing_work.*` is intermediate routing work, not the fabrication source. `design.json` describes the intended component/pin connections. `verify_connectivity.py` audits those assignments; it is not a substitute for native copper connectivity checks. `verify_fabrication.py` compares exported drills, copper features and IPC-D-356 data against the saved PCB after export.

The power chain is USB-C 5 V into BQ24074 charging/power-path management, then the soft-latch PMOS into the switched system rail. TPS63021 generates 3.3 V for the ESP32 and IMU. The LCD wire pad is on **SYS_SW, not regulated 3.3 V**. The battery return passes through the BQ29700-controlled protection MOSFETs and two current-sense shunts. Charging remains connected when the application latch is off.

The existing display is identified in the [recorded LCD specifications](reference/lcd_interface_evidence.json) as the owner's seven-pin 1.28-inch GC9A01 module, with a supplied **3-5 V module input rating** and 38 x 45.5 x 3.2 mm PCB dimensions. The 4.4 V system rail is within that recorded rating. The exact display manufacturer/SKU is not recorded, so retain that rated module and check any replacement's specification. Previous owner measurements were 3.79 V on battery and 4.17 V on USB, not a Rev B supply qualification. Below the display's 3 V rating, proper display operation is not established even if battery protection has not yet disconnected. SPI/reset signals remain 3.3 V.

The design basis is a 500 mAh, single-cell LiPo with 4.2 V termination and about 100 mA programmed charge current. The pack's exact manufacturer charge limits and polarity still need verification; a 25C marking describes discharge capability. The current firmware leaves charger EN1/EN2 at their externally pulled-down LOW/LOW state, limiting USB input to 100 mA. **A suitable battery is required for normal startup.** System load can reduce available charge current. USB current negotiation and suspend-current handling are not implemented or qualified; an enumerated serial connection does not authorize more current.

The **Semitec 103AT-2 thermistor is a required external assembly part**. Wire it to J4 and thermally attach its sensing body to the battery pouch using electrical insulation and strain relief. It must follow cell temperature, rather than PCB or regulator temperature. There is no populated fixed-resistor bypass. Its specified resistance is 10 kohm at 25 C with a 3435 K B25/85 characteristic; see the [Semitec AT series specification](https://www.semitec-global.com/products/thermistor_at/). Charge-temperature limits and open/short sensor behavior must be checked on the prototype.

| Interface | Pin order, by PCB pad number | Assembly requirement |
|---|---|---|
| J1 battery | 1 BAT_POS; 2 CELL_N | Observe polarity. CELL_N is raw cell negative, not system ground. |
| J2 USB-C | USB4105-GF-A-120 receptacle | 5 V power and native USB data; preserve its plated mounting slots |
| J3 LCD | 1 RST; 2 CS; 3 DC; 4 SDA/MOSI; 5 SCL/SCK; 6 GND; 7 SYS_SW | Owner's GC9A01 **module** has a recorded 3-5 V VCC rating. Retain that rating for replacements; logic is 3.3 V. This is not a bare-panel connector. |
| J4 battery NTC | 1 BAT_TS; 2 system GND | Remote 103AT-2; no polarity on the thermistor itself |
| J5 remote power button | 1 GATE; 2 GND | Normally-open dry contact; closes the latch gate to ground |
| J6 remote game button 1 | 1 GPIO10; 2 GND | Normally-open dry contact; active low |
| J7 remote game button 2 | 1 GPIO11; 2 GND | Normally-open dry contact; active low |
| J8 UART service | 1 ESP TX; 2 ESP RX; 3 GND | 3.3 V UART only; cross TX/RX to the adapter. No power-output pad. |
| S1/S2 | Reset / ROM boot | Onboard service switches, separate from remote game buttons |
| H1-H4 | 2.2 mm non-plated holes | M2 mounting hardware; verify enclosure, screw-head and standoff clearances |

Do not bridge CELL_N to any GND pad, USB shield, button return or oscilloscope ground. That bypasses the battery protection path. Use the silkscreen pad numbering and schematic, rather than assuming a connector's left/right orientation after the PCB is rotated. Provide wire strain relief in the enclosure.

`assembly_bom.csv` is the grouped purchasing list for populated PCB components, with selected ordering codes, quantities and reference designators. `bom.csv` is the per-reference design list; its `assembly_kind` field distinguishes SMT components from PCB-only wire pads and mounting holes, whose MPNs are blank. The selected codes are recorded in `design.json`; `reference/assembly_procurement.json` retains the component-rating and source review. `offboard_parts.csv` is generated directly from `design.json`'s external items and lists the required remote NTC, battery, LCD, buttons, wiring and mounting hardware. Exact battery, display and enclosure-specific part numbers remain owner-selected as described there. These items are separate from machine-placed PCB components. Do not substitute IC variants, transistor pinouts, the crystal, power inductor or pulse-rated shunts by value alone.

Fabrication and assembly require a professional process suitable for 0.4 mm-pitch QFN pads and the IMU's small LGA lands. The specification is 1.6 mm FR4, two 1 oz copper layers, ENIG, 0.15 mm minimum trace, 0.10 mm minimum clearance, 0.20 mm minimum drill and 0.45 mm via pad. **Thermal vias inside exposed solder pads, including U1, U3 and U4, must be filled, copper-capped and planarized (VIPPO)**; simple tenting or open via holes are not equivalent. Use the supplied 0.10 mm paste-stencil pattern, including windowed exposed-pad apertures, and inspect hidden QFN joints by X-ray. See `FABRICATION_NOTES.txt`. Confirm these capabilities with the chosen fabricator and assembler before ordering.

`simcircle_rev_b-gerbers.zip` contains F/B copper, solder mask and silkscreen, the board profile, plated and non-plated Excellon drills including USB slots, paste layers for the stencil, an IPC-D-356 bare-board electrical-test netlist and fabrication instructions. Retain the IPC file's `NNAME` alias records: they preserve full names for the 37 no-connect nets, and the independent audit resolves each physical record back to its PCB net. The assembly handoff includes an exact-MPN BOM, placement coordinates with side/rotation, reference/polarity drawings and external thermistor/wiring instructions. All exports refer to the same saved PCB revision. Fabricator CAM review, assembled-board tests and enclosure fit remain separate from an automated DRC pass.

The editable project archive includes the A1 schematic PDF/PNG/SVG, `assembly_top.pdf`/`.png`, `assembly_positions.csv`, `assembly_conventions.txt` and a `firmware/` source tree containing both sketches, their local dependencies, native IMU tests and `build-revb-firmware.ps1`. The packaging pipeline requires a passing assembly export audit whose source PCB, project, design and output hashes still match. Position columns use the documented top-left origin and native KiCad footprint angles; the assembler must map those angles to its placement library. Development working snapshots and compiled firmware binaries are excluded; the audited routing inputs and router session are retained under `routing/`. Open the KiCad project at the archive root; compile firmware from its `firmware/` folder after installing the documented Arduino dependencies.

The reproducible copper source is `routing/freerouting_input.kicad_pcb` plus `routing/freerouting_output.ses`. `routing/routing_manifest.json` records their hashes, the protected critical routing and the two redundant STRAP3 vias removed during import. The import helper checks the canonical copper geometry and native connectivity. `normalization_audit.json` then records synchronization of MPN/Block/datasheet fields, BOM/position exclusions and the 37 exact singleton NC names, with identical physical-geometry fingerprints before and after. `finalization_audit.json` links that normalized candidate to the released PCB and proves that only top-level silkscreen labels were intentionally changed. The final export audits bind manufacturing and assembly files to the resulting board hash.

To reproduce the release in the original repository layout, use KiCad 10.0.6 and system Python with PyMuPDF. Run these PowerShell commands from the repository root; adjust executable paths for the local installation. The finalizer writes `hardware/pcb/simcircle_rev_b/simcircle_rev_b.kicad_pcb`, so perform a replay in a working copy when retaining the delivered file hashes.

```powershell
$kicadPython = 'C:\Program Files\KiCad\10.0\bin\python.exe'
$systemPython = 'C:\Program Files\Python313\python.exe'
& $systemPython tools/build_simcircle_rev_b_schematic.py
& $kicadPython tools/import_simcircle_rev_b_routing.py --output tmp/revb_rebuild/imported.kicad_pcb
& $kicadPython tools/normalize_simcircle_rev_b.py --input tmp/revb_rebuild/imported.kicad_pcb --output tmp/revb_rebuild/normalized.kicad_pcb
Copy-Item -LiteralPath tmp/revb_rebuild/normalized.normalization_audit.json -Destination hardware/pcb/simcircle_rev_b/normalization_audit.json
Copy-Item -LiteralPath tmp/revb_rebuild/imported_routing_import_audit.json -Destination hardware/pcb/simcircle_rev_b/routing_import_audit.json
& $kicadPython tools/finalize_simcircle_rev_b.py tmp/revb_rebuild/normalized.kicad_pcb
./tools/export_simcircle_rev_b.ps1 -SystemPython $systemPython -Render
```

The last command requires zero native DRC, unconnected and schematic-parity findings with all rule categories enabled; it then runs independent connectivity, fabrication, IPC-alias, parser and assembly audits before packaging. Reproduction checks physical geometry; native serialization and regenerated routing UUIDs can change byte hashes, so each replay produces its own audit chain. `source_tools/` in the archive retains the repository scripts and their original path assumptions. To replay from an extracted archive, restore project files under `hardware/pcb/simcircle_rev_b/`, place those scripts under `tools/`, and place the contents of `firmware/` at the repository root. Opening/editing the delivered KiCad project itself requires no reconstruction.

The release evidence is `drc.json`, `schematic_erc.json`, `schematic_net_audit.json`, `connection_audit.json`, `fabrication_audit.json`, `ipc_export_audit.json`, `fabrication_parser_validation.json`, `assembly_export_audit.json`, `export_manifest.json` and `package_verification.json`. `package_verification.json` is supplied beside the ZIPs, rather than inside them, to avoid recursive self-hashing. `SHA256SUMS.txt` is inside the editable archive and covers its payload. Re-run export and packaging after any PCB, schematic, BOM or drawing change; copied reports from an older board revision are not release evidence.

Use the `SIMCIRCLE_REV_B=1` firmware profile described in [README_FIRMWARE.md](README_FIRMWARE.md). Both sketch profiles compile, and native IMU/RGB tests pass. No connected prototype was flashed. Remaining measured checks include 3.3 V startup/droop and peak load, crystal startup/frequency/drive, USB behavior on the actual two-layer stackup, PSRAM and internal-RAM margin, latch timing, protection thresholds and fault dissipation, charger termination/timing and NTC temperature response, IMU orientation/calibration, and mechanical fit. Record those results before treating this engineering prototype as a repeatable production design.

USB uses short, top-side full-speed data traces with a bottom ground reference. The small VBUS bridge beneath the ESD device is recorded in the routing audit. A 90-ohm differential-impedance result has not been established for a fabricator-specific stackup; USB signal integrity and compliance require measurements on the prototype.
