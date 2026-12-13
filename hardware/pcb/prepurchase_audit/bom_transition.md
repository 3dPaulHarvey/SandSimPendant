**The existing board is a useful routed starting point, but the quoted low-cost JLC design has not been implemented in it.** Most proposed substitutions preserve the nominal package and can retain local copper after part/land-pattern review. The converter, protection FETs and ESD package are genuine circuit/layout changes; the cheap USB remains optional and unqualified on the selected board thickness. Audit performed December 10, 2026. No production CAD, source BOM or firmware was modified.

Compared inputs: [existing design contract](../simcircle_lcd_mate_routed/design.json), [existing assembly BOM](../simcircle_lcd_mate_routed/assembly_bom.csv), [proposed priced BOM](../cost_optimization/candidate_bom.json), [cost-study qualifications](../cost_optimization/README.md), and [quote-proxy limitations](../final_price_research/quote_only/README_NOT_FOR_PRODUCTION.txt).

**What changed in the proposed BOM**

Both old and proposed BOMs fit 72 components. Fourteen existing references keep the exact MPN; 56 change MPN; C19/C24 are removed and R31/R32 are added. Of the 70 existing references carried into the proposal, six explicitly require different land patterns (U4, L1, Q4, Q5, U5, J2). The other 64 have the same nominal package family, including 14 exact retained MPNs and 50 replacement MPNs. This is a parts classification, not a claim that 64 placements or any particular percentage of tracks can remain: converter support placement, thermal design and front-side parts still change.

Every existing/candidate MPN, reference, footprint/package and routing implication is recorded in [bom_transition_by_reference.csv](bom_transition_by_reference.csv), including removed components. The exact unchanged MPN references are C1, C17, C18, C20, C21, C11, C12, L2, Q1, R15, U1, U2, U3 and U6.

