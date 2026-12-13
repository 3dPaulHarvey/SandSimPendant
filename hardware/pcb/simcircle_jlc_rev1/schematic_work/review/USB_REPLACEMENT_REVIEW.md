# USB replacement qualification and outline tradeoff

The original USB4085 footprint cannot meet the published two-layer component-PTH ring and copper-spacing minima simultaneously at its 0.40mm signal drills and 0.85mm pitch. A full 0.18mm ring requires at least 0.76mm copper diameter; adjacent lands would then have only 0.09mm spacing. Asymmetric shaping cannot preserve a full radial ring while increasing the gap. The manufacturer recommends 0.40mm holes; changing them without a qualified insertion/tolerance calculation is not an accepted fix.

The selected replacement is **GCT USB4110-GF-A, JLC C5143397**, using the local `SimCircle_JLC:USB_C_GCT_USB4110_JLC_NPTH020` adaptation of KiCad's `Connector_USB:USB_C_Receptacle_GCT_USB4110`. Its 16 contact identities occupy 12 physical signal/power lands, plus four SMT shell lands. It has two 0.65mm NPTH locator holes and no component PTH joints. It is a top-mounted part whose shell retention does not depend on board thickness. [Manufacturer product page](https://gct.co/connector/usb4110), [drawing](https://gct.co/files/drawings/usb4110.pdf), [JLC listing](https://jlcpcb.com/partdetail/C5143397)

The current manufacturer drawing, revision B4 dated 2024-05-22, was downloaded and visually compared with the stock KiCad land pattern. The signal coordinates, widths/length, locator positions, shell-land positions and sizes match; KiCad uses rounded corners. Native DRC at the new 0.20mm hole rule then revealed only 0.1944mm from each NPTH locator to an outer GND land. The local adaptation shortens A1/B12/A12/B1 from 1.15 to 1.10mm and shifts their local centres from y=−3.680 to −3.705mm, preserving the rear edge at −4.255mm. The 0.05mm shortening and 0.025mm centre shift fit the drawing's ±0.05mm PCB-layout tolerance, preserve all contact identities and hole coordinates, and raise that clearance to about 0.244mm. All other copper geometry is unchanged. No different-net signal gap is below 0.20mm.

| Geometry in unflipped native footprint | Value |
|---|---|
| Nominal body envelope | x = ±4.47mm, y = ±3.675mm |
| Mating mouth | y = +3.675mm |
| Overall metal width / mounted height | 11.30mm / 3.26mm |
| Signal row | y = −3.68mm; length 1.15mm, except the paired outer GND lands described above |
| Small / paired power-ground pad width | 0.30mm / 0.60mm |
| Shell lands | x = ±5.11mm; y = −3.105mm and +0.825mm; size 2.18×2.00mm |
| Locator holes | x = ±2.89mm; y = −2.605mm; diameter 0.65mm |

Pin/net assignments are unchanged: A1/A12/B1/B12/SH → GND; A4/A9/B4/B9 → VBUS; A5 → CC1; B5 → CC2; A6/B6 → USB_DP; A7/B7 → USB_DM; A8/B8 remain unconnected. The paired power/ground identifiers share their physical lands; both identities remain in the schematic/netlist.

Fresh JLC API evidence reports `smtWeld`, 13,046 available, no mandatory X-ray flag for this connector, and unit prices of $1.1246 at 10/25-board usage and $0.9808 at 50. These are unreserved material prices, not an assembly quote. The exact response is `catalog/C5143397.json`.

**Mechanical tradeoff:** the forward shell-pad edge is only 1.85mm behind the mouth. The selected rear-face footprint origin `(100.00, 84.85)` with native angle 0° gives approximately **0.325mm centreline metal overhang** on the unchanged outline, substantially less than the original connector's roughly 2.45mm. This keeps the SMT anchors supported. The connector still exits at the top; the enclosure opening must follow the new position.

USB4105 was checked as a hybrid alternative. Its front copper edge is only 1.70mm behind the mouth, and the narrower shell-pad spread yields approximately 0.70mm permissible overhang on the same outline—not 2mm or more. Its default 0.95mm and optional 1.20mm stakes also do not establish a fully qualified 1.6mm-board solder-fill process from the drawing alone. The default C3020560 reported 112 available; the longer-stake C5184243 reported zero available. It does not justify adding the hybrid assembly uncertainty for only about 0.3mm more overhang. [USB4105 product/drawing source](https://gct.co/connector/usb4105)

USB4110 is the selected replacement. Its schematic/BOM handoff preserves J2's schematic path and every USB net. Root is applying the stated geometry and routing it into the main board. No main-board file was edited by this review.

To fit the supported USB anchor courtyard, C26 moves to the existing C1525 100nF 16V X7R 0402 family, appropriate to this 5V-only non-PD input. R23/R24 both move to UNI-ROYAL 0402WGF5101TCE / C25905, 5.1kΩ 1%, 62.5mW. Even a full 5V across one resistor dissipates only about 4.9mW. C15 retains its 2.2uF 10V X7R 0603 part; its physical relocation avoids an unnecessary smaller-package capacitance compromise. These changes preserve topology and reduce the BOM to 41 codes with 72 fitted components.
