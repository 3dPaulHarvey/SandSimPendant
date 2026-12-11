"""Connect the charger's timer resistor through the local component gap."""
from pathlib import Path
import argparse,tempfile,shutil,subprocess,json,sys
import pcbnew as p
from lcd_mate_route_geometry import LocalRouter
from review_simcircle_lcd_routing import private_load,SOURCE,CLI,copper_key
a=argparse.ArgumentParser();a.add_argument('--board',type=Path,required=True);a.add_argument('--output',type=Path,required=True);a.add_argument('--y',type=float,default=91.2)
a.add_argument('--swap-resistors',action='store_true')
args=a.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='mate_short_tmr_') as temp:
    b=private_load(args.board,Path(temp),'board');r=LocalRouter(b)
    if args.swap_resistors:
        protected=private_load(Path('tmp/lcd_mate_routing/integration/uart_08/board.kicad_pcb'),Path(temp),'protected')
        keep={copper_key(t) for t in protected.GetTracks() if t.GetNetname()=='STRAP46'}
        removed=[copper_key(t) for t in b.GetTracks() if t.GetNetname()=='STRAP46' and copper_key(t) not in keep]
        inp=Path(temp)/'source.kicad_pcb';out=Path(temp)/'trimmed.kicad_pcb';keys=Path(temp)/'keys.json'
        p.SaveBoard(str(inp),b);keys.write_text(json.dumps(removed))
        subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),str(inp),str(out),str(keys)],check=True)
        b=private_load(out,Path(temp),'trimmed');r=LocalRouter(b,quiet=json.loads(Path('tmp/lcd_mate_routing/power/controls_5389db2854f04d8aa5a9b2ad7100a994/quiet_reserves.json').read_text()))
        for ref,pt in [('R15',(110.2,94.4)),('R10',(114.,91.1))]:
            f=next(f for f in b.GetFootprints() if f.GetReference()==ref);f.SetPosition(r.point(pt));f.SetOrientationDegrees(90)
    vias=[t for t in b.GetTracks() if t.GetNetname()=='TMR' and t.Type()==p.PCB_VIA_T]
    assert len(vias)==1,[(r.xy(t.GetPosition())) for t in vias]
    start=r.xy(vias[0].GetPosition());end=r.xy(r.pad('R15','1').GetPosition());old={copper_key(t) for t in b.GetTracks()}
    if args.swap_resistors:r.route('TMR',start,end,.15,start_layers=(0,1),allow_vias=True,max_nodes=1400000)
    else:r.path('TMR',[start,(start[0]+abs(start[1]-args.y),args.y),(end[0],args.y),end],.15,p.B_Cu)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(args.output),b)
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',args.output.with_suffix('.kicad_pro'))
    shutil.copyfile(SOURCE/'fp-lib-table',args.output.parent/'fp-lib-table')
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',args.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    args.output.with_suffix('.changes.json').write_text(json.dumps({'source':str(args.board),'added':[copper_key(t) for t in b.GetTracks() if copper_key(t) not in old]},indent=2))
subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(args.output.with_suffix('.drc.json')),str(args.output)],check=True)
