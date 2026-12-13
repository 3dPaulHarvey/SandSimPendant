"""Build the JLC revision schematic/BOM without changing the source project.

Preserves existing component UUIDs, GPIO assignments and most schematic artwork.
New power symbols and their local labelled wires are regenerated from explicit pins.
"""
from __future__ import annotations
from pathlib import Path
import collections, copy, csv, hashlib, json, math, re, shutil, subprocess, sys, uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'hardware/pcb/simcircle_lcd_mate_routed'
NAME = 'simcircle_jlc_rev1'
CLI = Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
sys.path.insert(0, str(ROOT / 'tools'))
import build_simcircle_rev_b_schematic as s

def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

def top_blocks(text):
    depth = 0; quoted = False; escaped = False; start = None; result = []
    for i,c in enumerate(text):
        if quoted:
            if escaped: escaped = False
            elif c == '\\': escaped = True
            elif c == '"': quoted = False
            continue
        if c == '"': quoted = True
        elif c == '(':
            depth += 1
            if depth == 2: start = i
        elif c == ')':
            if depth == 2: result.append(text[start:i+1])
            depth -= 1
    assert depth == 0
    return result

def ref_of(node):
    return next((p[2] for p in s.children(node,'property') if p[1]=='Reference'), None)

def pt(node):
    return tuple(round(float(v),5) for v in node[1:3])

def prop_replace(raw, name, value):
    node = s.parse(raw)
    props = [p for p in s.children(node,'property') if p[1] == name]
    if props:
        old = s.q(props[0][2])
        pattern = r'(\(property\s+' + re.escape(s.q(name)) + r'\s+)' + re.escape(old)
        raw, count = re.subn(pattern, lambda m:m.group(1)+s.q(value), raw, count=1)
        assert count == 1
        return raw
    at = s.child(node,'at')
    insertion = s.prop(name,value,float(at[1]),float(at[2]),True)
    at_end = raw.rfind(')')
    return raw[:at_end] + '\n' + insertion + '\n' + raw[at_end:]

def uid(key):
    return str(uuid.uuid5(uuid.UUID(ROOT_UUID), 'jlc-rev1:' + key))

SOURCE_TEXT = (SOURCE/'simcircle_lcd_mate.kicad_sch').read_text(encoding='utf-8')
SOURCE_ROOT = s.parse(SOURCE_TEXT)
ROOT_UUID = s.child(SOURCE_ROOT,'uuid')[1]
SOURCE_PARTS = json.loads((SOURCE/'design.json').read_text(encoding='utf-8'))

