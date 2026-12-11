# Complete SimCircle wiring

The current accepted circuit from [FINAL_WIRING.md](../../../FINAL_WIRING.md),
redrawn on 2026-12-07 with larger bold labels, short notes, direct signal runs,
and a separate outer power rail. Created directly as vector artwork; no Fritzing
is needed. All labels are at least 28 SVG units, with GPIO labels at 32.

- [PNG preview](simcircle-complete-wiring.png)
- [Editable, zoomable SVG](simcircle-complete-wiring.svg)
- [One-page A3 landscape PDF](../../../output/pdf/simcircle-complete-wiring.pdf)

## Physical GPIO wiring with board photos

- [Photo wiring PNG](simcircle-photo-wiring.png)
- [Photo wiring SVG](simcircle-photo-wiring.svg)
- [Two-page A3 PDF: photo guide + full circuit](../../../output/pdf/simcircle-photo-wiring.pdf)

The photo guide shows the **front with USB at the top**. Every colored wire ends
at its actual header hole: eleven GPIO signals, ESP 3V3, and GND. A separate rear
close-up shows switched Q1 drain feeding B+, LCD VCC, and IMU VCC, plus B- joining
common ground. Page 2 retains the complete latch circuit and component values.
These are reference photos of the Super Mini layout; match the printed labels
on the installed Aideepen board. The main circuit drawing above still groups
ESP terminals by function rather than physical placement.

Original photos and sources are recorded in [reference/README.md](reference/README.md).
The image assets are embedded in the SVG and PDF; wires and labels remain vector.
All 13 photo routes are checked against the accepted terminal manifest and saved
in [photo-connections.json](photo-connections.json). The PDF is rendered and
visually checked with Poppler, including the photo transparency and rear crop.

To rebuild both diagrams:

```powershell
python .\assets\wiring\full-system\build_diagram.py
python .\assets\wiring\full-system\build_photo_diagram.py
```

## Full circuit drawing

Includes the LiPo, LP0701 Q1, two 2N2222s, R1-R5, the Schottky D1, one ESP32-S3,
GC9A01 LCD, GY-521 IMU, and three momentary switches. Onboard circuitry is not
expanded. This is a functional wiring drawing, not a physical header
layout, breadboard placement, or manufacturing footprint.

All GND symbols share one electrical node. Dots mark junctions. The wiring is
routed without crossings. The LCD/IMU use switched Q1 drain, while R5 uses ESP 3V3.
D1's band faces Q1 gate. The installed diode is believed to be BAT85, not
positively identified. Transistor lead numbers follow the accepted reference
and the owner's confirmed Q2/Q3 pin order.

The drawing contains **19 external nets and 55 terminal connections**, recorded
in [connections.json](connections.json). It includes no proposed startup
capacitor or other uninstalled revision. Older files in the sibling Fritzing
folder remain historical and are not overwritten.

Rebuild with:

```powershell
python .\assets\wiring\full-system\build_diagram.py
```

The generator uses SVG primitives, ReportLab/svglib for the vector PDF, and
PyMuPDF for its PNG preview. Segoe UI Bold is embedded in the PDF from Windows
fonts. The rendered PDF is also checked with Poppler. The redesign
preserves all 19 nets and 55 terminal connections from the accepted drawing.
No firmware or electrical wiring was changed.
