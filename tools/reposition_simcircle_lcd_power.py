"""Evaluate an internal power-component rearrangement in a private project."""
from pathlib import Path
import json, shutil, subprocess, uuid
import pcbnew as p

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'hardware/pcb/simcircle_lcd_mate'
W=ROOT/'tmp/lcd_mate_routing/integration'/('placement_'+uuid.uuid4().hex)
W.mkdir(parents=True)
for ext in ['kicad_pcb','kicad_pro']:
    shutil.copyfile(SRC/('simcircle_lcd_mate.'+ext),W/('board.'+ext))
shutil.copyfile(SRC/'fp-lib-table',W/'fp-lib-table')
shutil.copytree(SRC/'SimCircle_RevB.pretty',W/'SimCircle_RevB.pretty')
b=p.LoadBoard(str(W/'board.kicad_pcb'))
positions={
    'U3':(107,90.3,90),'C16':(106.1,87.3,180),
    'C18':(109.8,91.3,90),'C17':(112.4,91.5,90),
    'R13':(109,87.3,90),'R14':(110.8,87.7,90),'R15':(112.6,88.4,90),
    'Q4':(106.1,108.9,180),'Q5':(107.8,113.1,180),
    'J1':(109.06,105.4,0),'J8':(93.8,118.73,90),
    'R27':(105.1,106.3,0),'R28':(110.3,112,90),
}
changes=[]
for f in b.GetFootprints():
    if f.GetReference() not in positions: continue
    x,y,angle=positions[f.GetReference()]
    changes.append({'ref':f.GetReference(),'before':[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees()],
                    'after':[x,y,angle]})
    f.SetOrientationDegrees(angle);f.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)))
    f.Reference().SetPosition(f.GetPosition());f.Value().SetPosition(f.GetPosition())
b.BuildConnectivity();p.SaveBoard(str(W/'board.kicad_pcb'),b)
(W/'moves.json').write_text(json.dumps(changes,indent=2))
cli=Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
subprocess.run([str(cli),'pcb','drc','--format','json','--output',str(W/'drc.json'),str(W/'board.kicad_pcb')],check=True)
d=json.loads((W/'drc.json').read_text())
print(json.dumps({'work':str(W),'violations':d['violations'],'unconnected':len(d['unconnected_items'])},indent=2))