def make_design():
    design = copy.deepcopy(SOURCE_PARTS)
    catalog_root = ROOT/'hardware/pcb/cost_optimization'
    rows = json.loads((catalog_root/'candidate_bom.json').read_text(encoding='utf-8'))['rows']
    for row in rows:
        if row.get('evidence'):
            ev = json.loads((catalog_root/row['evidence']).read_text(encoding='utf-8'))
            info = ev.get('info', {})
            row['datasheet'] = (ev.get('datasheet_url') or info.get('dataManualOfficialLink')
                                or info.get('dataManualUrl') or '')
    selected = {ref:row for row in rows for ref in row['refs']}
    for ref,code in [('U5','C15999')]:
        ev = json.loads((ROOT/f'hardware/pcb/cost_optimization/controller/evidence/{code}.json').read_text(encoding='utf-8'))
        selected[ref] = {'code':code,'mpn':ev['mpn'],'manufacturer':ev['manufacturer'],'package':ev['package'],
            'source':ev['url'],'datasheet':ev['datasheet_url'],'library_type':ev['library_type'],
            'notes':'Retained original part to preserve qualified-footprint/mechanical routing basis; physical operation remains prototype validation.',
            'prices': {str(n):next(x['unit_price'] for x in ev['price_tiers_usd'] if x['minimum_quantity']<=n and (x['maximum_quantity']<0 or n<=x['maximum_quantity'])) for n in [5,10,25,50]}}
    ev=json.loads((OUT/'review/catalog/C5143397.json').read_text(encoding='utf-8'))
    info=ev['info']
    selected['J2']={'code':'C5143397','mpn':info['componentModelEn'],'manufacturer':info['componentBrandEn'],
        'package':info['componentSpecificationEn'],'source':ev['part_page'],'datasheet':'https://gct.co/files/drawings/usb4110.pdf',
        'library_type':info['componentLibraryType'],'prices':ev['prices_at_quantity'],
        'notes':'All-SMT top-mount USB-C, including four shell anchors; replaces USB4085 component-PTH ring conflict. Two 0.65mm NPTH locator holes. New top-exit placement must keep all shell pads inside outline; smaller overhang is required.'}
    ev=json.loads((OUT/'review/catalog/C25905.json').read_text(encoding='utf-8'));info=ev['info']
    for ref in ['R23','R24']:
        selected[ref]={'code':'C25905','mpn':info['componentModelEn'],'manufacturer':info['componentBrandEn'],
            'package':info['componentSpecificationEn'],'source':ev['part_page'],'datasheet':info['dataManualUrl'],
            'library_type':info['componentLibraryType'],'prices':ev['prices_at_quantity'],
            'notes':'5.1k 1% 62.5mW 0402 CC pull-down; same nominal resistance/tolerance, smaller footprint for USB fit.'}
    ev=json.loads((OUT/'review/catalog/C852906.json').read_text(encoding='utf-8'));info=ev['info']
    selected['R15']={'code':'C852906','mpn':info['componentModelEn'],'manufacturer':info['componentBrandEn'],
        'package':info['componentSpecificationEn'],'source':ev['part_page'],
        'datasheet':'https://yageogroup.com/component-documentation/download/specsheet/RT0402BRD0771K5L',
        'library_type':info['componentLibraryType'],'prices':ev['prices_at_quantity'],
        'notes':'Exact 71.5k 0.1% 25ppm timer resistance retained in 0402, 62.5mW 50V, to shorten TMR routing beside U3.'}
    selected['C26']=copy.deepcopy(selected['C3'])
    selected['C26']['refs']=['C26'];selected['C26']['quantity_per_board']=1
    selected['C26']['notes']='100nF 16V X7R 10% 0402, shared with other bypass parts. Replaces 50V 0603 capacitor on 5V-only VBUS; no USB PD high-voltage mode is present.'
    old = {p['ref']:p for p in design['parts']}
    design['parts'] = [p for p in design['parts'] if p['ref'] not in ['C19','C24']]
    for ref,base,value,pins in [('R31','C19','56k',{'1':'3V3','2':'REG_FB'}),('R32','C24','10k',{'1':'REG_FB','2':'GND'})]:
        part = copy.deepcopy(old[base])
        part.update(ref=ref, value=value, footprint='Resistor_SMD:R_0603_1608Metric', pins=pins,
            schematic_path='/'+ROOT_UUID+'/'+uid('symbol:'+ref), block='REGULATOR', side='Bottom')
        design['parts'].append(part)
    byref = {p['ref']:p for p in design['parts']}
    for part in design['parts']:
        ref = part['ref']
        if ref not in selected: continue
        row = selected[ref]
        part.update(mpn=row['mpn'], jlc_code=row['code'], manufacturer=row.get('manufacturer',''),
            sourcing_url=row.get('source','https://jlcpcb.com/partdetail/'+row['code']),
            sourcing_notes=row.get('notes',''), catalog_package=row['package'],
            library_type=row.get('library_type',''), side='Bottom')
        if row.get('datasheet'): part['datasheet']=row['datasheet']
        if ref.startswith('U') or ref in ['Q4','Q5','D1','J2']: part['value']=row['mpn']
    byref['U4'].update(footprint='SimCircle_JLC:TPS63802_DLA10',pins={
        '1':'SYS_SW','2':'GND','3':'GND','4':'REG_FB','5':None,
        '6':'3V3','7':'SW_L2','8':'GND','9':'SW_L1','10':'SYS_SW'},
        datasheet='https://www.ti.com/lit/ds/symlink/tps63802.pdf')
    byref['U2']['datasheet']='https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000451-icm-42670-p.pdf'
    byref['U1']['footprint']='SimCircle_JLC:ESP32S3_QFN56_7x7_TentedThermal'
    byref['U3']['footprint']='SimCircle_JLC:BQ24074_RGT16_TentedThermal'
    byref['J2'].update(footprint='SimCircle_JLC:USB_C_GCT_USB4110_JLC_NPTH020',assembly_kind='SMT component')
    for ref in ['R15','R23','R24']:byref[ref]['footprint']='Resistor_SMD:R_0402_1005Metric'
    byref['C26'].update(footprint='Capacitor_SMD:C_0402_1005Metric',value='100nF 16V X7R')
    byref['L1'].update(footprint='SimCircle_JLC:Murata_DFE201612E',value='0.47uH')
    for ref,gate,source in [('Q4','FET_DOUT','CELL_N'),('Q5','FET_COUT','SENSE_IN')]:
        byref[ref].update(footprint='SimCircle_JLC:CSD13202Q2_2x2',pins={
            '1':'FET_MID','2':'FET_MID','3':gate,'4':source,'5':'FET_MID','6':'FET_MID','7':source,'8':'FET_MID'},
            datasheet='https://www.ti.com/lit/ds/symlink/csd13202q2.pdf')
    for ref in ['R25','R26']: byref[ref].update(value='15mohm 1% 3W',footprint='SimCircle_JLC:HoLLR2512_3W')
    for ref in ['C22','C23']: byref[ref]['value']='22uF 25V X5R'
    byref['R13']['value']='8.66k 1%'
    for ref in ['Q2','Q3']: byref[ref]['value']='MMBT3904'
    design.update(revision='JLC REV1 ENGINEERING PROTOTYPE',status='SCHEMATIC IMPLEMENTED; PCB INTEGRATION IN PROGRESS',
        front_fitted_references=[],placement_summary='All factory fitted parts target rear/component face; root integration assigns final positions.',
        thermal_process='U1/U3 ordinary plated through thermal holes with mask islands/tenting and segmented paste; no resin fill/copper cap. Manufacturer process and prototype thermal/voiding qualification remain required.',
        net_changes={'removed':['VINA'],'added':['REG_FB'],'enable':'U4 EN tied SYS_SW; no separate 3V3_EN net exists in original design.',
            'converter_mode':'MODE GND enables auto PFM/PWM, reducing light-load consumption.'})
    design['cell']['nominal_charge_mA']=890/8.66
    design['cell']['charge_setting_notes']='R13 8.66k 1% gives about102.8mA nominal; default total USB input limit remains100mA.'
    design.pop('authorized_button_links',None)
    design['button_links']=[{'reference':ref,'pins':byref[ref]['pins'],'side':'Bottom','function':'internal crossover; remote buttons remain J6/J7'} for ref in ['R29','R30']]
    write_json(OUT/'design.json',design)
    write_json(OUT/'selected_parts_by_reference.json',selected)
    return design, selected

