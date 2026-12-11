"""Build a separate unrouted measured-outline motherboard; never edits a release."""
from pathlib import Path
import hashlib,json,math,shutil,uuid
import pcbnew as p
W=Path(__file__).resolve().parent;ROOT=W.parents[1]
SRC=ROOT/'hardware/pcb/simcircle_36mm_remote/simcircle_36mm_remote.kicad_pcb'
before=hashlib.sha256(SRC.read_bytes()).hexdigest()
private=W/('build_'+uuid.uuid4().hex);private.mkdir(parents=True)
shutil.copyfile(SRC,private/'seed.kicad_pcb')
b=p.LoadBoard(str(private/'seed.kicad_pcb'));b.BuildConnectivity()
spec=json.loads((W/'placements.json').read_text());P=spec['placements']
def xy(x,y):return p.VECTOR2I(p.FromMM(x+100),p.FromMM(y+100))
for q in list(b.GetDrawings()):b.Remove(q);q.thisown=False
for i in reversed(range(b.GetAreaCount())):
 q=b.GetArea(i);b.Remove(q);q.thisown=False
for q in list(b.GetTracks()):b.Remove(q);q.thisown=False
for f in b.GetFootprints():
 q=P[f.GetReference()]
 if not f.IsFlipped():f.Flip(f.GetPosition(),False)
 f.SetOrientationDegrees(q['angle']);f.SetPosition(xy(*q['origin']))
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 f.Reference().SetLayer(p.B_Fab);f.Value().SetLayer(p.B_Fab)
 f.Reference().SetPosition(f.GetPosition());f.Value().SetPosition(f.GetPosition())
lib=Path('C:/Program Files/KiCad/10.0/share/kicad/footprints/MountingHole.pretty')
for m in spec['mounting_holes']:
 f=p.FootprintLoad(str(lib),'MountingHole_2mm');f.SetFPID(p.LIB_ID('MountingHole','MountingHole_2mm'))
 f.SetReference(m['ref']);f.SetValue('LCD ALIGNMENT HOLE 2mm');f.SetPosition(xy(m['x'],m['y']))
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 f.SetField('MPN','');f.SetField('Block','MECHANICAL');f.GetField('Block').SetVisible(False)
 f.SetAttributes(f.GetAttributes()|p.FP_EXCLUDE_FROM_BOM|p.FP_EXCLUDE_FROM_POS_FILES)
 b.Add(f)
def line(a,z):
 g=p.PCB_SHAPE(b);g.SetShape(p.SHAPE_T_SEGMENT);g.SetStart(xy(*a));g.SetEnd(xy(*z));g.SetLayer(p.Edge_Cuts);g.SetWidth(p.FromMM(.05));b.Add(g)
def arc(a,m,z):
 g=p.PCB_SHAPE(b);g.SetShape(p.SHAPE_T_ARC);g.SetArcGeometry(xy(*a),xy(*m),xy(*z));g.SetLayer(p.Edge_Cuts);g.SetWidth(p.FromMM(.05));b.Add(g)
r=spec['outline']['radius_mm'];n=spec['outline']['neck_half_width_mm'];j=spec['outline']['join_y_mm'];end=spec['outline']['end_y_mm']
arc((-n,j),(-r,0),(0,-r));arc((0,-r),(r,0),(n,j))
line((n,j),(n,end));line((n,end),(-n,end));line((-n,end),(-n,j))
def label(s,x,y,side='B',angle=0):
 t=p.PCB_TEXT(b);t.SetText(s);t.SetPosition(xy(x,y));t.SetLayer(p.B_SilkS if side=='B' else p.F_SilkS);t.SetMirrored(side=='B')
 t.SetTextAngle(p.EDA_ANGLE(angle,p.DEGREES_T))
 t.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));t.SetTextThickness(p.FromMM(.1));b.Add(t)
for q in spec.get('interface_labels',[]):label(q['text'],*q['position'],q['side'],q['angle'])
b.BuildConnectivity();out=W/'placement_candidate.kicad_pcb';p.SaveBoard(str(out),b)
assert hashlib.sha256(SRC.read_bytes()).hexdigest()==before

# Transform each original opposite-plane reserve with its rigid critical island.
old=json.loads((ROOT/'tmp/revc36_remote_usb/placements.json').read_text())
V=json.loads((W/'variants.json').read_text())['parts']
def transform_point(pt,owner,rotation):
 oldorig=V[owner]['original'];ox,oy=oldorig['origin'];dx=pt[0]+82-ox;dy=pt[1]+82-oy
 if oldorig['side']=='F':dx=-dx
 dx,dy=[(dx,dy),(dy,-dx),(-dx,-dy),(-dy,dx)][rotation//90%4]
 dest=P[owner]['origin'];return [dest[0]+dx,dest[1]+dy]
quiet=[]
for q in old['quiet_reserves']:
 owner=q['owner']
 if q['name'].startswith('USB'):continue
 if owner in ['U1','Y1','L3']:rot=spec['groups']['MCU']['angle']
 elif owner=='U2':rot=spec['groups']['IMU']['angle']
 elif owner=='U3':rot=spec['groups']['CHARGER']['angle']
 elif owner in ['U4','L1']:rot=spec['groups']['REGULATOR']['angle']
 else:continue
 a=q['box'];pts=[transform_point([x,y],owner,rot) for x in [a[0],a[2]] for y in [a[1],a[3]]]
 quiet.append({'name':q['name'],'owner':owner,'side':'F','box':[min(x[0] for x in pts),min(x[1] for x in pts),max(x[0] for x in pts),max(x[1] for x in pts)]})
quiet.extend([
 {'name':'USB MCU series exit reference','owner':'U1','side':'F','box':[-1.5,-4.6,2.0,-1.8]},
 {'name':'USB main reference corridor','owner':'U5','side':'F','box':[-1.8,-11.8,1.4,-4.6]},
])
spec['quiet_reserves']=quiet;spec['candidate_sha256']=hashlib.sha256(out.read_bytes()).hexdigest()
spec['native_candidate']=str(out);spec['board_thickness_mm']=1.6
spec['intentional_changes']={'electrical_refs_added':[],'electrical_refs_removed':[],'nets_changed':[],
 'mechanical_refs_added':['H1','H2'],'all80_electrical_footprint_MPN_pad_contracts_preserved':True,
 'front_view_convention':'Native x right/y down; rear rendering mirrors apparent left/right'}
(W/'placements.json').write_text(json.dumps(spec,indent=2))
print(json.dumps({'candidate':str(out),'sha256':spec['candidate_sha256'],'electrical':80,'mechanical':2,'U2_side_angle':['B',P['U2']['angle']]}))
