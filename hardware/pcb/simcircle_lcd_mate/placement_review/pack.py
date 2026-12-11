"""Rear-only placement study, using measured LCD outline and a provisional mating row."""
from pathlib import Path
import json,math
W=Path(__file__).resolve().parent;ROOT=W.parents[1]
D=json.loads((W/'variants.json').read_text());DATA=D['parts'];P={}
R=18.5;NECK=11.5;JOIN=math.sqrt(R*R-NECK*NECK);END=27.0
MECH=[{'ref':'H1','x':-9.625,'y':21.15,'box':[-11.625,19.15,-7.625,23.15]},
      {'ref':'H2','x':9.625,'y':21.15,'box':[7.625,19.15,11.625,23.15]}]
def shift(v,x,y):return [v[0]+x,v[1]+y,v[2]+x,v[3]+y]
def hit(a,b,g=.1):return a[0]<b[2]+g and a[2]>b[0]-g and a[1]<b[3]+g and a[3]>b[1]-g
def xyrot(x,y,a):
 return [(x,y),(y,-x),(-x,-y),(-y,x)][int(a//90)%4]
def ptseg(x,y,a,b):
 dx=b[0]-a[0];dy=b[1]-a[1];t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
 return math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)
def edgegap(x,y):
 inside=x*x+y*y<=R*R or (-NECK<=x<=NECK and JOIN<=y<=END)
 if not inside:return -1
 d=min(ptseg(x,y,(NECK,JOIN),(NECK,END)),ptseg(x,y,(-NECK,JOIN),(-NECK,END)),ptseg(x,y,(-NECK,END),(NECK,END)))
 norm=math.hypot(x,y)
 if norm and not (y/norm>JOIN/R):d=min(d,R-norm)
 else:d=min(d,math.hypot(x-NECK,y-JOIN),math.hypot(x+NECK,y-JOIN))
 return d
def rectpoints(box):return [(x,y) for x in [box[0],box[2]] for y in [box[1],box[3]]]
def item(ref,x,y,angle=0):
 v=DATA[ref]['variants'][f'B{int(angle)%360}']
 return {'ref':ref,'x':x,'y':y,'side':'B','angle':int(angle)%360,'court':shift(v['court'],x,y),'body':shift(v['body'],x,y),
         'origin':[x+v['origin_offset'][0],y+v['origin_offset'][1]],'pads':[dict(q,box=shift(q['box'],x,y),position=[q['position'][0]+x,q['position'][1]+y]) for q in v['pads']]}
def issues(p,ignore=()):
 out=[];r=p['ref']
 if r!='J2' and min(edgegap(*v) for v in rectpoints(p['court']))<.08:out.append('court_edge')
 for q in p['pads']:
  if r=='J2':
   # Exact conservative capsule/round-pad radius to the circular top boundary.
   x,y=q['position'];w=q['box'][2]-q['box'][0];h=q['box'][3]-q['box'][1];small=min(w,h)
   ends=[(x,y-(h-w)/2),(x,y+(h-w)/2)] if h>w else [(x-(w-h)/2,y),(x+(w-h)/2,y)]
   gap=R-max(math.hypot(*v) for v in ends)-small/2
   if gap<.35:out.append('pad_edge')
  elif min(edgegap(*v) for v in rectpoints(q['box']))<.35:out.append('pad_edge')
 for other,z in P.items():
  if other==r or other in ignore:continue
  if hit(p['court'],z['court']):out.append('court:'+other)
 for m in MECH:
  if hit(p['court'],m['box']):out.append('support:'+m['ref'])
 return sorted(set(out))
def put(ref,x,y,angle=0):P[ref]=item(ref,x,y,angle)
GROUPS={
 'MCU':['U1','Y1','L3','C11','C12','L2','C3','C4','C5','C7','C8','C9','C2','C6','C10'],
 'IMU':['U2','C13','C14','C15','R11','R12'],
 'REGULATOR':['U4','L1','C19','C20','C21','C22','C23','C24'],
 'CHARGER':['U3','C16','C17','C18'],
 'PROTECT_RC':['U6','C25','R19','R20'],
 'FETS':['Q4','Q5'],
 'SHUNTS':['R25','R26'],
}
def groupitems(name,x,y,angle):
 items=[]
 for r in GROUPS[name]:
  old=DATA[r]['original'];ox,oy=xyrot(*old['rear_rigid_origin'],angle);a=int(old['rear_rigid_angle']+angle)%360
  v=DATA[r]['variants'][f'B{a}'];items.append(item(r,ox-v['origin_offset'][0],oy-v['origin_offset'][1],a))
 bounds=[min(q['court'][0] for q in items),min(q['court'][1] for q in items),max(q['court'][2] for q in items),max(q['court'][3] for q in items)]
 cx=(bounds[0]+bounds[2])/2;cy=(bounds[1]+bounds[3])/2
 return [item(q['ref'],q['x']-cx+x,q['y']-cy+y,q['angle']) for q in items]
def putgroup(name,x,y,angle):
 for q in groupitems(name,x,y,angle):P[q['ref']]=q
def findgroup(name,tx,ty,rotation):
 candidates=[]
 for a in [rotation,(rotation+90)%360,(rotation+270)%360,(rotation+180)%360]:
  for ix in range(-80,81):
   for iy in range(-70,95):
    x=ix*.2;y=iy*.2;score=(x-tx)**2+(y-ty)**2+(0 if a==rotation else 16)
    candidates.append((score,x,y,a))
 candidates.sort()
 for score,x,y,a in candidates:
  candidateset=groupitems(name,x,y,a)
  if all(not issues(q) for q in candidateset):
   for q in candidateset:P[q['ref']]=q
   return {'x':x,'y':y,'angle':a,'score':score}
 return None

# Front-view coordinates; the actual rear rendering is mirrored.
put('J2',0,-16.365,0) # native A-row y-12.34; nominal mouth2.45mm beyond circle.
put('J3',0,24.75,0)   # row offset from measured model, pitch2.54 assumed from breadboard fit.
for r,y in [('J5',9.7),('J6',12.9),('J7',16.1)]:put(r,-9, y,0)
planned=[('MCU',7,-1.35,0),('REGULATOR',-8,1.1,0),('IMU',-9.6,-8.7,0),('FETS',8.6,-10.8,90),('CHARGER',7.5,10.8,90),('PROTECT_RC',-3.6,10.96,0),('SHUNTS',1,19,90)]
group_placements={}
for name,x,y,a in planned:
 result=findgroup(name,x,y,a);group_placements[name]=result;print('GROUP',name,result,flush=True)
 if result is None:break

design=json.loads((ROOT/'tmp/revc36_remote_usb/design_contract.json').read_text())
NETS={d['ref']:set(n for n in d['pins'].values() if n and n not in ['GND','3V3','VBUS','SYS_SW','SYS_RAW','BAT_POS','CELL_NEG']) for d in design['parts']}
TARGETS={
 'J1':(-5,18),'J4':(9,17),'J8':(7,6),'TP1':(0,6),'TP2':(2.5,6),'TP3':(5,6),
 'C1':(1,4),'R21':(-1,-8),'R22':(1,-8),'U5':(0,-9.5),'C26':(-3,-9.5),'R23':(-3,-11),'R24':(3,-11),
 'Q1':(-3,19),'Q2':(-3,7),'Q3':(1,9),'D1':(-1,12),
}
remaining=sorted(set(DATA)-set(P),key=lambda r:-(DATA[r]['variants']['B0']['court'][2]-DATA[r]['variants']['B0']['court'][0])*(DATA[r]['variants']['B0']['court'][3]-DATA[r]['variants']['B0']['court'][1]))
unplaced=[]
for r in remaining:
 neighbors=[q for ref,q in P.items() if NETS.get(r,set()) & NETS.get(ref,set())]
 tx,ty=TARGETS.get(r,(sum(q['x'] for q in neighbors)/len(neighbors),sum(q['y'] for q in neighbors)/len(neighbors)) if neighbors else (0,10))
 candidates=[]
 for a in [0,90,180,270]:
  for ix in range(-88,89):
   for iy in range(-78,130):
    x=ix*.2;y=iy*.2;candidates.append(((x-tx)**2+(y-ty)**2,x,y,a))
 candidates.sort()
 for _,x,y,a in candidates:
  q=item(r,x,y,a)
  if not issues(q):P[r]=q;break
 else:unplaced.append(r)
 print('PART',r,P.get(r,{}).get('origin'),flush=True)

findings={r:issues(q) for r,q in P.items()};findings={r:q for r,q in findings.items() if q}
result={'status':'UNROUTED MEASURED-OUTLINE PLACEMENT; HEADER LOCATION/PITCH PENDING REAL FIT CHECK',
 'source_sha256':D['source_sha256'],'origin_native_mm':[100,100],'all_components_side':'B',
 'outline':{'radius_mm':R,'neck_half_width_mm':NECK,'join_y_mm':JOIN,'end_y_mm':END},
 'mounting_holes':MECH,'placements':P,'groups':group_placements,'unplaced':unplaced,'issues':findings,
 'electrical_ref_count':len(P),'new_mechanical_refs':['H1','H2'],'USB_nominal_overhang_mm':2.45,
 'header':{'row_y_mm':24.75,'pitch_mm':2.54,'pin1_xy_mm':[-7.62,24.75],'quality':'model-based row; pitch and solder fit require physical confirmation'}}
(W/'placements.json').write_text(json.dumps(result,indent=2));print('FINAL',len(P),'unplaced',unplaced,'issues',findings,flush=True)
