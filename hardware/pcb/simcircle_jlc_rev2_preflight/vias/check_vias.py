"""Screen routing vias on isolated copies, with zero track edits. Never saves a PCB."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json, os, re, shutil, subprocess, hashlib
here = Path(__file__).resolve().parent
root = here.parents[1] / "simcircle_jlc_rev1"
name = root.name
cli = shutil.which("kicad-cli") or r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
pcb = root / (name + ".kicad_pcb")
pro = root / (name + ".kicad_pro")
source = pcb.read_bytes()
digest = hashlib.sha256(source).hexdigest()
assert digest == "11023303943d5fde38ba463a6ef055ecb54f5f6834578beebf9ce03849100948"
orig = source.decode().replace("\r\n","\n")
project = json.loads(pro.read_bytes())
pattern = re.compile(r"(?ms)^\t\(via\n.*?^\t\)$")
vias = pattern.findall(orig)
assert len(vias)==172 and sum("(drill 0.2)" in x for x in vias)==88
assert orig.count("\n\t(segment\n")==1825
def xy(via):
    return tuple(map(float, re.search(r"\(at ([^)]*)\)", via)[1].split()))
close={(97.9922,103.7159),(97.4,103.775),(95.85,95.075),(96.175,95.575)}
def screen(tmp, key, pad, narrow, limit):
    counts=Counter()
    def modify(m):
        v=m[0]
        if "(drill 0.2)" not in v or not pad: return v
        assert "(size 0.45)" in v
        size = narrow if narrow and xy(v) in close else pad
        counts[str(size)] += 1
        return v.replace("(size 0.45)",f"(size {size})").replace("(drill 0.2)","(drill 0.3)")
    board=pattern.sub(modify,orig)
    assert pattern.sub("",board)==pattern.sub("",orig)
    if pad:
        assert sum(counts.values())==88
        if narrow: assert counts[str(narrow)]==4
    (tmp/pcb.name).write_text(board,encoding="utf-8")
    doc=json.loads(pro.read_bytes())
    rules=doc['board']['design_settings']['rules']
    assert rules['min_via_annular_width']==0.125 and rules['min_clearance']==.1 and rules['min_hole_clearance']==.2
    rules['min_via_annular_width']=limit
    (tmp/pro.name).write_text(json.dumps(doc),encoding="utf-8")
    report=here / (key + ".json")
    res=subprocess.run([cli,"pcb","drc","--all-track-errors","--schematic-parity","--severity-all","--refill-zones","--format","json","-o",str(report),str(tmp/pcb.name)],cwd=tmp,capture_output=True,text=True,timeout=150)
    assert res.returncode==0, (res.stdout,res.stderr)
    r=json.loads(report.read_bytes())
    assert not r['ignored_checks']
    out=dict(case=key,rerouted_segments=0,refill_zones=True,drill_mm=.3 if pad else .2,changed_via_count_by_new_pad_mm=dict(counts),min_via_ring_rule_mm=limit,violations=len(r["violations"]),types=dict(Counter(x['type'] for x in r['violations'])),unconnected=len(r['unconnected_items']),parity=len(r['schematic_parity']),version=r['kicad_version'])
    print(out,flush=True)
    return out
with TemporaryDirectory(prefix="SimCirclePreflight_") as td:
    tmp=Path(td)
    for n in ("fp-lib-table","sym-lib-table","SimCircleRevB.kicad_sym",name+".kicad_sch"):
        shutil.copy2(root/n,tmp/n)
    for n in ("SimCircle_RevB.pretty","SimCircle_JLC.pretty"):shutil.copytree(root/n,tmp/n)
    trials=[("control",None,None,.125),("uniform_045_original_rules",.45,None,.125),("uniform_045",.45,None,.075),("uniform_046",.46,None,.080),("uniform_047",.47,None,.085),("ring_preserved",.55,None,.125),("uniform_050",.5,None,.1),("uniform_049",.49,None,.095),("mixed_050_048",.5,.48,.09),("mixed_050_049",.5,.49,.095)]
    results=[screen(tmp,*args) for args in trials]
assert pcb.read_bytes()==source and json.loads(pro.read_bytes())==project
(here/"summary.json").write_text(json.dumps(dict(source_sha256=digest,scope="JLC-01 only. Temporary via size and ring-rule studies. Original connector, charger, IMU and thermal holes. Not a new PCB release.",cases=results),indent=2)+"\n",encoding="utf-8")
