# Hardware catalog

For the consolidated accepted connections and conclusions, use
[FINAL_WIRING.md](FINAL_WIRING.md). This catalog retains the detailed history.

Current selected hardware, updated 2026-12-08. Quantities below are per pendant;
the controller and screen product listings are each four-packs.

| Qty | Part | Selected hardware |
| --- | --- | --- |
| 1 | Controller | Aideepen ESP32-S3 Mini / Super Mini development board, USB-C; current prototype on **COM39**; earlier COM36 battery LCD operation user-confirmed after supply rerouting |
| 1 | Display | Standalone **1.28-inch GC9A01 round IPS TFT**, 240 x 240, seven-pin SPI module; **no touchscreen** |
| 1 | Motion sensor | **ACEIRMC GY-521 development/breakout board sold as MPU6050**; seller specifies 3-5 V module input; replacement module reports nonstandard chip ID 0x75 and uses scoped compatibility mode |
| 2 | Buttons | Standard breadboard tactile pushbuttons, normally open and momentary; fluid explosion and new size/population controls |
| As needed | Connections/power | USB-C data/power cable, jumper wires, breadboard, and headers or soldered connections |

The owner confirmed on 2026-11-28 that a **1S LiPo** connects to the rear battery
pads and uses the board's built-in charger (reported as approximately **100 mA**;
cell capacity and charging-current measurement are not recorded). The replacement
momentary power latch has separate test firmware. On 2026-12-04 the owner
confirmed USB-disconnected battery startup, power hold after release, and green
LED feedback from the same button, followed by successful standalone manual and
timed shutdown tests. Full-system manual and timed shutdown and game buttons are
now also user-confirmed. Moving LCD VCC to switched Q1 drain / ESP B+ removed
the reported battery flicker. The owner subsequently moved IMU VCC to the same
switched rail and reported that everything works, with ESP 3V3 measuring **3.1 V**.
This is the accepted working battery wiring. The owner also fitted the Schottky
Q3 sensing revision below and confirmed all buttons work. Exact off-current is
unmeasured; the owner elected to stop current testing. Low-battery margin and
USB-only/charging behavior remain unverified. The
[LP0701 + two 2N2222 latch wiring diagram](assets/wiring/momentary-power-latch-lp0701-two-2n2222.png)
predates the diode revision; apply the current Q3 connections below.
Enclosure selection remains unrecorded.

## Controller: Aideepen ESP32-S3 Mini / Super Mini

Product identification supplied by the owner: **Aideepen 4-Pcs ESP32-S3 Mini
Development Board, ESP32-S3 Dual-Core WiFi + Bluetooth 5.0 IoT Dev Kit, USB-C,
240MHz MCU, 2.4GHz Wireless Module, Low Power Embedded Board (No Soldered Header)**.

| Specification | Value / evidence |
| --- | --- |
| Processor | Dual-core 32-bit Xtensa LX7, up to 240 MHz |
| Wireless | 2.4 GHz 802.11 b/g/n Wi-Fi and Bluetooth 5 LE |
| Internal SRAM | 512 KB |
| Flash | 4 MB embedded XMC flash, identified on this board by esptool |
| PSRAM | 2 MB embedded PSRAM, identified by esptool; runtime memory operation not yet tested |
| Chip revision | ESP32-S3 revision 0.2, observed during diagnostics |
| USB | USB-C; native USB Serial/JTAG, VID 303A / PID 1001; current prototype on COM39, earlier checks on COM36 and COM32 |
| Onboard controls | BOOT and RESET buttons |
| Onboard RGB LED | Addressable RGB LED on GPIO48; red/green/blue operation verified |
| Arduino board setting | ESP32S3 Dev Module; see the diagnostic README for tested settings |

