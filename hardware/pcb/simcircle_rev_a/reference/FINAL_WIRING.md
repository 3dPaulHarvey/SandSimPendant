# Accepted wiring and hardware conclusions

Saved 2026-12-04 for the SimCircle pendant. This is the accepted battery wiring
for the ESP32-S3 Super Mini, LCD, IMU, and one-button power latch. The owner
confirmed all buttons work after fitting the Schottky sensing diode and fixing
a loose connection. Exact off-current remains unmeasured; current testing was
stopped at the owner's request.

This reference supersedes the power routing in the older wiring images and
the no-diode Fritzing drawing. [HARDWARE.md](HARDWARE.md) retains the detailed
measurement and troubleshooting history.

**Complete system diagram:** [PNG](assets/wiring/full-system/simcircle-complete-wiring.png),
[zoomable SVG](assets/wiring/full-system/simcircle-complete-wiring.svg), and
[printable A3 PDF](output/pdf/simcircle-complete-wiring.pdf). It includes the
accepted diode revision, all five resistors, both modules, and all three buttons.
ESP pins are arranged by function; follow their GPIO labels when wiring.
The saved diagrams still show the earlier LCD RST connection to GPIO4; the
GPIO8 replacement below supersedes that reset connection only.

**Physical GPIO photo guide:** [PNG](assets/wiring/full-system/simcircle-photo-wiring.png),
[SVG](assets/wiring/full-system/simcircle-photo-wiring.svg), and
[two-page PDF](output/pdf/simcircle-photo-wiring.pdf). Wires land on the actual
front header holes, with a separate rear B+/B- close-up. The PDF includes the
complete circuit as page 2. Match the reference photo to your board's labels.

## Parts and values

| Reference | Installed part or value | Role |
| --- | --- | --- |
| Q1 | LP0701N3-G P-channel MOSFET, TO-92 | Switches battery positive |
| Q2 | 2N2222 NPN | GPIO6 power hold |
| Q3 | 2N2222 NPN | GPIO5 button sensing |
| D1 | Schottky diode, believed to be BAT85 | Clamps Q3 base when pressed and blocks the old off-state bias path |
| R1 | 1 kΩ | Q1 source to gate |
| R2 | 4.7 kΩ | GPIO6 to Q2 base |
| R3 | 100 kΩ | Q2 base to emitter/common ground |
| R4 | 470 Ω | Q1 gate to Q2 collector |
| R5 | 22 kΩ | ESP 3V3 to Q3 base |
| S1 | Two-leg, normally-open SPST momentary button | Q1 gate to ground |

All five resistors are 1/8 W. There is no added C1, dual BAT54C, external GPIO5
pull-up, or separate Q3 base-to-emitter resistor.

Q1 pin numbers are **1 source, 2 gate, 3 drain**, per the
[LP0701 datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/LP0701-P-Channel-Enhancement-Mode-Lateral-MOSFET-Data-Sheet-20005447A.pdf).
The owner confirmed **1 emitter, 2 base, 3 collector** for the actual Q2/Q3
parts. Do not assume that order for another manufacturer's 2N2222.

