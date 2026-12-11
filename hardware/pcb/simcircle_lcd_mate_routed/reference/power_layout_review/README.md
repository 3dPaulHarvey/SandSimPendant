These reports describe the exact [staged PCB](../../simcircle_lcd_mate.kicad_pcb); [the manifest](review_manifest.json) binds the board, source evidence and each report by SHA-256.

- [Power review](power_layout_review.md): preserved topology, measured negative copper, charger setting, capacitor and system-ground-return limitations.
- [USB review](usb_layout_review.md): trace lengths, vias and reference-ground coverage; impedance and compliance remain unqualified.
- [Native readback](power_readback.json), [geometry](board.geometry.json) and the companion measurement JSONs retain the underlying evidence.
- [Independent placement/copper review](../layout_review/README.md) covers full quiet regions, ordinary via-to-SMT separation and provisional LCD clearance.

All final-board source paths are relative to this folder. The historical baseline hash is provenance only; the historical PCB is not needed to read these reports. No PCB, schematic, firmware or charging setting was changed by this review.
