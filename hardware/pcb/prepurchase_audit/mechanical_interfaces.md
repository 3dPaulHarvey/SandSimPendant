**The existing mechanical and external-connection setup is a good base to preserve.** This read-only audit on December 10, 2026 found no reason to move the outline, LCD pin row, remote-button wire pairs or USB exit merely to select JLCPCB. The current board is not yet the proposed single-face, cost-optimized production revision.

KiCad 10 Python loaded the actual routed PCB without saving it. [Native interface readback](mechanical_native_readback.json) records the current pads, nets, layer, BOM/position exclusions and board SHA-256 `4421d687e41116fdd43971fb7f5d8cf55c563bce94a360f695bf3af871f8d024`. The readback matches the source hash of the prior mechanical review. No production CAD, schematic, BOM or firmware was changed.

| Item | Existing setup | Recommendation |
|---|---|---|
| Outline | 37 mm round body, 23 mm lower tab, 37 × 45.5 mm overall; two copper layers, nominal 1.6 mm PCB | Preserve |
| LCD J3 | Seven plated holes, 1.10 mm drill, 1.90 mm pad, 2.54 mm pitch | Preserve direct soldered mating; no factory-fitted socket is presently specified |
| Remote buttons J5/J6/J7 | Three two-hole pairs; 1.10 mm drill, 1.90 mm pad and 2.54 mm pitch | Preserve as empty wire solder connections; user fits remote switches locally |
| USB J2 | Rear GCT USB4085-GF-A, top exit, approximately 2.45 mm body overhang | Preserve geometry if keeping this qualified-footprint fallback; a replacement connector requires a new footprint/edge check |
| LCD mounting holes | Two 2.00 mm nonplated holes, 19.25 mm apart | Preserve measured alignment; hardware/head/clearance selection remains a mechanical detail |
| Component face | 67 SMT parts plus USB rear, four SMT resistors front | Main cost-related mechanical change is moving the four front parts to the rear if routing permits |

The outline's existing source-bound review measures approximately 1299.97 mm² area with two arcs and three lines, agreeing with the supplied analytic model. Coordinates use a circle center at native (100,100) mm, with positive Y down in the LCD front view. The native outline spans approximately X 81.5–118.5 and Y 81.5–127.0 mm. This is the original keyhole, not a circular alternative.

**LCD interface**

J3 is already an empty plated-hole landing, excluded from both factory BOM and placement output. The purchased display's pins can be inserted and soldered directly, as the user requests; adding a separately purchased female socket is not part of this design.

| J3 pad, left-to-right in LCD/front view | Net | Routed ESP32 GPIO / role |
|---:|---|---|
| 1 | LCD_RST | GPIO9 |
| 2 | LCD_CS | GPIO8 |
| 3 | LCD_DC | GPIO7 |
| 4 | LCD_MOSI | GPIO4; display label SDA |
| 5 | LCD_SCK | GPIO2; display label SCL |
| 6 | GND | System ground |
| 7 | SYS_SW | Switched display-module supply |

Pad positions run X=92.38 to 107.62 mm at Y=124.75 mm. Relative to the round-body center, the row is centered at (0,+24.75) mm and spans 15.24 mm. The supply is not the regulated 3.3 V net; it is intended for the purchased 3–5 V display module, with its onboard circuitry.

The user's alignment choice is retained. The CAD documentation derives the exact row center from the supplied dummy-pin area rather than an individually measured pin drawing. Therefore recorded evidence establishes CAD alignment and standard pitch, not an independently measured physical mating result. Before fabrication, a physical/1:1 template check should confirm the absolute row offset, actual pin section and protrusion; this does not require redesigning the chosen interface or asking the user to choose it again.

**Remote buttons**

