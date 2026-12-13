"""Read-only preservation audit for the outline and external mating holes."""
from pathlib import Path
import json,hashlib,pcbnew as p
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[4]
fn=OUT.parents[1]/'simcircle_jlc_rev1.kicad_pcb'
oldfn=ROOT/'hardware/pcb/simcircle_lcd_mate_routed/simcircle_lcd_mate.kicad_pcb'
def xy(v):return [p.ToMM(v.x),p.ToMM(v.y)]
def get(path):
    b=p.LoadBoard(str(path));outline=[]
    for s in b.GetDrawings():
        if s.GetLayer()!=p.Edge_Cuts:continue
        d={'kind':s.GetShapeStr(),'start':xy(s.GetStart()),'end':xy(s.GetEnd()),'width':p.ToMM(s.GetWidth())}
        if s.GetShape()==p.SHAPE_T_ARC:d['mid']=xy(s.GetArcMid())
        elif s.GetShape()==p.SHAPE_T_CIRCLE:d['radius']=p.ToMM(s.GetRadius())
        elif s.GetShape() not in (p.SHAPE_T_SEGMENT,p.SHAPE_T_RECT):raise RuntimeError('Unhandled outline shape')
        outline.append(d)
    footprints={}
    for f in b.GetFootprints():
        if f.GetReference() not in ('J1','J3','J5','J6','J7','H1','H2'):continue
        footprints[f.GetReference()]={'origin':xy(f.GetPosition()),'angle':f.GetOrientationDegrees(),'footprint':f.GetFPIDAsString(),
            'pads':sorted([{'pin':q.GetNumber(),'at':xy(q.GetPosition()),'size':xy(q.GetSize()),'drill':xy(q.GetDrillSize()),'net':q.GetNetname()} for q in f.Pads()],key=lambda q:q['pin'])}
    return {'outline':sorted(outline,key=lambda x:json.dumps(x,sort_keys=True)),'external_footprints':footprints}
current=get(fn);old=get(oldfn);issues=[]
if current['outline']!=old['outline']:issues.append('Outline differs from source')
for ref,d in current['external_footprints'].items():
    if d!=old['external_footprints'].get(ref):issues.append('External geometry/net differs: '+ref)
out={'status':'PASS' if not issues else 'FAIL','board_sha256':hashlib.sha256(fn.read_bytes()).hexdigest(),'source_sha256':hashlib.sha256(oldfn.read_bytes()).hexdigest(),'issues':issues,'current':current}
(OUT/'final_mechanical_audit.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k!='current'},indent=2))
