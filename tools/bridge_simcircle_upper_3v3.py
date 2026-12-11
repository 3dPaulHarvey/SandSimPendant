"""Move a short global 3V3 crossing to the rear outside local ground reserves."""
from pathlib import Path
import argparse,json,tempfile,subprocess,shutil,sys,hashlib
import pcbnew as p
from review_simcircle_lcd_routing import private_load,copper_key,SOURCE,CLI
from lcd_mate_route_geometry import LocalRouter
a=argparse.ArgumentParser();a.add_argument('--board',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
args=a.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
source_hash=hashlib.sha256(args.board.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='mate_upper_bridge_') as tmp:
    tmp=Path(tmp);b=private_load(args.board,tmp,'b')
    removed=[copper_key(t) for t in b.GetTracks() if t.Type()!=p.PCB_VIA_T and t.GetNetname()=='3V3' and t.GetLayer()==p.F_Cu
             and set([LocalRouter.xy(t.GetStart()),LocalRouter.xy(t.GetEnd())])=={(105.5,92.3),(107.75,94.55)}]
    assert len(removed)==1
    protected=private_load(Path('tmp/lcd_mate_routing/power/controls_5389db2854f04d8aa5a9b2ad7100a994/board.kicad_pcb'),tmp,'protected')
    keep_ts={copper_key(t) for t in protected.GetTracks() if t.GetNetname()=='BAT_TS'}
    removed.extend(copper_key(t) for t in b.GetTracks() if t.GetNetname()=='BAT_TS' and copper_key(t) not in keep_ts)
    inp=tmp/'source.kicad_pcb';out=tmp/'trimmed.kicad_pcb';keys=tmp/'keys.json'
    p.SaveBoard(str(inp),b);keys.write_text(json.dumps(removed))
    subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),str(inp),str(out),str(keys)],check=True)
    b=private_load(out,tmp,'trimmed');r=LocalRouter(b);old={copper_key(t) for t in b.GetTracks()}
    top=(105.55,92.35);bottom=(106.25,93.05)
    r.segment('3V3',(105.5,92.3),top,.3,p.F_Cu);r.via('3V3',top)
    r.segment('3V3',top,bottom,.3,p.B_Cu);r.via('3V3',bottom)
    r.segment('3V3',bottom,(107.75,94.55),.3,p.F_Cu)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(args.output),b)
    for name in ['fp-lib-table']:shutil.copyfile(SOURCE/name,args.output.parent/name)
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',args.output.with_suffix('.kicad_pro'))
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',args.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    args.output.with_suffix('.changes.json').write_text(json.dumps({'source':str(args.board),'source_sha256':source_hash,
        'removed':removed,'added':[copper_key(t) for t in b.GetTracks() if copper_key(t) not in old]},indent=2)+'\n')
subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(args.output.with_suffix('.drc.json')),str(args.output)],check=True)