| Connection | Native pad1 / pad2 position (mm) | Red pad1 | Black pad2 |
|---|---|---|---|
| J5 POWER | (89.73,109.70) / (92.27,109.70) | GATE | GND |
| J6 GAME1 | (89.73,112.90) / (92.27,112.90) | GAME1_BUTTON | GND |
| J7 GAME2 | (90.23,116.10) / (92.77,116.10) | GAME2_BUTTON | GND |

All three pairs sit toward the lower left in the LCD/front view. All are excluded from factory BOM and placement output. They are solder holes for remote normally-open switches, not onboard switches or removable shunts. Their black returns go to system GND; battery J1 uses the distinct raw-cell negative CELL_N through the protection subsystem.

R29/R30 are a separate issue: they are factory-fitted zero-ohm routing links connecting GAME1/GAME2 to GAME1_BUTTON/GAME2_BUTTON. They do not replace the remote wire pairs. Relocating or eliminating these links during a local reroute must preserve the button connections; simply depopulating them disconnects the game buttons.

**Front parts and sandwich spacing**

Native PCB data confirms four fitted front components:

| Ref | Value | Function from pad nets |
|---|---|---|
| R3 | 100 kΩ, 0402 | Q2_BASE to GND |
| R4 | 470 Ω, 0603 | GATE to Q2_COL |
| R29 | 0 Ω, 0603 | GAME1 to GAME1_BUTTON |
| R30 | 0 Ω, 0603 | GAME2 to GAME2_BUTTON |

The earlier exact-board mechanical review found these four bodies clear of the supplied LCD underside model at the conceptual 2.5 mm board-face gap. With maximum body height and 0.15 mm solder allowance it reports 1.95 mm clearance at R3 and 1.80 mm at R4/R29/R30. The nominal assembly model reports zero controller/LCD solid intersection and 1.5 mm clearance under the modeled 1 mm LCD rear blocks.

This supports retaining the established sandwich layout. It does not establish final pin-tail, solder-fillet, spacer, warpage, insulation or enclosure/cable-shell clearance. Moving the four components rearward supports one-face factory assembly and removes their height from the gap; it does not eliminate the space occupied by LCD underside components or soldered pins.

**USB and local assembly**

J2 has sixteen through-hole signal contacts plus four plated shield slots. Its current footprint is not the cheaper hybrid connector used in the quote proxy. The source-bound mechanical review records centered top projection 2.45 mm beyond the circular edge and marks USB cable-shell/enclosure fit unverified. The old `reference/usb_part_contract.json` retains coordinates from an earlier design, so its old 2.36 mm overhang and Top-side position must not be substituted for this native B.Cu board readback.

Nominal PCB thickness is 1.6 mm in the actual board. Retaining GCT retains its existing footprint and mechanical basis. The cheaper candidate's 0.8 mm drawing issue is unresolved and is not made compatible merely by retaining the USB center. The budget fallback avoids depending on that substitution until its real dimensions are qualified.

Battery J1 also remains an empty two-hole wire landing. NTC J4 and UART J8 are rear solder/probe lands rather than factory-fitted connectors. No onboard user buttons or indicator LEDs are fitted; D1 is a functional diode and the LCD retains its own backlight.

The mechanical boundary should be frozen during cost optimization: preserve J3 pad coordinates/order, J5/J6/J7 positions and roles, the keyhole outline and mounting alignment, and the chosen USB exit. Concentrate layout changes on replacement power components, ordinary-via thermal construction and the four front resistors. Factory assembly and local LCD/button/battery attachment already have a clear boundary.

Evidence: [routed project README](../simcircle_lcd_mate_routed/README.md), [mechanical review](../simcircle_lcd_mate_routed/reference/layout_review/mechanical_review.json), [front clearance review](../simcircle_lcd_mate_routed/reference/layout_review/front_component_gap.json), [assembly model report](../simcircle_lcd_mate_routed/mechanical/assembly_fit_report.json), [LCD mechanical contract](../simcircle_lcd_mate_routed/reference/lcd_mechanical_contract.json).
