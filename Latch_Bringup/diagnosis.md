# Rebuilt Fritzing circuit: diagnostic checkpoints

**Current result, 2026-12-04:** the owner reports the full battery test working:
momentary-button startup, continued operation after release, and green LED
feedback from the same button. USB was disconnected for the instructed test.
This is user-confirmed physical operation; no battery-test serial capture was
made. The owner subsequently passed manual and timer shutdown using
Soft_Latch_Test. Gravity_Sand with the shared latch controller is now installed
for the full-system battery test; charging remains unverified.

2026-12-04. The early checkpoints below used Latch_Bringup version 2. GPIO6
remains HIGH; GPIO5 is INPUT_PULLUP. In version 2, one flash means LOW and two
flashes mean HIGH. Version 3 with 20 ms debounce was uploaded to COM32 with all flash hashes verified.
Six live records confirmed version 3, increasing uptime, GPIO6 HIGH, and GPIO5
HIGH with the temporary grounded-button setup. Actual LED color was pending
at that checkpoint and was later confirmed green in the battery test.
Neither diagnostic implements button or timer shutdown.
The latest uploaded version reduces debounce to **5 ms** at the owner's request.
All four flash hashes verified and reset completed on COM32. The build uses
298490 bytes program and 22352 bytes global RAM. Six live records confirmed
`debounce_ms=5`, GPIO6 commanded HIGH/readback 1, and uptime increasing from 9013
to 14013 ms. GPIO5 stayed LOW with `indicator=OFF_LOW` and zero edges in this
capture, consistent with the released state. No physical press/release sequence
was captured during this verification.

| Setup | Observation | Meaning |
| --- | --- | --- |
| Breadboard empty before rebuild | GPIO5 HIGH, GPIO6 HIGH | The input pull-up worked in that state. |
| Full Fritzing circuit, button released | GPIO5 LOW, GPIO6 HIGH | Expected released state with Q3 conducting. |
| Full circuit, requested 4-second presses/releases | GPIO5 stayed LOW, zero edges; user saw one flash | Physical button sensing did not work. |
| Move only b8 end of b8-e29 jumper to common GND; retain R5 | User saw two flashes; serial confirmed GPIO5 HIGH | Grounding Q3 base through R5 lets its collector/input rise. |
| Requested test: restore b8-e29 and replace the button connection at a8 with a direct a8-to-GND jumper | User confirmed two flashes | The simulated closed switch at a8 produced the expected HIGH indication. |
| After version-3 LED-feedback upload | User says the button appears to be working with the LED and requests shorter debounce | Button/LED response is now user-reported; correlated serial edges, exact color, and current jumper placement have not been reconfirmed. |
| Version 3 reduced to 5 ms debounce, uploaded to COM32 | Flash verified; six live records show `debounce_ms=5`, GPIO6 HIGH, GPIO5 LOW, `OFF_LOW`, zero edges | Updated firmware is running; this capture confirms the LOW/off level but does not measure a physical press/release sequence. |
| Full circuit on battery, USB disconnected, 5 ms firmware | Owner reports the test working: button starts the device and lights the LED green | Startup, latch hold, and same-button LED response pass by owner report; no shutdown test was performed. |

Both forced-ground tests produced the expected HIGH indication, which focused
the earlier diagnosis on the original button and its connections. The later
battery test now passes by owner report; the exact cause of the earlier failed
button response was not established. The user confirmed the switch has **two legs**;
four-terminal tactile-switch contact-pair advice does not apply.

The earlier temporary setup used a **direct a8-to-GND jumper** to simulate a
button held down continuously. Its removal and restoration of the original
button were requested before the subsequent user report of button/LED response.
The later battery test reports normal button-controlled startup and feedback;
the temporary forced-ground setup is historical, not the current test result.

The restoration instructions were: with USB and battery disconnected, remove
the temporary a8-to-GND jumper and restore the original button wire to a8; the
other button leg goes to the same verified common GND. b8-e29 belongs in its
original gate-sensing position, not the earlier forced-base-ground position.
The user subsequently confirmed the button/LED battery test working. Correlated
serial edges were not recorded during that battery test.

Version-3 behavior is steady **green while GPIO5 is HIGH (pressed)** and
LED **off while LOW (released)**, with the uploaded firmware reduced to approximately
5 ms debounce. There is
no four-second hold requirement and no flash-count interpretation. GPIO6 stays
HIGH continuously. If a temporary a8-to-GND jumper is fitted, a steady pressed
indication is expected; it does not prove that the physical button is working.
The owner has now visually confirmed green with the explicit RGB color order.

Evidence logs: `build/Latch_Bringup/empty-board-upload-check.log`,
`rebuilt-hold-check.log`, `rebuilt-button-check.log`, and
`q3-base-ground-confirmed.log`, `v3-green-indicator-check.log`, and
`v3-5ms-check.log` in the same build folder. The serial port was
closed after each recording.
