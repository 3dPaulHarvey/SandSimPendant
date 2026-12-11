# Latch bring-up: Q2 hold, then Q3 sense

See [the rebuilt-circuit diagnostic checkpoints](diagnosis.md) for the latest
physical test results and the history of temporary wiring changes.

Battery test passed by owner report on 2026-12-04: with USB disconnected, the
momentary button starts the board, Q1/Q2 keep power on after release, and the
same button lights the LED green during operation. The green color is now
visually confirmed. Battery-test results are user observations, not serial logs.
This separate diagnostic keeps **GPIO6 HIGH
continuously**. There is no shutdown timer, button shutdown, USB detection, or
deep sleep. Disconnect the battery to stop it when running without USB.

The current version-3 source displays GPIO5 after **5 ms debounce**, reduced from
20 ms at the owner's request:
**steady green = HIGH (pressed); LED off = LOW (released)** with correct wiring.
There are no blink patterns or long-press requirements. GPIO5 cannot change the
hold output; LED-off does not mean the board has powered off. Serial is optional
and never blocks startup. The LED uses explicit RGB order because an earlier
GRB-order green command was reported as red; the owner has now confirmed green.

Earlier verified upload, 2026-12-04: version 3 with **20 ms debounce** uploaded
to COM32; all flash hashes
verified. That build used 298474 bytes program and 22352 bytes global RAM. Six
live records confirmed increasing uptime, GPIO6 HIGH readback, and GPIO5 HIGH
with `indicator=GREEN_HIGH` during the temporary a8-to-GND jumper test, which
simulated a held button. This was an intermediate isolation test; the owner
subsequently confirmed actual button response and green indication on battery.
See `build/Latch_Bringup/v3-green-indicator-check.log`. No shutdown behavior was added.

Latest verified upload, 2026-12-04: version 3 with **5 ms debounce** uploaded to
COM32 with all four flash hashes verified and reset completed. The build uses
298490 bytes program and 22352 bytes global RAM. Six live records showed
`debounce_ms=5`, GPIO6 commanded HIGH/readback 1, and uptime increasing from 9013
to 14013 ms. GPIO5 was LOW with `indicator=OFF_LOW` and zero edges during this
capture, consistent with the released state; no press/release sequence was
captured. Evidence: `build/Latch_Bringup/v3-5ms-check.log`.

The subsequent battery test confirms the requested startup, hold, and button/LED
behavior by owner report. The owner then passed manual and timed cutoff with
Soft_Latch_Test. Gravity_Sand now includes that shared power controller and has
replaced this diagnostic on COM32; see its README for the full-system battery test.
Charging has not been validated by these tests.

## 1. Test Q2 holding power, with Q3 disconnected

Disconnect USB and battery before wiring. Keep the working Q1/R1/button wiring.
Remove the Q3 sensing branch: disconnect R5 from Q1 gate and Q3 collector from
GPIO5. Leave GPIO5 unconnected for this first test.

- **Q2 emitter:** common ground, shared with battery negative and ESP B-/GND.
- **Q2 collector:** one end of **R4, 470 ohms**. R4's other end goes to Q1 gate.
- **Q2 base:** one end of **R2, 4.7k**, and one end of **R3, 100k**.
- **GPIO6:** R2's other end.
- **Ground:** R3's other end (so R3 is directly across Q2 base and emitter).

R1 remains **1k** between Q1 source/battery-positive and Q1 gate. The button still
connects gate directly to ground. Q1 drain goes to rear B+. All resistors are
1/8 W. Use the actual 2N2222 terminal identification, not an assumed leg order.

With USB unplugged, connect the battery. Hold the button through boot until the
LED lights green (GPIO5 disconnected/HIGH), then release. **Pass:** the board
stays powered and the indicator stays on for at least 30 seconds after release.
Pressing again should not shut it down in this diagnostic.
If the test fails, stop here and record the measurements below before adding Q3.

## 2. Add Q3, observing the button without shutting down

Only after stage 1 passes, disconnect the battery and add:

- **Q3 emitter -> common ground.**
- **Q3 base -> R5, 22k -> Q1 gate.**
- **Q3 collector -> GPIO5.**

Keep the entire Q2 stage unchanged. No extra Q3 base-emitter resistor and no
external GPIO5 pull-up. R5 must join the **Q1 gate/button side of R4**, not the
Q2 collector side. R4 must remain between the gate and Q2 collector without a
wire bypass. Restart on battery by holding the button through boot.

Release: **LED off (GPIO5 LOW)**. Press the same power button normally:
**steady green (GPIO5 HIGH)**. Release: **LED off**. Response follows the input
after 5 ms debounce; there is no four-second hold or flash counting. Power stays
on throughout. No reflash is needed between stages 1 and 2 of this diagnostic.

An unconnected GPIO5 also reads HIGH/green. Both button transitions
LOW -> HIGH -> LOW must be seen; a single level does not prove correct wiring.
Serial reports `raw5`, `stable5`, and a debounced `edges` count. `low_seen=1`
records a LOW observation only and no longer controls the LED indication.

## 3. Restore button/timer shutdown after both stages pass

Reconnect USB and upload `.\Soft_Latch_Test\upload.ps1 -Port COM32`, retaining
the same resistor values and wiring. That separate test ignores the power-on
press, shuts down on the next press/release, and times out after about 62 seconds
on battery. See its README. Do not expect those actions from Latch_Bringup.

## Automatic GPIO5 checks over USB

