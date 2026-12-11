# SandSimPendant

**Accepted wiring and hardware conclusions:** [FINAL_WIRING.md](FINAL_WIRING.md)
includes the Schottky revision, every resistor and connection, and confirmed
test results and limitations.

A tilt-responsive fluid pendant using an **Aideepen ESP32-S3 Super Mini**, a
standalone **GC9A01 1.28-inch 240 x 240 round display**, a **GY-521 MPU6050**,
and two optional tactile buttons. The replacement comparison board uses **COM36**
(firmware verified; battery operation user-confirmed); the earlier full-system board is **COM32**. Upload
scripts automatically select the connected Espressif serial port when it is unique.

The main firmware now includes the tested one-button LP0701 latch: GPIO5 senses
the button and GPIO6 holds power. The first press starts it; the next fresh
press/release requests OFF. Automatic shutdown requires **60 uninterrupted
seconds in screensaver mode**; waking resets the minute, and active fluid/games
have no uptime cutoff. Power-button debounce remains 2 ms. Standalone manual
and timed shutdown passed by the owner's report; main firmware upload/live USB
checks passed, and display/IMU battery operation was confirmed with both module
VCC inputs supplied from switched Q1 drain. The owner subsequently confirmed all
buttons work with 2 ms debounce and the added Schottky sensing diode (R5 now fed
from ESP 3V3). Exact off-current is unmeasured; the owner elected to stop current
testing. See
[power behavior and battery-test steps](Gravity_Sand/README.md#one-button-battery-power).

The pre-effects baseline is saved as **`pre-effects-2026-11-27`**. See the
[checkpoint notes](CHECKPOINTS.md) for validation results and recovery steps.

The [local fluid and screensaver preview](previews/screensavers.html) explores
mixed-size fluid and twenty-nine screensavers shared with the firmware,
including five optical studies, stars, ocean waves and
psychedelic geometric motion, with
three-second rest activation and immediate fluid handoff. Each rest activation
chooses a random scene that keeps playing until movement wakes it. All shapes work with
every scene; stacking uses squares. Four collision circles occasionally fade in
as an ambient accent outside the optical studies. The smaller-dot scenes now
use fuller shapes, retaining their actual sizes on wake. See the
[preview controls](previews/screensavers/README.md) and
[firmware validation and device measurements](Gravity_Sand/README.md).
The approved [Gyroscope and Torus knot](http://127.0.0.1:8765/previews/screensavers.html#geometry)
are now 20% larger and included in the firmware's random scene selection.
Octahedron, Twin tetrahedra and Dodecahedron were dismissed. The existing
Reversible cube makes a slow, continuous full turn.
The approved [visualizers](http://127.0.0.1:8765/previews/screensavers.html#visualizers)
are Jellyfish rainbow, Magnetic storm, Liquid mirror and Supernova bloom.
Signal glitch was dismissed. The approved [fish screensavers](http://127.0.0.1:8765/previews/screensavers.html#fish)
are Koi triplet, Manta glide, Seahorse waltz and Lanternfish. Silver shoal was
dismissed. The three koi retain the original fish size, with 40 dots each.
Seahorse and Lanternfish now use fewer, larger dots (63 and 65), retaining
their swimming motion and original outline sizes.

The [Tilt Asteroids preview](previews/asteroids.html) is a separate playable browser
study: the ship stays centered, tilt aims and sets flight speed, and an endless
asteroid field scrolls around it without edge wrapping. Explore derelict stations,
roomy interiors and long bulkheads, with rows of window lights, panel details
and satellite dishes. Solid hulls block the ship; marked gates and
loose cargo can be shot open. The round display has no permanent score/lives text.
Drag or use WASD/arrow keys to simulate tilt. Includes splitting rocks, manual
fire, three lives, a browser practice shield, demo flight and actual 240px view.
The firmware includes three native arcade modes. Each ordinary Randomize chooses
approximately **10% Asteroids, 10% Bullet Hell, 10% Rickroll, 5% Tetris, and 65% fluid**.
The [silent Rickroll](Gravity_Sand/RICKROLL.md) plays for three seconds, then
resumes the retained fluid scene; Randomize skips it without another roll.
Asteroids keeps
the ship centered and uses tilt to steer, with a calm 48px/s speed cap,
a wide 0.22g engage / 0.18g release center zone and no shake-recovery pause.
On the assembled device,
Bullet Hell places the ship on the right and fires left: panel up/down tilt
steers along the right arc, tilt left advances, and tilt right retreats.
Ship position follows tilt with a short 25ms smoothing filter to reduce jitter.
Forward tilt also boosts incoming enemies, hostile bullets and scenery up to
1.8 times normal travel speed. Shaking has no special game action.
Enemies enter from the left in the same pale vector style, with fewer hostile
bullets and longer pauses between attacks. Every five ordinary enemy kills
trigger a boss: one stage at five kills, two at ten, up to five stages from
twenty-five onward. Shoot the bright target areas to evolve and defeat it;
ordinary waves pause during the encounter. Tetris also rotates
90 degrees counterclockwise, falling from left to right, with controls rotated
to match. Rickroll follows physical tilt continuously to face the viewer.
Both shooters fire only from Randomize: tap for a short burst or hold to keep
firing. In Asteroids, Explode triggers a two-second speed boost to 96px/s along
the ship's heading; tilt still steers, and a fresh press refreshes the duration.
In Bullet Hell, Explode bombs visible enemies, leaving all bullets and boss
weakpoints in play. Each shooter starts with one ship
and 2.4 seconds of entry protection. The first damaging hit immediately follows
the natural game-over exit path and creates a new fluid scene. In either shooter,
Randomize keeps the game running. In Tetris Randomize rotates the current piece
and Explode hard-drops and locks it. Neither button skips the game; top-out ends it.
The standalone Asteroids browser preview retains its three-life rules. All firmware games
suspend automatic screensavers. Bullet Hell retains steady steering through brief
sensor interruptions, pausing only for a sustained loss or unavailable sensor;
fresh accepted input resumes it immediately.
They share their game-state and snapshot storage, with no additional framebuffers.
Bullet Hell has a [local browser preview](previews/bullethell/README.md) using the
actual C++ game and renderer, including its wider 132-degree movement arc.
See the [Asteroids browser controls](previews/asteroids/README.md),
[Bullet Hell firmware controls](Gravity_Sand/README.md#bullet-hell-firmware), and
[firmware controls and validation](Gravity_Sand/README.md#tilt-asteroids-firmware).

[Orbital Tetris](previews/tetris.html) brings the same pale vector artwork to a
borderless 8-column, 10-row playfield with enlarged blocks. Tilt left/right to
move, press the primary button to rotate, and tilt in the drop direction to gradually increase falling speed. Full
rows clear with a brief pulse; topping
out returns to new fluid without another surprise draw. On the device, Randomize
rotates the current piece and Explode hard-drops and locks it. Lateral tilt has
a wider center deadzone (0.20g to start, 0.16g to stop) and a linear 1.5–6
cells/second response through 0.75g, with no hold acceleration.
Tilt toward panel left gradually boosts falling to at most three times its natural rate,
capped at 8 rows/second unless the level already falls faster; opposite tilt
keeps the natural rate.
The browser preview includes keyboard and touch controls, a landing guide,
a real-model demo, and a 240px view. See the
[Tetris controls and checks](previews/tetris/README.md). The existing
[Safecracker preview](previews/safecracker.html) remains a browser encounter study.
Solving it or timing out automatically starts a different surprise in the same
round display after the ending animation; the gallery follows the same behavior.

Serve both previews from the repository root with
`python -m http.server 8765 --bind 127.0.0.1`, then open
[Tetris](http://127.0.0.1:8765/previews/tetris.html) or
[Safecracker](http://127.0.0.1:8765/previews/safecracker.html).

## Start with the display and IMU test

Wire the modules using the [hardware catalog](HARDWARE.md#project-wiring), then:

```powershell
.\upload-imu.ps1 -BuildOnly
.\upload-imu.ps1
```

The [IMU visualizer](MPU_Visualizer/README.md) starts with an RGB display check,
then shows a moving tilt indicator, accelerometer and gyro readings, and sensor
status. It runs without a serial monitor or buttons attached. See its README
for calibration and controls.

To run the fluid test:

```powershell
.\upload-sand.ps1
```

The [fluid test](Gravity_Sand/README.md) replaces the old grid-based sand with
particles moving continuously in pixel space. It starts with circles covering
about 22% of the screen. GPIO10 triggers a random explosion at 100%-200% of the
previous maximum strength (600-1,200 px/s); the **randomize
button** on GPIO11 aims for **15-35% visible fill**, favoring the lower end.
The target follows `16 + 18*u^2` percent, for a mean of about **22%**. Crowded
bonus rolls have been removed. Coverage counts the visible union after overlap
and circular clipping, then approximately fits size/count once on randomize.
Sizes range from **100-350% of the original 10px baseline** (10-35px
before motion stretch). Preferred sizes are drawn uniformly and fitted to the chosen fill,
with at least five dots to retain every foreground color. Physical radii and
spacing scale with the visuals, which remain twice the physical diameter for
overlap. This calculation adds no work to normal animation frames.
That button also chooses a different visual shape (circle, triangle, square,
or five-point star), one of 24 locked color swatches, and a new moving
gradient effect. Each swatch provides five dot colors and three dark background
hues. Three overlapping soft shapes wander at about 8–18px/s while their
brightness and saturation pulse independently. The Great Wave is the startup
default; serial `p` cycles swatches with a new background, and `g` rerolls only
the background effect. All foreground shapes keep the same round-particle
physics and velocity-based squash/stretch. Each randomization uniformly chooses
a stretch cap from 1x to 3x for the whole population; reciprocal squash preserves
area. Wall impacts briefly squash against the rim and rebound without changing
the circular physics. On boot and every Randomize press, exactly one particle uses a
different shape; all others share the chosen main shape. The main screen has
no IMU indicators, error flashes, or connection text.
Error counts and detailed diagnostics remain available over serial.
Hold Explode (GPIO10), then press Randomize (GPIO11), to morph the current
shapes over 0.6 seconds. The first Explode press still fires immediately;
the held-button combo changes only shape, and releasing the buttons does
nothing. Keep Explode held and tap Randomize as often as you like; each tap
smoothly retargets even an unfinished morph. The odd particle ends distinct. Serial `f` morphs to a different
random shape, and `c` morphs through the fixed shape order.
The onboard RGB LED also follows tilt as a simple color wheel: up is blue,
right green, down yellow, and left red, blending between directions. It fades
off near level and brightens with tilt. Both main sketches reuse the existing
filtered sensor readings, with at most 25 normal LED updates per second and
no trigonometry, square roots, or extra sensor polling for the LED.
Background redraws use an adaptive
tile budget and skip areas hidden by opaque foreground shapes, keeping motion
active under load while reserving drawing time for the particles.
Browse the [24 swatches](Gravity_Sand/assets/color-swatches.svg) or their
[supplied color data](Gravity_Sand/assets/color-swatches.json).
See the [fill probability plot](Gravity_Sand/assets/fluid-size-count.png) and
[button wiring and controls](Gravity_Sand/README.md#controls).
It targets 240 physics updates
and 60 drawing snapshots per second, with the LCD on the second core. These
are scheduling targets; serial telemetry reports the achieved rates.
The earlier 2026-11-22 baseline runs sustained about 60 completed software
frames per second; see the [hardware measurements and current input-health
behavior](Gravity_Sand/README.md#scheduling-and-diagnostics).

## Shared setup

All sketches use raw GPIO numbers from [`shared/BoardConfig.h`](shared/BoardConfig.h).
The reusable driver, calibration, and button debounce code live in `shared`.
Keep that folder beside the sketch folders.

`upload-firmware.ps1` owns the common build/upload settings: **ESP32S3 Dev Module**,
240 MHz, 4 MB flash, DIO, default 4 MB partitions, PSRAM disabled, native USB CDC
enabled, and loop on core 1. It compiles before uploading and uses a watchdog
reset to restart the board. Build intermediates live in
`%LOCALAPPDATA%\SimCircle\build`; logs live in the ignored repository `build` folder.
Close Serial Monitor before uploading. If multiple Espressif boards are connected,
select one explicitly, for example `-Port COM32`. An explicit port is never
silently redirected to a different board. `-BuildOnly` needs no connected board.

Installed dependencies: Arduino CLI, Espressif ESP32 core 3.3.12, Adafruit
GC9A01A, Adafruit GFX, and Adafruit BusIO. No extra IMU library is required.

## Project contents

- [Hardware catalog](HARDWARE.md): current parts, specifications, and wiring.
- [Battery_Blink](Battery_Blink/README.md): separate basic green-LED blink test with GPIO6 power hold.
- [Soft_Latch_Test](Soft_Latch_Test/README.md): separate LP0701 latch test with GPIO6 hold, GPIO5 button sensing, and a one-minute battery timeout.
- [Latch_Bringup](Latch_Bringup/README.md): continuous GPIO6 hold for testing Q2 first, then Q3 sensing without shutdown.
- [Complete wiring diagram](assets/wiring/full-system/README.md): clean PNG, editable SVG, and printable A3 PDF of the accepted circuit, including the Schottky revision.
- [GPIO photo wiring](assets/wiring/full-system/simcircle-photo-wiring.png): wires on the actual ESP32-S3 Super Mini header holes, with rear battery-pad close-up; [two-page PDF](output/pdf/simcircle-photo-wiring.pdf) includes the full circuit.
- [Historical Fritzing latch layout](assets/wiring/fritzing-latch/README.md): older no-diode breadboard project and hole table; use the complete wiring diagram for current connections.
- [MPU_Visualizer](MPU_Visualizer/README.md): screen/IMU diagnostic and calibration.
- [Gravity_Sand](Gravity_Sand/README.md): variable-size fluid firmware, tuning, and controls.
- [ESP32S3_Diagnostics](ESP32S3_Diagnostics/README.md): optional onboard RGB/USB test.
- `shared`: portable board configuration, latch controller, button input, motion, and calibration.
- `tests`: native C++ checks for simulation, rendering, buttons, and motion.

Run the native C++11 checks with `.\tests\run-native-tests.ps1`; see the
[test instructions](Gravity_Sand/README.md#code-and-checks).
