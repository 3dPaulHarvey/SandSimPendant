"""KiCad isolated feasibility screen of J2 contact geometry. No output PCB files."""
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
import hashlib, re, shutil, json, subprocess
here = Path(__file__).resolve().parent
root = here.parents[1]/'simcircle_jlc_rev1'
name = root.name
cli = shutil.which('kicad-cli') or r'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe'
lib = Path('SimCircle_JLC.pretty/USB_C_GCT_USB4110_JLC_NPTH020.kicad_mod')
pcb = root/(name+'.kicad_pcb')
pro = root/(name+'.kicad_pro')
critical = (pcb, pro, root/lib, root/(name+'.kicad_sch'))
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
before = {i.name:digest(i) for i in critical}
assert before[pcb.name]=='11023303943d5fde38ba463a6ef055ecb54f5f6834578beebf9ce03849100948'
text=pcb.read_text(encoding='utf8')
start=text.index('(footprint "SimCircle_JLC:USB_C_GCT_USB4110_JLC_NPTH020"')
stop=text.index('\n\t)',start)
via = re.compile(r'(?ms)^\t\(via\n.*?^\t\)$')
track = re.compile(r'(?ms)^\t\(segment\n.*?^\t\)$')
assert len(track.findall(text))==1825
assert len(via.findall(text))==172
def resize(fp,reverse,length):
    # Flip the local y-axis only for the footprint library (front).
    sign = -1 if reverse else 1
    count=Counter()
    def pad(m):
        pin=m['pin']
        if pin=='SH':
            x=5.17 if float(m['x'])>0 else -5.17
            front = float(m['y'])*sign<0
            y,h,w= (-.88,1.60,1.80) if front else (3.10,1.50,1.80)
            count['shell']+=1
        elif not pin:
            x,y,w,h=float(m['x']),2.60,.65,.65
            count['locator']+=1
        else:
            x,y,w,h=float(m['x']),4.30-length/2,float(m['w']),length
            count['electrical']+=1
        return f"{m['prefix']}{x:g} {y*sign:g}{m['between']}{w:g} {h:g})"
    exp=r'(?P<prefix>\(pad "(?P<pin>[^"]*)" [^\n]+\n\s*\(at )(?P<x>[^ ]+) (?P<y>[^)]+)(?P<between>\)\n\s*\(size )(?P<w>[^ ]+) (?P<h>[^)]+)\)'
    screened=re.sub(exp,pad,fp)
    assert count=={'electrical':16,'shell':4,'locator':2},count
    # Reserve 0.5 mm behind rear edge of signal lands.
    return screened.replace('4.76)','4.8)')
def trial(temp,tag,via_dia,length,dx=0,delta_y=-.05):
    def via_change(m):
        if '(drill 0.2)' not in m[0]:return m[0]
        assert '(size 0.45)' in m[0]
        return m[0].replace('(drill 0.2)','(drill 0.3)').replace('(size 0.45)',f'(size {via_dia:g})')
    lib_text=(root/lib).read_text(encoding='utf8')
    if length:
        body=resize(text[start:stop],False,length).replace('(at 100 84.85)',f'(at {100+dx:g} {84.855+delta_y:g})')
        board=text[:start]+body+text[stop:]
        lib_text=resize(lib_text,True,length)
    else:
        board=text
    if via_dia:
        board = via.sub(via_change,board)
        assert '(drill 0.2)' not in ''.join(via.findall(board))
    assert track.findall(board)==track.findall(text)
    (temp/pcb.name).write_text(board,encoding='utf8')
    (temp/lib).write_text(lib_text,encoding='utf8')
    doc=json.loads(pro.read_bytes())
    rules=doc['board']['design_settings']['rules']
    assert rules['min_via_annular_width']==.125 and rules['min_hole_clearance']==.20 and doc['net_settings']['classes'][0]['clearance']==.127
    if via_dia:rules['min_via_annular_width']=round((via_dia-.30)/2,4)
    (temp/pro.name).write_text(json.dumps(doc),encoding='utf8')
    report=temp/'drc.json'
    args=[cli,'pcb','drc','--all-track-errors','--severity-all','--refill-zones','--schematic-parity','--format','json','-o',str(report),str(temp/pcb.name)]
    result=subprocess.run(args,cwd=temp,capture_output=True,text=True,timeout=120)
    assert result.returncode==0, (result.stdout,result.stderr)
    r=json.loads(report.read_bytes())
    assert not r['ignored_checks']
    summary=dict(case=tag, nominal_contact_length=length, peg_center_xy=[100+dx,round(87.455+delta_y,4)] if length else [100,87.455],
                 via_diameter=via_dia or .45,via_drill=.3 if via_dia else .2,
                 min_via_ring=rules['min_via_annular_width'],untouched_segments=1825,
                 violations=len(r['violations']),types=dict(Counter(i['type'] for i in r['violations'])),
                 examples=r['violations'][:4],unconnected=len(r['unconnected_items']),parity_errors=len(r['schematic_parity']),kicad=r['kicad_version'])
    print(tag,summary['types'],summary['unconnected'],summary['parity_errors'],flush=True)
    return summary
with TemporaryDirectory(prefix='SimCircleJ2_') as td:
    tmp=Path(td)
    for n in ('fp-lib-table','sym-lib-table','SimCircleRevB.kicad_sym',name+'.kicad_sch'):
        shutil.copy2(root/n,tmp/n)
    for n in ('SimCircle_RevB.pretty','SimCircle_JLC.pretty'):
        shutil.copytree(root/n,tmp/n)
    trials=[('control',None,None),('center_forward',None,1.10),('center_forward_045',.45,1.10),
            ('center_forward_045_longer',.45,1.15),('center_forward_045_longest',.45,1.20),
            ('center_same_pegs_045',.45,1.10,0,0),('left_045',.45,1.10,-.10),('right_045',.45,1.10,.10)]
    results=[trial(tmp,*t) for t in trials]
assert before=={i.name:digest(i) for i in critical}
(here/'native_drc.json').write_text(json.dumps(dict(source_sha256=before,
 scope='Geometry trials only. Temporary J2 pattern and corresponding local library copy retain the original identity, graphics and schematic pin map. No MPN, assembly origin or library release is validated. All trials refill zones, use native 0.127 mm net class and 0.2 mm hole clearance, and retain unchanged U2/U3 copper. Original and alternate via ring rules are explicitly reported. Scratch files removed.',cases=results),indent=2)+'\n',encoding='utf8')

