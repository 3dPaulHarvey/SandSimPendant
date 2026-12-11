from pathlib import Path
import json
W=Path(__file__).resolve().parent
exec((W/'pack.py').read_text().split('# Front-view coordinates;')[0])
result=json.loads((W/'placements.json').read_text());P=result['placements']
put('J7',-8.5,16.1,0)
for r in ['R21','R22','C1','C26','R23','R4']:P.pop(r)
for r in GROUPS['IMU']:P.pop(r)
trial=groupitems('IMU',-9.6,-8.6,180)
assert not {q['ref']:issues(q) for q in trial if issues(q)}, {q['ref']:issues(q) for q in trial if issues(q)}
for q in trial:P[q['ref']]=q
result['groups']['IMU']={'x':-9.6,'y':-8.6,'angle':180,'note':'U2 nativeB0 for firmware mounting convention'}
for r,x,y,a in [('R21',-.3,-2.55,180),('R22',-.3,-3.85,180),('C26',-3.2,-9.9,180)]:
 q=item(r,x,y,a);assert not issues(q),(r,issues(q));P[r]=q
for r,tx,ty in [('C1',1,4),('R23',-4.8,-7.5),('R4',-5.2,14.8)]:
 candidates=sorted((( (ix*.2-tx)**2+(iy*.2-ty)**2,ix*.2,iy*.2,a) for a in [0,90,180,270] for ix in range(-88,89) for iy in range(-78,130)))
 for _,x,y,a in candidates:
  q=item(r,x,y,a)
  if not issues(q):P[r]=q;break
 else:raise ValueError('No local space for '+r)
 print(r,P[r]['origin'],P[r]['angle'])
findings={r:issues(q) for r,q in P.items()};result['spacing_target_findings']={r:q for r,q in findings.items() if q}
actual=[]
for i,r in enumerate(sorted(P)):
 for s in sorted(P)[i+1:]:
  if hit(P[r]['court'],P[s]['court'],0):actual.append([r,s])
assert not actual,actual
assert not {r:[v for v in issues(q) if not v.startswith('court:')] for r,q in P.items() if any(not v.startswith('court:') for v in issues(q))}
result['issues']={};result['placements']=P;result['all_courtyard_boxes_nonoverlapping']=True
(W/'placements.json').write_text(json.dumps(result,indent=2))
print('Polished',len(P),'refs; U2B0; all courtyard boxes nonoverlapping')
