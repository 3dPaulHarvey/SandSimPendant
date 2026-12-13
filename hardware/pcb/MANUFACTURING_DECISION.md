**Selected direction: JLCPCB Standard assembly, original keyhole outline, and direct LCD pin mating.** Recorded December 10, 2026 from the user's supplier and shape decision.

The subsequent [pre-routing purchase-readiness audit](prepurchase_audit/README.md) confirms the existing outline/LCD/button arrangement should be retained and the old routed PCB used for a targeted revision. Plain assembly options are preferred; no optional rush, storage, shipped stencil or factory programming. One-face placement and ordinary-via construction still require implementation in the real design.

JLCPCB is the preferred supplier based on the checked fabrication, assembly and sourced-part evidence. PCBWay's full sourced-parts total remains unquoted, so this is a practical selection based on current evidence rather than a claim that JLC is cheaper for every possible order.

Retain the measured 37 mm circular body, 23 mm-wide lower tab and 45.5 mm overall height. The lower tab retains the seven-pin LCD landing at nominal 2.54 mm pitch. Preserve the existing pin order and matching firmware mapping. The absolute header-row position, hole/pin fit and sandwich spacing still need checking against the physical LCD; the provided model used dummy pins.

Drop the pure 40 mm circular controller from the active design path. In the studied 5–50-device arrangements it did not demonstrate an additional controller per chosen common panel size. It reduced panel area and JLC fabrication by only $0.40/$1.10/$2.20 per whole batch at 20/30/50 devices. The direct LCD connection is more valuable for this design than that small saving. This conclusion concerns the checked arrangements, not a proof that all possible packings have identical capacity.

| Common panel envelope | Keyhole copies demonstrated | Circular copies demonstrated | Devices from five panels |
|---|---:|---:|---:|
| 100 × 100 mm | 4 | 4 | 20 |
| 100 × 150 mm | 6 | 6 | 30 |
| 100 × 200 mm | 8 | 8 | 40 |
| 150 × 150 mm | 9 | 9 | 45 |
| 100 × 250 mm | 10 | 10 | 50 |

Panel figures are space/pricing studies. Keyhole fits use the original approximately 2.45 mm USB body overhang and tight tolerances. Tabs, supports, fiducials, assembly access and final tolerances can require slightly larger carriers. Two-up panels remain a candidate for ten prototypes, but their observed fabrication cost was slightly higher than ten separate boards. Quantity and final panel format are not selected by this decision.

Preserve these design requirements:

- Two copper layers; target factory components on the face away from the LCD to reduce assembly cost and sandwich height.
- Bare ESP32-S3, onboard IMU and the cost-optimized electronics as the next implementation baseline.
- USB exits at the top; retain suitable overhang while validating the selected connector's footprint, anchors and 1.6 mm board compatibility.
- Three pairs of through-hole solder connections for remote buttons, toward the lower left in the LCD/front view.
- Factory fits the controller electronics. LCD, battery and remote buttons are attached locally; firmware flashing and functional testing remain local.
- No onboard indicator LEDs. The LCD backlight remains part of the purchased screen.
- Ordinary vias/tenting are the cost target. Omitting premium filled/capped thermal vias requires a valid pad, thermal and soldering design.

OSP remains a cost-saving finish candidate, with final process acceptance and prompt local soldering to be considered. It is not locked by the supplier/shape decision. The original GCT USB remains the budget fallback until a cheaper alternative is qualified.

The current routed prototype predates the optimized BOM and still has four LCD-facing passives and filled/capped thermal holes. Selecting this direction does not make that existing prototype the single-face low-cost production release. Only decision and research documents were updated in this step; routing, component replacement and manufacturing files remain unchanged. Quote-only and legacy files are not the optimized production design.

[Pricing and panel study](panel_cost_study/README.md) · [Detailed cost evidence](panel_cost_study/cost_model/PANEL_PRICE_COMPARISON.md) · [Existing routed prototype](simcircle_lcd_mate_routed/README.md)
