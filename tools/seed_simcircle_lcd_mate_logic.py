"""Private additive MCU/clock/IMU/USB routing seed. Never edits source PCB."""
from pathlib import Path
import argparse, hashlib, json, shutil, uuid, subprocess, math, sys, heapq
import pcbnew as p
from lcd_mate_route_geometry import LocalRouter

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'hardware/pcb/simcircle_lcd_mate/simcircle_lcd_mate.kicad_pcb'
OLD=ROOT/'hardware/pcb/simcircle_rev_b/simcircle_rev_b.kicad_pcb'
OUT=ROOT/'tmp/lcd_mate_routing/logic'

def xy(v):return [round(p.ToMM(v.x),6),round(p.ToMM(v.y),6)]
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def collect(b):
    result={}
    for f in b.GetFootprints():
        result[f.GetReference()]={'position':xy(f.GetPosition()),'angle':f.GetOrientationDegrees(),'side':'B' if f.IsFlipped() else 'F','pads':[]}
        for q in f.Pads():
            if not(q.IsOnLayer(p.F_Cu) or q.IsOnLayer(p.B_Cu)):continue
            bb=q.GetBoundingBox()
            result[f.GetReference()]['pads'].append({'pin':q.GetNumber(),'net':q.GetNetname(),'position':xy(q.GetPosition()),'size':xy(q.GetSize()),'drill':xy(q.GetDrillSize()),'shape':int(q.GetShape()),'angle':q.GetOrientationDegrees(),'bounds':[p.ToMM(bb.GetX()),p.ToMM(bb.GetY()),p.ToMM(bb.GetRight()),p.ToMM(bb.GetBottom())],'layers':[name for name,layer in [('F',p.F_Cu),('B',p.B_Cu)] if q.IsOnLayer(layer)]})
    return result

