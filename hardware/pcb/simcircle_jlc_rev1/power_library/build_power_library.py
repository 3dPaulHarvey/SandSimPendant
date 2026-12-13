"""Generate source-drawing based footprints and explicit power net contract.
Run with KiCad's Python to produce/validate the library. Does not modify a board.
"""
from pathlib import Path
import json, math, hashlib, re
import pcbnew
IO=pcbnew.PCB_IO_KICAD_SEXPR()

HERE=Path(__file__).resolve().parent
LIB=HERE/'SimCircle_JLC.pretty'
OLD=HERE.parents[1]/'simcircle_lcd_mate_routed'/'SimCircle_RevB.pretty'
LIB.mkdir(exist_ok=True)

def fmt(n): return f'{n:.6f}'.rstrip('0').rstrip('.') if n else '0'
def pad(num,x,y,w,h,layers='"F.Cu" "F.Paste" "F.Mask"',radius=.05):
    ratio=min(.25,radius/min(w,h)) if radius else 0
    shape='roundrect' if ratio else 'rect'
    rr=f'(roundrect_rratio {fmt(ratio)})' if ratio else ''
    return f'(pad "{num}" smd {shape} (at {fmt(x)} {fmt(y)}) (size {fmt(w)} {fmt(h)}) (layers {layers}) {rr})'
def rect(x,y,w,h,layer,width=.05):
    return f'(fp_rect (start {fmt(x-w/2)} {fmt(y-h/2)}) (end {fmt(x+w/2)} {fmt(y+h/2)}) (stroke (width {width}) (type solid)) (fill none) (layer "{layer}"))'
def writefp(name,desc,body,cy,pads):
    text=f'''(footprint "{name}" (version 20260206) (generator "pcbnew") (layer "F.Cu")
    (descr "{desc}") (attr smd)
    (property "Reference" "REF**" (at 0 {-cy[1]/2-.55}) (layer "F.SilkS") (effects (font (size .65 .65) (thickness .12))))
    (property "Value" "{name}" (at 0 {cy[1]/2+.55}) (layer "F.Fab") (effects (font (size .65 .65) (thickness .1))))
    {rect(0,0,*body,'F.Fab',.1)}
    {rect(0,0,*cy,'F.CrtYd')}
    (fp_line (start {-body[0]/2} {-body[1]/2+.35}) (end {-body[0]/2+.35} {-body[1]/2}) (stroke (width .1) (type solid)) (layer "F.Fab"))
    '''+'\n'.join(pads)+'\n)\n'
    (LIB/(name+'.kicad_mod')).write_text(text,encoding='utf-8')

# TI DLA0010A drawing4223750/D pages36-37. Pin8 copper and split paste differ.
p=[]
for n in range(1,6): p.append(pad(n,-.9,(n-3)*.5,.6,.25))
for n in (6,7,9,10): p.append(pad(n,.75,(8-n)*.5,.9,.25))
p.append(pad(8,.55,0,1.3,.25,'"F.Cu" "F.Mask"'))
p.extend([pad('',.175,0,.55,.25,'"F.Paste"'),pad('',.925,0,.55,.25,'"F.Paste"')])
writefp('TPS63802_DLA10','TI TPS63802DLAR DLA0010A 2x3 HotRod; drawing4223750D copper/paste; no exposed-pad/thermal-via required in footprint; https://www.ti.com/lit/ds/symlink/tps63802.pdf',(2,3),(2.9,3.5),p)

# TI Q2 drawing4222322/A recommended top-view PCB pattern, not package-bottom image.
p=[]
for n,y in ((1,-.65),(2,0),(3,.65)): p.append(pad(n,-.975,y,.45,.3))
for n,y in ((6,-.65),(5,0),(4,.65)): p.append(pad(n,.975,y,.45,.3))
p.append(pad(7,.095,.65,.75,.3))
p.append(pad(8,0,-.325,1,.95,'"F.Cu" "F.Mask"'))
# Two apertures, 68% paste coverage of drain thermal land (before corner rounding).
p.extend([pad('',-.25,-.325,.4,.81,'"F.Paste"'),pad('',.25,-.325,.4,.81,'"F.Paste"')])
writefp('CSD13202Q2_2x2','TI CSD13202Q2 drawing4222322A; 6 perimeter plus thermal7(S),8(D); gate3; drain1,2,5,6,8; source4,7; https://www.ti.com/lit/ds/symlink/csd13202q2.pdf',(2,2),(2.9,2.6),p)

