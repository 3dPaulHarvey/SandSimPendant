"""Read-only native copper-shape check of component PTH hole clearance."""
from pathlib import Path
import argparse, hashlib, json
import pcbnew as p

ap=argparse.ArgumentParser()
ap.add_argument('--board',default=str(Path(__file__).resolve().parent/'pth_seed.kicad_pcb'))
ap.add_argument('--output',default=str(Path(__file__).resolve().parent/'component_pth_audit.json'))
a=ap.parse_args(); fn=Path(a.board); b=p.LoadBoard(str(fn))
shapes=[]; holes=[]; exclusions=[]
for f in b.GetFootprints():
    for pad in f.Pads():
        if pad.GetAttribute()==p.PAD_ATTRIB_PTH and max(pad.GetDrillSize().x,pad.GetDrillSize().y)>0:
            rec={'ref':f.GetReference(),'pad':pad.GetNumber(),'net':pad.GetNetname(),
                 'position_mm':[p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y)],
                 'drill_mm':[p.ToMM(pad.GetDrillSize().x),p.ToMM(pad.GetDrillSize().y)],
                 'annular_ring_mm':min(p.ToMM(s-d)/2 for s,d in zip((pad.GetSize().x,pad.GetSize().y),(pad.GetDrillSize().x,pad.GetDrillSize().y)))}
            if pad.GetProperty()==p.PAD_PROP_HEATSINK:
                exclusions.append({**rec,'reason':'Thermal via; separate via rule applies.'})
            else: holes.append((pad,rec))
        for layer in (p.F_Cu,p.B_Cu):
            if pad.IsOnLayer(layer):
                shapes.append((pad.GetEffectiveShape(layer),pad.GetNetname(),{'kind':'pad','ref':f.GetReference(),'pad':pad.GetNumber(),'layer':p.LayerName(layer)}))
for track in b.GetTracks():
    for layer in (p.F_Cu,p.B_Cu):
        if track.IsOnLayer(layer):
            shapes.append((track.GetEffectiveShape(layer),track.GetNetname(),{'kind':'via' if track.Type()==p.PCB_VIA_T else 'track','uuid':track.m_Uuid.AsString(),'layer':p.LayerName(layer)}))
for zone in b.Zones():
    for layer in (p.F_Cu,p.B_Cu):
        if zone.HasFilledPolysForLayer(layer):
            shapes.append((zone.GetFilledPolysList(layer),zone.GetNetname(),{'kind':'filled_zone','uuid':zone.m_Uuid.AsString(),'layer':p.LayerName(layer)}))

findings=[]; checked=[]; limit=p.FromMM(.28)-1
for pad,rec in holes:
    hole=pad.GetEffectiveHoleShape(); local=[]
    for shape,net,item in shapes:
        if net and net==pad.GetNetname():continue
        if shape.Collide(hole,limit):
            lo=0;hi=limit
            for _ in range(24):
                mid=(lo+hi)//2
                if shape.Collide(hole,mid):hi=mid
                else:lo=mid+1
            local.append({**item,'net':net,'clearance_mm_approx':p.ToMM(hi)})
    checked.append({**rec,'finding_count':len(local)})
    if local:findings.append({**rec,'unrelated_copper':local})
out={'board':str(fn.resolve()),'sha256':hashlib.sha256(fn.read_bytes()).hexdigest(),
     'rule_mm':.28,'scope':'All component/wire PTH holes versus unrelated-net pads, straight/arc tracks, routing vias, and actual filled zones on F.Cu and B.Cu. Thermal holes are excluded from component PTH rules. Same-net copper is excluded.',
     'native_copper_shape_count':len(shapes),'checked_holes':checked,'findings':findings,'excluded_thermal_holes':exclusions}
Path(a.output).write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'checked':len(checked),'findings':findings,'excluded_thermal':len(exclusions)},indent=2))
