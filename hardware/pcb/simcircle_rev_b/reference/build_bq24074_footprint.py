"""Add explicitly specified filled/capped thermal holes to the verified TI RGT land.

Run with KiCad Python. All sixteen signal lands, exposed copper/mask, body,
courtyard and four existing paste apertures remain byte-for-byte unchanged.
"""
from pathlib import Path
import hashlib, json, math, re
import pcbnew as p

HERE=Path(__file__).resolve().parent
LIB=HERE.parent/'SimCircle_RevB.pretty'
NAME='BQ24074_VQFN16_EP1.6_VIPPO'
STANDARD='VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm'
SRC=Path(r'C:/Program Files/KiCad/10.0/share/kicad/footprints/Package_DFN_QFN.pretty')/(STANDARD+'.kicad_mod')
OUT=LIB/(NAME+'.kicad_mod')
s=SRC.read_text(encoding='utf8')
old=p.FootprintLoad(str(SRC.parent),STANDARD);assert old
original_blocks=re.findall(r'\(pad "(?:[1-9]|1[0-7])"\s.*?\n\t\)',s,re.S)
assert len(original_blocks)==17
paste_blocks=re.findall(r'\(pad ""\s.*?\n\t\)',s,re.S)
assert len(paste_blocks)==4
assert all('(size 0.64 0.64)' in x and '(roundrect_rratio 0.25)' in x and '(layers "F.Paste")' in x for x in paste_blocks)
s=s.replace(STANDARD,NAME,2)
s=re.sub(r'\(descr ".*?"\)', '(descr "BQ24074 TI RGT 16-pin VQFN; four specified 0.20 mm filled/capped thermal holes, planar VIPPO required; https://www.ti.com/lit/ds/symlink/bq24074.pdf")',s,count=1)
added=[]
for x in [-.4,.4]:
 for y in [-.4,.4]:
  added.append(f'''\t(pad "17" thru_hole circle
\t\t(at {x} {y})
\t\t(size 0.45 0.45)
\t\t(drill 0.2)
\t\t(property pad_prop_heatsink)
\t\t(layers "*.Cu")
\t\t(zone_connect 2)
\t)
''')
s=s.replace('\t(embedded_fonts no)',''.join(added)+'\t(embedded_fonts no)',1)
assert all(block in s for block in original_blocks+paste_blocks)
OUT.write_text(s,encoding='utf8')
new=p.FootprintLoad(str(LIB),NAME);assert new
assert new.GetAttributes()==old.GetAttributes() and new.GetAttributes() & p.FP_SMD
assert len(list(new.Pads()))==25
assert all(q.GetNetCode()==0 for q in new.Pads())
thermals=[q for q in new.Pads() if q.GetAttribute()==p.PAD_ATTRIB_PTH]
assert len(thermals)==4
assert all(q.GetNumber()=='17' and q.GetProperty()==p.PAD_PROP_HEATSINK and
 q.GetLocalZoneConnection()==p.ZONE_CONNECTION_FULL and
 q.GetDrillSize().x==p.FromMM(.2) and q.GetSize().x==p.FromMM(.45) for q in thermals)
record={'path':str(OUT.relative_to(HERE.parents[3])).replace('\\','/'),
 'sha256':hashlib.sha256(OUT.read_bytes()).hexdigest(),
 'source':str(SRC),'source_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),
 'primary_source':'https://www.ti.com/lit/ds/symlink/bq24074.pdf',
 'generator':'reference/build_bq24074_footprint.py',
 'all_16_signal_lands_and_EP_copper_unchanged':True,
 'thermal_pads':{'count':4,'number':'17','diameter_mm':.45,'drill_mm':.2,
  'centers_mm':[[x,y] for x in [-.4,.4] for y in [-.4,.4]],
  'property':'pad_prop_heatsink','zone_connect':2,'fabrication':'filled, copper capped and planarized VIPPO; do not substitute open vias'},
 'paste':{'original_standard_apertures_preserved':True,'count':4,'size_mm':[.64,.64],
  'corner_radius_mm':.16,'nominal_rectangular_coverage_percent':64,
  'actual_roundrect_coverage_percent':100*4*(.64**2-(4-math.pi)*.16**2)/(1.6**2),
  'stencil_mm':.1,'assembly_review_required':True},
 'parser':'KiCad 10.0.6 FootprintLoad; 25 pad objects, no nets, SMD attribute; 4 thermal plated holes'}
notes=HERE/'power_notes.json';d=json.loads(notes.read_text(encoding='utf8'))
d['custom_footprints'][NAME]=record
notes.write_text(json.dumps(d,indent=2)+'\n',encoding='utf8')
(HERE/'bq24074_footprint_audit.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf8')
print(json.dumps(record,indent=2))
