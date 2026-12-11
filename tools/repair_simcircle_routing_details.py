"""Correct recorded edge clearance and ground thermals on a private routed PCB."""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, tempfile, sys
import pcbnew as p
from review_simcircle_lcd_routing import copper_key, private_load, SOURCE
from lcd_mate_route_geometry import LocalRouter

arg=argparse.ArgumentParser(description=__doc__)
arg.add_argument('--board',type=Path,required=True)
arg.add_argument('--output',type=Path,required=True)
a=arg.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True)
before=hashlib.sha256(a.board.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='mate_routing_details_') as temp:
    b=private_load(a.board,Path(temp),'input')
    tracks=list(b.GetTracks())
    selected=[t for t in tracks if t.Type()!=p.PCB_VIA_T and t.GetNetname()=='GATE'
              and ((abs(p.ToMM(t.GetStart().x)-89.022)<.00001 and abs(p.ToMM(t.GetStart().y)-114.477)<.00001)
                   or (abs(p.ToMM(t.GetEnd().x)-89.022)<.00001 and abs(p.ToMM(t.GetEnd().y)-114.477)<.00001))
              and abs(p.ToMM(t.GetLength())-2.011)<.002]
    assert len(selected)==1,'Expected the recorded gate edge-clearance segment'
    endpoints={(v.x,v.y) for v in [selected[0].GetStart(),selected[0].GetEnd()]}
    removed=[]
    for t in tracks:
        if t.Type()==p.PCB_VIA_T or t.GetNetname()!='GATE':continue
        if any((v.x,v.y) in endpoints for v in [t.GetStart(),t.GetEnd()]):
            removed.append(copper_key(t))
    assert len(removed)==3
    temp=Path(temp)
    original=temp/'original.kicad_pcb'; trimmed=temp/'trimmed.kicad_pcb'
    keys=temp/'remove.json'; keys.write_text(json.dumps(removed));p.SaveBoard(str(original),b)
    subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),
                    str(original),str(trimmed),str(keys)],check=True)
    b=private_load(trimmed,temp,'rerouting')
    old_keys={copper_key(t) for t in b.GetTracks()}
    router=LocalRouter(b)
    router.route('GATE',(87.6,112.025),(89.022,118.346),.15,allow_vias=False)
    additions=[copper_key(t) for t in b.GetTracks() if copper_key(t) not in old_keys]
    changes={'removed':removed,'added':additions}
    pads=[]
    for f in b.GetFootprints():
        if f.GetReference() not in {'J2','J5'}:continue
        for pad in f.Pads():
            if pad.GetNetname()=='GND':
                pad.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
                pads.append(f.GetReference()+'.'+pad.GetNumber())
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.output),b)
    shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',a.output.with_suffix('.kicad_pro'))
    shutil.copyfile(SOURCE/'fp-lib-table',a.output.parent/'fp-lib-table')
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',a.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    a.output.with_suffix('.changes.json').write_text(json.dumps({'source_sha256':before,'copper_changes':changes,
        'solid_GND_pad_connections':pads,'reason':'Reroute GATE with allowed 0.15mm signal width and edge clearance at lower-left neck; eliminate incomplete ground thermals without reducing clearance rules.'},indent=2)+'\n')
assert hashlib.sha256(a.board.read_bytes()).hexdigest()==before
cli=Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
subprocess.run([str(cli),'pcb','drc','--format','json','--output',str(a.output.with_suffix('.drc.json')),str(a.output)],check=True)
d=json.loads(a.output.with_suffix('.drc.json').read_text())
print(json.dumps({'output':str(a.output),'violations':len(d['violations']),'unconnected':len(d['unconnected_items']),
                  'types':sorted(set(v['type'] for v in d['violations']))}))
