"""Export a clean staged LCD-mate prototype, without ordering or uploading.

The output is a new directory containing Gerber X2, separate PTH/NPTH
Excellon files, native drill validation, fabrication notes and a ZIP. A fresh
zero-finding DRC/connectivity/schematic-parity gate is mandatory. This is a
prototype package, not electrical, mechanical or thermal qualification.
"""
from pathlib import Path
from collections import Counter
import argparse, csv, hashlib, json, math, re, shutil, subprocess, sys, tempfile, zipfile

ROOT=Path(__file__).resolve().parents[1]
NAME='simcircle_lcd_mate'
KPY=Path('C:/Program Files/KiCad/10.0/bin/python.exe')
CLI=KPY.with_name('kicad-cli.exe')
LAYERS={'F_Cu':'Copper,L1,Top','B_Cu':'Copper,L2,Bot',
        'F_Mask':'Soldermask,Top','B_Mask':'Soldermask,Bot',
        'F_Paste':'Paste,Top','B_Paste':'Paste,Bot','F_Silkscreen':'Legend,Top',
        'B_Silkscreen':'Legend,Bot','Edge_Cuts':'Profile'}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,data):Path(path).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def run(args):subprocess.run([str(x) for x in args],check=True)


def native_inspect(board_path,output):
    import pcbnew as p
    board=p.LoadBoard(str(board_path));origin=board.GetDesignSettings().GetAuxOrigin()
    def xy(v):return [p.ToMM(v.x),p.ToMM(v.y)]
    def transformed(v):return [p.ToMM(v.x-origin.x),p.ToMM(origin.y-v.y)]
    holes=[];thermal=[]
    uart=next(f for f in board.GetFootprints() if f.GetReference()=='J8')
    uart_service={'footprint':uart.GetFPIDAsString(),'side':'B' if uart.IsFlipped() else 'F','fitted_component':False,
                  'pads':[{'pin':q.GetNumber(),'net':q.GetNetname(),'position_mm':xy(q.GetPosition()),'size_mm':xy(q.GetSize()),'drill_mm':xy(q.GetDrillSize()),'paste_aperture':q.IsOnLayer(p.F_Paste) or q.IsOnLayer(p.B_Paste)} for q in uart.Pads()]}
    if uart.GetFPIDAsString()=='SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD':
        assert len(uart_service['pads'])==3 and uart.IsFlipped()
        assert all(q.GetAttribute()==p.PAD_ATTRIB_SMD and q.GetShape()==p.PAD_SHAPE_CIRCLE and q.GetSize()==p.VECTOR2I(p.FromMM(.8),p.FromMM(.8)) and q.GetDrillSize()==p.VECTOR2I(0,0) and set(q.GetLayerSet().Seq())=={p.B_Cu,p.B_Mask} for q in uart.Pads()), 'UART probe pads differ from final drill/paste contract'
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if max(pad.GetDrillSize().x,pad.GetDrillSize().y)<=0:continue
            hole=pad.GetEffectiveHoleShape();segment=hole.GetSeg()
            item={'plating':'NPTH' if pad.GetAttribute()==p.PAD_ATTRIB_NPTH else 'PTH',
                  'diameter_mm':p.ToMM(hole.GetWidth()),'start_mm':transformed(segment.A),
                  'end_mm':transformed(segment.B),'ref':footprint.GetReference(),'pad':pad.GetNumber(),
                  'absolute_center_mm':xy(pad.GetPosition()),'net':pad.GetNetname()}
            item['kind']='round' if segment.A==segment.B else 'slot'
            holes.append(item)
            if item['ref'] in ('U1','U3','U4') and item['net']=='GND':thermal.append(item)
    for via in board.GetTracks():
        if via.Type()!=p.PCB_VIA_T:continue
        assert via.GetViaType()==p.VIATYPE_THROUGH,'Only through vias are supported in this two-layer export'
        holes.append({'plating':'PTH','diameter_mm':p.ToMM(via.GetDrillValue()),
                      'start_mm':transformed(via.GetPosition()),'end_mm':transformed(via.GetPosition()),
                      'kind':'round','ref':'via','pad':'','absolute_center_mm':xy(via.GetPosition()),'net':via.GetNetname()})
    # KiCad merges coincident identical physical drill operations.
    unique={}
    for h in holes:
        ends=sorted([h['start_mm'],h['end_mm']])
        key=(h['plating'],h['kind'],round(h['diameter_mm'],6),*(round(v,6) for end in ends for v in end))
        unique.setdefault(key,h)
    output_data={'copper_layers':board.GetCopperLayerCount(),
                 'thickness_mm':p.ToMM(board.GetDesignSettings().GetBoardThickness()),
                 'origin_absolute_mm':xy(origin),'export_coordinates':'X = native X - origin X; Y = origin Y - native Y; millimetres; no manual mirroring',
                 'holes':list(unique.values()),'native_drilled_objects':len(holes),
                 'unique_drill_operations':len(unique),'duplicate_identical_operations':len(holes)-len(unique),
                 'UART_service':uart_service,'thermal_holes':thermal,'thermal_counts':dict(Counter(x['ref'] for x in thermal)),
                 'counts':dict(Counter(x['plating']+'_'+x['kind'] for x in unique.values()))}
    write(output,output_data)