# Manufacturer DFE201612E sheet: overall copper2.0,gap0.9,height1.6.
writefp('Murata_DFE201612E','Murata/Toko DFE201612E manufacturer land pattern; two0.55x1.6 lands,gap0.9,span2.0; 2.0x1.6 body max2.2x1.8',(2,1.6),(2.7,2.3),[pad(1,-.725,0,.55,1.6,radius=0),pad(2,.725,0,.55,1.6,radius=0)])

# HoLLR manufacturer Ho-A2 Sep2023 page8: A(vertical)=4.0,L(gap)=4.1,B(padlength)=2.1.
writefp('HoLLR2512_3W','Milliohm HoLLR2512 Ho-A2 2023-09-08 p8; 15mohm uses A4.0 L4.1 B2.1 recommended pads; do not substitute oldWSL pattern',(6.4,3.2),(8.8,4.5),[pad(1,-3.1,0,2.1,4,radius=0),pad(2,3.1,0,2.1,4,radius=0)])

def layer_set(*layers):
    s=pcbnew.LSET()
    for l in layers:s.AddLayer(l)
    return s
def smd(fp,num,x,y,w,h,layers):
    p=pcbnew.PAD(fp);p.SetNumber(str(num));p.SetAttribute(pcbnew.PAD_ATTRIB_SMD);p.SetShape(pcbnew.PAD_SHAPE_RECT)
    p.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)));p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(w),pcbnew.FromMM(h)));p.SetLayerSet(layer_set(*layers));fp.Add(p);return p
def thermal_variant(oldname,newname,padnum,size,holecoords,pastes):
    # Preserve original perimeter pads and models byte-for-byte; replace only EP.
    text=(OLD/(oldname+'.kicad_mod')).read_text(encoding='utf-8')
    depth=0;quoted=False;escaped=False;start=None;spans=[]
    for i,c in enumerate(text):
        if quoted:
            if escaped: escaped=False
            elif c=='\\':escaped=True
            elif c=='"':quoted=False
            continue
        if c=='"':quoted=True
        elif c=='(':
            depth+=1
            if depth==2:start=i
        elif c==')':
            if depth==2:
                token=text[start:i+1]
                if re.match(r'\(pad\s+"'+str(padnum)+r'"',token) or (re.match(r'\(pad\s+""',token) and 'F.Paste' in token):spans.append((start,i+1))
            depth-=1
    for a,b in reversed(spans):text=text[:a]+text[b:]
    text=text.replace(oldname,newname)
    text=re.sub(r'\(tags\s+"[^"]*"\)', '(tags "QFN ordinary plated thermal holes component-side mask islands")',text)
    text=re.sub(r'\(descr\s+"[^"]*"\)', '(descr "Ordinary 0.30 mm plated thermal holes, 0.40 mm component-side mask islands and segmented paste; no resin fill/cap. TI SLUA271C construction; assembly, voiding and thermal validation required. Original perimeter pads retained.")',text)
    additions=[]
    # Solder-side mask islands .40mm around ordinary .30mm plated drills;
    # opposite side remains tented. Copper thermal pad is continuous.
    additions.append(pad(padnum,0,0,size,size,'"F.Cu"',radius=0)[:-1]+' (property pad_prop_heatsink) (zone_connect 2))')
    for x,y in holecoords:
        additions.append(f'(pad "{padnum}" thru_hole circle (at {x} {y}) (size 0.6 0.6) (drill 0.3) (layers "*.Cu") (property pad_prop_heatsink) (zone_connect 2))')
    # Rectangular apertures tile EP except .4mm square tent islands at holes.
    xb=sorted(set([-size/2,size/2]+[q for x,y in holecoords for q in (x-.2,x+.2)]))
    yb=sorted(set([-size/2,size/2]+[q for x,y in holecoords for q in (y-.2,y+.2)]))
    maskarea=0
    for xa,xx in zip(xb,xb[1:]):
        for ya,yy in zip(yb,yb[1:]):
            cx,cy=(xa+xx)/2,(ya+yy)/2
            if any(abs(cx-hx)<.2000001 and abs(cy-hy)<.2000001 for hx,hy in holecoords): continue
            additions.append(pad('',cx,cy,xx-xa,yy-ya,'"F.Mask"',radius=0));maskarea+=(xx-xa)*(yy-ya)
    for x,y,w,h in pastes:additions.append(pad('',x,y,w,h,'"F.Paste"',radius=0))
    end=text.rfind(')');text=text[:end]+'\n'+'\n'.join(additions)+'\n'+text[end:]
    (LIB/(newname+'.kicad_mod')).write_text(text,encoding='utf-8')
    return {'holes':len(holecoords),'finished_drill_mm':.3,'pad_diameter_mm':.6,'solder_mask_island_mm':.4,'ep_area_mm2':size*size,'mask_open_mm2':maskarea,'paste_area_mm2':sum(w*h for x,y,w,h in pastes),'paste_percent':100*sum(w*h for x,y,w,h in pastes)/(size*size),'min_paste_width_mm':min(min(w,h) for x,y,w,h in pastes)}

