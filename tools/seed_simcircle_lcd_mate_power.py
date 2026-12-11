"""Private, reproducible critical power placement/routing seed; never fabrication release."""
from pathlib import Path
import argparse,json,shutil,subprocess,uuid,sys
import pcbnew as p
from lcd_mate_route_geometry import LocalRouter

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'hardware/pcb/simcircle_lcd_mate'
CLI=Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
# Retain detached SWIG wrappers until the worker exits (KiCad 10 ownership).
DETACHED=[]
POSITIONS={
    'U3':(107.3,90.55,90), 'C18':(107.3,86.8,180),
    'C16':(111.1,88.6,180), 'C17':(112.2,91.15,90),
    'R13':(107.3,84.7,0), 'R14':(110.6,87.0,0), 'R15':(114,91.1,90),
    'Q4':(106.1,108.9,180), 'Q5':(107.8,113.1,180),
    'J1':(109.06,105.4,0), 'J8':(84,97.5,270),
    'R27':(109.95,108.2,0), 'R28':(108.4,116,0), 'J4':(93.8,121.27,90),
    'R17':(113.8,107.8,90),
    'R25':(102.175,118.8,270),
}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--routes',action='store_true');ap.add_argument('--logic');ap.add_argument('--trunks',action='store_true');ap.add_argument('--finish',action='store_true');ap.add_argument('--repair-sense',action='store_true');args=ap.parse_args()
    w=ROOT/'tmp/lcd_mate_routing/power'/('seed_'+uuid.uuid4().hex);w.mkdir(parents=True)
    for ext in ['kicad_pcb','kicad_pro']:
        shutil.copyfile(SRC/('simcircle_lcd_mate.'+ext),w/('board.'+ext))
    shutil.copyfile(SRC/'fp-lib-table',w/'fp-lib-table')
    shutil.copytree(SRC/'SimCircle_RevB.pretty',w/'SimCircle_RevB.pretty')
    b=p.LoadBoard(args.logic or str(w/'board.kicad_pcb'));moves=[]
    for zone in b.Zones():zone.UnFill()
    for f in b.GetFootprints():
        if f.GetReference() not in POSITIONS:continue
        x,y,angle=POSITIONS[f.GetReference()]
        moves.append({'ref':f.GetReference(),'before':[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees()],'after':[x,y,angle]})
        f.SetOrientationDegrees(angle);f.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)))
        f.Reference().SetPosition(f.GetPosition());f.Value().SetPosition(f.GetPosition())
    quiet=json.loads((ROOT/'tmp/simcircle_mating_board/placements.json').read_text())['quiet_reserves']
    for a in quiet:
        if a['owner']=='U3':a['box']=[5.75,-11.0,8.85,-7.9]
    (w/'quiet_reserves.json').write_text(json.dumps(quiet,indent=2))
    if args.routes:route_power(b,quiet,w)
    if args.trunks:route_trunks(b,quiet,w)
    if args.finish:finish_power(b,quiet,w)
    if args.repair_sense:repair_sense(b,quiet,w)
    if list(b.Zones()):p.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity();p.SaveBoard(str(w/'board.kicad_pcb'),b)
    (w/'moves.json').write_text(json.dumps(moves,indent=2))
    subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(w/'drc.json'),str(w/'board.kicad_pcb')],check=True)
    d=json.loads((w/'drc.json').read_text())
    power_nets=['VBUS','BAT_POS','SYS_RAW','SYS_SW','CELL_N','SENSE_IN','SENSE_MID','FET_MID','PROT_VDD','3V3','VINA','SW_L1','SW_L2','RF_3V3','VDD_SPI','PROT_VM']
    (w/'power_connectivity_native.json').write_text(json.dumps({net:[v for v in d['unconnected_items'] if any('['+net+']' in it['description'] for it in v['items'])] for net in power_nets},indent=2))
    result={'work':str(w),'tracks':len(list(b.GetTracks())),'violations':d['violations'],'unconnected':len(d['unconnected_items'])}
    (ROOT/'tmp/lcd_mate_routing/power/latest.json').write_text(json.dumps({'work':str(w)},indent=2))
    print(json.dumps(result,indent=2))

def repair_sense(b,quiet,w):
    for t in list(b.GetTracks()):
        if t.GetNetname() in ['PROT_VDD','PROT_VM']:
            b.Remove(t);DETACHED.append(t)
    r=LocalRouter(b,quiet=quiet);log=[]
    def pt(ref,pin):return r.xy(r.pad(ref,pin).GetPosition())
    for net,a,z in [('PROT_VM',('U6',6),('R20',2)),('PROT_VDD',('U6',5),('R19',2)),('PROT_VDD',('C25',1),('U6',5))]:
        try:
            r.route(net,pt(*a),pt(*z),.18,allow_vias=True,via_diameter=.45,via_drill=.2)
            log.append({'net':net,'status':'routed','a':a,'b':z})
        except RuntimeError as e:log.append({'net':net,'status':'failed','message':str(e)})
    (w/'repair_sense.json').write_text(json.dumps(log,indent=2))