def parse_excellon(path,plating):
    text=path.read_text(encoding='utf-8');lines=text.splitlines()
    if not any(x.startswith('METRIC') for x in lines):raise ValueError('Drill units must be metric')
    if 'G90' not in lines:raise ValueError('Drills must use absolute coordinates')
    tools={};current_tool=None;header=True;result=[]
    coordinate=re.compile(r'X(-?\d+(?:\.\d+)?)Y(-?\d+(?:\.\d+)?)')
    for line in lines:
        line=line.strip()
        if line=='%':header=False;continue
        if header:
            match=re.fullmatch(r'T(\d+)C(\d+(?:\.\d+)?)',line)
            if match:tools[int(match[1])]=float(match[2])
            continue
        match=re.fullmatch(r'T(\d+)',line)
        if match:current_tool=int(match[1]);continue
        if not line.startswith(('X','Y')):continue
        if current_tool not in tools:raise ValueError('Undefined Excellon tool')
        pieces=line.split('G85')
        if len(pieces) not in (1,2):raise ValueError('Unexpected routed slot syntax')
        points=[]
        for piece in pieces:
            match=coordinate.fullmatch(piece)
            if not match:raise ValueError('Expected explicit decimal X/Y coordinates: '+line)
            points.append([float(match[1]),float(match[2])])
        result.append({'plating':plating,'kind':'slot' if len(points)==2 else 'round',
                       'diameter_mm':tools[current_tool],'start_mm':points[0],'end_mm':points[-1]})
    if 'M30' not in lines:raise ValueError('Excellon file is incomplete')
    return result


def validate_drills(folder,native):
    expected=list(native['holes']);actual=[]
    wanted_files={NAME+'-PTH.drl',NAME+'-NPTH.drl'}
    if {p.name for p in folder.glob('*.drl')}!=wanted_files:raise ValueError('Unexpected PTH/NPTH drill-file inventory')
    for plating in ['PTH','NPTH']:
        path=folder/(NAME+'-'+plating+'.drl')
        if not path.is_file():raise ValueError('Missing separate '+plating+' drill file')
        actual.extend(parse_excellon(path,plating))
    if len(actual)!=len(expected):raise ValueError(f'Drill operation count mismatch: exported {len(actual)}, native {len(expected)}')
    unmatched=list(expected);maximum_error=0.
    for hit in actual:
        candidates=[]
        for index,wanted in enumerate(unmatched):
            if (hit['plating'],hit['kind'])!=(wanted['plating'],wanted['kind']):continue
            if abs(hit['diameter_mm']-wanted['diameter_mm'])>1e-6:continue
            direct=max(abs(a-b) for pa,pb in zip([hit['start_mm'],hit['end_mm']],[wanted['start_mm'],wanted['end_mm']]) for a,b in zip(pa,pb))
            reverse=max(abs(a-b) for pa,pb in zip([hit['start_mm'],hit['end_mm']],[wanted['end_mm'],wanted['start_mm']]) for a,b in zip(pa,pb))
            error=min(direct,reverse)
            if error<=.000501:candidates.append((error,index))
        if not candidates:raise ValueError('No matching native drill within 0.000501 mm for '+str(hit))
        error,index=min(candidates);maximum_error=max(maximum_error,error);unmatched.pop(index)
    return {'status':'PASS','unique_native_operations':len(expected),'exported_operations':len(actual),
            'counts':dict(Counter(x['plating']+'_'+x['kind'] for x in actual)),
            'maximum_coordinate_rounding_mm':maximum_error,'all_diameters_plating_centers_and_slot_endpoints_match':True}