def build_schematic(design):
    raws=top_blocks(SOURCE_TEXT); nodes=[s.parse(x) for x in raws]
    instances={ref_of(n):i for i,n in enumerate(nodes) if n[0]=='symbol' and s.child(n,'lib_id')}
    lib_index=next(i for i,n in enumerate(nodes) if n[0]=='lib_symbols')
    libraws=top_blocks(raws[lib_index]); libnodes={s.parse(x)[1]:s.parse(x) for x in libraws}
    libraries={s.parse(x)[1]:x for x in libraws}
    for key,raw in libraries.items():
        raw=raw.replace('"Choke_* *Coil* Inductor_* L_* XFL4020"','"Choke_* *Coil* Inductor_* L_* XFL4020 Murata_DFE201612E"')
        raw=raw.replace('"R_* WSL2512_18_7m_40m"','"R_* WSL2512_18_7m_40m HoLLR2512_3W"')
        libraries[key]=raw
    removed=set(); symbol_positions={}; symbol_uuids={}
    replacements={'U4','Q4','Q5'}; deleted={'C19','C24'}
    wires={i:[pt(v) for v in s.children(s.child(n,'pts'),'xy')] for i,n in enumerate(nodes) if n[0]=='wire'}
    for ref in replacements|deleted:
        ix=instances[ref]; inst=nodes[ix]; removed.add(ix)
        at=s.child(inst,'at'); x,y,angle=map(float,at[1:4]); assert angle==0
        symbol_positions[ref]=(x,y);symbol_uuids[ref]=s.child(inst,'uuid')[1]
        pins=s.symbol_pins(libraries[s.child(inst,'lib_id')[1]])
        visited={(round(x+p['x'],5),round(y-p['y'],5)) for p in pins.values()}
        changed=True
        while changed:
            changed=False
            for wi,coords in wires.items():
                if any(p in visited for p in coords):
                    removed.add(wi)
                    for p in coords:
                        if p not in visited:visited.add(p);changed=True
        for i,n in enumerate(nodes):
            if n[0] in ['global_label','no_connect','junction'] and pt(s.child(n,'at')) in visited: removed.add(i)
    byref={p['ref']:p for p in design['parts']}
    old_nodes_byref={ref:nodes[ix] for ref,ix in instances.items()}
    # Replace only source component properties when its physical pin layout is unchanged.
    for ref,part in byref.items():
        if ref not in instances or ref in replacements: continue
        i=instances[ref];raw=raws[i]
        for name,val in [('Value',part['value']),('MPN',part.get('mpn','')),('Footprint',part['footprint'])]: raw=prop_replace(raw,name,val)
        if part.get('jlc_code'): raw=prop_replace(raw,'LCSC',part['jlc_code'])
        if part.get('datasheet'): raw=prop_replace(raw,'Datasheet',part['datasheet'])
        raws[i]=raw
        part['schematic_path']='/'+ROOT_UUID+'/'+s.child(old_nodes_byref[ref],'uuid')[1]
    new_defs={}
    for ref in replacements:
        part=byref[ref]
        if ref=='U4':
            names={'1':'EN','2':'MODE','3':'AGND','4':'FB','5':'PG','6':'VOUT','7':'L2','8':'GND','9':'L1','10':'VIN'}
            kinds={'1':'input','2':'input','3':'power_in','4':'input','5':'open_collector','6':'power_out','7':'passive','8':'power_in','9':'passive','10':'power_in'}
        else:
            names={str(i):('G' if i==3 else 'S' if i in [4,7] else 'D') + ('_THERMAL' if i in [7,8] else '') for i in range(1,9)}
            kinds={str(i):('input' if i==3 else 'passive') for i in range(1,9)}
        definition,_,_=s.rectangle_symbol(ref,[(pin,names[pin],kinds[pin]) for pin in part['pins']],re.sub(r'\d','',ref))
        definition=definition.replace('"SimCircle:'+ref+'"','"SimCircleRevB:SimCircle_'+ref+'"').replace('"'+ref+'_','"SimCircle_'+ref+'_')
        new_defs['SimCircleRevB:SimCircle_'+ref]=definition
    for key,value in new_defs.items():libraries[key]=value
    emitted=[]
    for ref in ['U4','Q4','Q5','R31','R32']:
        part=byref[ref]
        if ref in replacements:
            x,y=symbol_positions[ref]; syid=symbol_uuids[ref]; libid='SimCircleRevB:SimCircle_'+ref
        else:
            x,y=symbol_positions['C19' if ref=='R31' else 'C24'];syid=uid('symbol:'+ref)
            libid=s.child(old_nodes_byref['R28'],'lib_id')[1]
        part['schematic_path']='/'+ROOT_UUID+'/'+syid
        pin_defs=s.symbol_pins(libraries[libid])
        ytop=y-max(p['y'] for p in pin_defs.values())-7.62
        body=[f'(symbol (lib_id {s.q(libid)}) (at {s.num(x)} {s.num(y)} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {s.q(syid)})',
            s.prop('Reference',ref,x+3.81,ytop,size=1.2),s.prop('Value',part['value'],x+3.81,ytop+2.54,size=.95),
            s.prop('Footprint',part['footprint'],x,y,True),s.prop('Datasheet',part.get('datasheet',''),x,y,True),
            s.prop('MPN',part['mpn'],x,y,True),s.prop('LCSC',part['jlc_code'],x,y,True),s.prop('Block',part['block'],x,y,True)]
        body.extend(f'(pin {s.q(pin)} (uuid {s.q(uid(ref+":pin:"+pin))}))' for pin in pin_defs)
        body.append(f'(instances (project {s.q(NAME)} (path {s.q("/"+ROOT_UUID)} (reference {s.q(ref)}) (unit 1)))))')
        emitted.append('\n'.join(body))
        for pin,pd in pin_defs.items():
            xx,yy=x+pd['x'],y-pd['y'];net=part['pins'][pin]
            if net is None:
                emitted.append(f'(no_connect (at {s.num(xx)} {s.num(yy)}) (uuid {s.q(uid(ref+pin+"nc"))}))');continue
            a=math.radians(pd['angle']);ex=xx-5.08*math.cos(a);ey=yy+5.08*math.sin(a)
            def wire(a,b,key):return f'(wire (pts (xy {s.num(a[0])} {s.num(a[1])}) (xy {s.num(b[0])} {s.num(b[1])})) (stroke (width 0) (type default)) (uuid {s.q(uid(ref+pin+key))}))'
            emitted.append(wire((xx,yy),(ex,ey),'a'))
            right=pd['angle']==180
            if abs(math.sin(a))>.5:
                lx=ex-7.62;emitted.append(wire((ex,ey),(lx,ey),'b'));ex=lx;right=False
            emitted.append(f'(global_label {s.q(net)} (shape input) (at {s.num(ex)} {s.num(ey)} {0 if right else 180}) {s.effects(.95,"left" if right else "right")} (uuid {s.q(uid(ref+pin+"label"))}))')
    raws[lib_index]='(lib_symbols\n'+'\n'.join(libraries.values())+'\n)'
    text='(kicad_sch\n'+'\n'.join(raw for i,raw in enumerate(raws) if i not in removed)+'\n'+'\n'.join(emitted)+'\n)\n'
    text=text.replace('(project "simcircle_lcd_mate"','(project "'+NAME+'"')
    substitutions={
        'SimCircle LCD Mate - routed prototype':'SimCircle JLC Rev1 - cheaper parts / one assembly face',
        'MATE ROUTED':'JLC REV1 PROTOTYPE',
        'ROUTED PROTOTYPE; header position and stack height provisional':'Engineering prototype; physical, thermal and fault tests pending',
        'VINA is internally filtered from VIN; do not externally bridge.':'TPS63802: EN=SYS_SW; MODE=GND (PFM/PWM); 56k/10k feedback gives 3.3V.',
        '100 mA nominal charge; external 10k NTC required.':'About 103 mA programmed charge; default USB input limit remains 100 mA; external 10k NTC.',
        'R29/R30: fitted 0-ohm crossover links on LCD-facing side. Buttons remain remote at J6/J7.':'R29/R30: internal 0-ohm links on component side. Remote buttons stay at J6/J7.',
        'Two copper layers, 1.6 mm FR-4. Measured LCD outline: 37 x 45.5 mm; lower tab 23 mm.\n67 SMT parts rear; 4 small front passives; USB rear. Three remote buttons; no status LEDs.\nLCD 7-pin row: 2.54 mm pitch; absolute position provisional from dummy model.\nROUTED PROTOTYPE. U1/U3/U4 require filled, capped thermal vias. IMU orientation needs mapping.':
        'Two copper layers, 1.6 mm FR-4. Measured LCD outline: 37 x 45.5 mm; lower tab 23 mm.\nFactory parts target rear face; LCD/buttons/battery solder locally. No status LEDs.\nLCD 7-pin row retains 2.54 mm pitch and current alignment. IMU orientation retained.\nEngineering prototype. See final board thermal/paste details and validation report.'}
    for before,after in substitutions.items():
        assert s.q(before) in text,before
        text=text.replace(s.q(before),s.q(after))
    s.parse(text)
    (OUT/(NAME+'.kicad_sch')).write_text(text,encoding='utf-8')
    local_defs=[raw.replace(s.q(key),s.q(key.split(':')[1]),1) for key,raw in libraries.items()]
    (OUT/'SimCircleRevB.kicad_sym').write_text('(kicad_symbol_lib (version 20250114) (generator "kicad_symbol_editor")\n'+'\n'.join(local_defs)+'\n)\n',encoding='utf-8')
    shutil.copy2(SOURCE/'sym-lib-table',OUT/'sym-lib-table')
    shutil.copytree(SOURCE/'SimCircle_RevB.pretty',OUT/'SimCircle_RevB.pretty',dirs_exist_ok=True)
    power_lib=OUT.parent/'power_library/SimCircle_JLC.pretty'
    if power_lib.exists():shutil.copytree(power_lib,OUT/'SimCircle_JLC.pretty',dirs_exist_ok=True)
    (OUT/'fp-lib-table').write_text('(fp_lib_table (version 7)\n'
        '(lib (name "SimCircle_RevB") (type "KiCad") (uri "${KIPRJMOD}/SimCircle_RevB.pretty") (options "") (descr "Retained source footprints"))\n'
        '(lib (name "SimCircle_JLC") (type "KiCad") (uri "${KIPRJMOD}/SimCircle_JLC.pretty") (options "") (descr "Datasheet-derived power footprints")))\n',encoding='utf-8')
    shutil.copy2(SOURCE/'simcircle_lcd_mate.kicad_pro',OUT/(NAME+'.kicad_pro'))
    write_json(OUT/'design.json',design)
    return design

