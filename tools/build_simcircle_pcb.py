"""Generate the two-layer, wired-module SimCircle Rev A prototype with KiCad 10.

Run with KiCad's bundled Python. No external autorouter or footprint downloads.
Geometry is generated from installed KiCad footprints; native DRC is a separate
mandatory release check. This script does not claim circuit/charging validation.
"""
from pathlib import Path
import csv
import heapq
import json
import math
import pcbnew as p
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware' / 'pcb' / 'simcircle_rev_a'
OUT.mkdir(parents=True, exist_ok=True)
LIB = Path(r'C:\Program Files\KiCad\10.0\share\kicad\footprints')
NAME = 'simcircle_rev_a'
STEP = 0.254
W, H = 65.0, 50.0
ORIGIN = (100.0, 100.0)
b = p.BOARD()
b.SetCopperLayerCount(2)
ds = b.GetDesignSettings()
ds.SetBoardThickness(p.FromMM(1.6))
ds.m_MinClearance = p.FromMM(0.25)
ds.m_CopperEdgeClearance = p.FromMM(0.5)
ds.m_TrackMinWidth = p.FromMM(0.3)
ds.m_ViasMinSize = p.FromMM(0.8)
ds.m_ViasMinAnnularWidth = p.FromMM(0.2)
ds.m_MinThroughDrill = p.FromMM(0.4)
ds.m_HoleToHoleMin = p.FromMM(0.25)
ds.m_SilkClearance = p.FromMM(0.15)

def pos(x, y):
    return p.VECTOR2I(p.FromMM(x + ORIGIN[0]), p.FromMM(y + ORIGIN[1]))

def xy(v):
    return (round(p.ToMM(v.x) - ORIGIN[0], 6), round(p.ToMM(v.y) - ORIGIN[1], 6))

net_names = ['BAT_RAW','BAT_SW','GND','GATE','Q2_COLLECTOR','Q2_BASE','HOLD',
             '3V3','Q3_BASE','SENSE','LCD_RST','LCD_CS','LCD_DC','LCD_MOSI',
             'LCD_SCK','IMU_SDA','IMU_SCL','GAME1','GAME2']
nets = {}
for name in net_names:
    n = p.NETINFO_ITEM(b, name)
    b.Add(n)
    nets[name] = n

parts = []
pads = []
footprints = {}

def text(label, x, y, size=0.9, layer=p.F_SilkS, justify=0, angle=0):
    t = p.PCB_TEXT(b)
    t.SetText(label)
    t.SetPosition(pos(x,y))
    t.SetTextSize(p.VECTOR2I(p.FromMM(size),p.FromMM(size)))
    t.SetTextThickness(p.FromMM(0.15))
    t.SetLayer(layer)
    t.SetHorizJustify(justify)
    t.SetTextAngle(p.EDA_ANGLE(angle, p.DEGREES_T))
    b.Add(t)
    return t

def component(ref, value, lib, fpname, x, y, mapping, angle=0, label=None):
    fp = p.FootprintLoad(str(LIB / (lib+'.pretty')), fpname)
    if fp is None:
        raise RuntimeError(fpname)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetFPID(p.LIB_ID(lib, fpname))
    fp.SetPosition(pos(x,y))
    fp.SetOrientationDegrees(angle)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    b.Add(fp)
    footprints[ref] = fp
    for pad in fp.Pads():
        num = pad.GetNumber()
        net = mapping.get(num)
        if net:
            pad.SetNet(nets[net])
        px,py = xy(pad.GetPosition())
        sx,sy = p.ToMM(pad.GetSizeX()),p.ToMM(pad.GetSizeY())
        if round(pad.GetOrientationDegrees()) % 180 == 90:
            sx,sy = sy,sx
        pads.append(dict(ref=ref,pin=num,net=net,x=px,y=py,sx=sx,sy=sy,
                         drill=p.ToMM(pad.GetDrillSize().x),
                         shape=int(pad.GetShape())))
    parts.append(dict(reference=ref,value=value,footprint=lib+':'+fpname,
                      x_mm=x,y_mm=y,rotation_deg=angle,pads=mapping))
    if label:
        text(label[0],label[1],label[2],label[3] if len(label)>3 else 0.9)
    return fp

