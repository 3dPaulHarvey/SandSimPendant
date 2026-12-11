# Rear-component LCD mating-board review

Review dated 2026-12-09. Baseline: `hardware/pcb/simcircle_36mm_remote/design.json`, its native board, and current shared firmware. This is an integration constraint report, not a routing or manufacturing release. CAD remained read-only; parent subsequently authorized the opt-in firmware implementation described below.

## Electrical contract

Keep the 80-reference remote revision's electrical contract: 69 SMT components, one USB4085 THT connector, seven wire interfaces and three flat service pads, 56 active nets and 38 singleton NC nets. New display mating/support footprints may legitimately change mechanical geometry but must retain the display pin-to-net contract and pass new parity/clearance checks. No RGB or charge LED is fitted; D1 is the latch Schottky, not an LED.

- J5 POWER: pin 1 GATE, pin 2 GND; Q3 makes GPIO5 HIGH while pressed. GPIO6 HIGH holds the latch. Do not move the wire pair directly to GPIO5 or BOOT.
- J6 GAME1: pin 1 GAME1/GPIO10, pin 2 GND. J7 GAME2: pin 1 GAME2/GPIO11, pin 2 GND. Both active LOW with firmware pullups.
- TP1 EN, TP2 BOOT and TP3 GND remain flat accessible service pads, not button inputs. BOOT must remain at its normal pullup state except deliberate programming.
- J3 display: 1 RESET/GPIO8; 2 CS/GPIO1; 3 DC/GPIO2; 4 MOSI/GPIO9; 5 SCK/GPIO7; 6 GND; 7 switched system supply SYS_SW. This is the **electrical net order**, not a claimed mating-side order for an unidentified LCD header. Opposing PCB headers must be checked pin-by-pin in the assembled front-view frame; a visually identical row order on two mating faces can reverse connections.
- Keep FH4R2 with its internal 4 MB flash/2 MB QSPI PSRAM, ICM-42670-P on regulated 3V3, charger EN1/EN2 pulled LOW for 100 mA input, and RGB GPIO48 NC. Rear placement does not change these firmware settings.

## IMU axes and exact mapping

Baseline U2 is F.Cu native 0 degrees. TDK's DS-000451 Figures 4/15 place chip +X along the package text's right direction, +Y toward its upper edge and +Z out of the package top. For the current native footprint, F0 means +X = board right, +Y = board up, +Z = front. Verified using actual native pad vectors 1->11 and 6->13; see `native_imu_orientation.json` and its source script. KiCad front-view board coordinates have +Y downward.

A rear mounting cannot preserve all three physical axes: +Z necessarily reverses, so a proper rigid 3D rotation also reverses one in-plane axis or swaps the two. Merely negating one raw axis creates a reflected coordinate system and breaks cross-product/gyro assumptions.

The table converts the old F0 chip reading `(x,y,z)` into each new rear reading and preserves the baseline firmware's screen output `(y,-x)`. It assumes the LCD's pixel axes are kept physically aligned with the baseline; the final LCD rotation must be verified separately.

| U2 native side/angle | New raw physical reading | swap | flipX | flipY |
|---|---|---|---|---|
| B.Cu 0 deg | `(x,-y,-z)` | true | false | true |
| B.Cu 90 deg | `(y,x,-z)` | false | true | true |
| B.Cu 180 deg | `(-x,y,-z)` | true | true | false |
| B.Cu 270 deg / -90 deg | `(-y,-x,-z)` | false | false | false |

`MotionCalibration.h:77` implements screen projection after calibration. `MotionPipeline.h` and `ICM42670Motion.h` retain raw chip axes; keep this behavior. `ShakeInput` rotates prior acceleration with the physical gyro, so it already handles a rigidly flipped sensor correctly. Only its final X/Y impulse projection needs the same mounting settings as tilt. Its normal-direction agitation uses absolute Z magnitude and does not require a sign change.

Current `Gravity_Sand` already samples raw Z polarity at calibration start and calls `finishFlat(faceDown)`. Current `MPU_Visualizer` instead calls `finish()` and asks for chip-up: with U2 on the rear and the LCD face up, its default calibration rejects the expected -1g Z. A new profile should use explicit face-down selection (or capture the starting Z sign and freeze it for the attempt) and update displayed/logged orientation instructions. Raw bias values must remain in chip coordinates. Saved `gravity-sand` mounting preferences override compile defaults, so a new profile needs a separate mounting namespace or a deliberate migration; changing defaults alone is insufficient on an already-programmed device.

## Preserve critical clusters when moving to B.Cu

