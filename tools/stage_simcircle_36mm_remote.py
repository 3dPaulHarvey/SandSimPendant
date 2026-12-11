"""Stage the remote-button/no-LED circular candidate as a separate project.

Run with system Python. KiCad's bundled Python audits native pads and performs
metadata-only serialization on a new copy. No production files are modified.
"""
from __future__ import annotations

import argparse
import collections
import copy
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / 'hardware/pcb/simcircle_rev_b'
DEFAULT_OUT = ROOT / 'hardware/pcb/simcircle_36mm_remote'
PROJECT = 'simcircle_36mm_remote'
STATUS = 'PLACEMENT SAMPLE - UNROUTED'
KICAD_PYTHON = Path('C:/Program Files/KiCad/10.0/bin/python.exe')
CLI = Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
DEFAULT_MODELS = ROOT / 'tmp/revc36_models'
REMOVED = {'H1','H2','H3','H4','S1','S2','D2','R18'}
TP_FOOTPRINT = 'TestPoint:TestPoint_Pad_D1.0mm'
CHARGER_NC = 'unconnected-(U3-CHG_N-Pad9)'
DEFAULT_USB_CONTRACT=ROOT/'tmp/revc36_remote_usb/usb_part_contract.json'


def revised_design(usb_contract_path=DEFAULT_USB_CONTRACT):
    design=json.loads((REFERENCE/'design.json').read_text(encoding='utf-8'))
    design['parts']=[p for p in design['parts'] if p['ref'] not in REMOVED]
    byref={p['ref']:p for p in design['parts']}
    usb=json.loads(Path(usb_contract_path).read_text(encoding='utf-8'))
    assert usb['ref']=='J2' and usb['mpn']=='USB4085-GF-A'
    assert usb['footprint']=='Connector_USB:USB_C_Receptacle_GCT_USB4085'
    assert usb['pins']==byref['J2']['pins'], 'USB logical pin assignments must remain exact'
    for key in ['value','mpn','footprint','pins']:byref['J2'][key]=copy.deepcopy(usb[key])
    byref['J2']['assembly_kind']='THT component'
    byref['U3']['pins']['9']=None
    for ref,net,x in [('TP1','EN',17.2),('TP2','BOOT',19.7),('TP3','GND',22.2)]:
        design['parts'].append({'ref':ref,'value':net+' SERVICE','mpn':'','footprint':TP_FOOTPRINT,
             'x':x,'y':7.0,'angle':0,'pins':{'1':net},'block':'INTERFACE','dnp':False,
             'assembly_kind':'PCB service pad'})
    design['nets']=sorted({n for p in design['parts'] for n in p['pins'].values() if n is not None})
    assert len(design['parts'])==80 and len(design['nets'])==56
    assert byref['D1']['mpn']=='BAT54GW,115'
    assert all(p['ref'] not in {'S1','S2','D2','R18'} and not p['footprint'].startswith('LED_') for p in design['parts'])
    for ref,signal in [('J5','GATE'),('J6','GAME1'),('J7','GAME2')]:
        assert byref[ref]['pins']=={'1':signal,'2':'GND'}
    return design


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def native_stage(candidate, destination):
    import pcbnew as p
    assert not candidate.is_relative_to(REFERENCE.resolve()), 'Native worker requires a separate candidate'
    assert not destination.is_relative_to(REFERENCE.resolve()), 'Native worker cannot write inside Rev B'
    assert candidate != destination/(PROJECT+'.kicad_pcb'), 'Input/output must differ'
    normalizer = load_module('circular_geometry', ROOT / 'tools/normalize_simcircle_rev_b.py')
    before = candidate.read_bytes()
    # Native loading can create project locks/settings. Only disposable copies
    # with matching project filenames are ever opened by pcbnew.
    inputs=destination/'native_inputs'
    baseline=inputs/'baseline';baseline.mkdir(parents=True)
    private=inputs/'candidate';private.mkdir()
    for suffix in ['.kicad_pcb','.kicad_pro']:
        shutil.copy2(REFERENCE/('simcircle_rev_b'+suffix),baseline/('simcircle_rev_b'+suffix))
    private_board=private/candidate.name
    private_board.write_bytes(before)
    private_project=candidate.with_suffix('.kicad_pro')
    shutil.copy2(private_project if private_project.exists() else REFERENCE/'simcircle_rev_b.kicad_pro',private_board.with_suffix('.kicad_pro'))
    source = p.LoadBoard(str(baseline/'simcircle_rev_b.kicad_pcb'))
    board = p.LoadBoard(str(private_board))
    native_baseline=inputs/'native_baseline.kicad_pcb'
    p.SaveBoard(str(native_baseline),board)
    geometry_before=normalizer.geometry_fingerprint(native_baseline.read_bytes())
    manifest = revised_design(destination/'reference/usb_part_contract.json')
    expected = {x['ref']: x for x in manifest['parts']}
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    original = {f.GetReference(): f for f in source.GetFootprints()}
    assert len(fps) == len(list(board.GetFootprints())), 'Duplicate PCB references'
    assert set(fps) == set(expected) and len(fps) == 80, 'Candidate must match the exact 80-reference intentional revision contract'
    assert board.GetCopperLayerCount() == 2, 'Exactly two copper layers are required'
    assert abs(p.ToMM(board.GetDesignSettings().GetBoardThickness()) - 1.6) < .001
    edges = [x for x in board.GetDrawings() if x.GetLayer() == p.Edge_Cuts]
    assert len(edges) == 1 and edges[0].GetShape() == p.SHAPE_T_CIRCLE, 'Expected one native circular Edge.Cuts'
    center = edges[0].GetCenter()
    cx, cy = p.ToMM(center.x), p.ToMM(center.y)
    radius = p.ToMM(edges[0].GetRadius())
    assert abs(radius - 18.0) < 0.000001, 'Outline centerline diameter must be exactly 36 mm'
    origin = [cx - radius, cy - radius]
    generator=load_module('remote_schematic',ROOT/'tools/build_simcircle_36mm_remote_schematic.py')
    checks, parts, nc_names = [], [], set()

    def pad_contract(fp):
        return collections.Counter((pad.GetNumber(), pad.GetNetname(), int(pad.GetAttribute()))
                                   for pad in fp.Pads())

    for ref, part in expected.items():
        fp = fps[ref]
        assert fp.GetValue() == part['value'], ref + ' value mismatch'
        assert fp.GetFPID().GetUniStringLibId() == part['footprint'], ref + ' footprint mismatch'
        assert fp.GetFieldText('MPN') == part['mpn'], ref + ' MPN mismatch'
        if ref.startswith('TP'):
            pads=list(fp.Pads())
            assert len(pads)==1 and pads[0].GetNumber()=='1'
            pad=pads[0]
            assert pad.GetNetname()==part['pins']['1'] and pad.GetAttribute()==p.PAD_ATTRIB_SMD
            assert p.ToMM(pad.GetDrillSize().x)==0 and p.ToMM(pad.GetDrillSize().y)==0
            assert abs(p.ToMM(pad.GetSize().x)-1)<.000001 and abs(p.ToMM(pad.GetSize().y)-1)<.000001
            assert pad.GetShape()==p.PAD_SHAPE_CIRCLE
            assert pad.GetLayerSet().Contains(p.F_Cu) and pad.GetLayerSet().Contains(p.F_Mask)
            assert not pad.GetLayerSet().Contains(p.F_Paste) and not fp.IsFlipped()
            assert fp.GetAttributes() & p.FP_EXCLUDE_FROM_BOM and fp.GetAttributes() & p.FP_EXCLUDE_FROM_POS_FILES
        elif ref=='J2':
            library=p.FootprintLoad('C:/Program Files/KiCad/10.0/share/kicad/footprints/Connector_USB.pretty','USB_C_Receptacle_GCT_USB4085')
            assert library is not None
            original_nc={pad.GetNumber():pad.GetNetname() for pad in original[ref].Pads() if pad.GetNumber() and part['pins'][pad.GetNumber()] is None}
            expected_pads=collections.Counter((pad.GetNumber(),part['pins'][pad.GetNumber()] or original_nc[pad.GetNumber()],int(pad.GetAttribute())) for pad in library.Pads())
            assert pad_contract(fp)==expected_pads,'USB4085 native physical-pad contract mismatch'
            assert fp.GetAttributes()==library.GetAttributes(),'USB4085 must remain a through-hole installed component'
        else:
            base=original[ref]
            assert base.GetValue()==part['value'] and base.GetFPID().GetUniStringLibId()==part['footprint']
            assert base.GetFieldText('MPN')==part['mpn']
            baseline=pad_contract(base)
            if ref=='U3':
                key=next(k for k in baseline if k[0]=='9')
                count=baseline.pop(key);baseline[(key[0],CHARGER_NC,key[2])]=count
            assert pad_contract(fp)==baseline, ref+' physical pad/net/attribute mismatch'
            assert fp.GetAttributes()==base.GetAttributes(), ref+' component/BOM/position attribute mismatch'
        assert fp.IsDNP() == bool(part['dnp']), ref + ' DNP mismatch'
        for pad in fp.Pads():
            if pad.GetNetname().startswith('unconnected-'):
                nc_names.add(pad.GetNetname())
        a = copy.deepcopy(part)
        a.update(x=round(p.ToMM(fp.GetPosition().x) - origin[0], 6),
                 y=round(p.ToMM(fp.GetPosition().y) - origin[1], 6),
                 angle=round(fp.GetOrientationDegrees() % 360, 6),
                 side='Bottom' if fp.IsFlipped() else 'Top')
        parts.append(a)
        fp.SetPath(p.KIID_PATH('/'+generator.ROOT_UUID+'/'+generator.uid('symbol:'+ref)))
        fp.SetSheetfile(PROJECT + '.kicad_sch')
        fp.SetSheetname('Root')
        checks.append({'reference': ref, 'value_mpn_footprint_pads_and_nets_match': True})
    assert len(nc_names) == 38 and CHARGER_NC in nc_names
    active={pad.GetNetname() for fp in fps.values() for pad in fp.Pads() if pad.GetNumber() and pad.GetNetname() and pad.GetNetname() not in nc_names}
    assert active==set(manifest['nets']), 'Candidate active nets differ: '+str(active ^ set(manifest['nets']))
    for item in list(board.GetTracks()) + list(board.Zones()):
        assert item.GetNetname() not in nc_names, 'NC net has routed copper'

    def envelope(ref, layer):
        items = [x for x in fps[ref].GraphicalItems() if x.GetClass() == 'PCB_SHAPE' and x.GetLayer() == layer]
        boxes = [x.GetBoundingBox() for x in items]
        assert boxes, ref + ' has no fabrication body graphics'
        x0 = min(p.ToMM(x.GetX()) for x in boxes); y0 = min(p.ToMM(x.GetY()) for x in boxes)
        x1 = max(p.ToMM(x.GetX() + x.GetWidth()) for x in boxes); y1 = max(p.ToMM(x.GetY() + x.GetHeight()) for x in boxes)
        maximum = max(math.hypot(x-cx, y-cy) for x,y in [(x0,y0),(x0,y1),(x1,y0),(x1,y1)])
        return {'native_fab_bounds_absolute_mm': [x0,y0,x1,y1],
                'bounding_corner_radial_clearance_mm': radius-maximum,
                'body_bounds_inside_outline': maximum <= radius,
                'scope': 'Conservative native F.Fab/B.Fab body envelope only; mating plug and enclosure not modeled.'}

    usb = envelope('J2', p.B_Fab if fps['J2'].IsFlipped() else p.F_Fab)
    usb['body_overhang_authorized']=True
    usb['scope']='Connector body overhang is intentional. Copper/drill edge containment and physical cable mating require separate checks.'
    copper_margins=[];drill_margins=[]
    def radial_margin(poly):
        points=[poly.COutline(i).CPoint(j) for i in range(poly.OutlineCount()) for j in range(poly.COutline(i).PointCount())]
        assert points
        return radius-max(math.hypot(p.ToMM(v.x)-cx,p.ToMM(v.y)-cy) for v in points)
    for pad in fps['J2'].Pads():
        for layer in [p.F_Cu,p.B_Cu]:
            if not pad.IsOnLayer(layer):continue
            poly=p.SHAPE_POLY_SET();pad.TransformShapeToPolygon(poly,layer,0,p.FromMM(.001),p.ERROR_OUTSIDE,False)
            margin=radial_margin(poly)
            assert margin>=.35-1e-6, 'USB copper violates 0.35mm edge clearance'
            copper_margins.append(margin)
        if max(pad.GetDrillSize().x,pad.GetDrillSize().y)>0:
            poly=p.SHAPE_POLY_SET();pad.TransformHoleToPolygon(poly,0,p.FromMM(.001),p.ERROR_OUTSIDE)
            margin=radial_margin(poly)
            assert margin>=.25-1e-6, 'USB drill violates0.25mm edge clearance'
            drill_margins.append(margin)
    usb['minimum_native_copper_edge_clearance_mm']=round(min(copper_margins),6)
    usb['minimum_native_drill_edge_clearance_mm']=round(min(drill_margins),6)
    usb['native_polygon_error_mm']=.001
    # USB4085 marks its recommended PCB edge at native footprint Y=+6.1.
    # The current circular sample intentionally retains a full circle, leaving
    # a board lip in front of that mounting line. Body fit is not cable fit.
    if not fps['J2'].IsFlipped() and abs(fps['J2'].GetOrientationDegrees()%360)<.000001:
        usb_x=p.ToMM(fps['J2'].GetPosition().x)-origin[0]
        usb_y=p.ToMM(fps['J2'].GetPosition().y)-origin[1]
        mounting_y=usb_y+6.1
        front_y=cy+radius-origin[1]
        bounds=usb['native_fab_bounds_absolute_mm']
        corner_front=min(cy+math.sqrt(radius**2-(x-cx)**2)-origin[1] for x in [bounds[0],bounds[2]])
        usb.update(footprint_origin_local_mm=[usb_x,usb_y],
                   marked_pcb_edge_offset_y_mm=6.1,marked_pcb_edge_local_y_mm=round(mounting_y,6),
                   nominal_body_front_local_y_mm=round(usb_y+8.61,6),
                   nominal_axial_body_overhang_mm=round(usb_y+8.61-front_y,6),
                   circle_front_local_y_mm=round(front_y,6),
                   board_lip_beyond_marked_edge_at_center_mm=round(front_y-mounting_y,6),
                   board_lip_beyond_marked_edge_at_body_corners_mm=round(corner_front-mounting_y,6),
                   mating_clearance_status='UNVERIFIED physically: USB body overhang is intentional; mating plug and enclosure tolerances still require physical fit validation.')
    local_pairs = [
        ('C13','1','U2','5'), ('C14','1','U2','8'), ('C15','1','U2','8'),
        ('C26','1','U5','5'), ('C25','1','U6','5'), ('C25','2','U6','4'),
        ('R19','2','U6','5'), ('C6','1','U1','20'), ('C7','1','U1','46'),
        ('C5','1','U1','55'), ('C4','1','U1','56'), ('C8','1','U1','29'),
        ('R21','1','U1','25'), ('R22','1','U1','26'),
    ]
    local_measurements = []
    for ar, ap, br, bp in local_pairs:
        aa=[x for x in fps[ar].Pads() if x.GetNumber()==ap]
        bb=[x for x in fps[br].Pads() if x.GetNumber()==bp]
        assert len(aa)==len(bb)==1, 'Ambiguous locality measurement pin'
        a, b=aa[0].GetPosition(), bb[0].GetPosition()
        local_measurements.append({'from': ar+'.'+ap, 'to': br+'.'+bp,
            'straight_pad_center_distance_mm': round(math.hypot(p.ToMM(a.x-b.x),p.ToMM(a.y-b.y)),6),
            'same_component_face': fps[ar].IsFlipped()==fps[br].IsFlipped()})
    model_manifest = json.loads((destination/'3d_models/model_manifest.json').read_text(encoding='utf-8'))
    attached = []
    for asset in model_manifest['assets']:
        model_path = destination/'3d_models'/asset['file']
        assert digest(model_path) == asset['sha256'], 'Approximate model hash mismatch'
        for ref in asset['references']:
            fp = fps[ref]
            fp.Models().clear()
            model = p.FP_3DMODEL()
            model.m_Filename = '${KIPRJMOD}/3d_models/' + asset['file']
            fp.Models().append(model) # Default offset/rotation0 and scale1; KiCad handles bottom flip.
            attached.append({'reference': ref, 'model': model.m_Filename})
    title = board.GetTitleBlock()
    title.SetTitle('SimCircle 36 mm remote buttons; no LEDs')
    title.SetRevision('36MM REMOTE SAMPLE')
    title.SetComment(0, STATUS + '; no fabrication release')
    board.SetTitleBlock(title)
    board.GetDesignSettings().SetAuxOrigin(p.VECTOR2I(p.FromMM(origin[0]), p.FromMM(origin[1])))
    p.SaveBoard(str(destination / (PROJECT + '.kicad_pcb')), board)
    saved = destination / (PROJECT + '.kicad_pcb')
    assert geometry_before == normalizer.geometry_fingerprint(saved.read_bytes()), 'Staging changed physical geometry'
    assert candidate.read_bytes() == before, 'Candidate was modified'
    report = {'status': 'PASS', 'scope': 'Candidate matches the explicit authorized remote-button/no-LED/USB4085 revision contract; unchanged parts match Rev B. Not routed connectivity or manufacturing qualification.',
              'candidate': str(candidate), 'candidate_sha256': hashlib.sha256(before).hexdigest(),
              'reference_board_sha256': digest(REFERENCE / 'simcircle_rev_b.kicad_pcb'),
              'usb_part_contract_sha256':digest(destination/'reference/usb_part_contract.json'),
              'staged_board_sha256': digest(saved), 'physical_geometry_unchanged': True,
              'geometry_baseline': 'Native serialization of private input copy before metadata/model changes',
              'physical_geometry_sha256': geometry_before,
              'model_metadata_excluded_from_geometry_hash': True,
              'approximate_package_models': attached,
              'component_count': 80, 'smt_count': 69,'tht_component_count':1, 'wire_terminal_count': 20,'service_pad_count':3,
              'intentional_changes_from_rev_b':{'removed_references':sorted(REMOVED),'added_references':['TP1','TP2','TP3'],'pin_changes':{'U3.9':'CHG_N output now explicit NC'},'removed_active_nets':['CHG_LED','CHG_N'],'USB':'J2 changed from USB4105 SMT to USB4085-GF-A through-hole with unchanged logical pins; body intentionally overhangs','remote_buttons':{'J5':['RED GATE','BLACK GND'],'J6':['RED GAME1','BLACK GND'],'J7':['RED GAME2','BLACK GND']}},
              'active_net_count': len(manifest['nets']), 'nc_singleton_net_count': len(nc_names),
              'circle': {'center_absolute_mm': [cx,cy], 'radius_mm': radius, 'diameter_mm': 2*radius,
                         'origin_absolute_mm': origin, 'origin_description': 'Upper-left corner of circular outline bounding square; X right, Y down'},
              'placement_sides': dict(collections.Counter(a['side'] for a in parts)),
              'track_and_via_count': len(list(board.GetTracks())), 'zone_count': len(list(board.Zones())),
              'usb_fit': usb, 'local_supply_and_usb_measurements': local_measurements,
              'locality_measurement_scope': 'Straight native pad-center distances for placement review, not routed lengths or manufacturer numeric limits. U2 pin5 uses C13 10nF; pin8 uses C14 100nF plus C15 2.2uF.',
              'checks': checks, 'parts': parts}
    write_json(destination / 'candidate_preservation_audit.json', report)


