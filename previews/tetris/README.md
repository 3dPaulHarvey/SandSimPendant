# Orbital Tetris

An Asteroids-themed Tetris encounter for SimCircle's round 240px display. Open
[the preview](../tetris.html) directly, or serve the repository with
`python -m http.server 8765 --bind 127.0.0.1` and open
`http://127.0.0.1:8765/previews/tetris.html`.

The browser shell matches the Safecracker study. Large pale squares, a few
stars and brief line-clear debris keep the abstract Asteroids feel. The round
screen has no board border, grid, decorative ship or tiny HUD. Controls and
score remain outside the display; pause and completion labels are enlarged.
No external assets, libraries, network services or device connection are needed.

## Controls

- Left/right or A/D move. Up or W rotates clockwise. Down or S soft drops.
- Space hard drops and locks the piece when the canvas or page is focused. Focused buttons retain
  their normal Space/Enter activation.
- Drag the screen or tilt pad to simulate tilt. Left/right moves with repeat;
  upward tilt progressively speeds falling. Releasing levels the input.
- Randomize rotates. Explode instantly hard drops and locks the piece. The move
  and soft-drop controls simulate tilt in this preview.
- P pauses, Esc leaves. Losing focus or hiding the tab pauses and releases input.
- Watch the autopilot plays the real game using legal move/rotate/drop actions.
  Manual input takes over. New game restarts, and 240px view shows native size.

Lateral steering now uses the same linear response as the pendant: movement
starts at 0.20g, takes one immediate step, then repeats at 1.5 to 6 cells per
second as tilt rises to 0.75g. Holding an angle does not accelerate it. Returning
at or below 0.16g stops movement. The wider neutral band keeps a falling piece
in its column despite small lateral tilt, while the gap between start and stop
prevents chatter. The browser drag/tilt-pad x value represents raw
gravity-equivalent input. Keyboard left/right selects full speed.

Negative vertical tilt also uses raw gravity-equivalent input. Falling stays at the
level's natural speed through 0.07g, then increases linearly to at most three
times that speed at 0.65g. The boost tops out at 8 rows per second; levels whose
natural speed is already faster keep their natural rate. At level 1 this gives
1.25 to 3.75 rows per second, well below the former 22.2-row-per-second soft drop.
On the browser pad, drag up to boost; downward tilt has no effect.
Down/S and the touch soft-drop control request this
same bounded maximum; Explode and the Space shortcut instantly drop and lock.

## Rules and mode integration

The well is 8 columns by 10 rows, drawn at (40, 20) in 20px cells: twice the
original block size. Every cell center remains inside the circle; the outer
corners clip gently at the rim. All seven
tetrominoes appear once per shuffled bag. Rotation tests wall/floor kicks,
the ghost marks the landing, and locking has a 0.35-second delay with eight
movement resets. Clearing 1/2/3/4 rows earns 100/300/500/800 times the current
level. Each eight lines increases the level, up to 20. Soft drop awards one
point per cell; hard drop awards two.

Randomize rotates once per press; Explode instantly hard drops and locks the
current piece. Tilting toward
the display's left edge progressively speeds falling, and the opposite tilt
leaves the natural rate unchanged. The autopilot is a browser control. Native firmware
uses one Randomize draw: 10% Asteroids, 10% Bullet Hell, 10% Rickroll, 5% Tetris,
65% fluid. Tetris occupies [0.30, 0.35). Its buttons act within the current game.
A full Tetris bay ends the run and returns to fluid without another mode draw;
this focused preview displays the completed encounter instead of simulating fluid.

The JavaScript model uses a seeded generator and exposes `TetrisEngine.Game` for
tests; the UI exposes `TetrisLab`. Rendering does not mutate the model. The
firmware implements the same board geometry and controls in native C++.

Run `.\tests\run-tetris-preview.ps1 -Browser` from the repository root. The runner
uses Node or the installed VS Code runtime; omit `-Browser` for model checks only.
The browser suite uses an isolated headless Chrome profile and writes screenshots
and results under `build/tetris-preview/`. Browser checks are not device performance
measurements.
