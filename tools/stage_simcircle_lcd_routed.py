"""Stage a clean routed LCD-mate PCB as a separate, qualified-status prototype.

This command never exports fabrication Gerbers. It accepts only a native-clean
input, changes graphics/metadata, then requires fresh DRC, schematic parity and
ERC before copying the staged project to the requested new output directory.
"""
from pathlib import Path
from collections import Counter
import argparse, copy, csv, hashlib, importlib.util, json, math, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from simcircle_lcd_routed_profile import PAD_REMAP, SIGNAL_MOVES, NC_MOVES, GROUPS, remapped_graph
from simcircle_button_links import LINKS, graph_with_links, manifest_parts
from simcircle_button_link_schematic import apply as schematic_button_links
BASE=ROOT/'hardware/pcb/simcircle_lcd_mate'
NAME='simcircle_lcd_mate'
POWER_REVIEW=ROOT/'hardware/pcb/simcircle_power_review.md'
FIRMWARE_CONFIG=ROOT/'shared/BoardConfig.h'
COMPACT_UART=ROOT/'tools/pcb_footprints/SimCircle_Routed.pretty/WirePads_1x3_P1.27.kicad_mod'
PROBE_UART=COMPACT_UART.with_name('UART_ProbePads_1x3_P1.27_SMD.kicad_mod')
PROBE_BOOT=COMPACT_UART.with_name('BOOT_ProbePad_D0.8mm.kicad_mod')
COMPACT_NTC=COMPACT_UART.with_name('NTC_WirePads_1x2_P1.50_D0.60.kicad_mod')
SMD_NTC=COMPACT_UART.with_name('NTC_WirePads_1x2_P1.50_SMD.kicad_mod')
APPROVED_REPLACEMENTS=ROOT/'tmp/lcd_mate_routing/approved_resistor_replacements.json'
FIRMWARE_VALIDATION=ROOT/'tmp/lcd_mate_routing/firmware_routed_validation.json'
KPY=Path('C:/Program Files/KiCad/10.0/bin/python.exe')
CLI=KPY.with_name('kicad-cli.exe')
STATUS='ROUTED PROTOTYPE'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):Path(path).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def run(command):subprocess.run([str(x) for x in command],check=True)


def portable_power_review(reference):
    """Snapshot the linked settings source and rewrite only two local links."""
    original=POWER_REVIEW.read_text(encoding='utf-8');revised=original;edits=[]
    for match in re.finditer(r'\[([^\]]+)\]\(([^)]+)\)',original):
        label,target=match.groups();normalized=target.replace('\\','/')
        if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:',normalized):continue
        replacement=('../bom.csv' if normalized.endswith('/bom.csv') else
                     'firmware_sources/BoardConfig.h' if normalized.endswith('/BoardConfig.h') else None)
        if replacement:
            before=match.group(0);after='['+label+']('+replacement+')'
            assert revised.count(before)==1
            revised=revised.replace(before,after,1);edits.append({'label':label,'source_target':target,'packaged_target':replacement})
    assert Counter(x['packaged_target'] for x in edits)==Counter(['../bom.csv','firmware_sources/BoardConfig.h'])
    check=revised
    for item in reversed(edits):
        check=check.replace('['+item['label']+']('+item['packaged_target']+')','['+item['label']+']('+item['source_target']+')',1)
    assert check==original,'Power-review changes exceeded the two local links'
    (reference/'firmware_sources').mkdir();shutil.copy2(FIRMWARE_CONFIG,reference/'firmware_sources/BoardConfig.h')
    packaged=reference/'component_and_power_review.md';packaged.write_text(revised,encoding='utf-8')
    write(reference/'portable_source_manifest.json',{'original_review_source':str(POWER_REVIEW),
        'original_review_sha256':sha(POWER_REVIEW),'packaged_review_sha256':sha(packaged),
        'firmware_config_source':str(FIRMWARE_CONFIG),'firmware_config_sha256':sha(FIRMWARE_CONFIG),
        'packaged_firmware_config':'firmware_sources/BoardConfig.h','links_rewritten':edits,
        'scope':'Reference source snapshot only; firmware has not been rebuilt or flashed by PCB staging.'})


def fill_contract(board,p):
    records=[]
    for z in board.Zones():
        if z.GetIsRuleArea():continue
        for layer in [p.F_Cu,p.B_Cu]:
            if not z.IsOnLayer(layer):continue
            poly=z.GetFilledPolysList(layer)
            rings=[]
            for i in range(poly.OutlineCount()):
                chains=[poly.COutline(i)]+[poly.Hole(i,j) for j in range(poly.HoleCount(i))]
                rings.append([[(c.CPoint(k).x,c.CPoint(k).y) for k in range(c.PointCount())] for c in chains])
            records.append([z.GetZoneName(),z.GetNetname(),int(layer),rings])
    return sorted(records,key=lambda x:json.dumps(x))


def copy_core(target,board):
    target.mkdir(parents=True)
    for name in ['fp-lib-table','sym-lib-table','SimCircleRevB.kicad_sym',NAME+'.kicad_sch','README_FIRMWARE.md']:
        shutil.copy2(BASE/name,target/name)
    for name in ['SimCircle_RevB.pretty','3d_models']:
        shutil.copytree(BASE/name,target/name)
    for uart in [COMPACT_UART,PROBE_UART,PROBE_BOOT,COMPACT_NTC,SMD_NTC]:
        if uart.exists():shutil.copy2(uart,target/'SimCircle_RevB.pretty'/uart.name)
    project=board.with_suffix('.kicad_pro')
    if not project.exists():project=BASE/(NAME+'.kicad_pro')
    data=json.loads(project.read_text(encoding='utf-8'))
    data.setdefault('meta',{})['filename']=NAME+'.kicad_pro'
    write(target/(NAME+'.kicad_pro'),data)
    rules=board.with_suffix('.kicad_dru')
    if rules.exists():shutil.copy2(rules,target/(NAME+'.kicad_dru'))
    shutil.copy2(board,target/(NAME+'.kicad_pcb'))
    reference=target/'reference';reference.mkdir()
    if APPROVED_REPLACEMENTS.exists():shutil.copy2(APPROVED_REPLACEMENTS,reference/APPROVED_REPLACEMENTS.name)
    for name in ['lcd_mechanical_contract.json','lcd_body_no_dummy_header.step','lcd_user_full_normalized.step',
                 'esp32_notes.json','imu_notes.json','power_notes.json','usb_part_contract.json']:
        if (BASE/'reference'/name).exists():shutil.copy2(BASE/'reference'/name,reference/name)
    if (BASE/'reference/user_models').exists():shutil.copytree(BASE/'reference/user_models',reference/'user_models')
    portable_power_review(reference)
    validation=json.loads(FIRMWARE_VALIDATION.read_text())
    assert validation['status']=='COMPILE_AND_NATIVE_PROFILE_TESTS_PASSED'
    assert validation['GPIO']=={net:item['gpio'] for net,item in SIGNAL_MOVES.items()}
    assert all(sha(ROOT/path)==digest for path,digest in validation['source_hashes'].items()), 'Firmware source changed after routed-profile build'
    shutil.copy2(FIRMWARE_VALIDATION,reference/'firmware_routed_validation.json')
    notes_path=reference/'power_notes.json'
    if notes_path.exists():
        notes=json.loads(notes_path.read_text())
        notes['charger']['connections']['PGOOD_N']='NC in this board; no status LED or MCU monitoring connection'
        notes['charger']['connections']['CHG_N']='NC in this board; no status LED or MCU monitoring connection'
        notes['regulator']['connections']['PG']='NC in this board'
        notes['routing_status_note']='Component research retained; current physical routing validation is recorded in the staged board audits.'
        write(notes_path,notes)
    # Old placement reports, firmware validation, assembly CAD and previews are
    # deliberately not copied: their board hashes do not describe this routing.


