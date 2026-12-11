# SimCircle Rev A - two-layer prototype PCB

This is an editable, fully routed **65 x 50 mm** interconnect/latch PCB for the
existing SimCircle hardware. The ESP32-S3 Super Mini, LCD, GY-521, battery and
three buttons connect by wires to the labeled headers. They are **not mounted
directly on this PCB**. The rectangle is a prototype size assumption; enclosure
dimensions and module mounting geometry were not supplied.

The accepted circuit is reproduced from [FINAL_WIRING.md](../../../FINAL_WIRING.md)
and [BoardConfig.h](../../../shared/BoardConfig.h), including **LCD reset on GPIO8**.
The older wiring diagrams and their JSON still show GPIO4; do not use that mapping.

## Files

- `simcircle_rev_a.kicad_pro`: KiCad 10 project with explicit design rules.
- `simcircle_rev_a.kicad_pcb`: editable board, embedded footprints, two copper layers.
- `simcircle_rev_a-gerbers.zip`: bare-board fabrication files, including drills.
- `simcircle_rev_a-project.zip`: board/project, fabrication files, previews, BOM,
  connector mapping, and verification records.
- `preview_top.png`, `preview_bottom.png`: actual KiCad board renders.
- `routing.svg`: copper and top silkscreen overview; not a fabrication layer.
- `bom.csv`: component/footprint list. Modules, wires and external buttons are additional.
- `connection_audit.json`, `fabrication_audit.json`, `drc.json`: verification records.
- `board_manifest.json`: generated placement/pad manifest; the independent verifier
  reads the actual board and does not use this manifest as its circuit authority.
- `reference/`: snapshots of the accepted wiring and firmware pin configuration,
  so the independent connection audit can also run from an extracted project ZIP.

No editable schematic or schematic ERC is included. The connection audit checks
the exact PCB net membership independently against the accepted circuit and
firmware mapping. DRC checks actual board copper geometry/connectivity.

## Bare-board fabrication specification

| Property | Specification |
| --- | --- |
| Outline | 65.00 x 50.00 mm rectangle |
| Copper | 2 layers, 35 um / 1 oz nominal each |
| Board | FR4, 1.6 mm finished thickness |
| Finish | Lead-free HASL |
| Mask / legend | Both sides; green mask, white legend suggested |
| Signal tracks | 0.30 mm |
| Battery/ground tracks | 0.80 mm |
| Minimum copper clearance | 0.25 mm |
| Minimum copper to edge | 0.50 mm |
| Vias | 0.80 mm copper, 0.40 mm finished hole, plated through |
| Mounting | Four 2.20 mm non-plated holes for M2 hardware |
| Mounting centers | (2.54,2.54), (62.46,2.54), (2.54,47.46), (62.46,47.46) mm from upper left |
| Origin | Gerbers and drills share absolute origin; board corners (100,100) to (165,150) mm in KiCad |
| Assembly | Through-hole hand assembly; no stencil required |

Send the complete Gerber archive including **both plated and non-plated drill
files**. The bottom layer is already exported in fabrication coordinates; do not
mirror it manually. These are PCB etching/plating/drilling files, not a metal
stamping die or a solder-paste stencil. Use the quoted thickness/copper weight
when ordering; artwork alone does not establish material specifications.
`FABRICATION.txt` in the Gerber ZIP records these order settings. The optional
KiCad job sidecar remains in the project folder; it is excluded from the Gerber
ZIP because its generic finish field is unset and its bounding-box size includes
the 0.05 mm outline stroke. The fabrication outline is the 65 x 50 mm centerline.

## Wiring and orientation

View the populated/component side with `SIMCIRCLE A` at the top. The rectangular
pad marks **pin 1**, not necessarily ground. All header pitches are 2.54 mm and
drills 1.00 mm. Fit pin headers or solder insulated wires directly. These header
pin assignments are harness definitions, not an ESP or IMU plug-in footprint.
Match the destination's printed signal names. Keep SPI wiring short; signal
integrity of a particular wire length has not been measured.

| Connector | Pin(s) | Destination |
| --- | --- | --- |
| J1 battery | 1, 2 | Protected 1S LiPo pack positive, negative |
| J2 ESP | 1, 2, 3, 4 | Rear B+, rear B-, header GND, header 3V3 |
| J2 ESP | 5, 6, 7, 8 | GPIO5, GPIO6, GPIO1, GPIO2 |
| J2 ESP | 9, 10, 11 | GPIO8 (LCD RST), GPIO9, GPIO7 |
| J2 ESP | 12, 13, 14, 15 | GPIO12, GPIO13, GPIO10, GPIO11 |
| J3 LCD | 1, 2, 3, 4, 5, 6, 7 | RST, CS, DC, SDA/MOSI, SCL/SCK, GND, VCC |
| J4 IMU | 1, 2, 3, 4 | VCC, GND, SCL, SDA |
| J5 power | 1, 2 | Gate node, GND; normally-open momentary button |
| J6 game 1 | 1, 2 | GPIO10, GND; normally-open momentary button |
| J7 game 2 | 1, 2 | GPIO11, GND; normally-open momentary button |

