# SimCircle • Charge with the controller off

Design proposal for JLC-02, December 12, 2026. The [routed JLC-01 design](../simcircle_jlc_rev1/design.json), firmware, charge settings and quote files are unchanged.

**Keep the normally open momentary power button at J5.** Plugging in a valid USB source should leave the controller off or shut it down once. Pressing Power with USB already connected should allow an intentional service boot. After unplugging, an off unit should stay off. Keep the Randomize and Explode switches at J6 and J7 as wired.

## Why the bench unit stays on

The [SuperMini wiring](../../../FINAL_WIRING.md) can power the processor from USB even after the battery latch opens. Software alone cannot disconnect that supply. Independently, [the current application](../../../Gravity_Sand/Gravity_Sand.ino) detects an awake USB data host and the [latch controller](../../../shared/LatchController.h) keeps HOLD active. A wall adapter may provide power without that data signal.

The custom board puts the switch downstream of the charger. That makes two independent paths possible.

```text
USB-C VBUS -> U3 IN    U3 BAT <-> protected 1S cell
                       U3 OUT -> SYS_RAW -> Q1 -> SYS_SW -> U4 -> 3V3
                                                                |-- ESP32-S3
                                                                |-- IMU
                                                                +-- LCD VCC (proposed)
```

U3 can charge autonomously while Q1 disconnects the regulator and its loads. The charge-enable pin is strapped low. The temperature sensor, battery protection and USB input limits stay in circuit. Leave USB data connected for service and check for back-power in the off state.

## Smallest changes

1. **Manual off and timeout.** J5 momentarily grounds the Q1 gate. GPIO6 takes over through Q2 early in boot. GPIO5 senses the button through Q3. Retain the startup release interlock. A later press and release, or the current screensaver timeout, drops HOLD. Scope the USB guard change to the new board profile so a connected host cannot veto normal shutdown. A held or stuck button physically keeps Q1 on until released. This portion needs no additional components.
2. **Automatic off on plug-in.** Connect U3 pin 7, the unused open-drain PGOOD output, to an available input such as U1 pad 43 (GPIO38). Add one 10 kΩ pull-up to the switched 3V3 rail using the R7 part. This adds one placement and reuses an existing part code. Check the route, pad assignment and boot configuration before adopting it. Keep 5 V away from the GPIO. PGOOD indicates valid input power even when the battery is full. CHG and USB host detection cannot reliably do that.
3. **Display power.** The purchased display powered on at 3.3 V on a bench supply. Change only the electrical connection of LCD header J3 pin 7 from SYS_SW to regulated, switched 3V3 in the proposed layout. Leave the seven hole centers and pins 1–6 unchanged. This LCD pin is unrelated to U3 pin 7. Verify full-brightness startup, an active SPI picture, rail droop, signal levels and the return path before committing copper.

## Proposed behavior

| Starting condition | Action | Expected result |
|---|---|---|
| Off | Plug in a wall adapter or a computer | Charger runs independently. Display and processor stay off. |
| Running from battery | Valid USB appears and remains stable | Finish pending writes, stop display traffic and release HOLD once. |
| Off, USB connected | Press Power deliberately | Boot for service. Allow flashing without repeatedly shutting off. |
| Running | Press and release Power | Turn off even if a USB host is connected. |
| Normal use | Screensaver timer expires | Turn off. Reserve any timeout override for deliberate servicing. |
| Off, USB connected | Unplug | Stay off until Power is pressed. |

Sample the initial PGOOD state after it settles. Arm plug-in shutdown only after a stable absent state, then act on a stable high-to-low transition. Ignore brief input dropouts. Inhibit automatic shutdown during an active update. Test recovery with no working application. The boot ROM cannot provide the application HOLD signal, so keep J5 closed with the button or a fixture during initial programming or recovery if needed.

This proposal relies on running firmware for the plug-in event. A crashed processor or a continuously pressed switch can prevent automatic shutdown. A guaranteed hardware cutoff would require additional circuitry and a programming override.

## Charge budget and bench checks

The charger supplies the load at OUT first. Only the remaining input budget can charge the battery, up to the programmed request and any thermal or voltage limits. A battery can supplement a shortfall. Compare currents at the charger, accounting for U4's voltage conversion and losses. The screen's supply voltage alone gives no current measurement.

- Start with the existing limits in the [power study](power/README.md). No charge-rate increase is proposed.
- Test both a wall adapter and a data host, with a partly discharged cell and with a full cell. Confirm that USB insertion from off never latches the board on, including during the input ramp. Check for back-power over data and signal pins.
- Measure USB input current, signed battery current and the switched 3V3 rail separately. Check that the rail collapses when off and that charging proceeds when the cell needs it. Check button release, a held button, timeout, unplug, cable bounce and firmware recovery.
- Verify the regulator under simultaneous display startup and processor load at low battery. Retest before approving fabrication. These are bench checks still to perform.

See [TI BQ24232, pin functions and section 8.4.1.6](https://www.ti.com/lit/ds/symlink/bq24232.pdf), [TI BQ24074](https://www.ti.com/lit/ds/symlink/bq24074.pdf) and [Espressif ESP32-S3 pin definitions](https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf).