HEADER = 'Connector_PinHeader_2.54mm'
def header(ref,value,count,x,y,nn,angle=0):
    return component(ref,value,HEADER,f'PinHeader_1x{count:02d}_P2.54mm_Vertical',
                     x,y,{str(i+1):n for i,n in enumerate(nn)},angle)

header('J1','BATTERY_1S',2,25.4,5.08,['BAT_RAW','GND'],90)
esp = ['BAT_SW','GND','GND','3V3','SENSE','HOLD','LCD_CS','LCD_DC',
       'LCD_RST','LCD_MOSI','LCD_SCK','IMU_SDA','IMU_SCL','GAME1','GAME2']
header('J2','ESP_WIRED_HARNESS',15,5.08,7.62,esp)
lcd = ['LCD_RST','LCD_CS','LCD_DC','LCD_MOSI','LCD_SCK','GND','BAT_SW']
header('J3','LCD_WIRED_HARNESS',7,59.69,8.89,lcd)
header('J4','IMU_WIRED_HARNESS',4,59.69,31.75,
       ['BAT_SW','GND','IMU_SCL','IMU_SDA'])
header('J5','POWER_BUTTON',2,20.32,45.72,['GATE','GND'],90)
header('J6','GAME1_BUTTON',2,35.56,45.72,['GAME1','GND'],90)
header('J7','GAME2_BUTTON',2,49.53,45.72,['GAME2','GND'],90)

RFP = 'R_Axial_DIN0204_L3.6mm_D1.6mm_P7.62mm_Horizontal'
for ref,val,x,y,nn,lab in [
    ('R1','1k',20.32,15.24,['BAT_RAW','GATE'],('R1 1k',24.13,13.1)),
    ('R2','4.7k',38.1,35.56,['Q2_BASE','HOLD'],('R2 4k7',41.91,33.4)),
    ('R3','100k',27.94,30.48,['Q2_BASE','GND'],('R3 100k',31.75,28.3)),
    ('R4','470',33.02,20.32,['GATE','Q2_COLLECTOR'],('R4 470',36.83,18.2)),
    ('R5','22k',16.51,35.56,['3V3','Q3_BASE'],('R5 22k',20.32,33.4)),
]:
    component(ref,val,'Resistor_THT',RFP,x,y,{'1':nn[0],'2':nn[1]},label=lab)

component('Q1','LP0701N3-G','Package_TO_SOT_THT','TO-92_Inline_Wide',
          38.1,10.16,{'1':'BAT_RAW','2':'GATE','3':'BAT_SW'},
          label=('Q1 LP0701',40.64,6.3))
component('Q2','2N2222_EBC','Package_TO_SOT_THT','TO-92_Inline_Wide',
          38.1,27.94,{'1':'GND','2':'Q2_BASE','3':'Q2_COLLECTOR'},
          label=('Q2 E B C',40.64,23.9))
component('Q3','2N2222_EBC','Package_TO_SOT_THT','TO-92_Inline_Wide',
          20.32,25.4,{'1':'GND','2':'Q3_BASE','3':'SENSE'},
          label=('Q3 E B C',22.86,21.5))
component('D1','BAT85','Diode_THT','D_DO-34_SOD68_P7.62mm_Horizontal',
          17.78,19.05,{'1':'GATE','2':'Q3_BASE'},label=('D1 BAT85',23.0,17.3))

for i,(x,y) in enumerate([(2.54,2.54),(62.46,2.54),(2.54,47.46),(62.46,47.46)],1):
    component(f'H{i}','M2_NPTH','MountingHole','MountingHole_2.2mm_M2',x,y,{})

