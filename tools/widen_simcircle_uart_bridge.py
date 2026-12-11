"""Widen an existing rear supply bridge and route the last UART connection."""
from pathlib import Path
import argparse,json,tempfile,subprocess,shutil,sys
import pcbnew as p
from review_simcircle_lcd_routing import private_load,copper_key,SOURCE,CLI
from lcd_mate_route_geometry import LocalRouter

a=argparse.ArgumentParser();a.add_argument('--board',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
a.add_argument('--bottom-x',type=float,default=106.65)
args=a.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='mate_wide_uart_') as tmp:
    tmp=Path(tmp);b=private_load(args.board,tmp,'source');removed=[]
    top=(105.55,92.35);old=(106.25,93.05);end=(107.75,94.55)
    for t in b.GetTracks():
        if t.GetNetname()!='3V3':continue
        if t.Type()==p.PCB_VIA_T:
            take=LocalRouter.xy(t.GetPosition())==old
        else:
            ends={LocalRouter.xy(t.GetStart()),LocalRouter.xy(t.GetEnd())}
            take=(t.GetLayer()==p.B_Cu and ends=={top,old}) or (t.GetLayer()==p.F_Cu and ends=={old,end})
        if take:removed.append(copper_key(t))
    assert len(removed)==3,removed
    inp=tmp/'original.kicad_pcb';trim=tmp/'trimmed.kicad_pcb';keys=tmp/'keys.json'
    p.SaveBoard(str(inp),b);keys.write_text(json.dumps(removed))
    subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),str(inp),str(trim),str(keys)],check=True)
    b=private_load(trim,tmp,'trimmed');quiet=[]
    for z in b.Zones():
        if z.GetIsRuleArea() and z.IsOnLayer(p.F_Cu) and z.GetDoNotAllowTracks():
            bb=z.Outline().BBox();quiet.append({'absolute':True,'box':[p.ToMM(v) for v in (bb.GetX(),bb.GetY(),bb.GetRight(),bb.GetBottom())]})
    r=LocalRouter(b,quiet,step=.025);before={copper_key(t) for t in b.GetTracks()}
    bottom=(args.bottom_x,round(args.bottom_x-13.2,6))
    r.segment('3V3',top,bottom,.3,p.B_Cu);r.via('3V3',bottom);r.segment('3V3',bottom,end,.3,p.F_Cu)
    result={'net':'UART_TX'}
    try:
        r.route('UART_TX',(109.15,98.0),r.xy(r.pad('J8',1).GetPosition()),.15,start_layers=(0,1),end_layers=(0,1),allow_vias=True,max_nodes=2400000)
        result['routed']=True
    except RuntimeError as e:result.update(routed=False,error=str(e))
    print(json.dumps(result),flush=True)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(args.output),b)
    shutil.copyfile(SOURCE/'fp-lib-table',args.output.parent/'fp-lib-table')
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',args.output.with_suffix('.kicad_pro'))
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',args.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    args.output.with_suffix('.changes.json').write_text(json.dumps({'source':str(args.board),'removed':removed,
        'added':[copper_key(t) for t in b.GetTracks() if copper_key(t) not in before],'tasks':[result]},indent=2)+'\n')
subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(args.output.with_suffix('.drc.json')),str(args.output)],check=True)
