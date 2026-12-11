# Pendant fluid test

Aideepen ESP32-S3 Super Mini, standalone GC9A01 240 x 240 round display,
GY-521 MPU6050 module, and two momentary buttons. It starts with 36 mixed-size
dots, matching the browser's mixed-pour study. Tilt moves the
fluid; the two buttons trigger an explosion or randomize the size, count, shape,
color swatch, and moving gradient background. The simulation replaces
the old sand grid with continuous positions, fluid pressure, light viscosity,
and momentum-preserving motion along the wall. Use the [IMU visualizer](../MPU_Visualizer/README.md)
to check the display and motion sensor and save a flat-bias calibration first.
Both sketches use the same board configuration, motion driver, and saved offsets.

## One-button battery power

Use [the final wiring reference](../FINAL_WIRING.md) for the accepted Schottky
revision, all supply connections, and the saved hardware conclusions.

Gravity_Sand now uses the same [latch controller](../shared/LatchController.h)
as the physically tested standalone sketch. The [five-resistor latch wiring](../assets/wiring/fritzing-latch/README.md)
uses **GPIO5** for Q3 button sensing (HIGH pressed, LOW released) and **GPIO6**
for Q2 power hold. [PowerHoldStartup.cpp](PowerHoldStartup.cpp) asserts GPIO6
HIGH through direct registers at ESP-IDF CORE priority 0, before heap/timer
initialization and all global constructors. The first setup statements preserve
HIGH and register Arduino pin ownership. This private hook is guarded for the
current S3/GPIO6, Arduino 3.3.12, IDF 5.5.5 and 240 MHz build.
The startup press is ignored; after release, the next fresh press/release requests
OFF with **2 ms debounce**. GPIO10/11 game controls remain unchanged.