for label,x,y,size in [
    ('SIMCIRCLE A',13.5,2.3,1.0),('J1 +  -',26.67,2.3,0.85),
    ('S G D',40.64,13.6,0.8),('J2 ESP',8.4,5.2,0.9),
    ('J3 LCD',56.8,6.1,0.9),('J4 IMU',57.3,28.9,0.9),
    ('J5 POWER',21.59,42.6,0.85),('J6 GAME1',36.83,42.6,0.85),
    ('J7 GAME2',50.8,42.6,0.85),('PROTO / WIRED MODULES',32.5,39.5,0.9),
]:
    text(label,x,y,size)

for i,label in enumerate(['B+','B-','GND','3V3','5','6','1','2','8 RST','9','7','12','13','10','11']):
    text(label,7.25,7.62+2.54*i,0.85,justify=p.GR_TEXT_H_ALIGN_LEFT)
for i,label in enumerate(['RST','CS','DC','SDA','SCL','GND','VCC']):
    text(label,57.5,8.89+2.54*i,0.85,justify=p.GR_TEXT_H_ALIGN_RIGHT)
for i,label in enumerate(['VCC','GND','SCL','SDA']):
    text(label,57.5,31.75+2.54*i,0.85,justify=p.GR_TEXT_H_ALIGN_RIGHT)
for x in [20.32,35.56,49.53]:
    text('1  G',x+1.27,48.2,0.85)
text('65 x 50 mm | 2L | 1.6 mm FR4',32.5,3,1.0,p.B_SilkS)
text('Rev A prototype - GPIO8 LCD reset',32.5,39.5,0.9,p.B_SilkS)
text('Battery charging path unverified',32.5,41.5,0.9,p.B_SilkS)
for t in b.Drawings():
    if isinstance(t,p.PCB_TEXT) and t.GetLayer()==p.B_SilkS:
        t.SetMirrored(True)

for a,c in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
    s=p.PCB_SHAPE()
    s.SetShape(p.SHAPE_T_SEGMENT)
    s.SetStart(pos(*a)); s.SetEnd(pos(*c)); s.SetWidth(p.FromMM(0.05)); s.SetLayer(p.Edge_Cuts)
    b.Add(s)

# Conservative geometry-based grid router. DRC independently checks exact copper.
NX,NY = int(W/STEP)+1,int(H/STEP)+1
GX,GY=np.meshgrid(np.arange(NX)*STEP,np.arange(NY)*STEP,indexing='ij')
segments=[]
vias=[]
def blocked_for(net,width):
    margin=width/2+0.25+0.035
    edge=0.5+width/2+0.04
    mask=(GX<edge)|(GX>W-edge)|(GY<edge)|(GY>H-edge)
    mask=np.stack((mask.copy(),mask.copy()))
    for a in pads:
        if a['net']==net:
            continue
        dx,dy=GX-a['x'],GY-a['y']
        if a['shape']==int(p.PAD_SHAPE_CIRCLE):
            obstacle=dx*dx+dy*dy < (max(a['sx'],a['sy'])/2+margin)**2
        else:
            ex=np.maximum(np.abs(dx)-a['sx']/2,0)
            ey=np.maximum(np.abs(dy)-a['sy']/2,0)
            obstacle=ex*ex+ey*ey < margin*margin
        # Mechanical holes have no pad net, and are kept clear on both layers.
        mask[0]|=obstacle; mask[1]|=obstacle
    for n,layer,a,c,w in segments:
        if n==net: continue
        vx,vy=c[0]-a[0],c[1]-a[1]
        u=np.clip(((GX-a[0])*vx+(GY-a[1])*vy)/(vx*vx+vy*vy),0,1)
        d2=(GX-a[0]-u*vx)**2+(GY-a[1]-u*vy)**2
        mask[layer]|=d2<(w/2+margin)**2
    for n,x,y in vias:
        if n!=net:
            ob=(GX-x)**2+(GY-y)**2<(0.4+margin)**2
            mask[0]|=ob;mask[1]|=ob
    return mask