def native_stage(stage,placement_path):
    import pcbnew as p
    router=module('lcd_routed_router',ROOT/'tools/route_simcircle_lcd_mate_signals.py')
    review=module('lcd_routed_contract',ROOT/'tools/review_simcircle_lcd_routing.py')
    board_path=stage/(NAME+'.kicad_pcb')
    board=p.LoadBoard(str(board_path));board.BuildConnectivity()
    # Baseline is another private copy, never an opened source project.
    with tempfile.TemporaryDirectory(prefix='lcd_routed_baseline_') as tmp:
        old=review.private_load(BASE/(NAME+'.kicad_pcb'),Path(tmp),'baseline')
        package_replacements=review.assert_electrical_compatibility(board,old)
        gpio_remap=review.authorized_gpio_remap(board,old)
        assert gpio_remap and set(gpio_remap['applied_groups'])==set(GROUPS), 'Final routed profile requires every declared GPIO remap group'
        replacement_by_ref={item['reference']:item for item in package_replacements}
        assert review.edges(board)==review.edges(old),'Measured board outline changed'
        old_fps={f.GetReference():f for f in old.GetFootprints()}
        fps={f.GetReference():f for f in board.GetFootprints()}
        button_links=review.authorized_button_links(board,old)
        link_refs={r['reference'] for r in button_links}
        assert len(fps)==82+len(button_links) and board.GetCopperLayerCount()==2
        assert fps['J8'].GetFPIDAsString()=='SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD', 'Final routed project requires the approved UART probe pads'
        assert fps['TP2'].GetFPIDAsString()=='SimCircle_RevB:BOOT_ProbePad_D0.8mm', 'Final routed project requires the approved compact BOOT probe pad'
        for ref in ['J2','J3','J5','J6','J7','H1','H2']:
            assert fps[ref].GetPosition()==old_fps[ref].GetPosition(),ref+' mechanical position changed'
            assert fps[ref].GetOrientationDegrees()==old_fps[ref].GetOrientationDegrees(),ref+' mechanical rotation changed'
        assert fps['U2'].IsFlipped() and abs(fps['U2'].GetOrientationDegrees()%360)<1e-6,'Firmware IMU orientation changed'
        before_copper=Counter(router.copper_key(t,p) for t in board.GetTracks())
        before_parts=router.footprint_key(board)
        before_zones=[router.zone_key(z) for z in board.Zones()]
        before_fills=fill_contract(board,p)
        before_edges=review.edges(board)
        thermal={ref:sum(max(q.GetDrillSize().x,q.GetDrillSize().y)>0 and q.GetNetname()=='GND' for q in fps[ref].Pads()) for ref in ['U1','U3','U4']}
        assert thermal=={'U1':9,'U3':4,'U4':15}
        # Key by text AND side: the front LCD header has its own GND legend,
        # which must not move with the rear TP3 service point.
        labels={('BAT',int(p.F_SilkS)):'J1',('NTC',int(p.F_SilkS)):'J4',
                ('TX',int(p.F_SilkS)):'J8',('RX',int(p.F_SilkS)):'J8',
                ('G',int(p.F_SilkS)):'J8',('GND',int(p.B_SilkS)):'TP3',
                ('BOOT',int(p.B_SilkS)):'TP2',('B',int(p.B_SilkS)):'TP2',
                ('EN',int(p.B_SilkS)):'TP1'}
        old_labels={(x.GetText(),int(x.GetLayer())):x for x in old.GetDrawings()
                    if x.GetClass()=='PCB_TEXT' and (x.GetText(),int(x.GetLayer())) in labels}
        edits=[]
        for item in board.GetDrawings():
            if item.GetClass()!='PCB_TEXT':continue
            key=(item.GetText(),int(item.GetLayer()))
            if key not in labels:continue
            ref=labels[key];old_fp=old_fps[ref];new_fp=fps[ref]
            original=item.GetPosition();anchor_key=('BOOT',int(p.B_SilkS)) if ref=='TP2' else key
            anchor=old_labels[anchor_key]
            dx=anchor.GetPosition().x-old_fp.GetPosition().x;dy=anchor.GetPosition().y-old_fp.GetPosition().y
            if ref=='TP3':
                # Keep the rear GND service legend below its own pad.
                dx=0;dy=p.FromMM(1.25)
            delta=new_fp.GetOrientationDegrees()-old_fp.GetOrientationDegrees();r=math.radians(delta)
            new=p.VECTOR2I(round(new_fp.GetPosition().x+dx*math.cos(r)+dy*math.sin(r)),
                           round(new_fp.GetPosition().y-dx*math.sin(r)+dy*math.cos(r)))
            item.SetPosition(new);item.SetTextAngle(p.EDA_ANGLE(anchor.GetTextAngle().AsDegrees()+delta,p.DEGREES_T))
            if ref=='J8' and new_fp.GetFPIDAsString() in ('SimCircle_RevB:WirePads_1x3_P1.27','SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD'):
                pin={'TX':'1','RX':'2','G':'3'}[item.GetText()]
                pad=next(q for q in new_fp.Pads() if q.GetNumber()==pin)
                old_pad=next(q for q in old_fp.Pads() if q.GetNumber()==pin)
                dx=anchor.GetPosition().x-old_pad.GetPosition().x;dy=anchor.GetPosition().y-old_pad.GetPosition().y
                new=p.VECTOR2I(round(pad.GetPosition().x+dx*math.cos(r)+dy*math.sin(r)),
                               round(pad.GetPosition().y-dx*math.sin(r)+dy*math.cos(r)))
                item.SetPosition(new);item.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));item.SetTextThickness(p.FromMM(.1))
            if ref=='TP2':
                item.SetText('B')
                new=p.VECTOR2I(new_fp.GetPosition().x+p.FromMM(.65),new_fp.GetPosition().y-p.FromMM(.90))
                item.SetPosition(new);item.SetTextAngle(p.EDA_ANGLE(0,p.DEGREES_T))
                item.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));item.SetTextThickness(p.FromMM(.1))
            if ref=='TP1' and new_fp.GetPosition()!=old_fp.GetPosition():
                new=p.VECTOR2I(new_fp.GetPosition().x-p.FromMM(.5),new_fp.GetPosition().y+p.FromMM(1.35))
                item.SetPosition(new);item.SetTextAngle(p.EDA_ANGLE(0,p.DEGREES_T))
                item.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));item.SetTextThickness(p.FromMM(.1))
            edits.append({'text':item.GetText(),'connector':ref,'layer':board.GetLayerName(item.GetLayer()),
                          'before_mm':review.xy(original),'after_mm':review.xy(new)})
        assert Counter(x['text'] for x in edits)==Counter(['BAT','NTC','TX','RX','G','GND','B','EN']),'Unexpected wiring-label inventory'
        title=board.GetTitleBlock();title.SetTitle('SimCircle LCD mate - routed prototype')
        title.SetRevision('LCD MATE ROUTED PROTOTYPE')
        title.SetDate('2026-12-10')
        title.SetComment(0,'Prototype: physical mating, electrical, USB, thermal and battery validation pending')
        board.SetTitleBlock(title)
        design=json.loads((BASE/'design.json').read_text(encoding='utf-8'))
        design.update(revision='LCD MATE ROUTED PROTOTYPE',status=STATUS,dimensions_mm=[37.0,45.5],layers=2,thickness_mm=1.6,project=NAME)
        design['parts'].extend(manifest_parts(button_links))
        origin=board.GetDesignSettings().GetAuxOrigin();ox,oy=p.ToMM(origin.x),p.ToMM(origin.y)
        native_positions={};metadata_fields=[]
        for part in design['parts']:
            f=fps[part['ref']]
            if part['ref']=='U1':
                for pin,(before,after) in PAD_REMAP.items():
                    assert part['pins'][pin]==(None if before.startswith('unconnected-') else before)
                    part['pins'][pin]=None if after.startswith('unconnected-') else after
            for link in button_links:
                if part['ref']==link['connector']:
                    assert part['pins']['1']==link['mcu_net']
                    part['pins']['1']=link['button_net']
            if part['ref'] in replacement_by_ref:
                part.update(footprint=f.GetFPIDAsString(),mpn=f.GetFieldText('MPN'))
            if not f.GetField('Block'):
                assert part['ref'] in {'R3','R4','R29','R30'},'Unexpected missing schematic Block metadata'
                f.SetField('Block',part['block']);f.GetField('Block').SetVisible(False)
                metadata_fields.append({'reference':part['ref'],'field':'Block','value':part['block'],'visible':False})
            assert f.GetFieldText('Block')==part['block'],'Native Block differs from schematic manifest'
            if part['ref'] in link_refs:
                link=next(r for r in button_links if r['reference']==part['ref'])
                assert f.GetFieldText('Datasheet') in ('',link['datasheet'])
                if f.GetFieldText('Datasheet')!=link['datasheet']:
                    f.SetField('Datasheet',link['datasheet']);f.GetField('Datasheet').SetVisible(False)
                    metadata_fields.append({'reference':part['ref'],'field':'Datasheet','value':link['datasheet'],'visible':False})
            assert part['value']==f.GetValue() and part['mpn']==f.GetFieldText('MPN')
            assert part['footprint']==f.GetFPIDAsString()
            part.update(x=round(p.ToMM(f.GetPosition().x)-ox,6),y=round(p.ToMM(f.GetPosition().y)-oy,6),
                        angle=round(f.GetOrientationDegrees()%360,6),side='Bottom' if f.IsFlipped() else 'Top')
            native_positions[part['ref']]={'origin_absolute_mm':review.xy(f.GetPosition()),
                                         'origin_relative_to_circle_mm':[round(p.ToMM(f.GetPosition().x)-100,6),round(p.ToMM(f.GetPosition().y)-100,6)],
                                         'angle':part['angle'],'side':part['side']}
        fitted=[x for x in design['parts'] if x['assembly_kind'] in ('SMT component','THT component')]
        assert Counter(x['assembly_kind'] for x in fitted)=={'SMT component':69+len(button_links),'THT component':1}
        front_refs={x['ref'] for x in fitted if x['side']=='Top'}
        assert front_refs==link_refs|{ref for ref in ['R3','R4','R16','R17'] if not fps[ref].IsFlipped()}
        placement_summary=f"{sum(x['side']=='Bottom' and x['assembly_kind']=='SMT component' for x in fitted)} SMT parts and USB on the rear; {len(front_refs)} small SMT parts on the LCD-facing side."
        assert design['cell']['nominal_charge_mA']==100 and fps['R13'].GetValue().startswith('8.87k')
        design['outline']={'type':'circle_with_lower_extension','circular_body_diameter_mm':37.0,'lower_extension_width_mm':23.0,'overall_width_mm':37.0,'overall_height_mm':45.5}
        design['authorized_package_replacements']=package_replacements
        design['authorized_LCD_MATE_gpio_remap']=gpio_remap
        design['authorized_button_links']=button_links
        design['nets']=sorted({q.GetNetname() for f in board.GetFootprints() for q in f.Pads()
                               if q.GetNetname() and not q.GetNetname().startswith('unconnected-')})
        design['front_fitted_references']=sorted(front_refs)
        design['placement_summary']=placement_summary
        design['assembly_sides']=sorted({x['side'] for x in fitted})
        design['confirmed_mechanical_scope']='Measured LCD-shaped controller behind the purchased display PCB; two copper layers with front passives where needed for routing.'
        design['mechanical_assumptions']='H1/H2 follow the measured LCD mounting positions. Header absolute position and the provisional 2.5 mm PCB-face gap require physical mating verification.'
        design['required_firmware_profile']='SIMCIRCLE_REV_B=1 and SIMCIRCLE_LCD_MATE=1; exact routed GPIO map in this project'
        design['intentional_changes_from_rev_b']['routed_gpio_remap']=gpio_remap
        changes=design['intentional_changes_from_rev_b']
        changes['added_references']=sorted(set(changes['added_references'])|link_refs)
        changes['removed_references']=[ref for ref in changes['removed_references'] if ref not in fps]
        for link in button_links:
            changes['remote_buttons'][link['connector']][0]='RED '+link['button_net']
        for item in design['external_items']:
            if item['item']=='Remote momentary buttons':
                for link in button_links:
                    item['connect_to']=item['connect_to'].replace(link['connector']+'.1 RED '+link['mcu_net']+' /',link['connector']+'.1 RED '+link['button_net']+' /')
            elif item['item']=='NTC1' and fps['J4'].GetFPIDAsString()=='SimCircle_RevB:NTC_WirePads_1x2_P1.50_D0.60':
                item['assembly']+=' J4 uses 0.60 mm finished holes at 1.50 mm pitch; use thin insulated wires or leads that fit these holes.'
            elif item['item']=='NTC1' and fps['J4'].GetFPIDAsString()=='SimCircle_RevB:NTC_WirePads_1x2_P1.50_SMD':
                item['assembly']+=' Solder thin insulated wires to J4 rear 1.20 mm round lands at 1.50 mm pitch; no holes or fitted connector. Provide strain relief so cable loads do not peel the lands.'
            elif item['item']=='LCD module':
                item['mpn']='Purchased seven-pin 1.28 inch GC9A01 display, Amazon ASIN B0GFDQ7MWW; manufacturer unconfirmed'
                item['rating']='Purchased 3-5 V module supply; switched SYS_SW supply up to 4.4 V, 3.3 V logic. Operation below 3 V unqualified. Measured outline and inferred header in reference/lcd_mechanical_contract.json.'
                item['source']='https://www.amazon.com/dp/B0GFDQ7MWW; reference/lcd_mechanical_contract.json'
            elif item['item']=='Clip mount/enclosure':
                item['rating']='H1/H2 mounting holes follow the measured LCD model. Enclosure, spacers and fasteners are not selected; verify mechanical loads and component clearances.'
        design['placement_coordinate_system']={'origin_absolute_mm':[ox,oy],'circle_center_absolute_mm':[100,100],
            'x':'right in LCD front view','y':'down in LCD front view','component_face':'See each part side; front passives are explicit exceptions',
            'angle':'Native KiCad rotation, not an assembly-vendor rotation transform'}
        design['placement_convention']=copy.deepcopy(design['placement_coordinate_system'])
        design['notes']=['Routed prototype; native checks are recorded separately and do not establish physical operation.',
            placement_summary,
            'LCD header position and 2.5 mm conceptual PCB spacing require real mating verification.',
            'Cell charging remains about 100 mA; firmware retains the 100 mA total USB input default.',
            'Preserve 28 filled, planarized, copper-capped thermal holes and qualify the supplier process.']
        p.SaveBoard(str(board_path),board)
        assert before_copper==Counter(router.copper_key(t,p) for t in board.GetTracks())
        assert before_parts==router.footprint_key(board)
        assert before_zones==[router.zone_key(z) for z in board.Zones()]
        assert before_fills==fill_contract(board,p),'Filled copper changed during graphics updates'
        assert before_edges==review.edges(board)
        write(stage/'design.json',design)
        write(stage/'placement_manifest.json',{'supplied_placement_sha256':sha(placement_path),'native_positions':native_positions,
              'coordinate_system':design['placement_coordinate_system'],'silkscreen_label_updates':edits})
        write(stage/'routing_preservation_audit.json',{'status':'PASS','copper_objects':sum(before_copper.values()),
              'canonical_copper_sha256':hashlib.sha256(json.dumps(sorted(before_copper.elements()),separators=(',',':')).encode()).hexdigest(),
              'canonical_zone_fill_sha256':hashlib.sha256(json.dumps(before_fills,separators=(',',':')).encode()).hexdigest(),
              'all_seed_copper_preserved':True,'all_pad_nets_sizes_drills_positions_and_MPNs_preserved':True,
              'authorized_same_value_package_replacements':package_replacements,
              'authorized_LCD_MATE_gpio_remap':gpio_remap,
              'authorized_button_links':button_links,
              'all_zone_outlines_and_measured_outline_preserved':True,'thermal_holes':thermal,
              'installed_SMT':69+len(button_links),'installed_THT':1,'front_fitted_references':sorted(front_refs),
              'all_installed_parts_rear':not front_refs,'graphics_only_changes':edits})
        audit_path=stage/'routing_preservation_audit.json';audit=json.loads(audit_path.read_text())
        audit['restored_hidden_schematic_metadata']=metadata_fields;write(audit_path,audit)


