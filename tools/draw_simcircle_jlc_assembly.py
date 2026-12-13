"""Create a labeled native rear assembly drawing from an isolated board copy."""
from pathlib import Path
import hashlib,importlib.util,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/pcb/simcircle_jlc_rev1';WORK=ROOT/'tmp/jlc_rev1_assembly'
CLI=Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
def main():
    import pcbnew as p
    WORK.mkdir(exist_ok=True);(OUT/'assembly').mkdir(exist_ok=True)
    source=OUT/'simcircle_jlc_rev1.kicad_pcb';before=hashlib.sha256(source.read_bytes()).hexdigest()
    spec=importlib.util.spec_from_file_location('labels',ROOT/'tools/export_simcircle_rev_b_assembly.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    # Both fabrication layers are combined only in the disposable drawing copy.
    text=source.read_text().replace('"B.Fab"','"F.Fab"');text,removed,retained=m.remove_native_fab_text(text)
    clean=WORK/'clean.kicad_pcb';clean.write_text(text);b=p.LoadBoard(str(clean))
    refs={f.GetReference():f for f in b.GetFootprints()};audit=m.annotate_copy(b,refs,p,label_bounds=(72,78,128,132),search_steps=36,allow_body_labels=True)
    for f in b.GetFootprints():f.Reference().SetMirrored(True)
    pt=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y))
    xy=lambda v:(p.ToMM(v.x),p.ToMM(v.y))
    for item in list(b.GetDrawings()):
        if item.GetLayer()!=p.F_Fab:continue
        if item.Type()==p.PCB_TEXT_T:b.Remove(item)
        elif item.Type()==p.PCB_SHAPE_T and item.GetShape()==p.SHAPE_T_SEGMENT and xy(item.GetStart())==(100.,100.) and xy(item.GetEnd()) in [(96.5,100.),(100.,96.8)]:b.Remove(item)
    notes=[('SIMCIRCLE JLC-01 / REAR ASSEMBLY',75.5,1.),('72 SMT parts. Remote connection holes remain empty.',135.,.8),('Verify part pin 1 and polarity against BOM / CPL.',137.,.8),('Prototype: factory review and hardware testing pending.',139.,.8)]
    for s,y,size in notes:
        t=p.PCB_TEXT(b);t.SetText(s);t.SetLayer(p.F_Fab);t.SetPosition(pt(100,y));t.SetMirrored(True);t.SetTextSize(pt(size,size));t.SetTextThickness(p.FromMM(.12));t.SetHorizJustify(p.GR_TEXT_H_ALIGN_CENTER);b.Add(t)
    plot=WORK/'assembly_plot.kicad_pcb';p.SaveBoard(str(plot),b)
    pdf=OUT/'assembly/rear_assembly.pdf'
    subprocess.run([str(CLI),'pcb','export','pdf','--layers','F.Fab,Edge.Cuts','--mirror','--exclude-value','--black-and-white','--drill-shape-opt','0','--mode-single','--scale','0','--output',str(pdf),str(plot)],check=True)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
    audit.update(source_board_sha256=before,source_unchanged=True,view='Rear/component-side view, mirrored from native top coordinates',drawing_only=True)
    (OUT/'assembly/drawing_manifest.json').write_text(json.dumps(audit,indent=2)+'\n')
    print('Created rear assembly PDF with native component references.')
if __name__=='__main__':main()