def finish_power(b,quiet,w):
    r=LocalRouter(b,quiet=quiet);log=[]
    def pt(ref,pin):return r.xy(r.pad(ref,pin).GetPosition())
    jobs=[('VBUS',('J2','A9'),('J2','B4'),.35),('VBUS',('J2','A4'),('J2','B9'),.35),
          ('VBUS',('J2','A4'),('J2','A9'),.35),('VBUS',('C26',1),('J2','A4'),.30),
          ('PROT_VM',('U6',6),('R20',2),.15),
          ('GND',('R20',1),('R26',2),.20)]
    for net,a,z,width in jobs:
        try:
            r.route(net,pt(*a),pt(*z),width,allow_vias=(net!='GND'),via_diameter=(.45 if net=='PROT_VM' else .6),via_drill=(.2 if net=='PROT_VM' else .3))
            log.append({'net':net,'a':a,'b':z,'status':'routed'})
        except RuntimeError as exc:log.append({'net':net,'a':a,'b':z,'status':'failed','message':str(exc)})
    (w/'finish.json').write_text(json.dumps(log,indent=2))

def route_trunks(b,quiet,w):
    r=LocalRouter(b,quiet=quiet);log=[]
    def pt(ref,pin):return r.xy(r.pad(ref,pin).GetPosition())
    jobs=[
        ('VBUS',('J2','A9'),('C16',1),.50),
        ('BAT_POS',('J1',1),('C17',1),.60),
        ('SYS_RAW',('C18',1),('Q1',2),.60),
        ('SYS_SW',('Q1',3),('C20',1),.60),
        ('SYS_SW',('Q1',3),('J3',7),.60),
        ('SYS_RAW',('Q1',2),('R1',1),.25),
        ('BAT_POS',('J1',1),('R19',1),.25),
        ('CELL_N',('U6',4),('C25',2),.18),
        ('CELL_N',('Q4',2),('C25',2),.25),
        ('PROT_VDD',('R19',2),('C25',1),.20),
        ('PROT_VDD',('C25',1),('U6',5),.18),
        ('3V3',('C24',1),('C6',1),.40),
        ('3V3',('C24',1),('C2',1),.40),
        ('3V3',('C2',1),('C4',1),.30),
        ('3V3',('C4',1),('C7',1),.30),
        ('3V3',('C7',1),('R7',1),.20),
        ('3V3',('C7',1),('R6',1),.20),
        ('3V3',('C22',1),('C15',1),.25),
        ('3V3',('C15',1),('R11',1),.20),
        ('3V3',('C15',1),('C1',1),.25),
        ('3V3',('C24',1),('R5',1),.25),
    ]
    for net,a,z,width in jobs:
        print(f'ROUTE {net} {a}->{z} w={width}',flush=True)
        before=len(list(b.GetTracks()))
        try:
            r.route(net,pt(*a),pt(*z),width,allow_vias=True,via_diameter=.6,via_drill=.3)
            log.append({'net':net,'a':a,'b':z,'width':width,'objects':len(list(b.GetTracks()))-before,'status':'routed'})
        except RuntimeError as exc:log.append({'net':net,'a':a,'b':z,'width':width,'status':'failed','message':str(exc)})
        p.SaveBoard(str(w/'partial.kicad_pcb'),b)
        (w/'trunks.json').write_text(json.dumps(log,indent=2))
    b.BuildConnectivity()
    clusters=[]
    for net in ['VBUS','BAT_POS','SYS_RAW','SYS_SW','CELL_N','SENSE_IN','SENSE_MID','FET_MID','PROT_VDD','3V3','VINA']:
        pads=[q for f in b.GetFootprints() for q in f.Pads() if q.GetNetname()==net]
        clusters.append({'net':net,'pads':[(q.GetParentFootprint().GetReference(),q.GetNumber()) for q in pads],
                        'connected_first':[(q.GetParentFootprint().GetReference(),q.GetNumber()) for q in b.GetConnectivity().GetConnectedPads(pads[0])]})
    (w/'power_connectivity.json').write_text(json.dumps(clusters,indent=2))