def native_verify(stage):
    import pcbnew as p
    router=module('lcd_verify_router',ROOT/'tools/route_simcircle_lcd_mate_signals.py')
    with tempfile.TemporaryDirectory(prefix='lcd_routed_reload_') as tmp:
        tmp=Path(tmp)
        for suffix in ['.kicad_pcb','.kicad_pro']:
            shutil.copy2(stage/(NAME+suffix),tmp/(NAME+suffix))
        board=p.LoadBoard(str(tmp/(NAME+'.kicad_pcb')))
        audit=json.loads((stage/'routing_preservation_audit.json').read_text())
        copper=sorted(router.copper_key(t,p) for t in board.GetTracks())
        assert hashlib.sha256(json.dumps(copper,separators=(',',':')).encode()).hexdigest()==audit['canonical_copper_sha256']
        assert hashlib.sha256(json.dumps(fill_contract(board,p),separators=(',',':')).encode()).hexdigest()==audit['canonical_zone_fill_sha256']
    print(json.dumps({'reloaded_copper_preserved':True,'objects':len(copper)}))


def native_checks(stage,prefix='routing',check_parity=True):
    report=stage/(prefix+'_drc.json')
    run([CLI,'pcb','drc',*(['--schematic-parity'] if check_parity else []),'--all-track-errors','--severity-all','--format','json','--output',report,stage/(NAME+'.kicad_pcb')])
    d=json.loads(report.read_text());counts={k:len(d.get(k,[])) for k in ['violations','unconnected_items','schematic_parity']}
    assert not d.get('ignored_checks'),'Native DRC categories were ignored'
    if any(counts.values()):
        evidence=Path(tempfile.mkdtemp(prefix='stage_check_failure_',dir=ROOT/'tmp/lcd_mate_routing'))
        shutil.copy2(report,evidence/report.name)
        raise AssertionError('Native check gate failed: '+json.dumps(counts)+'; report '+str(evidence/report.name))
    return counts