def search(a,c,net,width,preferred):
    mask=blocked_for(net,width)
    # A layer transition needs the full via clearance on BOTH copper layers.
    vm=blocked_for(net,0.8)
    via_block=vm[0]|vm[1]
    sx,sy=round(a[0]/STEP),round(a[1]/STEP)
    tx,ty=round(c[0]/STEP),round(c[1]/STEP)
    distances={};parent={};queue=[]
    def heuristic(x,y):
        dx,dy=abs(tx-x),abs(ty-y)
        return max(dx,dy)+(math.sqrt(2)-1)*min(dx,dy)
    for layer in [preferred,1-preferred]:
        state=(layer,sx,sy)
        if mask[state]:continue
        cost=0.0 if layer==preferred else 0.1
        distances[state]=cost
        heapq.heappush(queue,(cost+heuristic(sx,sy),cost,state))
    directions=[(1,0,1),(-1,0,1),(0,1,1),(0,-1,1),
                (1,1,math.sqrt(2)),(-1,-1,math.sqrt(2)),(1,-1,math.sqrt(2)),(-1,1,math.sqrt(2))]
    end=None
    while queue:
        _,cost,u=heapq.heappop(queue)
        if cost>distances.get(u,float('inf'))+1e-8:continue
        l,x,y=u
        if (x,y)==(tx,ty):end=u;break
        opts=[]
        for dx,dy,dist in directions:
            xx,yy=x+dx,y+dy
            if not(0<=xx<NX and 0<=yy<NY) or mask[l,xx,yy]:continue
            if dx and dy and (mask[l,x+dx,y] or mask[l,x,y+dy]):continue
            opts.append(((l,xx,yy),dist*(1.0 if l==preferred else 1.03)))
        if not via_block[x,y]:opts.append(((1-l,x,y),14.0))
        for v,extra in opts:
            nc=cost+extra
            if nc+1e-8<distances.get(v,float('inf')):
                distances[v]=nc;parent[v]=u
                h=heuristic(v[1],v[2])
                heapq.heappush(queue,(nc+h,nc,v))
    if end is None:raise RuntimeError(f'Cannot route {net}: {a} -> {c}')
    path=[end]
    while path[-1] in parent:path.append(parent[path[-1]])
    return list(reversed(path))

def add_segment(net,layer,a,c,width):
    if a==c:return
    tr=p.PCB_TRACK(b);tr.SetStart(pos(*a));tr.SetEnd(pos(*c))
    tr.SetWidth(p.FromMM(width));tr.SetLayer(p.F_Cu if layer==0 else p.B_Cu)
    tr.SetNet(nets[net]);b.Add(tr)
    segments.append((net,layer,a,c,width))

def emit_path(net,path,width):
    start=path[0];last=start;direction=None
    for u in path[1:]:
        if u[0]!=last[0]:
            add_segment(net,last[0],(start[1]*STEP,start[2]*STEP),(last[1]*STEP,last[2]*STEP),width)
            x,y=last[1]*STEP,last[2]*STEP
            if (net,x,y) not in vias:
                via=p.PCB_VIA(b);via.SetPosition(pos(x,y));via.SetWidth(p.FromMM(0.8));via.SetDrill(p.FromMM(0.4))
                via.SetViaType(p.VIATYPE_THROUGH);via.SetLayerPair(p.F_Cu,p.B_Cu);via.SetNet(nets[net]);b.Add(via)
                vias.append((net,x,y))
            start=u;last=u;direction=None
            continue
        d=(u[1]-last[1],u[2]-last[2])
        if direction is not None and d!=direction:
            add_segment(net,last[0],(start[1]*STEP,start[2]*STEP),(last[1]*STEP,last[2]*STEP),width)
            start=last
        direction=d;last=u
    add_segment(net,last[0],(start[1]*STEP,start[2]*STEP),(last[1]*STEP,last[2]*STEP),width)

order=['BAT_RAW','BAT_SW','GATE','Q2_COLLECTOR','Q2_BASE','Q3_BASE','3V3','HOLD','SENSE',
       'LCD_RST','LCD_CS','LCD_DC','LCD_MOSI','LCD_SCK','IMU_SDA','IMU_SCL','GAME1','GAME2','GND']
