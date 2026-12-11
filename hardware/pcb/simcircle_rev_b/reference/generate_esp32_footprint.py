"""Create the project-specific FH4R2 package; run with KiCad 10 Python.

Peripheral lands/body/courtyard come from KiCad's QFN56/0.4mm/7mm footprint.
FH4R2 EPAD size comes from Espressif datasheet v2.2, Fig 7-2. The 3x3 via
pattern and paste subdivision are project engineering choices, not an Espressif
qualified assembly process. Read esp32_footprint_audit.json for fabrication notes.
"""
from pathlib import Path
import hashlib
import json
import math
import subprocess
import sys
import pcbnew as p

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / 'SimCircle_RevB.pretty'
LIB.mkdir(exist_ok=True)
NAME = 'ESP32-S3FH4R2_QFN56_7x7_EP5.7_VIPPO'
BASE = Path(r'C:\Program Files\KiCad\10.0\share\kicad\footprints\Package_DFN_QFN.pretty')
SOURCE = 'QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm'


def v(x, y):
    return p.VECTOR2I(p.FromMM(x), p.FromMM(y))


def layers(*ids):
    result = p.LSET()
    for number in ids:
        result.AddLayer(number)
    return result


def generate():
    fp = p.FootprintLoad(str(BASE), SOURCE)
    fp.SetValue(NAME)
    fp.SetFPID(p.LIB_ID('SimCircle_RevB', NAME))
    fp.SetLibDescription('ESP32-S3FH4R2 ONLY, QFN56 7x7 P0.4 EP5.7; 9x0.30mm VIPPO holes; require resin fill/copper cap; project paste pattern unvalidated. https://documentation.espressif.com/esp32-s3_datasheet_en.pdf Fig7-2')
    fp.SetKeywords('ESP32-S3FH4R2 QFN56 7x7mm EP5.7mm VIPPO')
    for pad in list(fp.Pads()):
        if not pad.GetNumber() or pad.GetNumber() == '57':
            fp.Remove(pad)

    def add_pad(number, x, y, sx, sy, layer_ids, attribute=p.PAD_ATTRIB_SMD, drill=None):
        pad = p.PAD(fp)
        pad.SetNumber(number)
        pad.SetPosition(v(x, y))
        pad.SetSize(v(sx, sy))
        pad.SetAttribute(attribute)
        pad.SetShape(p.PAD_SHAPE_CIRCLE if drill else p.PAD_SHAPE_RECT)
        pad.SetLayerSet(layers(*layer_ids))
        if drill:
            pad.SetDrillSize(v(drill, drill))
        if number == '57':
            pad.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
            pad.SetProperty(p.PAD_PROP_HEATSINK)
        fp.Add(pad)
        return pad

    add_pad('57', 0, 0, 5.7, 5.7, [p.F_Cu, p.F_Mask])
    add_pad('57', 0, 0, 5.7, 5.7, [p.B_Cu])
    for x in [-1.5, 0, 1.5]:
        for y in [-1.5, 0, 1.5]:
            # Filled/capped thermal holes; no bottom mask openings.
            add_pad('57', x, y, 0.6, 0.6, [p.F_Cu, p.B_Cu], p.PAD_ATTRIB_PTH, 0.3)
    for x in [-2.25, -0.75, 0.75, 2.25]:
        for y in [-2.25, -0.75, 0.75, 2.25]:
            aperture = add_pad('', x, y, 1.1, 1.1, [p.F_Paste])
            aperture.SetShape(p.PAD_SHAPE_ROUNDRECT)
            aperture.SetRoundRectRadiusRatio(0.1 / 1.1)
    p.PCB_IO_KICAD_SEXPR().FootprintSave(str(LIB), fp)


if '--audit-only' not in sys.argv:
    generate()
    # Fresh process also verifies that the saved library loads independently.
    sys.exit(subprocess.run([sys.executable, str(Path(__file__).resolve()), '--audit-only']).returncode)
path = LIB / (NAME + '.kicad_mod')
check = p.FootprintLoad(str(LIB), NAME)
allpads = list(check.Pads())
leadpads = [a for a in allpads if a.GetNumber() and 1 <= int(a.GetNumber()) <= 56]
viapads = [a for a in allpads if a.GetAttribute() == p.PAD_ATTRIB_PTH]
pastepads = [a for a in allpads if not a.GetNumber()]
assert len(leadpads) == 56
assert {a.GetNumber() for a in leadpads} == {str(i) for i in range(1, 57)}
for pad in leadpads:
    number = int(pad.GetNumber())
    if number <= 14:
        expected = (-3.45, -2.6 + (number - 1) * 0.4)
    elif number <= 28:
        expected = (-2.6 + (number - 15) * 0.4, 3.45)
    elif number <= 42:
        expected = (3.45, 2.6 - (number - 29) * 0.4)
    else:
        expected = (2.6 - (number - 43) * 0.4, -3.45)
    assert abs(p.ToMM(pad.GetPosition().x) - expected[0]) < 0.00001
    assert abs(p.ToMM(pad.GetPosition().y) - expected[1]) < 0.00001
    assert sorted([p.ToMM(pad.GetSizeX()), p.ToMM(pad.GetSizeY())]) == [0.2, 0.8]