Processor, SRAM, and radio specifications are verified against
[Espressif's ESP32-S3 overview](https://www.espressif.com/en/products/socs/esp32-s3/).
The detected flash/PSRAM combination matches the ESP32-S3FH4R2 entry in
[Espressif's datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf).
Board-specific observations are recorded in
[`ESP32S3_Diagnostics/README.md`](ESP32S3_Diagnostics/README.md); the saved
`build/ESP32S3_Diagnostics/upload.log` and heartbeat logs contain the local evidence.

The supplied board diagram depicts B+/B- battery pads and a charging-current
jumper. The owner reports using these battery pads and onboard charging; the
charger current and jumper configuration have not been electrically verified.

The original [LP0701 + two 2N2222 latch diagram](assets/wiring/momentary-power-latch-lp0701-two-2n2222.png)
uses the owner's **LP0701N3-G P-MOSFET** (TO-92; DigiKey LP0701N3-G-ND)
and **two ordinary 2N2222 NPN transistors**. The exact 2N2222 manufacturer remains
unrecorded; the owner confirmed the lead order used in the Fritzing layout below. This is a bench
prototype with user-confirmed standalone battery startup, hold, button feedback,
manual cutoff, and timed cutoff. Full-project operation is also user-confirmed;
low-battery load margin and charging remain unverified. Off-current measurement
was stopped at the owner's request; no quantitative leakage result is established.

On 2026-12-04 the owner confirmed receiving the LP0701 from DigiKey; it remains
Q1. An IRF4905 was previously evaluated as a temporary substitute: its
threshold is specified at VGS=-2 to -4 V at only 250 microamps, and its low
on-resistance is specified at -10 V. This latch provides only approximately
-2.0 to -2.8 V while held on over a 3.0-4.2 V cell. The IRF4905 is therefore
not a qualified substitute for testing the complete 1S latch. No resistor values
were changed; reducing R4 would reduce the button-sense margin and still cannot
provide more gate-drive magnitude than the cell voltage in this topology.

Q1 source connects to LiPo positive and its drain to rear B+. R1 (**1k**) joins
Q1 source to gate. The SPST normally-open button grounds Q1 gate directly.
Q2 collector connects to Q1 gate through R4 (**470 ohms**); Q2 emitter goes
directly to common GND. GPIO6 drives Q2 base through R2 (**4.7k**), and R3
(**100k**) joins Q2 base to emitter/GND on the transistor side of R2. R3 may be
soldered directly across Q2's base and emitter legs; never short these legs.

Q3 remains a 2N2222, with emitter to GND and collector to GPIO5. In the accepted
Schottky revision, **ESP 3V3 connects through R5 (22k) to Q3 base**. The former
Q1-gate-to-R5 supply connection is removed. **D1 anode (unbanded end) connects to
Q3 base; D1 cathode (banded end) connects to Q1 gate / the button node**. Pressing
the button clamps Q3 base low through D1. No separate Q3 base-emitter resistor
is fitted. GPIO5 uses `INPUT_PULLUP`.
Released reads LOW; pressed reads HIGH. GPIO6 OUTPUT HIGH holds power on;
LOW requests cutoff once the button is released.

This revision has **five external resistors, all 1/8 W and 1%**, plus three
transistors, one Schottky diode, and one button. No resistor values or firmware
were changed for the diode revision. There is no BAT54C dual diode, added C1,
or external GPIO5 pull-up. Keep R1/R4 at 1k/470 ohms; older diagrams use different
values and are not the accepted current wiring.

The owner believes D1 is a BAT85. Out-of-circuit diode mode read approximately
**214 mV forward and OL reverse**, consistent with a Schottky but not proof of
exact identity or reverse leakage. An initial failure to hold power was traced
by the owner to the recurring loose connection; after correcting that contact,
the owner confirmed **all buttons working** with the diode revision and 2 ms
firmware. Automatic shutdown had passed previously; a separate repeat with D1
was not explicitly reported. The attempted current readings had unresolved
meter-range/unit ambiguity and do not establish a numerical off-current. On
2026-12-04 the owner accepted the revision and chose to stop current testing.

The original no-diode circuit's estimated **0.10-0.16 mA** off-state draw came
from battery+ through R1 and R5 into Q3 base-emitter. The accepted revision
removes that continuous bias path: R5 is fed by switched ESP 3V3 and D1 blocks
the high Q1 gate voltage from feeding Q3 base while off. Remaining off-current
depends on component leakage; it has not been measured and is not claimed zero.
With negligible D1 reverse current and Q2 collector at 0.1 V, the RUN gate is
approximately 1.03-1.41 V over a 3.0-4.2 V cell. Running control overhead remains
approximately 3.4 mA at full battery. These are estimates, not measured limits.

The LP0701 datasheet specifies up to **4 ohms at VGS=-2 V, ID=-50 mA**, and up
to 2 ohms at VGS=-3 V, ID=-150 mA. Its 500 mA headline rating does not establish
acceptable voltage drop for this ESP/display load. Check B+, regulated 3V3,
peak-load stability, and real off leakage before final assembly. A calculation
down to a 3.0 V cell does not establish the ESP regulator works at that voltage.

Firmware must assert GPIO6 HIGH early, ignore the startup-held press until stable
release, then debounce and recognize a new press/release or the X-minute timeout
before driving GPIO6 LOW. A held button delays cutoff. Without C1, battery
insertion may cause unintended startup. The separate [Battery_Blink test](Battery_Blink/README.md)
was uploaded to COM32 on 2026-12-04 and holds GPIO6 HIGH continuously. Flash
verification and serial heartbeat checks passed; that early check did not test
battery-only operation. Button/timer shutdown is not implemented in this test.
The [exact netlist, calculations and image prompts](assets/wiring/momentary-power-latch-lp0701-two-2n2222-notes.txt)
record the remaining tests. This drawing supersedes the earlier MOSFET-sensor
and PDTC115ET versions, which remain as history.

Charging-path clarification, 2026-12-05: Q1 sits between the battery positive
lead (source) and the board's charger BAT/B+ node (drain). Keeping Q1 on provides
the channel path in either direction, with its on-resistance. Q1 off is not
bidirectional isolation: its body diode can conduct from the charger/drain
toward the battery/source, with a diode drop. The earlier statement that charging
strictly requires Q1 on was too categorical. Neither full charging nor correct
termination has been verified with this latch and the attached B+ loads.
The firmware keeps GPIO6 HIGH while an awake USB host is detected, but this is
not a validated charging controller. USB can power the board independently of
the battery latch. The
[Nologo reference schematic](https://www.nologo.tech/assets/img/esp32/esp32s3supermini/1.png)
shows an existing 100k/100k VBUS divider feeding `USB_IN` on GPIO3. Confirm that
this particular Aideepen board matches before using GPIO3 as a read-only ADC
input for USB detection. The reference also shows battery power feeding VBUS
through a diode, so a HIGH on the 5V header alone does not establish USB presence.
GPIO3 remains a strapping pin: do not drive it or add pull resistors for this
proposal. The separate [Soft_Latch_Test](Soft_Latch_Test/README.md) implements
GPIO6 hold, debounced GPIO5 press/release shutdown, startup-press suppression,
and a one-minute test timeout. It only detects an awake USB data host using
native USB SOF activity, with a two-second disconnect guard; this is not VBUS
detection. It does not guarantee the charge path with a wall charger, power bank,
power-only cable, or suspended host. GPIO3 remains untouched. Battery_Blink still
only holds power continuously. Full-project load and charging checks remain
outstanding; the later standalone battery/cutoff results are recorded below.

Soft_Latch_Test was uploaded to COM32 on 2026-12-04. Native behavior tests, flash
hashes, and live serial checks passed. GPIO5 stayed HIGH during this check, so the
test was left in WAIT_RELEASE with GPIO6 commanded HIGH; actual button release,
latch hold, and battery cutoff were unverified at that checkpoint. See its README for the battery
test sequence and the meaning of each LED color.

The owner subsequently reported that Q1/R1 and the momentary switch successfully
power the ESP while held, but the full circuit did not stay on after release.
The [Latch_Bringup diagnostic](Latch_Bringup/README.md) now separates Q2 hold from
Q3 sensing: GPIO6 remains HIGH continuously, with no timeout or button shutdown.
First test Q2 with Q3/R5 disconnected, then add Q3 to observe button transitions.
The reported Q1 test uses gate=0 V and does not establish adequate conduction at
the higher gate voltage produced by the Q2/R4 latch. Full latch hold, sensing,
and cutoff were still unverified at this early diagnostic stage.
Latch_Bringup upload to COM32 passed flash verification on 2026-12-04; live serial
confirmed increasing uptime and GPIO6 HIGH digital readback. Q3 input stayed
HIGH during the USB check. The device was left running this diagnostic for the
owner's Q2-only battery test, with no automatic shutdown.

The owner then confirmed that Q1/Q2 hold power after releasing the button.
Adding Q3 produced no observed button response; the reported flashing red does
not match the intended version-1 indicator colors/patterns. Q2 hold was then
user-reported as working, while Q3 sensing and button cutoff were unverified.
Latch_Bringup version 2 was prepared to display GPIO5 directly by flash count
(LOW=one, HIGH=two), independent of color order or a previous LOW observation.
Version 2 with automatic input-pull diagnostics was uploaded to COM32 with flash
hash verification on 2026-12-04. The battery was disconnected and USB supplied
power. GPIO6 stayed HIGH; GPIO5 returned 200 LOW / 0 HIGH samples for each of
internal pull-up, pull-down, and restored pull-up. A sustained LOW is consistent
with Q3 conduction or a ground short; physical button correlation was still needed then.
Version 2 was then the active diagnostic firmware, with no shutdown behavior.
During the manual button watch, the owner reported one flash throughout, matching
recorded GPIO5 LOW with no edges. The next requested check at that time was GPIO5 isolation from
the external Q3 collector wire, with USB only, to distinguish an external LOW
path from a pin/board problem. That result did not establish a transistor fault.

The owner reported GPIO5 still indicated LOW after the requested disconnection
and confirmed the ground rail remains connected to the ESP board's rear B− pad.
A temporary 4.7k resistor from 3V3 to isolated GPIO5 was proposed next; its result
has not been reported. It is not part of the normal latch circuit.

The [Fritzing breadboard layout and hole table](assets/wiring/fritzing-latch/README.md)
show the complete five-resistor latch with the owner's confirmed 2N2222 pin
mapping 1=E, 2=B, 3=C. LP0701 is 1=S, 2=G, 3=D. The native FZZ and PNG preview
are connection-checked; app opening remains unverified. The later user battery
test confirmed same-button LED feedback through the assembled circuit.
The layout explicitly separates Q3 collector and emitter strips.

Before rebuilding that layout, the owner reported the breadboard empty and
requested the first-test firmware again. Latch_Bringup version 2 was re-uploaded
to COM32 on 2026-12-04 with flash verification. Six live records showed increasing
uptime, GPIO6 HIGH readback, and GPIO5 HIGH with its internal pull-up. The previous
stuck-LOW condition was absent in this empty-board state. The device was then ready for
Q1/Q2/R1-R4/S1 testing, followed by Q3/R5. No shutdown behavior was active.

Earlier latch checkpoint, 2026-12-04: the rebuilt full circuit still did not
respond to the physical two-leg switch, but both forced-ground tests produced
the expected HIGH input: R5 input to GND, then restored R5 with a8 directly to
GND. Investigation then focused on the switch and its connections. The temporary
a8-to-GND jumper simulated a closed switch; restoration of the actual button was
requested before the later successful button test.
See [the diagnostic checkpoints](Latch_Bringup/diagnosis.md).

Latch_Bringup version 3 was then uploaded on COM32 with all flash hashes verified.
It commands steady green for GPIO5 HIGH and LED off for LOW after 20 ms debounce;
no flash counts or long holds are needed. Six live records confirmed version 3,
increasing uptime, GPIO6 HIGH, and GPIO5 HIGH with the simulated pressed button.
Actual green color and physical button transitions were not yet confirmed then.
GPIO6 remains HIGH continuously; no button or timer shutdown is active.

The owner subsequently reported that the button appears to work with the LED.
At their request, the diagnostic debounce was shortened from 20 ms to 5 ms and
uploaded to COM32 with all flash hashes verified. Six live records confirmed
`debounce_ms=5`, increasing uptime, GPIO6 HIGH, and GPIO5 LOW/LED off during the
post-upload check (`build/Latch_Bringup/v3-5ms-check.log`). This is user-reported
button response; that short serial check did not capture new button transitions.

Bring-up latch result, 2026-12-04: after the instructed USB-disconnected battery
test, the owner confirmed that the same momentary button starts the
battery-powered device, the circuit holds power after release, and button use
lights the LED **green**. This establishes user-confirmed battery startup, hold,
and same-button program feedback with Latch_Bringup version 3 at 5 ms debounce.
The earlier Q3/button failures above are historical diagnostic checkpoints, not
the current result. GPIO6 stays HIGH continuously in that diagnostic;
button cutoff, automatic timer cutoff, charging behavior, and measured off-state
current were untested at that checkpoint. No new serial edge capture was made during this
USB-disconnected test.

Soft_Latch_Test version 2 was then installed on COM32 for shutdown testing. It
uses the confirmed RGB order and 5 ms debounce: green while pressed, steady
blue while running, next fresh press/release requests OFF, and automatic cutoff
about 62 seconds after battery startup (one-minute timer plus USB grace).
Native behavior tests, all four flash hashes/reset, and USB device checks passed.
Final USB state was RUN with GPIO5 LOW, GPIO6 commanded HIGH, and no pending OFF.
The owner subsequently reported that battery-only manual ON/OFF and timed
shutdown both passed; see [the test procedure](Soft_Latch_Test/README.md).

Gravity_Sand now shares `shared/LatchController.h` with that standalone test.
GPIO6 is now asserted with direct registers at CORE priority 0, before global
constructors, and preserved first in setup. The 2026-12-04 revision on COM36
passed build/flash verification, startup-table inspection, and live early-HIGH/
USB-deferral checks. It gained approximately 9.0 ms over setup-only hold; this
does not include ROM/bootloader time or establish a minimum physical press.
See [the startup revision and remaining options](FINAL_WIRING.md#short-press-startup-revision-2026-12-04).
GPIO5 HIGH means pressed, with 2 ms debounce
(reduced from the previously tested 5 ms at the owner's request on 2026-12-04).
The startup press is ignored, then a fresh press/release requests OFF. The main
test timer is one elapsed minute, roughly 62 seconds including startup grace;
GPIO10/11 gameplay controls are preserved. Normal tilt RGB remains active, with
green while pressing the power button and purple while an OFF request waits for
the awake-computer USB guard. Power serial commands are uppercase `P/O/R`.
The guard is based on USB data activity, not universal VBUS detection.

The later 2 ms revision was uploaded to replacement COM36 on 2026-12-04 with all
four flash hashes and reset verified. Build sizes remain 495570 bytes program /
284224 bytes global RAM. Native latch checks passed for 1 ms bounce rejection
and exact 2 ms press/release acceptance. Live USB checks confirmed the new
setting, GPIO6 HIGH/readback 1, OFF deferral, and reset to RUN. The broader
system check failed because IMU errors/rejected samples increased and
`shakeTrusted=0`, despite display frames continuing near 60 FPS. Battery
connection during that USB check was not confirmed; the IMU fault is undiagnosed.
This does not supersede the owner's earlier successful battery report. Physical
2 ms button/cutoff testing remains unreported. Evidence:
`build/Gravity_Sand/debounce-2ms-COM36-check.log` and `power-device-check.log`;
the previous upload evidence is retained under `build/Gravity_Sand/debounce-5ms-COM36/`.

Follow-up IMU review on 2026-12-04: no sensor-driver/health-logic changes accompanied
the 2 ms edit. The bus remains 100 kHz on GPIO12/13 with the same ID75 compatibility
mode. `errors` is a cumulative driver-fault count, including rejected complete
packets; it is not exclusively failed I2C reads. The last rejected packet had
reason `0x04` (all-FF gyro vector). A later live status capture was clean, followed
by 20 seconds of active fluid operation and eight seconds returning to screensaver:
the totals stayed at **820 errors / 624 rejected samples**, with `shakeTrusted=1`.
No sensor settings, firmware, or wiring were changed during these observations.
Read-only `m/P` status and temporary `w` fluid wake commands were used; serial was
closed afterward. Evidence: `build/Gravity_Sand/imu-supply-review-COM36.log` and
`imu-load-review-COM36.log`.

Earlier wiring troubleshooting had similar rejected/failed samples, but the
November GPIO12/13 checks and December COM32 integrated baseline were clean.
The archived `debounce-5ms-COM36/power-device-check.log` is a copy of the COM32
baseline, not a wired COM36 pre-change measurement. There is no controlled
same-board before/after VCC comparison. The supply move remains a possible cause
of the intermittent errors, not a demonstrated cause; USB/battery state during
the follow-up capture is awaiting owner confirmation. The diagnostic's printed
`VCC=3V3` text in those logs is an old wiring label, not a measurement or the
current wiring. The direct startup revision corrects it to Q1 drain.

Main firmware was uploaded to COM32 on 2026-12-04: all four hashes/reset passed.
Build size was 495570 bytes program and 284224 bytes global RAM (86% static RAM).
Native latch, LED, and input checks and the MPU_Visualizer build passed. Live
USB verification confirmed RUN/GPIO5 LOW, GPIO6 HIGH command/readback, a deferred
OFF request, and reset back to RUN. IMU errors/rejections were zero with
ready/trusted state; display rate reached 60.0 FPS after startup. Free heap was
44244-44384 bytes with a 22516-byte largest block and no observed reset in the
short check (`build/Gravity_Sand/power-device-check.log`).

The first full-project battery test did not hold power after button release.
The owner confirmed the fluid-sim ESP was the board flashed on COM32, and an
added direct common-ground jumper did not change the symptom. With the button
held, reported measurements were GPIO6=2.88 V, ESP 3V3=2.88 V, Q1 source=3.91 V,
and Q1 drain=3.81 V. The battery was separately reported as 3.99 V. Q1's measured
held-button drop is about 0.10 V; these readings do not establish its drop in
the released/latching state. Actual ESP rear B+ and 5V-header measurements were
then requested to distinguish interconnect loss from the board's power path.
The owner next measured the ESP 5V header at 2.97 V, with USB disconnected and
the button held. That is only 0.09 V above the measured 3V3 output, consistent
with low regulator input voltage on the reference schematic's BAT-diode-VBUS
path. The owner measured actual rear B+ at 3.83 V, placing about 0.86 V of the
measured loss between board B+ and the 5V header. Q2 base-to-emitter was then
reported as 0.00 V while the button was held. No resistor values or module-supply
connections were changed in response to these readings.

Latest full-project result, 2026-12-04: the owner moved/wiggled a resistor at Q2
without changing the wiring and reported that the same button now powers the
device on and off, with all buttons working correctly. This is consistent with
an intermittent breadboard contact in the Q2 drive path; exact contact resistance
was not measured. Startup, latch hold, manual cutoff, and game-button operation
pass by owner report, and the owner has now also confirmed full-project automatic
shutdown. The owner then reported slight LCD
flicker and about 2.80 V at both the screen and IMU supplies. The IMU appears
accurate to the owner, but this does not establish healthy supply voltage.
The contact correction therefore did not resolve the observed low-voltage
symptom. In the subsequent USB comparison, the owner confirmed that the 3V3 rail
returns to the expected voltage on USB, while that board's battery-powered reading
is **2.84 V**. Flicker resolution on USB was not explicitly reported. At this
checkpoint the supply problem remained open despite the button/timer success.

The owner is comparing a different ESP board using the same combined main
firmware. The replacement enumerated as **COM36**, MAC `98:c3:77:62:ee:7c`,
ESP32-S3 revision 0.2 with 4 MB flash / 2 MB embedded PSRAM (PSRAM still disabled
by the build). On 2026-12-04 all four flash hashes and reset passed; program/RAM
sizes remain 495570/284224 bytes. Live USB telemetry verified the integrated
firmware, 5 ms debounce, 60000 ms timer, GPIO6 HIGH command/readback, active USB
guard, and increasing uptime with no observed reset. GPIO5 was HIGH/WAIT_RELEASE
and the IMU was not detected, consistent with an as-yet-unwired replacement but
not proof of its physical wiring. That USB-only check did not establish
peripheral or battery performance. The serial port was closed after the check.
Evidence: `build/Gravity_Sand/replacement-COM36-check.log` and current upload/reset
logs. Earlier COM32 build/upload/reset/live logs were preserved in
`build/Gravity_Sand/power-baseline-COM32/`. No component values or supply routing
had been changed at that upload checkpoint.

The replacement initially produced about 3.0 V on battery with continued LCD
flicker. The owner then moved **only LCD VCC from ESP 3V3 to switched Q1 drain /
ESP B+**, using the module's supplied 3-5 V VCC rating, and confirmed that the
screen now works **without flicker in the battery test**. Common ground and SPI
connections were unchanged; the IMU still used ESP 3V3 at that checkpoint.

The owner then identified the IMU as an **ACEIRMC GY-521**, supplied its listing
with a **3-5 V module VCC rating** and a product photo showing an onboard
regulator, and moved **IMU VCC to switched Q1 drain / ESP B+** too. On 2026-12-04
the owner reported **everything works** and measured **3.1 V at ESP 3V3**. Both
module VCC inputs now use only that selected switched rail; neither also connects
to ESP 3V3 or raw cell positive. Common ground and signal assignments are unchanged.
No extra regulator or firmware change was made for these supply moves.

The 3.1 V reading is within Espressif's 3.0-3.6 V supply range but is still below
nominal 3.3 V; it does not establish margin as the battery discharges or during
load transients. The actual IMU regulator output and I2C high levels have not been
measured. The functional pass is not an electrical characterization of those rails.

Optional local decoupling starting point: 100 nF ceramic in parallel with
47-100 uF bulk capacitance rated at least 6.3 V, directly across LCD VCC/GND.
No capacitor addition has been reported. This may reduce transients; it cannot
raise a persistently low DC rail. Moving
LCD and IMU VCC to B+ also changes USB-only/charging behavior: with the battery absent,
that node is supplied through the board's charger. Those modes need separate
validation before treating this as a permanent power arrangement.

The current wiring supplies **both LCD VCC and IMU VCC from switched Q1 drain /
ESP B+**, with common ground. With USB unplugged, hold the button through
startup until green, release and verify the screen runs, then test a fresh
press/release shutdown. Restart and wait about 62 seconds for automatic cutoff.
The functional pass does not establish LP0701 voltage-drop margin across battery
discharge. Charging and measured off-current remain untested.

## Display: standalone GC9A01 SPI module

The owner supplied the product specifications and front/back photos. These are
supplier-listed dimensions and ratings, not measurements of the physical module.

| Specification | Listed value |
| --- | --- |
| Panel | 1.28-inch round IPS TFT, full-color RGB |
| Resolution / driver | 240 x 240 pixels / GC9A01 |
| Interface | Four-wire SPI; seven header pins including power and reset |
| PCB dimensions | 38 x 45.5 x 3.2 mm |
| Display area | 32.4 x 32.4 mm |
| Viewing angle | 178 degrees, supplier claim |
| Operating temperature | -20 to +70 degrees C, supplier rating |
| Supply | Advertised 3-5 V; LCD VCC uses switched Q1 drain / ESP B+ |
| Touch | None |

Pin numbering follows the supplied interface definition. Match the printed pin
labels when viewing the module from the opposite side.

| Pin | Label | Function |
| --- | --- | --- |
| 1 | RST | Display reset |
| 2 | CS | SPI chip select |
| 3 | DC | Data/command selection |
| 4 | SDA | SPI MOSI data input, not I2C SDA |
| 5 | SCL | SPI clock (SCK), not I2C SCL |
| 6 | GND | Ground |
| 7 | VCC | Module power |

There is no separate backlight pin on this seven-pin header. The advertised
supply range does not establish 5 V tolerance for signal inputs.

## Motion sensor and buttons

- The motion sensor is the **GY-521 module**, not a bare MPU6050 chip. It uses
  I2C; the driver supports addresses 0x68 and 0x69. The installed replacement
  responds at 0x68 but reports identity 0x75; its exact chip model is unconfirmed.
- The owner identified the [ACEIRMC module listing](https://www.amazon.com/dp/B0943SGP34)
  and supplied its 3-5 V module input specification and regulator-equipped product
  photo. The exact regulator and pull-up routing on the installed board have not
  been independently traced. Its VCC now uses switched Q1 drain / ESP B+, with
  operation user-confirmed. The module input rating is not the bare sensor rating.
- The two buttons are ordinary breadboard tactile switches, not capacitive
  touch controls. Exact dimensions and manufacturer are unspecified.
- In the fluid sketch, the primary button triggers an explosion and the
  secondary button creates a new dot size/population. Holding the primary and
  then pressing the secondary morphs the shapes instead of randomizing; the
  initial primary press still explodes, and releases trigger no action. Reset and palette selection
  remain available over serial. The visualizer uses these same switches for
  calibration and response mode.

## Project wiring

These are raw GPIO numbers on the Super Mini. Both application sketches use
[`shared/BoardConfig.h`](shared/BoardConfig.h) as the single pin configuration.
The owner accepted this wiring map on 2026-11-22.

The secondary button was subsequently moved from GPIO8 to **GPIO11** at the
owner's request. Move only its signal lead; the other switch contact remains
connected to GND. Both sketches share this assignment in `BoardConfig.h`.

| Module connection | Super Mini connection |
| --- | --- |
| LCD RST | GPIO8 connected; LCD RST measured 3.3 V and animation confirmed |
| LCD CS | GPIO1 |
| LCD DC | GPIO2 |
| LCD SDA / MOSI | GPIO9 |
| LCD SCL / SCK | GPIO7 |
| LCD VCC | Switched Q1 drain (same node as ESP rear B+) |
| LCD GND | Common GND |
| GY-521 SDA | GPIO12 |
| GY-521 SCL | GPIO13 |
| GY-521 VCC | Switched Q1 drain (same node as ESP rear B+) |
| GY-521 GND | Common GND |
| Power-button sensing (Q3 collector) | GPIO5, active HIGH |
| Power hold (R2 4.7k to Q2 base) | GPIO6, HIGH holds power |
| Primary button (fluid explosion) | GPIO10 to GND |
| Secondary button (new fluid population) | GPIO11 to GND |

The GY-521 bus moved to GPIO12 (SDA) and GPIO13 (SCL) on 2026-11-23.
GPIO5 and GPIO6 are now assigned to the soft power latch.
GPIO8 replaced GPIO4 for LCD reset on 2026-12-08. Its firmware is uploaded and
unloaded HIGH/LOW and weak-pull checks passed. The owner connected RST to GPIO8,
measured 3.3 V at the loaded LCD RST terminal, and confirmed that animation is
working. GPIO4 is to remain unused. The earlier GPIO8 button problem was resolved
as a wiring fault, as recorded below; the current COM39 GPIO8 checks are separate.
See the [annotated board diagram](assets/wiring/esp32-s3-wiring-gpio12-13-v2.png)
for the earlier GPIO assignments. Its LCD RST and supply routing are superseded
by the table above: reset moves from GPIO4 to GPIO8, and both module VCC inputs
connect to switched Q1 drain / ESP B+.

Leave GY-521 INT and auxiliary XDA/XCL unconnected. AD0 may remain at its default
low level (0x68); the driver also accepts 0x69. Each button uses an internal pull-up.
On a four-leg tactile switch, the two legs on each internally connected side are
one contact; wire across the two contacts, which join only when pressed.
Both switches are normally open and momentary. Firmware uses 25 ms debounce,
fires once per press, and ignores a switch held at boot until it is released.

The initial display SPI rate is 20 MHz. The shared GY-521 I2C default and the
visualizer use 400 kHz; the fluid test overrides this to 100 kHz in `SandConfig.h`
and provides serial `b` to compare 100/400 kHz. This clock choice does not establish
bus reliability. GPIO48 stays
reserved for the onboard RGB LED; native USB uses GPIO19/20. The selected
external pins avoid strapping GPIO3. All firmware targets **ESP32S3 Dev Module**
with the board's 4 MB flash and PSRAM disabled.

## LCD reset diagnosis, 2026-12-08

The current prototype is COM39, MAC `98:c3:77:63:aa:08`. The application
continued running at roughly 52-60 FPS with power in RUN while the LCD was blank.
The onboard RGB LED was disabled during the electrical checks.

- LCD SDA/MOSI on GPIO9 and SCL/SCK on GPIO7 passed 2,048 active-drive and
  2,048 weak-pull samples in total. The owner measured 3.3 V HIGH and 0 V LOW
  at both the MCU and LCD ends of each signal.
- With RST connected, both GPIO4 and the LCD RST terminal measured about
  1.65 V. The single-output wiring probe repeatedly failed to read GPIO4 HIGH
  while the other LCD signals passed with the remaining nets released.
- After detaching RST at GPIO4, the unloaded MCU pad measured
  0 V. Firmware still read LOW with its output latch HIGH and output enable set
  (`drive4=1`, `oe4=1`). The detached LCD RST terminal measured 3.26 V.
- After that disconnection, a power cycle briefly restored the display, then
  it went blank again before any additional serial display commands were sent.
  Normal firmware LCD traffic continued. The subsequent
  `L` software-reset/full-library initialization and 1 MHz color-pattern test
  produced a visible pattern, confirmed by the owner.

These observations localize the inability to drive GPIO4 HIGH to the MCU/board
side rather than loading from the detached LCD. They do not distinguish a board
short, pin configuration issue, or damaged output. The LCD's detached 3.26 V
reading does not establish its reset-bias circuit or rule out brief transients.
GPIO8 is the selected bypass. The firmware was uploaded and hash-verified on
COM39, and all ten HIGH/LOW probe rows passed. GPIO8 responded correctly to
weak pull-up/pull-down and active HIGH/LOW drive. The user subsequently reported
the screen visible while GPIO8 was still physically unconnected; that observation
did not validate the hardware-reset connection. The owner has since connected
the RST lead to GPIO8, measured 3.3 V at the loaded LCD RST terminal, and confirmed
that animation is working. A fresh-boot serial check showed about 60 FPS, zero
IMU errors, RGB off, and normal fluid/screensaver entry and wake. Keep GPIO4
unused. The earlier GPIO4 assignments and older board checks below are history.
Evidence is in
`build/screen-diagnosis/gpio8-unloaded-high-low.log` and the adjacent build logs.

## Hardware verification status

Board USB, RGB LED, flash upload, and power-cycle startup were verified in the
original diagnostic. The screen/IMU test is `MPU_Visualizer`; its live telemetry
and visual check establish whether the new external modules are working. A
successful SPI write alone cannot confirm what the physical display shows.

Replacement-module checks on 2026-11-22:

- Owner confirmed the physical display works.
- Replacement GY-521 acknowledged at 0x68 at both 100 and 400 kHz. Identity
  register 0x75 consistently returned **0x75** with both repeated-start and
  STOP-separated reads. Standard MPU6050 identity is **0x68**, according to
  [TDK's register map](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Register-Map.pdf).
- The module returned changing 14-byte measurement blocks. Configuration
  write/readback checks passed, followed by live samples at about **111 Hz**,
  display-loop rate about **18.5 FPS**, and **zero I2C errors** in the captured run.
- Acceleration was approximately (0.22, 0.00, 0.93)g, magnitude about 0.96g;
  readings are uncalibrated. These observations support basic register
  compatibility, not identification of a specific chip or validation of all
  MPU6050 filter/scale specifications.

`kImuCompatibilityId` in `shared/BoardConfig.h` allows only this observed 0x75
identity in addition to standard 0x68. Set it to zero for strict identification.
The driver still requires configuration readback and fresh data. The visualizer
labels this mode `ID75 COMPAT`; other unknown IDs are rejected. Probe, register,
and live logs are saved under `build/MPU_Visualizer/replacement-*.log`.

## Replacement ESP32 controller, 2026-11-22

The replacement controller enumerates as **COM32**, USB Serial/JTAG VID 303A /
PID 1001, MAC `98:c3:77:63:d3:18`. It is an ESP32-S3 revision 0.2 with 4 MB XMC
flash and 2 MB embedded PSRAM; the application continues to leave PSRAM disabled.

Before flashing, its ROM repeatedly printed `invalid header: 0xffffffff` and
`TG0WDT_SYS_RST` while attempting `SPI_FAST_FLASH_BOOT`. Reading the first
4,096 bytes of flash at address 0x0 returned only 0xFF: the bootloader sector
was erased. Flash identification/readback succeeded, and Secure Boot and flash
encryption were disabled. This supports a missing boot image as the cause of
the initial boot loop. The S3 bootloader belongs at offset 0x0, as documented
in [Espressif's troubleshooting guide](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/troubleshooting.html#missing-bootloader).

The current Gravity_Sand bootloader, partition table, boot-app metadata, and
application were uploaded; all segments passed hash verification. The board
restarted into the application and completed a 36-second live serial check
without a USB disconnect or observed reboot. Display telemetry stayed around
60 FPS, physics around 240 Hz; serial `n` and `e` both worked. The check ended
at the default 100 dots with live tilt enabled. GPIO8 still read LOW and the
IMU still reported rejected samples; replacing the controller did not remove
those separate symptoms.

Two additional serial-monitor connections with DTR/RTS left deasserted preserved
the running counters across close/reopen. GPIO10 physical explosion presses were
recorded; GPIO8 remained LOW with input and pull-up enabled and output disabled.
The checks distinguish successful controller recovery from the unresolved
peripheral signals; they do not establish that the button circuit or IMU bus is
healthy.

Upload scripts now detect a single present Espressif USB serial port rather
than assuming COM31. With zero or multiple matches they stop and request an
explicit `-Port`; an explicit port is never silently redirected. Evidence is
saved in `build/Gravity_Sand/replacement-*` and the upload log (ignored by Git).

The GPIO11 remap was then built and uploaded to COM32 with all flash segments
verified. Live telemetry recorded five accepted population-button presses and
a change to seven dots at 327.7% size. The pin configuration confirmed input
enabled, output disabled, and the internal pull-up enabled. Its sampled state
afterward was LOW; press registration alone does not verify a clean released
switch state. This capture is `build/Gravity_Sand/gpio11-verification.log`.

Resolution confirmed by the owner on 2026-11-22: the GPIO problems were caused
by bad wiring, and the GPIOs/buttons now work correctly after the wiring fix.
The earlier LOW readings above are historical observations. The current button
assignments remain GPIO10 for explosions and GPIO11 for size/count, both with
`INPUT_PULLUP` and switches to GND.

The owner further explained that the buttons had been inserted into breadboard
rails connected to the IMU. Measurements taken with that wiring cannot isolate
IMU hardware health from button-induced electrical interference. The recorded
I2C errors and rejected samples may therefore have been wiring effects; they
are not evidence by themselves of a defective IMU. Keep the earlier identity
observation and the independently reproduced software drift/damping fixes
separate from this wiring diagnosis.

A fresh passive 30-second capture on COM32 after the reported wiring correction
showed both button inputs HIGH. Across 15 IMU reports, the cumulative driver
error count increased from 4,873 to 5,388 and rejected samples from 3,408 to
3,807 (515 errors, including 399 rejected samples). Counters did not reset;
motion data stayed ready, but shake qualification remained false. The display
remained around 60 FPS. These new errors show that an IMU data issue remains in
this observation window; they do not identify whether its cause is wiring,
power, sensor compatibility, or the sensor itself. No firmware or calibration
settings were changed. Evidence: `build/Gravity_Sand/corrected-wiring-imu.log`
and `corrected-wiring-imu-summary.json` (ignored by Git).

## GY-521 GPIO12/13 verification, 2026-11-23

Gravity_Sand was rebuilt with SDA on GPIO12 and SCL on GPIO13 and uploaded
to COM32; all four flash segments passed hash verification. MPU_Visualizer
also compiles with the shared mapping. After the owner finished rewiring,
a 36-second serial capture found the sensor at 0x68 with its existing 0x75
identity using both repeated-start and STOP-separated reads.

At the default 100 kHz I2C clock, accepted samples ran about 180-185 Hz.
Every reported driver-error and rejected-sample count was zero; motion-ready
and shake-trusted flags remained true. Software rendering stayed about 60 FPS,
physics about 240 Hz, and free heap stayed at 95,940 bytes. No crash or reboot
was observed. Calibration remains unset; the existing scoped 0x75 compatibility
mode is unchanged.

The earlier sample errors did not recur in this capture. This verifies the
current wiring in the observed interval; it does not isolate the GPIO change
from other wiring changes or identify the sensor as a genuine MPU6050.
Evidence: `build/imu-gpio12-13-COM32/live-verification.log` and
`verification-summary.json` (ignored by Git).

COM33 (MAC `98:c3:77:63:d5:94`) was subsequently checked with its newly wired
GY-521. Its installed firmware still used GPIO5/6, so the current GPIO12/13
build was uploaded; all four segments verified. A 36-second live check then
found address 0x68 and the same 0x75 compatibility identity, delivering about
182-188 accepted samples per second with zero driver errors or rejected
samples. Motion-ready and shake-trusted flags stayed true. Software rendering
was about 60 FPS, physics about 240 Hz, and heap stayed at 95,896 bytes with no
observed crash or reboot. Calibration remains unset. Evidence is saved in
`build/imu-gpio12-13-COM33/live-verification.log` and `verification-summary.json`.

## IMU mounting direction

The earlier direction report established a quarter-turn mismatch: left tilt
moved the dot up, toward moved it left, right moved it down, and away moved it
right. The correction maps the previous screen vector `(x,y)` to `(y,-x)`.
That earlier chip-to-screen mapping was **(+accelY, +accelX)**, represented by
**swap=1, flipX=1, flipY=0** and saved on COM31.

The new COM33 prototype reverses both directions according to the owner's
subsequent report. Its correction is **(-accelY, -accelX)**:
**swap=1, flipX=0, flipY=1**. These became the shared defaults at that time;
the saved COM33 settings were also reversed. Both sketches
load saved mounting settings ahead of defaults, and directional shake uses
the same mapping as tilt. Bias calibration and the displayed physical
chip-axis measurements are independent and are unchanged by this correction.

COM33 acknowledged both reversals before upload. With similar raw acceleration
near `(0.41, 0.18, 0.84)g`, screen gravity changed from approximately
`(0.18, 0.41)` to `(-0.18, -0.41)`. After all four firmware segments verified
and the board restarted, diagnostics twice reported
`MOUNT swap=1 flipX=0 flipY=1 saved=1`; `saved=1` checks that all three NVS
keys exist and match the active mapping. The 20-second post-upload capture had
zero driver errors and rejected samples and about 60 FPS. Both sketches build,
and the native motion-calibration/direction suite passes. Evidence is in
`build/mount-180-COM33` (ignored by Git).

## COM35 face-flipped IMU mount, 2026-11-26

The owner turned the sensor over while keeping its connector end at the top
of the assembly. Live readings had Z around -0.88g, consistent with the flip.
With that connector orientation, the inferred correction reverses screen X
relative to COM33 and retains screen Y: **(+accelY, -accelX)**, or
**swap=1, flipX=1, flipY=1**. This is now the shared default and was saved on
COM35 (MAC `90:da:72:72:ab:48`). Raw sensor axes and bias calibration were
not changed; tilt and directional shake share the corrected mapping.

The display was not yet wired, so the owner requested this best estimate.
Physical left/right and up/down response remains to be checked after wiring.

All four Gravity_Sand flash segments verified. Two post-restart diagnostic
reports confirmed `MOUNT swap=1 flipX=1 flipY=1 saved=1`. A 30-second capture
showed 183.0-187.4Hz IMU samples, zero driver errors and rejected samples,
software rendering at 59.5-60.5 FPS, and no observed reboot. Both application
sketches build; the five focused mapping, driver, and shake tests pass.
Evidence is saved in `build/mount-flipped-COM35` (ignored by Git).

## Tilt color-wheel LED, COM32, 2026-11-27

Gravity_Sand now drives the onboard GPIO48 RGB LED from filtered, screen-mapped
tilt. The IMU visualizer shares the same LED behavior. No additional wiring or
libraries are required; the standalone diagnostic retains its RGB test cycle.
See the [LED mapping and tuning](Gravity_Sand/README.md#tilt-color-wheel-led).

The connected COM32 board (MAC `98:c3:77:63:d3:18`) received the new firmware;
all four flash segments verified. Active mount defaults were
`swap=1 flipX=1 flipY=1`, with no saved mapping reported. A near-level capture
confirmed RGB output off, no repeated LED writes, roughly 60 software FPS, and
zero observed IMU errors. Physical wheel direction and color appearance await a
tilt check; no calibration or mount preferences were written by this change.
Logs are in `build/tilt-rgb/` (ignored by Git).

## Sixteen-scene firmware and USB startup, COM32, 2026-11-27

Mixed-size fluid, three-second rest activation, sixteen screensavers and random
palette colors for newly added dots are installed. Flash verification passes
with the installed esptool 4.5.1 using uncompressed transfer. Automatic USB
restart remains unreliable; physical USB reconnection restored the application.
The owner reports BOOT released and nothing wired to GPIO0. A low BOOT reading
during download-mode diagnostics does not establish a hardware fault.

After reconnection, all six new psychedelic scenes and their returns to fluid
were checked live. Screensaver reports were approximately 53-60 FPS, with zero
IMU errors and about 59KB free heap during the short run. Live tilt, automatic
three-second entry and budget-controlled ambient rings were restored. Detailed
results and remaining startup limitations are in the
[firmware notes](Gravity_Sand/README.md#six-psychedelic-scenes-and-random-birth-colors-2026-11-27).

A subsequent revision removes Plasma knot/Liquid lens and replaces Twin vortices
with one large Grand spiral, leaving fourteen scenes. This upload verified and
returned live telemetry. The short Grand spiral check reached 60 FPS in its
mature-scene windows and successfully returned to fluid; live tilt and automatic
screensavers were restored. Earlier startup limitations remain documented above.
