# Three-second Rickroll

An ordinary Randomize from fluid or a screensaver now has an independent 10%
chance to play the supplied Rickroll. Asteroids and Bullet Hell retain their
10% chances; Tetris has a 5% chance and the remaining 65% creates a new fluid scene. The fluid morph chord
does not roll. Game exits retain their existing new-fluid behavior and never
select the clip.

Playback lasts 3,000 ms, then resumes the retained fluid particles. Randomize
skips straight back to fluid without another draw. The primary button alone
does nothing during playback. Serial `K` starts the clip directly; `q`, `w`,
or `n` skips it. Repeated `K` requests do not restart its timer. Existing serial
commands that explicitly select a different scene leave the clip first.

The picture rotates continuously to keep its bottom aligned with physical tilt,
so it faces the viewer as the pendant turns. Orientation is tracked between
clips as well as during playback. Near-flat, stale, or invalid input holds the
last angle; the boot default points the picture's top toward the panel's left
edge, matching the assembled device. Shortest-arc smoothing avoids jumps across
the angle wrap. Game test-gravity commands do not override physical video tilt.
Rotation uses the existing pixel strip; orientation-only redraws are limited
to about 20 Hz, while source animation frames remain 100 ms apart.

The mounted-orientation build was flash-verified on COM39. All 51 native suites
passed, including exact game-pixel rotation, rotated video sampling and strip
bounds, 360-degree heading and wrap behavior, and stale/flat-input hold. A live
USB check passed four complete clips, game control mapping, Tetris mode changes,
and restoration of live IMU/automatic screensavers, with zero sensor errors or
crash reports. The clip heading was about 35 degrees for the observed physical
gravity (-0.25, 0.35); a full physical rotation sweep was not captured in that
run. The build uses 1,021,702 flash bytes and 284,368 static RAM bytes (32 more
RAM bytes than the calibrated build), with no new framebuffer. Logs, prior
firmware and game previews are in `build/com39-orientation/`; video previews
are in `build/orientation/`. Repeat with
`python tests/check-mounted-orientation-device.py --port COM39`.

The input loop continues to service power, USB, buttons and the IMU. Playback
does not depend on qualified motion input. Fluid physics, shake impulses and
automatic screensaver entry pause until return. The LCD task remains the sole
display owner; returning forces a complete fluid repaint. An in-progress shape
morph still uses wall-clock time and may have completed when fluid resumes.

## Asset and memory

The original `assets/rickroll/source.gif` is the user's 220×220 GIF, preserved
byte for byte. Its 23 frames last 100 ms each. The 2.3-second loop repeats until
the three-second deadline. Playback is silent.

`tools/prepare-rickroll.py` composites the GIF on the host, resizes it to
160×160, selects one 128-color RGB565 palette, and packs each pixel into seven
bits. `RickrollAsset.h` contains 515,200 bytes of frame data plus a 256-byte
palette in flash. The renderer scales to the 240×240 panel and writes through
the existing RGB565 strip. No GIF library, new framebuffer, decoder workspace,
heap allocation, PSRAM, filesystem partition, or wiring change is required.

The build checked on 2026-12-04, including the then-current power startup work,
uses 1,012,974 of 1,310,720 application flash bytes (77%), leaving 297,746 bytes.
Static RAM is 284,256 bytes, 16 bytes above the matching 284,240-byte baseline.
Arduino still reports its existing low-memory warning. These are build figures;
runtime measurements from the subsequent upload are recorded below.

## Rebuild and checks

Regenerate the asset with Python and Pillow (verified with Pillow 12.1.0):

```powershell
python tools/prepare-rickroll.py --input Gravity_Sand/assets/rickroll/source.gif
.\tests\run-rickroll-native.ps1
.\tests\run-arcade-native.ps1
.\upload-sand.ps1 -BuildOnly
```

The Rickroll suites check the combined probability boundaries and one million
draws, three-second expiry and clock wrap, skip/re-entry, packed pixel boundaries,
strip buffer bounds, and invalid assets. They regenerate the asset outside the
source directory and compare all 1,324,800 scaled pixels from the compiled C++
renderer with an independent source-GIF conversion oracle. All three Rickroll
suites and all six existing arcade suites passed. The firmware compile passed.

