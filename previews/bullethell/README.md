# Bullet Hell bosses and movement preview

From the repository root, run:

```powershell
python previews/bullethell/serve.py
```

Open <http://127.0.0.1:8768>. The server builds a desktop copy of the actual
`BulletHellGame.h` and `BulletHellRenderer.h` using the project's existing
`C:\msys64\ucrt64\bin\g++.exe` compiler. It serves the native 240px raster to
the browser, so tilt positioning, shots, enemies, and ship geometry come
directly from the firmware. There is no separate JavaScript game engine.
Use `--compiler` or `--port` to override the defaults. Ctrl+C stops the server.
Use one preview tab at a time; the local server owns a single game instance.

- **Arrows / WASD** or **drag the screen** to tilt; release to return to level.
- **Sliders** hold a tilt position, useful for checking the full left/right span.
- **Forward tilt** advances the ship and speeds enemy, hostile bullet, and star
  travel proportionally from 1x to 1.8x. **Space** fires manually. Tilt alone
  never fires, and the boost does not shorten firing or shield timers.
- **Watch a left-to-right sweep** repeats a traversal at the selected depth.
- **Practice shield** starts enabled so movement can be inspected uninterrupted.
- **240px view** shows the panel at its native size.
- **1–5 stages** jumps to that boss encounter with the real kill progression
  initialized to 5–25. **Preview next form** cycles its forms for visual review;
  ordinary play advances only after every exposed reactor is destroyed.
- **Hold to fire** or **Space** shoots the glowing reactor rings. A slim health
  mark under each ring shrinks on hits; destroyed reactors stay dark. Armor
  absorbs shots. Short flashing entry/morph periods protect the next stage.
- **Bomb** destroys visible regular enemies only. Bosses and all bullets remain.

Regular kills (including bomb kills) queue a boss at every multiple of five.
The encounter at 5 kills has one stage, at 10 has two, and at 25 and every five
thereafter has five. Normal waves wait during an encounter, but existing
enemies and bullets keep moving. Each form unfolds more armor and changes its
attack: broad fans, twin cannons, radial flowers, moving-gap curtains, then
alternating rings and aimed fans. Regular enemies fire 1–6 bullets per volley;
boss forms fire 3–10, with wider gaps and longer pauses between bursts.
Bosses award completion points without counting toward the next five regular kills. Existing bullets survive
stage changes and boss destruction.

The maximum arc is now +/-1.15 radians (about +/-66 degrees), compared with
+/-.65 radians previously. Left-to-right travel is 51% wider: about 146px at
neutral depth, 117px forward, and 194px back. The ship stays in the lower half
and its entire banked hull remains inside the circular boundary.
Position commands use a short 25ms exponential filter to reduce stationary
jitter: movement begins on the next simulation tick and reaches 99% of a new
command in 125ms. There is no acceleration, momentum, or extra deadband.

The preview uses one life. With the practice shield off, it stops on game over;
the pendant instead returns to randomized fluid on the first damaging hit.
Preview controls do not connect to or modify the attached pendant.

With the server running, `node previews/bullethell/browser_test.js` checks the
encounter controls, all five forms, manual fire, tilt/boost, bomb behavior,
restart, and desktop/mobile layout in an isolated headless Chrome session.
It writes native form images and page screenshots to `build/bullethell-bosses`.
