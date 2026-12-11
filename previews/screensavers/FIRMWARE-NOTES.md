# Screensaver implementation and benchmark limits

The firmware now includes mixed-size fluid, scene adoption, per-dot rendering, nineteen screensavers including five optical studies, and qualified three-second rest detection. Browser and device share the enlarged scene designs; the browser uses simulated IMU input. See the [firmware README](../../Gravity_Sand/README.md) for build, upload, and measured device results; none of the host timings below establish pendant FPS.

## Implemented architecture

- `Gravity_Sand/SandSimulation.h` stores per-particle physical radii for imported scenes. Mixed sizes use pair-dependent support/separation, area-weighted density and mass, per-radius walls, and small-particle timestep limits. Normal uniform populations retain the original optimized path. See the [model rules](FLUID-MODEL.md).
- `Gravity_Sand/FluidRenderer.h` supports individual visual radii, angles, opacity, and shape weights. Polygon outlines rotate visually while physics contacts remain circular.
- `Gravity_Sand/Screensaver.h` captures current dots, blends into analytic paths, and changes population gradually. Each automatic rest entry chooses a random scene, which runs until movement wakes the fluid; there is no timed scene rotation. Random choices may repeat. Its targets stay at or below 98 dots; an existing larger population is retained at entry and reduced gradually within the 120-dot capacity.
- The nineteen scenes are Spiral garden, Soft architecture, Through the looking glass, Giant star, Meteor shower, Ocean rollers, Traveling breakers, Ripple tide, Wave loom, Breathing constellation, Kaleidoscope bloom, Cosmic equalizer, DNA drive, Grand spiral, Sliding wheel, Two-way sphere, Reversible cube, Isometric weave, and Spinning pyramid. Every scene accepts every current shape, including squares; only stacking morphs them into squares. New dots choose an independent random foreground color from the active palette. Orbital rosette, Plasma knot, Liquid lens, Deep-water swell, Context circles, Interference lattice and Escher braid have been removed.
- `Gravity_Sand/ScreensaverOptics.h` holds 4,364 bytes of fixed geometry in flash. Optical frames share a cached projection, avoiding per-dot trigonometry and heap allocations. Their automatic collision-circle accents are disabled so they do not disturb depth cues.
- An ambient collision-circle accent uses at most four evenly spaced dots in both fluid and screensaver views. On a 24-second cycle it fades in for 1.5 seconds, holds for three, and fades out for 1.5, reaching 112/255 opacity. Firmware render-budget monitoring can fade it out. The browser's explicit diagnostic overlays still show the whole population.

Rest detection and state adoption are prerequisites for seamless handoff. Per-dot rendering and the mixed solver allow the controller to preserve the scene on wake. The browser retains an optional common-size blend for comparison; the firmware resumes with the actual mixed sizes.

## Rest and wake contract

`shared/RestDetector.h` requires three continuous seconds of accepted fresh acceleration and calibrated gyro samples. Stable tilt counts as rest. A sample gap exceeding 50 milliseconds, sensor errors, or an unqualified sensor resets the quiet window; repeated timestamps do not advance it.

Quiet uses acceleration deviation of at most 0.035 g from a fixed rest baseline and gyro magnitude of at most 3 degrees/second. Wake uses 0.065 g or 6 degrees/second; acceleration magnitude outside 0.65-1.35 g also wakes. These are implementation settings to evaluate on hardware, not measured sensor tolerances. Fresh movement wakes immediately; firmware sensor-fault handling also exits a saver conservatively.

During rest, the firmware tracks the area-weighted center of slow, settled particles. Its offset supplies stacking down, with gravity as fallback. The direction is captured at entry and stays fixed during the effect.

## Scene adoption

The implemented interface is:

```cpp
struct Simulation::SceneParticle {
  float x, y, vx, vy, radius;  // radius is physical, half the visual radius
  uint8_t color;
};
bool Simulation::adoptScene(const SceneParticle *scene, int count);
```

Adoption validates the entire scene before changing simulation state. It preserves centers, velocities, radii, colors, and count, clears obsolete solver scratch state, and rebuilds neighbors during the next update. Shape, angle, opacity, and morph weights remain in parallel visual state. Invalid input is rejected rather than projected into a visibly different pile.

The controller keeps centers inside each particle's physical wall, limits path velocities, and smoothly adds or removes dots before wake. Picking up the device stops analytic motion and hands the current scene straight back to physics, without reseeding or waiting for a size blend.

## Historical host measurements

These measurements informed the earlier feasibility work. They are not measurements of the current C++ mixed solver on an ESP32, and they should not be compared across tables as if they measured the same workload.

### Isolated native neighbor/contact probe

An initial C++11 `-O2` desktop probe compared uniform arithmetic with a bounded mixed-radius kernel. It tested scattered and settled arrangements, radius spreads of +/-25% and +/-50%, and an RMS physical radius of six pixels. Conservative bins were checked against brute-force neighbor membership. Timings were medians of five alternating runs over 16 layouts per case.

| Dots | Mixed kernel overhead |
| --- | --- |
| 24 | +15.0% to +27.0% |
| 60 | +27.3% to +116.5% |
| 120 | +30.1% to +50.6% |

Maximum-radius bins increased candidate counts even when accepted neighbor counts fell. This probe includes size-dependent density/contact math but does not integrate a complete fluid solver. The large spread identifies neighbor coverage as a cost to measure, not a prediction of device slowdown.

Durable sources are in `tests/screensaver-size-probe/`. Run from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File tests/screensaver-size-probe/run-size-probe.ps1
python tests/screensaver-size-probe/summarize-size-probe.py
```

Outputs go to ignored `build/screensaver-preview/`. The runner defaults to `C:\msys64\ucrt64\bin\g++.exe` and accepts `-Compiler`.

### Earlier contact-only browser model

Seven alternating paired runs timed 1,800 steps after the optional common-size blend finished:

| Dots | Common size, microseconds/step | Mixed sizes, microseconds/step |
| --- | --- | --- |
| 24 | 4.78 | 4.85 |
| 60 | 20.45 | 20.22 |
| 120 | 65.75 | 66.15 |

Both variants used the same simple pairwise arithmetic. This historical model lacked the current fluid pressure solver. The figures exclude Canvas, SPI, IMU input, and firmware execution.

### Pressure-fluid browser model

The initial uniform-trajectory comparison against the native baseline at scales 1.0, 2.2, and 3.6 found maximum errors of 0.000288 pixels and 0.009377 pixels/second across 16 ticks per case. This checks a short uniform trajectory, not heterogeneous hardware behavior.

The paired JavaScript benchmark measured a 1/120-second engine update, including internal fluid substeps, after the common-size blend finished:

| Dots | Common size, microseconds/update | Mixed sizes, microseconds/update |
| --- | --- | --- |
| 24 | 170.18 | 168.94 |
| 60 | 495.79 | 508.79 |
| 120 | 1141.82 | 1166.14 |

Both variants used the general size-aware JavaScript solver, so these small differences do not predict the cost relative to the optimized uniform C++ path. Canvas, overlays, SPI, and MCU execution are excluded. Re-run this benchmark with `./tests/run-screensaver-preview.ps1 -Benchmark`; new host timings will vary.

Current native and browser tests also cover fresh-sample rest timing, stale/error cancellation, all nineteen scenes, handoff geometry, neighbor completeness, wall clearance, mass-weighted contacts, pressure response, tiny fast particles, and crowded mixed-radius stability. Hardware render and solver timings belong in the firmware README.
