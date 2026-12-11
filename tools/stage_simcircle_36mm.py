"""Stage an explicit circular placement candidate as a separate editable project.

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

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / 'hardware/pcb/simcircle_rev_b'
DEFAULT_OUT = ROOT / 'hardware/pcb/simcircle_36mm'
PROJECT = 'simcircle_36mm'
STATUS = 'PLACEMENT SAMPLE - UNROUTED'
KICAD_PYTHON = Path('C:/Program Files/KiCad/10.0/bin/python.exe')
CLI = Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
DEFAULT_MODELS = ROOT / 'tmp/revc36_models'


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
    manifest = json.loads((REFERENCE / 'design.json').read_text(encoding='utf-8'))
    expected = {x['ref']: x for x in manifest['parts'] if x['ref'] not in {'H1','H2','H3','H4'}}
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    original = {f.GetReference(): f for f in source.GetFootprints()}
    assert len(fps) == len(list(board.GetFootprints())), 'Duplicate PCB references'
    assert set(fps) == set(expected) and len(fps) == 81, 'Candidate must retain exactly the 81 electrical references'
    assert board.GetCopperLayerCount() == 2, 'Exactly two copper layers are required'
    assert abs(p.ToMM(board.GetDesignSettings().GetBoardThickness()) - 1.6) < .001
    edges = [x for x in board.GetDrawings() if x.GetLayer() == p.Edge_Cuts]
    assert len(edges) == 1 and edges[0].GetShape() == p.SHAPE_T_CIRCLE, 'Expected one native circular Edge.Cuts'
    center = edges[0].GetCenter()
    cx, cy = p.ToMM(center.x), p.ToMM(center.y)
    radius = p.ToMM(edges[0].GetRadius())
    assert abs(radius - 18.0) < 0.000001, 'Outline centerline diameter must be exactly 36 mm'
    origin = [cx - radius, cy - radius]
    paths = json.loads((REFERENCE / 'schematic_paths.json').read_text(encoding='utf-8'))['symbols']
    checks, parts, nc_names = [], [], set()

    def pad_contract(fp):
        return collections.Counter((pad.GetNumber(), pad.GetNetname(), int(pad.GetAttribute()))
                                   for pad in fp.Pads())

    for ref, part in expected.items():
        fp, base = fps[ref], original[ref]
        assert fp.GetValue() == base.GetValue() == part['value'], ref + ' value mismatch'
        assert fp.GetFPID().GetUniStringLibId() == base.GetFPID().GetUniStringLibId() == part['footprint'], ref + ' footprint mismatch'
        assert fp.GetField('MPN').GetText() == base.GetField('MPN').GetText() == part['mpn'], ref + ' MPN mismatch'
        assert pad_contract(fp) == pad_contract(base), ref + ' physical pad/net/attribute mismatch'
        assert fp.IsDNP() == bool(part['dnp']), ref + ' DNP mismatch'
        assert fp.GetAttributes() == base.GetAttributes(), ref + ' component/BOM/position attribute mismatch'
        for pad in fp.Pads():
            if pad.GetNetname().startswith('unconnected-'):
                nc_names.add(pad.GetNetname())
        a = copy.deepcopy(part)
        a.update(x=round(p.ToMM(fp.GetPosition().x) - origin[0], 6),
                 y=round(p.ToMM(fp.GetPosition().y) - origin[1], 6),
                 angle=round(fp.GetOrientationDegrees() % 360, 6),
                 side='Bottom' if fp.IsFlipped() else 'Top')
        parts.append(a)
        fp.SetPath(p.KIID_PATH(paths[ref]['path']))
        fp.SetSheetfile(PROJECT + '.kicad_sch')
        fp.SetSheetname('Root')
        checks.append({'reference': ref, 'value_mpn_footprint_pads_and_nets_match': True})
    assert len(nc_names) == 37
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
    assert usb['body_bounds_inside_outline'], 'USB native body envelope extends beyond the 36 mm outline'
    # This native footprint marks its recommended PCB edge at local Y=+3.675.
    # The current circular sample intentionally retains a full circle, leaving
    # a board lip in front of that mounting line. Body fit is not cable fit.
    if not fps['J2'].IsFlipped() and abs(fps['J2'].GetOrientationDegrees()%360)<.000001:
        usb_x=p.ToMM(fps['J2'].GetPosition().x)-origin[0]
        usb_y=p.ToMM(fps['J2'].GetPosition().y)-origin[1]
        mounting_y=usb_y+3.675
        front_y=cy+radius-origin[1]
        bounds=usb['native_fab_bounds_absolute_mm']
        corner_front=min(cy+math.sqrt(radius**2-(x-cx)**2)-origin[1] for x in [bounds[0],bounds[2]])
        usb.update(footprint_origin_local_mm=[usb_x,usb_y],
                   marked_pcb_edge_offset_y_mm=3.675,marked_pcb_edge_local_y_mm=round(mounting_y,6),
                   circle_front_local_y_mm=round(front_y,6),
                   board_lip_beyond_marked_edge_at_center_mm=round(front_y-mounting_y,6),
                   board_lip_beyond_marked_edge_at_body_corners_mm=round(corner_front-mounting_y,6),
                   mating_clearance_status='UNVERIFIED: the full circle extends ahead of the footprint PCB-edge line. Physical plug/housing testing may require a local flat or notch inside the 36 mm envelope.')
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
    title.SetTitle('SimCircle 36 mm circular placement sample')
    title.SetRevision('36MM PLACEMENT')
    title.SetComment(0, STATUS + '; no fabrication release')
    board.SetTitleBlock(title)
    board.GetDesignSettings().SetAuxOrigin(p.VECTOR2I(p.FromMM(origin[0]), p.FromMM(origin[1])))
    p.SaveBoard(str(destination / (PROJECT + '.kicad_pcb')), board)
    saved = destination / (PROJECT + '.kicad_pcb')
    assert geometry_before == normalizer.geometry_fingerprint(saved.read_bytes()), 'Staging changed physical geometry'
    assert candidate.read_bytes() == before, 'Candidate was modified'
    report = {'status': 'PASS', 'scope': 'Candidate electrical/metadata preservation, not routed connectivity or manufacturing qualification',
              'candidate': str(candidate), 'candidate_sha256': hashlib.sha256(before).hexdigest(),
              'reference_board_sha256': digest(REFERENCE / 'simcircle_rev_b.kicad_pcb'),
              'staged_board_sha256': digest(saved), 'physical_geometry_unchanged': True,
              'geometry_baseline': 'Native serialization of private input copy before metadata/model changes',
              'physical_geometry_sha256': geometry_before,
              'model_metadata_excluded_from_geometry_hash': True,
              'approximate_package_models': attached,
              'component_count': 81, 'smt_count': 74, 'wire_terminal_count': 20,
              'active_net_count': len(manifest['nets']), 'nc_singleton_net_count': len(nc_names),
              'circle': {'center_absolute_mm': [cx,cy], 'radius_mm': radius, 'diameter_mm': 2*radius,
                         'origin_absolute_mm': origin, 'origin_description': 'Upper-left corner of circular outline bounding square; X right, Y down'},
              'placement_sides': dict(collections.Counter(a['side'] for a in parts)),
              'track_and_via_count': len(list(board.GetTracks())), 'zone_count': len(list(board.Zones())),
              'usb_fit': usb, 'local_supply_and_usb_measurements': local_measurements,
              'locality_measurement_scope': 'Straight native pad-center distances for placement review, not routed lengths or manufacturer numeric limits. U2 pin5 uses C13 10nF; pin8 uses C14 100nF plus C15 2.2uF.',
              'checks': checks, 'parts': parts}
    write_json(destination / 'candidate_preservation_audit.json', report)


def write_boms(out, design):
    fields = ['ref','value','mpn','footprint','dnp','assembly_kind','side','x','y','angle']
    with (out/'bom.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        writer.writerows({k:p[k] for k in fields} for p in design['parts'])
    # Purchasing list is identical: only mounting holes were removed.
    shutil.copy2(REFERENCE/'assembly_bom.csv',out/'assembly_bom.csv')
    keys=list(dict.fromkeys(k for p in design['external_items'] for k in p))
    with (out/'offboard_parts.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(design['external_items'])


def stage(candidate, output, kicad_python, models):
    candidate, output = candidate.resolve(), output.resolve()
    assert candidate.is_file() and candidate.suffix == '.kicad_pcb'
    assert not candidate.is_relative_to(REFERENCE.resolve()), 'Use an explicit placement candidate, never the Rev B production board'
    assert not output.is_relative_to(REFERENCE.resolve()), 'Rev B is read-only'
    assert not candidate.is_relative_to(output), 'Candidate must live outside destination'
    assert not output.exists() or not any(output.iterdir()), 'Destination must be new or empty; existing projects are not overwritten'
    protected = {p: digest(p) for p in [candidate, REFERENCE/'simcircle_rev_b.kicad_pcb', REFERENCE/'simcircle_rev_b.kicad_pro']}
    generator=load_module('circular_schematic_generator',ROOT/'tools/build_simcircle_rev_b_schematic.py')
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
        for name in ['power_notes.json','esp32_notes.json','imu_notes.json','lcd_interface_evidence.json',
                     'firmware_profile.json','firmware_startup_audit.json','memory_compatibility_audit.json']:
            shutil.copy2(REFERENCE/'reference'/name,temp/'reference'/name)
        shutil.copy2(REFERENCE/'README_FIRMWARE.md',temp/'README_FIRMWARE.md')
        subprocess.run([str(kicad_python),str(Path(__file__).resolve()),'--native',str(candidate),str(temp)],check=True)
        # Remove only this explicitly resolved disposable subtree, after the
        # native worker exits and releases any project lock handles.
        native_inputs=(temp/'native_inputs').resolve()
        assert native_inputs.is_relative_to(temp.resolve()) and native_inputs.name=='native_inputs'
        shutil.rmtree(native_inputs)
        audit=json.loads((temp/'candidate_preservation_audit.json').read_text(encoding='utf-8'))
        design=json.loads((REFERENCE/'design.json').read_text(encoding='utf-8'))
        design.update(revision='36MM PLACEMENT',status=STATUS,dimensions_mm=[36,36],parts=audit.pop('parts'),
                      outline=audit['circle'],assembly_sides=['Top','Bottom'],
                      confirmed_mechanical_scope='User confirmed components on both faces and a separate external display; 36 mm applies to the complete controller PCB.',
                      mechanical_assumptions='H1-H4 omitted; clip mounting provisional. No screw-hole specification.',
                      placement_convention={'origin_absolute_mm':audit['circle']['origin_absolute_mm'],'x':'right','y':'down','angle':'KiCad native CCW, not a machine-vendor rotation transform'})
        design['external_items']=[x for x in design['external_items'] if x['item']!='M2 hardware']
        design['external_items'].append({'item':'Clip mount/enclosure','quantity':'As required','mpn':'Not selected',
                                        'rating':'Provisional mounting assumption; no screw holes. Preserve bottom-part and wire clearances; verify stress/fit.'})
        write_json(temp/'design.json',design);write_json(temp/'candidate_preservation_audit.json',audit)
        write_boms(temp,design)
        project=json.loads((REFERENCE/'simcircle_rev_b.kicad_pro').read_text(encoding='utf-8'))
        project['meta']['filename']=PROJECT+'.kicad_pro'
        write_json(temp/(PROJECT+'.kicad_pro'),project)
        generator.OUT=temp;generator.PROJECT=PROJECT
        _,schematic=generator.generate()
        text=schematic.read_text(encoding='utf-8')
        old='Two copper layers, 1.6 mm FR-4, 65 x 50 mm.\nU1: nine resin-filled, planarized, copper-capped EP vias (VIPPO).\nQualified stencil/reflow and prototype validation required.\nNet labels of the same name are electrically connected on this sheet.'
        new='Two copper layers, 1.6 mm FR-4; diameter 36 mm.\nComponents on both faces; clip mounting provisional, no screw holes.\nU1/U3/U4 exposed-pad thermal vias require VIPPO.\nPLACEMENT SAMPLE - UNROUTED. No fabrication release.'
        assert generator.q(old) in text
        text=text.replace(generator.q(old),generator.q(new))
        text=text.replace('SimCircle Rev B - bare IC, wired functions','SimCircle 36 mm - complete circuit placement sample')
        text=text.replace('B PROTOTYPE','36MM PLACEMENT')
        text=text.replace('Engineering prototype; production/USB compliance not validated',STATUS+'; no fabrication release')
        text=text.replace('Hold BOOT, pulse RESET for ROM USB download.','Keep remote POWER held; BOOT + RESET enter ROM USB download.')
        schematic.write_text(text,encoding='utf-8')
        generator.run_checks(design,schematic)
        for ext in ['pdf','png']:
            old_preview=temp/'schematic_preview'/('simcircle_rev_b.'+ext)
            if old_preview.exists():old_preview.rename(old_preview.with_name(PROJECT+'.'+ext))
        subprocess.run([str(CLI),'pcb','drc','--schematic-parity','--all-track-errors','--severity-all','--format','json',
                        '--output',str(temp/'placement_checks.json'),str(temp/(PROJECT+'.kicad_pcb'))],check=True)
        drc=json.loads((temp/'placement_checks.json').read_text(encoding='utf-8'))
        assert not drc.get('schematic_parity'), 'Staged schematic/PCB native parity failed'
        assert not drc.get('ignored_checks'), 'Placement checks must not ignore rule categories'
        counts={k:len(drc.get(k,[])) for k in ['violations','unconnected_items','schematic_parity']}
        audit.update(placement_check_counts=counts,schematic_sha256=digest(schematic),
                     copied_reference_note='Firmware/memory/startup reports concern the unchanged electrical profile; they do not validate circular board hardware.')
        write_json(temp/'candidate_preservation_audit.json',audit)
        write_readme(temp,audit)
        (temp/'FABRICATION_NOTES.txt').write_text(STATUS+'\n\nNo Gerbers are supplied. Do not order this placement sample as a working PCB.\n'
            'The circular board is two copper layers, 36 mm centerline diameter, 1.6 mm FR4.\n'
            'Components occupy both faces. Four prior mounting holes are omitted; clip mounting is provisional.\n'
            'All 81 electrical references retain Rev B values, MPNs, footprints and pin nets.\n'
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
        usb_detail=(f" In this placement J2's native origin is local Y={usb['footprint_origin_local_mm'][1]:.3f} mm and its marked PCB-edge line is +3.675 mm, at Y={usb['marked_pcb_edge_local_y_mm']:.3f} mm. The circle ends at Y={usb['circle_front_local_y_mm']:.3f} mm, leaving {usb['board_lip_beyond_marked_edge_at_center_mm']:.3f} mm of PCB ahead of the nominal connector mounting edge ({usb['board_lip_beyond_marked_edge_at_body_corners_mm']:.2f} mm at the body corners). **USB cable/housing mating clearance is unverified.** A physical fit check may require a local flat or notch within the 36 mm envelope; this placement sample keeps the full circular outline.")
    text=f'''# SimCircle 36 mm placement sample

**{STATUS}. This is an editable placement study, not a working-board or fabrication release. No Gerbers are supplied.**

The complete Rev B electrical circuit is retained: 81 electrical references (74 SMT parts and seven wire-pad interfaces), 58 active nets and 37 isolated no-connect nets. Exact values, MPNs, footprint identities and native pad-to-net assignments were checked against the saved Rev B board. As confirmed by the user, components occupy both faces and the display is separate. Placement counts are {sides}. Four mechanical mounting holes were omitted; clip mounting is a provisional enclosure assumption, not a qualified mounting design. No IC, protection shunt, capacitor, connector or electrical function was removed.

Open `{PROJECT}.kicad_pro` with its matching PCB/schematic and local libraries. The outline is a native circle of exactly **36.000 mm diameter**, centered at {c['center_absolute_mm']} mm in KiCad. Manifest placement coordinates use the upper-left of its bounding square, {c['origin_absolute_mm']} mm, with X right and Y down; angles are native KiCad counterclockwise degrees. The circle centerline defines the finished outline. `candidate_preservation_audit.json` records source hashes, geometry preservation and the USB body-envelope check. `placement_checks.json` is a fresh placement check: {checks['violations']} rule findings, {checks['unconnected_items']} unconnected items, {checks['schematic_parity']} schematic-parity findings. These counts are not a fabrication pass.

The 20 plated wire terminals remain: J1 battery (2), J3 LCD (7), J4 cell thermistor (2), J5 remote power (2), J6 primary game button (2), J7 secondary game button (2), and J8 UART service (3). See `design.json` for exact pad nets and `offboard_parts.csv` for external items. Raw CELL_N must not be tied to system GND outside the protection path. J3 VCC is SYS_SW, not regulated 3.3 V.

The LCD is separate as requested. The battery, three remote buttons and cell-mounted NTC are also external. The existing LCD module is 38 x 45.5 mm; its dimensions are outside the confirmed 36 mm controller-PCB envelope. The USB fit check covers the native connector body envelope.{usb_detail} Housing tolerances, enclosure openings, bottom-component clearance, wire bends/strain relief and clip contact/stress still require mechanical review. Do not infer whole-product dimensions from this PCB diameter.

Six local package-body models in `3d_models/` fill missing preview geometry. They are explicitly approximate, not manufacturer-qualified mechanical CAD. Nominal XY and maximum Z are recorded separately from maximum package tolerances in the model manifest; do not use the rendered nominal body alone for enclosure clearance. Model references are portable `${{KIPRJMOD}}/3d_models/...` paths. Their addition changes only 3D metadata, which the physical copper/pad/outline preservation hash excludes.

All clock, MCU/IMU ground, USB return-plane, power-loop, thermal and battery-protection requirements remain. Two-sided placement must not interrupt the reserved reference ground beneath sensitive circuits. Retain filled, copper-capped and planarized thermal vias for U1/U3/U4, reviewed paste apertures and hidden-joint inspection. Compact placement is not proof of electrical performance or routing feasibility.

`README_FIRMWARE.md` and the firmware/memory/startup reports in `reference/` describe the unchanged SIMCIRCLE_REV_B electrical profile and its build/runtime limits. Their successful firmware results are not measurements on this circular board. Research notes were inherited as circuit reference material; no Rev B board DRC or fabrication-pass report was copied into this project.

Before manufacturing: finish all routing, review actual power/clock/USB/ground geometry, require fresh native DRC and schematic parity with no unresolved connections, and generate/audit new Gerber, drill, IPC and two-sided assembly files from the same final board. Prototype clock, PSRAM, supply/load, USB, charger/protection, IMU and enclosure tests remain necessary.

Reproduce this staging step from the repository root with system Python and KiCad 10:

```powershell
python tools/stage_simcircle_36mm.py --candidate <explicit-placement-candidate.kicad_pcb> --output <new-empty-project-directory>
```

The helper does not overwrite an existing project and never modifies the input candidate or Rev B production files.
'''
    (out/'README.md').write_text(text,encoding='utf-8')


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--native':
        native_stage(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--candidate',type=Path,required=True)
        parser.add_argument('--output',type=Path,default=DEFAULT_OUT)
        parser.add_argument('--kicad-python',type=Path,default=KICAD_PYTHON)
        parser.add_argument('--models',type=Path,default=DEFAULT_MODELS)
        args=parser.parse_args()
        stage(args.candidate,args.output,args.kicad_python,args.models.resolve())
