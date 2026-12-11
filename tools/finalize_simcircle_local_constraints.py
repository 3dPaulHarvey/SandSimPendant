"""Apply reviewed charger reserve and ground-pad corrections to a private seed."""
from pathlib import Path
import argparse,json,shutil,tempfile,subprocess
import pcbnew as p
from review_simcircle_lcd_routing import private_load,SOURCE,CLI
from lcd_mate_route_geometry import LocalRouter
a=argparse.ArgumentParser();a.add_argument('--board',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
args=a.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='mate_constraints_') as temp:
    b=private_load(args.board,Path(temp),'b')
    zs=[z for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName()=='charger thermal opposite ground'];assert len(zs)==1
    poly=zs[0].Outline();poly.RemoveAllContours();poly.NewOutline()
    for x,y in [(106.2,89.45),(108.4,89.45),(108.4,91.65),(106.2,91.65)]:poly.Append(p.FromMM(x),p.FromMM(y))
    r=LocalRouter(b)
    for ref in ['R16','TP3']:
        f=next(f for f in b.GetFootprints() if f.GetReference()==ref)
        if ref=='TP3':f.SetPosition(r.point((110.0,117.8)))
        for pad in f.Pads():
            if pad.GetNetname()=='GND':pad.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
    r.segment('GND',(110,117.8),(109.1,117.8),.3,p.B_Cu);r.via('GND',(109.1,117.8))
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(args.output),b)
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',args.output.with_suffix('.kicad_pro'))
    shutil.copyfile(SOURCE/'fp-lib-table',args.output.parent/'fp-lib-table')
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',args.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
subprocess.run([str(CLI),'pcb','drc','--format','json','--output',str(args.output.with_suffix('.drc.json')),str(args.output)],check=True)
