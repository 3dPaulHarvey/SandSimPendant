"""Relocate the TX escape and complete both UART routes in a private candidate."""
from pathlib import Path
import argparse,json,tempfile,subprocess,shutil,sys
import pcbnew as p
from review_simcircle_lcd_routing import private_load,copper_key,SOURCE,CLI
from lcd_mate_route_geometry import LocalRouter
a=argparse.ArgumentParser();a.add_argument('--board',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
a.add_argument('--j8-y',type=float,help='Authorized vertical move of the UART wire pads')
args=a.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='mate_uart_finish_') as tmp:
    tmp=Path(tmp);b=private_load(args.board,tmp,'source')
    removed=[copper_key(t) for t in b.GetTracks() if t.GetNetname()=='UART_TX']
    inp=tmp/'original.kicad_pcb';trim=tmp/'trimmed.kicad_pcb';keys=tmp/'keys.json'
    p.SaveBoard(str(inp),b);keys.write_text(json.dumps(removed))
    subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),str(inp),str(trim),str(keys)],check=True)
    b=private_load(trim,tmp,'trimmed');quiet=[]
    if args.j8_y is not None:
        j8=next(f for f in b.GetFootprints() if f.GetReference()=='J8')
        j8.SetPosition(p.VECTOR2I(j8.GetPosition().x,p.FromMM(args.j8_y)))
    for z in b.Zones():
        if z.GetIsRuleArea() and z.IsOnLayer(p.F_Cu) and z.GetDoNotAllowTracks():
            bb=z.Outline().BBox();quiet.append({'absolute':True,'box':[p.ToMM(bb.GetX()),p.ToMM(bb.GetY()),p.ToMM(bb.GetRight()),p.ToMM(bb.GetBottom())]})
    r=LocalRouter(b,quiet,step=.025);old={copper_key(t) for t in b.GetTracks()}
    via=(109.15,98.0)
    r.path('UART_TX',[(108.38,98.65),(108.775,98.65),(108.85,98.575),(109.15,98.575),via],.15,p.B_Cu);r.via('UART_TX',via)
    p.SaveBoard(str(args.output.parent/'local.kicad_pcb'),b)
    tasks=[('UART_RX',(108.95,99.05),r.xy(r.pad('J8',2).GetPosition())),('UART_TX',via,r.xy(r.pad('J8',1).GetPosition()))];results=[]
    for net,start,end in tasks:
        try:
            r.route(net,start,end,.15,start_layers=(0,1),end_layers=(0,1),allow_vias=True,max_nodes=2400000)
            result={'net':net,'routed':True}
        except RuntimeError as e:result={'net':net,'routed':False,'error':str(e)}
        results.append(result);print(json.dumps(result),flush=True)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(args.output),b)
    for name in ['fp-lib-table']:shutil.copyfile(SOURCE/name,args.output.parent/name)
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',args.output.with_suffix('.kicad_pro'))
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',args.output.parent/'local.kicad_pro')
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',args.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    args.output.with_suffix('.changes.json').write_text(json.dumps({'source':str(args.board),'removed':removed,
        'added':[copper_key(t) for t in b.GetTracks() if copper_key(t) not in old],'tasks':results},indent=2)+'\n')
subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(args.output.with_suffix('.drc.json')),str(args.output)],check=True)
