# SimCircle surprise lab

A browser-only gallery of all 27 surprises. It uses no firmware,
serial port, network services or external assets. The prototypes are JavaScript
studies for choosing ideas, not ESP32 performance measurements.

Safecracker was selected for refinement. Its card now uses the Asteroids-style
model and vector renderer from [the focused preview](../safecracker.html), which
also includes six new encounter concepts. [Orbital Tetris](../tetris.html) shares its playable model and renderer with this
gallery too; its native version is part of the firmware Randomize pool. Other
cards remain available as the original studies.

Open `index.html` directly, or from the repository root run:

```powershell
python -m http.server 8770 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8770/previews/surprises/>. Serving the repository root
also makes the shared Safecracker and Tetris assets available.

- Select any card to play it. Replay, pause, loop and preview rare variations.
- Solving Safecracker or running out of time automatically selects a different
  scene after its short ending animation, even with Loop off. Manual exits keep
  the normal preview behavior; completion never immediately selects Safecracker.
- Drag the circular screen, use arrows/WASD, or adjust the sliders to tilt.
- Space activates A; Shift activates B. The buttons also work with mouse/touch.
- Demo tilt animates controls for browsing. Manual input turns it off.
- Actual size shows the canvas at the pendant's 240-pixel resolution.
- Shortlist ideas, rank them, and write notes. Choices are saved in this browser.
- Export choices to a JSON file to keep or share the selection. Import merges
  a previously exported shortlist. Estimated flash totals include shared support.

The shared scene contract is in `SCENE-API.md`. Scene packs register standalone
draw/update functions. The player is the only animation loop; card thumbnails
are rendered once. Reduced-motion preferences start the player paused.