def graph(path):
    root=ET.parse(path).getroot()
    return {n.attrib['name']:sorted((x.attrib['ref'],x.attrib['pin']) for x in n.findall('node')) for n in root.findall('./nets/net')}


def schematic_package_fields(text,replacements,reverse=False):
    """Edit only two exact fields in each authorized top-level symbol block."""
    by_ref={item['reference']:item for item in replacements}
    assert len(by_ref)==len(replacements) and set(by_ref)<={'R2','R3','R4','R7','R8','R9','R10','R16','R17','R21','R22','J4','J8','TP2'}
    depth=0;quoted=False;escaped=False;start=None;blocks=[]
    for i,ch in enumerate(text):
        if quoted:
            if escaped:escaped=False
            elif ch=='\\':escaped=True
            elif ch=='"':quoted=False
            continue
        if ch=='"':quoted=True
        elif ch=='(':
            depth+=1
            if depth==2:start=i
        elif ch==')':
            if depth==2 and start is not None and re.match(r'\(symbol\s',text[start:]):blocks.append((start,i+1))
            depth-=1
    assert depth==0 and not quoted,'Malformed schematic'
    changes=[];seen=set()
    for start,end in blocks:
        block=text[start:end];match=re.search(r'\(property\s+"Reference"\s+"([^"]+)"',block)
        if not match or match[1] not in by_ref:continue
        ref=match[1];assert ref not in seen;seen.add(ref);item=by_ref[ref]
        expected_value='BOOT SERVICE' if ref=='TP2' else 'NTC 103AT-2' if ref=='J4' else 'UART TX RX GND' if ref=='J8' else '22' if ref in ('R21','R22') else '4.7k' if ref=='R2' else '470' if ref=='R4' else '100k' if ref in ('R3','R16','R17') else '10k'
        assert item['value']==expected_value
        assert re.search(r'\(property\s+"Value"\s+"'+re.escape(expected_value)+'"',block),ref+' value changed'
        for field,key in [('Footprint','footprint'),('MPN','mpn')]:
            old,new=item['old_'+key],item[key]
            if reverse:old,new=new,old
            token='(property "'+field+'" "'+old+'"'
            assert block.count(token)==1,ref+' '+field+' source mismatch'
            block=block.replace(token,'(property "'+field+'" "'+new+'"',1)
        changes.append((start,end,block))
    assert seen==set(by_ref),'Missing schematic references: '+str(set(by_ref)-seen)
    for start,end,block in reversed(changes):text=text[:start]+block+text[end:]
    return text


