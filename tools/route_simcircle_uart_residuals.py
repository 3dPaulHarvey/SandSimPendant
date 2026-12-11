"""Route assigned UART and strap connections on a private PCB copy."""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, tempfile, time, sys
import pcbnew as p
from review_simcircle_lcd_routing import private_load, SOURCE, copper_key, CLI
from lcd_mate_route_geometry import LocalRouter

arg=argparse.ArgumentParser(description=__doc__)
arg.add_argument('--board',type=Path,required=True)
arg.add_argument('--quiet',type=Path,required=True)
arg.add_argument('--output',type=Path,required=True)
arg.add_argument('--move-connectors',action='store_true')
arg.add_argument('--ripup-strap46',action='store_true')
arg.add_argument('--ripup-usb-en2',action='store_true')
arg.add_argument('--fanout',action='store_true')
arg.add_argument('--local-only',action='store_true')
a=arg.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True)
sha=hashlib.sha256(a.board.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='mate_uart_residual_') as temp:
    b=private_load(a.board,Path(temp),'input')
    removed=[]
    if a.ripup_strap46 or a.ripup_usb_en2 or a.fanout:
        ripped=set()
        if a.ripup_strap46:ripped.add('STRAP46')
        if a.ripup_usb_en2:ripped.add('USB_EN2')
        if a.fanout:ripped.update(['UART_RX','STRAP46'])
        removed=[copper_key(t) for t in b.GetTracks() if t.GetNetname() in ripped]
        inp=Path(temp)/'original.kicad_pcb';out=Path(temp)/'trimmed.kicad_pcb';keys=Path(temp)/'keys.json'
        p.SaveBoard(str(inp),b);keys.write_text(json.dumps(removed))
        subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),str(inp),str(out),str(keys)],check=True)
        b=private_load(out,Path(temp),'trimmed')
    moves=[]
    if a.fanout:
        f=next(f for f in b.GetFootprints() if f.GetReference()=='TP3')
        moves.append({'ref':'TP3','old':[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees()],
                      'new':[83.2,95.1,0]})
        f.SetPosition(LocalRouter.point((83.2,95.1)))
        for pad in f.Pads():pad.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
    if a.move_connectors:
        for ref,x,y,angle in [('J8',116.7,96.5,270),('R9',110.0,98.6,90),('TP3',85.5,93.2,0)]:
            f=next(f for f in b.GetFootprints() if f.GetReference()==ref)
            moves.append({'ref':ref,'old':[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees()],
                          'new':[x,y,angle]})
            f.SetOrientationDegrees(angle);f.SetPosition(LocalRouter.point((x,y)))
    r=LocalRouter(b,quiet=json.loads(a.quiet.read_text()))
    p.SaveBoard(str(a.output.parent/'delta_base.kicad_pcb'),b)
    old={copper_key(t) for t in b.GetTracks()};results=[]
    def pos(ref,pin):return r.xy(r.pad(ref,pin).GetPosition())
    tasks=[('UART_TX',pos('U1','49'),pos('J8','1'),(1,),(0,1)),
           ('STRAP45',pos('U1','51'),pos('R9','1'),(1,),(1,)),
           ('UART_RX',(109.2,99.05),pos('J8','2'),(0,1),(0,1))]
    if a.fanout:
        exits={'UART_TX':(109.8,98.5),'UART_RX':(108.95,99.05),'STRAP45':(109.7,99.35),'STRAP46':(110.7,99.35)}
        r.path('UART_TX',[pos('U1','49'),(108.75,98.65),(108.85,98.55),(109.75,98.55),exits['UART_TX']],.15)
        r.segment('UART_RX',pos('U1','50'),exits['UART_RX'],.15,p.B_Cu)
        r.path('STRAP45',[pos('U1','51'),(108.75,99.45),(108.8,99.5),(109.55,99.5),exits['STRAP45']],.15)
        r.path('STRAP46',[pos('U1','52'),(108.75,99.85),(108.8,99.8),(110.25,99.8),(110.7,99.35)],.15)
        for net,pt in exits.items():r.via(net,pt)
        tasks=[(net,exits[net],end,(0,1),el) for net,start,end,sl,el in tasks]
        tasks.sort(key=lambda row:0 if row[0]=='UART_RX' else 1)
    if a.ripup_strap46 or a.fanout:tasks.append(('STRAP46',pos('U1','52'),pos('R10','1'),(1,),(1,)))
    if a.local_only:tasks=[]
    for net,start,end,sl,el in tasks:
        try:
            t=time.monotonic()
            r.route(net,start,end,.15,start_layers=sl,end_layers=el,allow_vias=True,prefer=1,max_nodes=1400000)
            result={'net':net,'status':'routed','seconds':time.monotonic()-t}
        except RuntimeError as e:result={'net':net,'status':'blocked','message':str(e)}
        results.append(result);print(json.dumps(result),flush=True)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.output),b)
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',a.output.with_suffix('.kicad_pro'))
    shutil.copyfile(SOURCE/'fp-lib-table',a.output.parent/'fp-lib-table')
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',a.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    a.output.with_suffix('.changes.json').write_text(json.dumps({'source':str(a.board),'source_sha256':sha,
        'tasks':results,'moves':moves,'removed':removed,'added':[copper_key(t) for t in b.GetTracks() if copper_key(t) not in old]},indent=2)+'\n')
assert hashlib.sha256(a.board.read_bytes()).hexdigest()==sha
subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(a.output.with_suffix('.drc.json')),str(a.output)],check=True)
