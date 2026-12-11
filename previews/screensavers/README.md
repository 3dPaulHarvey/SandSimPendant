# SimCircle fluid and screensaver lab

Open `../screensavers.html` in a browser. It runs directly from disk, without a server, downloads, or a device connection. All scripts and the 24 palette snapshots are local.

## Approved fish screensavers

Open [the selected fish](http://127.0.0.1:8765/previews/screensavers.html#fish)
to compare the four designs at enlarged or actual 240px size:

- **Koi triplet:** three fish swimming together with waving tails. Each retains
  the original outline and size, using 40 dots each for a total of 120 dots.
- **Manta glide:** broad wings ripple above a trailing tail.
- **Seahorse waltz:** 63 chunky dots, with 6.5px body radii; a curled-tail seahorse swims a wider path, rocks, curls its tail and paddles its back fin.
- **Lanternfish:** 65 chunky dots, with 6.6px body radii; a fish that swims and rocks with a stronger tail swish, fanning fins and a swinging luminous lure.

Silver shoal was dismissed. These four selected scenes join the twenty-nine-scene
device catalog and automatic random rest selection. Each keeps the current
palette and shapes and supports the exact fluid handoff. The gallery contains
no unselected experiments.

Browser captures let the fish run for 30 simulated seconds so Koi triplet reaches
its full 120-dot population. Current captures are under
`build/screensaver-preview/fish-*.png`, including `fish-selected-desktop.png` and
`fish-selected-mobile.png`.

## Approved visualizers

[Jellyfish rainbow, Magnetic storm, Liquid mirror and Supernova bloom](http://127.0.0.1:8765/previews/screensavers.html#visualizers)
were selected and added to the twenty-nine-scene firmware catalog. Jellyfish
rainbow is the previously previewed Jellyfish radio design, retaining the current
palette and shapes. Signal glitch was dismissed. These four generated animations
do not use microphone input, and they participate in automatic rest selection.

## Approved geometry

[Gyroscope and Torus knot](http://127.0.0.1:8765/previews/screensavers.html#geometry)
were selected, enlarged 20%, and are part of the twenty-nine-scene firmware catalog.
Gyroscope uses 96 dots in three independently turning rings. Torus knot uses 108
dots on one continuous woven loop. Octahedron, Twin tetrahedra and Dodecahedron
were dismissed and removed from the gallery.

The established [Reversible cube](http://127.0.0.1:8765/previews/screensavers.html#illusion-cube)
spins continuously, completing a turn in about 45 seconds, in both browser and
firmware. All approved scenes participate in automatic rest selection.

## Optical illusion experiments

Open [the optical illusion preview](http://127.0.0.1:8765/previews/screensavers.html#illusions), or choose **Optical illusions** in the page. Five optical studies join the other twenty-four scenes in both the browser and firmware. The gallery filters let you compare the optical scenes together or return to all designs.

- **Sliding wheel:** the dots move on fixed straight lines, although the whole pattern resembles a rolling circle. **Reveal the trick** marks a path to follow. This is adapted from the eccentric-circle motion studied by [Anstis](https://anstislab.ucsd.edu/files/2012/11/2005-Local-and-global-segmentation.pdf).
- **Two-way sphere:** a transparent globe uses equal-size dots with no front/back depth shading. Try seeing its spin in the other direction. The design uses [ambiguous structure from motion](https://pmc.ncbi.nlm.nih.gov/articles/PMC3358281/).
- **Reversible cube:** dotted edges suggest a rotating cube whose front and back can be interpreted differently. Equal-size dots and orthographic projection retain the ambiguity.
- **Isometric weave:** interlocking isometric junctions flex with traveling waves while the whole pattern gently rocks and breathes. [Open this scene directly](http://127.0.0.1:8765/previews/screensavers.html#illusion-weave).
- **Spinning pyramid:** a transparent square-based pyramid makes full rotations, with equally sized dots along its eight edges. [Open this scene directly](http://127.0.0.1:8765/previews/screensavers.html#illusion-pyramid).

Context circles, Interference lattice and Escher braid have been removed from the preview catalog. Try **Actual 240px size** as well as the enlarged view. The strength of a perceptual effect depends on the viewer, shape and palette. Existing shapes and colors remain intact. Added dots still receive random palette colors. Each experiment starts with the current dots and can hand the exact current geometry back to fluid. Ambient collision-circle pulses are omitted during these experiments so their extra depth cues do not distract from the illusion.

The smaller-dot scenes now use fuller shapes. Optical visual radii are 5.0px for Sliding wheel, 5.8px for Two-way sphere, 6.0px for Reversible cube, and 6.6px for Spinning pyramid; the weave uses 7.8px main rails and 7.0px side strips. The finer spiral, tunnel, ocean, breakers, ripple, breathing, kaleidoscope and equalizer dots are larger too. Population counts remain unchanged, and the actual enlarged sizes pass back to fluid.

The browser and firmware retain the 120-dot capacity while preserving all three full-size koi. No pendant performance claim follows from browser timing; see the [device validation notes](../../Gravity_Sand/README.md) for measured results.

The [ten-second motion overview](../../build/screensaver-preview/optical-illusions-gallery.gif) shows all five together in VS Code's image viewer. It is a looping excerpt; the live preview keeps each scene running continuously. See also the [desktop overview](../../build/screensaver-preview/optical-illusions-desktop.png).

The enlarged designs passed 20 preview checks and 78 browser UI checks with zero browser errors. Validation covers straight-line wheel trajectories, continuous pyramid rotation, constant depth-dot size/opacity, exact fluid handoffs, direct scene links, reduced-motion pause, gallery filters and actual 240px rendering. All five optical scenes were inspected at 240px; the weave uses 98 dots and the pyramid uses 61. Native tests passed 760 handoffs across all nineteen firmware scenes. Still previews: [Isometric weave](../../build/screensaver-preview/illusion-weave-240.png) and [Spinning pyramid](../../build/screensaver-preview/illusion-pyramid-240.png).

The later flowing-weave update passed all 30 preview checks, 9 mixed-fluid checks,
15 focused browser checks and 840 native handoffs across the current 21 scenes.
Its 240px captures show visible motion over four seconds while retaining the
same 98 dots, sizes, shapes and palette. Desktop/mobile layouts, pause/resume and
exact fluid wake passed with zero browser errors. Current frames and reports
are under `build/weave-motion/` from the repository root.

## Explore mixed-size fluid

The preview now starts in **Fluid lab**, which stays awake so you can study the simulation without a screensaver taking over.

1. Try **Mixed pour**, **Small dots through large dots**, and **Same-area uniform control**. The mixed and uniform presets use the same number of dots and summed circular area.
2. Drag the pendant to tilt it, use the direction buttons, or press **Stir**. **Zero tilt** removes the in-plane gravity force.
3. Under **Look beneath the surface**, inspect physical collision circles and wall clearance, neighbors and their interaction reach, or pressure colors. Hover over a dot or use **Next dot** to follow it. Select **Clean visuals** to return to the palette view.
4. Move **Fluid pressure** from zero to its normal setting to see what pressure adds to contact separation. The **Earlier contact-only preview** is the original, simpler model; its gravity and damping also differ, so use the pressure slider for a controlled pressure comparison.
5. Choose any screensaver, then press **Use current dots in fluid**. Their current count, positions, sizes, shapes, and orientations carry into the fluid. **Keep mixed sizes** is the default. **Blend to a common size** starts a 0.45-second blend while fluid motion continues.

The solver follows the firmware's pressure/near-pressure and viscosity approach, extended for different radii. The C++ mixed-size solver, screensaver controller, and rest detection are now included in the firmware. Read the [mixed-size model notes](FLUID-MODEL.md) for the rules and [device validation notes](../../Gravity_Sand/README.md) for build, upload, and measured hardware results.

The generated [mixed-fluid motion preview](../../build/screensaver-preview/mixed-fluid-gallery.gif) shows the physics and inspection layers directly in VS Code's image viewer. Earlier screenshots show [Giant star](../../build/screensaver-preview/giant-star-preview.png) and [Traveling breakers](../../build/screensaver-preview/traveling-breakers-preview.png). Gallery GIFs under ignored `build/` are historical and may include scenes that have since been removed; the interactive HTML supplies the current motion and controls.

For a rendered preview inside VS Code, serve the repository from a terminal:

```powershell
python -m http.server 8765 --bind 127.0.0.1
```

Open [the browser preview](http://127.0.0.1:8765/previews/screensavers.html). To view it inside VS Code, press **Ctrl+Shift+P**, run **Simple Browser: Show**, and paste that URL. Stop a terminal-run server with Ctrl+C when finished. The HTML can also be opened directly in a regular browser.

## Try the handoff

1. Switch to **Screensavers**, then let the simulated device remain still for three seconds. It randomly chooses a scene, starts with the current dots, and may gradually add or remove dots. The same scene keeps playing until you wake the device; the next activation makes another random choice, which may repeat.
2. Choose one of the 29 cards to preview that effect immediately. **Set down** uses the timed rest check; **Start selected effect** bypasses it for inspection. Automatic browser/device rest entry chooses among all twenty-nine approved scenes.
3. Drag the round screen to tilt and wake. Release to begin another three-second rest check. The **Pick up / wake** button gives one second of fluid play before rearming the rest check.
4. Keep the mixed sizes, or select **Blend to a common size** to blend toward `sqrt(mean(radius²))` over 0.45 seconds while motion resumes. Neither option replaces or reseeds the dots on wake.
5. Use **Actual 240px size**, switch palettes, or pause a frame for inspection. Arrow keys tilt the focused screen; Space wakes it. Reduced-motion preferences start the preview paused.

The original fourteen device scenes remain:

| Scene | Motion |
| --- | --- |
| Spiral garden | Three expanding, winding streams of dots |
| Soft architecture | Falling square blocks, stacked along the captured resting-pile direction |
| Through the looking glass | Perspective dots expanding from a distant vanishing point |
| Giant star | Dots trace one large five-point star |
| Meteor shower | Staggered shooting-star trails crossing the screen |
| Ocean rollers | Layered rolling waves aligned with the captured down direction |
| Traveling breakers | Wavy dot lines travel left to right, crash and fade away at the right edge |
| Ripple tide | Expanding circular ripples from a drifting center |
| Wave loom | Three interlacing figure-eight strands |
| Breathing constellation | Rings expanding and contracting at different phases |
| Kaleidoscope bloom | Six mirrored petals open and twist around a pulsing center |
| Cosmic equalizer | Nine columns pulse at different phases of a generated rhythm |
| DNA drive | A double helix rolls through perspective |
| Grand spiral | One large centered spiral fills the round screen |

Every scene preserves the current dot shapes and morph geometry, except **Soft architecture**, which morphs them into squares. The stacking direction is captured from the area-weighted pile center during rest, with the last meaningful gravity direction as fallback. Stable tilt counts as rest; the device does not have to be level. Drag the screen sideways, release, then let the stacking scene start to test this.

Squares can follow every scene too. Each added dot receives a fresh random color
from the current palette; existing dots retain theirs. Wave loom uses twice its
original shape diameter. The four psychedelic additions use an internally generated
rhythm, perspective and geometric motion inspired by classic music visualizers.

In clean fluid and device-scene views, up to four evenly spaced collision circles fade in and out on a 24-second cycle. Explicit inspection overlays show the full diagnostic view instead. The firmware uses the same sparse accent and fades it out when its render budget is tight. Firmware and browser timed rest triggers choose a random scene and keep it playing until wake. Browser cards and **Start selected effect** let you inspect a specific scene; firmware serial `z` also advances manually.

## Scope and verification

This is an interactive reference for the implemented device features, including five optical studies. Pointer actions simulate IMU movement; the browser does not read the pendant. The JavaScript and C++ mixed-size solvers use per-pair support, area-weighted density/mass, per-radius walls, and adaptive small-particle steps. Shapes use the existing unit geometry and corresponding morph outline rays; the preview background is simplified to a palette color so the motion is easy to inspect. Polygon rotations are visual; contacts remain circular. The optional common-size blend is a browser comparison mode; firmware wake retains mixed sizes.

`tests/screensaver_preview_test.js` checks rest timing, cancellation, captured down, transitions, particle identity, immediate wake geometry, size blending, all nineteen effects, optical geometry invariants, shape inheritance, population bounds, ambient-ring fading, and deterministic replay. Run it with Node:

```powershell
node tests/screensaver_preview_test.js
```

On this Windows checkout, `./tests/run-screensaver-preview.ps1` also works without a separate Node installation, using VS Code's bundled runtime. Add `-Benchmark` for the paired preview physics timing experiment.

The runner also checks mixed-fluid neighbor coverage against brute force, wall clearance, mass-weighted contact behavior, pressure response, tiny-particle collisions, and long-run mixed-radius stability. When a native compiler is available, it generates a reference from the firmware's uniform path and compares short uniform-radius trajectories at three scales. Native rest-detector and controller tests cover fresh-sample timing, stale/error cancellation, scene bounds, and wake geometry.

The browser's **ms/frame** measures the main scene's CPU update and Canvas drawing submission; it excludes thumbnails, display presentation, and device rendering. It is not pendant FPS.

The paired preview benchmark measures the pressure fluid model; earlier contact-only timings are historical. A separate native neighbor/contact kernel probe remains available. Neither measures mixed-size firmware on an ESP32. See [implementation and benchmark limits](FIRMWARE-NOTES.md), and use the firmware README for device measurements.

Files: `fluid-solver.js` owns fluid physics and inspection; `engine.js` owns screensaver motion and handoff state; `illusion-scenes.js` supplies the five optical experiments; `app.js` owns controls and rendering; `palettes.js` snapshots `Gravity_Sand/assets/color-swatches.json`.