def validate_gerbers(folder):
    expected={NAME+'-'+name+'.gbr' for name in LAYERS}
    actual={p.name for p in folder.glob('*.gbr')}
    if actual!=expected:raise ValueError('Gerber inventory differs: '+str(actual.symmetric_difference(expected)))
    inventory=[]
    for name,function in LAYERS.items():
        path=folder/(NAME+'-'+name+'.gbr');text=path.read_text(encoding='utf-8')
        if '%MOMM*%' not in text or '%FSLAX46Y46*%' not in text or 'M02*' not in text:raise ValueError('Invalid metric 4.6 Gerber: '+path.name)
        match=re.search(r'%TF\.FileFunction,([^*]+)\*%',text)
        if not match or not match[1].startswith(function):raise ValueError('Wrong X2 layer function: '+path.name)
        inventory.append({'file':path.name,'function':match[1],'sha256':sha(path)})
    jobs=list(folder.glob('*.gbrjob'))
    if len(jobs)!=1:raise ValueError('Expected one Gerber job file')
    job=json.loads(jobs[0].read_text())
    if job['GeneralSpecs']['LayerNumber']!=2:raise ValueError('Gerber job must describe exactly two copper layers')
    listed={Path(x['Path']).name for x in job['FilesAttributes']}
    if listed!=expected:raise ValueError('Gerber job inventory disagrees with exported files')
    return inventory


def validate_shared_origin(folder,native):
    """Cross-check actual X2 pad flash coordinates against native drill centers."""
    candidates={}
    for h in native['holes']:
        if h['ref']=='via' or h['plating']!='PTH' or h['kind']!='round':continue
        key=(h['ref'],h['pad']);candidates.setdefault(key,[]).append(h['start_mm'])
    # Thermal pad numbers repeat; their individual copper may be merged into
    # an exposed pad. Use unambiguous ordinary plated lands as reference marks.
    candidates={key:value[0] for key,value in candidates.items() if len(value)==1}
    reports=[]
    for layer in ['F_Cu','B_Cu']:
        current=None;matches=[]
        for line in (folder/(NAME+'-'+layer+'.gbr')).read_text(encoding='utf-8').splitlines():
            attr=re.fullmatch(r'%TO\.P,([^,]+),([^,*]+)(?:,[^*]*)?\*%',line)
            if attr:current=(attr[1],attr[2]);continue
            if line in ('%TD*%','%TD.P*%'):current=None;continue
            flash=re.fullmatch(r'X(-?\d+)Y(-?\d+)D03\*',line)
            if not flash or current not in candidates:continue
            point=[int(flash[1])/1e6,int(flash[2])/1e6];expected=candidates[current]
            error=max(abs(x-y) for x,y in zip(point,expected))
            # Offset copper lands are legal; only coincident drill/land centers
            # serve as origin references.
            if error<=.000001:matches.append({'pad':'.'.join(current),'position_mm':point})
        minimum=min(3,len(candidates))
        if not minimum or len(matches)<minimum:raise ValueError('Insufficient native drill/land origin references match '+layer+' Gerber')
        if minimum>=3 and any(max(x['position_mm'][axis] for x in matches)-min(x['position_mm'][axis] for x in matches)<1e-6 for axis in (0,1)):
            raise ValueError('Origin references must span both X and Y on '+layer)
        reports.append({'layer':layer,'matched_plated_land_centers':matches})
    return {'status':'PASS','coordinate_precision_mm':.000001,'layers':reports,
            'scope':'Export origin/mirror/units check from plated land centers, not a complete Gerber-to-PCB copper comparison'}


