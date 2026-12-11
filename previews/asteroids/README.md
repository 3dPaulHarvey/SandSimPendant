# Tilt Asteroids

A playable Asteroids-inspired study for the pendant's 240 × 240 round screen.
Original vector shapes are drawn in canvas. This separate browser page is the
reference for the native firmware game, which shares its centered ship,
endless field, shooting, splitting and derelict exploration rules. Solid station
hulls, shoot-open diamond gates and fragile cross-braced cargo use geometry
generated directly from the native firmware's preset tables.

Open [the local preview](http://127.0.0.1:8765/previews/asteroids.html). The existing
preview server serves this page too. If it is not running, start it from the
repository root:

    python -m http.server 8765 --bind 127.0.0.1

In VS Code, use **Ctrl+Shift+P → Simple Browser: Show** and paste that URL.
The HTML also works directly from disk, with no network dependencies.

## Play in the browser

- Drag the round screen or tilt pad. The direction points the ship; distance
  from the center controls tilt strength and therefore flight speed.
- Arrow keys or WASD provide full tilt. Release to brake; the heading remains.
- Space or the Fire button fires manually, including while stationary. Automatic
  firing is off by default; the optional Auto-fire preview switch fires while tilted.
- B or Boost gives a two-second burst at 96px/s, twice normal top speed.
  It works from rest along the retained heading; tilt still steers. A fresh press
  refreshes the timer without stacking speed. Rocks and structures stay intact.
- The derelict selector places you at an outpost, labyrinth station, space barrier
  or broken satellite. Fire opens the diamond-marked gates, then tilt through.
  The normal Open space flight encounters these structures as you explore.
- The four-card **Lost fleet** gallery compares the structure designs together.
  Each circle renders at the native 240px design resolution, with small structures
  centered and the giant wall shown at its gateway. Select a card to explore it.
- P or the pause button pauses. Losing window focus pauses and clears held
  controls. New flight restarts. Three collisions end a run, with a short
  protective interval after each hit.
- Practice shield prevents loss of ships. Watch a flight demonstrates steering
  with a shield; dragging or pressing a direction key takes over the same field.
- The 240px view shows the native design resolution. The enlarged view uses
  the same positions and geometry. The round display has no score/lives HUD;
  browser diagnostics remain in the surrounding control panel.

Mouse, touch and keyboard simulate IMU tilt. The page does not read the pendant
or a phone's sensors. No upload or serial connection is needed.

## Native firmware controls

Outside an active game or clip, each ordinary Randomize action independently chooses
approximately 10% Asteroids, 10% Bullet Hell, 10% Rickroll, 5% Tetris and 65% fluid. These are random draws,
not a fixed press schedule. Normal morph-button combinations keep their existing
fluid behavior. This browser page previews Asteroids; the second game is described
in the [Bullet Hell firmware controls](../../Gravity_Sand/README.md#bullet-hell-firmware).

On the pendant, actual tilt sets heading and speed. Randomize fires a pulse, or
sustained shots while held; Explode starts the same two-second speed boost. Native arcade flights
start with one ship and 2.4 seconds of entry protection. The first damaging hit
immediately runs the same exit as Randomize and creates a newly randomized fluid
scene. Game buttons keep the current run active. A natural exit cannot immediately
select another game; the next
ordinary Randomize in fluid makes a new draw from that pool. Serial **r** restarts
the current flight while it is active.

The standalone browser game keeps three lives, its game-over screen and retry
controls. It does not automatically return to fluid after a hit. The pendant
instead returns immediately, so its primary button has no post-game-over retry
action.

The three-second rest screensaver is suspended throughout Asteroids. If live IMU
samples stop being fresh and qualified, the game pauses motion and firing until
input recovers. The browser's manual pause, demo flight and permanent practice
shield are preview controls rather than additional pendant button functions.
See [firmware implementation and validation](../../Gravity_Sand/README.md#tilt-asteroids-firmware)
for native behavior, builds and device measurements.

## Field and movement

The ship's screen position is always (120, 120). The camera moves in world
coordinates while the ship turns toward the tilt vector. The radial stationary
zone engages movement at 0.22g and releases it at 0.18g (about 12.7 and 10.4
degrees from flat). These map to 33.8% and 27.7% of preview tilt, with full scale
representing 0.65g. Separate thresholds prevent chatter near the center.
Thrust rises gently to **48 design pixels per second** during ordinary flight.
Boost temporarily targets **96px/s for two seconds**, then smoothly returns to
the speed requested by tilt. Acceleration response remains 12/s and braking 18/s. Returning
to neutral from full speed travels less than 2.5 additional pixels, drops below
0.6px/s within 250ms, and stops completely within 500ms. Heading remains steady
inside the stationary zone. The ordinary-flight tuning was uploaded on COM39 on 2026-12-08;
live checks confirmed the 48px/s cap in both tested directions. The wider center
zone and braking are covered by native/browser tests and await play-feel feedback.
The two-second boost revision has passed local native/model/browser checks;
it has not been uploaded or tested on the pendant.

Asteroids retain world positions and small independent drift/spin while visible.
Forward travel introduces new rocks beyond the round viewport, in a cone ahead
of the actual travel direction. An asteroid that has been visible is discarded
only after its entire radius clears the viewport plus a small guard margin.
Nothing wraps across an edge. Traveling back after a rock has been discarded
generates fresh terrain rather than remembering an infinite map.

Six compact derelict records bound the explored area. Each record references
one of four vector presets: a small antenna outpost, a larger station with
alternating corridors and two gates, a long bulkhead ending at a gated pylon,
or a broken satellite with fragile cargo. Geometry stays fixed in world space.
The field starts with an outpost at (150,-100) and a station at (0,-360); every
240 pixels of actual travel attempts another offscreen placement. Distant
structures retire rather than filling an unbounded map. New rocks are kept
outside station bounds, and existing rocks stop or slide along hulls.

Hull contact is harmless: the ship slides along a solid line and stops when
pushing straight into it. Gates and cross-braced cargo break from one shot;
ordinary hulls absorb shots. Heavy gateposts remain after a gate opens. The
station's alternating inner walls leave wide routes between compartments.
Rows of small windows, recessed armor panels, bulkhead seams and side-view
satellite dishes add an industrial space feel. Some lamps are dim or dead;
most stay steady while a few beacons pulse. The dish bowls, antenna supports
and feed heads remain recognizable at 240px. Decoration turns with the hull
and stays dimmer than the gate targets, so the routes remain easy to read.
These ornaments are visual details, with no new collision walls or changes
to the corridor and gate openings. Structures remain solid even with the
browser practice shield enabled.

`structures.js` is generated from `Gravity_Sand/AsteroidsStructures.h`, including
the separate ornament tables. After changing native preset geometry or decoration,
run `python previews/asteroids/sync-structures.py`.
The model suite checks the native header checksum so the preview cannot silently
retain stale structure art.

Large rocks split into two medium rocks, then two small rocks; small rocks clear.
Scores are 20/50/100. Bullet collisions use swept relative motion, so fast shots
do not skip through rocks between simulation steps. Collision bodies are circles
inside the irregular vector outlines; this is not polygon contact physics.

The fixed simulation step is 1/120 second. The browser bounds work to 64 asteroids,
32 shots and 120 debris particles, with at most 12 steps processed per call.
Native firmware keeps the same rock and shot limits and uses 96 cosmetic debris
particles. The browser engine is seeded and independently usable from Node;
rendering, controls and demonstration steering live in app.js.

## Validation

Run the focused engine checks:

    .\tests\run-asteroids-preview.ps1

The model checks cover centered steering, slower travel and responsive braking, timed boost,
world identity, edge
retirement, offscreen forward spawning, firing, splitting, collision sweeps,
score freezing, lives, reset, deterministic replay, native geometry parity,
harmless wall sliding, gates shot at point-blank range, rotated gates, cargo,
bomb preservation, structure spacing and ten simulated minutes of bounded navigation.

Add **-Browser** to run the real-browser control and layout checks using an
isolated headless Chrome process. These cover pointer and keyboard steering,
pause, fire, demo takeover, reset, focus loss, game over, actual 240px view and
mobile layouts, all four derelict presets, shoot-open gates, and boost controls. Screenshots
and reports are under build/asteroids-preview/. Native-resolution samples are
`derelict-outpost-240.png`, `derelict-labyrinth-240.png`,
`derelict-barrier-240.png` and `derelict-satellite-240.png`.
The decoration overview is `derelict-industrial-gallery.png`; centered native-size
designs are `derelict-design-*-240.png`. A station dish close-up and rotated
outpost image show the roof equipment inside the round viewport at the same scale.
The [eight-second flight animation](../../build/asteroids-preview/asteroids-flight.gif)
can also be opened in VS Code's image viewer. Browser timing is not an ESP32
performance measurement.

Run the native game, mode-selection and raster suites separately:

    .\tests\run-asteroids-native.ps1