for net in order:
    pp=[(a['x'],a['y']) for a in pads if a['net']==net]
    connected=[pp.pop(0)]
    width=0.8 if net in ['BAT_RAW','BAT_SW','GND'] else 0.3
    while pp:
        _,a,c=min((math.dist(a,c),a,c) for a in connected for c in pp)
        path=search(a,c,net,width,1 if net=='GND' else 0)
        emit_path(net,path,width)
        connected.append(c);pp.remove(c)
    print(f'Routed {net}',flush=True)

zone=p.ZONE(b);zone.SetLayer(p.B_Cu);zone.SetNet(nets['GND'])
zone.SetLocalClearance(p.FromMM(0.25));zone.SetMinThickness(p.FromMM(0.25))
zone.SetPadConnection(p.ZONE_CONNECTION_THERMAL)
zone.SetThermalReliefGap(p.FromMM(0.3));zone.SetThermalReliefSpokeWidth(p.FromMM(0.5))
outline=zone.Outline();outline.NewOutline()
for x,y in [(0.5,0.5),(W-0.5,0.5),(W-0.5,H-0.5),(0.5,H-0.5)]:
    q=pos(x,y);outline.Append(q.x,q.y)
b.Add(zone)
b.SetFileName(str(OUT/(NAME+'.kicad_pcb')))
b.BuildConnectivity()
p.ZONE_FILLER(b).Fill(b.Zones())
p.SaveBoard(str(OUT/(NAME+'.kicad_pcb')),b)
# Persist fabrication constraints in a real KiCad project, as board files alone
# do not store the complete DRC settings. No DRC exclusions or ignored findings.
project = {
    'meta': {'filename': NAME+'.kicad_pro', 'version': 1},
    'board': {'design_settings': {
        'meta': {'version': 2}, 'drc_exclusions': [],
        'rules': {'min_clearance':0.25,'min_copper_edge_clearance':0.5,
                  'min_track_width':0.3,'min_through_hole_diameter':0.4,
                  'min_via_diameter':0.8,'min_via_annular_width':0.2,
                  'min_hole_to_hole':0.25,'min_hole_clearance':0.25,
                  'min_silk_clearance':0.15,'min_text_height':0.8,
                  'min_text_thickness':0.12,'min_resolved_spokes':2},
        'rule_severities': {'silk_overlap':'error','silk_over_copper':'error',
                            'courtyards_overlap':'error','unconnected_items':'error',
                            'missing_courtyard':'warning',
                            'track_not_centered_on_via':'warning',
                            'tuning_profile_track_geometries':'warning',
                            'footprint_filters_mismatch':'warning',
                            'footprint_type_mismatch':'warning'}
    }},
    'net_settings': {'meta':{'version':3}, 'classes':[
        {'name':'Default','clearance':0.25,'track_width':0.3,'via_diameter':0.8,'via_drill':0.4},
        {'name':'Power','clearance':0.25,'track_width':0.8,'via_diameter':0.8,'via_drill':0.4}
    ], 'netclass_patterns':[{'netclass':'Power','pattern':n} for n in ['BAT_RAW','BAT_SW','GND']]}
}
(OUT/(NAME+'.kicad_pro')).write_text(json.dumps(project,indent=2)+'\n')
manifest=dict(name=NAME,status='PROTOTYPE - circuit operating margins and enclosure fit unvalidated',
              dimensions_mm=[W,H],layers=2,thickness_mm=1.6,
              nets=net_names,parts=parts,pads=pads,tracks=len(segments),vias=len(vias),
              authority=['FINAL_WIRING.md','shared/BoardConfig.h'],
              lcd_reset_gpio=8,interface='Off-board modules connected by labeled wires; no direct module mounting')
(OUT/'board_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
with (OUT/'bom.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['reference','value','footprint'])
    writer.writeheader()
    for a in parts:writer.writerow({k:a[k] for k in writer.fieldnames})
print(json.dumps(dict(board=str(OUT/(NAME+'.kicad_pcb')),tracks=len(segments),vias=len(vias))))
