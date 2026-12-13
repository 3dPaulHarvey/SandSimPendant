# JLC-02 • Drill selection and fee check

## Decision

For a fresh prototype, target **0.30 mm drilling with the original 0.45 mm copper diameter** for the 88 small routing vias. Keep their locations, all other vias, all component holes, the 13 thermal holes and the 37 × 45.5 mm outline unchanged. Keep full flying-probe testing. Request ordinary solder-mask tenting, with no plugging, filling or capping. This is conditional on manufacturer confirmation for the exact drill, mask and paste files. JLC-01 still contains 0.20 mm drills. Never quote those files as 0.30 mm.

This combination has a 0.075 mm radial copper ring, down from 0.125 mm. JLC's [drilling table](https://jlcpcb.com/capabilities/pcb-capabilities) lists 0.10 mm diameter difference, with 0.15 mm preferred. The proposed 0.45 minus 0.30 equals 0.15 mm. That check does not cover registration, finished-hole tolerance or actual production acceptance. Use a targeted rule for those 88 specified vias or audit the complete inventory if the project minimum changes. Keep 0.125 mm or better on the other vias, 0.127 mm default net clearance, 0.20 mm hole clearance, 0.35 mm edge clearance and 0.15 mm minimum track width. Keep the small-via schedule and all 13 thermal features separate.

If the factory can accept the original 0.20 / 0.45 mm vias at the same price and with the intended mask process, prefer the wider original ring. Their published surcharge language uses a pad diameter strictly below 0.45 mm. The quote preset with a 0.20 mm drill explicitly shows **smaller** pads. There is no confirmed waiver for the original two-layer job. If both options fail review, preserve the original rule and revisit layout rather than misrepresent drill size.

## Live calculator • December 12, 2026, Pacific time

I entered nominal dimensions in a new [JLCPCB calculator](https://cart.jlcpcb.com/quote) tab. Two layers, FR-4 TG135, 37 × 45.5 mm, 25 single boards, green, 1.6 mm, 1 oz, white print, OSP, consumer product. These USD amounts are web prices for bare boards only. No file upload, panel, freight, tax, assembly, cart edit or submission occurred. The calculator explicitly required a Gerber upload to proceed to assembly.

| Setting | Engineering + boards | Covering | Hole size | Kelvin | Review | Total |
|---|---:|---:|---:|---:|---:|---:|
| 0.30 / 0.40 or 0.45 preset, tented | 8.10 | 0 | 0 | 0 | 0 | **8.10** |
| 0.20 / 0.30 or 0.35 preset, forced plugging | 8.10 | 16.61 | 17.59 | 17.10 | 0 | **59.40** |
| Return to 0.30 preset, Kelvin still selected | 8.10 | 0 | 0 | 17.10 | 0 | **25.20** |
| 0.30 preset, Kelvin off, production file review on | 8.10 | 0 | 0 | 0 | 1.05 | **9.15** |

**$51.30 is the measured difference between presets** with identical review settings. On this form the Kelvin test stayed selected after the drill change. Recheck Advanced Options explicitly. Full flying probe remains enabled. JLC [explains the small-hole surcharge](https://jlcpcb.com/help/article/in-what-cases-will-there-be-charged-extra) and its [via covering restrictions](https://jlcpcb.com/help/article/pcb-via-covering).

The privately saved 25-controller assembly draft had $72.01 of fabrication, including $54.66 from these lines and a $12.30 board line instead of $4.10. Removing those three draft charges alone would leave $17.35. The two amounts come from different configurations. Do not replace the assembled order's fabrication subtotal with $9.15 or deduct both sets of charges.

## Native KiCad 10.0.6 checks

[Script](check_vias.py) and [results](summary.json) use temporary copies, fresh zone fills, all errors and warnings, all-track errors and schematic parity. The test uses the JLC-01 connector. [USB combined tests](../usb/native_drc.json) repeat the critical cases with the proposed J2 land geometry. No trace changes, ignored checks or saved CAD variants. All cases had zero unconnected items and zero schematic parity errors.

| Drill / pad (mm) | Tested minimum ring | Native violations |
|---|---:|---:|
| 0.20 / 0.45 control | 0.125 | 0 |
| 0.30 / 0.45 original ring rule | 0.125 | 88 ring violations |
| **0.30 / 0.45 candidate** | **0.075** | **0** |
| 0.30 / 0.46 | 0.080 | 6 |
| 0.30 / 0.47 | 0.085 | 15 |
| 0.30 / 0.49 | 0.095 | 143 |
| 0.30 / 0.50 | 0.100 | 259 |
| 0.30 / 0.55 | 0.125 | 351 |

The earlier estimate of four tight vias at 0.50 mm ignored the native default net-class clearance of 0.127 mm and used the general 0.10 mm floor. It also counted locations rather than native violation records. The native results supersede it. The two mixed-diameter controls also failed. Entry counts are reports, not reroute counts.

Before fabrication verify CAM retains the U1/U3 thermal mask islands and segmented paste, with no positive mask expansion erasing the nominal 0.05 mm overlap. Request 0.10 mm stencil review. Confirm hole sizes, mask registration, electrical testing, rails, tooling and depanel handling. Regenerate the drill list, assembly drawing and placement file from the actual new revision and recheck it independently.
