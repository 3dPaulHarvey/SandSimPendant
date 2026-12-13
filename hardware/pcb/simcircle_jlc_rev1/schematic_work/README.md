# JLC revision schematic and BOM

This directory is the schematic/BOM handoff for the JLC revision. The source project at `../../simcircle_lcd_mate_routed` has not been edited. The integrated board and its final fabrication exports belong in the parent revision directory.

Run from the repository root:

```powershell
python hardware/pcb/simcircle_jlc_rev1/schematic_work/build_schematic.py
```

The builder preserves the source schematic root UUID and existing component UUIDs, replaces the converter and protection FET pin definitions, updates exact MPN/JLC metadata, and creates the new feedback components. It then exports a native KiCad XML netlist, compares every connected pin against `design.json`, and runs KiCad ERC with the existing project checking policy. It does not move or route a PCB.

The current output has **84 parts, 72 factory-fit references, and 58 connected nets**. All factory parts target the rear component face. Native netlist comparison passes and KiCad ERC reports **zero violations**. The inherited ignored ERC categories are `single_global_label`, `four_way_junction`, `simulation_model_issue`, and `footprint_filter`; no electrical-error exclusions were added. The schematic PDF and previews were visually reviewed.

## Electrical changes

- U4: TPS63802DLAR, JLC C2845237. EN and VIN connect to SYS_SW; MODE connects to GND for automatic PFM/PWM. AGND is GND; FB is REG_FB; PG has an explicit no-connect. There was no `3V3_EN` net in the source circuit.
- R31/R32: 56k/10k feedback divider, 3V3 to REG_FB to GND. C19/C24 are removed and the obsolete VINA net disappears.
- L1: Murata DFE201612E-R47M=P2. C22/C23: 22uF, 25V, X5R.
- Q4/Q5: CSD13202Q2, with the eight physical land numbers reflected in both the schematic and netlist. The source pads are 4/7, gate is 3, and drain pads are 1/2/5/6/8. Q4 source is CELL_N; Q5 source is SENSE_IN; their drains share FET_MID.
- R25/R26: HoLLR2512-3W-15mR-1% sense resistors.
- U1/U3 use the power-library team's ordinary plated-hole thermal footprints with mask islands/tenting and segmented paste. No filled/copper-capped vias are requested by these footprints. Assembly/process and thermal validation remain required.
- J2 is now GCT USB4110-GF-A, C5143397: a top-mounted all-SMT USB-C receptacle with four SMT shell anchors and two NPTH locating holes. It replaces the USB4085's component-PTH annular-ring conflict and removes factory manual soldering. Its signal assignments and schematic UUID are unchanged; the board integrator relocates it for a smaller top-edge overhang. U5 remains USBLC6-2P6, C15999, preserving the original SOT-666 routing basis. These deliberately differ from the lowest-price draft candidate BOM.
- Lower-cost passives, crystal, and small transistors follow the saved exact-part catalog evidence. Q2/Q3 retain their original pin functions but use the CJ MMBT3904 part.

ESP32/IMU pin assignments, the aligned J3 LCD connection, J5/J6/J7 remote-button connections, charger functions, and firmware net assignments are retained. R29/R30 remain fitted crossover links. The final board integration assigns all new positions.

R13 is 8.66k, programming about 103mA nominal charging current. The unchanged default USB input-current setting is 100mA total; operating load can reduce available charging current. No higher cell charge rate is approved by this BOM.

## Integration

Use `design.json` as the explicit pin/net contract, `simcircle_jlc_rev1.kicad_sch` as the editable schematic, `simcircle_jlc_rev1.net` for independent native net checks, and `jlc_bom.csv` for the factory-fit grouped BOM. All symbols and nonstandard footprints are included locally and the library tables use `${KIPRJMOD}`.

The parent integrator must synchronize final PCB positions and any subsequently changed footprint names into its final manifest, then check PCB-to-schematic net parity. Positions in this handoff intentionally retain the source placement except placeholder positions for R31/R32 inherited from the removed capacitors. They are not a final placement recommendation. The builder writes only this handoff directory and can overwrite local integration edits here; integrate into the parent directory.

Saved catalog evidence supplies exact JLC codes and datasheet links; it does not reserve stock or constitute an assembly quotation. A clean schematic check proves native connectivity consistency, not hardware operation, cell safety qualification, or manufacturing acceptance. Final routed DRC, thermal/paste review, firmware verification and prototype bring-up remain separate integration work.

Primary replacement references: [TPS63802 datasheet](https://www.ti.com/lit/ds/symlink/tps63802.pdf), [CSD13202Q2 datasheet](https://www.ti.com/lit/ds/symlink/csd13202q2.pdf), and the adjacent `../power_library/power_contract.json`.