def schematic_gpio_remap(text,reverse=False):
    """Move exactly the declared U1 label/wire pairs and NC markers."""
    schematic=module('lcd_profile_schematic',ROOT/'tools/build_simcircle_rev_b_schematic.py')
    original=(BASE/(NAME+'.kicad_sch')).read_text(encoding='utf-8')
    root=schematic.parse(original)
    instance=next(x for x in schematic.children(root,'symbol') if any(v[1:3]==['Reference','U1'] for v in schematic.children(x,'property')))
    at=schematic.child(instance,'at');assert float(at[3])==0
    library=next(x for x in schematic.children(schematic.child(root,'lib_symbols'),'symbol') if x[1]==schematic.child(instance,'lib_id')[1])
    pins={}
    for unit in schematic.children(library,'symbol'):
        for pin in schematic.children(unit,'pin'):
            number=schematic.child(pin,'number')[1];pos=schematic.child(pin,'at')
            pins[number]=(round(float(at[1])+float(pos[1]),5),round(float(at[2])-float(pos[2]),5))
    # Every affected top-level primitive has an existing unique UUID. Their
    # complete original blocks remain byte-identical outside these moves.
    blocks=[];depth=0;quoted=False;escaped=False;start=None
    for i,ch in enumerate(original):
        if quoted:
            if escaped:escaped=False
            elif ch=='\\':escaped=True
            elif ch=='"':quoted=False
            continue
        if ch=='"':quoted=True
        elif ch=='(':
            depth+=1
            if depth==2:start=i
        elif ch==')':
            if depth==2 and start is not None:
                block=original[start:i+1];node=schematic.parse(block)
                if node[0] in ['wire','global_label','no_connect']:blocks.append((block,node))
            depth-=1
    def xy(node,key='at'):return tuple(round(float(v),5) for v in schematic.child(node,key)[1:3])
    def coords(point):return ' '.join(schematic.num(v) for v in point)
    changes=[]
    for net,move in SIGNAL_MOVES.items():
        oldpin,newpin=pins[move['old_pad']],pins[move['pad']]
        choices=[]
        for block,node in blocks:
            if node[0]!='wire':continue
            pts=[tuple(round(float(v),5) for v in point[1:3]) for point in schematic.children(schematic.child(node,'pts'),'xy')]
            if oldpin in pts:choices.append((block,node,pts))
        assert len(choices)==1,(net,'wire count',len(choices));wire,_,pts=choices[0]
        oldlabel=next(point for point in pts if point!=oldpin)
        labels=[(block,node) for block,node in blocks if node[0]=='global_label' and node[1]==net and xy(node)==oldlabel]
        assert len(labels)==1,(net,'label count');label,lnode=labels[0]
        right=newpin[0]>float(at[1]);newlabel=(round(newpin[0]+(5.08 if right else -5.08),5),newpin[1])
        movedwire=wire.replace('(xy '+coords(oldpin)+')','(xy '+coords(newpin)+')').replace('(xy '+coords(oldlabel)+')','(xy '+coords(newlabel)+')')
        oldat=schematic.child(lnode,'at');newat='(at '+coords(newlabel)+' '+('0' if right else '180')+')'
        movedlabel=label.replace('(at '+' '.join(oldat[1:])+')',newat,1)
        movedlabel=movedlabel.replace('(justify right)','(justify '+('left' if right else 'right')+')',1)
        movedlabel=movedlabel.replace('(justify left)','(justify '+('left' if right else 'right')+')',1)
        changes.extend([(wire,movedwire),(label,movedlabel)])
    for oldpad,newpad in NC_MOVES:
        matches=[block for block,node in blocks if node[0]=='no_connect' and xy(node)==pins[oldpad]]
        assert len(matches)==1
        old=matches[0];new=old.replace('(at '+coords(pins[oldpad])+')','(at '+coords(pins[newpad])+')',1);changes.append((old,new))
    assert len(changes)==2*len(SIGNAL_MOVES)+len(NC_MOVES)
    for old,new in changes:
        before,after=(new,old) if reverse else (old,new)
        assert text.count(before)==1,'Missing or duplicate exact GPIO schematic primitive'
        text=text.replace(before,after,1)
    return text


def schematic_checks(stage):
    path=stage/(NAME+'.kicad_sch');before=path.read_text(encoding='utf-8')
    placement=json.loads((stage/'design.json').read_text())
    front=len(placement['front_fitted_references'])
    rear=sum(p['assembly_kind']=='SMT component' and p['side']=='Bottom' for p in placement['parts'])
    replacements={'UNROUTED sample; header position and stack height provisional':'ROUTED PROTOTYPE; header position and stack height provisional',
                  'UNROUTED SAMPLE. U1/U3/U4 require':'ROUTED PROTOTYPE. U1/U3/U4 require',
                  'SimCircle LCD Mate - rear components':'SimCircle LCD Mate - routed prototype',
                  '(rev "MATE SAMPLE")':'(rev "MATE ROUTED")',
                  '(date "2026-12-09")':'(date "2026-12-10")',
                  '69 SMT parts and USB on rear face.':f'{rear} SMT parts rear; {front} small front passives; USB rear.'}
    after=before
    for old,new in replacements.items():
        assert after.count(old)==1,'Unexpected schematic-note count: '+old
        after=after.replace(old,new)
    packages=json.loads((stage/'routing_preservation_audit.json').read_text()).get('authorized_same_value_package_replacements',[])
    links=json.loads((stage/'routing_preservation_audit.json').read_text()).get('authorized_button_links',[])
    after=schematic_package_fields(after,packages)
    after=schematic_gpio_remap(after)
    after=schematic_button_links(after,links)
    # The compact exposed BOOT land is a test point. Add its exact footprint
    # name to the symbol's selector in both embedded and project libraries.
    filter_before='(property "ki_fp_filters" "Pin* Test*"'
    filter_after='(property "ki_fp_filters" "Pin* Test* BOOT_ProbePad_D0.8mm"'
    assert after.count(filter_before)==1
    after=after.replace(filter_before,filter_after,1)
    library_path=stage/'SimCircleRevB.kicad_sym'
    library_before=library_path.read_text(encoding='utf-8')
    assert library_before.count(filter_before)==1
    library_path.write_text(library_before.replace(filter_before,filter_after,1),encoding='utf-8')
    path.write_text(after,encoding='utf-8')
    check=schematic_button_links(after.replace(filter_after,filter_before,1),links,reverse=True)
    check=schematic_gpio_remap(check,reverse=True)
    check=schematic_package_fields(check,packages,reverse=True)
    for old,new in replacements.items():check=check.replace(new,old)
    assert check==before,'Schematic changes exceeded status/assembly notes, authorized package fields, GPIO moves and exact button links'
    # ERC receives an independent project because it persists its own settings.
    with tempfile.TemporaryDirectory(prefix='lcd_routed_erc_') as tmp:
        tmp=Path(tmp)
        for name in [NAME+'.kicad_sch','SimCircleRevB.kicad_sym','sym-lib-table','fp-lib-table']:
            shutil.copy2(stage/name,tmp/name)
        shutil.copytree(stage/'SimCircle_RevB.pretty',tmp/'SimCircle_RevB.pretty')
        write(tmp/(NAME+'.kicad_pro'),{'erc':{'erc_exclusions':[],'rule_severities':{
            'single_global_label':'warning','four_way_junction':'warning','simulation_model_issue':'warning','footprint_filter':'warning'}}})
        run([CLI,'sch','erc','--format','json','--severity-all','--output',tmp/'schematic_erc.json',tmp/path.name])
        erc=json.loads((tmp/'schematic_erc.json').read_text())
        shutil.copy2(tmp/'schematic_erc.json',stage/'schematic_erc.json')
        assert not erc.get('ignored_checks') and not any(x.get('violations') for x in erc.get('sheets',[])),'ERC is not clean; inspect '+str(stage/'schematic_erc.json')
        run([CLI,'sch','export','netlist','--format','kicadxml','--output',stage/(NAME+'.net'),tmp/path.name])
    assert graph(stage/(NAME+'.net'))==graph_with_links(remapped_graph(graph(BASE/(NAME+'.net'))),links),'Schematic graph differs from the declared GPIO map and button links'
    write(stage/'schematic_change_audit.json',{'only_declared_schematic_changes':True,
          'test_point_footprint_filter_added':'BOOT_ProbePad_D0.8mm (embedded and project symbol library; electrical pins unchanged)',
          'authorized_same_value_package_replacements':packages,'native_graph_matches_exact_LCD_MATE_remap':True,
          'authorized_button_links':links,
          'authorized_LCD_MATE_gpio_remap':json.loads((stage/'routing_preservation_audit.json').read_text())['authorized_LCD_MATE_gpio_remap'],
          'source_schematic_sha256':sha(BASE/path.name),'staged_schematic_sha256':sha(path),'ERC_violations':0})


