from pathlib import Path
import json
W=Path(__file__).resolve().parent
exec((W/'pack.py').read_text().split('# Front-view coordinates;')[0])
result=json.loads((W/'placements.json').read_text());P=result['placements']
changes=[('C20',-12.45,1.18,180),('C21',-12.475,-1.2,180),('R27',7,-12.1,180),('R28',11,-12.1,180)]
for r,*_ in changes:P.pop(r)
for r,x,y,a in changes:
 q=item(r,x,y,a)
 actual=[v for v in issues(q) if not v.startswith('court:')]
 overlaps=[other for other,z in P.items() if hit(q['court'],z['court'],0)]
 assert not actual and not overlaps,(r,actual,overlaps)
 P[r]=q
result['placements']=P
result['manual_locality_changes']=[{'ref':r,'origin_mm':P[r]['origin'],'angle':a} for r,x,y,a in changes]
result['routing_constraints']=[
 'Protection FETs remain separated from current shunts and protector IC; routing must establish low-resistance wide copper and clean Kelvin sensing.',
 'No routed voltage-drop, current-loop, thermal or production qualification is claimed.',
 'MCU/clock and IMU clusters are rigidly preserved; regulator C20/C21 were intentionally improved beside VIN instead of retaining their old relative positions.'
]
labels=[]
def text(s,x,y,side='F',angle=0):labels.append({'text':s,'position':[x,y],'side':side,'angle':angle})
for s,x,y in [('PWR',-9,8),('G1',-9,11.2),('G2',-8.5,14.4)]:
 text(s,x,y,'B');text(s,x,y,'F')
text('EN',-14.0,4.2,'B')
text('BOOT',16.7,3,'B',90)
text('GND',10.2,-2.25,'B')
for s,x,y in [('BAT',-3.7,21.3),('NTC',8.8,15.25)]:text(s,x,y)
for s,x in [('TX',9.06),('RX',11.6),('G',14.14)]:text(s,x,3.65)
for i,s in enumerate(['RST','CS','DC','MOSI','SCK','GND','VCC']):text(s,-7.62+i*2.54,23.0)
result['interface_labels']=labels
(W/'placements.json').write_text(json.dumps(result,indent=2))
print('Locality revision and',len(labels),'labels prepared')