The direct startup revision was flash-verified on COM36 on 2026-12-04. Its
startup table and machine code confirm first-CORE placement and direct register
writes. Live `P` telemetry reported `early_ok=1 ctor_hold=1`; timing indicates
about **9.0 ms lead over setup-only hold**, excluding ROM/bootloader time.
USB OFF deferral and return to RUN passed. Very short battery presses still
require a physical test; see [startup options and evidence](../FINAL_WIRING.md#short-press-startup-revision-2026-12-04).

Current hardware includes the owner-tested Schottky sensing revision: **ESP 3V3
feeds R5 (22k) to Q3 base**, with diode **anode at Q3 base and banded cathode at
Q1 gate/button node**. The old direct gate-to-R5 connection is removed. All
buttons work by owner report after correcting a loose contact. This removes the
original continuous Q3 base-current path while off; exact standby current was
not established, and the owner elected to stop current testing. The original
Fritzing images predate D1; use the connection update in the linked wiring README.

The 2 ms revision was uploaded to **COM36 on 2026-12-04**; all four flash hashes
and reset passed. Native checks reject sampled 1 ms bounce and accept stable
press/release at exactly 2 ms. Live USB telemetry confirmed `debounce_ms=2`,
GPIO6 HIGH/readback 1, deferred serial OFF, and reset back to RUN. The owner later
confirmed all buttons work with 2 ms firmware and the diode revision above. The broader live
check failed on increasing IMU errors/rejected samples (`shakeTrusted=0`), while
display frames continued near 60 FPS. Battery connection during that USB check
was not confirmed; the cause of the IMU errors remains undiagnosed. Evidence:
`build/Gravity_Sand/debounce-2ms-COM36-check.log` and `power-device-check.log`.

A subsequent IMU review found no driver or sensor-setting change: 100 kHz I2C
and ID75 compatibility are unchanged. Later live monitoring, including 20 seconds
of active fluid and eight seconds returning to screensaver, added **zero** errors
or rejections; cumulative totals stayed at 820/624 and `shakeTrusted=1`. The earlier
failures were real but are intermittent; moving IMU VCC has not been isolated as
their cause. `errors` includes invalid packets as well as transaction/freshness
faults. See `build/Gravity_Sand/imu-supply-review-COM36.log`,
`imu-load-review-COM36.log`, and the detailed history in `HARDWARE.md`.

Automatic shutdown requires **60 uninterrupted seconds in screensaver mode**.
Fluid, games and video have no uptime cutoff. Every return from screensaver to
normal mode resets the full interval; changing only the screensaver effect does
not. Wake inputs are processed before checking the deadline. Change
`kPowerAutoOffMinutes` in `SandConfig.h`; 0 disables automatic shutdown. A
physically held switch keeps power on until released.

The screensaver-only revision was flash-verified on COM39 on 2026-12-08.
Native checks cover five minutes of active use without cutoff, exact 60,000 ms
expiry, a wake at the deadline, immediate wake/re-entry, scene continuity, USB,
manual OFF and timer rollover. A 90-second USB device check confirmed inactive
normal-mode timing, both reset paths and a full minute ending at `saver_ms=60000`
without a pending OFF request; the next once-per-second report arrived 60.48
seconds after entry. The existing main-power check also passed USB manual-OFF
deferral and `R` recovery. Sensor errors remained zero. Physical battery cutoff
was not measured in this run. Logs and the prior build are in
`build/com39-saver-shutdown/`; repeat with
`python tests/check-screensaver-power-device.py --port COM39`.

The onboard RGB LED is currently disabled by `kRgbLedEnabled=false`, including
the tilt wheel and power-button indicators, at the owner's request while
diagnosing nearby LCD wiring. It receives one black command at startup and no
ongoing writes. If enabled in the configuration, power press is green and an
OFF request deferred by USB is purple. Shutdown does not add screen overlays.

An awake computer USB data connection keeps GPIO6 HIGH and defers cutoff until
two seconds after USB activity disappears. The screensaver countdown remains
visible on USB, but its expiry queues no shutdown request: a wake cancels it.
If that same uninterrupted screensaver is already 60 seconds old when the USB
guard ends, it can shut down then. This is **not general VBUS detection**:
wall chargers, power-only cables, power banks, and suspended hosts without USB
frames are not covered. Charging behavior still requires verification.

For the full-project battery check:

1. With power disconnected, supply **both LCD VCC and IMU VCC from switched Q1
   drain / ESP B+**, with all grounds common. Each module VCC connects only to
   that selected rail. Leave USB unplugged and connect the battery through the latch.
2. Hold the power button through boot until green appears, then release. The
   screen should run and power should remain on.
3. After at least three seconds, press and release again. The ESP, display, and
   IMU should lose battery power. LED-off alone is not proof of electrical cutoff.
4. Restart and wait for screensaver entry, then leave it undisturbed for 60
   seconds to test automatic shutdown. On a separate run, wake it before the
   minute ends; it should stay on and require a new full minute after re-entry.

The owner reported that standalone manual and timed shutdown both passed.
The integrated display/IMU test initially ran only while the power button was
held. Moving a resistor at Q2, without changing wiring or firmware, restored
operation: the owner now confirms battery startup, latch hold, same-button
manual shutdown, and all game buttons working. This points to an intermittent
breadboard contact in the Q2 drive path, not a measured root cause. The owner has
also confirmed **full-project automatic shutdown**. LCD flicker and about 2.80 V
at the LCD/IMU supplies were then reported. USB restores the 3V3 rail to the
expected voltage, but the earlier board's battery-powered reading was **2.84 V**.
The same firmware is now uploaded to
replacement **COM36**, MAC `98:c3:77:62:ee:7c`, with all flash hashes/reset passed.
Live USB checks confirmed 5 ms debounce, 60000 ms timer, GPIO6 HIGH/readback 1,
USB guard, and increasing uptime. GPIO5 was HIGH/WAIT_RELEASE and no IMU was
detected; the wired/battery comparison was still pending at that USB checkpoint. The serial
port was closed. See `build/Gravity_Sand/replacement-COM36-check.log` and
`HARDWARE.md` for measurements and board identity.

The replacement initially gave about 3.0 V with LCD flicker still present. The
owner then moved **only LCD VCC to switched Q1 drain / ESP B+** and confirmed
that it works **without flicker on battery**. Next, the owner moved **IMU VCC to
the same switched rail**, reported **everything works**, and measured **3.1 V
at ESP 3V3** on battery. This is the accepted working wiring; grounds and signal
assignments are unchanged. The ACEIRMC GY-521 listing specifies a 3-5 V module
input and shows an onboard regulator. No added regulator or capacitor was reported.
The 3.1 V ESP rail leaves limited margin above its 3.0 V minimum; low-battery
operation and actual I2C high levels remain unmeasured. USB-only and charging
behavior with the new module supplies remain unverified: without a battery, B+
is supplied through the board's charger. See `HARDWARE.md`. Firmware remains unchanged.

Verified on COM32, 2026-12-04: main build 495570 bytes program / 284224 bytes
global RAM (86% static-memory warning); all four flash hashes and reset passed.
Native latch, LED, and input checks and the MPU_Visualizer build passed. Live
checks confirmed GPIO5 LOW/RUN, GPIO6 HIGH command/readback, 5 ms debounce,
60000 ms timer, deferred USB `O`, and `R` recovery with no pending OFF. IMU errors
and rejected samples were zero with ready/trusted state; display rate reached
60.0 FPS after a 56.9 FPS startup interval. Free heap stayed about 44.2-44.4 KB
(largest block 22516 bytes), with no reset observed in the short check. This does
not establish long-run memory or full-load battery margin.
Evidence: `build/Gravity_Sand/power-device-check.log`.

## Screensavers and mixed sizes

Three seconds of fresh, stable IMU readings starts a screensaver. Stable tilt
counts as rest; the device need not be level. Movement wakes the fluid with the
current dot count, positions, velocities, sizes, colors, shapes, and rotations.
Faint dots recover opacity smoothly. No size averaging or particle reseeding is
needed. Contacts remain circular even when the visible shape is a star or square.

If a new IMU never reaches rest, serial `m` reports its saved calibration and
raw/corrected gyro. Entry requires a gyro magnitude below 3 degrees/second;
an uncalibrated stationary offset can exceed that. Place the prototype flat and
still, then send uppercase `C` to center acceleration and gyro using 400 fresh
samples. The sensor may face up or down; calibration preserves the corresponding
1 g Z reference. Offsets are saved across restarts and shared with MPU_Visualizer.
Movement, sensor faults, stale reads, a non-flat pose, or failed storage reject
the attempt without replacing the previous calibration. Repeat `C` to cancel.

On 2026-12-07, COM39 reproduced this failure while stationary: `auto=1`,
`rest=0.00`, no saved calibration, and gyro near (-5.9, -1.35, 0.38) degrees/second.
After the owner placed the assembled prototype flat, 400 samples saved accel
bias (0.05804, 0.09171, 0.01613) g and gyro bias (-5.900, -1.374, 0.384)
degrees/second. Mapped tilt centered at (0.00, 0.00), physical Z retained -1 g,
and automatic entry followed 3.02 seconds after saving. Serial wake/re-entry
and a watchdog restart confirmed saved offsets and automatic screensavers;
both post-calibration checks reported zero sensor errors. Physical motion wake
was not exercised during this stationary serial check. The upload was verified
and all 50 native test executables passed (the Rickroll asset test requires its
output-file argument, omitted by the generic runner). Logs and the prior build
are under `build/com39-screensaver-diagnosis/`.

The twenty-nine scenes are Spiral garden, Soft architecture (stacking blocks), Through
the looking glass (tunnel), Giant star, Meteor shower, Ocean rollers,
Traveling breakers, Ripple tide, Wave loom, Breathing constellation, Kaleidoscope
bloom, Cosmic equalizer, DNA drive, Grand spiral, Sliding wheel, Two-way sphere,
Reversible cube, Isometric weave, Spinning pyramid, Gyroscope, Torus knot,
Jellyfish rainbow, Magnetic storm, Liquid mirror, Supernova bloom, Koi triplet,
Manta glide, Seahorse waltz and Lanternfish. Each three-second rest
activation randomly chooses a scene, which keeps playing until movement wakes
the fluid. A random choice may repeat the previous scene. Each starts from the
current dots and can gradually add or
remove dots. All shapes follow every scene; stacking alone morphs them to squares.
Squares also remain usable in all other scenes. Every newly added dot independently
chooses one of the active palette's five foreground colors; existing dots keep
their colors. A small PRNG is seeded once at startup, with no per-frame color work.
Stacking captures down from the resting pile, falling back to current gravity.

The four psychedelic scenes use timed pulses, perspective and interwoven paths,
inspired by music visualizers. Their rhythm is generated internally. Wave loom's
shapes are twice their original diameter; Meteor shower retains its enlarged
2.5x diameter. Giant star traces one large five-point star. Traveling breakers
sends wavy lines of dots left to right, breaking up and fading out at the right
edge before new waves enter from the left; it replaces Deep-water swell.
Grand spiral is one centered, screen-filling spiral with 48 dots.

Gyroscope and Torus knot were selected from the geometric review and enlarged
20% in both firmware and browser. Gyroscope uses 96 dots in three independently
turning rings; Torus knot uses 108 dots with a gentle depth-size cue. Both preserve
the current palette and shapes, suppress ambient collision rings and pass their
current dots back to fluid on wake. The rejected Octahedron, Twin tetrahedra and
Dodecahedron have been removed. The four selected visualizers are now included:
Jellyfish rainbow (the former Jellyfish radio), Magnetic storm, Liquid mirror
and Supernova bloom. They keep the current palette and shapes. Signal glitch
was dismissed. The four [selected fish scenes](http://127.0.0.1:8765/previews/screensavers.html#fish)
are included too; Silver shoal was dismissed. Koi triplet places three original-size
fish around the same 52px orbit, using 40 dots per fish to fit the existing
120-dot device limit. The outlines and dot radii keep their original scale. Manta glide,
Seahorse waltz and Lanternfish retain their outline sizes and stronger motion,
with roughly one-third fewer dots and 6.5/6.6px body radii instead of 4.5px.
The seahorse rocks through a 0.48-radian range,
undulates and flexes its curled tail; the lanternfish swishes its tail, fans its
fins and swings its lure while swimming. Their
populations are 120, 98, 63 and 65. Fish targets use flash-resident path data
and cached frame trigonometry. Every dot returns unchanged to fluid, including
the complete triplet.

The chunky fish / linear Tetris build uses 1,048,594 bytes of flash and 284,904
bytes of static RAM. Native checks passed 13,530 browser/firmware target
comparisons, eight-hour continuity and 1,160 exact handoffs across all 29 scenes.
The 38 browser model checks include dense eight-hour fish bounds, chunkier dots
and the retained seahorse/lanternfish swimming motion. Regenerate fish tables with
`node tools/generate-fish-screensaver.js`; create the native parity fixture with
`node tests/make-fish-browser-fixture.js`. Device validation uses
`python tests/check-approved-geometry-device.py --port COM39 --fish`.
Flash and reset were verified on COM39 on 2026-12-08. All four mature fish scenes
held 60 FPS, with zero IMU errors and the full 29-scene catalog verified. The
120-dot triplet also returned every dot to fluid. Live input and automatic
screensavers were restored. Evidence: `build/chunky-fish/`. Focused browser
motion QA passed 18 checks and eight screenshots, including the larger dots,
retained outline sizes and exact visual handoffs; see `build/fish-motion/`.

The four selected visualizers were flash-verified on COM39 on 2026-12-08 in the
25-scene build: 1,034,790 bytes of flash and 284,640 bytes of static RAM. Native
checks passed analytic/browser parity, bounds, eight-hour continuity and 1,000
exact fluid handoffs. Live checks cycled all 25 scenes; the new scenes reached
108, 112, 120 and 120 dots respectively and each held 60 FPS in its mature
reporting window. IMU errors stayed at zero. Fluid wake, live input and automatic
screensavers were restored. Evidence: `build/fish-review/`; repeat with
`python tests/check-approved-geometry-device.py --port COM39 --visualizers`.

The twenty-one-scene build was flash-verified on COM39 on 2026-12-08. It uses
1,025,074 bytes of flash and 284,488 bytes of static RAM. Native checks passed
all scenes, analytic projection parity, eight-hour motion continuity and 840
exact fluid handoffs. The live serial check cycled all 21 scenes and held each
new scene for 26 seconds: Gyroscope reached 96 dots with a mature-window minimum
of 56.5 FPS; Torus knot reached 108 dots at 60 FPS. Both suppressed ambient rings,
IMU errors stayed at zero, and wake returned to fluid. Live IMU and automatic
screensavers were restored. Evidence is under `build/approved-geometry/`;
repeat with `python tests/check-approved-geometry-device.py --port COM39`.

The smaller-dot scenes now use fuller shapes. Sliding wheel, Two-way sphere,
Reversible cube and Spinning pyramid use visual radii of 5.0, 5.8, 6.0 and 6.6px
respectively, while keeping uniform sizes within each scene for their optical
effect. The weave has 98 dots, with 7.8px main rails and 7.0px side strips.
Its rails now flex with traveling waves while the whole pattern gently rocks
and breathes; the original dots, shapes and colors remain continuous on wake.
This motion revision was flash-verified on COM39 on 2026-12-08. All 98 dots held
60 FPS throughout the mature eight-second reporting window, with zero IMU errors,
and wake returned to fluid. Live controls and automatic screensavers were restored.
The build uses 1,028,262 bytes of flash and the unchanged 284,488 bytes of static
RAM; motion coefficients live in flash and moving trigonometry is cached per frame.
Evidence and timed browser captures are under `build/weave-motion/`.
Spiral, tunnel, ocean, breakers, ripples, breathing, kaleidoscope and equalizer
also have larger target sizes. The populations and gradual entry remain
the same; pickup retains these actual sizes in fluid.

Up to four physical collision circles occasionally fade over the clean artwork.
This is a thin ring pass with no neighbor searches or extra framebuffer. The
six-second pulse repeats every 24 seconds and fades out when measured rendering
exceeds the budget (average draw above 15ms or below 53 FPS). Recovery requires
draw below 12ms and above 57 FPS. Automatic rings fade away during optical
scenes to keep their depth cues clean; serial forced-overlay mode remains
available for inspection. Full diagnostic overlays remain browser-only.

The mixed solver uses each radius for wall clearance, pair spacing and pressure
support, area-weighted density and mass, and conservative neighbor bins. Fast
relative motion adds bounded substeps. Uniform populations retain the original
solver path. Randomize and explicit size presets still create uniform populations;
screensaver handoffs and the boot mixed pour retain different sizes.

The installed replacement GY-521 returns nonstandard identity 0x75. Both sketches
use the narrowly scoped compatibility setting in `shared/BoardConfig.h` while
retaining configuration-readback and fresh-data checks. Its exact chip model is
unconfirmed; see the [hardware observations](../HARDWARE.md#hardware-verification-status).

## Tilt color-wheel LED

Currently disabled by `kRgbLedEnabled=false`; the following describes its
behavior when enabled. The onboard RGB LED on GPIO48 follows **physical tilt direction**,
independently of the fluid palette, manual gravity modes, and explosions.
It uses the same saved screen-axis mapping as the fluid:

| Tilt direction | Approximate LED color |
| --- | --- |
| Up | Blue |
| Up-right | Cyan |
| Right | Green |
| Down-right | Yellow-green |
| Down | Yellow |
| Down-left | Orange |
| Left | Red |
| Up-left | Magenta |

Colors blend between these eight anchors. Brightness ramps from off around
0.04g of in-plane tilt to a modest per-channel ceiling of 32/255 near 0.65g.
Level means the filtered X/Y gravity components are near zero, with either
face pointing up; it does not automatically redefine level at startup.
Existing sensor bias calibration still applies. Invalid, unready, disconnected,
or more than 150ms-old readings turn the LED off.

The shared `TiltColorWheel.h` uses fixed-point arithmetic, one variable integer
division for direction, and `max + 3/8 * min` for approximate tilt magnitude.
It needs no `atan2`, sine/cosine, square root, HSV conversion, new sensor reads,
or dynamic allocation. `TiltRgbLed.h` initializes Arduino's hardware RMT driver
once at startup, checks color at most 25 times per second, and writes only
changed RGB values. An invalid input can turn it off immediately between checks.
LED writes run on the input core after publishing the due LCD frame, outside
physics catch-up. Tune the rate, deadzone, full-tilt threshold, and brightness
cap in `shared/TiltColorWheel.h`.

## Wiring

Pin numbers are raw GPIO numbers printed on the Super Mini. The canonical
assignments are in [`shared/BoardConfig.h`](../shared/BoardConfig.h).

| Module pin | Super Mini |
| --- | --- |
| Display RST | GPIO8 (connected; LCD RST 3.3V and animation confirmed) |
| Display CS | GPIO1 |
| Display DC | GPIO2 |
| Display SDA / MOSI | GPIO9 |
| Display SCL / SCK | GPIO7 |
| Display VCC | Switched Q1 drain / ESP rear B+ |
| Display GND | GND |
| GY-521 VCC | Switched Q1 drain / ESP rear B+ |
| GY-521 GND | GND |
| GY-521 SDA | GPIO12 |
| GY-521 SCL | GPIO13 |
| Primary / explosion button | GPIO10 to GND |
| Randomize button | GPIO11 to GND |
| Latch Q3 collector / power-button sense | GPIO5, internal pull-up |
| Latch Q2 base through R2 4.7k / power hold | GPIO6 |

The display's SDA/SCL labels refer to **SPI**, whereas the GY-521 uses **I2C**.
The seven-pin display header has no separate backlight pin. Leave the GY-521
INT and auxiliary XDA/XCL unconnected. AD0 low/default selects address 0x68;
high selects 0x69, which the driver also supports. Use secure contacts and a
common ground. See the [hardware catalog](../HARDWARE.md) for module specifications.

The code uses pull-ups and 25 ms debounce for the two normally open tactile
buttons. Each press triggers once; a held-at-startup button must be released
before it can trigger. The buttons are optional because serial commands provide
the same actions. Connect each switch between its GPIO and GND, without an
external pull-up. On a four-leg tactile switch, use contacts on opposite
internally connected sides; the two legs on the same side are already joined.
SPI MISO is disabled for the write-only display.

### Powered but blank display investigation, 2026-12-08

The owner reported a lit blank panel on USB and battery, with the battery at
4.04V. COM39 remained responsive before any reset: uptime exceeded 19 minutes,
the power latch reported RUN/HIGH, the render task reported 60 FPS with changing
pixel transfers, and IMU errors/rejections stayed at zero. This confirms the
application and renderer were running; it cannot confirm pixels reached the
write-only panel. A temporary 8MHz SPI probe and scene wake were issued, then
the existing firmware was reset to repeat the panel's hardware reset and full
initialization. Startup and rendering resumed without faults. The owner then
measured LCD VCC/GND at 3.79V on battery alone (battery about 4.0V) and 4.17V on
USB. A fresh 1MHz reset/initialization and large four-color pattern using only
Adafruit drawing calls still appeared blank, as confirmed by the owner.
Repeated completed-paint reports read GPIO4/RST LOW, with one HIGH sample;
the reset output should stay HIGH after initialization. The owner measured
1.6V at LCD RST/GND during that test, an invalid steady reset-release level.
Later diagnostics confirmed GPIO4's output latch HIGH, output enabled and pad
reading HIGH, but the owner measured **1.65V at both GPIO4 and LCD RST**. A digital
HIGH at that intermediate voltage does not establish a valid reset release.
Four single-output probes then found GPIO4 unable to rise HIGH even with CS,
DC, SCK and MOSI released. The other four pins rose independently, with no
detected cross-net coupling. No intentional GPIO4 conflict was found in the
installed driver/core or firmware's entropy, RGB, IMU and power-latch paths.
External reset loading and a board-side GPIO4 fault were not yet distinguished
at that point; the owner requested further SDA/SCL tests before disconnecting RST.

Three subsequent SDA/SCL probe runs each sampled 128 HIGH and 128 LOW drive
states per pin: **1,536 driven samples passed**, together with the corresponding
weak-pull checks. SDA/GPIO9 and SCL/GPIO7 responded to both weak pulls, drove both
levels, and changed no other LCD input. All masks were stable. RST stayed an
input throughout and stayed digitally LOW even with a weak pull-up. This checks
the MCU pads for loading/coupling; it cannot prove continuity to the LCD terminal
or signal quality at normal SPI speed. The owner then confirmed the steady
levels at **both MCU pads and LCD terminals**:

| Signal | Actively driven HIGH | Actively driven LOW |
| --- | --- | --- |
| SDA / GPIO9 | 3.3V at both ends | 0V at both ends |
| SCL / GPIO7 | 3.3V at both ends | 0V at both ends |

These checks support intact SDA/SCL connections without a detected steady short
or level loss. They do not measure fast SPI edge quality or panel reception.
The earlier 2.76V reading was corrected by the owner: it was measured on the
separate IMU, not on display SDA. All five LCD pins were explicitly released
after the final SCL-HIGH reading. The next isolation step was to disconnect
only the RST lead from GPIO4 with all power removed, then repeat the GPIO4 check
to distinguish board-side from external loading.
A fresh W probe after all meter measurements still found GPIO4 unable to rise
HIGH while CS, DC, SDA and SCL rose independently. It ended with all five LCD
pins released. See `reset-recheck-after-sda-scl.log`.

The owner then detached RST from GPIO4 and reported that the screen worked.
Read-only monitoring found a fresh boot, active Tetris at about 60 FPS, the
power latch RUN/HIGH and RGB off. The screen went blank again before any new
display-control command was sent. Power-status-only monitoring still found
normal fluid rendering at 52–60 FPS, RUN/HIGH, and no automatic shutdown.
IMU errors rose from zero to three during the intervening handling; the later
readings remained at three. The owner then measured **0V at unloaded GPIO4**
and **3.26V at the separate LCD RST terminal**. A new W probe still found GPIO4
unable to rise HIGH. The color-test report confirmed `RST4=0 drive4=1 oe4=1`:
the output latch and enable were HIGH, but the pad stayed LOW without the LCD
connected. This isolates the GPIO4 failure to the MCU/board side; it does not
distinguish pad damage from a board short. Reinitialization through L restored
the visible four-color LCD TEST pattern, confirmed by the owner. Pins were then
released with U so the faulty GPIO4 was not left driving.
The replacement reset assignment is **GPIO8**, which is otherwise unused.
Its prior button issue was traced to external wiring on older hardware, not a
confirmed defective pad. The GPIO8 firmware was uploaded and hash-verified on
COM39. All ten HIGH/LOW rows passed with all five pins responding correctly to
weak pulls first: GPIO8 was LOW under pulldown, HIGH under pullup, HIGH when
driven HIGH and LOW when driven LOW. The probe released all pins afterward.
The owner subsequently reported the screen visible with GPIO8 still physically
unconnected. L then l restored the normal renderer at about 60 FPS, with
`RST8=1 drive8=1 oe8=1`, RGB off and no diagnostic mode left active. The physical
RST move was subsequently reported by the owner, who measured **3.3V at LCD RST**
with GPIO8 connected. Read-only monitoring after a fresh boot found about 60 FPS,
zero IMU errors, RGB off, and normal fluid/screensaver transitions. The owner
then confirmed that animation is working with RST connected to GPIO8. This
completes the reset-pin bypass; GPIO4 remains unused. The owner subsequently
disconnected USB. No further firmware upload is needed: normal mode was already
restored and all subsequent changes were documentation only. The new W probe tests
both polarities with only one output at a time.
Logs: `screen-restored-observation.log`, `blank-again-rst-detached.log`.
Additional evidence: `unloaded-gpio4-and-soft-reset.log`, `unloaded-gpio4-release.log`.
Replacement-pin evidence: `gpio8-unloaded-high-low.log`, `gpio8-compile.log`,
`gpio8-upload.log`, `gpio8-reset.log`, `gpio8-firmware-detached-normal.log`, and
`gpio8-connection-observation.log`.

The LCD uses Q1 drain/switched B+, while USB can keep the ESP32 alive separately.
A panel supply interruption could therefore require reinitialization without
an ESP32 crash; wiring/controller faults remain other possibilities. A battery
terminal reading alone does not establish the voltage at the powered LCD.
If still blank after reset, measure that supply at the module and check its
ground, RST/GPIO8, CS/GPIO1, DC/GPIO2, SCK/GPIO7 and MOSI/GPIO9 connections.
Serial **L** enters this repeatable 1MHz color test (or resets it again);
lowercase **l** restores normal rendering with a full repaint and the selected
SPI speed. The renderer remains the sole display owner. Entering the test exits
games, and rest-screensaver entry is suppressed while it is active. The normal
game changes remain installed. RGB output was disabled at the owner's request;
serial verification reports black with 0.0Hz ongoing writes. The diagnostic
build was hash-verified on COM39. The GPIO8 reset build uses 1,051,286 flash
bytes and 285,016 static RAM bytes. Entry, repeated full paints, exit/full repaint and reentry passed
without runtime faults; visual panel recovery remains unconfirmed.

Additional serial wiring diagnostics run only on the renderer task, after
detaching SPI. **W** drives each of the five LCD signals HIGH and LOW one at a
time and then releases them. **V** tests only SDA/GPIO9 and SCL/GPIO7 with weak pulls and
128 driven samples per polarity, leaving RST as an input. **D/E** hold SDA
HIGH/LOW; **F/G** hold SCL HIGH/LOW for meter readings. These holds expire after
120 seconds and release early if the selected pin reads the wrong level.
Only one LCD pin is an output at a time; all other LCD pins are inputs with weak
pulls. **U** immediately releases all five LCD pins. **L/l** restore the explicitly
mapped SPI bus; restoration failure leaves the pins released instead of falling
back to unrelated default SPI pins. Wiring modes are temporary and do not
survive reboot. `sda-scl-repeated.log` records the three complete V runs.
`sda-scl-holds.log` records a fourth successful V run after adding continuous
hold readback, all four hold modes, explicit release, and reentry into SDA HIGH
for the owner's first meter measurement. Across both logs, 2,048 driven samples
and 2,048 weak-pull samples passed.
The four `*-meter*.log` records cover the owner's measurements; the final release
is recorded in `sda-scl-final-release.log`. The automatic 120-second hold expiry
was also observed with no readback failure in `sda-high-observation.log`.
Evidence: `build/screen-diagnosis/`. No physical hardware cause is confirmed yet.

## Build and upload

From the repository root in PowerShell:

```powershell
.\upload-sand.ps1 -BuildOnly
.\upload-sand.ps1
```

The wrapper uses `upload-firmware.ps1`, compiles before uploading, and stores
build intermediates outside Dropbox. Close Serial Monitor before uploading.
It uses an uncompressed transfer, preferring the installed esptool 4.5.1
compatibility path when available, and verifies flash before requesting reset.
On the current COM32 board, automatic startup remains unreliable even after a
successful reset command. If the display stays blank, unplug and reconnect USB;
successful flash verification alone is not confirmation that the application ran.
The sole connected Espressif serial port is selected automatically. With multiple
boards, specify the intended port, for example `-Port COM32` for the latest
verified board.

Arduino settings: **ESP32S3 Dev Module**, 240 MHz CPU, 4 MB flash, DIO flash
mode, default 4 MB partition scheme, PSRAM disabled, Hardware CDC and JTAG,
USB CDC on boot enabled, and Arduino loop on core 1. The installed ESP32 core
is 3.3.12. Required libraries: Adafruit GC9A01A, Adafruit GFX, and Adafruit BusIO.
PSRAM is not required; MPU registers are accessed directly by the shared driver.

## Controls

The main screen has no IMU status lights, error flashes, waiting/manual-mode
indicators, or connection text. Error counts, connection details, and wiring
diagnostics remain available over serial. With no IMU, fluid falls toward the
bottom. Both IMU addresses are retried every two seconds; reconnection restores live tilt unless
a manual/demo mode is selected.

Serial monitor: 115200 baud, single-character commands.

| Input | Action |
| --- | --- |
| GPIO10 button / `e` | Apply an explosion immediately on press |
| GPIO11 randomize button / `n` | Choose roughly 15-35% incoming fill, fit size/count, and randomize shape, stretch cap, swatch, and gradient effect |
| GPIO11 / `n` during a game | Fire pulse in Asteroids/Bullet Hell (hold GPIO11 to keep firing); rotate once in Tetris; stays in the game until natural game-over |
| GPIO10 / `e` during a game | Two-second speed boost in Asteroids; bomb destroys visible enemies in Bullet Hell while bullets survive; hard-drop and lock once in Tetris. |
| Hold GPIO10, then press GPIO11 / `f` | Morph to a different shape over 600 ms; the initial GPIO10 press still explodes |
| Latch power button | Startup press powers on; next fresh press/release requests OFF |
| `P`, `O`, `R` | Power status/configuration, request OFF, restart power controller/timer |
| `r` | Reset the current size/population |
| `z` | Start the next screensaver, or advance the running scene |
| `w` | Wake into fluid with the current scene's dots |
| `a` | Toggle automatic three-second screensavers (enabled at boot) |
| `j`, `u` | Load 36 mixed-size dots, or a uniform control with the same total circular area |
| `o` | Cycle collision rings: automatic (boot default), forced for comparison, off |
| `p` | Cycle the 24 locked color swatches and create a new gradient effect; The Great Wave (2/24) is the startup default |
| `g` | Reroll only the gradient effect, retaining the swatch and foreground simulation |
| `c` | Morph to the next circle, triangle, square, five-point star without changing size/count or stretch cap |
| `5`, `6`, `7`, `8`, `9` | Explicit size/count previews at 100%, 162.5%, 225%, 287.5%, 350% visual size |
| `!` | Fill the current size to its packed particle-count limit |
| `0` | Live IMU tilt, or downward fallback when disconnected |
| `1`, `2`, `3`, `4` | Force gravity down, left, up, right |
| `d` | Toggle rotating demo gravity |
| `s` | Swap motion X/Y axes |
| `x`, `y` | Reverse screen gravity X or Y |
| `v` | Toggle configured LCD SPI speed (default 20 MHz) and 8 MHz |
| `b` | Toggle the IMU I2C clock between 100 and 400 kHz for diagnosis |
| `i` | Scan I2C addresses |
| `m` | Report MPU identity, raw readings, and calibration |
| `C` | Save flat, stationary accelerometer/gyro calibration from 400 fresh samples; chip up or down; repeat to cancel |
| `k` | Report both button input levels, pull-ups, direction, and pin mux |
| `h` | Toggle extra shake agitation |
| `+`, `-` | Adjust shake strength, 0.25 to 3.0 |
| `t` | Apply a test jolt |
| `?` | Print help |

Power commands are **uppercase**. Lowercase `s`, `o`, and `r` retain their mount,
overlay, and game/reset functions; do not reuse the standalone test's commands.

Axis corrections are saved for both sketches. The current COM35 default uses
`(+accelY, -accelX)` (swap=1, flipX=1, flipY=1), with defaults in
`shared/BoardConfig.h`. The sensor was turned face-down with its connector end
still at the top, so left/right is reversed relative to the COM33 mounting.
This correction is inferred from the owner's mounting description; physical
tilt directions still need checking once the display is wired.
Saved settings override defaults; serial `m` reports the active mapping and
whether all three stored values match it.
This mounting correction is independent of flat-bias calibration. Main firmware
`C` accepts a level sensor facing up or down; MPU_Visualizer `c` requires chip-up.

## Button effects and size/count mapping

For a morph, **press and hold Explode, press Randomize, then release both**.
Explode still fires immediately on its own press. While it is held, each new
Randomize press starts one morph instead of randomizing. Releasing either
button performs no action. Holding both does not repeat, but you can keep
Explode held and repeatedly tap Randomize. **Every debounced tap chooses a
new target**, including during an active transition. A rapid tap captures the
current intermediate outline and smoothly heads toward the new target over
600 ms; there is no snap back, ignored tap, or queue to drain afterward.
Buttons held at boot must first be released before acting as either an action
or a modifier.

Morph chooses one of the other three shapes, with every pair supported. The
same odd particle changes shape too and ends with a different shape from the majority.
Size, count, positions, velocities, color swatch, stretch cap, and background
seed are retained; normal physics continues during the transition. Randomize
or reset cancels an active morph. Serial `f` performs the same random shape
morph without triggering an explosion; `c` morphs through the fixed shape order.

Only intermediate frames use 24 corresponding outline points. Two outlines
are interpolated once per rendered frame and shared by the main population
and the odd piece. Endpoints return to the existing circle renderer or the
3/4/10-corner polygon paths. Morph state travels inside each immutable display
snapshot, and its progress participates in raster caching so settled shapes
still animate. Retargets store eight weights shared by the two outlines,
without per-particle history or allocation. No display-effect particles are created.

The primary button (`e`) gives the existing fluid one radial explosion. Each
press finds the most concentrated local dot neighborhood and uses its weighted
center as the origin. The neighborhood scales with dot size, and a proximity
check prevents a hollow or separated group from placing the blast in a large
empty gap. Strength is uniformly random from **600-1,200 px/s**: the previous
maximum is now **100%**, and the new maximum is **200%**. The impulse fades with
distance, retaining a quarter of its
strength at the far edge. It changes velocity without changing the population,
size, palette, or live tilt mode.

The speed limit allows the full 1,200 px/s impulse. Physics keeps its 240Hz
base step; only a fast tick whose predicted travel exceeds 95% of the scaled
collision spacing is split into two half steps. Larger particles and ordinary
movement retain the existing step count. No extra particles or render passes
are added by stronger explosions.

The **randomize button** (GPIO11 or `n`) replaces the fluid with a new population,
selects a locked color swatch, independently seeds a new gradient background,
and randomly chooses a different shape:
**circle, triangle, square, or five-point star**. On boot and **every Randomize
press**, exactly one existing particle gets a different shape, chosen from the
other three. It keeps the same size,
colors, and round physics; no extra particles are added. The odd particle is
included in spawn coverage fitting, and its selection remains fixed until the
next Randomize. Resets and size previews retain it; `c` cycles both shapes
together so the odd particle stays different. The three alternatives to the
current shape are equally likely, so consecutive presses always change it.
Shape selection is visual only: pressure, collisions, and wall clearance still
use the same round particles, including for the star. `c` cycles shapes
independently for comparison; explosions, resets, and size previews retain the
selected shape.

Boot and each Randomize press uniformly choose a **1x-3x stretch cap** for the
whole population. Each particle still stretches along its own velocity and
squashes across it by the reciprocal amount, preserving area. A 1x cap disables
travel stretch; 3x gives the strongest effect. The random choice is made
once per population, with no random work during animation. Explosions, `r`,
`c`, `p`, `g`, and size previews retain the chosen stretch cap.

Actual wall impacts briefly flatten the shape against the wall, followed by a
small rebound that settles within 240 ms. Stronger impacts squash more, down to
65% of the normal thickness at full strength. Reciprocal sideways expansion
preserves area. Quiet or tangential wall contact does not keep pulsing. The
effect uses existing collision information and a small fixed state per particle,
without changing particle motion or searching for groups.

Randomize first chooses a **visible coverage target**, then approximately fits
the particle count and size to it. Every roll aims for **15-35% incoming screen
fill**, with a preference for the lower end. The earlier crowded bonus rolls
have been removed. With `u` uniform from 0 to 1, the equation is:

```text
target fill = 16 + 18*u^2 percent
```

Squaring `u` favors more open layouts. The 16-34% targets leave some margin
inside the requested range for approximate fitting, pixel rounding, and
antialiasing. The expected target fill is **22%**, and the median is **20.5%**.
Approximate target probabilities per press are:

| Incoming target fill | Chance |
| --- | --- |
| 15-20% | 47.1% |
| 20-25% | 23.6% |
| 25-30% | 17.5% |
| 30-35% | 11.8% |

The original **10px visual baseline remains the percentage reference**. Final
sizes stay within **100%-350%: 10-35px across before velocity stretch**.
All particles in a randomized population share the same size. A separate draw chooses a
preferred scale with `scale = 1 + 2.5*u`, giving every equal-width size interval
the same chance: 25% each for 100-162.5%, 162.5-225%, 225-287.5%, and 287.5-350%.
The coverage fit adjusts count and, when needed, size within these bounds.
For small triangles and stars, the 120-particle performance limit can require
a larger final size to reach the chosen fill. At least five dots keep all
foreground colors represented.

Physical round bodies grow with the final selected scale: their diameter is
`5*scale` pixels, while the visible shape diameter is `10*scale` pixels.
Collision spacing, pressure support, and explosion neighborhoods grow too.
The 2x visual multiplier retains overlap. A deterministic disk layout spreads
the incoming bodies over the available screen, and the display clips enlarged
outlines at its circular edge.

The fitter starts with the area estimate
`count ~= target * screenArea / (shapeAreaFactor * visualRadius^2)`.
It derives a size from that count and measures the **clipped union** of the
actual outlines, counting overlap only once. If needed, it tries one size
correction using `scale *= sqrt(target / measuredFill)`. A match within
**0.5 percentage points** is sufficient. Only layouts that still miss the
target use the bounded search, which can adjust count and size within their
limits. All paths are capped at 20 coverage measurements. This work runs
only when creating a population; there is no coverage scan in normal
animation frames. Tilt, stretching, collisions, and `c` shape changes can
alter coverage after the incoming layout has been fitted.

![Randomize fill curve and probability of each coverage band](assets/fluid-size-count.png)

Download the [SVG figure](assets/fluid-size-count.svg) or
[header-derived probability data](assets/fluid-size-count.csv). The exporter
compiles against [`FluidVariation.h`](FluidVariation.h), so the plotted
probabilities follow the firmware's `coverageFromUnit()` function:

```powershell
python .\Gravity_Sand\tools\plot-fluid-variation.py
```

This uses a native `g++` compiler plus Python `matplotlib` and `numpy`. Boot fits
circles to 22% incoming fill with a preferred size of 300%. Serial `5` through
`9` remain explicit size/count previews, and `!` fills the current size to its
packed count limit; these diagnostics deliberately bypass the randomize
probability curve. `r` resets the current size/population, and `c` cycles shape.
The legacy sparse `configure()` API remains available to native tests; the
firmware uses `configurePacked()` for this larger population mode.

Random actions use the ESP32 hardware RNG, with its internal entropy source
enabled briefly around the draws and disabled afterward. Wi-Fi and Bluetooth
remain off. This follows [Espressif's ESP32-S3 RNG guidance](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/random.html)
for applications without an active radio; the current application does not use
the ADC for another purpose.

`BUTTONS` serial telemetry reports raw HIGH/LOW levels, observed edge counts,
and accepted press counts for both buttons. HIGH means released and LOW means
pressed. `k` also verifies the actual pin configuration. Both buttons are
sampled before either action runs, and each accepted press is logged with its
GPIO number. A pin that stays LOW through a release cannot rearm its debouncer;
a pin that stays HIGH through a press is not receiving that switch closure.

## Locked color swatches and background

The randomize button chooses from the **24 selected swatches**, each containing
exactly **five foreground colors and three dark background colors**. Colors
stay together as a complete set. The 23 alternatives to the current swatch are
equally likely, so consecutive randomize presses always change the swatch.
The Great Wave, swatch 2/24, is the startup default; `p` cycles all 24 in their
supplied order and creates a fresh gradient effect without changing the size,
count, or shape. `g` creates another background effect within the current
swatch, retaining the foreground simulation. Explosions and resets retain the
selected swatch and background effect.

The five foreground colors are distributed as evenly as the particle count
allows, then shuffled once when a population is created or reset. Each dot
keeps that assignment while it moves. This visual assignment does not change
the solver's random sequence or any physics. The original sRGB values are
converted to the panel's RGB565 format; dark foreground colors are retained.
The [swatch reference](assets/color-swatches.svg) shows all 24 sets, and the
[source JSON](assets/color-swatches.json) preserves their names, color values,
and source metadata. Swatches 17–21 are Ultraviolet, Glacier cyan, Solar gold,
Emerald, and Crimson, selected from the monochromatic candidates. Acid Bloom
replaces Grand Theft Auto at swatch 13; Neon Mirage, Molten Candy, and Alien
Lagoon are swatches 22?24. The firmware catalog is
[`FluidPalettes.h`](FluidPalettes.h).

The background combines **three overlapping soft ellipses, rounded boxes, or
diamonds** into a moving two-dimensional gradient. Its hues come from the
swatch's three dark background colors. Shapes wander at about **8–18px/s**,
with randomized paths and independent brightness and saturation pulses. Each
new effect varies the shape arrangement, motion, and color modulation while
keeping the selected swatch's character.

The gradient field is evaluated at 10Hz on a **60×60 grid of 4px cells**. Current
and desired RGB565 grids together use 14.4KB. An adaptive, bounded tile budget
commits visible changes across drawing frames instead of forcing a full-screen
transfer on every animation tick. Busy particle frames receive a smaller
background budget, rather than permanently freezing the effect. Fully opaque
foreground tiles need no background transfer; their cached background still
updates so moving particles uncover the current gradient. Antialiased particle
edges blend with the local background color.

The effect seed travels with each immutable render snapshot. The LCD task owns
the background state and its deterministic random motion, avoiding cross-core
random-state sharing. A swatch or effect-seed change repaints the full background
once; frequent randomizations can therefore cause brief FPS dips. The
implementation is in [`FluidBackground.h`](FluidBackground.h).

## Tuning

Edit [`SandConfig.h`](SandConfig.h) for behavior and scheduling; edit
[`shared/BoardConfig.h`](../shared/BoardConfig.h) for shared hardware assignments.
Simulation positions now use **display pixels**, velocities use pixels/second,
and acceleration uses pixels/second squared. Rendering tiles only group LCD
writes; they do not constrain particle motion.

| Setting | Default | Purpose |
| --- | --- | --- |
| `kParticleCount` | 100 | Legacy sparse solver's default count; startup fits 22% visible coverage |
| `kDotRadius` | 2.5 px | Reference physical radius, multiplied by the selected scale |
| `kVisualSizeScale` | 2.0 | Draw every shape at twice its physical diameter for overlap |
| `kMinVisualVariation` / `kMaxVisualVariation` | 1 / 3.5 | Uniform preferred size draw relative to the original 10px baseline; final sizes are fitted to coverage |
| `kMaxPackedScale` | 10 | Internal solver/raster capacity; firmware populations stay within the 1-3.5 visual bounds |
| `kPackedCountBudget` | 2400 | Packed count ceiling is `ceil(budget / scale^2)`, bounded by array capacity |
| `kMinSpawnCoverage` / `kMaxSpawnCoverage` | 0.16 / 0.34 | Targets favor lower fill, with margin inside the approximate 15-35% range |
| `kDotStretchMin` / `kDotStretchMax` | 1.0 / 3.0 | Uniform population stretch-cap range; reciprocal width preserves area. Set the maximum to 1 to disable |
| `kDotStretchStartSpeed` / `kDotStretchFullSpeed` | 35 / 400 px/s | Stay round below the first speed; smoothly increase stretch to its cap at the second |
| `kMinParticleCount` / `kMaxParticleCount` | 3 / 120 | Solver bounds; visual populations use at least five dots; storage is allocated once |
| `kMinSizeScale` / `kMaxSizeScale` | 1 / 5 | Legacy sparse solver range, separate from packed mode |
| `kCountJitterFraction` | 0.20 | Legacy sparse API count jitter; packed counts use shape area and coverage |
| `kExplosionMinImpulse` / `kExplosionMaxImpulse` | 600 / 1,200 px/s | Uniform 100%-200% strength; 100% is the previous maximum |
| `kAcceleration` | 1800 | Strong response to in-plane tilt |
| `kMaxSpeed` | 1,200 px/s | Allows the full 200% explosion impulse |
| `kInteractionRadius` | 15 px | Range over which neighbors exchange pressure and momentum |
| `kRestDensity` | 2.2 | Desired neighborhood density |
| `kPressure` / `kNearPressure` | 20000 / 35000 | Fluid compression resistance and anti-clumping |
| `kViscosity` | 5 | Local velocity exchange; higher values damp internal motion |
| `kAirDamping` | 0.55/s | Overall drag; lets splashes settle while retaining quick swashing |
| `kWallRestitution` | 0.32 | Bounce from a fast impact |
| `kWallFriction` | 0.005 | Fraction of tangential velocity removed at wall contact |
| `kPhysicsHz` / `kDisplayHz` | 240 / 60 | Independent physics target and fixed display cap |
| `kImuI2cHz` | 100 kHz | Sand-specific starting I2C clock; `b` switches it live |
| `kRenderMergeGapCells` | 0 tiles | Keep unchanged horizontal gaps out of transfers; contiguous dirty tiles still batch |
| `kRenderBandRows` | 4 tiles | Maximum transfer-band height |
| `kRenderMergeOverdrawCells` | 0 tiles | Merge vertical windows without adding tile area |

The fluid uses a small double-density relaxation solver, inspired by
[Clavet, Beaudoin, and Poulin (2005)](https://diglib.eg.org/server/api/core/bitstreams/fbe12062-dca1-427c-ba8a-ec78222cec40/content).
Pressure corrections spread crowded particles, bounded attraction helps keep
the fluid coherent, and near-pressure resists clumping. The solver exchanges
momentum symmetrically between neighbors. It has no sand occupancy grid,
rolling rules, or elastic springs. A spatial neighbor grid limits work to nearby
particles, and a bounded pair list retains every interacting pair without
allocating memory during simulation. The grid is rebuilt between relaxation
passes so pressure corrections can create new neighbors.

A packed reset spreads centers across a disk, with deterministic rotation for
its seed. Scaled round bodies retain their wall clearance; heavy crowding can
leave very little room for movement. Low wall friction lets particles slide
up and around the circular rim when space is available.
The firmware advances physics at a fixed step, and larger external simulation
steps are subdivided for stability. Face-up input has no artificial downward
force; existing momentum and internal pressure can still move the fluid.

Shake input uses all three accelerometer axes. It compares each new acceleration
with the preceding sample rotated by the gyro, then lets the resulting transient
decay with a **100 ms time constant**. This detects brief motion without keeping
a continuously integrated gravity direction. It is an effect signal, not a
measurement of physical linear acceleration: a sustained acceleration decays
out of the extra shake path. The main tilt force still comes directly from the
mapped accelerometer, with spike rejection and short smoothing.

The detector's legacy 3-pixel velocity units are converted once into pixel units
for this solver. Transient X/Y motion adds a directional shove; Z bumps add
balanced agitation. Shake settings reset on reboot; calibration and mounting
settings persist. The new detector does not auto-zero the sensor or change the
saved mounting correction.

### Drift and settling correction

The first fluid build could become excited while the pendant was still. Live
telemetry showed steady acceleration while the shake detector's estimated
gravity drifted away, creating a growing false shove. The old detector integrated
gyro readings indefinitely, and its recovery conditions could fail with ordinary
uncalibrated gyro bias. The finite 100 ms transient filter removes that accumulating
state. For a constant 1g reading and a gyro-bias **vector magnitude** of 35 degrees/s,
its residual is bounded by about 0.0611g, below the 0.08g motion gate. This bound
does not cover changing or corrupted acceleration readings.

The shared motion driver now qualifies acceleration and gyro together using a
three-sample median. One isolated spike is rejected, and a sustained change passes
with one fresh-sample interval of extra latency. The first two samples after a
reset/reconnect establish history; fluid motion input starts with the third.
Raw readings and unfiltered calibrated values remain available for diagnostics
and calibration. Whole zero/FF sensor packets, complete all-FF acceleration or
gyro vectors, clipped axes, reserved interrupt-status bits, and read underflow
are rejected without refreshing the last accepted sample time. The full-vector
check catches partial failed transfers whose acceleration prefix looks plausible
but whose remaining gyro bytes are all FF. Zero acceleration by itself remains
valid, for example during free fall; one or two individual -1 ADC words are also
permitted. Serial `m` includes the last rejected packet and reason flags.

I2C failures and inconsistent identity reads were also observed. Qualification
limits their effect but does not prove that every accepted packet is correct;
two consecutive plausible corrupt samples can pass a three-sample median.
Extra shake/shove amplification therefore requires **750 ms of fresh, fault-free
input**. Any transport error or rejected packet clears the transient history and
closes that gate immediately; a sample older than 50 ms also closes it. Ordinary
tilt continues through the qualified accelerometer, and fluid pressure and wall
collisions still produce natural splashes. The `h` control enables the optional
effect but cannot bypass the input-health guard. Extra effects stay disabled
while detected faults continue, with live tilt still available.

The sand sketch starts its IMU bus at 100 kHz for additional timing margin.
The shared board default and visualizer remain at 400 kHz. Use `b` and the error
and rejected-packet counters to compare conditions; a lower clock alone is not
evidence that the physical connection is reliable.

## Scheduling and diagnostics

Physics targets **240 updates/second**, while display snapshots are capped at
**60/second** to leave time for input and motion. The shared motion driver
requests 200 Hz sensor samples and a 94 Hz chip filter. Its motion path adds
three-sample spike rejection followed by 8 ms software smoothing for tilt.
Actual fresh-sample throughput is measured separately; the replacement module's
compatibility mode does not prove its internal sampling rate. LCD SPI remains
**20 MHz**.
Sand's IMU I2C default is **100 kHz**, independently of the LCD clock.

Input, I2C, physics, settings, and serial run on core 1. A dedicated LCD task
runs on core 0 and owns SPI after setup. A one-frame mailbox holds copied dot
positions and velocities and replaces stale pending frames. Physics never waits
for an LCD transfer. If the LCD task cannot be allocated, a logged single-task fallback
runs instead. Wi-Fi and Bluetooth are not initialized.

The renderer draws dots at fractional pixel positions with four edge
coverage levels. Moving dots stretch along their velocity up to the population's
random **1x-3x cap**, and squeeze across it to preserve area. Below 35 px/s they
have no travel stretch; stretch reaches the selected cap at 400 px/s.
This is a visual effect computed on the LCD task, with no changes to physics
or per-frame searches for groups. Dots moving together naturally stretch in
the same direction. Ellipse coefficients are calculated once per moving dot,
and the pixel loop advances their distance with additions, without trigonometry
or per-pixel square roots. Cached circular clip spans keep elongated dots
inside the pendant. Set `kDotStretchMax` to 1 to disable travel stretch.

Polygon shapes use fixed unit vertices, transformed once per particle. The
scanline renderer pairs edge crossings and fills spans, including the star's
concave outline, with two vertical samples and fractional horizontal coverage.
It has no per-pixel polygon intersection tests, trigonometry, square roots, or
divisions, and allocates no memory per frame. Circles retain their existing
fast path. One optional shape override and active impact deformation are copied
with each render snapshot. Larger size selections make the star's finer details easier
to see. The immutable snapshot includes the selected stretch cap, so changing
that cap repaints correctly even if positions and velocities are unchanged.

It compares occupied regions of two compact indexed-color
rasters, swaps their roles, and transfers only changed rectangles. Four-pixel
tiles batch writes; each window is trimmed to its changed pixels. Two rasters use
115.2 KB; a full RGB565 framebuffer pair would need twice as much memory.
The decorative rim is restored when dots pass through its region. No PSRAM
is required.

On ESP32-S3, `LcdWindowWriter.h` uses atomic GPIO writes for the LCD's DC pin
and packs each pair of address endpoints into one 32-bit SPI write. Adafruit
still owns initialization, chip select, transactions, and RGB565 pixel writes.
Every window sends both axes, so no address cache can become stale. Measured
20MHz transfer costs favor tighter rectangles: no horizontal gap bridging or
extra vertical tile area, with the same four-tile/16-pixel strip height.
This sends more windows but fewer unchanged pixels. Retune these thresholds
if the display backend or SPI clock changes.

Initial 1.6x squash/stretch validation (2026-11-22): all 16 native tests and the ESP32-S3
build pass. Six desktop stress scenarios compared identical trajectories with
round and stretched dots. CPU raster/planning time increased; transferred
pixel counts ranged from 9.2% lower to 4.8% higher. These synthetic checks
exclude LCD transfer time and do not establish device FPS.

The squash/stretch firmware was then uploaded to COM32 and checked live on
2026-11-22. Swirling motion with 120 small dots reported 59.9-60.2 FPS in steady
two-second windows; the explosion/mode transition reported 59.3 and 60.8 FPS,
with a peak draw of 21.8 ms. Four maximum-size dots held 59.9-60.0 FPS once the
transition completed. The 120-dot stress run reduced physics to roughly
206-216 Hz with skipped steps, so the 240 Hz physics target is not guaranteed
at maximum population. Live 100-dot tilt control was restored and reported
59.9-60.0 FPS and about 239-240 Hz physics. IMU error counters continued rising
during this check; it does not establish sensor reliability. Raw telemetry is
saved locally in `build/squash-stretch/live-verification.log`.

The requested **3.0x visual trial** was built, renderer-tested, and uploaded to
COM32 on 2026-11-22. Steady swirling motion with 120 small dots reported
59.9-60.1 FPS; the initial explosion/transition window dipped to 58.8 FPS
with a 23.9 ms peak draw. Four maximum-size dots reported 60.0 FPS. Maximum
population still reduced physics to about 209-213 Hz. The trial ended with
100 dots and live tilt restored. At full stretch a 5px dot is only 1.67px
wide, so the renderer test checks average coverage over subpixel positions
as well as individual frames. Telemetry is in
`build/squash-stretch/live-verification-3x.log`.

Shape rendering was uploaded to COM32 and checked on 2026-11-22. All 17 native
tests passed; the polygon setup optimization also preserved exact pixels and
dirty windows across 4,000 comparison frames. Eight serial `n` actions exercised
the same randomization routine as the physical population button, each selecting
a different shape. Every shape was checked with 120 small dots and four large
dots during swirling motion and explosions. Large shapes held about 60 FPS.
The final optimized run held roughly 60 FPS during steady 120-star/octagon motion
(about 14.1-14.9 ms average drawing time) and 100-star motion (about 12.1-12.3 ms).
The strongest 120-star explosion/transition window dropped to 55.5 FPS with a
28.6 ms peak draw, so this is not a guarantee of uninterrupted 60 FPS under
every load. Physics at maximum population remained around 198-202 Hz; 100-star
motion was around 238-240 Hz. The check restored 100 circles and live tilt.
Logs are in `build/shapes/live-verification.log` and `build/shapes/live-headroom.log`.

The 2x visual-overlap change was uploaded on 2026-11-22. A settled-scene probe
confirmed overlap for all five shapes using the same simulation positions;
the renderer tests cover the expanded 25px maximum radius with full stretch,
clipping, and exact erasure. Polygon rendering now initializes and composites
only touched row spans, with inlined span updates and simpler pointer loops.
Two renderer suites pass, and 4,000 comparison frames preserve exact pixels and
dirty windows. Final live checks reported 58.0-59.4 FPS for steady 100-star
swirling motion and about 49-51 FPS for 120 stars/octagons. Explosion/transition
windows were slower. These larger overlapping visuals therefore have a real
rendering cost despite the optimization. The run restored 100 circles and live
tilt; results are in `build/overlap/live-optimized.log`.

Serial `PERF` reports completed drawing FPS, changed-frame rate, drawing and
physics timings, pixels sent, and SPI windows. `RATES` reports achieved physics
and fresh IMU sample rates, configured targets, and skipped physics deadlines.
`DISPLAY` reports time from snapshot capture to drawing completion, excluding
sensor and panel scan latency. Test while the fluid is moving: a quiet scene
costs much less to draw.
`STAGES` samples one in seventeen completed renders and reports average
microseconds for particle rasterization (`raster`), background preparation
(`bg`), rectangle planning/bookkeeping (`plan`), RGB565 composition (`compose`),
and LCD commands plus blocking pixel transfers (`spi`). `n` is the number of
sampled frames in that reporting interval. Sampled maxima are included for
raster, background, and SPI; they can miss peaks between sampled frames.
`MORPH-STAGES` reports the subset sampled during active morphs. The existing
`MORPH` average/maximum still includes **every** active-morph render.
Planning time excludes measured composition/transfer callbacks and includes
commit and timing overhead. All stage times include scheduler interruptions;
they are elapsed times, not isolated CPU-cycle measurements. Sampling limits
the extra clock reads to avoid adding them to every LCD window on every frame;
the 17-frame interval shifts through the nominal six-frame background cycle.
`BACKGROUND` reports gradient-field update Hz, visible background tiles
committed per frame, and the current effect seed. These distinguish background
animation work from the overall drawing and physics rates.
`LED` reports the current RGB output, actual writes per second, and average/peak
time inside the RGB driver call. These timings include driver/scheduling overhead;
the 25Hz limit is not a guarantee about each write's duration.
`FLUID` reports particle RMS speed, maximum speed, and centroid, so continued
internal motion can be distinguished from a changing tilt signal. `SENSOR`
reports qualified gyro readings, current I2C clock, rejected-packet count,
qualification readiness, and `shakeTrusted` (whether the extra-motion gate is open).
`SHAKE` reports the transient effect, pulse count,
and peak extra impulses; `transient` is the effect signal, not a physical
linear-acceleration estimate. Compare these
with the mapped `g`, unfiltered calibrated `accel`, and cumulative `errors`.
The scheduling targets and completed software frames do **not** establish the
panel's physical scan rate or guarantee tear-free updates.

For a quick visual check, let the initial fluid fall, tilt sharply left and
right to send it around the rim, then make shallow tilts to judge sensitivity.
Serial `d` rotates gravity for a repeatable moving scene; `0` restores live
input. Serial `t` adds a test jolt. Use the same scene when comparing timing
changes.

### Earlier performance run: 2026-11-22, before the stability correction

The first rebuilt firmware was uploaded to **COM31** and exercised with live tilt,
continuous swirling gravity, reset, and an upward splash at **20 MHz SPI**.
The run ended in live IMU mode. Measurements are saved locally in
[`build/Gravity_Sand/fluid-live-verification.log`](../build/Gravity_Sand/fluid-live-verification.log).

| Measurement | Observed result |
| --- | --- |
| Completed software frames, roughly two-second reporting intervals | 59.8-60.5 FPS around the fixed 60 FPS target |
| Physics throughput across all test phases | 236.9-240.0 updates/s |
| Average drawing time during continuous swirling | 8.98-9.13 ms of the 16.67 ms frame period |
| Maximum drawing time in steady swirling intervals | 9.39-10.76 ms |
| Average physics step during steady swirling | 3.40-3.45 ms |
| Average physics step with live tilt | 2.89-3.15 ms |
| Fresh IMU samples across the run | 74.0-108.3 samples/s |

Continuous swirling left about **7.5 ms of average drawing headroom** per
frame. Reset produced an 18.94 ms drawing peak, and some reporting intervals
recorded 1-5 skipped physics deadlines. These measurements establish the
achieved software cadence, rather than a guarantee that every frame or physics
deadline is met.

The IMU read-error counter increased during this run. Failed reads are
discarded and subsequent polls retry; the cause of those read failures has
not been isolated. The measured fresh-sample rate above is separate from the
requested 200 Hz sensor setting. These timings predate the transient-filter and
sample-qualification changes above and do not establish their hardware behavior.

### Protected stability run: 2026-11-22, before button variations

The protected 100-dot firmware was uploaded to **COM31** and checked for **145 seconds in
live tilt mode**, followed by two deliberate test splashes under fixed downward
gravity and a return to live tilt. LCD SPI was 20 MHz and IMU I2C was 100 kHz.
The captured log is
[`build/Gravity_Sand/drift-fix-live.log`](../build/Gravity_Sand/drift-fix-live.log).

| Measurement | Observed result |
| --- | --- |
| Applied sensor shake/shove impulses during the 145-second live check | Zero; both reported peaks stayed at zero |
| Completed software frames during the live check | 59.7-60.5 FPS in periodic reports |
| Physics throughput during the live check | 236.1-240.2 updates/s |
| Fresh accepted IMU samples during the live check | 70.4-105.6 samples/s |
| Average drawing time during the live check | 2.76-9.35 ms |
| Sampled fluid RMS after the first approximately 40 seconds | 0.12-5.13 px/s; 1.16 px/s in the final live-check report |
| Double test splash under fixed downward gravity | RMS 88.14 px/s at about 1 second, 0.03 px/s at 11 seconds, rounded to 0.00 px/s at 21 seconds |
| Restoring live tilt afterward | The pool moved to the new gravity direction, then reached 0.48 px/s RMS in the final report |

These are periodic measurements, not continuous bounds. The live run had an
18.81 ms maximum drawing sample, above the 16.67 ms target period, and occasional
skipped physics deadlines. Small motion from live accelerometer variation still
remained; the result is not a claim that the fluid stays perfectly motionless.

**In that earlier wiring setup, the IMU bus reported faults.** Rejected packets rose from 27 to
3,372 during the live phase, and `shakeTrusted` remained zero. Thus this run
verifies that the guard prevented false amplified kicks while normal qualified
tilt stayed active; it does not establish a repaired connection or verify extra
shake amplification on a clean physical bus. The fixed-gravity splash test
separately confirmed that the fluid itself dissipates motion and settles. Native
tests verify the new transient detector's response and resistance to gyro-bias
drift with clean synthetic input. The run finished in live IMU mode.

## Code and checks

`Gravity_Sand.ino` manages hardware, input, gravity mapping, and the dual-core
frame pipeline. `SandSimulation.h` contains the portable fluid solver.
`FluidShapes.h` defines the visual outlines; `FluidRenderer.h` rasterizes the
selected shape and detects dirty tiles; `DirtyRenderer.h`
merges those tiles into drawing rectangles. `LcdWindowWriter.h` accelerates
runtime address commands on ESP32-S3, with the Adafruit path retained for
other targets. Keep `shared` beside the sketch folders.

Run every native test from PowerShell:

```powershell
.\tests\run-native-tests.ps1
```

The script uses `g++` from PATH or the local MSYS2 UCRT64 installation, compiles
with C++11, optimization, and warnings as errors, and runs each test. Binaries
go to the ignored `build/native-tests` directory. An explicit compiler is also
supported:

```powershell
.\tests\run-native-tests.ps1 -Compiler 'C:\msys64\ucrt64\bin\g++.exe'
```

Tests cover fluid containment, finite velocities, determinism, tilt response,
shake extraction/integration, calibration, button behavior, and exact renderer
repainting. The mocked motion-driver test covers identity checks, configuration
readback, fresh data, stale disconnect, and reconnection. Native tests cannot
verify the panel's appearance, SPI signal integrity, or physical sensor scales.
The old reference sand engine in `tests/artifacts` is historical and is not
compiled into the firmware.

All **13 native tests passed** for that earlier protected stability build. These include
two-minute gyro-bias/noise checks, long fluid settling after splashes and rotating
gravity, qualification warmup, spike rejection, raw-value preservation, partial
FF packets, read underflow, and input-health recovery through stale data and
clock wrap. The ESP32 firmware build also passed.

The button/size-variation build passes **15 native tests**, including random
mapping bounds/distribution, scaled particle containment and explosions, and
exact repainting across 3-120 dots and 5-25 px diameters. Its ESP32 build uses
503,802 bytes of flash and 214,760 bytes of static RAM, without PSRAM.

The final build also passed six physics tests compiled with the ESP32 solver's
`O3` optimization enabled. It does not use fast-math. Reusing pair distances
within each pressure pass saves duplicate square roots and costs 28,560 bytes;
the cached and uncached native trajectories matched exactly. Snapshot deadlines
are serviced between physics catch-up steps, keeping the next LCD frame from
waiting behind a complete batch of overdue physics work.

The final firmware was uploaded to COM31 and exercised through serial `e` and
`n`, which call the same action handlers as the buttons. In the 94-second run:

- 120 small dots with swirling gravity and one explosion per second held
  approximately 60 FPS (59.7-60.5 in steady two-second measurement windows),
  with physics at 207-214 Hz against its 240 Hz target.
- Steady 200%-500% size previews ran around 60 FPS and 240 Hz physics. Twelve
  random size/count selections with explosions also ran around 60 FPS.
- A single explosion with 100 dots and fixed downward gravity settled to a
  reported RMS speed of 0.00 px/s by the end of the 22-second settling phase.
- The run finished with 100 dots at 100% size and live IMU tilt restored.

Startup/IMU reconnection briefly reported 56.4 FPS, and population changes
occasionally needed roughly 21 ms for a redraw. These are measured steady-load
rates, not a guarantee that every frame meets its deadline. The existing IMU
bus errors remained observable and motion-health protection stayed active.
Physical button presses had not yet been checked in that serial run; native tests cover
debouncing, held buttons, and one action per press. The complete serial log is
in `build/Gravity_Sand/button-live-verification-optimized.log` (ignored by Git).

The subsequent cluster-origin build passes **16 native tests** and uses
505,634 bytes of flash and 214,776 bytes of static RAM. Its new tests cover
dense versus sparse groups, disconnected equal groups, wall and hollow shapes,
small populations, and size scaling. A live bottom-pool test selected an
explosion origin at (115.9, 225.5) within the concentrated fluid; steady display
telemetry remained around 60 FPS with physics around 240 Hz.

The GPIO8 investigation found input enabled, output disabled, pull-up enabled,
and pull-down disabled, but a LOW input while the switch was released. Removing
the switch wire restored a steady HIGH input, localizing that fault to the
external switch circuit. Serial `n` successfully changed the population. The
diagnostic firmware retains press/edge counters to verify corrected wiring.

The owner subsequently confirmed that bad wiring caused the GPIO issues and
that the GPIOs/buttons now work correctly. The active wiring is GPIO10 for
explosions and GPIO11 for size/count, with internal pull-ups and switches to GND.

The owner also identified that the buttons had shared breadboard rails connected
to the IMU. IMU faults recorded under that miswiring may have been caused by
the button circuit, so those runs cannot establish that the IMU itself was
defective. Fresh measurements with the corrected wiring are the relevant
baseline. This does not invalidate the native tests of the separate software
drift and fluid-damping fixes.

A subsequent passive 30-second check on COM32 found both buttons idling HIGH,
but the driver error counter still increased by 515, including 399 rejected
samples. Extra shake qualification remained off. This establishes continuing
IMU input faults during that short check, without identifying their cause.
Firmware settings and calibration were left unchanged; details are recorded in
the [hardware notes](../HARDWARE.md#replacement-esp32-controller-2026-11-22).

The earlier 100%-300% visual-size build passed **17 native tests** and was uploaded
to COM32. Twelve serial `n` actions exercised the button's random size/shape
handler, and previews verified all five 100%-300% size steps: drawn diameters
of 10-30 px with the physical diameter fixed at 5 px. At 300%, 11 moving stars
and octagons held approximately 60 FPS with physics around 240 Hz. The run
finished at the 100% minimum with circles and live IMU tilt restored. Existing
IMU errors remained observable. The serial log is
`build/visual-range/live-verification.log` (ignored by Git).

The earlier 100%-200% build also passed all **17 native tests**; 100,000 size
rolls split 33.15% / 33.04% / 33.81% across equal thirds of the range. After
upload to COM32, twelve random actions and all five previews confirmed 10-20px
visuals with 5px physical diameter. Moving stars and octagons at 200% (25 dots)
held 60 FPS. Live tilt and the 100% baseline were restored after the check;
the log is `build/visual-range/live-verification-200.log` (ignored by Git).

The earlier 16-swatch background build passed **18 native tests** and was uploaded to
COM32. Its 511,170-byte sketch uses 218,680 bytes of static RAM, 1,504 bytes
more than the preceding build. Tests cover exact background/shape repainting,
background-aware antialiasing, palette changes, animation pauses/timer wrap,
balanced foreground assignment, and uniform choices among the other swatches.
An actual-renderer contact sheet was also inspected for all 16 swatches.

Hardware checks cycled all 16 supplied names/IDs, exercised twelve randomize
actions, and confirmed that explosions, resets, and shape/size previews retain
the selected swatch. Steady swirling motion measured about 60 FPS for 100
baseline circles, 57.9-58.1 FPS for 100 baseline stars, and 60 FPS for 25 stars
at 200%. Physics remained around 240 Hz. Palette changes require a full-screen
transfer (about 72-76 ms in this run); rapid palette cycling and initial
explosions therefore reduce the short-window FPS. These measurements are not a
guarantee that every frame meets its deadline. The check restored Great Wave,
100 baseline circles, and live IMU tilt. Existing IMU errors remained visible.
The complete log is `build/palettes/live-verification.log` (ignored by Git).

The earlier unrestricted giant/packed build passed **20 native tests**. Across 100,000 random size
rolls, 75.21% exceeded 600%. An independent actual-renderer sweep of 3,240
incoming layouts covered all five shapes, nine sizes, three count levels, and
24 seeds: antialiased visible union ranged from 32.779% to 95.593% of the full
circular screen. The production geometric coverage estimate differed by at
most 0.610 percentage points in the native coverage suite. A contact sheet of
low/dense populations at 200%, 600%, and 1000% was visually inspected.

Packed solver tests confirm the intended jam: after settling, a half-second
side tilt moved the dense 1000% population's center only 0.02px, compared with
12.94px for a sparse population. Bodies remain finite and inside their round
boundary through maximum-size explosions and four-way tilt.

Large circles now fill solid scanline spans, and the ESP32 renderer uses `O3`
without fast-math. Exact repeated snapshots reuse the previous raster while
still honoring palette, background, and overlay repaint requests. This cache
does not round positions or ignore small motion. Native renderer, shape, and
background suites also passed with the ESP32 optimization path enabled.

The final firmware was uploaded to COM32: 391,774 bytes of sketch and 229,264
bytes of static RAM (69%). The initial hardware sweep checked twelve random
populations and all five shapes at 200%, 600%, and 1000%, reporting 33.5%-95.5%
spawn fill with physical diameters scaling from 10 to 50px. The dense 1000%
circle case settled near 0.00px/s and barely moved after a side tilt or blast.
After the rendering optimization, the tested 1000% circle and star populations
(14 bodies) and dense circle population (24 bodies) held about 60 FPS in steady
measurement windows; physics remained around 240Hz. Giant stars improved from
about 50 FPS / 19.3ms average drawing to 60 FPS / 11.9ms. Rapid randomizations
still dipped to 41 FPS in the final check, and palette changes require a full
screen transfer, so this is not a guarantee for every frame or density.
The run ended at the bigger 400% circle default with live IMU tilt restored.
Existing IMU input errors remained observable. Logs are
`build/dense/live-verification.log` and
`build/dense/optimized-live-verification.log` (ignored by Git).

The moving-gradient build passes all **20 native tests**, including the new
background suite under normal compilation and the ESP32 optimization path.
Checks cover local-background antialiasing, exact panel reconstruction with
bounded tile updates, opaque foreground occlusion and later uncovering,
deterministic seeds, palette/effect resets, pauses, and timer wrap. One test
observed 959 of 3,600 background cells changing within one second. Actual-renderer
previews at 0, 1, 3, and 6 seconds were inspected for four representative swatches.

The firmware was uploaded to COM32: 413,486 bytes of sketch and 242,680 bytes
of static RAM (74%), without PSRAM. Hardware checks exercised three background-only
rerolls, six full randomizations, a palette change, exposed backgrounds beneath
117 small triangles, giant circles/stars, and a 95.5% dense fill. Background-only
rerolls preserved the foreground and swatch, while each full randomization
selected a new effect seed alongside its population and swatch.

Steady giant circles, giant stars, and dense fills ran around 60 FPS while the
gradient field continued at roughly 9-10Hz. Visible background work averaged
about 5-6 tiles/frame beneath giant circles, 26-32 beneath giant stars, and
3-5 beneath the dense fill in this run. The exposed-background triangle case
settled to about 60 FPS, but its initial crowded motion fell to 24-26 FPS;
rapid randomizations also produced shorter dips. Those are measured scenarios,
not a guarantee for every density or transition. Live tilt and the 400% circle
default were restored. Existing IMU input faults remained visible. The log is
`build/gradients/live-verification.log` (ignored by Git).

The subsequent coverage-controlled randomize build passes all **21 native
tests**. One million sampled targets selected the dense band 1.982% of the
time, with a mean target of 30.940% (analytical expectation 30.953%). Across
9,720 fitted layouts covering every shape, preferred-size endpoints, target
endpoints, and 24 seeds, actual antialiased ordinary fill stayed between
20.614% and 49.699%; rare fill was 51.341%-80.242%. The maximum observed fitting
work was 17 measurements against a hard bound of 20. A further 10,000
near-ceiling square layouts also stayed below 50%.

Coverage marking now processes eight pixels per bitmap byte, without extra
RAM. Both coverage suites passed under native optimization and the scoped
ESP32 optimization path with identical results. The uploaded build uses
419,574 bytes of flash and 242,680 bytes of static RAM, leaving 85,000 bytes.
Coverage fitting runs only when creating a new population; animation does
not repeatedly measure screen fill.

Hardware checks exercised 80 randomizations before the bitmap optimization
and 40 after it, covering all five shapes and both target bands. Every
ordinary spawn stayed within 20-50%; every reported fill was within 0.3
percentage points of its chosen target. The initial fitter took 15.09-66.67ms
per press (24.93ms median); the optimized run took 2.20-37.67ms (8.50ms median). These were
different random populations, not a paired benchmark. The final 19-star
population returned to 60 FPS after its explosion settled, with roughly
240Hz physics and 9-9.5Hz background fields. Rapid full randomizations and
the first seconds of large moving-star motion still caused display-rate
dips. Live tilt was restored. Logs are `build/coverage/live-verification.log`
and `build/coverage/optimized-live-verification.log` (ignored by Git).

The uniform-size update uses `scale = 2 + 8*u` and leaves the coverage rule
and fitter intact. A million preferred-size draws split 33.35% / 33.24% /
33.41% across equal thirds, with a mean of 6.001x and 49.99% above 600%.
The existing 9,720-layout coverage regression also passed unchanged. The
build uses 419,546 bytes of flash and the same 242,680 bytes of static RAM.
It was uploaded to COM32 and checked with 20 live randomizations. Ordinary
fills stayed in range, the dense roll followed its separate target, and the
final population settled at 60 FPS. Live tilt was restored; the log is
`build/coverage/uniform-size-live-verification.log` (ignored by Git).

The 100%-500% bounds update passes all 21 native tests. One million preferred
size draws remain uniform, with a mean of 300.1%. Across 9,720 fitted layouts,
ordinary antialiased coverage stayed at 20.631%-49.792%, and rare coverage at
51.387%-80.275%, with at most 15 fitting measurements. The 120-particle limit
and 242,680-byte static RAM footprint are unchanged; the sketch uses 419,542
bytes of flash.
The build was uploaded to COM32. Twenty live randomizations covered all five
shapes and both fill bands while staying within the new size bounds. The
final 58-triangle scene recovered to roughly 58-60 FPS after its explosion;
physics remained around 240Hz. Live tilt was restored. The log is
`build/coverage/size-100-500-live-verification.log` (ignored by Git).

The lighter 15%-35% fill update passes all 21 native tests. One million
sampled targets had a mean of 21.993%, close to the 22% analytical mean, with
no crowded bonus band. Across 8,640 fitted layouts covering all five shapes,
size and target endpoints, and 24 seeds, actual antialiased coverage stayed
at 15.523%-34.470%. The estimate and single correction completed 83% of those
layouts in one or two coverage checks. The average was 2.30 checks and the
maximum observed was 12, below the unchanged hard cap of 20.

The lighter build was uploaded to COM32: 419,674 bytes of flash and the same
242,680 bytes of static RAM. Thirty live randomizations stayed at 15.86%-33.64%
measured fill; fitting took 0.79-6.89ms (1.57ms median), with at most eight
checks. The final population returned to about 60 FPS after its explosion,
with roughly 240Hz physics and 9-10Hz background updates. Rapid full-screen
randomizations still cause display-transfer dips. Live tilt was restored;
the log is `build/coverage/fill-15-35-live-verification.log` (ignored by Git).

The 350% maximum update keeps uniform size draws between 100% and 350%,
with the same lighter fill rule. The three size/coverage suites passed:
one million draws averaged 225%, and 8,640 fitted layouts stayed within
the new size bounds and 15.661%-34.674% antialiased coverage. Fitting averaged
2.03 checks. The build uses 419,698 bytes of flash and unchanged static RAM.
It was uploaded to COM32 and verified with 20 live randomizations, including
350% endpoint rolls. All size/fill checks passed; the final scene settled
around 60 FPS. Live tilt was restored. The log is
`build/coverage/max-350-live-verification.log` (ignored by Git).

The four-shape, randomized-deformation, and error-only-status update passes
all 22 native tests. Renderer tests cover 1x/2x/3x caps on every remaining
shape, area and direction preservation, stretch-only cache invalidation,
background restoration, and invalid-input bounds; the ESP optimization path
also passes. Error flashes have explicit healthy, transient, sustained-fault,
recovery, and clock-wrap tests. The four-shape fitter sweep covers 6,912
layouts with 15.681%-34.292% actual antialiased coverage.

Uploaded to COM32: 419,418 bytes of flash and 242,712 bytes of static RAM.
Thirty live Randomize presses used only circle, triangle, square, and star,
never repeated the preceding shape, and selected stretch caps from 1.070x to
2.844x. The cap stayed fixed during subsequent animation. Existing sensor
errors produced brief flashes on roughly six of 120 frames per reporting
interval, rather than a steady overlay. The final scene settled near 60 FPS
with roughly 240Hz physics. Live tilt was restored; the log is
`build/coverage/four-shapes-stretch-status-live-verification.log` (ignored by Git).

Squares were subsequently removed, leaving circle, triangle, and five-point
star. All 22 native tests pass; the three-shape fitter sweep covers 5,184
layouts with 15.681%-34.292% actual antialiased coverage. The firmware was
uploaded to COM32 using 419,274 bytes of flash and unchanged static RAM.
Twenty serial randomizations and seven physical button presses used only the
three remaining shapes without consecutive repeats. Size, fill, and stretch
checks passed. The observation check now follows each new stretch roll so
physical Randomize presses during verification are handled correctly; replay
confirmed every subsequent display report matched the current cap. Live tilt
was restored. The log is
`build/coverage/three-shapes-live-verification.log` (ignored by Git).

The IMU error flash was then removed completely, including its state, drawing,
dirty-region work, and obsolete flash-policy test. All 21 remaining native tests
pass. Uploaded to COM32: 418,282 bytes of flash and 242,680 bytes of static RAM.
Live serial telemetry confirms rendering continues around 60 FPS while IMU
error counts remain available in diagnostics. No IMU status is sent to the
renderer. The log is
`build/coverage/no-imu-overlay-live-verification.log` (ignored by Git).

Squares were restored to Randomize and shape cycling. The six relevant native
suites pass, including 6,912 fitted layouts within 15.681%-34.292% antialiased
coverage. Uploaded to COM32: 418,458 bytes of flash and unchanged static RAM.
Live telemetry confirmed square rendering around 60 FPS; all IMU overlays
remain removed. The log is
`build/coverage/squares-restored-live-verification.log` (ignored by Git).

Wall-impact squash and the occasional single odd shape pass all 23 native
suites, including ESP-optimized renderer checks. The effect preserves physics:
968,000 particle-state comparisons over 24,000 steps exactly matched the prior
solver. Sampling 400,000 scenes produced 20.047% with one alternate shape.
Across 3,456 mixed layouts, actual antialiased fill stayed at 15.366%-34.484%.
Rendering tests cover normal-aligned compression/rebound, area, painter order,
cache changes, clipping, and removal without trails. A native raster contact
sheet and controlled desktop benchmarks are in `build/impact-odd` (ignored).
Those benchmarks exclude LCD transfers and are not device FPS measurements.

Uploaded to COM32: 424,738 bytes of flash, 250,856 bytes of static RAM, and
76,824 bytes remaining before runtime allocations. Live checks covered 32
randomizations, seven with exactly one odd shape, while retaining size/fill
bounds. Forced wall impacts activated up to 12 simultaneous pulses and then
decayed to zero. The final scene contains 30 triangles and one star and settled
at 60 FPS with roughly 240Hz physics and 95,896 bytes of reported free heap.
Rapid randomizations and busy impacts still cause display-transfer dips.
Live tilt was restored; the log is `build/impact-odd/live-verification.log`.

The odd shape now appears on every Randomize and at startup. Variation and
population tests pass: all 400,000 sampled rolls have exactly one alternate,
with the same mixed-layout fill bounds. Uploaded to COM32 using 424,914 bytes
of flash and unchanged static RAM. Startup telemetry and all 20 live rolls
reported exactly one odd particle; size/fill checks passed and live tilt was
restored. Log: `build/impact-odd/always-odd-live-verification.log` (ignored).

Explosions now sample 600-1,200 px/s uniformly: the old maximum is the new
100% minimum, and the new ceiling is 200%. All 24 native tests pass. Paired
from-rest tests confirm that 200% actually doubles the 100% velocities; the
1,200 px/s speed ceiling no longer clips them at the previous 650 px/s limit.
Adaptive-step tests preserve ordinary one-step motion and use two half steps
only when fast movement exceeds the scaled travel bound. Dense repeated blasts,
containment, determinism, and settling pass. The new ceiling also applies to
strong tilt and shake. Static RAM is unchanged; the build uses 425,342 flash bytes.

Uploaded to COM32 and checked with nine live explosions, including the smallest
120-particle scene. Sampled strengths ranged from 656.8 to 1,193.0 px/s and actual
peak speed reached 1,200 px/s. The 14-particle scene stayed around 59.5-60 FPS;
the smallest dense blasts dipped to roughly 37 FPS. A final 70-star scene
recovered to 59.4 FPS after settling, with roughly 240Hz physics. Exactly one
odd shape remained present throughout, and live tilt was restored.
Log: `build/explosion-200/live-verification.log` (ignored).

### Tilt RGB LED, 2026-11-27

All **26 native suites pass**, including new color-wheel and hardware-adapter
tests for angle continuity, brightness bounds, invalid inputs, update throttling,
duplicate suppression, stale-data shutdown, and timer wrap. Both main sketches
compile. Gravity_Sand uses 428,070 bytes of flash and 250,880 bytes of static RAM:
1,028 additional flash bytes and 24 additional static RAM bytes versus the
pre-effects checkpoint. The RGB driver's RMT initialization also allocates
runtime resources; static RAM figures do not include those.

Uploaded to COM32 with all four flash segments hash-verified. A 35-second
near-level capture showed RGB `(0,0,0)` with no repeated LED writes, roughly
59.5–60.5 completed software FPS, physics around 240Hz, and zero observed sensor
errors/rejected packets. This resting check verifies the dark center and write
suppression; it does not measure driver timing during changing colors or confirm
the LED's physical appearance around the wheel. Those require tilting the board.
The existing low-memory compiler warning remains. Evidence is in
`build/tilt-rgb/` (ignored by Git).

### Button-combo morph and RGB, 2026-11-27

All **29 native suites pass**, including the new button-combo, morph-timing,
and morph-renderer suites. Tests cover all 12 directed shape pairs, all valid
odd-shape assignments, exact endpoint images, stationary-scene cache updates,
clipping, stretch/impact deformation, dirty-pixel erasure, debounce, release
ordering, held-at-boot inputs, cancellation, and timer wrap. Morph, shape, and
render-effect suites also pass with the ESP32 optimization macro enabled.
Both Gravity_Sand and MPU_Visualizer compile with the updated shared input code.

The uploaded Gravity_Sand build uses 434,130 flash bytes and 250,952 bytes of
static RAM: 6,060 flash bytes and 72 static RAM bytes above the previous RGB
build. COM32 upload verified all four flash segments. The pre-existing 76%
static-memory notice remains; the live run reported 94,488 bytes free heap.

Seven serial-triggered morphs completed on the board, including one after an
explosion. They produced 252 intermediate/source display frames, retained the
same 14-particle, 304.8% size population, and kept exactly one odd shape. A
repeat request during an active morph was ignored in this initial build;
the rapid-press update below replaces that behavior. The sampled scene held
59.5-60.5 completed software FPS. Total drawing time on morph frames averaged
10.82 ms and peaked at 20.61 ms; these timings include the background and SPI
transfers, not just outline interpolation, and do not establish the cost for
every population.

RGB output remained live, with near-level output around `(2,2,0)` and occasional
`(3,3,0)`, changing roughly 3.5-9.5 times per second in this capture. No sensor
errors were reported. The onboard serial check verifies execution, not the
physical display or button feel; those require the user's hands-on check.
Live IMU mode was retained. Logs and the summary are in `build/morph-button/`
(ignored by Git).

### Rapid morph presses, 2026-11-27

Every new Randomize press while Explode is held now retargets an active morph
from its current outline. Each target differs from the previous destination;
returning toward the original shape is allowed. Only the final destination
finishes after the last tap, with no delayed action queue. The RGB tilt wheel
and the immediate first explosion remain unchanged.

All **30 native suites pass**, including 1,000 continuous retargets and a
debounced 12-tap integration check that produces 12 morph requests, one
explosion, and zero randomizations. Renderer checks preserve identical pixels
across retarget boundaries, including exact-circle starts. ESP-optimized
morph/shape/render-effect suites pass too.

Uploaded to **COM32**, with all flash segments verified. Two live serial bursts
of 12 requests, about 80 ms apart, accepted all 24 requests and 22 intermediate
retargets; neither burst ignored a request. The same 14-piece scene measured
55.5-60.5 software FPS, including an explosion before the second burst, and RGB
telemetry continued. This validates live morph requests; physical button input
sequencing is covered by the native integration test. Flash is 435,798 bytes
and static RAM is 251,104 bytes. Evidence: `build/morph-repeat/` (ignored).

### Performance phase 1, 2026-11-27

The renderer now clears only the occupied vertical band of the buffer being
reused, using its own previous occupancy mask. Empty buffers need no clear;
full-height scenes retain one contiguous clear. This adds no renderer arrays
and preserves subpixel coverage, clipping, painter order, the 600ms morph,
and rapid retargeting. Sampled `STAGES` / `MORPH-STAGES` diagnostics above
separate raster, background, planning, composition, and LCD time before further
optimization. Their counters add 72 bytes of static RAM.

All **31 native suites pass**, including a new regression comparing reused
buffers with freshly constructed rasters through removal, clipping changes,
pending snapshots, and morphs. Independent comparisons against the saved
pre-phase renderer pass **3,123 completed frames in each of two host builds**
(`-O2`, and `-O2` with ESP32-scoped `O3`). Indexed pixels, dirty rectangles,
and complete RGB565 panel replay match, including all 12 morph directions,
retargets, stretch, impacts, palette/background changes, and the rim.

Desktop raster/planning timings for the retained clearing change are small
and noisy: ordinary `-O2` scenarios range from 1.7% less to 1.4% more CPU time.
These exclude LCD transfers and do not establish a device FPS improvement.
A proposed opaque-run scan/fill was removed after it slowed several desktop
scenarios, including dense and settled morphs. The original polygon coverage
loop remains in place. Reference snapshots, comparison tools, measurements,
and test logs are in `build/performance-phase1/` (ignored).

Gravity_Sand compiles at **435,850 flash bytes** and **251,176 static RAM bytes**,
with 76,504 bytes remaining in the compiler's RAM budget before local/runtime
allocations. The existing low-memory notice remains. This phase was initially
built and tested locally; it was first uploaded with Phase 2 below. A standalone
device FPS improvement from clearing alone has not been established.

### Performance phase 2, 2026-11-27

Direct atomic DC control plus packed address writes reduce measured window
setup from **16.232 to 10.395 microseconds** on COM32 at the same 20MHz SPI
clock. The intermediate packed-address path using `digitalWrite` takes
13.459 microseconds. Each path sends the same 11 command/parameter bytes;
the new path needs five SPI writes instead of seven.

A deterministic on-device benchmark compared the previous Adafruit path and
batching `(1,4,3)` with the new window writer and `(0,4,0)`. Each scene/profile
was measured twice in reversed order, using 42 frames after four warmups:

| Scene | Previous drawing time | Phase 2 drawing time | Reduction |
| --- | ---: | ---: | ---: |
| Sparse moving stars | 14.787 ms | 12.368 ms | 16.4% |
| Dense moving stars | 35.346 ms | 28.795 ms | 18.5% |
| Settled stars | 12.966 ms | 12.768 ms | 1.5% |
| Sparse morph | 14.492 ms | 12.225 ms | 15.6% |
| Dense morph | 38.040 ms | 31.453 ms | 17.3% |
| Background only | 3.905 ms | 3.392 ms | 13.1% |

These measure rasterization, background, planning, composition, and real LCD
transfers. They exclude concurrent input/physics, use fixed background budgets
and a synthetic rim check, and are **not interactive FPS measurements**.
The chosen profile was fastest across all six scene means among the six
profiles tested on the board. It requires no additional strip/framebuffer RAM.

All **33 native suites pass**, including exact LCD command/data byte-order
checks and 512 configured-versus-legacy RGB565 frame replays through all morph
pairs, retargets, clipping, overlaps, background changes, and removal. The
exploratory host sweep checked 390,720 visible-panel frame replays over 110
batching profiles; every transfer stayed within the existing 3,840-pixel strip.

The firmware builds at **436,278 flash bytes** and **251,184 static RAM bytes**
(428 flash bytes and eight static RAM bytes above Phase 1). The pre-existing
low-memory notice remains. Uploaded to **COM32**, with all flash segments
verified; this firmware also includes the Phase 1 clearing and stage diagnostics.
The live application check accepted seven morph requests (five mid-morph
retargets), completed both final transitions, exercised an explosion and
randomization, retained RGB service, and restored live IMU tilt. Steady reports
were around 60 FPS; a randomization window dipped to 51.9 FPS and a busy morph
window to 58.5 FPS. These existing full-redraw/busy-scene limits remain visible.
Benchmark sources, raw measurements, paired summaries, build/test/upload logs,
and the live application check are in `build/performance-phase2/` (ignored).

### Mixed sizes and screensavers, 2026-11-27

The ten-scene controller, three-second rest detector, mixed-radius solver,
per-dot rendering, and four-ring ambient overlay are integrated. All **38 native
test suites pass**, including 400 exact scene-to-fluid handoffs across all ten
effects, counts 3-120, and visual radii 2-50px. Browser validation passes 11
screensaver tests, nine mixed-fluid tests and 36 UI checks. The generated gallery
is `build/screensaver-preview/ten-screensaver-gallery.gif`.

The initial build uses **461,450 flash bytes** and **282,624 static RAM bytes**, leaving
45,056 bytes in the compiler's RAM budget before local/runtime allocations. A
shared loop-owned visual snapshot saves 7,680 bytes; the LCD still receives a
copied frame.

Initial device validation required recovery on COM32: an upload verified,
but the display retained a frozen frame and USB telemetry did not resume. After
the owner's power cycle, the screen was black and the normal uploader again
failed application MD5 verification. Readback proved that the exact saved
436,432-byte baseline application was still present, rather than randomly
corrupted new data. Its bootloader and partition files match the new build.

Recovery used the already-installed esptool **4.5.1** with `--no-compress` to
write the new application at `0x10000`. The complete upload hash verified, and
a separate readback of the first 4KB matched the new application exactly.
The normal path was esptool 5.3.1 with compression; changing uploader and transfer
mode together does not identify which caused the failed write. USB-triggered
resets still produced no startup telemetry. The owner then unplugged/reconnected
USB and confirmed the screensavers were working as desired. A subsequent live
capture showed 37 mixed dots, six prior wake events, another automatic rest entry,
59.9-60.0 FPS and stable 59,416-byte free heap. The IMU error/rejection counters
stayed at one during that short capture. It is not a sustained performance test.
Logs and the saved pre-change image are under
`build/device-screensavers/` and `build/checkpoints/device-screensavers-before/`.

Host measurements ruled out full-population rings as the default: they roughly
doubled changed LCD pixels in the moving 36-dot scene. Limiting rings to four
dots added about 600 pixels/frame during a fade in that probe (about 0.48ms of
pixel payload alone at 20MHz, excluding window setup and CPU work). This is a
host traffic estimate, not an ESP32 timing result. Automatic rings also obey the
runtime performance gate described above; their isolated device cost remains to
be measured with a paired comparison.

The owner's follow-up enlarges Star constellation shapes **3x in diameter** and
Meteor shower shapes **2.5x**, retaining their existing size variation. The browser
and firmware use matching formulas. Existing controller and 400-handoff tests,
11 browser screensaver tests, nine fluid tests and 36 UI checks pass. This build
uses 461,478 flash bytes with unchanged static RAM. The application was uploaded
to COM32 using esptool 4.5.1 without compression and passed full hash verification.
Automatic USB reset still produced no telemetry; this revision awaits the same
physical USB reconnect. Evidence: `build/device-screensavers/larger-stars-upload.log`.

### Six psychedelic scenes and random birth colors, 2026-11-27

Added Kaleidoscope bloom, Plasma knot, Cosmic equalizer, DNA drive, Liquid lens,
and Twin vortices, bringing the catalog to sixteen. Wave loom shapes are twice
their previous diameter. New dots independently choose a random active-palette
color; existing dot colors stay fixed. Squares and all other shapes work in every
scene, with stacking alone morphing the population to squares. The preview and
firmware share the scene formulas. The six-scene animated preview is
`build/screensaver-preview/psychedelic-screensaver-gallery.gif`.

All 38 native suites pass, including 640 exact scene-to-fluid handoffs. The
browser passes 13 screensaver checks, nine fluid checks and 43 UI checks. The
firmware builds at 463,458 flash bytes and 282,624 static RAM bytes.

All flash segments verified on COM32. After physical USB reconnection, a
one-minute live check exercised all six scenes and six serial-triggered wakes,
preserving current scene geometry. Selected pure-screensaver reporting windows
measured roughly 53-60 FPS: Plasma knot 53-53.5, DNA drive 53.5-55, Cosmic
equalizer 57.9-59.5, Liquid lens 59-60, and Twin vortices 60 FPS. Kaleidoscope
windows ranged 58-60.5 FPS (short-window cadence can report slightly over the
60Hz target). The normal render-budget gate suppressed rings in busier scenes.
IMU errors remained zero; free heap was approximately 59KB. These are short
interactive checks, not a sustained benchmark or paired overlay-cost experiment.
Live IMU mode, automatic three-second entry and automatic overlays were restored;
the device was left showing Kaleidoscope bloom.

Automatic startup is still unresolved. Source-based reset diagnostics confirmed
watchdog register writes and actual reset, but sometimes returned to download
mode. GPIO0 read low with its pullup enabled during those checks; this does not
establish a physical button fault. The owner reported BOOT released and nothing
connected to GPIO0. Another USB reconnect restored normal operation. A proposed
RAM launch did not transfer any segments. Logs, measurements and the verified
build summary are under `build/device-screensavers/`.

### Grand spiral and fourteen-scene catalog, 2026-11-27

Removed Plasma knot and Liquid lens from both implementations and the automatic
cycle. Twin vortices is replaced by **Grand spiral** (`vortex`): one centered
48-dot spiral with 2.2 turns, reaching 102px from the center before its edge fade.
All existing shape and random-color behavior is retained. The browser catalog
now has fourteen cards; a current screenshot is
`build/screensaver-preview/grand-spiral-preview.png`.

Controller and handoff tests pass across all fourteen scenes (560 handoffs), as
do 13 preview checks, nine fluid checks and 41 browser UI checks. The firmware
build uses 462,798 flash bytes and unchanged 282,624 static RAM bytes. All flash
segments verified on COM32 and live startup telemetry was received for this upload.
A short device check reached 48 dots at 60 FPS in the mature Grand spiral windows
and confirmed a geometry-preserving wake. Transition windows were slower, down
to 54 FPS. IMU errors remained zero and heap was 59,364 bytes. Live tilt,
automatic three-second screensavers and automatic overlays were restored, and
Grand spiral was selected. Logs: `build/device-screensavers/grand-spiral-*.log`.

### Giant star, traveling waves, and continuous scenes, 2026-11-27

**Giant star** keeps the `constellation` ID and uses 40 dots along one large
five-point outline, with 94px outer tips and 40px inner vertices. **Traveling
breakers** (`breakers`) replaces Deep-water swell: three lines of 15 dots move
left to right, rise into crests, collapse and fade at the right edge, then
recycle invisibly at the left. Both keep each dot's existing shape.

Every qualified three-second rest activation now randomly selects one of the
fourteen scenes. That scene keeps playing until movement wakes the fluid;
there is no 16-second scene rotation. Random choices may repeat. Serial `z`
still advances scenes for manual inspection. The browser follows the same
rest behavior, while cards and **Start selected effect** inspect a chosen scene.

Bounded phase clocks and transition ages retain motion precision during long
playback. Clock work is shared once per frame, with no per-dot double-precision
trigonometry or allocations. The build uses 463,294 flash bytes and 282,672
static RAM bytes, an increase of 48 static RAM bytes from the preceding build.

Native controller checks cover all fourteen scenes, seeded random selection,
rotation continuity, and eight simulated hours of Traveling breakers followed
by visible travel and invisible recycling. All 560 controller-to-fluid handoffs
and the fresh-sample rest tests passed. Browser validation passed 16 preview,
nine fluid, and 41 UI checks with zero browser errors. Current screenshots are
`build/screensaver-preview/giant-star-preview.png` and
`build/screensaver-preview/traveling-breakers-preview.png`.

All four flash segments verified on COM32, and application telemetry resumed
after the upload reset. Each new scene remained selected for a 21-second device
check, then handed its current dots back to fluid. Mature Giant star windows
measured 59.9-60 FPS at 40 dots; Traveling breakers measured 60 FPS at 45 dots.
Transition windows were slower, around 57.5-59 FPS. IMU errors stayed at zero
and free heap settled at 59,316 bytes. Two subsequent real rest checks entered
Spiral garden and Soft architecture exactly three seconds after rearming.
Live IMU, automatic rest entry, and automatic overlays were restored. This was
a short runtime check, not a sustained performance benchmark. Log:
`build/device-screensavers/endless-scenes-device.log`.

### Fuller dots and nineteen scenes, 2026-11-27

The five reviewed optical designs are now included in firmware: Sliding wheel,
Two-way sphere, Reversible cube, Isometric weave and Spinning pyramid. Their
serial IDs match the preview's `illusion-*` IDs. The removed Context circles,
Interference lattice and Escher braid are absent from both catalogs.

Smaller-dot scenes have fuller targets, without changing their paths or counts:

| Scene | Visual radius change |
| --- | --- |
| Sliding wheel | 3.2 to 5.0px |
| Two-way sphere | 3.7 to 5.8px |
| Reversible cube | 3.9 to 6.0px |
| Spinning pyramid | 4.6 to 6.6px |
| Isometric weave side strips | 5.6 to 7.0px; main rails remain 7.8px |
| Spiral garden | Add 2.2px |
| Through the looking glass | Perspective scale 1.6 to 2.4; minimum 2 to 3.4px, maximum 22px |
| Ocean rollers | Add 2.0px |
| Traveling breakers | Add 1.5px |
| Ripple tide | Add 2.5px |
| Breathing constellation | Add 1.8px |
| Kaleidoscope bloom | Add 1.5px |
| Cosmic equalizer | Add 1.0px |

Optical geometry tables occupy 4,364 bytes in `.flash.rodata`. The controller
adds one cached projection per frame, avoiding per-dot optical trigonometry,
heap allocation and depth sorting. Controller size increased by 24 bytes to
14,496 bytes; simulation buffers are unchanged. The full build uses 468,622
flash bytes and 282,696 static RAM bytes.

All nineteen controller scenes passed bounds, shape/color retention, seeded
selection and continuous-playback checks. All 760 native fluid handoffs passed.
Optical C++/browser comparisons across 1,388 point snapshots differed by at
most 0.0074px. The enlarged browser designs passed 20 preview checks and 78 UI
checks with zero browser errors; all five optical scenes were inspected at 240px.

All four flash segments verified on COM32. The automatic restart did not resume
application telemetry during this upload; a USB reconnect was requested before
live rendering measurements. After that reconnect the owner reported a blank
screen. A ROM inspection with no reset or flash writes succeeded: reset reason
was power-on, GPIO_STRAP was 0x20 (GPIO0 sampled low), and the forced-download
bit was clear. This establishes that the board was serving the downloader,
not running the scene code; it does not establish why the boot pin sampled low.
Evidence: `build/device-screensavers/juicy-reconnect-boot-state.log`.
The owner then tried RESET and another USB reconnect, with the display still
blank. A second no-reset inspection found the same boot state. Independent
ROM MD5 verification matched all four stored segments to the current build
(`juicy-independent-flash-verification.log`); no reflashing was performed.
GPIO0 used the digital input route with its input and pull-up enabled, output
disabled, and pad hold disabled. Eight input samples were low. This narrows
the boot investigation but does not identify a short, faulty button, or other
electrical cause (`juicy-boot-pad-routing.log`, `juicy-boot-pad-input.log`).
The owner also reported a blank display from a charger/power bank without a PC
data connection and declined a bare-board wiring isolation test. Keep the wiring
in place. A software-only diagnostic then transferred the verified second-stage
bootloader into RAM through the ROM protocol. Its first DRAM segment verified,
but the first IRAM segment failed readback verification (519 of 2,804 bytes in
the subsequent capture), so the script refused to execute it. No flash transfer
or bootloader jump occurred. Evidence: `juicy-ram-start-verified.log` and
`juicy-ram-mismatch.log`. The mismatch is a RAM-loading diagnostic result, not
evidence that the already-verified flash contents are corrupt. Startup had not
recovered at that point; the electrical cause of GPIO0 reading low was not
established.

The owner subsequently requested another upload. The unchanged 19-scene build
was rebuilt and all four flash sections verified on COM32. This time application
telemetry resumed after the upload reset, with a working IMU and automatic rest
entry. No wiring change or permanent boot-setting change was made. This verifies
the current running session; it does not establish why earlier cold starts failed
or prove that future power-on startup is reliable.

A roughly 135-second device check exercised nine mature scenes and their serial
wake handoffs into fluid. All nine completed, optical scenes suppressed automatic
collision overlays, and automatic rest entry occurred exactly three seconds after
re-enabling it. Live IMU, automatic rest entry and automatic overlays were restored;
Spinning pyramid was selected at completion. Logs:
`build/device-screensavers/juicy-reupload-startup.log` and
`build/device-screensavers/juicy-scenes-device.log`.

| Mature scene | Dots | Observed FPS |
| --- | --- | --- |
| Spiral garden | 44 | 49 |
| Through the looking glass | 60 | 53.5–54.5 |
| Ocean rollers | 48 | 55 |
| Ripple tide | 48 | 49.5–53 |
| Sliding wheel | 48 | About 60 |
| Two-way sphere | 72 | 47.4–48 |
| Reversible cube | 68 | 60 |
| Isometric weave | 98 | 57.5–58 |
| Spinning pyramid | 61 | 57 |

The enlarged scenes therefore do not all sustain 60 FPS. The heaviest sampled
fluid return was the 98-dot weave, which reached 38 FPS with physics at 132.3 Hz.
The tunnel handoff had the largest sampled solver cost: 7.994 ms average and
18.659 ms maximum per step in its first fluid reporting window. These are short
handoff observations, not measurements of long-term settled-fluid performance.
No crash or IMU error was observed; free heap settled at 59,248 bytes. Physical
display appearance and motion-triggered wake remain for the owner's visual check.

## Tilt Asteroids firmware

Local tuning update, **2026-12-09**: Explode now gives Asteroids a two-second
96px/s boost; Bullet Hell has sparser volleys and a boss every five ordinary
kills; Tetris lateral thresholds are 0.20g engage / 0.16g release. All nine native
arcade suites and the game-button suite passed. The preview models passed 24
Asteroids and 23 Tetris checks; Asteroids also passed 68 browser checks.
`upload-sand.ps1 -BuildOnly` compiled successfully at 1,062,794 bytes flash and
285,224 bytes static RAM (87%, retaining the compiler's low-memory warning).
This update was **not uploaded**; hardware feel and runtime remain untested.

The native game follows the [reviewed browser concept](../previews/asteroids.html):
the ship stays at screen center, turns toward tilt and navigates through an
endless field. Rocks retain their positions relative to the world as the camera
moves. New rocks spawn beyond the forward edge; rocks that have passed fully out
of view are retired instead of wrapping. Large rocks split into two medium rocks,
then two small rocks, with scores of 20, 50 and 100. Swept collision checks keep
fast shots from skipping between frames.

### Derelict exploration

The field now includes four simple vector structures: a small relay, a large
station with a winding interior, a long bulkhead with an end gate, and a damaged
wreck with loose cargo. Hulls are permanent. Contact stops inward movement and
lets the ship slide along the wall without losing a life. Bright bars with a
central diamond mark shootable gates; box outlines with an X mark removable cargo.
One shot opens either. Rows of small window lights, inset panels, antennae and
satellite dishes give the structures an industrial deep-space silhouette.
Occasional dark windows and slow light pulses distinguish damaged sections.
These decorative details sit behind the bold hull and gate markings and do not
change the collision layout or narrow the passages.

The decorative follow-up was **uploaded and hash-verified on COM39 on
2026-12-08**. It uses 1,062,978 flash bytes and the same
285,216 static RAM bytes as the preceding uploaded expansion. All three native
Asteroids suites, the Bullet Hell/Tetris renderer suites, 23 browser model checks
and 67 browser UI checks passed. Native 240px art, the station dish close-up,
rotated artwork and the four-design browser gallery were visually reviewed.
All five live checks passed after upload: structures survived bombs, firing
opened a station gate, crossing ten kills summoned a boss, its targets survived
bombs, and fluid/live IMU control resumed. IMU errors remained zero; free heap
stayed at 43,112 bytes with a 22,516-byte largest block. Live gravity mode 0 and
the original enabled automatic screensaver setting were restored. GPIO8 LCD
reset and the disabled onboard RGB LED remain in use.
The build, upload/reset logs, verified status and device evidence are in
`build/structure-details/`; preview images are in `build/asteroids-preview/`.
Firmware SHA-256:
`92FA172EAE8C9D529D5D76588E13819810822704E4E94330D97E4EAC609C4854`.

Structures stay fixed in world space, including opened gates while the structure
remains nearby. They appear beyond the viewport as the ship explores, retire
far behind it, and rebase together with the rocks during long flights. New rocks
avoid their interiors and existing rocks stop at their walls. The normal field
still has splitting asteroids. Explode clears visible rocks, leaving all
structures, gates and cargo intact. There is no permanent on-screen score or
lives HUD in Asteroids; transient game-over and sensor-loss indications remain.

The standalone browser has quick layout choices outside the round display for
reviewing each design. Manual fire is the default; optional auto-fire and a
practice shield remain preview conveniences.

### Bosses and derelicts upload, 2026-12-08

Uploaded and hash-verified on COM39, ESP32-S3 MAC `98:c3:77:63:aa:08`.
The image uses 1,061,630 flash bytes and 285,216 static RAM bytes: 200 more static
RAM bytes than the preceding control-tuning build. GPIO8 LCD reset, the disabled
RGB LED, calibration, game controls and screensaver-only shutdown policy remain.

All nine native arcade suites and the separate button-action suite passed.
The final Bullet Hell suite has 17 checks, including a complete five-stage
encounter defeated through ordinary smoothed tilt and manual shots. Asteroids
passed 18 native game checks, 23 browser model checks and 65 browser UI checks;
the actual-native Bullet Hell browser passed 18 UI checks. Native-size designs
and desktop/mobile preview screenshots were visually reviewed.

Five live checks verified static structures surviving bombs, a station gate
opening when fired at from wall contact, the first boss appearing after crossing
ten ordinary kills, its targets surviving repeated bombs, and a clean return to
fluid/live IMU control. Asteroids reported 59.5–60 FPS and the first boss entry
reported 60 FPS. Free heap remained 43,112 bytes and IMU errors stayed at zero.
Live gravity mode 0 and the original enabled automatic screensaver setting were
restored. This device smoke check covers the first boss entry; all five stages
were exercised by the native simulation and browser renderer.

Evidence: `build/space-expansion/` (binary, build/upload/reset logs and device
summary), `build/bullethell-bosses/`, and `build/asteroids-preview/`.
Firmware SHA-256:
`1FEF1C83A254407047FC8E1121C5B16BCA85CFFD84D7F547AAB5A107AC5CBE39`.

### Entry and controls

Earlier control-tuning checkpoint: the calmer Asteroids tuning, Tetris shake-pause removal and rotate/drop buttons,
and Bullet Hell enemy-only bomb below were uploaded and hash-verified on
**COM39 on 2026-12-08**. GPIO8 LCD reset and RGB-off settings are retained.
The combined build passed at 1,051,482 flash bytes and 285,016 static RAM bytes.
The gameplay tuning passed all nine native arcade suites and the game-button
suite; the subsequent bomb change passed the affected engine, renderer, arcade
arena and button-action suites. The latest Tetris button change passed the
native button-action and motion-input suites, 22 browser model checks and 34 UI
checks. Asteroids passed 17 browser model checks and 55 UI checks. After USB was
reconnected, all 14 live control checks passed: 48px/s Asteroids travel in both
tested directions, manual shooting, Bullet Hell position/boost/fire/bomb, Tetris
fall-rate endpoints, Randomize rotation and Explode hard-drop, and live sensor
control in all three games. IMU errors stayed at zero. Live gravity mode 0 and
the original enabled automatic screensaver setting were restored. The compiled
image, upload/reset logs and device summary are in `build/game-feel/`; browser
evidence is in `build/asteroids-preview/` and `build/tetris-preview/`.

- Each ordinary population-randomize action outside any game or clip independently
  selects approximately 10% Asteroids, 10% Bullet Hell, 10% Rickroll, 5% Tetris, and 65% fluid.
  The [silent Rickroll](RICKROLL.md) plays for three seconds and resumes retained
  fluid; Randomize skips it. One draw uses disjoint ranges. This is not a fixed tenth-press
  schedule, and the normal fluid morph combination does not make a game roll.
- Tilt direction aims; tilt strength controls speed. A quiet level zone removes
  small physical input, and releasing tilt eases travel to a stop. Tilt never
  automatically fires in the firmware. Maximum travel is **48px/s**, down from
  106.4px/s (about 55% slower). The radial center zone engages at **0.22g**
  (about 12.7 degrees from flat) and releases at **0.18g** (about 10.4 degrees).
  Small changes between these boundaries retain the current moving/stopped
  state. Heading stays still while stopped. Full speed remains at 0.65g, with
  a gentle power-1.2 ramp from the release boundary. Initial movement is about
  2.5px/s at the engage threshold. Response remains 12/s and braking 18/s:
  returning to center from full speed travels less than 2.5 more pixels,
  drops below 0.6px/s within 250ms, and stops completely within 500ms.
- Press Explode, GPIO10, for a two-second speed boost to **96px/s**, twice the
  normal maximum. It follows the retained heading even at neutral tilt; tilt
  still steers during the boost. Speed eases back to the normal tilt-controlled
  rate when it expires. A fresh press refreshes the two seconds without stacking
  speed or duration; holding Explode does not repeat it. Rocks and structures
  remain in play, and the boost does not grant protection from collisions.
  Firmware flights start with one ship and 2.4 seconds of entry protection.
  The first damaging collision immediately runs the Randomize exit path and
  creates a new fluid scene; there is no post-game-over button retry.
- Randomize, GPIO11, during Asteroids supplies a 220 ms fire pulse; keep it held
  to continue firing. A press while Explode is held also fires. Neither action
  exits the game. The first damaging collision remains the normal end of the flight.
- The game is exempt from the three-second rest screensaver. Rest detection is
  rearmed on return to fluid. Shake and tilt do not trigger the old 750ms sensor
  recovery pause. Like Bullet Hell and Tetris, Asteroids accepts each fresh sensor command
  immediately and retains steering through isolated rejected packets. Only an
  offline/unready sensor or more than 150ms without accepted data pauses play;
  the next valid sample resumes immediately. There is no game shake action.

Historical checkpoint: the faster-flight / wider-Tetris-center build was flash-verified on COM39 on
2026-12-08: 1,047,234 bytes flash and 284,816 bytes static RAM. All nine native
arcade suites passed, including uninterrupted Asteroids simulation through
synthetic rapid tilt and isolated rejected samples. Asteroids passed 13 browser
model checks and 49 UI checks; Tetris passed 22 model checks and 32 UI checks.
Installed-device checks measured 106.4px/s in both tested flight directions,
with `paused=0`, manual-only firing and 43–44 FPS. This fits the existing busy
Asteroids rendering range; the earlier 50 FPS check was specific to Bullet Hell.
Tetris's reversed drop boost measured 3.75 versus 1.25 rows/second, at 59–60 FPS.
IMU errors stayed at zero and live input/automatic screensavers were restored.
Evidence: `build/asteroids-response/`.

Serial controls support inspection without repeated randomization: uppercase
**A** enters or restarts Asteroids; **q** or **w** returns to the preserved fluid;
**n** supplies the same fire pulse as GPIO11. In the game, **r** restarts
the current flight,
**e** triggers the speed boost, and the existing **0..4/d** controls select
live or test tilt. The standalone browser retains three lives, a game-over screen
and retry controls. Its permanent practice shield and demo button are separate
preview conveniences. Firmware Asteroids is a play mode, outside the twenty-five-scene
screensaver catalog.

### State, rendering and memory

The game uses a fixed 120 Hz simulation step with bounded arrays: at most 64 rocks,
32 shots, 96 debris particles and six structures. Structure outlines are shared
read-only presets; each live structure stores its position, orientation and opened
gate/cargo bits. The browser allows 120 debris particles;
that difference is cosmetic. Native world coordinates periodically rebase to
keep local floating-point precision during long flights.

Game state lives on the input/physics core. Its immutable 2,672-byte render
snapshot has a separate payload in the existing one-frame mailbox, preserving
the fluid particles and their retained visual attributes while the game runs.
Returning with serial q/w resumes those stored particles; Randomize deliberately
creates the next fluid population.

Antialiased vector strokes use the existing FluidRaster byte buffers and dirty
pixel transfers, with a fixed dark backdrop and no permanent Asteroids HUD.
No additional raster framebuffers are allocated. Mode changes invalidate the
full display so fluid gradients and game lines cannot leave stale pixels behind.
The LCD drawing snapshot is allocated once at startup to relieve static DRAM;
allocation and task creation are checked, with single-task rendering as the
fallback. The LCD task remains the sole display/SPI owner when it is running.

### Native checks

Run the native suites with:

    .\tests\run-asteroids-native.ps1

The game suite checks centered navigation, input strength and braking, persistent
rock identity, offscreen forward spawning, retirement without wrapping, manual
and automatic fire, swept hits, splitting, score, lives, restart, deterministic
replay and origin rebasing. A ten-minute simulated flight stays finite and
bounded. The mode-policy suite checks the probability threshold, guaranteed
game exit, physical tilt mapping and randomize behavior.

Renderer checks reconstruct the panel from dirty transfers and compare every
pixel, covering antialias coverage, subpixel movement, circular clipping, rejected
invalid geometry, overwritten unpublished frames, fluid-cache return and 100
game frames. All three native suites pass. These host checks establish behavior
and cleanup; device startup, frame timing and physical display appearance require
the separate build/upload and runtime checks.

### Upload and device check, 2026-11-27

The following measurements describe the Asteroids-only, three-life firmware
before the second arcade mode and automatic one-hit return were added.

The build uses 490,966 flash bytes and 284,144 static RAM bytes. All four flash
segments verified on COM32, and application telemetry resumed automatically
after the upload reset. This verifies this startup, without establishing the
cause of the board's earlier intermittent boot failures.

The 37-second device check passed live-IMU rest suppression, right/up steering,
rotating test tilt, auto-fire, scoring/life loss, retry, retained-fluid return,
screensaver-to-game handoff, and guaranteed Randomize exit. A separate check
also entered the game through the actual randomize path on its third roll.
That short device sample checks the route, not its frequency: the seeded native
million-roll check yielded 100,199 entries, or 10.020%.

Observed game telemetry was 39-60 FPS across these scenes, with level flight
around 60 FPS. An earlier straight-flight sample reached 47.4-60.5 FPS. Game
updates averaged 86-260 microseconds per 240 Hz outer tick, including the ticks
that only accumulate time toward the 120 Hz simulation step; the largest sampled
update was 802 microseconds. Rendering is the larger cost: moving-flight windows
averaged about 15-25 milliseconds per frame. Full repaints at mode boundaries
can produce a longer single frame. These are short observations, not a sustained
performance guarantee.

Free heap remained 44,228 bytes throughout the main device check, IMU errors
remained zero, and no crash was observed. Live IMU and automatic screensavers
were restored, with a fresh three-life game left active for the owner's physical
display and tilt check. Native tests also passed for existing fluid rendering,
render-buffer cleanup, pendant button handling and rest detection.

Repeat the runtime check after an upload with:

    python tests/check-asteroids-device.py --port COM32

Evidence is under `build/asteroids-device/`: `startup.log`, `first-flight.log`,
`device-check.log`, `device-check-summary.json`, and `randomize-entry.log`.
The pre-game firmware binaries are retained in
`build/checkpoints/before-asteroids-19-scenes/`.

## Bullet Hell firmware

This second arcade mode uses the same pale vector outlines and dark backdrop as
Asteroids. On the assembled device, game up points toward the panel's left edge:
the whole scene and its controls rotate 90 degrees counterclockwise. Three enemy
silhouettes enter from the left and fire broad fans, aimed
spreads, slow radial bursts, and sparse curtains with a gap. Waves grow gradually
busier. Enemy bullets are round points; the player's leftward shots are short
streaks. Score and one life icon sit near the left edge, clear of the player's path.

### Evolving bosses

Every five ordinary enemy kills earns a boss encounter. The first boss has one
stage, the second two, and so on until five stages at twenty-five kills; later bosses
keep five stages. Bomb kills count toward the threshold. Boss defeats do not
count as ordinary kills, and crossing more than one threshold queues encounters
without skipping one. Ordinary waves pause during a boss encounter; enemies
and projectiles already present remain in play.

Bright circular reactors are the targets; the plated hull is armored. Destroy
every exposed reactor to trigger the next transformation. Stage pips above the
hull show progress, target bars show health, and a short flashing transformation
gives the new form time to appear before it takes damage. Forms grow from a
single reactor to winged and crowned hulls with two or three targets. Attack
patterns progress through fans, aimed bursts, rotating rings and moving-gap
curtains. Regular enemies and bosses now fire roughly half as many bullets per
volley with longer pauses between attacks. The final form alternates sparse
rings and multi-cannon volleys.

Explode still destroys ordinary enemies only: the boss, its targets, all hostile
bullets and player shots survive the bomb. Existing direct tilt positioning,
25ms smoothing, forward boost and manual firing are preserved. The native browser
preview includes buttons for one- through five-stage encounters and individual
form review; those shortcuts are desktop-only.

### Position and tilt controls

The ship rests in the right quarter of the display. Its neutral center is
approximately `(199.5, 119.5)` in panel pixels. Panel up/down tilt selects position
on the right arc limited to plus or minus 1.15 radians, about 66 degrees.
At neutral depth the ship can travel about 146 pixels vertically, up from
97 pixels (51% wider). The full span is
about 117 pixels while advancing and 194 pixels while retreating. Position
follows the tilt-selected angle and radius through a short 25ms exponential
filter, reducing stationary jitter while retaining direct position control.
There is no velocity integration or additional deadband; the entire banked
hull stays inside the circular wall. The existing sensor noise filter remains.

- Tilt toward panel left moves the ship inward slightly, from radius 80 toward
  64. With no lateral tilt its forward limit is approximately
  `(183.5, 119.5)`, still on the right of the screen.
- Tilt toward panel right moves outward toward radius 106, close to the right boundary
  while keeping the ship's body inside the round viewport. Backward tilt does
  not automatically fire.
- Lateral and forward/backward controls are independent. Tilt only moves the
  ship and controls travel boost; firing requires Randomize. Each physical input axis has a 0.10g quiet zone
  and reaches full input at 0.65g. Level input returns to the neutral position.
- Forward tilt toward panel left also increases incoming enemy, hostile-bullet
  and star-scrolling travel smoothly from 1x to 1.8x. Returning to level removes
  the boost; backward tilt leaves normal travel speed. Player shots, fire/spawn
  timers, shield duration and input sampling remain on real time.
- Press Explode, GPIO10, for a screen-clearing bomb: visible enemies are destroyed
  with their normal score. **Enemy bullets remain in play**, including incoming
  edge shots, and can still hit the ship. Player shots, projectile positions,
  velocities/lifetimes, and the current shield time are unchanged. Each press
  bombs once; holding it does not repeat. This enemy-only bomb revision was
  uploaded with the calmer Asteroids/Tetris changes on 2026-12-08.
  Native checks preserve both on-screen and incoming hostile bullets byte for
  byte, preserve player shots, handle a full bullet pool and repeated bombs,
  and verify that surviving bullets can still end the run immediately after a
  bomb. Engine, renderer, shared-arena and debounced-button checks passed.
  The firmware uses one ship; its first damaging hit returns to a new fluid scene.
- Press Randomize, GPIO11, for a 220 ms fire pulse, or hold it to keep firing,
  including while Explode is held. It cannot skip the game. Subsequent ordinary fluid randomizations
  retain the 10% Asteroids / 10% Bullet Hell / 10% Rickroll / 5% Tetris / 65% fluid selection.

The ship's small bright center marks its forgiving collision core. Each flight
starts with 2.4 seconds of protection. After that shield expires, the first
damaging collision runs the natural game-over exit. It creates a
new fluid population without selecting another game, and there is no persistent
game-over screen or post-game-over primary-button retry.
Bullet Hell holds the last accepted steering through brief rejected sensor packets
or gaps up to 150ms. It pauses only for an offline/unready sensor or a longer
loss of accepted readings, and resumes on the next fresh valid sample. It no
longer uses the fluid shake detector's 750ms clean-stream recovery to pause play.
Automatic rest screensavers remain disabled during play.

Shake evasion and its recharge bar have been removed. Rapid accepted motion
immediately updates the position command, without a transient steering hold.
It grants no extra protection, clears no bullets and cannot trigger a special
move. Randomize still fires and Explode still supplies the full-screen bomb.
The launch shield and normal collision rules remain unchanged.

Native checks cover one-tick positioning, immediate reversals, history and
time-step independence, no settling drift, rapid sensor motion and stale-input
recovery. Repeat the installed-device checks with
`python tests/check-direct-game-controls-device.py --port COM39`.

The light-smoothing/forward-boost build with both Tetris buttons rotating was
flash-verified on COM39 on 2026-12-08: 1,047,286 bytes flash, 284,816 bytes static
RAM. All nine native arcade suites and the button-action suite passed, plus
22 Tetris browser model checks and 32 UI checks. Device telemetry confirmed
Bullet Hell's 1.80x forward boost versus 1.00x in the other directions, retained
manual fire/bomb, and both Tetris button actions rotating with zero drop score.
The newly reversed Tetris direction reported 3.75 rows/second toward panel left
and 1.25 toward panel right. No IMU errors or runtime faults occurred; live input
and automatic savers were restored. Evidence: `build/screen-diagnosis/game-update/`.
These serial checks do not establish visual recovery of the reported blank LCD.

The direct-control / proportional-fall build was flash-verified on COM39 on
2026-12-08: 1,046,930 bytes flash and 284,816 bytes static RAM. All nine native
arcade suites, the game-button suite, 22 Tetris browser model checks and 30
browser UI checks passed. Installed-device checks confirmed all four mounted
Bullet Hell positions, manual fire and bomb, live IMU control, Tetris's normal
and boosted fall rates, and retained rotate/hard-drop buttons. IMU errors stayed
at zero. Live input and automatic screensavers were restored; evidence is in
`build/direct-game-controls/`.

Uppercase serial **B** enters or restarts Bullet Hell; **A** selects Asteroids.
Within either game **r** restarts that game, **e** boosts in Asteroids or bombs in Bullet Hell,
and **q/w** remains an explicit diagnostic exit to retained fluid. **n**
matches GPIO11's fire pulse. The existing **0..4/d** inputs select live or test
tilt. The former **U** shake-action diagnostic has been removed.

Manual shooting and bombs were flash-verified on COM39 on 2026-12-08. The build
uses 1,026,614 bytes of flash and 284,488 bytes of static RAM. All eight native
arcade suites and the button-action suite passed. Live fixed-tilt checks produced
zero shots before Randomize, fired on its pulse, and stopped after it expired.
The first Asteroids bomb removed twelve visible rocks while retaining five
distant rocks; the Bullet Hell bomb cleared both current threats. Both games
stayed active. Tetris rotate/hard-drop also passed, IMU errors stayed at zero,
and live input plus automatic screensavers were restored. Evidence is under
`build/manual-shooters/`; repeat with
`python tests/check-manual-shooters-device.py --port COM39`.

The [Bullet Hell browser preview](../previews/bullethell/README.md) runs the actual
C++ game and 240px renderer locally. Start it with
`python previews/bullethell/serve.py` and open `http://127.0.0.1:8768` to test the
wider arc with arrows/WASD, dragging, or the tilt sliders. Its practice shield
starts enabled so the full movement range can be explored. This preview does
not connect to the pendant. The separate [Asteroids preview](../previews/asteroids.html)
remains available.

### Shared memory and rendering

All three games are mutually exclusive and use one fixed game-state arena. Starting
one constructs that engine in the arena; exiting destroys it without allocating
or freeing memory during play. The larger Asteroids state determines capacity.
With bosses and derelicts, Bullet Hell state occupies 3,916 bytes within the
6,680-byte Asteroids game storage (6,688 bytes including the arena mode tag).
Its render snapshot is 1,476 bytes and shares the 2,672-byte
Asteroids snapshot union in every render-mailbox copy. The copied mode tag tells
the LCD which payload to read. Retained fluid dots remain outside that union.

Bullet Hell uses fixed arrays capped at 12 enemies, 96 enemy bullets, 24 player
shots, 32 debris particles and one boss with up to three targets, with a 120 Hz
simulation step. It reuses the
existing FluidRaster buffers, vector primitives, palette and dirty transfers;
there is no additional raster framebuffer. The existing startup allocation of
the LCD snapshot and its checked synchronous fallback remain in place.

Renderer checks passed antialias coverage, circular clipping, bounded counts,
invalid geometry, dirty-panel reconstruction, discarded snapshots, and 120
Asteroids/Bullet Hell/fluid transitions. Shared-arena and gameplay checks run via:

    .\tests\run-arcade-native.ps1

### Combined build and device check, 2026-11-27

These measurements describe the earlier three-life build, before automatic
return to fluid on the first damaging hit.

The combined firmware uses 492,838 flash bytes and 284,152 static RAM bytes:
only 8 more static RAM bytes than the Asteroids-only build. The shared arena
including its mode tag is 6,568 bytes. Render snapshots and raster storage did
not grow. All six native arcade suites passed, including eight Bullet Hell
gameplay checks, a ten-minute bounded flight, 1,000 allocation-free mode switches,
and a million random selections yielding 10.020% Asteroids, 10.001% Bullet Hell,
and 79.979% fluid.

All four flash segments verified on COM32 and application telemetry resumed
automatically. The 48.84-second device check passed live-IMU rest suppression,
left/right arc positions, forward advance and shooting, backward rim position
without auto-fire, enemy patterns, score/life changes, retry, switching both ways
between games, Randomize exit, and screensaver-to-game handoff.

Steady directional and moving-pattern samples held 60 FPS. Across the main
Bullet Hell check, including mode transitions, reporting windows ranged from
58.5 to 60 FPS. A prior check that deliberately held still without firing reached
49 enemy bullets and a game over, with a 55.9 FPS reporting window. That first
test lost all lives before its next position assertion; the checker was changed
to begin each isolated direction check with a fresh flight, without changing
or reflashing firmware. These short checks do not establish worst-case FPS at
the full 96-bullet cap.

Game update averages were 39-135 microseconds per 240 Hz outer tick in the main
check; alternate ticks accumulate time toward the 120 Hz simulation step.
The largest sampled update was 419 microseconds. Free heap was 44,176-44,220
bytes and IMU errors stayed at zero. No crash was observed. Live IMU and the
original automatic-screensaver setting were restored; a fresh three-life Bullet
Hell game was left active. Physical display appearance and tilt feel remain
for the owner's review.

Repeat the device check with:

    python tests/check-bullethell-device.py --port COM32

Evidence: `build/bullethell-device/device-check.log`, `device-check-summary.json`,
and the retained `first-device-check.log`; native suite logs are under
`build/arcade-native/`. The preceding verified Asteroids firmware is backed up
in `build/checkpoints/before-bullethell/`.

## One-hit arcade return, 2026-11-28

Both firmware arcade modes now begin with one life. Entry protection remains
2.4 seconds, so touching an enemy during that shield does not end the flight.
The first damaging hit after protection ends immediately invokes the same
population-randomize function as the Randomize button while a game is active.
That path exits the game and creates a fresh fluid scene. It does not roll the
10% Asteroids / 10% Bullet Hell / 80% fluid selection during the exit; that draw
belongs to the next ordinary Randomize while outside a game.

The primary button continues to fire during play. Serial **r** can restart an
active flight, and **A/B** can directly start either game for inspection. The
firmware does not wait on a game-over screen or offer a post-hit button retry.
Rest detection rearms after the fluid return. The standalone Asteroids browser
preview retains its three-life rules and retry screen, and native engine tests
may still construct three-life sessions explicitly or through the default start
argument; the firmware arcade arena selects one life.

This changes the completion behavior of each game while retaining the shared
arena, snapshots, raster buffers, movement controls and render style. All six
native arcade suites passed, including actual first-hit collision checks through
the one-life arena for both games. The original standalone three-life engine
regressions also pass.

The firmware was uploaded to COM32 with all four flash segments verified and
application telemetry restored automatically. A 23.46-second device check saw
natural first hits at 2.984 seconds in Asteroids and 7.918 seconds in Bullet Hell.
Each emitted one first-hit event and one Randomize exit, consumed its only life,
and remained in newly randomized fluid for two reporting intervals. No game-over
telemetry or new game entry followed either hit. Live IMU and automatic rest
screensavers were restored. IMU errors stayed at zero and no crash was observed.

| Memory measure | Current value |
| --- | --- |
| Compiler-reported program storage | 493,270 of 1,310,720 bytes; 817,450 bytes (62.37%) remain |
| Compiler-reported static RAM | 284,152 bytes, unchanged from the preceding build |
| Free runtime heap during device check | 44,220 bytes |
| Minimum free heap since boot at check time | 44,220 bytes |
| Largest single free heap block | 22,516 bytes |
| Remaining static linker region | 4,104 bytes |
| Free enabled PSRAM | 0 bytes; PSRAM is disabled in this build |

The flash figure is the current application partition, not the entire 4 MiB
flash chip. The default layout reserves other flash regions for a second app
slot, filesystem and settings. Static linker space and runtime heap are different
limits and are not additive. Although the Arduino summary subtracts static RAM
from a 327,680-byte budget and reports 43,528 bytes remaining, the actual static
DRAM region shares address space with IRAM: this build's `_heap_low_start` is
`0x3fcda6f8`, and the region ends at `0x3fcdb700`, leaving 4,104 bytes before the
static link limit. Larger new globals therefore require memory reuse or a checked
allocation from the runtime heap. Existing game storage remains shared.

Use the current one-hit device check:

    python tests/check-first-hit-device.py --port COM32

The earlier `check-asteroids-device.py` and `check-bullethell-device.py` workflows
describe the historical three-life firmware; their full gameplay sequences are
not the current one-hit acceptance check. The new script reuses their serial
monitor helper without running those sequences. Evidence is in
`build/one-hit-device/startup.log`, `device-check.log`, and
`device-check-summary.json`. `MEMORY` telemetry now reports free, minimum and
largest-block heap sizes alongside the existing performance reports.

### Wider Bullet Hell movement arc, 2026-11-30

The lateral limit increased from +/-0.65 to +/-1.15 radians. Neutral-depth
travel increased from approximately 97px to 146px (51% wider), with the same
forward/backward radii, smoothing, firing controls, and one-hit exit behavior.
All six native arcade suites passed, including full-hull circular bounds
through 150 simulated seconds of two-axis movement and a ten-minute game run.

The new native-backed local browser preview passed 19 checks with no browser
errors. It covered both lateral limits at all three depths, diagonal forward
firing, keyboard and pointer release, pause, restart, actual-size rendering,
and 320px/390px mobile layouts. Screenshots and reports are in
`build/bullethell-preview/`.

Uploaded to COM32 with all four flash segments hash-verified and application
telemetry restored automatically. Live checks measured ship positions
`(-73.0, 32.7)` and `(73.0, 32.7)` at the lateral limits, confirmed forward
firing at `(0, 64)` and retreat to `(0, 106)`, and observed the first damaging
hit returning to fluid. Live IMU input and automatic screensavers were restored.
No IMU errors or crashes were observed; game telemetry reported 58.4-60.5 fps.
Program storage remains 493,270 bytes and static RAM remains 284,152 bytes.
Evidence: `build/bullethell-preview/device-range.log` and
`device-range-summary.json`; the preceding sources are saved in
`build/checkpoints/before-bullethell-wider-arc/`.


## Asteroids Tetris firmware

The [Tetris preview](../previews/tetris.html) adds falling cargo blocks to the same
pale vector space as Asteroids and Safecracker. The native mode uses an 8-column,
10-row board with 20-pixel cells, doubling the original block size. Plain mint and
off-white square outlines fill the round display; their outer corners gently
crop into the circle. There are no drawn board walls, grid, ship, or small HUD.
Only sparse stars, a faint landing ghost and brief row-clear flashes remain;
pause/game-over labels are larger. All cell centers stay inside the visible circle.

Seven tetrominoes shuffle in seven-piece bags. Clockwise rotation with wall kicks,
score and increasing speed retain their existing rules. Each piece has a
0.35-second lock delay and at most eight movement/rotation lock resets.

An ordinary Randomize uses one draw for 10% Asteroids, 10% Bullet Hell,
10% Rickroll, 5% Tetris and 65% fluid. Tetris uses the interval immediately after
Rickroll, preserving the other special-case odds. During Tetris, Randomize rotates
the current piece and Explode instantly drops and locks it at the landing guide.
Neither button rerolls the game. Stacking beyond
the top returns to a new fluid scene without another entry roll.
Serial **T** enters directly, **r** restarts, **n** rotates and **e** hard-drops,
and **q/w** returns to retained fluid.

The device playfield rotates 90 degrees counterclockwise, so blocks fall from
panel left to right. Tilt toward panel up/down to move across the playfield.
Lateral input uses calibrated gravity directly: movement engages at 0.20g
(about 11.5 degrees from flat) and stops at or below 0.16g (about 9.2 degrees).
This doubled center region makes it easier to hold the selected column while falling.
Engaging or reversing takes one immediate step; held tilt then repeats at a
linear 1.5 to 6 cells per second between 0.20g and 0.75g, capped at 6.
There is no delayed speed jump or acceleration from holding an angle. A fresh
Randomize press rotates clockwise. A fresh Explode press hard-drops and locks
the piece immediately, awarding two points per dropped cell. Holding or
releasing either button does not repeat its action on the following piece.
Tilt toward panel left gradually boosts falling, with a 0.07g deadzone
and linear increase through 0.65g. At level 1 this ranges from 1.25 to 3.75
rows/second. The maximum boost is three times the natural level rate, capped at
8 rows/second without reducing faster natural levels. Tilt toward panel right
keeps the normal fall rate. Fractional-row accumulation prevents stored time
from releasing as a sudden burst when tilt changes. The old 22.2 rows/second
tilt soft-drop is removed; instant drop is now exclusively on Explode. Level lateral
tilt retains the current column. Calibration and the larger lateral deadzone
suppress sensor noise.
Screensavers remain suspended. Tetris now uses the same accepted-sample gate
as the shooters, keeping raw mounted g for its existing center zone and fall
controls. The fluid shake detector's 750ms clean-stream cooldown no longer
pauses Tetris or blocks the rotation/drop buttons. Accepted shake-like motion is
processed immediately, and gaps/rejected packets up to 150ms retain the last
accepted command. Offline/unready input or a longer gap still freezes the model;
the first accepted sample resumes play without the old cooldown.

The shake-pause removal and rotate/drop buttons were uploaded on COM39 on
2026-12-08. Native regression checks keep Tetris falling, Randomize rotating,
and Explode hard-dropping through rapid motion and repeated rejected packets
while the old fluid recovery gate remains closed. They also verify immediate
recovery after genuine data loss and preserve the existing raw-g neutral zone.
The Explode hard-drop revision also checks exact landing cells, immediate lock
and successor, drop score, one drop per debounced press, no repeat across holds
or releases, line-clear/pause/dead-state gating, and natural top-out exit.
The preview passed 22 model and 34 UI checks; see `build/tetris-preview/` and
`build/tetris-primary-hard-drop/`. Live serial checks confirmed both button
actions, the existing fall-rate endpoints, and return to live IMU input; see
`build/game-feel/device/`. Shake-like disturbance coverage is from native tests.

The linear response was flashed to COM39 on 2026-12-08. All nine native arcade
suites, the game-button suite, 20 browser model checks and 30 browser UI checks
passed. Five evenly spaced held tilts produced 15/27/38/49/60 repeat moves over
ten seconds. Device telemetry confirmed both mounted lateral directions,
neutral input, 58.9–60 FPS, unchanged rotate/hard-drop actions and zero IMU errors.
`TETRIS` telemetry includes raw lateral `tilt` and signed commanded `rate` in
cells/second (walls can prevent actual movement). Evidence is in
`build/chunky-fish/`; the live device was left in a fresh Tetris game for feel testing.

Clearing one, two, three or four rows earns 100, 300, 500 or 800 points times the
current level. Every eight rows advances a level, up to level 20; gravity falls
from 0.8 seconds per row toward 0.1 seconds. Soft drop adds one point per row.
The browser also offers a hard drop and a demo for review.

The native model is 140 bytes and its copied snapshot is 108 bytes; both fit in
the Asteroids arenas. With derelicts included, the shared game arena is 6,688
bytes and its mailbox payload is 2,672 bytes; Tetris adds no extra storage.
The renderer uses the existing
Asteroids palette and vector raster, with no extra framebuffer or image assets.

Validation: the native arcade suites cover seeded bags, shapes, rotation, repeat,
soft drop, lock delay, four-row clears/compaction, top-out, five minutes of
bounded deterministic replay, zero-allocation mode switching, and dirty-frame
reconstruction through 100 Asteroids/Tetris transitions. The Rickroll policy
suite checks the combined five-outcome draw and exact adjacent boundaries.
Run `.\tests\run-arcade-native.ps1` and `.\tests\run-rickroll-native.ps1`.
These are host checks; the later COM39 control-tuning checkpoint above records
uploaded Tetris button and tilt validation.

The 2026-12-07 enlarged-design build-only check passed: 1,016,238 bytes of flash (77%)
and 284,264 bytes of static RAM (86%), leaving 43,416 bytes. Arduino reports its
low-memory warning at this usage. These compile totals do not establish runtime
free heap, frame rate or physical control feel; no device upload was performed.