def notes(output,native,design):
    counts=native['counts']
    (output/'FABRICATION_README.txt').write_text(f'''SIMCIRCLE LCD MATE - EXPERIMENTAL PROTOTYPE FABRICATION DATA

Two copper layers, nominal 1.6 mm finished board; 37 x 45.5 mm measured keyhole outline.
Intended outer copper: nominal 35 micrometres (1 oz) per layer; ENIG finish.
Require at least 20 micrometres finished plated-hole barrel copper for the DC
estimate basis. Confirm the supplier's finished stackup and plating specification.
{design['placement_summary']}
F_Paste and B_Paste are the two stencil layers, not copper layers.
Both masks and legends are included. Edge_Cuts is the closed routed board profile.
Do not add the USB connector overhang to the board cut. Do not mirror any supplied file.
Gerbers and drills share the native auxiliary origin {native['origin_absolute_mm']} mm.
Exported coordinates use X right and Y up. Dimensions and units are millimetres.

DRILL OPERATIONS: {json.dumps(counts,sort_keys=True)}
Use BOTH PTH and NPTH Excellon files. PTH slots are in G85 format.
The drill validation compares count, plating, diameter, location and slot endpoints
against the exact exported PCB, including all ordinary vias and thermal drills.
J8 is a rear UART probe/solder feature, not a fitted part. Its native pad geometry
is recorded in native_drills.json under UART_service. The final 0.80 mm SMD
probe lands have no drill holes or paste apertures. Remote-button pairs J5-J7
and the seven-pin 2.54 mm LCD interface J3 retain their plated through holes.

SELECTIVE FILLED / PLANARIZED / COPPER-CAPPED THERMAL HOLES REQUIRED:
U1: 9 holes; U3: 4 holes; U4: 15 holes; total 28.
See thermal_hole_schedule.csv for exact locations and drill diameters.
Confirm a suitable selective via-in-pad fill, planarization and copper-cap process
with the fabricator before an order. Gerber and Excellon files alone do not encode
which holes need this treatment. Tenting alone does not satisfy this requirement.
The process, finish, copper stackup, stencil aperture design, reflow and hidden-joint
inspection require supplier confirmation; the prototype files are not a quote.

Native DRC, connectivity and schematic-parity checks passed for this export.
Those checks do not establish electrical function, copper current capacity,
battery protection, USB signal integrity, enclosed temperature, or actual LCD fit.
Startup, low-battery, charge-while-operating and protection-trip tests remain pending.
Charging remains approximately 100 mA with the existing 100 mA total USB-input policy.
No manufacturing order, assembly order or upload was performed by this tool.
''',encoding='utf-8')
    with (output/'thermal_hole_schedule.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['reference','pad','net','drill_mm','export_x_mm','export_y_mm','native_x_mm','native_y_mm','required_process'])
        for h in sorted(native['thermal_holes'],key=lambda x:(x['ref'],x['start_mm'])):
            writer.writerow([h['ref'],h['pad'],h['net'],h['diameter_mm'],*h['start_mm'],*h['absolute_center_mm'],'filled, planarized, copper-capped'])


def export(project,output):
    if output.exists():raise ValueError('Use a new output directory')
    board=project/(NAME+'.kicad_pcb')
    required=[board,project/(NAME+'.kicad_pro'),project/(NAME+'.kicad_sch'),project/'design.json',project/'stage_manifest.json']
    if not all(p.is_file() for p in required):raise ValueError('A complete staged LCD-mate project is required')
    stage=json.loads((project/'stage_manifest.json').read_text());design=json.loads((project/'design.json').read_text())
    if stage['status']!='ROUTED PROTOTYPE' or stage['board_sha256']!=sha(board):raise ValueError('Staged board status/hash mismatch')
    if stage['schematic_sha256']!=sha(project/(NAME+'.kicad_sch')) or stage['design_sha256']!=sha(project/'design.json'):
        raise ValueError('Staged schematic or design metadata hash mismatch')
    if any(stage['final_native_checks'].values()) or stage['electrical_rules_violations']!=0:raise ValueError('Staging checks were not clean')
    if design['status']!='ROUTED PROTOTYPE' or design['dimensions_mm']!=[37.,45.5]:raise ValueError('Incorrect staged mechanical metadata')
    fitted=[x for x in design['parts'] if x['assembly_kind']=='SMT component']
    links=design.get('authorized_button_links',[])
    front={x['ref'] for x in fitted if x['side']=='Top'}
    if len(fitted)!=69+len(links) or front!=set(design['front_fitted_references']) or not front<={'R3','R4','R16','R17','R29','R30'} or design['cell']['nominal_charge_mA']!=100:
        raise ValueError('Assembly side/count or charge-rate metadata differs from this prototype')
    protected={str(p):sha(p) for p in project.rglob('*') if p.is_file() and not p.name.endswith(('.lck','.kicad_prl'))}
    with tempfile.TemporaryDirectory(prefix='simcircle_proto_export_') as tmp:
        tmp=Path(tmp);work=tmp/'project';work.mkdir();package=tmp/'package';package.mkdir()
        for name in [NAME+'.kicad_pcb',NAME+'.kicad_pro',NAME+'.kicad_sch','SimCircleRevB.kicad_sym','fp-lib-table','sym-lib-table']:
            shutil.copy2(project/name,work/name)
        if (project/(NAME+'.kicad_dru')).exists():shutil.copy2(project/(NAME+'.kicad_dru'),work/(NAME+'.kicad_dru'))
        shutil.copytree(project/'SimCircle_RevB.pretty',work/'SimCircle_RevB.pretty')
        local_board=work/board.name;board_hash=sha(local_board)
        report=package/'native_drc.json'
        run([CLI,'pcb','drc','--schematic-parity','--all-track-errors','--severity-all','--format','json','--output',report,local_board])
        drc=json.loads(report.read_text());checks={k:len(drc[k]) for k in ['violations','unconnected_items','schematic_parity']}
        if any(checks.values()) or drc.get('ignored_checks'):raise ValueError('Prototype export requires zero native findings/opens/parity and no ignored categories: '+str(checks))
        run([KPY,Path(__file__),'--native-inspect',local_board,package/'native_drills.json'])
        native=json.loads((package/'native_drills.json').read_text())
        if native['copper_layers']!=2 or abs(native['thickness_mm']-1.6)>1e-6:raise ValueError('Unexpected layer count or thickness')
        if native['thermal_counts']!={'U1':9,'U3':4,'U4':15}:raise ValueError('The 28 thermal holes are not intact')
        gerbers=package/'gerbers';drills=package/'drill';gerbers.mkdir();drills.mkdir()
        run([CLI,'pcb','export','gerbers','--layers',','.join(x.replace('_','.') for x in LAYERS),
             '--no-protel-ext','--use-drill-file-origin','--precision','6','--subtract-soldermask','--check-zones','--output',gerbers,local_board])
        run([CLI,'pcb','export','drill','--format','excellon','--excellon-units','mm','--excellon-zeros-format','decimal',
             '--excellon-oval-format','alternate','--excellon-separate-th','--drill-origin','plot','--generate-map',
             '--map-format','svg','--generate-report','--report-path',drills/'drill_report.txt','--output',drills,local_board])
        gerber_inventory=validate_gerbers(gerbers);drill_validation=validate_drills(drills,native)
        origin_validation=validate_shared_origin(gerbers,native)
        write(package/'origin_validation.json',origin_validation)
        write(package/'drill_validation.json',drill_validation);notes(package,native,design)
        shutil.copy2(local_board,package/board.name)
        if sha(local_board)!=board_hash:raise ValueError('Export changed the input PCB')
        if not all(sha(path)==digest for path,digest in protected.items()):raise ValueError('A staged source changed during export')
        files={str(p.relative_to(package)).replace('\\','/'):{'sha256':sha(p),'bytes':p.stat().st_size}
               for p in package.rglob('*') if p.is_file()}
        manifest={'status':'EXPERIMENTAL PROTOTYPE - VALIDATION PENDING','source_project':str(project),
                  'source_board_sha256':board_hash,'source_stage_manifest_sha256':sha(project/'stage_manifest.json'),
                  'source_file_sha256':protected,'native_checks':checks,'source_files_unchanged':True,
                  'layers':gerber_inventory,'drill_validation':drill_validation,
                  'gerber_drill_origin_validation':origin_validation,
                  'origin_absolute_mm':native['origin_absolute_mm'],'thermal_fill_schedule_holes':28,
                  'limitations':['Gerbers alone do not specify selective filled/planarized/capped holes',
                                 'Physical LCD mating, electrical/USB/battery/current/thermal qualification pending'],
                  'ordered_or_uploaded':False,'files':files}
        write(package/'export_manifest.json',manifest)
        archive=package/'simcircle_lcd_mate_prototype_fabrication.zip'
        archive_files=sorted(p for p in package.rglob('*') if p.is_file() and p!=archive)
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for p in archive_files:z.write(p,p.relative_to(package).as_posix())
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None or len(z.infolist())!=len(archive_files):raise ValueError('Archive validation failed')
        write(package/'archive_manifest.json',{'file':archive.name,'sha256':sha(archive),'entries':len(archive_files),
                                              'export_manifest_sha256':sha(package/'export_manifest.json')})
        shutil.copytree(package,output)
    print(json.dumps({'output':str(output),'board_sha256':board_hash,'native_checks':checks,'drill_operations':native['unique_drill_operations']}))


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--native-inspect':native_inspect(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--project',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
        a=ap.parse_args();export(a.project.resolve(),a.output.resolve())