assert len(viapads) == 9 and all(a.GetNumber() == '57' for a in viapads)
assert len(pastepads) == 16
assert sum(a.GetNumber() == '57' and a.GetAttribute() == p.PAD_ATTRIB_SMD for a in allpads) == 2
for pad in allpads:
    if pad.GetNumber() == '57' and pad.GetAttribute() == p.PAD_ATTRIB_SMD:
        assert pad.GetSize() == v(5.7, 5.7)
for pad in pastepads:
    assert pad.GetSize() == v(1.1, 1.1)
    assert abs(p.ToMM(pad.GetPosition().x)) + 0.55 <= 2.85
    assert abs(p.ToMM(pad.GetPosition().y)) + 0.55 <= 2.85
assert all(a.GetDrillSize() == v(0.3, 0.3) for a in viapads)
assert all(not a.IsOnLayer(p.B_Mask) for a in allpads)
assert all(not a.IsOnLayer(p.F_Paste) for a in allpads if a.GetNumber() == '57')
# Independent arithmetic: component lands must have room around the enlarged EP.
assert min(abs(p.ToMM(a.GetPosition().x)) - p.ToMM(a.GetSizeX()) / 2 - 2.85
           for a in leadpads if 1 <= int(a.GetNumber()) <= 14) >= 0.199999
for aperture in pastepads:
    ax, ay = p.ToMM(aperture.GetPosition().x), p.ToMM(aperture.GetPosition().y)
    for via in viapads:
        dx = max(abs(ax - p.ToMM(via.GetPosition().x)) - 0.55, 0)
        dy = max(abs(ay - p.ToMM(via.GetPosition().y)) - 0.55, 0)
        assert math.hypot(dx, dy) - 0.15 >= 0.1328

report = {
    'status': 'GEOMETRY CHECK PASS - unbuilt prototype assembly pattern',
    'footprint': 'SimCircle_RevB:' + NAME,
    'file': str(path.relative_to(HERE.parent)),
    'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
    'source': 'https://documentation.espressif.com/esp32-s3_datasheet_en.pdf',
    'source_page': 78,
    'source_figure': '7-2, ESP32-S3FH4R2 package-specific drawing',
    'baseline_lands': 'KiCad10 Package_DFN_QFN:' + SOURCE,
    'body_mm': [7, 7], 'pitch_mm': 0.4,
    'peripheral_land_mm': [0.8, 0.2], 'peripheral_row_center_mm': 3.45,
    'exposed_pad_mm': [5.7, 5.7], 'exposed_pad_to_peripheral_land_gap_mm': 0.2,
    'signal_pad_count': 56, 'electrical_numbers': list(range(1, 58)),
    'thermal_holes': {'count': 9, 'finished_drill_mm': 0.3, 'copper_land_mm': 0.6,
                      'centers_each_axis_mm': [-1.5, 0, 1.5], 'plated': True,
                      'net_pin': '57/GND', 'bottom_mask_openings': False},
    'paste': {'apertures': 16, 'square_mm': 1.1, 'corner_radius_mm': 0.1,
              'centers_each_axis_mm': [-2.25, -0.75, 0.75, 2.25],
              'coverage_percent': round(100 * 16 * (1.1 ** 2 - (4 - math.pi) * 0.1 ** 2) / 5.7 ** 2, 3),
              'minimum_aperture_to_drill_edge_mm': round(math.sqrt(0.2 ** 2 + 0.2 ** 2) - 0.15, 4)},
    'required_fabrication': 'All9 U1/pin57 thermal vias must be nonconductive resin-filled, planarized and copper-capped (VIPPO/IPC4761 TypeVII equivalent); confirm vendor capability. Gerber/drill artwork alone does not specify filling/capping.',
    'assembly_review': 'Assembler must approve stencil thickness, paste volume and reflow/voiding. Default0.10mm stencil proposed, not validated.',
    'no_silent_substitution': 'Bottom tenting/paste avoidance alone does not prevent wicking. Unfilled vias are not an equivalent production substitution and need an explicit revised assembly assessment.',
    'model_note': 'Retained generic7mm QFN model is a visual aid and has genericEP geometry; copper/paste geometry is defined by this footprint.'
}
(HERE / 'esp32_footprint_audit.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'status': report['status'], 'footprint': report['footprint'],
                  'paste_coverage_percent': report['paste']['coverage_percent'],
                  'thermal_holes': len(viapads)}))
