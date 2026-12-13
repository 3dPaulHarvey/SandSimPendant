"""Export one matched JLC prototype package after native CAD checks pass."""
from pathlib import Path
import argparse,csv,hashlib,importlib.util,json,shutil,subprocess,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/pcb/simcircle_jlc_rev1';NAME='simcircle_jlc_rev1'
KPY=Path('C:/Program Files/KiCad/10.0/bin/python.exe');CLI=KPY.with_name('kicad-cli.exe')
def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(args):subprocess.run([str(x) for x in args],check=True)
def helper():
    spec=importlib.util.spec_from_file_location('fab',ROOT/'tools/export_simcircle_lcd_prototype.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.NAME=NAME;return m
def native():
    import pcbnew as p
    board=OUT/(NAME+'.kicad_pcb');b=p.LoadBoard(str(board));old=p.LoadBoard(str(ROOT/'hardware/pcb/simcircle_lcd_mate_routed/simcircle_lcd_mate.kicad_pcb'))
    design=json.loads((OUT/'schematic_work/design.json').read_text(encoding='utf-8-sig'))
    parts={x['ref']:x for x in design['parts']};origin=b.GetDesignSettings().GetAuxOrigin()
    xy=lambda v:[p.ToMM(v.x),p.ToMM(v.y)]
    byref={f.GetReference():f for f in b.GetFootprints()};oldref={f.GetReference():f for f in old.GetFootprints()}
    def edges(board):
        items=[]
        for e in board.GetDrawings():
            if e.GetLayer()!=p.Edge_Cuts:continue
            items.append((int(e.GetShape()),tuple(xy(e.GetStart())),tuple(xy(e.GetEnd())),tuple(xy(e.GetArcMid())) if e.GetShape()==p.SHAPE_T_ARC else (),e.GetWidth()))
        return sorted(items)
    assert edges(b)==edges(old),'Original measured board outline changed'
    assert b.GetCopperLayerCount()==2 and abs(p.ToMM(b.GetDesignSettings().GetBoardThickness())-1.6)<1e-6
    fitted=[]
    for ref,q in parts.items():
        f=byref[ref];q['x']=p.ToMM(f.GetPosition().x-origin.x);q['y']=p.ToMM(f.GetPosition().y-origin.y);q['angle']=f.GetOrientationDegrees();q['side']='Bottom' if f.IsFlipped() else 'Top'
        assert q['footprint']==f.GetFPIDAsString(),ref
        if q['assembly_kind'] in ['SMT component','THT component'] and not q.get('dnp'):
            fitted.append(ref);assert f.IsFlipped(),ref+' is not on assembly side'
    assert len(fitted)==72
    mech=[]
    for ref in ['J1','J3','J5','J6','J7','H1','H2','U1','U2']:
        f,o=byref[ref],oldref[ref];assert f.GetPosition()==o.GetPosition() and f.GetOrientationDegrees()==o.GetOrientationDegrees() and f.IsFlipped()==o.IsFlipped(),ref
        if ref in ['J1','J3','J5','J6','J7','H1','H2']:
            def pads(fp):return sorted((q.GetNumber(),tuple(xy(q.GetPosition())),tuple(xy(q.GetSize())),tuple(xy(q.GetDrillSize()))) for q in fp.Pads())
            assert pads(f)==pads(o),'Mating pad/hole geometry changed: '+ref
        mech.append(dict(ref=ref,position_mm=xy(f.GetPosition()),angle=f.GetOrientationDegrees(),preserved=True))
    j2=byref['J2'];assert j2.GetFPIDAsString()=='SimCircle_JLC:USB_C_GCT_USB4110_JLC_NPTH020'
    mech.append(dict(ref='J2',position_mm=xy(j2.GetPosition()),angle=j2.GetOrientationDegrees(),preserved=False,reason='All-SMT USB4110 replaces USB4085 to meet JLC component-PTH rules',nominal_metal_overhang_mm=.325))
    def key(t):
        if t.Type()==p.PCB_VIA_T:return('v',t.GetNetname(),*xy(t.GetPosition()),p.ToMM(t.GetWidth(p.F_Cu)),p.ToMM(t.GetDrillValue()))
        a,z=sorted([tuple(xy(t.GetStart())),tuple(xy(t.GetEnd()))]);return('t',t.GetNetname(),a,z,t.GetLayer(),t.GetWidth())
    newkeys={key(t) for t in b.GetTracks()};tracks=[t for t in old.GetTracks() if t.Type()!=p.PCB_VIA_T];same=[t for t in tracks if key(t) in newkeys]
    nets={}
    for n in sorted({t.GetNetname() for t in tracks}):
        alln=[t for t in tracks if t.GetNetname()==n];kept=[t for t in same if t.GetNetname()==n]
        nets[n]=dict(original_segments=len(alln),preserved_segments=len(kept),original_mm=round(sum(p.ToMM(t.GetLength()) for t in alln),4),preserved_mm=round(sum(p.ToMM(t.GetLength()) for t in kept),4))
    metrics=dict(original_segments=len(tracks),preserved_segments=len(same),original_length_mm=sum(p.ToMM(t.GetLength()) for t in tracks),preserved_length_mm=sum(p.ToMM(t.GetLength()) for t in same),by_net=nets,interfaces=mech,measured_outline_unchanged=True,interface_pad_geometry_unchanged=True,copper_layers=2,thickness_mm=1.6,assembly_count=len(fitted),assembly_side='Bottom',front_fitted=[])
    write(OUT/'checks/routing_reuse.json',metrics)
    design.update(revision='JLC-01',status='ROUTED ENGINEERING PROTOTYPE',front_fitted_references=[],placement_summary='72 SMT components on the rear, including the all-SMT USB connector; no factory-fitted LCD-facing components.',factory_fitted_references=sorted(fitted))
    write(OUT/'design.json',design)
    helper().native_inspect(board,OUT/'checks/native_drills.json')
    print(json.dumps(dict(assembly_count=len(fitted),preserved_segments=len(same),original_segments=len(tracks))))
def export():
    board=OUT/(NAME+'.kicad_pcb');checks=OUT/'checks';checks.mkdir(exist_ok=True)
    run([CLI,'pcb','drc','--refill-zones','--schematic-parity','--all-track-errors','--severity-all','--format','json','--output',checks/'final_drc.json',board])
    d=json.loads((checks/'final_drc.json').read_text());counts={k:len(d[k]) for k in ['violations','unconnected_items','schematic_parity']}
    if any(counts.values()):raise RuntimeError('Export blocked by native PCB checks: '+str(counts))
    run([CLI,'sch','erc','--severity-all','--format','json','--output',checks/'final_erc.json',OUT/(NAME+'.kicad_sch')])
    erc=json.loads((checks/'final_erc.json').read_text());ec=sum(len(s.get('violations',[])) for s in erc.get('sheets',[]))
    if ec:raise RuntimeError('Export blocked by schematic ERC')
    run([CLI,'sch','export','pdf','--output',OUT/(NAME+'_schematic.pdf'),OUT/(NAME+'.kicad_sch')])
    run([KPY,__file__,'--native'])
    fab=OUT/'fabrication';gerbers=fab/'gerbers';drills=fab/'drill';assembly=OUT/'assembly'
    for folder in [fab,gerbers,drills,assembly]:folder.mkdir(exist_ok=True)
    m=helper();run([CLI,'pcb','export','gerbers','--layers',','.join(x.replace('_','.') for x in m.LAYERS),'--no-protel-ext','--use-drill-file-origin','--precision','6','--subtract-soldermask','--check-zones','--output',gerbers,board])
    run([CLI,'pcb','export','drill','--format','excellon','--excellon-units','mm','--excellon-zeros-format','decimal','--excellon-oval-format','alternate','--excellon-separate-th','--drill-origin','plot','--generate-map','--map-format','svg','--generate-report','--report-path',drills/'drill_report.txt','--output',drills,board])
    native=json.loads((checks/'native_drills.json').read_text());assert native['thermal_counts']=={'U1':9,'U3':4} or native['thermal_counts']=={'U3':4,'U1':9}
    gv=m.validate_gerbers(gerbers);dv=m.validate_drills(drills,native);ov=m.validate_shared_origin(gerbers,native)
    write(checks/'drill_validation.json',dv);write(checks/'gerber_origin_validation.json',ov)
    run([CLI,'pcb','export','pos','--format','csv','--units','mm','--side','both','--use-drill-file-origin','--output',assembly/'native_positions.csv',board])
    design=json.loads((OUT/'design.json').read_text());fitted=set(design['factory_fitted_references'])
    rows=list(csv.DictReader((assembly/'native_positions.csv').open(newline='',encoding='utf-8-sig')));rows=[r for r in rows if r['Ref'] in fitted]
    assert {r['Ref'] for r in rows}==fitted
    with (assembly/'jlc_cpl.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['Designator','Mid X','Mid Y','Rotation','Layer'])
        for r in rows:w.writerow([r['Ref'],r['PosX'],r['PosY'],r['Rot'],'Bottom' if r['Side']=='bottom' else 'Top'])
    for name in ['jlc_bom.csv','assembly_bom_by_reference.csv','selected_parts_by_reference.json']:
        shutil.copy2(OUT/'schematic_work'/name,assembly/name)
    with (fab/'thermal_hole_schedule.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['Reference','Pad','Drill mm','X mm','Y mm','Process'])
        for h in native['thermal_holes']:w.writerow([h['ref'],h['pad'],h['diameter_mm'],*h['start_mm'],'Ordinary plated; preserve supplied mask and paste; no resin fill/cap requested'])
    manifest=dict(status='ROUTED ENGINEERING PROTOTYPE; vendor DFM and physical qualification pending',board_sha256=sha(board),schematic_sha256=sha(OUT/(NAME+'.kicad_sch')),native_checks=counts,erc_findings=ec,gerbers=gv,drills=dv,gerber_drill_origin=ov,assembly_references=len(fitted),ordered_or_uploaded=False)
    write(fab/'export_manifest.json',manifest)
    # Only fabrication data goes into the upload ZIP; assembly files remain separate.
    with zipfile.ZipFile(fab/(NAME+'_gerbers.zip'),'w',zipfile.ZIP_DEFLATED) as z:
        for folder in [gerbers,drills]:
            for f in sorted(folder.iterdir()):
                if f.suffix in ['.gbr','.gbrjob','.drl']:z.write(f,f.name)
    print(json.dumps(manifest,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--native',action='store_true');a=ap.parse_args()
    native() if a.native else export()
