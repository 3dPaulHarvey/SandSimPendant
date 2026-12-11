"""Apply reviewed silkscreen labels and adopt the routed PCB without copper edits.

Run with KiCad Python and an explicit, validated routed candidate path. The
entire native-interpreted S-expression except top-level gr_text must survive
unchanged. A baseline save makes implicit hidden-field font defaults explicit.
Native DRC and all export audits still run after this step.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import tempfile
import pcbnew as p
from build_simcircle_rev_b_schematic import parse

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/pcb/simcircle_rev_b'
source=Path(sys.argv[1]).resolve()
destination=OUT/'simcircle_rev_b.kicad_pcb'
original=source.read_bytes()
workspace=tempfile.TemporaryDirectory(prefix='simcircle_label_input_')
working=Path(workspace.name)/'source.kicad_pcb'
working.write_bytes(original)
if source.with_suffix('.kicad_pro').exists():
    shutil.copyfile(source.with_suffix('.kicad_pro'),working.with_suffix('.kicad_pro'))
board=p.LoadBoard(str(working))
assert board and len(list(board.GetFootprints()))==85
baseline=Path(workspace.name)/'baseline.kicad_pcb'
p.SaveBoard(str(baseline),board)
baseline_bytes=baseline.read_bytes()
project_bytes=(OUT/'simcircle_rev_b.kicad_pro').read_bytes()
updates=[]

def position(x,y):return p.VECTOR2I(p.FromMM(100+x),p.FromMM(100+y))

replacements={'POWER':'PWR WIRE','GAME 1':'G1 WIRE','GAME 2':'G2 WIRE',
              'S1':'RESET / S1','S2':'BOOT / S2'}
for item in board.GetDrawings():
    if item.GetClass()!='PCB_TEXT':continue
    label=p.Cast_to_PCB_TEXT(item)
    text=label.GetText()
    if text in replacements:
        label.SetText(replacements[text])
        if text in ['S1','S2']:
            label.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)))
        updates.append({'from':text,'to':label.GetText()})
    if text=='D1':
        label.SetPosition(position(26,18.4));updates.append({'text':'D1','position_mm':[26,18.4]})

if not any(item.GetClass()=='PCB_TEXT' and p.Cast_to_PCB_TEXT(item).GetText()=='TX RX G'
           for item in board.GetDrawings()):
    label=p.PCB_TEXT(board);label.SetText('TX RX G');label.SetPosition(position(46.5,39.3))
    label.SetLayer(p.F_SilkS);label.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)))
    label.SetTextThickness(p.FromMM(.12));board.Add(label)
    updates.append({'text':'TX RX G','position_mm':[46.5,39.3]})

def non_text(data):
    node=parse(data.decode('utf8'))
    return [item for item in node if not(isinstance(item,list) and item and item[0]=='gr_text')]

before=non_text(baseline_bytes)
with tempfile.TemporaryDirectory(prefix='simcircle_final_labels_') as directory:
    staged=Path(directory)/'final.kicad_pcb'
    board.SetFileName(str(staged));p.SaveBoard(str(staged),board)
    after_bytes=staged.read_bytes();after=non_text(after_bytes)
    if before!=after:
        def first_difference(a,c,path=()):
            if isinstance(a,list) and isinstance(c,list):
                if len(a)!=len(c):return path,('length',len(a)),('length',len(c))
                for i,(x,y) in enumerate(zip(a,c)):
                    if x!=y:return first_difference(x,y,path+(i,))
            return path,a,c
        print('Non-label comparison:',first_difference(before,after))
        raise RuntimeError('A non-label board element changed; candidate was not adopted')
    if source.read_bytes()!=original:raise RuntimeError('Candidate changed during finalization')
    if (OUT/'simcircle_rev_b.kicad_pro').read_bytes()!=project_bytes:
        raise RuntimeError('Main project rules changed during finalization')
    shutil.copyfile(staged,destination)

digest=lambda data:hashlib.sha256(data).hexdigest()
report={'status':'PASS','source_candidate':str(source.relative_to(ROOT)),
        'source_sha256':digest(original),'board_sha256':digest(destination.read_bytes()),
        'only_intentional_changes_are_top_level_silkscreen_text':True,
        'native_serialization_normalized_before_comparison':True,
        'native_baseline_sha256':digest(baseline_bytes),
        'all_footprints_pads_tracks_vias_zones_and_other_native_elements_unchanged':True,
        'project_sha256':digest(project_bytes),'silkscreen_updates':updates}
(OUT/'finalization_audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
workspace.cleanup()