def route_power(b,quiet,w):
    r=LocalRouter(b,quiet=quiet)
    def pt(ref,pin):return r.xy(r.pad(ref,pin).GetPosition())
    def path(net,coords,width):r.path(net,[(100+x,100+y) for x,y in coords],width)
    # Two switch-current paths remain on B.Cu; wide copper begins past fine-pitch pins.
    path('SW_L1',[(-10.05,.03),(-10.05,.53)],.24)
    path('SW_L1',[(-10.05,.53),(-10.05,3.03),(-10.235,3.215),(-10.235,4.73)],.60)
    path('SW_L2',[(-7.25,.03),(-7.25,.53)],.24)
    path('SW_L2',[(-7.25,.53),(-7.25,2.6),(-7.865,3.215),(-7.865,4.73)],.60)
    # VIN pair to the two nearby ceramic reservoirs.
    for y in [-.47,-.97]:path('SYS_SW',[(-10.05,y),(-10.7,y)],.24)
    path('SYS_SW',[(-10.7,-.47),(-10.7,-.97),(-11.525,-1.2)],.45)
    path('SYS_SW',[(-11.525,-1.2),(-11.525,1.18),(-11.5,1.18)],.60)
    # Output-power pair; feedback uses a separate quiet trace to the output capacitor.
    for y in [-.97,-.47]:path('3V3',[(-7.25,y),(-6.5,y)],.24)
    path('3V3',[(-6.5,-.47),(-6.5,-1.07),(-5.625,-1.07)],.45)
    path('3V3',[(-5.625,-3.52),(-5.625,1.38)],.80)
    path('3V3',[(-7.25,-1.47),(-6.6,-1.47),(-6.6,-3.52),(-5.625,-3.52)],.18)
    # VINA bypass/control pins. Do not connect VINA directly to VIN.
    path('VINA',[(-7.25,-2.47),(-7.25,-5.35),(-9.13,-5.35),(-9.13,-4.67)],.18)
    path('VINA',[(-9.13,-4.67),(-10.7,-3.1),(-10.7,-1.47),(-10.05,-1.47)],.18)
    path('VINA',[(-10.7,-1.97),(-10.05,-1.97)],.18)
    path('GND',[(-7.25,-1.97),(-8.15,-1.97)],.20)
    for ref,pin,target in [('C19',2,(91.83,96.1)),('C20',2,(85.4,101.18)),('C21',2,(85.4,98.8)),('C22',2,(98.4,97.85)),('C23',2,(98.5,98.93)),('C24',2,(98.5,101.38))]:
        r.path('GND',[pt(ref,pin),target],.25);r.via('GND',target,.6,.3)
    # Charger local power nodes, all on the component side.
    r.path('SYS_RAW',[pt('U3',10),pt('U3',11)],.24)
    r.path('SYS_RAW',[pt('U3',11),(107.55,88.25),(108.25,88.25),pt('C18',1)],.30)
    r.path('VBUS',[pt('U3',13),(109.6,89.8)],.24)
    r.path('VBUS',[(109.6,89.8),(110.6,89.8),pt('C16',1)],.40)
    r.path('BAT_POS',[pt('U3',2),pt('U3',3)],.24)
    r.path('BAT_POS',[pt('U3',2),(107.55,92.75),(110.5,92.75),pt('C17',1)],.30)
    r.path('GND',[pt('U3',4),(106.55,90.95)],.2)
    r.path('GND',[pt('U3',8),(106.9,89.8)],.2)
    for ref,pin,target in [('C18',2,(105.5,86.8)),('C16',2,(109.25,88.2)),('C17',2,(111.25,90.8))]:
        r.path('GND',[pt(ref,pin),target],.20);r.via('GND',target,.45,.2)
    # Low-side protection return: separate CELL_N, FET_MID and SENSE_IN throughout.
    for ref,net in [('Q4','CELL_N'),('Q5','SENSE_IN')]:
        r.path(net,[pt(ref,1),pt(ref,2),pt(ref,3)],.30)
    r.path('CELL_N',[pt('J1',2),(111.6,107.05),(107.535,107.05),pt('Q4',2)],.80)
    r.path('CELL_N',[pt('R27',2),(111.6,107.375),(111.6,107.05)],.30)
    r.path('FET_MID',[pt('Q4',5),(105.5425,111.4),pt('Q5',5)],1.0)
    r.path('SENSE_IN',[pt('Q5',2),(110.3,112.77)],.30)
    r.path('SENSE_IN',[(110.3,112.77),(110.3,115.0),(106.5,115.0),(106.5,114.8),(104.4,114.8),pt('R25',1)],.60)
    r.path('SENSE_IN',[pt('R28',2),(109.225,115.0)],.30)
    r.path('SENSE_MID',[pt('R25',2),pt('R26',1)],1.2)
    r.path('GND',[pt('R26',2),(97.425,114.4)],1.0)
    for x in [95.8,96.6,97.425]:
        r.via('GND',(x,114.4),.6,.3)
    r.path('GND',[(95.8,114.4),(96.6,114.4),(97.425,114.4)],1.0)

if __name__=='__main__':main()
