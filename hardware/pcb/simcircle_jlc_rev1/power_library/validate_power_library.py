"""Native KiCad readback checks; writes machine-readable geometry evidence."""
from pathlib import Path
import json, math
import pcbnew

HERE=Path(__file__).resolve().parent
LIB=HERE/'SimCircle_JLC.pretty'
OLD=HERE.parents[1]/'simcircle_lcd_mate_routed'/'SimCircle_RevB.pretty'
IO=pcbnew.PCB_IO_KICAD_SEXPR()
loaded=[]
def load(lib,name):
    f=IO.FootprintLoad(str(lib),name)
    assert f is not None,name
    loaded.append(f)
    return f
def mm(n):return round(pcbnew.ToMM(n),6)
def data(p):
    return {'number':p.GetNumber(),'x':mm(p.GetPosition().x),'y':mm(p.GetPosition().y),
        'width':mm(p.GetSize().x),'height':mm(p.GetSize().y),'drill':mm(p.GetDrillSize().x),
        'copper':p.GetLayerSet().Contains(pcbnew.F_Cu),
        'mask':p.GetLayerSet().Contains(pcbnew.F_Mask),
        'paste':p.GetLayerSet().Contains(pcbnew.F_Paste),
        'back_mask':p.GetLayerSet().Contains(pcbnew.B_Mask)}
allpads={p.stem:[data(x) for x in load(LIB,p.stem).Pads()] for p in sorted(LIB.glob('*.kicad_mod'))}
checks=[]
def check(name,condition):
    checks.append({'check':name,'pass':bool(condition)})
    assert condition,name
def close(a,b):return abs(a-b)<1e-6
def pin(name,n):return next(p for p in allpads[name] if p['number']==str(n))
for name,count in [('TPS63802_DLA10',10),('CSD13202Q2_2x2',8),('Murata_DFE201612E',2),('HoLLR2512_3W',2)]:
    numbered=[p for p in allpads[name] if p['number']]
    check(name+' unique copper pad numbering',len(numbered)==count and len({p['number'] for p in numbered})==count and all(p['copper'] for p in numbered))
check('TPS63802 asymmetric pin8 land', all(close(pin('TPS63802_DLA10',8)[k],v) for k,v in {'x':.55,'y':0,'width':1.3,'height':.25}.items()))
check('TPS63802 pin1 and pin10 orientation',pin('TPS63802_DLA10',1)['x']==-.9 and pin('TPS63802_DLA10',1)['y']==-1 and pin('TPS63802_DLA10',10)['x']==.75 and pin('TPS63802_DLA10',10)['y']==-1)
check('CSD13202 source inner land7',all(close(pin('CSD13202Q2_2x2',7)[k],v) for k,v in {'x':.095,'y':.65,'width':.75,'height':.3}.items()))
check('CSD13202 drain inner land8',all(close(pin('CSD13202Q2_2x2',8)[k],v) for k,v in {'x':0,'y':-.325,'width':1,'height':.95}.items()))
check('Murata2.0span0.9gap',pin('Murata_DFE201612E',1)['x']==-.725 and pin('Murata_DFE201612E',1)['width']==.55)
check('HoLLR8.3span4.1gap',pin('HoLLR2512_3W',1)['x']==-3.1 and pin('HoLLR2512_3W',1)['width']==2.1 and pin('HoLLR2512_3W',1)['height']==4)

thermal=[]
for new,old,n,size,holes in [('ESP32S3_QFN56_7x7_TentedThermal','ESP32-S3FH4R2_QFN56_7x7_EP5.7_VIPPO',57,5.7,9),('BQ24074_RGT16_TentedThermal','BQ24074_VQFN16_EP1.6_VIPPO',17,1.6,4)]:
    oldp=[data(p) for p in load(OLD,old).Pads() if p.GetNumber() and p.GetNumber()!=str(n)]
    newp=[p for p in allpads[new] if p['number'] and p['number']!=str(n)]
    check(new+' perimeter unchanged',oldp==newp)
    ht=[p for p in allpads[new] if p['drill']]
    check(new+' ordinary0.30drills',len(ht)==holes and all(p['drill']==.3 and p['width']==.6 and not p['mask'] and not p['back_mask'] for p in ht))
    ep=[p for p in allpads[new] if p['number']==str(n) and not p['drill']]
    check(new+' continuousEPcopper',len(ep)==1 and ep[0]['width']==size and ep[0]['height']==size and ep[0]['copper'] and not ep[0]['mask'] and not ep[0]['paste'])
    pastes=[p for p in allpads[new] if not p['number'] and p['paste']]
    masks=[p for p in allpads[new] if not p['number'] and p['mask']]
    def intersects(p,h,r):
        dx=max(abs(h['x']-p['x'])-p['width']/2,0)
        dy=max(abs(h['y']-p['y'])-p['height']/2,0)
        return dx*dx+dy*dy < r*r-1e-10
    check(new+' no paste over thermal drills',not any(intersects(p,h,.15) for p in pastes for h in ht))
    check(new+' mask islands cover drills',not any(intersects(p,h,.20) for p in masks for h in ht))
    area=sum(p['width']*p['height'] for p in pastes)
    ratio=area/(size*size)
    check(new+' EPpaste50to70percent',.5<=ratio<=.7)
    minratio=min(p['width']*p['height']/(2*(p['width']+p['height'])*.10) for p in pastes)
    minaspect=min(min(p['width'],p['height'])/.10 for p in pastes)
    check(new+' EPpaste0.10stencilrelease',minratio>.66 and minaspect>1.5)
    thermal.append({'footprint':new,'holes':holes,'paste_percent':ratio*100,'minimum_EP_paste_area_ratio_at_0.10mm_stencil':minratio,'minimum_EP_paste_aspect_ratio_at_0.10mm_stencil':minaspect})
out={'status':'PASS','scope':'manufacturer-land-pattern transcription/native-load/perimeter-retention/paste-mask-drill checks; not whole-board or physical qualification','checks':checks,'thermal':thermal,'pads':allpads}
(HERE/'validation.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print('PASS:',len(checks),'native footprint geometry checks')
