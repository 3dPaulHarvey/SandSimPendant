# Mixed-size fluid model

This preview and `Gravity_Sand/SandSimulation.h` implement particles with different radii. The browser runs the model in JavaScript; the firmware includes the C++ mixed-size path and retains its optimized uniform-size path. Device build, upload, and timing results are recorded in the [firmware README](../../Gravity_Sand/README.md).

The original preview used contact separation and velocity impulses. The new fluid model adds the firmware's double-density relaxation, short-range cohesion, local viscosity, wall response, and bounded integration. The original contacts model remains available for visual comparison. Changing models does not reseed the scene.

## What changes with particle size

Let `R` be a drawn dot's radius and `r = R / 2` its physical radius. The factor of two is the existing pendant convention: the artwork overlaps while the underlying circular bodies have smaller spacing. Rotation and polygon outlines remain visual properties; this is not rigid polygon physics.

For particles `i` and `j`:

| Quantity | Mixed-size rule | What to look for |
| --- | --- | --- |
| Physical radius | `r_i = R_i / 2` | The collision overlay is smaller than the artwork. |
| Minimum separation | `0.9 * (r_i + r_j)` | Small dots can fit into gaps between larger dots. |
| Interaction support | `h_ij = 3 * (r_i + r_j)` | Large neighbors influence a larger area. |
| Wall limit | `boundaryRadius - r_i` | Large centers stop farther from the circular rim. |
| Relative mass | `m_i = r_i²` | A small dot yields farther during a large/small contact. |
| Density contribution | `4 * r_j² / (r_i + r_j)²` times the distance kernel | A tiny neighbor does not count as a full large neighbor. |

The density kernel is `q²` and the near-density kernel is `q³`, where `q = 1 - distance / h_ij`. Equal radii reduce the size weights to one and recover the firmware's uniform-size expressions. Pressure uses the firmware's rest density and size-scaled coefficients; near pressure resists tight clumping, while bounded negative pressure provides cohesion at the free surface.

Pair corrections and viscosity exchanges are weighted by inverse area-mass. Each pair gives equal and opposite mass-weighted changes, preserving its center of mass until external forces, wall constraints, or speed limiting apply. Pressure relaxation uses a shared limiter so clipping one particle's correction does not silently break that balance.

## Neighbors and stability

Spatial bins use a conservative range covering the largest possible interaction support. Candidate pairs are then tested using their actual two radii. No fixed neighbor-count cap drops pairs. The visible neighbor links use the same size-dependent acceptance rule as the solver; the inspection search circle is an upper bound because each candidate has its own radius.

Each particle uses its own circular wall limit. Integration subdivides time according to the normal firmware cadence and a travel limit based on the smallest physical spacing, so a fast small dot cannot take the same long step as a large slow dot. Frame catch-up is bounded.

These rules are implemented in the browser and firmware. The firmware caches supported pairs within each relaxation pass and preserves the original uniform solver for ordinary equal-size populations; tiny equal-size imports also use the size-aware stability path. Native and browser checks cover neighbor completeness, bounds, and mixed-size settling. Desktop timing remains separate from device performance.

## Reading the preview

Use the mixed population to watch sizes settle together, and the gap scene to inspect small dots moving among larger ones. A uniform population provides a reference. Tilt, remove gravity, or add an impulse to reveal motion rather than judging only the final pile. Turn pressure down to separate its effect from mandatory contact separation.

The inspection overlays expose physical collision circles, size-dependent neighbors, and pressure. They change the drawing only. A separate ambient accent occasionally fades up to four collision circles into clean fluid and screensaver views. Screensaver wake retains the current population, positions, radii, shapes, and angles; the browser's optional common-size handoff blends radii while physics resumes. Firmware wake retains mixed sizes.

Pressure colors show the positive part of base pressure plus near pressure, normalized to the current scene. This indicates compression response, not a force magnitude: actual pair corrections also depend on neighbor distance through `q` and `q²`. The palette is unchanged when the overlay is turned off.

Browser CPU timings do not include the pendant's SPI transfer or MCU execution. Earlier contact-only benchmark results in `FIRMWARE-NOTES.md` are historical and do not describe the new pressure solver.