def readme(stage):
    (stage/'README_FIRMWARE.md').write_text('''# LCD-mate firmware profile

Build the existing SimCircle application with both `SIMCIRCLE_REV_B=1` and
`SIMCIRCLE_LCD_MATE=1`. U2 remains rear-mounted at native KiCad 0 degrees.
The routed LCD profile uses RST GPIO9, CS GPIO8, DC GPIO7, MOSI GPIO4 and SCK GPIO2.
Charger EN1/EN2 use GPIO36/GPIO37 with the existing 100k external pulldowns.
I2C SDA/SCL use GPIO33/GPIO34 with the existing external pull-ups.
GPIO_PIN_SUMMARY
Earlier wired/RevB profiles retain their original GPIO assignments. Use firmware
built from the matching routed profile; the earlier LCD placement binary differs.
The LCD-mate IMU mapping is swap=true, flipX=false, flipY=true; its flat calibration
expects the display facing upward. Verify all four tilt directions on hardware.

From the surrounding repository, the compile-only helper is:

```powershell
.\\build-lcd-mate-firmware.ps1 -Sketch Gravity_Sand
.\\build-lcd-mate-firmware.ps1 -Sketch MPU_Visualizer
```

Use the 4 MB flash / 2 MB QSPI PSRAM configuration for ESP32-S3FH4R2.
Both applications were freshly compiled with the routed GPIO profile; see
`reference/firmware_routed_validation.json` for source/build hashes and tests.
FIRMWARE_BUILD_SUMMARY
Build success does not measure runtime heap, DMA buffers or PSRAM initialization.
This staging step does not compile or flash firmware; no hardware was flashed.

Saved LCD mapping uses `gravity-mate`; raw ICM calibration uses `motion-mate`.
The default prototype and older Rev B profiles are separate. Native USB uses
the ESP32 hardware; no external USB/serial bridge is fitted. The charger GPIOs
still leave the total USB input limit at 100 mA until a power-source policy exists.

TP1 EN, TP2 BOOT (marked B) and TP3 GND are flat rear service contacts. ROM programming
requires holding the remote POWER switch because the ROM does not assert the
application's power latch. There are no onboard BOOT/RESET switches.

Application sources and firmware images are not part of this PCB package.
Actual display, IMU orientation, memory, button, latch, USB and charging operation
must be verified on the assembled prototype.
''',encoding='utf-8')
    (stage/'README.md').write_text('''# SimCircle LCD mate routed prototype

**ROUTED PROTOTYPE.** Native routing, schematic-parity and electrical-rule checks
passed for this staged board. Physical mating and operation have not been tested.
This staging step does not export Gerbers or constitute a fabrication release.

Open `simcircle_lcd_mate.kicad_pro` with its matching board, schematic and local
libraries. The measured outline is 37 mm wide and 45.5 mm tall: a 37 mm circular
body with a 23 mm-wide lower extension. Copper remains two layers, nominal 1.6 mm
finished thickness. ASSEMBLY_SIDE_SUMMARY
Front components, through-hole tails and solder occupy part of the LCD gap.

The circuit retains the existing LCD-mate component values. The listed U1 signal
assignments change only in the matching LCD_MATE firmware profile. LCD signals
follow the fixed header order; upper pins provide shorter I2C and charger routes.
Exact affected pads are listed in `design.json`. The button crossover links
below split only the stated button nets. Legacy wired and RevB profiles remain unchanged.
GPIO_PIN_SUMMARY
Authorized same-value package replacements and added links are listed below;
all other component identities are preserved. This revision changes placement and copper
routing. Exact component and copper contracts are recorded in the audit.

PACKAGE_REPLACEMENT_SUMMARY

BUTTON_LINK_SUMMARY

USB exits at the top with approximately 2.45 mm body overhang. The three remote
button pairs remain at the lower left in the LCD front view. J5 POWER connects
GATE to system GND; J6 GAME1 and J7 GAME2 connect their GPIO inputs to system GND.
Each pair uses red pad 1 and black pad 2. Raw cell negative CELL_N is separate
from system GND; do not bridge the protection circuit. J1 is the raw cell input,
J4 the cell-mounted insulated 103AT-2 temperature sensor, and J8 the UART pads.
TP2 is a rear exposed 0.80 mm BOOT probe pad with no hole, paste or fitted part.
The rear `B` legend means BOOT and identifies TP2.
BAT/NTC/TX/RX/G silkscreen follows their updated connector positions. The rear
B/EN/GND service legends follow TP2/TP1/TP3; the LCD header's front GND label
stays in place. UART_SERVICE_SUMMARY

J3 retains seven 1.10 mm plated holes at 2.54 mm pitch. Front-view order is
RST, CS, DC, MOSI, SCK, GND, VCC. VCC is the switched module supply, not regulated
3.3 V; retain the purchased 3–5 V display module. Absolute header location comes
from the user's dummy-pin model and requires a real mating check. The conceptual
2.5 mm PCB-face gap also needs verification against pins, plastic, solder and
mechanical tolerances. Provide enclosure/spacer support for display and cable
loads rather than relying on the electrical header alone.

Charging is unchanged: approximately 100 mA into the 500 mAh 1S cell, subject to
input and temperature limits. Firmware still defaults to a 100 mA total USB
input limit. The charger prioritizes the system load, so available battery-charge
current falls as that load increases; the battery can still discharge while USB
is connected. Running charge current is not guaranteed. Charging while operating
is not qualified. See the [component and power review](reference/component_and_power_review.md),
a snapshot of `hardware/pcb/simcircle_power_review.md` in the repository. Its local
links open this package's BOM and a read-only `BoardConfig.h` source snapshot;
original and packaged hashes are recorded in `reference/portable_source_manifest.json`.
The 25C battery marking is a discharge rating; the pack's permitted charging rate
remains unconfirmed.
The regulator's 0.6 A design allowance is not a guaranteed system current rating.
Battery protection is approximately 1.1 A nominal, subject to copper, FET and
temperature effects; 0.6 A at 3.3 V plus the LCD can approach that limit at low
battery voltage. Measure startup, low-battery behavior, operating current and
temperatures before treating this as a working product.

All 28 filled, planarized, copper-capped thermal holes beneath U1/U3/U4 remain.
Confirm the fabricator's process, stencil/reflow and hidden-joint inspection.
Review actual copper current capacity, ground return paths, USB signal quality,
protection trip behavior and the enclosed thermal environment. Native DRC does
not qualify those properties. No indicator LEDs or onboard user buttons are
fitted; D1 is a functional diode and the purchased LCD retains its backlight.

Use the LCD-mate firmware profile described in `README_FIRMWARE.md`. U2 remains
on B.Cu at native 0 degrees. This staging step does not flash hardware or retest
firmware operation. Flash, PSRAM, sensor orientation, display, button, latch,
USB and charging behavior still require the assembled prototype.

`design.json` and `bom.csv` use native board positions relative to the stated
origin, with Y increasing downward. The native placement CSVs use KiCad's own
export convention; their rotations are not an assembly-vendor transform. Check
the assembler's bottom-side rotation convention before ordering assembly.
`routing_drc.json`, `schematic_erc.json`, `routing_preservation_audit.json` and
`stage_manifest.json` record the exact staged sources and checks. Old placement
previews, reports and assembly CAD are not represented as current validation.
''',encoding='utf-8')
    pin_text='\n| Signal | Routed GPIO | U1 pad |\n|---|---:|---:|\n'+'\n'.join(
        '| '+net+' | '+str(row['gpio'])+' | '+row['pad']+' |' for net,row in SIGNAL_MOVES.items())+'\n'
    for name in ['README.md','README_FIRMWARE.md']:
        path=stage/name;path.write_text(path.read_text(encoding='utf-8').replace('GPIO_PIN_SUMMARY',pin_text),encoding='utf-8')
    design=json.loads((stage/'design.json').read_text())
    links=design.get('authorized_button_links',[])
    link_text=('R29 and R30 are fitted zero-ohm crossover links, not user-operated jumpers. '
        'J6 remains the primary GAME1 button and J7 the secondary GAME2 button. '
        'Their pad-1 nets GAME1_BUTTON/GAME2_BUTTON connect through the links to the original GPIO10/GPIO11 inputs. '
        'The front passives add a second assembly-side operation; they can be hand fitted for prototypes. '
        'Front fitted references: '+', '.join(sorted(design['front_fitted_references'],key=lambda ref:int(ref[1:])))+'.\n\n'+
        '\n'.join('- '+r['reference']+': '+r['mpn']+', '+r['footprint'].split(':')[-1]+'. [Part dimensions]('+r['datasheet']+').' for r in links)) if links else 'No additional button crossover parts.'
    project_readme=stage/'README.md'
    project_readme.write_text(project_readme.read_text(encoding='utf-8').replace('ASSEMBLY_SIDE_SUMMARY',design['placement_summary']).replace('BUTTON_LINK_SUMMARY',link_text),encoding='utf-8')
    builds=json.loads((stage/'reference/firmware_routed_validation.json').read_text())['applications']
    app=builds['Gravity_Sand'];diagnostic=builds['MPU_Visualizer']
    build_text=(f"Gravity_Sand uses {app['flash_bytes']:,} bytes of its {app['app_partition_bytes']:,}-byte app slot. "
        f"Its internal DRAM linker margin is {app['dram0_linker_margin_bytes']:,} bytes "
        f"({app['dram0_used_and_reserved_bytes']:,}/{app['dram0_region_bytes']:,} used/reserved). "
        "That is a static linker limit, not a measurement of runtime free heap. "
        f"MPU_Visualizer uses {diagnostic['flash_bytes']:,} bytes flash and "
        f"{diagnostic['Arduino_reported_static_RAM_bytes']:,} bytes reported static RAM.")
    firmware_readme=stage/'README_FIRMWARE.md'
    firmware_readme.write_text(firmware_readme.read_text(encoding='utf-8').replace('FIRMWARE_BUILD_SUMMARY',build_text),encoding='utf-8')
    packages=json.loads((stage/'routing_preservation_audit.json').read_text()).get('authorized_same_value_package_replacements',[])
    package_text='\n'.join('- '+x['reference']+': '+x['value']+'; '+(x['old_footprint'].split(':')[-1]+' to '+x['footprint'].split(':')[-1] if x['old_footprint']!=x['footprint'] else x['footprint'].split(':')[-1]+' retained')+('; MPN '+x['mpn'] if x['mpn'] else '; no fitted component')+('; mounted on front' if x.get('side')=='Top' else '')+'.' for x in packages) or 'No package replacements were required.'
    readme_path=stage/'README.md';readme_path.write_text(readme_path.read_text(encoding='utf-8').replace('PACKAGE_REPLACEMENT_SUMMARY',package_text),encoding='utf-8')
    uart_package=next((x for x in packages if x['reference']=='J8'),None)
    uart_text=('J8 provides three rear-facing 0.80 mm exposed UART probe/solder lands at 1.27 mm pitch, with no drill holes, paste apertures or fitted connector. J5-J7 remain through-hole remote-button wire pairs; J3 remains the seven-hole 2.54 mm LCD interface.' if uart_package and uart_package['footprint']=='SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD' else 'The compact J8 UART wire pads use 1.27 mm spacing, 0.60 mm plated holes and 1.10 mm copper lands; they are service solder pads, with no fitted connector included in the assembly BOM.' if uart_package else 'J8 retains its original 2.54 mm UART service-pad spacing; no fitted connector is included in the assembly BOM.')
    readme_path.write_text(readme_path.read_text(encoding='utf-8').replace('UART_SERVICE_SUMMARY',uart_text),encoding='utf-8')
    if any(x['reference']=='J4' and x['footprint']=='SimCircle_RevB:NTC_WirePads_1x2_P1.50_D0.60' for x in packages):
        with readme_path.open('a',encoding='utf-8') as f:
            f.write('\nJ4 uses two 0.60 mm finished plated holes at 1.50 mm pitch for thin thermistor wires. Pad 1 is BAT_TS and pad 2 is system GND. This compact pad pair has no fitted connector; confirm wire/lead fit. The three user-button pad pairs retain their original holes and spacing.\n')
    if any(x['reference']=='J4' and x['footprint']=='SimCircle_RevB:NTC_WirePads_1x2_P1.50_SMD' for x in packages):
        with readme_path.open('a',encoding='utf-8') as f:
            f.write('\nJ4 provides two rear 1.20 mm round solder lands at 1.50 mm pitch for thin insulated thermistor wires, with no holes, paste or fitted connector. Pad 1 is BAT_TS and pad 2 is system GND. Provide wire strain relief. The three user-button pad pairs retain their original through-holes and spacing.\n')
    (stage/'FABRICATION_NOTES.txt').write_text('ROUTED PROTOTYPE - ENGINEERING VALIDATION PENDING\n\nNative clean DRC/parity/ERC are required by this staging tool.\nNo Gerbers are exported by staging. Two copper layers. '+design['placement_summary']+'\nRetain 28 filled, planarized, copper-capped thermal holes.\nPhysical LCD/header/USB fit, assembly process, battery protection, startup, USB and thermal behavior require prototype verification.\n',encoding='utf-8')
    if (stage/'fabrication/export_manifest.json').exists():
        text=readme_path.read_text(encoding='utf-8').replace(
            'This staging step does not export Gerbers or constitute a fabrication release.',
            'Prototype Gerbers and drills are included in `fabrication/`. Review its process notes before ordering; this board has not been built or qualified.')
        text+='\nProject outputs:\n\n- [Board sample](preview/sample_board.png) and [copper routing](preview/copper_routing.png).\n- [Schematic SVG](schematic_preview/simcircle_lcd_mate.svg).\n- [LCD sandwich STEP](mechanical/simcircle_sandwich.step).\n- [Gerber/drill ZIP](fabrication/simcircle_lcd_mate_prototype_fabrication.zip) and [fabrication requirements](fabrication/FABRICATION_README.txt).\n- [Layout and model checks](reference/layout_review/README.md).\n- Power, USB and return-path review: `reference/power_layout_review/`.\n'
        readme_path.write_text(text,encoding='utf-8')
        (stage/'FABRICATION_NOTES.txt').write_text('ROUTED PROTOTYPE - HARDWARE QUALIFICATION PENDING\n\nGerbers and drills: fabrication/simcircle_lcd_mate_prototype_fabrication.zip\nComplete process requirements: fabrication/FABRICATION_README.txt\nSelective thermal-hole fill/cap locations: fabrication/thermal_hole_schedule.csv\n\nTwo copper layers, nominal 1.6 mm, intended 35 um copper per side and ENIG; minimum 20 um plated-hole barrel copper is the DC calculation basis.\n'+design['placement_summary']+'\nRetain 28 filled, planarized, copper-capped thermal holes. Tenting alone is insufficient.\nPhysical LCD/header/USB fit, assembly process, battery protection, startup, charging and thermal behavior require prototype verification.\n',encoding='utf-8')
    assert not re.search(r'\b[A-Z_]+_SUMMARY\b|PACKAGE_RE\d',readme_path.read_text()),'Unexpanded documentation placeholder'