With USB connected and the battery disconnected, leave the button released and
run `python .\tests\check-q3-usb.py --port COM32 --watch-seconds 60`.
The script supports versions 2 and 3 and confirms increasing uptime and GPIO6 HIGH readback. It
sends serial `t` to briefly sample GPIO5 with internal pull-up, pull-down, then
pull-up restored (200 samples per phase at the current two-ms loop cadence).
GPIO5 is never configured as an output and GPIO6 remains HIGH throughout.
These intentional pull changes do not count as button events.

HIGH/LOW/HIGH across the three phases means there is no strong external LOW;
LOW/LOW/LOW is consistent with Q3 conducting or a ground short. Neither sequence
alone verifies the button. After automatic tests finish, press and release the
physical button normally a few times during the serial watch.
The expected manual sequence is LOW -> HIGH -> LOW, correlated with the presses.

With the battery absent, Q1 source/gate bias depends on the onboard charger and
reverse conduction paths. A USB-only test does not establish battery-powered
latch behavior or final cutoff. GPIO6 toggling is not a substitute for pressing
the switch: both normal HOLD states can leave Q3 conducting. This diagnostic
therefore keeps GPIO6 HIGH and relies on the actual button for its gate-to-ground
signal. No ADC pin reassignment is used; use a multimeter for gate/base voltages.

## Measurements if Q2 does not hold

Use DC volts with the black probe on common ground. These are approximate
diagnostic expectations, not pass/fail limits guaranteed for every transistor.

| Point | While holding button | After release, if it stays powered |
| --- | --- | --- |
| ESP 3V3 | About 3.3 V | Should remain about 3.3 V |
| GPIO6, before R2 | About 3.3 V | About 3.3 V |
| Q2 base, after R2 | Roughly 0.6-0.9 V | Roughly 0.6-0.9 V |
| Q2 collector, transistor side of R4 | Near zero due to the closed button | Typically near ground, roughly 0-0.3 V |
| Q1 gate, other side of R4 | Near zero | Approximately 1.0-1.55 V for a 3.0-4.2 V cell |

Also record battery voltage at Q1 source and board B+ at Q1 drain. With Q3
disconnected, the illustrative gate equation is
`VGATE = (470 * VBAT + 1000 * VCOLLECTOR) / 1470`.
At VBAT=3.7 V and VCOLLECTOR=0.1 V, that is about 1.25 V.

A low collector while the button is held does **not** prove Q2 works: the switch
grounds that node through R4. If releasing the button kills the board, GPIO6
also falls afterward; a final zero reading alone cannot identify the cause.
Q1 working with its gate grounded does not establish enough gate drive in the
latched state. Compare B+/3V3 and gate behavior before changing component values.
The LP0701 has appreciable on-resistance at low gate drive; see the
[Microchip datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/LP0701-P-Channel-Enhancement-Mode-Lateral-MOSFET-Data-Sheet-20005447A.pdf).

## Build, upload, and logs

```powershell
.\Latch_Bringup\upload.ps1 -BuildOnly
.\Latch_Bringup\upload.ps1 -Port COM32
```

115200-baud telemetry reports uptime, commanded GPIO6, GPIO6 digital input
readback, raw/debounced GPIO5, whether a LOW has been seen, and the configured
`debounce_ms` in the reduced-debounce update. Readback is a
logic-level check, not a multimeter reading or proof of Q2 operation.
Build/upload logs are in ignored `build/Latch_Bringup`. Main application and
previous tests remain separate.

Version 1 verified on 2026-12-04: build succeeded (297822 bytes program, 22352 bytes global
RAM), upload to COM32 passed flash hashes, and USB telemetry showed increasing
uptime with GPIO6 commanded HIGH and digital readback HIGH. GPIO5 remained HIGH,
`low_seen=0`, and the reported indicator was GREEN_DOUBLE_FLASH. The serial port
was closed after the check. These checks do not verify Q2 hold on battery or Q3
button sensing; those are the staged physical tests above.

The owner subsequently confirmed Q1/Q2 hold after release, but reported flashing
red and no response when Q3 was added. Version 1 requested green double flashes
or steady red, so that color report does not establish the GPIO5 level. Version 2
removes the ambiguous LOW-observed qualification and uses raw input flash counts.
Its firmware identity in serial is `LATCH_BRINGUP version=2`.
Version 2, including the serial input-pull diagnostic, compiled successfully on
2026-12-04 (298514 bytes program, 22352 bytes global RAM) and was uploaded to
COM32 with all flash hashes verified. Live telemetry confirms version 2, increasing
uptime, and GPIO6 HIGH readback. With the battery disconnected, automatic GPIO5
checks returned 200 LOW / 0 HIGH samples in each of the pull-up, pull-down, and
restored-pull-up phases. This establishes a sustained LOW during that check,
not by itself a working transistor/button path. Physical press/release correlation
and battery cutoff still require verification.

During the earlier version-2 live button watch, the owner reported that the LED stayed at one
flash throughout the instructed press/release cycles. Recorded GPIO5 remained
LOW with no debounced edges, so button detection was not working in that setup.
The isolation requested at that point was: with all power disconnected, remove only the wire from the ESP's
GPIO5 pin, leaving it unconnected. Reconnect USB only. Two flashes/HIGH would
confirm the input pull-up works and localize the sustained LOW to the external
Q3/wiring branch; one flash/LOW would require checking the GPIO5 pin/board wiring.
Do not infer a failed transistor from the original sustained LOW alone.
Later isolated-input and forced-ground checkpoints are recorded in `diagnosis.md`;
the latest user report is that the button now appears to operate the version-3 LED.