| References | Existing → proposed exact part | Physical/electrical consequence |
|---|---|---|
| U1 | ESP32-S3FH4R2 → same; JLC C3013940 | Keep processor, 4 MB flash/2 MB PSRAM, pin assignment and existing firmware memory profile. Signal fanout is a reuse candidate. Exposed-pad ground/thermal construction remains affected by removing premium via fill. |
| U2 | ICM-42670-P → same; C3288646 | Keep sensor, orientation and driver. Current catalog matching requires JLC Standard and X-ray; one placement side does not make this part Economic eligible. |
| U3 | BQ24074RGTR → same; C54313 | Keep power-path and temperature-sense architecture. Ground/thermal pad requires a valid non-filled-via solution if pursuing the cheap process. |
| U6 | BQ29700DSER → same; C183096 | Protection IC retained; surrounding protection threshold and FET topology cannot be accepted solely from that retention. |
| U4 | TPS63021DSJR → TPS63802DLAR; C2845237 | Original 14-pin plus pad fixed-output layout becomes a different 10-pin adjustable-output device. New symbol, land pattern, feedback and current-loop layout. |
| L1 | XFL4020-152MEC → DFE201612E-R47M=P2; C668312 | 1.5 uH, roughly 4 mm coil becomes 0.47 uH, 2.0 × 1.6 mm family. Requires new footprint and converter loop placement. |
| C19/C24; R31/R32 | Remove C19/C24; add 0603WAF5602T5E (C23206) / 0603WAF1002T5E (C25804) | Remove obsolete converter support parts; add 56k/10k output divider. C20/C21 keep 10 uF MPN but their locations still follow new input-loop design. |
| C22/C23 | GRM31CR61A226KE19L → CL31A226KAHNNNE; C12891 | Same nominal 1206 footprint, 22 uF candidate now 25 V. Effective capacitance under operating voltage/temperature and new converter output placement need checking. |
| Q4/Q5 | SiSA40DN-T1-GE3 → CSD13202Q2; C187839 | Vishay PowerPAK 1212 becomes TI specialized 2 × 2 mm land pattern; pin mapping changes. Requires protection-area rerouting and fault/operating validation. |
| R25/R26 | WSL2512R0330FEA18 → HoLLR2512-3W-15mR-1%; C2985715 | Nominal 2512 size retained, but 33 mOhm changes to 15 mOhm. Deliberately changes overcurrent trip, pulse stress and voltage drop. Existing sense-copper resistance contributes to trip behavior. |
| U5 | USBLC6-2P6 → USBLC6-2SC6; C7519 | Same ST two-line ESD family, SOT-666 to larger SOT23-6L. New package and local USB/ground-return routing. |
| J2 | USB4085-GF-A → TYPE-C 16PIN 2MD(073); C2765186 | Proposed new hybrid SMT connector needs new geometry, mapping and anchoring. Its drawing recommends 0.8 mm board; 1.6 mm process/retention is unresolved. **Use original GCT fallback to preserve this established mechanical region unless a replacement is qualified.** Current landed budgets include that fallback. |
| Y1 | ECS-400-10-37B-CKY-TR → 7D040000I01; C648973 | Same 2016-4, 40 MHz/10 pF nominal, but candidate stability/temperature range is narrower. Pad role and oscillator startup/drive still require review; not a proven equivalent. |
| L3 | LQG15HS24NJ02D → SCW1005C24NJST; C330863 | Same 0402/24 nH nominal; different parasitics require oscillator qualification. Original Murata catalog stock was zero in saved evidence. |
| R13 | RT0603BRD078K87L → RC0603FR-078K66L; C141682 | Same 0603; 8.87k 0.1% to 8.66k 1% changes nominal programmed charging from about 100.34 to 102.77 mA. No reroute required solely for the value change. This does not increase the firmware's total 100 mA USB input default. |
| Q2/Q3 | MMBT3904,215 → MMBT3904(RANGE:100-300); C20526 | Same SOT23 and reviewed 1B/2E/3C mapping; latch bias/leakage still checked. Likely copper-preserving substitution. |
| D1 | BAT54GW,115 → BAT54W; C7502705 | Same SOD123 candidate. Preserve pad1 cathode/pad2 anode, low off-state leakage and body envelope. |
| R3/R4/R29/R30 | Same nominal packages, cheaper resistor MPNs in CSV | They remain front/LCD-facing in the original route. Move R3/R4 to the component face and reroute/relocate R29/R30 crossover paths for the one-face cost target. R29/R30 are internal zero-ohm crossovers, not the user's remote-button connections. |

The remaining 0402/0603 resistors and ceramic-capacitor substitutions are documented by exact MPN in the CSV. Nominal value/package matches allow substantial local reuse, but maximum body dimensions, power/voltage ratings, dielectric/DC-bias, pin polarity and the few under-body routed corridors must remain valid. No generic package name proves those conditions. The original component MPN is not automatically the cheapest or still stocked; likewise changing a manufacturer name does not inherently require moving a trace.

**Primary-source pin checks for the real replacements**