- Mirror each entire cluster, including relative component positions and pad orientation, rather than flipping every footprint at its existing XY. Components already on B.Cu must not accidentally be flipped to F.Cu. The old MCU/crystal rigid transform must become a mirrored transform if that island changes faces.
- U1/Y1/L3/C11/C12: preserve the clock-side geometry, the >=2 mm crystal-body to MCU-pin-side separation, short no-via clock routes and continuous opposite-layer GND. U1's 7x7 mm quiet GND reserve and crystal/lead corridor now belong on F.Cu. Preserve local power decoupling, RF supply filtering despite radio omission, and pin29 VDD_SPI 100nF+1uF. Internal flash/PSRAM pins stay NC.
- U2: retain C13 **10nF** at VDDIO pin5; C14 **100nF** and C15 **2.2uF** at VDD pin8; R11/R12 **4.7k** pullups to 3V3. All should share U2's side. The custom central no-copper rule area must be on B.Cu when U2 is rear; native `Flip` moves its layer set correctly. The 4.2x4.2 mm opposite GND reserve becomes F.Cu. Keep it clear of active PTH lands, header/support holes and nearby heat/mechanical stress.
- U4/L1/C19-C24: preserve the compact same-face switch loops and input/output capacitor banks. Do not remove any of the three 22uF output capacitors or two 10uF inputs. VINA uses its own 100nF capacitor and is not externally tied to SYS_SW. Keep switching copper away from clock, IMU and USB corridors.
- U3: local IN/OUT/BAT decoupling and quiet programming resistor returns; battery path ahead of Q1 so charging works while off; remote cell-mounted NTC on J4. No onboard NTC substitution.
- U6/Q4/Q5/R25/R26: preserve both 33mohm2512 shunts and common-drain topology, wide fault-current path and correct Kelvin sense endpoints. CELL_N must never acquire an alternate GND path through the display, USB shell, button grounds or mounting hardware.
- Thermal filled/capped pads remain U1 pad57 nine 0.3 mm holes, U3 pad17 four 0.2 mm holes, U4 pad15 fifteen 0.2 mm holes. Rear assembly does not remove VIPPO or thermal validation requirements.

## USB and display gap

The stock USB4085 footprint placed B.Cu at native angle0 points its mouth toward negative board Y: 12 o'clock in the **front** view. Native origin is A1, not body center; centerline is origin.x+2.975 mm. Flip/rotate the actual footprint so A/B contact numbering follows the connector; do not manually mirror pin names. Preserve two CC pulldowns, DP/DM duplicate contacts, ESD and the appropriate shield/GND connections.

For the measured-circle starting assumption R=18.5 mm and 0.35 mm minimum copper-edge clearance, the stock forward shield pads limit nominal axial mouth overhang to about **2.513 mm**. Their centers are +/-4.325 mm from the connector axis, 4.36 mm forward of A1, with oval copper 0.9x1.7 mm; nominal mouth is 8.61 mm forward of A1. At 3.5 mm nominal mouth overhang those lands extend approximately **0.608 mm outside** a strict circular boundary. Thus 3.5 mm requires a locally extended PCB outline, a different connector, or acceptance of a smaller overhang. No conductor/drill edge-rule waiver is justified by permitting connector-body overhang. Actual tab geometry, selected connector tolerances and the insertion path must decide the final layout.

Manufacturer specifies USB4085 profile3.46 mm and shell stakes2.10 mm. On a nominal1.6 mm board, the latter project about0.50 mm beyond the opposite surface **before solder**, subject to seating/tolerance. Rear components alone therefore do not imply a zero display gap. Include these leads/fillets, any display header/solder, insulation, component/PCB tolerances and LCD back-panel conductive features. Through holes occupy both sides; support holes may also break otherwise quiet F.Cu return paths. Connector plugging forces must be carried by PCB supports/enclosure without stressing the LCD or nearby IMU.

## Opt-in firmware implementation

Implemented after parent authorization and designer confirmation of U2 B.Cu0deg in the new mating-board candidate. All profile/native regressions and both sketch compilations passed; see `firmware_validation.json` for source hashes and exact build sizes. `Gravity_Sand` has only **1672 bytes of actual static DRAM linker-region margin**: dram0_0_seg uses/reserves340088 of341760 bytes, including54784 bytes for IRAM overlap. The Arduino summary285304/327680 and its42376-byte difference are summary arithmetic, not the linker margin or measured runtime heap. The compiler emitted its low-memory warning. This is not a hardware RAM/PSRAM qualification; enabling PSRAM does not automatically move static/global arrays there.

1. Build with both `SIMCIRCLE_REV_B=1` and `SIMCIRCLE_LCD_MATE=1`; compile-time guard rejects LCD_MATE without RevB so startup latch, ICM, charger and no-RGB code paths remain enabled.
2. BoardConfig selects LCD-mate name, mapping true/false/true and mounting namespace `gravity-mate`; existing defaults/namespaces remain unchanged. Both sketches use the profile namespace.
3. Raw calibration is isolated as `motion-mate`; RevB retains `motion-icm`.
4. LCD-mate visualizer calibration explicitly expects rear chip-down/display-up and uses `finishFlat(true)` with corresponding messages. Legacy profiles still use the equivalent `finishFlat(false)`. Main game's existing face detection remains valid. Raw vectors are unchanged.
5. `build-lcd-mate-firmware.ps1` compiles either sketch with established4MB flash/QSPI PSRAM options and isolated output directories. It does not upload.
6. New tests cover all three profiles, four-direction tilt equivalence, physical raw axes, face-down calibration, NVS isolation and the invalid-profile guard. Existing driver/calibration/shake/power/no-RGB checks passed. Hardware qualification still requires display-up +/-1g checks, four-direction tilt, gyro/shake, heap/PSRAM measurement, and power/USB/reset/programming smoke tests.

## Sources and evidence

- [TDK ICM-42670-P datasheet](https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000451-icm-42670-p.pdf), Figures4/15 and package drawing. Official current search indexing confirms the same axis diagram; local manufacturer v1.0 mirror was visually inspected for pin1/axes.
- [GCT USB4085 manufacturer page](https://gct.co/connector/usb4085), verified2026-12-09; manufacturer drawing RevB2023-02-28 retained at `tmp/revc36_remote_usb/USB4085_manufacturer_drawing.pdf`.
- Native KiCad library transform evidence and standalone math/shake regression source reside beside this report. No source board/project is opened by the transform script; it constructs an in-memory private two-layer board using library footprints.