J2/J3/J4 pin numbers increase from top to bottom. J1/J5/J6/J7 numbers increase
left to right. The `1 G` marking below the button headers means pin 1 = signal,
pin 2 = ground. LCD VCC and IMU VCC use switched battery positive, as does ESP
rear B+. ESP 3V3 feeds only R5 on this board. ESP 5V and GPIO4 have no connection.
Do not connect an ESP power pin by matching a physical header position to J2.

## Components

| Reference | Fit | Orientation / footprint |
| --- | --- | --- |
| Q1 | LP0701N3-G | TO-92, leads formed to 2.54 mm pitch; 1 source, 2 gate, 3 drain |
| Q2, Q3 | Owner's confirmed E-B-C 2N2222 parts | TO-92, leads formed to 2.54 mm pitch; 1 emitter, 2 base, 3 collector |
| D1 | BAT85, DO-34 / SOD68 | 7.62 mm lead pitch; band/cathode at square pad 1 and printed K, left side |
| R1 | 1 kohm, 1/8 W | DIN0204 3.6 x 1.6 mm body; 7.62 mm lead pitch |
| R2 | 4.7 kohm, 1/8 W | Same resistor footprint |
| R3 | 100 kohm, 1/8 W | Same resistor footprint |
| R4 | 470 ohm, 1/8 W | Same resistor footprint |
| R5 | 22 kohm, 1/8 W | Same resistor footprint |
| J1, J5-J7 | 1x2 header or wires | 2.54 mm pitch |
| J2 | 1x15 header or wires | 2.54 mm pitch |
| J3 | 1x7 header or wires | 2.54 mm pitch |
| J4 | 1x4 header or wires | 2.54 mm pitch |

Match each transistor's flat side to its outline **and verify the actual part's
pinout**. The recorded Q2/Q3 manufacturer is unknown; other parts sold as 2N2222
can have a different lead order/package. The installed diode was only believed
to be BAT85; this PCB deliberately specifies a known BAT85 DO-34 footprint.
Do not substitute a different transistor or diode package on its name alone.
The 3D resistor colors are generic footprint models, not a value/color-code guide.

Q1's pinout follows the [Microchip LP0701 datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/LP0701-P-Channel-Enhancement-Mode-Lateral-MOSFET-Data-Sheet-20005447A.pdf).
D1's package/polarity follows the [Nexperia BAT85 datasheet](https://assets.nexperia.com/documents/data-sheet/BAT85.pdf).
KiCad standard footprint geometry is embedded in the board. Its 3D models use
the installed KiCad 10 model library and are visualization aids.

## Verification and remaining prototype work

The final `drc.json` must show zero violations and zero unconnected items with
all severities enabled and no exclusions. `connection_audit.json` checks all 19
nets, 55 electrical pads, component values, GPIO mapping and board dimensions.
`fabrication_audit.json` compares exported files to the actual saved PCB. Hashes
in `SHA256SUMS.txt` identify the delivered artifacts.

This is **fabrication artwork for an unbuilt prototype**, not a production
release or a zero-error guarantee. No physical PCB has been fabricated or tested.
The source circuit explicitly leaves charging/termination through Q1, low-battery
and transient voltage margin, and exact off-state current unverified. This board
preserves those circuit decisions; a clean DRC does not resolve them. There is no
new charger, protection IC, regulator, startup capacitor or guaranteed minimum
power-button press duration. Use the pack's protected output; this PCB adds no
cell protection. Validate charging before relying on USB plus a connected cell.

Before initial power, check assembly polarity and continuity, match each wire to
its module label, and confirm no BAT_RAW/BAT_SW/GND shorts. Bring up the assembled
prototype with current-limited power, then verify boot/hold, button shutdown,
LCD, IMU and the operating supply range. Enclosure fit and header/body heights
also require a physical fit check. These checks are still outstanding.

## Rebuild

From the repository root on this machine:

```powershell
& 'C:\Program Files\KiCad\10.0\bin\python.exe' tools/build_simcircle_pcb.py
./tools/export_simcircle_pcb.ps1
```

The export script stops on failed DRC or audit. It produces Gerber X2, Excellon,
IPC-D-356, SVG and actual board renders before building the two archives.
