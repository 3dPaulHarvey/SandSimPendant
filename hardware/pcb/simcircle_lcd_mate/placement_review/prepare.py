"""Extract private native variants for the measured-display placement study."""
from pathlib import Path
import hashlib,json,shutil,uuid
import pcbnew as p
W=Path(__file__).resolve().parent;ROOT=W.parents[1]
SRC=ROOT/'hardware/pcb/simcircle_36mm_remote/simcircle_36mm_remote.kicad_pcb'
private=W/('source_'+uuid.uuid4().hex);private.mkdir(parents=True)
shutil.copyfile(SRC,private/'source.kicad_pcb')
b=p.LoadBoard(str(private/'source.kicad_pcb'));b.BuildConnectivity()
def box(r):return [p.ToMM(r.GetX()),p.ToMM(r.GetY()),p.ToMM(r.GetRight()),p.ToMM(r.GetBottom())]
def union(v):return [min(q[0] for q in v),min(q[1] for q in v),max(q[2] for q in v),max(q[3] for q in v)]
def offset(q,c):return [q[0]-c[0],q[1]-c[1],q[2]-c[0],q[3]-c[1]]
allparts={}
for f in b.GetFootprints():
 r=f.GetReference();orig={'origin':[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],'angle':f.GetOrientationDegrees(),'side':'B' if f.IsFlipped() else 'F'}
 if not f.IsFlipped():
  f.Flip(p.VECTOR2I(0,0),False)
 orig['rear_rigid_origin']=[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)]
 orig['rear_rigid_angle']=f.GetOrientationDegrees()
 variants={}
 for side in ['F','B']:
  if (f.GetLayer()==p.F_Cu)!=(side=='F'):f.Flip(f.GetPosition(),False)
  for angle in [0,90,180,270]:
   f.SetOrientationDegrees(angle);f.SetPosition(p.VECTOR2I(0,0))
   cr=union([box(g.GetBoundingBox()) for g in f.GraphicalItems() if g.GetLayer() in [p.F_CrtYd,p.B_CrtYd]])
   c=[(cr[0]+cr[2])/2,(cr[1]+cr[3])/2]
   fs=[box(g.GetBoundingBox()) for g in f.GraphicalItems() if g.GetLayer() in [p.F_Fab,p.B_Fab] and g.GetClass()=='PCB_SHAPE']
   pads=[]
   for d in f.Pads():
    if not d.IsOnLayer(p.F_Cu) and not d.IsOnLayer(p.B_Cu):continue
    pads.append({'number':d.GetNumber(),'box':offset(box(d.GetBoundingBox()),c),'position':[p.ToMM(d.GetPosition().x)-c[0],p.ToMM(d.GetPosition().y)-c[1]],'size':[p.ToMM(d.GetSize().x),p.ToMM(d.GetSize().y)],'drill':[p.ToMM(d.GetDrillSize().x),p.ToMM(d.GetDrillSize().y)],'net':d.GetNetname(),'type':int(d.GetAttribute())})
   variants[f'{side}{angle}']={'court':offset(cr,c),'body':offset(union(fs),c) if fs else offset(cr,c),'origin_offset':[-c[0],-c[1]],'pads':pads,'side':side,'angle':angle}
 allparts[r]={'value':f.GetValue(),'mpn':f.GetField('MPN').GetText() if f.GetField('MPN') else '', 'original':orig,'variants':variants}
out={'source':str(SRC),'source_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'parts':allparts}
(W/'variants.json').write_text(json.dumps(out,indent=2))
print('Captured',len(allparts),'references')
for key in ['B0','B180']:
 q=allparts['J2']['variants'][key];print('J2',key,'court',q['court'],'body',q['body'],'origin_offset',q['origin_offset'],'A1',[p for p in q['pads'] if p['number']=='A1'][0]['position'])