def stage(board,placements,output,skip_preview=False):
    assert board.is_file() and placements.is_file()
    assert not output.exists(),'Use a new output project directory'
    assert not output.is_relative_to(BASE.resolve()),'Never overwrite the published placement project'
    project=board.with_suffix('.kicad_pro')
    source_files=[board,placements,POWER_REVIEW,FIRMWARE_CONFIG,FIRMWARE_VALIDATION,BASE/'design.json',BASE/(NAME+'.kicad_pcb'),BASE/(NAME+'.kicad_pro'),BASE/(NAME+'.kicad_sch'),BASE/(NAME+'.net')]
    if project.exists():source_files.append(project)
    source_files.extend(uart for uart in [COMPACT_UART,PROBE_UART,PROBE_BOOT,COMPACT_NTC,SMD_NTC] if uart.exists())
    if APPROVED_REPLACEMENTS.exists():source_files.append(APPROVED_REPLACEMENTS)
    protected={str(x):sha(x) for x in source_files}
    with tempfile.TemporaryDirectory(prefix='simcircle_lcd_routed_stage_') as tmp:
        work=Path(tmp)/'project';copy_core(work,board)
        run([KPY,Path(__file__),'--native-stage',work,placements])
        run([KPY,Path(__file__),'--native-verify',work])
        # Repair only the explicitly tracked labels first. Copper/fill/land
        # identity with the input is proven above, so no routing finding can be
        # hidden by this step. The copied schematic still needs package sync.
        preflight=native_checks(work,'input',check_parity=False)
        schematic_checks(work)
        bom=module('lcd_routed_bom',ROOT/'tools/stage_simcircle_36mm_remote.py')
        design=json.loads((work/'design.json').read_text());bom.write_boms(work,design,expected_fitted=70+len(design.get('authorized_button_links',[])))
        checks=native_checks(work)
        fitted_count=sum(p['assembly_kind'] in ('SMT component','THT component') for p in design['parts'])
        smt_count=sum(p['assembly_kind']=='SMT component' for p in design['parts'])
        for name,extra,expected in [('native_positions.csv',[],fitted_count),('native_smt_positions.csv',['--smd-only'],smt_count)]:
            run([CLI,'pcb','export','pos','--format','csv','--units','mm','--side','both','--use-drill-file-origin','--exclude-dnp',*extra,'--output',work/name,work/(NAME+'.kicad_pcb')])
            with (work/name).open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
            assert len(rows)==expected,(name,len(rows),expected)
        shutil.copy2(placements,work/'reference/routing_placement_input.json')
        readme(work)
        if not skip_preview:run([sys.executable,ROOT/'tools/render_simcircle_lcd_routed.py','--project',work,'--output',work/'preview'])
        assert all(sha(path)==digest for path,digest in protected.items()),'A source changed while staging'
        manifest={'status':STATUS,'source_sha256':protected,'input_native_checks':preflight,'final_native_checks':checks,
                  'input_schematic_parity_checked':False,'final_schematic_parity_checked':True,
                  'electrical_rules_violations':0,'board_sha256':sha(work/(NAME+'.kicad_pcb')),
                  'schematic_sha256':sha(work/(NAME+'.kicad_sch')),'design_sha256':sha(work/'design.json'),
                  'firmware_config_snapshot_sha256':sha(work/'reference/firmware_sources/BoardConfig.h'),
                  'original_sources_unchanged':True,'Gerbers_exported':False,'preview_generated':not skip_preview,
                  'limits':['Physical mating and runtime untested','Battery/USB/current/thermal and fabrication process qualification pending']}
        write(work/'stage_manifest.json',manifest)
        # Native lock/cache files are not deliverables.
        shutil.copytree(work,output,ignore=shutil.ignore_patterns('*.lck','*.kicad_prl','*-backups','*.bak'))
    print(json.dumps({'output':str(output),'status':STATUS,'native_checks':checks,'board_sha256':manifest['board_sha256']}))


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--native-stage':native_stage(Path(sys.argv[2]),Path(sys.argv[3]))
    elif len(sys.argv)>1 and sys.argv[1]=='--native-verify':native_verify(Path(sys.argv[2]))
    else:
        ap=argparse.ArgumentParser(description=__doc__)
        ap.add_argument('--board',type=Path,required=True);ap.add_argument('--placements',type=Path,required=True)
        ap.add_argument('--output',type=Path,required=True);ap.add_argument('--skip-preview',action='store_true')
        a=ap.parse_args();stage(a.board.resolve(),a.placements.resolve(),a.output.resolve(),a.skip_preview)