TI TPS63802 DLA mapping is 1 EN, 2 MODE, 3 AGND, 4 FB, 5 PG, 6 VOUT, 7 L2, 8 GND, 9 L1 and 10 VIN. EN and MODE cannot float. The old U4 has different supply/control connections and no equivalent feedback-divider footprint. Treat the whole local converter loop as a redesign while retaining its upstream/downstream system interfaces where suitable. [TI TPS63802 datasheet](https://www.ti.com/lit/ds/symlink/tps63802.pdf)

The CSD13202Q2 is especially easy to mis-footprint: JLC labels it SON-8, while TI lists six peripheral leads and two inner thermal lands. Its gate is 3; source is 4 plus inner land 7; drain is 1/2/5/6 plus inner land 8. The old Vishay connection contract uses gate 4, source 1/2/3 and drain 5. Do not reuse the old symbol-to-pad numbering or a generic SON-8 footprint. TI requires the thermal lands soldered. Its 76 A headline pulse rating is specified for 10 microseconds, which is not proof of surviving the protection controller's longer fault interval. [TI CSD13202Q2 datasheet](https://www.ti.com/lit/ds/symlink/csd13202q2.pdf), [saved pin drawing](CSD13202Q2_page1.png), [saved package drawing](CSD13202Q2_page8.png)

ST's P6/SC6 variants preserve the functional pin roles 1/6 I/O1, 3/4 I/O2, 2 ground and 5 VBUS, but their physical land patterns differ. Keeping the original P6 would preserve more of the current USB area; the proposed SC6 saves approximately $0.108 per board at the saved ten-board tier. That small saving should not drive a broad layout disturbance. [ST USBLC6-2 datasheet](https://www.st.com/resource/en/datasheet/usblc6-2.pdf)

**Factory options and the user's connections**

JLC Standard is the appropriate selected service, because the saved exact-part matcher marks the ICM-42670-P Standard-only. Standard supports single and double placement sides and requires rails/fiducials; these process features are not decorative extras. Avoiding a second component face remains useful even though it does not unlock Economic for this BOM. Keep assembly, process stencil, necessary inspection and qualified USB soldering. [JLC assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)

Ordinary green mask, 1.6 mm FR4, two copper layers, 1 oz copper, ordinary tented vias and normal lead time remain the plain cost target. The 28 original selectively filled/capped thermal holes are not an optional checkbox on unchanged copper: removing that process requires changing the relevant pads/holes and validating solder and heat paths. The quote proxy deleted all routing/nets and in-pad holes, so its low process price does not demonstrate a working substitute.

OSP is a plausible cheaper flat finish for the final compatible job and prompt local soldering; ENIG may remain sensible for longer storage. Do not add rush service, a separately delivered stencil, storage, factory firmware programming or optional functional test when the user plans local flashing/test. Mandatory manufacturing inspection must not be removed. Rail removal/depaneling is a minor optional cost, but supported local separation and shipping weight decide whether omitting it actually saves money.

J3 is seven plated LCD solder holes, not a purchased board-to-board connector in this BOM. Preserve its current 2.54 mm pitch and pin order. Its absolute position came partly from dummy CAD pins and still requires actual display fit verification. J5/J6/J7 remain the three remote-button pairs, and J1 remains the battery wire landing. These are PCB lands for the user's local soldering, not factory-populated button/header parts. Factory fitting the remote buttons or LCD is not in scope.

**Sourcing and release status**

All 42 proposed exact part types were matched in the earlier JLC quote, with nominal stock sufficient for 50 boards before attrition. These are unreserved December 10 snapshots, not a new stock guarantee. The smallest saved counts include U6 363, Q4/Q5 1,012 available and U5 1,426. Purchasing/attrition allowances were already included in later price models. Exact original SiSA40DN sourcing remains unquoted; it cannot be assumed free or immediately available.

The converter change has meaningful savings: at ten-board tiers the original U4 plus coil alone was about $5.00 versus about $1.32 for the proposed whole converter. Its effort is justified more clearly than a ten-cent ESD change. The protection change also saves materially but remains conditional on hot/depleted-cell operating margin and fault-pulse/SOA checks. The battery's 25C marking does not establish permissible charge current; no higher 200/250 mA charging selection is approved by the evidence.

The old routed design can be used as a prototype engineering baseline and supplied for a supplier-specific review, but it is not yet the accepted low-cost JLC manufacturing release. The proposed cost BOM cannot be sent with the old Gerbers/CPL. At minimum, finish exact footprint and qualification choices, apply the selected changes to a matching schematic/board, resolve single-face placement and thermal-via construction, rerun electrical/manufacturing checks, and export the matching Gerber/drill/BOM/CPL package. Keep the LCD, IMU, processor and unaffected signal routes stable wherever those local changes allow.

No inventory was purchased, vendor contacted, CAD altered or traces rerouted during this audit.