u1ranges=[(-2.85,-1.7),(-1.3,-.2),(.2,1.3),(1.7,2.85)]
u1paste=[((a+b)/2,(c+d)/2,b-a-.04,d-c-.04) for a,b in u1ranges for c,d in u1ranges]
u1thermal=thermal_variant('ESP32-S3FH4R2_QFN56_7x7_EP5.7_VIPPO','ESP32S3_QFN56_7x7_TentedThermal',57,5.7,[(x,y) for x in (-1.5,0,1.5) for y in (-1.5,0,1.5)],u1paste)
u3paste=[(0,0,1.5,.36),(0,-.7,1.5,.18),(0,.7,1.5,.18),(0,-.4,.36,.4),(0,.4,.36,.4)]
u3thermal=thermal_variant('BQ24074_VQFN16_EP1.6_VIPPO','BQ24074_RGT16_TentedThermal',17,1.6,[(x,y) for x in (-.4,.4) for y in (-.4,.4)],u3paste)

contract={
'status':'Implemented prototype footprints and electrical contract; process/thermal/fault qualification still required',
'library':'SimCircle_JLC.pretty',
'U4':{'mpn':'TPS63802DLAR','jlc':'C2845237','footprint':'SimCircle_JLC:TPS63802_DLA10','pins':{'1':'SYS_SW','2':'GND','3':'GND','4':'REG_FB','5':None,'6':'3V3','7':'SW_L2','8':'GND','9':'SW_L1','10':'SYS_SW'},'pin_functions':{'1':'EN','2':'MODE','3':'AGND','4':'FB','5':'PG','6':'VOUT','7':'L2','8':'GND','9':'L1','10':'VIN'},'mode':'MODE low: automaticPFM/PWM; enabled only with latchSYS_SW; PGunusedNC'},
'L1':{'mpn':'DFE201612E-R47M=P2','jlc':'C668312','value':'0.47uH','footprint':'SimCircle_JLC:Murata_DFE201612E','pins':{'1':'SW_L2','2':'SW_L1'}},
'Q4':{'mpn':'CSD13202Q2','jlc':'C187839','footprint':'SimCircle_JLC:CSD13202Q2_2x2','pins':{'1':'FET_MID','2':'FET_MID','3':'FET_DOUT','4':'CELL_N','5':'FET_MID','6':'FET_MID','7':'CELL_N','8':'FET_MID'}},
'Q5':{'mpn':'CSD13202Q2','jlc':'C187839','footprint':'SimCircle_JLC:CSD13202Q2_2x2','pins':{'1':'FET_MID','2':'FET_MID','3':'FET_COUT','4':'SENSE_IN','5':'FET_MID','6':'FET_MID','7':'SENSE_IN','8':'FET_MID'}},
'R25':{'mpn':'HoLLR2512-3W-15mR-1%','jlc':'C2985715','value':'15mohm 3W','footprint':'SimCircle_JLC:HoLLR2512_3W','pins':{'1':'SENSE_IN','2':'SENSE_MID'}},
'R26':{'mpn':'HoLLR2512-3W-15mR-1%','jlc':'C2985715','value':'15mohm 3W','footprint':'SimCircle_JLC:HoLLR2512_3W','pins':{'1':'SENSE_MID','2':'GND'}},
'R31':{'value':'56k','jlc':'C23206','pins':{'1':'3V3','2':'REG_FB'}},
'R32':{'value':'10k','jlc':'C25804','pins':{'1':'REG_FB','2':'GND'}},
'C20':{'value':'10uF 10V X7R','pins':{'1':'SYS_SW','2':'GND'}},'C21':{'value':'10uF 10V X7R','pins':{'1':'SYS_SW','2':'GND'}},
'C22':{'value':'22uF 25V X5R','pins':{'1':'3V3','2':'GND'}},'C23':{'value':'22uF 25V X5R','pins':{'1':'3V3','2':'GND'}},
'remove_refs':['C19','C24'],'remove_old_converter_net':'VINA',
'thermal':{'U1':dict(footprint='SimCircle_JLC:ESP32S3_QFN56_7x7_TentedThermal',**u1thermal),'U3':dict(footprint='SimCircle_JLC:BQ24074_RGT16_TentedThermal',**u3thermal),'construction':'continuousCuEP; ordinaryPTH, component-side mask islands and opposite-side mask tenting, paste not printed over drills; no resin/coppercap; must obtain manufacturability/voiding review'},
'layout':{'U4':'Input C20/C21 close to VIN10/GND8; output C22/C23 close to VOUT6/GND8; inductor between SW9/SW7 with wide short same-layer copper; R31/R32 and AGND3 quiet takeoffs join GND near IC; no switching copper under feedback','protection':'CELL_N -> Q4 source -> common FET_MID drains -> Q5 source -> R25 -> R26 -> GND; PROT_VM R20 Kelvin at R26 GND end; U6 VSS Kelvin at Q4 source; do not bridge CELL_N and GND'},
'protection_review':{'decision':'Retain CSD13202Q2 as prototype candidate; unknown cell minimum impedance prevents worst-case fault qualification. No known operating requirement establishes a definite failure that would justify another substitution yet.','BQ29700_OCD_V':.100,'BQ29700_OCD_extreme_V':[.085,.115],'BQ29700_OCD_nominal_ms':20,'BQ29700_SCD_nominal_V':.5,'BQ29700_SCD_detector_max_us':375,'additional_gate_turnoff_delay':'Must be added to detector delay; not measured','shunts_total_nominal_ohm':.030,'threshold_formula':'I_OCD = V_OCD / (R25 + R26 + RdsQ4 + RdsQ5 + sensed copper resistance)','prior_layout_nominal_trip_A':1.5634,'prior_layout_value_is_not_new_layout_guarantee':True,'FET_VDS_absolute_max_V':12,'FET_VGS_absolute_max_V':8,'FET_Rds_max_ohm_at2p5V25C':.0116,'FET_headline76A_pulse_duration_us':10,'requirements':['Extract final sensed copper resistance','Check rail/LCD peak load at minimum cell voltage and maximum temperature','Bound cell and cable minimum resistance and fault inductance','Check complete turnoff waveform against FET SOA/voltage limits and shunt pulse capability']},
'sources':{'U4':'https://www.ti.com/lit/ds/symlink/tps63802.pdf','Q4Q5':'https://www.ti.com/lit/ds/symlink/csd13202q2.pdf','L1':'https://downloads.codico.com/misc/Newsletter_Passive/2016/Inductors/Murata_DFE_Serie/dfe201612e.pdf','shunts':'https://atta.szlcsc.com/upload/public/pdf/source/20240531/A254BF4AE89F9A5B5173C176DFCFC547.pdf','thermal':'https://www.ti.com/lit/an/slua271c/slua271c.pdf'}
}
(HERE/'power_contract.json').write_text(json.dumps(contract,indent=2),encoding='utf-8')
audit={}
for path in LIB.glob('*.kicad_mod'):
    fp=IO.FootprintLoad(str(LIB),path.stem);assert fp is not None,path
    audit[path.stem]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'pads':[{'n':p.GetNumber(),'x':round(pcbnew.ToMM(p.GetPosition().x),6),'y':round(pcbnew.ToMM(p.GetPosition().y),6),'w':round(pcbnew.ToMM(p.GetSize().x),6),'h':round(pcbnew.ToMM(p.GetSize().y),6),'drill':round(pcbnew.ToMM(p.GetDrillSize().x),6),'layers':p.GetLayerSet().FmtBin()} for p in fp.Pads()]}
(HERE/'footprint_readback.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
print('Generated',len(audit),'footprints; contract ready. Thermal paste:',u1thermal['paste_percent'],u3thermal['paste_percent'])


