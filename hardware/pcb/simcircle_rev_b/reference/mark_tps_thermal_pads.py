"""Mark existing TPS63021 thermal holes as heatsinks without changing geometry.

Run with KiCad's bundled Python. This is an idempotent post-generation metadata
step for the source-drawing footprint, not a change to its physical land pattern.
"""
from pathlib import Path
import hashlib
import json
import re
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'SimCircle_RevB.pretty'
NAME = 'TPS63021DSJ'
PATH = LIB / (NAME + '.kicad_mod')


def snapshot(fp):
    result = []
    for pad in fp.Pads():
        result.append((pad.GetNumber(), pad.GetAttribute(), pad.GetShape(),
                       pad.GetPosition().x, pad.GetPosition().y,
                       pad.GetSize().x, pad.GetSize().y,
                       pad.GetDrillSize().x, pad.GetDrillSize().y,
                       str(pad.GetLayerSet().FmtHex()), pad.GetNetCode(),
                       pad.GetOrientationDegrees(), pad.GetLocalSolderMaskMargin(),
                       pad.GetLocalSolderPasteMargin()))
    return sorted(result)


before = pcbnew.FootprintLoad(str(LIB), NAME)
assert before and before.GetAttributes() & pcbnew.FP_SMD
before_geometry = snapshot(before)
original = PATH.read_bytes()
source = original.decode('utf8')
records = list(re.finditer(r'(\(pad "15" thru_hole circle\b.*?)(?=\n\t\))', source, re.S))
assert len(records) == 15, len(records)
changed = 0
for match in reversed(records):
    block = match.group(1)
    if '(property pad_prop_heatsink)' in block:
        continue
    assert block.count('(drill 0.2)') == 1
    updated = block.replace('(drill 0.2)', '(drill 0.2)\n\t\t(property pad_prop_heatsink)')
    source = source[:match.start()] + updated + source[match.end():]
    changed += 1
ep_records = list(re.finditer(r'(\(pad "15"\s.*?)(?=\n\t\))', source, re.S))
assert len(ep_records) == 24, len(ep_records)
solid_changed = 0
for match in reversed(ep_records):
    block = match.group(1)
    if '(zone_connect 2)' in block:
        continue
    assert '(zone_connect ' not in block
    updated = block + '\n\t\t(zone_connect 2)'
    source = source[:match.start()] + updated + source[match.end():]
    solid_changed += 1
PATH.write_bytes(source.encode('utf8'))
after = pcbnew.FootprintLoad(str(LIB), NAME)
assert snapshot(after) == before_geometry, 'Physical pad data changed'
assert after.GetAttributes() == before.GetAttributes(), 'Footprint type changed'
thermal = [p for p in after.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
assert len(thermal) == 15
assert all(p.GetNumber() == '15' and p.GetProperty() == pcbnew.PAD_PROP_HEATSINK for p in thermal)
assert all(p.GetNetCode() == 0 for p in after.Pads())
assert all(p.GetLocalZoneConnection() == pcbnew.ZONE_CONNECTION_FULL
           for p in after.Pads() if p.GetNumber() == '15')
sha256 = hashlib.sha256(PATH.read_bytes()).hexdigest()
notes_path = ROOT / 'reference' / 'power_notes.json'
notes = json.loads(notes_path.read_text(encoding='utf8'))
notes['custom_footprints'][NAME]['sha256'] = sha256
notes['custom_footprints'][NAME]['thermal_pad_metadata'] = {
    'count': 15, 'number': '15', 'property': 'pad_prop_heatsink',
    'geometry_unchanged': True, 'component_attribute': 'smd',
    'post_generation_script': 'reference/mark_tps_thermal_pads.py',
    'reason': 'Thermal plated holes are heatsinks, not component through-hole leads.'
}
notes['custom_footprints'][NAME]['solid_thermal_connection'] = {
    'pad_number': '15', 'pad_objects': 24, 'zone_connect': 2,
    'reason': 'Exposed-pad copper and thermal holes connect solidly to ground; relief spokes starve the dense thermal array.'
}
notes_path.write_text(json.dumps(notes, indent=2) + '\n', encoding='utf8')
print(json.dumps({'changed': changed, 'solid_connection_changes': solid_changed, 'thermal_pads': len(thermal),
                  'geometry_unchanged': True, 'component_attribute': 'smd',
                  'sha256': sha256}))
