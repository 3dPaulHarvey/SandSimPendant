# Safecracker — Asteroids hidden encounter

Open `../safecracker.html` directly in a browser. This is a local prototype; it
does not modify firmware, connect to the pendant, or alter the Asteroids game.
The original surprise gallery now uses this same Safecracker model and renderer.

The visual reference is the existing Asteroids renderer: near-black space,
approximately one-pixel pale green and off-white vectors, a sparse star field,
tiny monospace HUD, and line fragments. No bitmap assets or GIF decoder.

Drag the screen or pad to tilt toward the bright notch. Hold each of three
positions for 0.7 seconds. The round lasts up to 20 seconds after a 1.7-second
arrival. Success reveals a cosmetic 1,000 salvage bonus for 3 seconds. Timeout
or escape fades out for 1.5 seconds. After a solve or timeout, the preview
automatically picks a different registered surprise and plays it in the same
round screen. The reveal/fade finishes first. Manual escape ends the encounter
without drawing a new scene.

Keyboard: left/right or A/D rotate the virtual tilt; up/down or W/S make fine
adjustments. Release to hold that bearing, Space to level. P pauses, Esc leaves.
Mouse/touch release levels the input. Losing window focus pauses the encounter.
The page starts still. **Watch a solve** demonstrates the same real model,
including the automatic handoff. Once the new scene starts, arrows/WASD tilt
in two dimensions, Space is its A action, and Shift is B; matching buttons and
scene-specific instructions appear. Pause and focus-loss behavior apply to both.
**Play Safecracker** starts a fresh vault. **Randomize to another surprise**
selects a different scene; a scene loops itself when its catalog duration ends.

Proposed entry is one independent 1% draw per ordinary Randomize. Play and demo
bypass that chance for review. Manual exit never makes another draw. Natural
completion selects uniformly from the other registered browser surprises; it
does not reroll Safecracker or simulate the firmware mode odds. If additional
encounters are selected, share one small probability pool rather than adding
independent per-frame or per-game rolls. No firmware probabilities were changed.

The six additional encounters on the page are concepts, not playable modes.

Validation: `tests/safecracker_engine_test.js` covers the model and probability
boundaries. Browser controls/layout are checked by `tests/safecracker_browser_test.js`.
Browser speed and source size are not firmware CPU or flash measurements.
