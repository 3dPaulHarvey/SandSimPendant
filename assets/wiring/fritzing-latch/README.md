# One-button latch: Fritzing breadboard layout

The consolidated current reference is [FINAL_WIRING.md](../../../FINAL_WIRING.md).

## Current Schottky revision, 2026-12-04

The saved FZZ/PNG/SVG and original tables below depict the earlier no-diode
circuit. The owner has since fitted this update and confirmed all buttons work:

- Keep R5 (22 kΩ) at d24-d29. Move the **b8 end of the b8-e29 jumper to ESP 3V3**;
  leave e29 connected. This removes the old direct gate-to-R5 supply connection.
- Add D1 **unbanded/anode to c24** (Q3 base row).
- Add D1 **banded/cathode to b8** (Q1 gate/button row).
- Keep Q3 emitter grounded and collector on GPIO5; other resistor values and
  latch wiring are unchanged. Use electrical node names if physical holes differ.

D1 is believed to be BAT85; measured 214 mV forward / OL reverse supports
Schottky behavior but does not identify the part or measure reverse leakage.
The owner corrected a loose contact, then reported all buttons working with
the current 2 ms main firmware. Exact off-current remains unmeasured; the owner
elected to stop measurement testing. See `../../../HARDWARE.md` for current
LCD/IMU supply routing and the full hardware record.

## Original layout and test history

Open **momentary-latch.fzz** in Fritzing. **latch-breadboard.png** is the preview;
**latch-breadboard.svg** is scalable. This is the full five-resistor circuit,
without the temporary GPIO5 diagnostic pull-up. On 2026-12-04 the owner confirmed
USB-disconnected battery startup, power hold after release, and green LED
feedback from the same momentary button. Button/timer cutoff and charging
through the latch remain untested. Wire with USB and battery disconnected.

## Component holes

For each numbered strip, a-e connect together; f-j form a separate group across
the center gap. Transistor legs occupy different numbered strips. Resistors
have no polarity; all five are 1/8 W.

| Part | First lead | Second lead | Third lead |
| --- | --- | --- | --- |
| Q1 LP0701N3-G | b3 = pin 1 source | b4 = pin 2 gate | b5 = pin 3 drain |
| Q2 2N2222 | b13 = pin 1 emitter | b14 = pin 2 base | b15 = pin 3 collector |
| Q3 2N2222 | b23 = pin 1 emitter | b24 = pin 2 base | b25 = pin 3 collector |
| R1 1 kΩ | d3 | d8 | — |
| R2 4.7 kΩ | d14 | d19 | — |
| R3 100 kΩ | g14 | g19 | — |
| R4 470 Ω | c8 | c12 | — |
| R5 22 kΩ | d24 | d29 | — |

Q1 flat face toward you, leads down: S-G-D left to right. Q2/Q3 use the owner's
confirmed pin 1=E, 2=B, 3=C; remap any replacement with another lead order.

## Jumper connections

Rail holes in the drawing are anchors: use any available hole on that continuous
rail. Actual rail spacing varies. Bridge splits in any rail segments you use;
a painted stripe alone does not establish continuity.

| From | To |
| --- | --- |
| Battery + | Top red positive rail |
| Battery − | Top blue ground rail |
| Top positive rail | a3 |
| e8 | e4 |
| e12 | e15 |
| Top ground rail | a13 |
| ESP GPIO6 | a19 |
| e14 | f14 |
| j19 | Bottom blue ground rail |
| Top ground rail | a23 |
| b8 | e29 |
| c25 | ESP GPIO5 |
| One switched terminal of S1 | a8 |
| Other switched terminal of S1 | Top ground rail |
| Top ground rail | Bottom ground rail |
| c5 | ESP rear B+ pad |
| Bottom ground rail | ESP rear B− pad |

Rear B− and the board GND header are represented as common ground. The rear-pad
inset is the back of the same ESP, not a second module. Match your board's printed
labels: GPIO5 is not the 5V supply pin.

S1 is one normally-open SPST momentary switch, shown with its two switched
terminals. The owner confirmed that the actual switch has two legs.

Strip **8 (a8-e8)** is the gate/button junction. R5 reaches it through **e29-b8**;
R4 reaches it at **c8**. Q3 collector strip **25** is separate from grounded
emitter strip **23**. Only wire endpoints connect to holes; crossings do not join.

## Staged rebuild procedure

Latch_Bringup version 2 was re-uploaded to COM32 on 2026-12-04 while the owner
reported the breadboard empty. Flash verification and live startup checks passed;
GPIO6 read HIGH and the unconnected GPIO5 read HIGH (two flashes).

Build Q1, Q2, R1-R4, and S1 first. Leave Q3 and R5 out, and omit these three
Q3-branch jumpers from the full table: ground-to-a23, b8-to-e29, and
c25-to-GPIO5. Keep all other listed connections, including the ground-rail bridge.
Wire with power disconnected. With the current version-3 indicator, use battery
only, hold S1 through boot until the LED lights, release, and confirm power stays
on for at least 30 seconds. GPIO5 HIGH gives green; LOW turns the LED off.
This firmware holds GPIO6 HIGH indefinitely; disconnect the battery to stop it.
See [the diagnostic instructions](../../../Latch_Bringup/README.md).

The owner has now completed the battery-only test with the full circuit and
reports successful startup/hold and same-button **green** LED feedback. Current
Latch_Bringup version 3 uses 5 ms debounce and intentionally keeps GPIO6 HIGH;
the LED turning off on release is not a power-cutoff test. Earlier Q3 isolation
and temporary gate-ground jumpers are historical diagnostic steps, documented
in [the checkpoints](../../../Latch_Bringup/diagnosis.md).

## Validation and source

The FZZ bundles original custom graphics and an editable breadboard view. There
is no PCB footprint, simulation, or assembled schematic view. The ESP drawing
follows the reference pin labels but is not a fabrication footprint.

`build_layout.py` recreates the layout and SVGs. `build_fritzing.py` creates FZZ.
Native checks passed: 12 parts, 59 wire segments, nine isolated circuit nets,
reciprocal references, aligned placement, and 45 occupied holes without duplicate
occupancy. An independent check also matched the saved circuit netlist.
See `native-validation.json` and `independent-net-audit.json`.

**Fritzing is not installed here, so app opening remains unverified.** ZIP/XML,
connector references, and the electrical graph were checked; this does not
replace physical electrical measurements. The battery startup/hold/button
feedback result above is user-confirmed; cutoff, timer, and charging behavior
still require separate tests.

Sources: [Microchip LP0701 datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/LP0701-P-Channel-Enhancement-Mode-Lateral-MOSFET-Data-Sheet-20005447A.pdf),
[Nologo reference pinout](https://www.nologo.tech/product/esp32/esp32s3/esp32s3supermini/esp32S3SuperMini.html),
[Fritzing sketch format](https://github.com/fritzing/fritzing-app/wiki/2.2-Sketch-file-format),
[Fritzing part format](https://github.com/fritzing/fritzing-app/wiki/2.1-Part-file-format).