D1 measured **0.214 V forward and OL reverse** out of circuit. That supports
Schottky behavior; the exact part number and reverse leakage were not identified.
The [BAT85 specification](https://assets.nexperia.com/documents/data-sheet/BAT85.pdf)
is the reference for the intended low-forward-voltage diode.

## Connections by node

Each bullet lists everything electrically joined at that node. Resistor ends
have no polarity. Wire with USB and battery disconnected.

- **Raw battery positive:** LiPo positive, Q1 source, and one end of R1 (1 kΩ).
- **Switched positive:** Q1 drain, ESP rear B+ pad, LCD VCC, and GY-521 VCC.
  Both module VCC inputs connect only to this supply.
- **Q1 gate and button node:** Q1 gate, the other end of R1, one end of R4
  (470 Ω), D1's **banded cathode**, and one terminal of S1.
- **Q2 collector:** Q2 collector and the other end of R4.
- **GPIO6:** ESP GPIO6 and one end of R2 (4.7 kΩ).
- **Q2 base:** Q2 base, the other end of R2, and one end of R3 (100 kΩ).
- **ESP 3V3:** ESP pin labeled 3V3 and one end of R5 (22 kΩ).
- **Q3 base:** Q3 base, the other end of R5, and D1's **unbanded anode**.
  There is no remaining direct resistor connection from this node to Q1 gate.
- **GPIO5:** ESP GPIO5 and Q3 collector. Firmware enables its internal pull-up.
- **Common ground:** LiPo negative, ESP rear B− and ESP GND, Q2 emitter,
  Q3 emitter, the other end of R3, the other terminal of S1, LCD GND, IMU GND,
  and the ground terminals of both gameplay buttons. Join the grounds of both
  breadboards and bridge any rail splits used by the circuit.

The revised sensing branch is:

```text
ESP 3V3 --- R5 22k ---+--- Q3 base
                      |
                 D1 anode
                   diode
              D1 cathode / BAND
                      |
              Q1 gate / S1 node
```

R5 uses **ESP 3V3**, while the LCD and IMU use **Q1 drain**. These are different
power nodes. Q1 source is raw battery positive; Q1 drain is the switched output.

## Ground and charging connections

Ground clarification, 2026-12-05: all ground symbols in this circuit denote
one common return node. A shared ground rail may join the battery pack's
negative lead, ESP rear B- / GND, and every subsystem ground. Connections do
not have to run physically through the B- pad first. Prefer short, separate
branches for the ESP, LCD, and IMU instead of routing display return current
through the sensor's ground jumper. Keep the board-ground connection in place
when the battery is unplugged for USB testing.

The [reference SuperMini schematic](https://www.nologo.tech/assets/img/esp32/esp32s3supermini/1.png)
connects B- directly to GND, including the charger ground; the exact Aideepen
clone's complete circuitry has not been independently verified. If a battery
protection board is present, use its protected pack/output negative for system
ground, not a raw-cell connection that bypasses its protection switches.

Shared ground does not validate charging through the positive-side latch.
Q1 is between the battery and the charger B+ node. Its ON channel and OFF-state
body diode provide different paths; OFF does not block all reverse current.
Full charging and termination with this arrangement remain unverified. Do not
bridge Q1 source to drain to solve charging: that defeats battery power cutoff.

## Peripheral and button pins

| Connection | ESP32 GPIO or supply |
| --- | --- |
| LCD RST | GPIO8 connected; LCD RST measured 3.3 V and animation confirmed |
| LCD CS | GPIO1 |
| LCD DC | GPIO2 |
| LCD SDA / MOSI | GPIO9 |
| LCD SCL / SCK | GPIO7 |
| LCD VCC | Q1 drain / switched ESP B+ |
| LCD GND | Common ground |
| GY-521 SDA | GPIO12 |
| GY-521 SCL | GPIO13 |
| GY-521 VCC | Q1 drain / switched ESP B+ |
| GY-521 GND | Common ground |
| Power-button sense | GPIO5 via Q3 collector |
| Power hold | GPIO6 via R2 to Q2 base |
| Primary gameplay button | GPIO10 to ground |
| Secondary gameplay button | GPIO11 to ground |
| Onboard RGB LED | GPIO48, RGB order in the main firmware |

LCD reset update, 2026-12-08: GPIO8 replaces GPIO4 on COM39. The owner connected
RST to GPIO8, measured 3.3 V at the loaded LCD RST terminal, and confirmed
that animation is working. Leave GPIO4 unused.
The GPIO8 firmware was uploaded and verified on COM39; unloaded HIGH/LOW and
weak-pull checks passed. A fresh-boot serial check showed about 60 FPS, zero
IMU errors, RGB off, and normal screensaver entry/wake. GPIO4 previously
measured 0 V with the lead detached despite an output latch of HIGH and output
enable set; LCD RST independently measured
3.26 V. A detached-reset reboot briefly restored the display before it went
blank again, and the subsequent 1 MHz library color test was visibly successful.
SDA/SCL measured 3.3 V HIGH and 0 V LOW at both ends with the RGB LED disabled.
This identifies a GPIO4 board-side problem without establishing physical pin
damage. [Detailed observations](HARDWARE.md#lcd-reset-diagnosis-2026-12-08)
retain the original GPIO4 history.

The display's SDA/SCL labels are SPI signals; they do not join the IMU I2C bus.
GY-521 INT, XDA and XCL are unused. AD0 remains at its default low state for
I2C address 0x68. Neither module is powered from the ESP 5V header.

## Breadboard changes from the saved Fritzing layout

Use these holes only if the physical board still matches the
[original layout](assets/wiring/fritzing-latch/README.md). Electrical node names
above take precedence after rearranging the two breadboards.

- Keep Q3 at b23 emitter, b24 base, b25 collector.
- Keep R5 at d24-d29.
- Move the **b8 end of the b8-e29 jumper to ESP 3V3**; leave e29 connected.
- D1 **unbanded end goes to c24**; **banded end goes to the now-free b8**.
- Q1, Q2, R1-R4, the direct gate-to-ground momentary button, and GPIO5/6
  connections retain their existing positions.

The files in the original Fritzing folder depict the older no-diode circuit;
apply this update when using them. The new complete-system diagram linked above
already includes the diode revision and both peripherals. The original FZZ
project has not been modified.

## Firmware behavior

Current prototype: **COM39**, MAC **98:c3:77:63:aa:08**. Firmware is
`Gravity_Sand`; its power controller is [shared/LatchController.h](shared/LatchController.h).

- GPIO6 is asserted HIGH by direct register writes in the first ESP-IDF CORE
  startup hook, before heap/timer initialization and all C++ constructors.
  `setup()` preserves HIGH while registering the pin with Arduino. This keeps
  Q2 and Q1 on; see [PowerHoldStartup.cpp](Gravity_Sand/PowerHoldStartup.cpp).
- The startup-held button is ignored for shutdown until it has been released.
- GPIO5 reads **HIGH when pressed**, **LOW when released**. A subsequent fresh
  press/release requests shutdown; green LED feedback accompanies a press.
- Power-button debounce is **2 ms**. The two gameplay buttons retain **25 ms**.
- Automatic shutdown requires **60 uninterrupted seconds in screensaver mode**.
  Any return to normal mode resets the full interval; changing screensaver
  effects alone does not. Active fluid, games and video have no uptime cutoff.
  `kPowerAutoOffMinutes` in
  [Gravity_Sand/SandConfig.h](Gravity_Sand/SandConfig.h) selects the interval;
  zero disables it.
- A physically held S1 keeps Q1 on until released, even after GPIO6 goes LOW.
- An awake USB data host defers shutdown and displays purple when OFF is pending.
  Screensaver expiry on USB creates no pending OFF request; waking cancels that
  expired episode. If it remains in the same expired screensaver, cutoff can
  occur once the two-second USB grace ends after disconnection.
  This uses USB data activity, not general USB-voltage detection; charging from
  wall chargers, power-only cables, or sleeping computers remains unverified.
- Main serial power commands are uppercase **P status, O request off, R restart
  the power controller**. Lowercase commands have different application uses.

The 2 ms firmware upload, flash verification, native latch checks, and USB hold/
shutdown-deferral checks passed. The diode change required no firmware update.

## Short-press startup revision, 2026-12-04

The latest main firmware was uploaded to COM36 with **direct GPIO register
writes at CORE priority 0**. The compiled startup table places this hook first,
ahead of the framework's CORE initializers and every global constructor. It
preloads GPIO6 HIGH, selects digital GPIO control, and enables that output.
Write-one-to-set registers preserve the other pins. The original first-in-setup
HIGH handoff remains. No wiring, debounce, shutdown interval, or IMU settings
changed. The IMU diagnostic supply label now correctly says Q1 drain.

The build, four flash hashes/reset, and live latch checks passed. Telemetry was:
`stage=core0 direct=1 early_ok=1 ctor_hold=1 core_to_ctor_us=1611 ctor_us=1333 setup_us=8742`.
This is approximately **9.0 ms earlier than the previous setup-only hold**:
`1611 + 8742 - 1333 = 9020 us`. CORE-to-constructor time uses the CPU0 cycle
counter at 240 MHz; constructor/setup times share the later ESP timer. These
are application-startup intervals, **not time from pressing S1 or applying
battery power**. The first constructor-only trial had gained about 7.4 ms.

GPIO6 was still HIGH at the constructor checkpoint and in the running program.
USB OFF deferral and return to RUN passed; debounce stays 2 ms and auto-off
stays 60000 ms. Native controller checks passed. The known intermittent IMU
errors still increased during USB monitoring; this was a latch check, not a
clean bill of health for the sensor. Evidence:
`build/Gravity_Sand/direct-core-hold-COM36-check.log`. The first trial's logs
are retained under `build/Gravity_Sand/constructor-hold-COM36/`.

The private startup hook is deliberately guarded for **ESP32-S3, GPIO6,
Arduino 3.3.12, ESP-IDF 5.5.5, and 240 MHz**. Re-audit it before an SDK/board
change. ROM, the second-stage bootloader, and initial IDF port/clock setup still
run before this hook. A battery-only short-tap test is still needed; no minimum
reliable press duration has been measured. [Espressif startup flow](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32s3/api-guides/startup.html)

Further options, **not installed or validated**:

- A capacitor across **Q1 source and gate**, positive to source and negative to
  gate, can stretch the startup pulse. With the installed R1=1k, 100 uF gives an
  idealized 41-74 ms until gate drive falls to 2 V over a 3.0-4.2 V battery range;
  470 uF gives 191-349 ms. These are RC estimates, not guaranteed power-hold
  times under load. The gate also senses the button, so capacitance delays
  release and cutoff, increases contact charging current, and can cause a slow
  brownout/restart during shutdown. Do not treat a large capacitor as a proven
  fix. The LP0701's threshold is not its full-load operating gate voltage.
  [LP0701 datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/LP0701-P-Channel-Enhancement-Mode-Lateral-MOSFET-Data-Sheet-20005447A.pdf)
- A separate discrete hardware latch or pulse extender can capture the press
  independently of ESP boot time. It needs additional parts and a revised
  shutdown/sensing design, but is the stronger route for reliable very brief
  presses. A dedicated controller is another option; check its minimum button
  duration (for example, the MAX16150 family offers 50 ms debounce, so it will
  not capture every shorter tap). [MAX16150 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX16150.pdf)
- A custom second-stage bootloader could assert HOLD before loading the main
  application. That entails maintaining a separate bootloader build and upload
  configuration; ROM startup still comes first.

The 2 ms debounce only applies once firmware is running. Reducing it again
cannot make the unpowered processor take over earlier. Previously loose Q2
breadboard contacts also remain a possible source of intermittent failure.

## What testing established

| Observation | Conclusion |
| --- | --- |
| The latch initially failed to hold; moving the resistor/contact near Q2 restored it. A later apparent diode-revision failure was also a loose connection. | Breadboard contact faults caused repeated failures. Check contacts before redesigning a previously working circuit. |
| Original board supplied about 2.8 V on its 3V3 rail on battery; replacement supplied about 3.0 V and the LCD still flickered. | A board swap alone did not resolve display power. |
| LCD VCC moved to Q1 drain and flicker disappeared. | The switched battery supply works for this LCD module in the reported battery test. |
| IMU VCC then moved to Q1 drain; the owner reported operation, and ESP 3V3 measured 3.1 V. | Offloading both modules improved the ESP rail; it did not restore nominal 3.3 V regulation. |
| Standalone and integrated manual/automatic shutdown passed before D1. All buttons worked after D1 and the loose-contact correction. | Keep the accepted wiring and 2 ms button setting. A separate automatic-shutdown repeat after D1 was not explicitly reported. |
| D1 added with R5 moved to ESP 3V3. | The old continuous battery-to-Q3 base-current path is removed. |
| Meter readings had unresolved range/unit ambiguity; the owner chose to stop testing. | No numeric standby current, zero-current claim, or measured storage-life estimate is established. |

The no-diode branch previously drew a calculated **about 133 µA at 3.7 V**:
`(3.7 V - 0.65 V) / (1 kΩ + 22 kΩ)`. That was an estimate for the old wiring,
not a measurement of this revision. D1 blocks that path when ESP 3V3 is off;
remaining standby current depends on component leakage.

The GY-521 listing specifies **3-5 V module input**, and the pictured module has
an onboard regulator. A module's VCC rating is distinct from its sensor chip's
supply limit. Likewise, a capacitor can help brief supply dips but cannot raise
a persistently low DC rail; no extra supply capacitor or regulator was fitted.

The final **3.1 V ESP rail** is within the ESP32-S3's specified **3.0-3.6 V**
range, but has limited margin above its minimum. Low-battery operation, transient
voltage margin, actual IMU I2C high levels, and USB-only/charging operation with
both modules on B+ remain unverified. These are retained limitations, not tests
the owner has requested to continue. [Espressif datasheet](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf)

## IMU findings

The installed module still reports WHO_AM_I **0x75**, using the same scoped
compatibility mode as before. The main application still uses **100 kHz I2C**,
200 Hz sensor configuration and its existing filters; the debounce change did
not change sensor configuration or packet validation.

Bad samples recurred during the post-upload USB check after the supply move:
130 additional driver faults included 100 rejected packets in the initial
capture. The last inspected rejection contained an all-FF gyro vector. Similar
faults had occurred during older wiring troubleshooting, while later GPIO12/13
and COM32 baseline captures had been clean.

A subsequent 20-second active-fluid check plus eight seconds returning to
screensaver added **zero** errors or rejections: totals stayed at **820/624**,
and motion was trusted. These counters accumulate since boot; a nonzero total
does not by itself indicate a current fault. Rejected packets are discarded,
so ordinary tilt can still appear accurate during intermittent faults.

There is no controlled same-board, same-power-condition comparison proving that
the VCC move caused the errors. Battery connection during those USB captures
was not confirmed. The diagnostic text `VCC=3V3` in those older logs was a
stale wiring label, not a voltage measurement. The startup revision corrects
that label to `VCC=Q1_DRAIN/switched_B+`.

Evidence is saved in `build/Gravity_Sand/imu-supply-review-COM36.log`,
`imu-load-review-COM36.log`, `debounce-2ms-COM36-check.log`, and
`power-device-check.log`. The older COM32 baseline is under
`build/Gravity_Sand/power-baseline-COM32/`. The copy of `power-device-check.log`
under `debounce-5ms-COM36/` is that COM32 baseline, not a wired COM36 comparison.

## Practical lessons retained

- Use one common ground across both breadboards. The ESP rear B− pad and its
  ground header serve the same ground in this setup.
- Distinguish GPIO5 from the header marked 5V. A 5V label does not guarantee
  a 5 V supply when running from a single LiPo.
- Keep GPIO6's early hold assertion and startup-button suppression when changing
  the main program. A button can directly power the hardware before firmware runs.
- Keep diode polarity explicit: **band to Q1 gate, unbanded end to Q3 base**.
- A diode-mode reading identifies behavior, not an exact part number or leakage
  rating. A coarse current-range zero does not establish zero standby current.
- The reported approximately 100 mA onboard charger rating is not the cell's
  capacity; battery capacity has not been recorded.
- Prefer this current node list over older images with different resistor
  values, a sensing MOSFET, or the original gate-fed R5.

This is a documentation checkpoint of the accepted prototype, not a new Git
tag or a claim of completed electrical characterization.
