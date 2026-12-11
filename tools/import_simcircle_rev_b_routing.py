"""Reproduce the reviewed Rev B copper from the archived native input and SES.

Run with KiCad 10 Python. Requires an explicit output path; source artifacts and
the production board are not overwritten by default. Metadata and silkscreen
finalization are separate, copper-preserving release steps.
"""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json,shutil,subprocess,sys
import pcbnew as p

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'hardware/pcb/simcircle_rev_b'
ARCHIVE=SOURCE/'routing'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def copper_key(t):
    if t.Type()==p.PCB_VIA_T:
        return ('via',t.GetNetname(),t.GetPosition().x,t.GetPosition().y,
                t.GetWidth(p.F_Cu),t.GetDrillValue())
    ends=sorted([(t.GetStart().x,t.GetStart().y),(t.GetEnd().x,t.GetEnd().y)])
    return ('track',t.GetNetname(),t.GetLayer(),t.GetWidth(),*ends[0],*ends[1])

def footprint_geometry(b):
    result=[]
    for f in b.GetFootprints():
        pads=[]
        for q in f.Pads():
            pads.append((q.GetNumber(),q.GetNetname(),q.GetPosition().x,q.GetPosition().y,
                         q.GetSize().x,q.GetSize().y,q.GetDrillSize().x,q.GetDrillSize().y,
                         q.GetAttribute(),q.GetShape(),q.GetOrientationDegrees()))
        result.append((f.GetReference(),f.GetValue(),f.GetFPIDAsString(),f.GetPath().AsString(),
                       f.GetPosition().x,f.GetPosition().y,f.GetOrientationDegrees(),sorted(pads)))
    return sorted(result)

def load_manifest():
    d=json.loads((ARCHIVE/'routing_manifest.json').read_text())
    for name,digest in d['file_sha256'].items():
        assert sha(ARCHIVE/name)==digest,'Archived file hash mismatch: '+name
    return d

def audit(output,manifest,cli):
    b=p.LoadBoard(str(output));b.BuildConnectivity()
    seed=p.LoadBoard(str(ARCHIVE/'freerouting_input.kicad_pcb'));seed.BuildConnectivity()
    assert footprint_geometry(b)==footprint_geometry(seed),'Footprint/pad/path data changed during import'
    actual=Counter(copper_key(t) for t in b.GetTracks())
    digest=hashlib.sha256(json.dumps(sorted(actual.elements()),separators=(',',':')).encode()).hexdigest()
    assert digest==manifest['canonical_copper_sha256'],'Imported copper differs from reviewed copper'
    protected=Counter(tuple(x) for x in json.loads((ARCHIVE/'protected_geometry.json').read_text()))
    assert not(protected-actual),'Critical source copper changed'
    report=output.with_name(output.stem+'_routing_drc.json')
    subprocess.run([str(cli),'pcb','drc','--format','json','--output',str(report),str(output)],check=True)
    drc=json.loads(report.read_text())
    assert not drc['violations'] and not drc['unconnected_items'], 'Native routing DRC is not clean'
    result={'board':str(output),'sha256':sha(output),'canonical_copper_sha256':digest,
            'track_and_via_objects':sum(actual.values()),'protected_source_objects':sum(protected.values()),
            'all_component_positions_pad_geometries_nets_and_schematic_paths_preserved':True,
            'native_DRC_violations':0,'native_unconnected':0}
    output.with_name(output.stem+'_routing_import_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    load_manifest() # The import must not mutate any archived source.
    print(json.dumps(result,indent=2))

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--output',required=True,type=Path)
    arg.add_argument('--kicad-cli',type=Path,default=Path(sys.executable).with_name('kicad-cli.exe'))
    arg.add_argument('--audit-only',action='store_true',help=argparse.SUPPRESS)
    a=arg.parse_args();output=a.output.resolve();manifest=load_manifest()
    assert output.suffix=='.kicad_pcb'
    if a.audit_only:
        audit(output,manifest,a.kicad_cli);return
    assert output!=ARCHIVE/'freerouting_input.kicad_pcb','Output may not overwrite the archived input'
    output.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ARCHIVE/'freerouting_input.kicad_pro',output.with_suffix('.kicad_pro'))
    if output.parent.resolve()!=SOURCE.resolve():
        shutil.copytree(SOURCE/'SimCircle_RevB.pretty',output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
        shutil.copy2(SOURCE/'fp-lib-table',output.parent/'fp-lib-table')
    b=p.LoadBoard(str(ARCHIVE/'freerouting_input.kicad_pcb'));b.BuildConnectivity()
    assert p.ImportSpecctraSES(b,str(ARCHIVE/'freerouting_output.ses')),'SES import failed'
    desired=Counter(tuple(x) for x in manifest['cleanup_removed_geometry'])
    selected=[]
    for t in b.GetTracks():
        key=copper_key(t)
        if desired[key]>0:selected.append(t);desired[key]-=1
    assert not +desired,'Expected redundant via cleanup geometry was not found'
    assert len(selected)==2
    for t in selected:
        assert t.Type()==p.PCB_VIA_T and t.GetNetname()=='STRAP3'
        b.Remove(t)
    b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(output),b)
    # Audit in a fresh native process: KiCad's SWIG wrappers can become stale
    # after removing copper objects. This also independently reloads the file.
    subprocess.run([sys.executable,str(Path(__file__).resolve()),'--audit-only',
                    '--output',str(output),'--kicad-cli',str(a.kicad_cli)],check=True)

if __name__=='__main__':main()