def build_boms(design,selected):
    grouped=collections.defaultdict(list)
    for p in design['parts']:
        if p.get('jlc_code') and not p.get('dnp'): grouped[(p['mpn'],p['jlc_code'],p['footprint'])].append(p)
    with (OUT/'jlc_bom.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['Comment','Designator','Footprint','LCSC Part #','Manufacturer Part','Quantity'])
        for (mpn,code,fp),parts in sorted(grouped.items()):
            value=max((p['value'] for p in parts),key=len)
            refs=[p['ref'] for p in parts]
            w.writerow([value,','.join(refs),fp,code,mpn,len(refs)])
    with (OUT/'assembly_bom_by_reference.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['Reference','Value','MPN','LCSC','Footprint','Side','Factory fit'])
        for p in design['parts']:w.writerow([p['ref'],p['value'],p.get('mpn',''),p.get('jlc_code',''),p['footprint'],p.get('side',''),bool(p.get('jlc_code'))])

def checks(design):
    sch=OUT/(NAME+'.kicad_sch');net=OUT/(NAME+'.net')
    subprocess.run([str(CLI),'sch','export','netlist','--format','kicadxml','-o',str(net),str(sch)],check=True)
    actual={}
    for n in ET.parse(net).getroot().findall('./nets/net'):
        if n.attrib['name'].startswith('unconnected-'):continue
        members={(x.attrib['ref'],x.attrib['pin']) for x in n.findall('node') if not x.attrib['ref'].startswith('#')}
        if members:actual[n.attrib['name']]=members
    expected=collections.defaultdict(set)
    for p in design['parts']:
        for pin,n in p['pins'].items():
            if n is not None:expected[n].add((p['ref'],pin))
    errors=[{'net':n,'missing':sorted(expected.get(n,set())-actual.get(n,set())),'extra':sorted(actual.get(n,set())-expected.get(n,set()))} for n in set(expected)|set(actual) if expected.get(n,set())!=actual.get(n,set())]
    source_hash=hashlib.sha256((SOURCE/'simcircle_lcd_mate.kicad_pcb').read_bytes()).hexdigest()
    source_unchanged=source_hash=='4421d687e41116fdd43971fb7f5d8cf55c563bce94a360f695bf3af871f8d024'
    write_json(OUT/'schematic_net_audit.json',{'status':'PASS' if not errors else 'FAIL','errors':errors,'net_count':len(actual),'component_count':len(design['parts']),'new_u4_enable':'SYS_SW','source_board_unchanged':source_unchanged,'source_board_sha256':source_hash})
    if not source_unchanged:raise RuntimeError('Source board differs from audited baseline')
    if errors:raise RuntimeError(errors)
    subprocess.run([str(CLI),'sch','erc','--severity-all','--exit-code-violations','--format','json','-o',str(OUT/'schematic_erc.json'),str(sch)],check=True)
    print(json.dumps({'net_audit':'PASS','parts':len(design['parts']),'factory_fitted':sum(bool(p.get('jlc_code')) for p in design['parts']),'schema':str(sch)}))

if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    d,selected=make_design();d=build_schematic(d);build_boms(d,selected)
    if '--skip-checks' not in sys.argv:checks(d)