def write_boms(out, design, expected_fitted=70):
    fields = ['ref','value','mpn','footprint','dnp','assembly_kind','side','x','y','angle']
    with (out/'bom.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        writer.writerows({k:p[k] for k in fields} for p in design['parts'])
    groups={}
    for part in design['parts']:
        if part['assembly_kind'] not in {'SMT component','THT component'}:continue
        key=(part['mpn'],part['value'],part['footprint'])
        groups.setdefault(key,[]).append(part['ref'])
    assert sum(map(len,groups.values()))==expected_fitted
    with (out/'assembly_bom.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['references','quantity','mpn','value','footprint']);w.writeheader()
        for (mpn,value,footprint),refs in groups.items():
            w.writerow(dict(references=','.join(refs),quantity=len(refs),mpn=mpn,value=value,footprint=footprint))
    keys=list(dict.fromkeys(k for p in design['external_items'] for k in p))
    with (out/'offboard_parts.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(design['external_items'])
    with (out/'remote_button_wiring.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['button','connector','red_wire_pad1_net','black_wire_pad2_net','switch_type'])
        by_ref={p['ref']:p for p in design['parts']}
        w.writerows([[role,ref,by_ref[ref]['pins']['1'],by_ref[ref]['pins']['2'],'Normally-open SPST dry contact']
                     for role,ref in [('POWER','J5'),('GAME1','J6'),('GAME2','J7')]])


def native_metadata(destination):
    """Apply only schematic fields/pin functions on a private board copy."""
    import pcbnew as p
    normalizer=load_module('remote_geometry',ROOT/'tools/normalize_simcircle_rev_b.py')
    design=json.loads((destination/'design.json').read_text(encoding='utf-8'))
    xml=ET.parse(destination/(PROJECT+'.net')).getroot()
    components={x.attrib['ref']:x for x in xml.findall('./components/comp')}
    pins={}
    for net in xml.findall('./nets/net'):
        for node in net.findall('node'):
            if node.attrib['ref'].startswith('#'):continue
            pins[(node.attrib['ref'],node.attrib['pin'])]=(net.attrib['name'],node.attrib)
    source=destination/(PROJECT+'.kicad_pcb')
    original=source.read_bytes()
    with tempfile.TemporaryDirectory(prefix='simcircle_remote_metadata_') as work:
        private=Path(work);bpath=private/source.name
        bpath.write_bytes(original)
        shutil.copy2(destination/(PROJECT+'.kicad_pro'),bpath.with_suffix('.kicad_pro'))
        board=p.LoadBoard(str(bpath))
        p.SaveBoard(str(bpath),board)
        before=normalizer.geometry_fingerprint(bpath.read_bytes())
        fps={fp.GetReference():fp for fp in board.GetFootprints()}
        assert set(fps)==set(components)=={part['ref'] for part in design['parts']}
        for part in design['parts']:
            ref=part['ref'];fp=fps[ref];comp=components[ref]
            fields={f.attrib['name']:f.text or '' for f in comp.findall('./fields/field')}
            for key in ['MPN','Block','Datasheet','Description']:
                fp.SetField(key,fields.get(key,''));fp.GetField(key).SetVisible(False)
            feature=ref.startswith('TP') or part['footprint'].startswith('SimCircle_RevB:WirePads_')
            flags=p.FP_EXCLUDE_FROM_BOM|p.FP_EXCLUDE_FROM_POS_FILES
            fp.SetAttributes(fp.GetAttributes()|flags if feature else fp.GetAttributes()&~flags)
            for pad in fp.Pads():
                if not pad.GetNumber():continue
                name,metadata=pins[(ref,pad.GetNumber())]
                assert pad.GetNetname()==name,ref+'.'+pad.GetNumber()+' differs from exact schematic net'
                pad.SetPinFunction(metadata.get('pinfunction',''))
                pad.SetPinType(metadata.get('pintype','passive'))
        p.SaveBoard(str(bpath),board)
        data=bpath.read_bytes()
        after=normalizer.geometry_fingerprint(data)
        assert before==after,'Metadata alignment changed physical geometry'
    assert source.read_bytes()==original
    source.write_bytes(data)
    write_json(destination/'metadata_audit.json',{'status':'PASS','physical_geometry_unchanged':True,
        'before_sha256':hashlib.sha256(original).hexdigest(),'after_sha256':hashlib.sha256(data).hexdigest(),
        'geometry_sha256':after,'scope':'Exact schematic fields, BOM flags and pin-function metadata only; native operations used a unique private PCB/project copy.'})


def stage(candidate, output, kicad_python, models, usb_contract_path=DEFAULT_USB_CONTRACT):
    candidate, output = candidate.resolve(), output.resolve()
    assert candidate.is_file() and candidate.suffix == '.kicad_pcb'
    assert not candidate.is_relative_to(REFERENCE.resolve()), 'Use an explicit placement candidate, never the Rev B production board'
    assert not output.is_relative_to(REFERENCE.resolve()), 'Rev B is read-only'
    assert not candidate.is_relative_to(output), 'Candidate must live outside destination'
    assert not output.exists() or not any(output.iterdir()), 'Destination must be new or empty; existing projects are not overwritten'
    protected = {p: digest(p) for p in [candidate, REFERENCE/'simcircle_rev_b.kicad_pcb', REFERENCE/'simcircle_rev_b.kicad_pro']}
    generator=load_module('remote_schematic_generator',ROOT/'tools/build_simcircle_36mm_remote_schematic.py')
    with tempfile.TemporaryDirectory(prefix='simcircle_36mm_stage_') as temporary:
        temp=Path(temporary)
        shutil.copytree(REFERENCE/'SimCircle_RevB.pretty',temp/'SimCircle_RevB.pretty',
                        ignore=shutil.ignore_patterns('~*.lck','*.lck','*.kicad_prl'))
        shutil.copy2(REFERENCE/'fp-lib-table',temp/'fp-lib-table')
        model_manifest=json.loads((models/'model_manifest.json').read_text(encoding='utf-8'))
        (temp/'3d_models').mkdir()
        for name in ['model_manifest.json','README.md']+[a['file'] for a in model_manifest['assets']]:
            shutil.copy2(models/name,temp/'3d_models'/name)
        reference_parts={p['ref']:p for p in json.loads((REFERENCE/'design.json').read_text(encoding='utf-8'))['parts']}
        amended=set()
        for asset in model_manifest['assets']:
            for ref in asset['references']:
                fpid=reference_parts[ref]['footprint']
                if not fpid.startswith('SimCircle_RevB:') or fpid in amended:continue
                amended.add(fpid)
                library_file=temp/'SimCircle_RevB.pretty'/(fpid.split(':',1)[1]+'.kicad_mod')
                footprint=library_file.read_text(encoding='utf-8')
                while match:=re.search(r'\(model\s',footprint):
                    block=generator.block_text(footprint,match.start())
                    footprint=footprint[:match.start()]+footprint[match.start()+len(block):]
                index=footprint.rfind(')')
                model='\n(model "${KIPRJMOD}/3d_models/'+asset['file']+'" (offset(xyz 0 0 0))(scale(xyz 1 1 1))(rotate(xyz 0 0 0)))\n'
                library_file.write_text(footprint[:index]+model+footprint[index:],encoding='utf-8')
        (temp/'reference').mkdir()
        shutil.copy2(usb_contract_path,temp/'reference/usb_part_contract.json')
        for name in ['power_notes.json','esp32_notes.json','imu_notes.json','lcd_interface_evidence.json',
                     'firmware_profile.json','firmware_startup_audit.json','memory_compatibility_audit.json']:
            shutil.copy2(REFERENCE/'reference'/name,temp/'reference'/name)
        shutil.copy2(REFERENCE/'README_FIRMWARE.md',temp/'README_FIRMWARE.md')
        firmware=(temp/'README_FIRMWARE.md').read_text(encoding='utf-8')
        former='hold S2 BOOT, press and release S1 RESET, then release BOOT while continuing to hold POWER.'
        updated='connect TP2 BOOT to TP3 GND, briefly connect TP1 EN to TP3 GND and release TP1, then disconnect TP2 while continuing to hold POWER. TP1/TP2/TP3 are flat service contacts for probes or a fixture; there are no onboard switches or fitted jumper headers.'
        assert former in firmware
        firmware=firmware.replace(former,updated)
        firmware='> 36 mm remote-button variant: same Rev B firmware profile; S1/S2 replaced by flat service pads, and D2/R18 charge-indicator circuit removed. USB4085 replaces USB4105 without changing USB signals. Exactly three remote red-signal/black-system-GND buttons.\n\n'+firmware
        (temp/'README_FIRMWARE.md').write_text(firmware,encoding='utf-8')
        subprocess.run([str(kicad_python),str(Path(__file__).resolve()),'--native',str(candidate),str(temp)],check=True)
        # Remove only this explicitly resolved disposable subtree, after the
        # native worker exits and releases any project lock handles.
        native_inputs=(temp/'native_inputs').resolve()
        assert native_inputs.is_relative_to(temp.resolve()) and native_inputs.name=='native_inputs'
        shutil.rmtree(native_inputs)
        audit=json.loads((temp/'candidate_preservation_audit.json').read_text(encoding='utf-8'))
        design=revised_design(temp/'reference/usb_part_contract.json')
        design.update(revision='36MM REMOTE SAMPLE',status=STATUS,dimensions_mm=[36,36],parts=audit.pop('parts'),
                      outline=audit['circle'],assembly_sides=['Top','Bottom'],
                      confirmed_mechanical_scope='User confirmed components on both faces and a separate external display; 36 mm applies to the complete controller PCB.',
                      mechanical_assumptions='H1-H4 omitted; clip mounting provisional. No screw-hole specification.',
                      placement_convention={'origin_absolute_mm':audit['circle']['origin_absolute_mm'],'x':'right','y':'down','angle':'KiCad native CCW, not a machine-vendor rotation transform'})
        design['intentional_changes_from_rev_b']=audit['intentional_changes_from_rev_b']
        design['finish']='ENIG intended for exposed flat service contacts; no paste, no installed service connectors.'
        design['external_items']=[x for x in design['external_items'] if x['item']!='M2 hardware']
        design['external_items'].append({'item':'Clip mount/enclosure','quantity':'As required','mpn':'Not selected',
                                        'rating':'Provisional mounting assumption; no screw holes. Preserve bottom-part and wire clearances; verify stress/fit.'})
        for item in design['external_items']:
            if item['item']=='Remote momentary buttons':
                item.update(connect_to='Exactly three normally-open SPST buttons: POWER J5.1 RED GATE / J5.2 BLACK GND; GAME1 J6.1 RED GAME1 / J6.2 BLACK GND; GAME2 J7.1 RED GAME2 / J7.2 BLACK GND. BLACK is system GND, never raw CELL_N.',wiring='One red/black two-wire pair per button; dry contacts have no electrical polarity, colors identify the board nets.')
        write_json(temp/'design.json',design);write_json(temp/'candidate_preservation_audit.json',audit)
        write_boms(temp,design)
        project=json.loads((REFERENCE/'simcircle_rev_b.kicad_pro').read_text(encoding='utf-8'))
        project['meta']['filename']=PROJECT+'.kicad_pro'
        write_json(temp/(PROJECT+'.kicad_pro'),project)
        generator.OUT=temp;generator.PROJECT=PROJECT
        _,schematic=generator.generate()
        text=schematic.read_text(encoding='utf-8')
        old='Two copper layers, 1.6 mm FR-4, 65 x 50 mm.\nU1: nine resin-filled, planarized, copper-capped EP vias (VIPPO).\nQualified stencil/reflow and prototype validation required.\nNet labels of the same name are electrically connected on this sheet.'
        new='Two copper layers, 1.6 mm FR-4; diameter 36 mm. USB body overhang is intentional.\nThree remote button pairs; no onboard switches or LEDs. TP1-TP3 are flat service pads.\nComponents on both faces; no screw holes. U1/U3/U4 thermal vias require VIPPO.\nPLACEMENT SAMPLE - UNROUTED. No fabrication release.'
        assert generator.q(old) in text
        text=text.replace(generator.q(old),generator.q(new))
        text=text.replace('SimCircle Rev B - bare IC, wired functions','SimCircle 36 mm - remote buttons, no LEDs')
        text=text.replace('B PROTOTYPE','36MM REMOTE SAMPLE')
        text=text.replace('Engineering prototype; production/USB compliance not validated',STATUS+'; no fabrication release')
        text=text.replace('Hold BOOT, pulse RESET for ROM USB download.','Keep remote POWER held; BOOT + RESET enter ROM USB download.')
        schematic.write_text(text,encoding='utf-8')
        generator.run_checks(design,schematic)
        subprocess.run([str(kicad_python),str(Path(__file__).resolve()),'--metadata',str(temp)],check=True)
        audit['staged_board_sha256']=digest(temp/(PROJECT+'.kicad_pcb'))
        for ext in ['pdf','png']:
            old_preview=temp/'schematic_preview'/('simcircle_rev_b.'+ext)
            if old_preview.exists():old_preview.rename(old_preview.with_name(PROJECT+'.'+ext))
        subprocess.run([str(CLI),'pcb','drc','--schematic-parity','--all-track-errors','--severity-all','--format','json',
                        '--output',str(temp/'placement_checks.json'),str(temp/(PROJECT+'.kicad_pcb'))],check=True)
        drc=json.loads((temp/'placement_checks.json').read_text(encoding='utf-8'))
        assert not drc.get('schematic_parity'), 'Staged schematic/PCB native parity failed'
        assert not drc.get('ignored_checks'), 'Placement checks must not ignore rule categories'
        counts={k:len(drc.get(k,[])) for k in ['violations','unconnected_items','schematic_parity']}
        if counts['violations']:print(json.dumps(drc['violations'],indent=2))
        assert not counts['violations'], 'Placement has unresolved native geometric findings; do not publish'
        audit.update(placement_check_counts=counts,schematic_sha256=digest(schematic),
                     copied_reference_note='Firmware/memory/startup reports concern the unchanged electrical profile; they do not validate circular board hardware.')
        write_json(temp/'candidate_preservation_audit.json',audit)
        write_readme(temp,audit)
        (temp/'FABRICATION_NOTES.txt').write_text(STATUS+'\n\nNo Gerbers are supplied. Do not order this placement sample as a working PCB.\n'
            'The circular board is two copper layers, 36 mm centerline diameter, 1.6 mm FR4.\n'
            'Components occupy both faces. Four prior mounting holes are omitted; clip mounting is provisional.\n'
            '80 references: 69 SMT components, one THT USB connector, seven wire interfaces and three flat service contacts.\n'
            'ENIG finish is intended for exposed service contacts; TP pads have no paste or fitted parts.\n'
            'S1/S2 onboard switches, D2 LED and R18 LED resistor are removed; U3.9 is NC.\n'
            'D1 Schottky latch diode remains. Exactly three remote red-signal/black-GND button pairs.\n'
            'USB body overhang is intentional; all copper and drills must remain within the outline.\n'
            'A routed revision still needs complete connectivity, electrical/layout review, fresh fabrication\n'
            'and assembly exports, and native DRC/parity checks. Retained U1/U3/U4 thermal vias require VIPPO;\n'
            'do not replace filled/capped vias with open holes or simple tenting.\n',encoding='utf-8')
        assert all(digest(p)==h for p,h in protected.items()), 'Input or Rev B files changed during staging'
        output.mkdir(parents=True,exist_ok=True)
        shutil.copytree(temp,output,dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('~*.lck','*.lck','*.kicad_prl'))
    print(json.dumps({'status':STATUS,'output':str(output),'preservation_audit':'PASS','placement_check_counts':counts},indent=2))


def write_readme(out,audit):
    c=audit['circle'];sides=audit['placement_sides'];checks=audit['placement_check_counts']
    usb=audit['usb_fit']
    usb_detail=''
    if 'marked_pcb_edge_local_y_mm' in usb:
        usb_detail=(f" J2's origin is local Y={usb['footprint_origin_local_mm'][1]:.3f} mm; its marked PCB-edge line is Y={usb['marked_pcb_edge_local_y_mm']:.3f} mm. The circle ends at Y={usb['circle_front_local_y_mm']:.3f} mm and the nominal body front is Y={usb['nominal_body_front_local_y_mm']:.3f} mm, giving {usb['nominal_axial_body_overhang_mm']:.3f} mm of intentional axial body overhang. This is a drawing-based placement measurement, not a physical mating test.")
    text=f'''# SimCircle 36 mm remote-button placement sample

**{STATUS}. This is an editable placement study, not a working-board or fabrication release. No Gerbers are supplied.**

This revision has exactly **three remote normally-open buttons, no onboard pushbuttons and no LEDs**. The controller occupies both faces of a 36 mm circular, two-copper-layer PCB; the display remains separate and the USB connector body intentionally overhangs the circle. There are 80 references: 69 SMT components, one through-hole USB connector, seven wire interfaces and three flat service contacts; 56 active nets and 38 isolated NC nets. Placement counts are {sides}.

Intentional changes are explicit: remove onboard RESET/BOOT switches S1/S2; remove D2, the green charge-status LED, and its series resistor R18; leave U3 charger status output pin9 NC; add TP1 EN, TP2 BOOT and TP3 GND as flat 1 mm SMD service contacts without drill holes, solder paste or fitted connectors; replace USB4105 with the longer-body **GCT USB4085-GF-A through-hole USB-C connector**, keeping the same logical USB pin assignments. ENIG gold finish is intended for the exposed service contacts. **D1 BAT54GW is a required Schottky latch diode, not an LED, and remains fitted.** All other ICs, protection parts, capacitors, values, MPNs and pin nets are checked against Rev B. Four prior mounting holes remain omitted; clip mounting is provisional.

Open `{PROJECT}.kicad_pro` with its matching PCB/schematic and local libraries. The outline is a native circle of exactly **36.000 mm diameter**, centered at {c['center_absolute_mm']} mm in KiCad. Manifest placement coordinates use the upper-left of its bounding square, {c['origin_absolute_mm']} mm, with X right and Y down; angles are native KiCad counterclockwise degrees. The circle centerline defines the finished outline. `candidate_preservation_audit.json` records source hashes, geometry preservation and the USB body-envelope check. `placement_checks.json` is a fresh placement check: {checks['violations']} rule findings, {checks['unconnected_items']} unconnected items, {checks['schematic_parity']} schematic-parity findings. These counts are not a fabrication pass.

Each remote button uses one red/black wire pair. The switches are dry contacts; colors identify the PCB nets rather than switch polarity.

| Remote button | Red wire: pad 1 | Black wire: pad 2 |
|---|---|---|
| POWER | J5.1 GATE | J5.2 system GND |
| GAME1 | J6.1 GAME1 | J6.2 system GND |
| GAME2 | J7.1 GAME2 | J7.2 system GND |

**Black button wires connect to system GND, never raw battery negative CELL_N.** Red button wires are control signals, not VBAT. The 20 plated wire terminals remain: J1 battery (2), J3 LCD (7), J4 thermistor (2), J5/J6/J7 buttons (6), J8 UART (3). The three additional TP contacts are flat service pads, not extra remote buttons or jumper headers. J3 VCC is SYS_SW, not regulated 3.3 V. See `remote_button_wiring.csv` for the wire-pair map and `design.json` for every pin net.

ROM USB programming remains available without onboard switches: keep remote POWER held; connect TP2 BOOT to TP3 GND, briefly connect TP1 EN to TP3 GND to reset, then release TP2 after entering ROM download. Keep POWER held through flashing because the ROM cannot assert the firmware latch. Use service probes or a fixture, not a fitted jumper/header. Normal POWER button/latch behavior and the SIMCIRCLE_REV_B firmware profile are unchanged. No firmware depends on the removed charge LED.

The LCD, battery, three buttons and cell-mounted NTC are external. The existing LCD module is 38 x 45.5 mm; this is outside the controller-PCB diameter. USB body overhang is authorized, while its copper and drills stay inside the circular outline.{usb_detail} Native conservative copper/drill polygons give minimum radial edge clearances of {usb['minimum_native_copper_edge_clearance_mm']:.3f}/{usb['minimum_native_drill_edge_clearance_mm']:.3f} mm respectively, using 0.001 mm polygon error. Cable housing, plug seating, enclosure openings, bottom-part clearance, wire bends and clip stress still require physical review. Do not infer the whole-product dimensions from the bare PCB diameter.

Six local package-body models in `3d_models/` fill missing preview geometry. They are explicitly approximate, not manufacturer-qualified mechanical CAD. Nominal XY and maximum Z are recorded separately from maximum package tolerances in the model manifest; do not use the rendered nominal body alone for enclosure clearance. Model references are portable `${{KIPRJMOD}}/3d_models/...` paths. Their addition changes only 3D metadata, which the physical copper/pad/outline preservation hash excludes.

All clock, MCU/IMU ground, USB return-plane, power-loop, thermal and battery-protection requirements remain. Two-sided placement must not interrupt the reserved reference ground beneath sensitive circuits. Retain filled, copper-capped and planarized thermal vias for U1/U3/U4, reviewed paste apertures and hidden-joint inspection. Compact placement is not proof of electrical performance or routing feasibility.

`README_FIRMWARE.md` and the firmware/memory/startup reports in `reference/` describe the unchanged SIMCIRCLE_REV_B profile and build/runtime limits. The service-pad procedure here supersedes former S1/S2 instructions. Successful firmware builds are not measurements on this circular board. Inherited research notes may describe the original LED/switch implementation; `design.json`, the current schematic and the explicit revision contract define this sample. No prior-board DRC or fabrication-pass report was reused.

Before manufacturing: finish all routing, review actual power/clock/USB/ground geometry, require fresh native DRC and schematic parity with no unresolved connections, and generate/audit new Gerber, drill, IPC and two-sided assembly files from the same final board. Prototype clock, PSRAM, supply/load, USB, charger/protection, IMU and enclosure tests remain necessary.

Reproduce this staging step from the repository root with system Python and KiCad 10:

```powershell
python tools/stage_simcircle_36mm_remote.py --candidate <explicit-placement-candidate.kicad_pcb> --output <new-empty-project-directory>
```

The helper does not overwrite an existing project and never modifies the input candidate or Rev B production files.
'''
    (out/'README.md').write_text(text,encoding='utf-8')


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--native':
        native_stage(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
    elif len(sys.argv)>1 and sys.argv[1]=='--metadata':
        native_metadata(Path(sys.argv[2]).resolve())
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--candidate',type=Path,required=True)
        parser.add_argument('--output',type=Path,default=DEFAULT_OUT)
        parser.add_argument('--kicad-python',type=Path,default=KICAD_PYTHON)
        parser.add_argument('--models',type=Path,default=DEFAULT_MODELS)
        parser.add_argument('--usb-contract',type=Path,default=DEFAULT_USB_CONTRACT)
        args=parser.parse_args()
        stage(args.candidate,args.output,args.kicad_python,args.models.resolve(),args.usb_contract.resolve())