Implementation was built in `build/rickroll/workspace` with a separate Arduino
build directory, then merged using checked source anchors. The final sketch
and shared sources matched that tested copy. Other-agent power/latch changes
were retained. That initial implementation step did not flash a device.

## Upload and live check, 2026-12-04

At the owner's request, the latest combined source was compiled and uploaded
to COM36 (MAC `98:c3:77:62:ee:7c`). All four flash sections passed hash
verification, the watchdog reset completed, and application telemetry resumed.
Program storage and static RAM matched the figures above. The previous compiled
firmware is retained in `build/checkpoints/before-rickroll-upload-2026-12-04/`.

The 17.6-second live check passed three complete plays at 2.994, 3.003 and
3.003 seconds, automatic return to retained fluid, and a Randomize skip at
0.586 seconds with no new game/clip roll. One complete playback reporting
interval measured 10.0 changed frames per second. Normal fluid returned to
59.9 completed frames per second afterward. Free heap stayed at 44,352 bytes,
with a largest free block of 22,516 bytes. No crash or restart was observed.

The other agent's startup behavior remained present: `early_ok=1 ctor_hold=1`.
GPIO6 stayed HIGH with readback 1 and the USB guard active throughout the test.
The original live IMU mode and enabled automatic screensaver setting were
restored; the serial port was closed. Physical button feel, battery cutoff,
and the appearance of the actual LCD were not assessed by this serial check.

IMU health did **not** pass a clean-error check. Review found that the first
144-error sample was buffered output from an earlier device uptime, so the
checker summary's 713-count delta cannot be treated as errors occurring within
its 17.6-second host window. Fresh reports rose from 393 to 857, and errors
were already increasing before the first Rickroll. Playback, memory and power
checks are reported separately from this sensor finding. A subsequent controlled
comparison below isolates fresh telemetry intervals.

Repeat the serial check with `python tests/check-rickroll-device.py --port COM36`.
Evidence: `build/rickroll/startup.log`, `build/rickroll-device/device-check.log`,
`build/rickroll-device/device-check-summary.json`, and the copied compile/upload/
reset logs in `build/rickroll-device/`.

## IMU comparison after upload, 2026-12-04

An 80.6-second diagnostic on COM36 drained buffered output, read the last bad
packet outside measured windows, and alternated retained fluid with four
three-second clips. Only counter differences between fresh reports fully
inside a mode were used. Firmware, bus speed, mapping and calibration were
unchanged. The original automatic screensaver setting was restored and the
serial port closed.

| Fresh measurement interval | New errors | Measured seconds | Errors/second |
| --- | ---: | ---: | ---: |
| Fluid before clips | 6 | 12.019 | 0.50 |
| Clip 1 | 14 | 2.001 | 7.00 |
| Clip 2 | 9 | 2.000 | 4.50 |
| Clip 3 | 12 | 2.000 | 6.00 |
| Clip 4 | 15 | 2.000 | 7.50 |
| Fluid after clips | 2 | 12.023 | 0.17 |

The six-second gaps between clips contained measured four-second intervals
with 0, 1, 0 and 0 new errors. Of the 50 errors within the four measured clip
intervals, 42 were rejected packets; the remaining eight belong to other driver
error categories, whose exact causes are not separately logged.

All three diagnostic snapshots reported the existing `0x04` rejection: a whole
acceleration or gyro vector filled with FF. The post-playback sample was
`01 00 3A FE B4 1F 44 0B B9 FF FF FF FF FF FF`, with an invalid gyro tail.
The same failure family was recorded before Rickroll in
`build/Gravity_Sand/imu-supply-review-COM36.log`. Earlier power/debounce logs also
show rising counters, while other pre-Rickroll intervals were clean.

Thus errors remain intermittent and are not a newly introduced rejection type,
but this repeated comparison shows a higher rate during playback. It does not
isolate whether extra LCD traffic exposes a signal/power problem or a timing
interaction. The IMU remains online with accepted samples; `shakeTrusted` falls
after faults and recovers during clean intervals. IMU driver and health logic
have no diff from the tracked checkpoint.

Evidence: `build/imu-rickroll-comparison/device.log` and `summary.json`.
Repeat with `python tests/check-imu-comparison-device.py --port COM36`.