def copper_path_length(b,net,start,end):
    """Shortest copper-centreline path, joining endpoints within same pad."""
    tracks=[t for t in b.GetTracks() if t.Type()!=p.PCB_VIA_T and t.GetNetname()==net]
    def key(v):return tuple(round(z,4) for z in v)
    segments=[(key(xy(t.GetStart())),key(xy(t.GetEnd()))) for t in tracks]
    nodes=set(q for seg in segments for q in seg);nodes.update([key(start),key(end)])
    adj={q:{} for q in nodes}
    for a,z in segments:
        dx,dy=z[0]-a[0],z[1]-a[1];den=dx*dx+dy*dy
        if not den:continue
        points=[]
        for q in nodes:
            u=((q[0]-a[0])*dx+(q[1]-a[1])*dy)/den
            if -.0001<=u<=1.0001 and math.dist(q,(a[0]+u*dx,a[1]+u*dy))<.0002:points.append((u,q))
        points.sort()
        for (_,v),(_,w) in zip(points,points[1:]):adj[v][w]=adj[w][v]=math.dist(v,w)
    for f in b.GetFootprints():
        for pd in f.Pads():
            if pd.GetNetname()!=net:continue
            bb=pd.GetBoundingBox();x0,y0,x1,y1=[p.ToMM(v) for v in [bb.GetX(),bb.GetY(),bb.GetRight(),bb.GetBottom()]]
            group=[q for q in nodes if x0-.0002<=q[0]<=x1+.0002 and y0-.0002<=q[1]<=y1+.0002]
            for v in group:
                for w in group:adj[v][w]=min(adj[v].get(w,1e9),math.dist(v,w))
    dist={key(start):0};heap=[(0,key(start))]
    while heap:
        d,q=heapq.heappop(heap)
        if q==key(end):return round(d,4)
        if d>dist[q]+1e-8:continue
        for w,l in adj[q].items():
            n=d+l
            if n<dist.get(w,1e9):dist[w]=n;heapq.heappush(heap,(n,w))
    return None

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    job=OUT/('run_'+uuid.uuid4().hex);job.mkdir()
    for src,name in [(SRC,'seed'),(OLD,'old')]:
        shutil.copy2(src,job/(name+'.kicad_pcb'))
        shutil.copy2(src.with_suffix('.kicad_pro'),job/(name+'.kicad_pro'))
    shutil.copytree(SRC.parent/'SimCircle_RevB.pretty',job/'SimCircle_RevB.pretty')
    shutil.copy2(SRC.parent/'fp-lib-table',job/'fp-lib-table')
    b=p.LoadBoard(str(job/'seed.kicad_pcb'));old=p.LoadBoard(str(job/'old.kicad_pcb'))
    moves=[('U5',99.6,90.6,270),('R21',99.0,95.7,90),('R22',100.2,95.7,90),('R9',85.5,93.2,90)]
    for ref,x,y,angle in moves:
        f=next(f for f in b.GetFootprints() if f.GetReference()==ref)
        f.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)));f.SetOrientationDegrees(angle)
    data={'source_sha256':sha(SRC),'old_sha256':sha(OLD),'current':collect(b),'old':collect(old)}
    (OUT/'geometry.json').write_text(json.dumps(data,indent=2))
    quiet=json.loads((ROOT/'tmp/simcircle_mating_board/placements.json').read_text())['quiet_reserves']
    router=LocalRouter(b,quiet=quiet,step=.025)
    def transform(v):
        x,y=xy(v);return [233.93-y,230.85-x]
    selected={'XTAL_P','XTAL_LOAD','XTAL_N','RF_3V3','VDD_SPI'}
    copied=[]
    for t in old.GetTracks():
        if t.GetNetname() not in selected:continue
        if t.Type()==p.PCB_VIA_T:
            router.via(t.GetNetname(),transform(t.GetPosition()),p.ToMM(t.GetWidth(p.F_Cu)),p.ToMM(t.GetDrillValue()))
        else:
            router.segment(t.GetNetname(),transform(t.GetStart()),transform(t.GetEnd()),p.ToMM(t.GetWidth()),p.B_Cu if t.GetLayer()==p.F_Cu else p.F_Cu)
        copied.append(t.GetNetname())
    def pt(ref,pin):return router.xy(router.pad(ref,pin).GetPosition())
    # USB4085 opposing THT rows need a short crossover. Existing THT pads
    # bridge the two D+ contacts on F.Cu; one external via completes the
    # D+ crossover into the ESD input. All subsequent signal copper is B.Cu.
    router.path('USB_DP',[pt('J2','B6'),(100.425,86.6),(99.575,87.45),pt('J2','A6')],.15,p.F_Cu)
    router.path('USB_DM',[pt('J2','B7'),(99.575,86.6),(100.425,87.45),pt('J2','A7')],.15)
    router.path('USB_DP',[pt('J2','A6'),(99.575,88.375),(100.2,89.0)],.15,p.F_Cu)
    router.via('USB_DP',(100.2,89.0))
    router.path('USB_DP',[(100.2,89.0),(100.1375,89.0625),pt('U5',3),pt('U5',4),(100.1375,91.9),(99.8,92.2375),(99.8,94.55),(100.2,94.95),pt('R22',2)],.15)
    router.path('USB_DM',[pt('J2','A7'),(100.425,88.0),(99.0625,89.3625),pt('U5',1),pt('U5',6),(99.0625,91.9),(99.4,92.2375),(99.4,94.55),(99.0,94.95),pt('R21',2)],.15)
    router.path('USB_DP_MCU',[pt('R22',1),(100.2,96.55),(100.7,97.05),pt('U1',26)],.15)
    router.path('USB_DM_MCU',[pt('R21',1),(99.0,96.75),(99.7,97.45),pt('U1',25)],.15)
    # A 1.4mm VBUS reference bridge crosses under the ESD body; outside
    # these two documented local exceptions the entire front corridor is GND.
    router.path('VBUS',[pt('U5',5),(99.6,90.95)],.18)
    router.via('VBUS',(99.6,90.95));router.via('VBUS',(98.2,90.95))
    router.path('VBUS',[(99.6,90.95),(98.2,90.95)],.18,p.F_Cu)
    router.path('VBUS',[(98.2,90.95),(98.2,90.725),pt('C26',1)],.18)
    router.path('GND',[pt('U5',2),(99.6,90.3)],.18);router.via('GND',(99.6,90.3))
    escapes=[]
    for net,ref,pin,points in [
        ('SENSE','U1',10,[(103.93,103.2)]),
        ('UART_RX','U1',50,[(109.2,99.05)]),
        ('IMU_SDA','U2',14,[(90.91,94.4),(89.0,94.4)]),
        ('IMU_SCL','U2',13,[(91.41,94.775),(89.425,94.775),(89.0,95.2)]),
    ]:
        router.path(net,[pt(ref,pin),*points],.15);router.via(net,points[-1]);escapes.append({'net':net,'pad':[ref,pin],'via':points[-1]})
    # Reset exits the bottom edge before changing layers; front copper under
    # the MCU and crystal remains reserved for the reference plane.
    start=pt('U1',4);vm=router.mask('EN',.45,True).any(axis=0);candidates=[]
    for i in range(-48,49):
        for j in range(15,65):
            v=(round((start[0]+i*.025)/.025)*.025,round((start[1]+j*.025)/.025)*.025)
            ix=round((v[0]-80)/.025);iy=round((v[1]-80)/.025)
            if not vm[ix,iy]:candidates.append((math.dist(start,v),v))
    for _,v in sorted(candidates)[:40]:
        try:router.route('EN',start,v,.15,allow_vias=False);router.via('EN',v);escapes.append({'net':'EN','pad':['U1',4],'via':v});break
        except RuntimeError:continue
    else:raise RuntimeError('No EN escape')
    failures=[];completed=[]
    def connect(net,a,z,width=.15):
        try:
            router.route(net,router.xy(router.pad(*a).GetPosition()),router.xy(router.pad(*z).GetPosition()),width,allow_vias=False)
            completed.append([net,a,z])
        except RuntimeError as ex:failures.append(str(ex))
    for net,a,z,width in [
        ('3V3',('U1',20),('C6',1),.18),
        ('3V3',('U1',46),('C7',1),.18),
        ('3V3',('U1',55),('C5',1),.18),
        ('3V3',('U1',56),('C5',1),.18),
        ('3V3',('C5',1),('C4',1),.25),
        ('3V3',('C2',1),('L2',1),.25),
        ('3V3',('U2',5),('C13',1),.15),
        ('3V3',('U2',8),('C14',1),.15),
        ('3V3',('U2',12),('C14',1),.15),
        ('3V3',('C14',1),('C15',1),.20),
        ('3V3',('C13',1),('C15',1),.20),
        ('3V3',('R11',1),('R12',1),.15),
        ('GND',('U2',6),('U2',7),.15),
        ('GND',('U2',7),('C13',2),.18),
    ]:connect(net,a,z,width)
    # Every local ground land receives a short component-side route to an
    # existing thermal ground or an external through via, never drilled into
    # a new signal/component solder land.
    logicrefs=['Y1',*['C'+str(i) for i in range(1,16)],*['R'+str(i) for i in range(6,13)],'U2','U5','C26','R23','R24']
    for ref in logicrefs:
        f=next(f for f in b.GetFootprints() if f.GetReference()==ref)
        for pd in f.Pads():
            if pd.GetNetname()!='GND' or pd.GetDrillSize().x:continue
            if ref=='U2' and pd.GetNumber() in ['6','7']:continue
            if ref=='U5':continue
            start=router.xy(pd.GetPosition());vm=router.mask('GND',.45,True).any(axis=0)
            candidates=[]
            for i in range(-36,37):
                for j in range(-36,37):
                    if not(i or j):continue
                    v=(round((start[0]+i*.025)/.025)*.025,round((start[1]+j*.025)/.025)*.025)
                    if 90.26<v[0]<92.56 and 92.215<v[1]<94.015:continue
                    ix=round((v[0]-80)/.025);iy=round((v[1]-80)/.025)
                    if 0<=ix<router.nx and 0<=iy<router.ny and not vm[ix,iy]:candidates.append((math.dist(start,v),v))
            for _,v in sorted(candidates)[:25]:
                try:router.route('GND',start,v,.18,allow_vias=False);router.via('GND',v);break
                except RuntimeError:continue
            else:failures.append('No short ground via '+ref+'.'+pd.GetNumber())
    zone=p.ZONE(b);zone.SetLayer(p.F_Cu);zone.SetNet(b.FindNet('GND'));zone.SetLocalClearance(p.FromMM(.127));zone.SetMinThickness(p.FromMM(.15))
    zone.SetThermalReliefGap(p.FromMM(.2));zone.SetThermalReliefSpokeWidth(p.FromMM(.25))
    zone.Outline().NewOutline()
    for x,y in [(80,80),(120,80),(120,128),(80,128)]:zone.Outline().Append(p.FromMM(x),p.FromMM(y))
    b.Add(zone);b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(job/'seed.kicad_pcb'),b)
    report=job/'drc.json'
    subprocess.run([str(Path(sys.executable).with_name('kicad-cli.exe')),'pcb','drc','--format','json','--output',str(report),str(job/'seed.kicad_pcb')],check=True)
    drc=json.loads(report.read_text())
    result={'source':str(SRC),'source_sha256':data['source_sha256'],'output':str(job/'seed.kicad_pcb'),'copied_nets':sorted(selected),'copied_objects':len(copied),'completed_connections':completed,'failures':failures,'violations':drc['violations'],'unconnected_count':len(drc['unconnected_items']),'footprint_moves':moves,'front_exceptions':[{'net':'USB_DP','kind':'connector polarity crossover','region_mm':[99.25,86.0,100.775,89.225]},{'net':'VBUS','kind':'ESD reference underbody bridge','region_mm':[97.975,90.725,99.825,91.175]}]}
    result['clock_path_lengths_mm']=[{'net':n,'from':a,'to':z,'length':copper_path_length(b,n,pt(*a),pt(*z))} for n,a,z in [('XTAL_P',('U1',54),('L3',1)),('XTAL_LOAD',('L3',2),('Y1',1)),('XTAL_N',('U1',53),('Y1',3)),('XTAL_LOAD',('Y1',1),('C11',1)),('XTAL_N',('Y1',3),('C12',1))]]
    result['usb_path_lengths_mm']=[{'net':n,'from':a,'to':z,'length':copper_path_length(b,n,pt(*a),pt(*z))} for n,a,z in [('USB_DP',('J2','A6'),('R22',2)),('USB_DM',('J2','A7'),('R21',2)),('USB_DP_MCU',('R22',1),('U1',26)),('USB_DM_MCU',('R21',1),('U1',25))]]
    result['signal_escapes']=escapes
    (job/'audit.json').write_text(json.dumps(result,indent=2));(OUT/'latest.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'output':result['output'],'copied':len(copied),'completed':len(completed),'failures':failures,'violations':len(drc['violations']),'unconnected':len(drc['unconnected_items'])}))

if __name__=='__main__':main()
