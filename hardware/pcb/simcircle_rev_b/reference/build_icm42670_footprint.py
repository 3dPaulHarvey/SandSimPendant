"""ICM-42670-P land pattern from TDK DS-000451 + AN-000262.

Preserves standard KiCad body/courtyard/model, replaces IPC-expanded lands with
manufacturer same-as-contact lands and adds the central copper keepout.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(r'C:\Program Files\KiCad\10.0\share\kicad\footprints\Package_LGA.pretty\LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y.kicad_mod')
OUT = HERE.parent / 'SimCircle_RevB.pretty' / 'ICM42670P.kicad_mod'
text = SRC.read_text()
text = text.replace('LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y', 'ICM42670P', 1)
text = text.replace('(size 0.625 0.35)', '(size 0.475 0.25)')
text = text.replace('(size 0.35 0.625)', '(size 0.25 0.475)')
text = text.replace('(attr smd)', '(attr smd)\n\t(solder_mask_margin 0.05)\n\t(solder_paste_margin 0)')
keepout = '''
    (zone
        (layer "F.Cu")
        (uuid "5c0d51f8-03bb-4785-9f98-ed22e54b90fd")
        (hatch edge 0.25)
        (connect_pads (clearance 0))
        (min_thickness 0.1)
        (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed)
                 (copperpour not_allowed) (footprints allowed))
        (fill (thermal_gap 0.3) (thermal_bridge_width 0.3))
        (polygon (pts (xy -0.9 -0.65) (xy 0.9 -0.65) (xy 0.9 0.65) (xy -0.9 0.65)))
    )
'''
text = text.replace('\t(embedded_fonts no)', keepout+'\t(embedded_fonts no)')
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(text)
print(OUT)
