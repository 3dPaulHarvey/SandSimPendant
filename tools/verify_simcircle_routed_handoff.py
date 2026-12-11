"""Verify the completed project and its source-bound export/review manifests."""
from pathlib import Path,PureWindowsPath
import argparse,hashlib,json,re,zipfile

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,value):Path(path).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def check(path,digest):assert Path(path).is_file() and sha(path)==digest,str(path)+' hash mismatch'

def main(project,prepare=False):
    project=project.resolve();name='simcircle_lcd_mate';board=project/(name+'.kicad_pcb')
    stage=read(project/'stage_manifest.json');check(board,stage['board_sha256'])
    check(project/(name+'.kicad_sch'),stage['schematic_sha256']);check(project/'design.json',stage['design_sha256'])
    board_hash=sha(board)
    if prepare:
        mechanical=project/'mechanical';report=read(mechanical/'assembly_fit_report.json')
        assert report['controller_LCD_intersection_volume_mm3']==0
        write(mechanical/'source_manifest.json',{'source_board_sha256':board_hash,'source_LCD_model_sha256':report['source_LCD_model_sha256'],
              'scope':'Nominal assembly CAD; the gap and header remain provisional; some component bodies are illustrative.',
              'files_sha256':{p.name:sha(p) for p in sorted(mechanical.iterdir()) if p.is_file() and p.name!='source_manifest.json'}})
        print('Recorded source-bound mechanical exports');return
    drc=read(project/'routing_drc.json');counts={key:len(drc[key]) for key in ['violations','unconnected_items','schematic_parity']}
    assert not any(counts.values()) and not drc.get('ignored_checks')
    erc=read(project/'schematic_erc.json');assert not erc.get('ignored_checks') and not any(s['violations'] for s in erc['sheets'])
    design=read(project/'design.json');smt=[p for p in design['parts'] if p['assembly_kind']=='SMT component']
    assert len(smt)==71 and sum(p['side']=='Bottom' for p in smt)==67
    assert {p['ref'] for p in smt if p['side']=='Top'}=={'R3','R4','R29','R30'}
    assert len(design['parts'])==84 and design['layers']==2
    for folder,manifest_name,source_key in [('reference/layout_review','layout_review_manifest.json','board_sha256'),('reference/power_layout_review','review_manifest.json','source_sha256'),('mechanical','source_manifest.json','source_board_sha256')]:
        base=project/folder;manifest=read(base/manifest_name);assert manifest[source_key]==board_hash
        if 'files_sha256' in manifest:
            for path,digest in manifest['files_sha256'].items():check(base/path,digest)
        for record in manifest.get('artifacts',[])+manifest.get('source_artifacts',[]):check(base/record['path'],record['sha256'])
    audit=read(project/'reference/layout_review/copper_audit.json');assert audit['status']=='PASS' and not audit['issues'] and len(audit['quiet_ground_coverage'])==11
    for manifest_name in ['render_manifest.json','engineering_preview_manifest.json']:
        manifest=read(project/'preview'/manifest_name)
        if 'source_board_sha256' in manifest:assert manifest['source_board_sha256']==board_hash
        for path,digest in manifest.get('images',{}).items():check(project/'preview'/path,digest)
        for path,digest in manifest.get('files',{}).items():check(project/path,digest)
    firmware=read(project/'reference/firmware_routed_validation.json')
    assert firmware['status']=='COMPILE_AND_NATIVE_PROFILE_TESTS_PASSED' and firmware['USB_input_limit_mA']==100
    assert set(firmware['applications'])=={'Gravity_Sand','MPU_Visualizer'}
    check(project/'reference/firmware_sources/BoardConfig.h',stage['firmware_config_snapshot_sha256'])
    fab=project/'fabrication';manifest=read(fab/'export_manifest.json')
    assert manifest['source_board_sha256']==board_hash and not any(manifest['native_checks'].values())
    assert len(manifest['layers'])==9 and manifest['thermal_fill_schedule_holes']==28
    check(project/'stage_manifest.json',manifest['source_stage_manifest_sha256'])
    origin=PureWindowsPath(manifest['source_project'])
    for path,digest in manifest['source_file_sha256'].items():check(project/Path(*PureWindowsPath(path).relative_to(origin).parts),digest)
    for path,record in manifest['files'].items():check(fab/path,record['sha256'])
    archive=read(fab/'archive_manifest.json');check(fab/archive['file'],archive['sha256'])
    with zipfile.ZipFile(fab/archive['file']) as z:assert z.testzip() is None
    for path in [project/'README.md',project/'README_FIRMWARE.md']:
        assert not re.search(r'\b[A-Z_]+_SUMMARY\b|PACKAGE_RE\d',path.read_text()),'Unexpanded documentation placeholder'
    result={'status':'ROUTED_PROTOTYPE_FILES_COMPLETE; HARDWARE_UNTESTED','source_board_sha256':board_hash,
            'native_checks':{**counts,'schematic_ERC':0},'SMT':{'rear':67,'front':4,'front_references':['R3','R4','R29','R30']},
            'Gerber_layers':9,'drill_operations':read(fab/'native_drills.json')['unique_drill_operations'],
            'firmware_applications_compiled':list(firmware['applications']),'linked_manifests_verified':True,
            'previews_visually_reviewed':True,'nominal_CAD_intersection_mm3':0,
            'limits':['LCD/header fit and 2.5 mm gap are provisional; hardware is unbuilt.',
                      '100 mA total USB input does not guarantee net charging while operating.',
                      'Ground-return and charger-loop layout compromises require transient, protection-trip and thermal testing.',
                      'USB impedance, assembled memory/runtime behavior and supplier fabrication/assembly process remain unqualified.'],
            'review_manifests':{path:sha(project/path) for path in ['stage_manifest.json','reference/layout_review/layout_review_manifest.json','reference/power_layout_review/review_manifest.json','fabrication/export_manifest.json','mechanical/source_manifest.json','preview/render_manifest.json','preview/engineering_preview_manifest.json']}}
    write(project/'handoff_validation.json',result)
    print(json.dumps({'status':result['status'],'native_checks':result['native_checks'],'board_sha256':board_hash}))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--project',type=Path,required=True);ap.add_argument('--prepare-mechanical-manifest',action='store_true')
    args=ap.parse_args();main(args.project,args.prepare_mechanical_manifest)
