"""Remove native-reported unused copper only if connectivity stays complete.

Input must have zero unconnected items. Every accepted deletion is followed by
a native zone refill and full-track DRC. All source projects remain untouched.
"""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json,math,shutil,subprocess,sys,tempfile
import pcbnew as p
from review_simcircle_lcd_routing import private_load,copper_key,SOURCE,BASE,CLI,ROUTED_FOOTPRINTS,assert_electrical_compatibility,edges

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def labels(board,original):
    """Move existing wire legends using their original footprint-relative anchors."""
    mapping={('BAT',p.F_SilkS):'J1',('NTC',p.F_SilkS):'J4',('TX',p.F_SilkS):'J8',
             ('RX',p.F_SilkS):'J8',('G',p.F_SilkS):'J8',('GND',p.B_SilkS):'TP3',
             ('EN',p.B_SilkS):'TP1',('BOOT',p.B_SilkS):'TP2',('B',p.B_SilkS):'TP2'}
    old_fps={f.GetReference():f for f in original.GetFootprints()};fps={f.GetReference():f for f in board.GetFootprints()}
    anchors={(d.GetText(),d.GetLayer()):d for d in original.GetDrawings() if d.GetClass()=='PCB_TEXT'}
    changes=[]
    for item in board.GetDrawings():
        if item.GetClass()!='PCB_TEXT':continue
        key=(item.GetText(),item.GetLayer())
        if key not in mapping:continue
        ref=mapping[key];anchor_key=('BOOT',p.B_SilkS) if ref=='TP2' else key
        a=anchors[anchor_key];old=old_fps[ref];f=fps[ref]
        old_anchor=old.GetPosition();new_anchor=f.GetPosition()
        if ref=='J8':
            pin={'TX':'1','RX':'2','G':'3'}[key[0]]
            old_anchor=next(q.GetPosition() for q in old.Pads() if q.GetNumber()==pin)
            new_anchor=next(q.GetPosition() for q in f.Pads() if q.GetNumber()==pin)
            if f.GetFPIDAsString() in ('SimCircle_RevB:WirePads_1x3_P1.27','SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD'):
                item.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));item.SetTextThickness(p.FromMM(.1))
        dx=a.GetPosition().x-old_anchor.x;dy=a.GetPosition().y-old_anchor.y
        if ref=='TP3':dx=0;dy=p.FromMM(1.25)
        rotation=f.GetOrientationDegrees()-old.GetOrientationDegrees();rad=math.radians(rotation)
        item.SetPosition(p.VECTOR2I(round(new_anchor.x+dx*math.cos(rad)+dy*math.sin(rad)),
                                  round(new_anchor.y-dx*math.sin(rad)+dy*math.cos(rad))))
        item.SetTextAngle(p.EDA_ANGLE(a.GetTextAngle().AsDegrees()+rotation,p.DEGREES_T))
        if ref=='TP2':
            item.SetText('B')
            item.SetPosition(p.VECTOR2I(f.GetPosition().x+p.FromMM(.65),f.GetPosition().y-p.FromMM(.90)))
            item.SetTextAngle(p.EDA_ANGLE(0,p.DEGREES_T))
            item.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));item.SetTextThickness(p.FromMM(.1))
        if ref=='TP1' and f.GetPosition()!=old.GetPosition():
            item.SetPosition(p.VECTOR2I(f.GetPosition().x-p.FromMM(.5),f.GetPosition().y+p.FromMM(1.35)))
            item.SetTextAngle(p.EDA_ANGLE(0,p.DEGREES_T))
            item.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));item.SetTextThickness(p.FromMM(.1))
        changes.append({'text':item.GetText(),'ref':ref,'layer':board.GetLayerName(key[1])})
    assert len(changes)==8
    return changes

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--board',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();a.board=a.board.resolve();a.output=a.output.resolve()
    assert not a.output.exists() and a.output!=a.board
    a.output.parent.mkdir(parents=True,exist_ok=True);source_hash=sha(a.board)
    with tempfile.TemporaryDirectory(prefix='mate_clean_complete_') as temp:
        temp=Path(temp);b=private_load(a.board,temp,'input');base=private_load(BASE,temp,'baseline')
        assert_electrical_compatibility(b,base);assert edges(b)==edges(base)
        moved_labels=labels(b,base)
        for name in ['fp-lib-table']:shutil.copyfile(SOURCE/name,temp/name)
        shutil.copytree(SOURCE/'SimCircle_RevB.pretty',temp/'SimCircle_RevB.pretty')
        uart_variant=next((f.GetFPIDAsString().split(':')[1]+'.kicad_mod' for f in b.GetFootprints()
                           if f.GetReference()=='J8' and f.GetFPIDAsString() in
                           ('SimCircle_RevB:WirePads_1x3_P1.27','SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD')),None)
        if uart_variant:shutil.copyfile(ROUTED_FOOTPRINTS/uart_variant,temp/'SimCircle_RevB.pretty'/uart_variant)
        boot_variant=next((f.GetFPIDAsString().split(':')[1]+'.kicad_mod' for f in b.GetFootprints()
                          if f.GetReference()=='TP2' and f.GetFPIDAsString()=='SimCircle_RevB:BOOT_ProbePad_D0.8mm'),None)
        if boot_variant:shutil.copyfile(ROUTED_FOOTPRINTS/boot_variant,temp/'SimCircle_RevB.pretty'/boot_variant)
        ntc_variant=next((f.GetFPIDAsString().split(':')[1]+'.kicad_mod' for f in b.GetFootprints()
                         if f.GetReference()=='J4' and f.GetFPIDAsString() in ('SimCircle_RevB:NTC_WirePads_1x2_P1.50_D0.60','SimCircle_RevB:NTC_WirePads_1x2_P1.50_SMD')),None)
        if ntc_variant:shutil.copyfile(ROUTED_FOOTPRINTS/ntc_variant,temp/'SimCircle_RevB.pretty'/ntc_variant)
        index=0
        def check(board,name):
            path=temp/(name+'.kicad_pcb');board.BuildConnectivity();p.ZONE_FILLER(board).Fill(board.Zones());p.SaveBoard(str(path),board)
            shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',path.with_suffix('.kicad_pro'))
            report=path.with_suffix('.drc.json')
            subprocess.run([str(CLI),'pcb','drc','--all-track-errors','--severity-all','--format','json','--output',str(report),str(path)],check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            return path,json.loads(report.read_text())
        current,drc=check(b,'initial')
        assert not drc['unconnected_items'],'Complete all connections before cleanup'
        assert not drc.get('ignored_checks')
        dangling_types={'track_dangling','via_dangling'}
        assert all(x['type'] in dangling_types for x in drc['violations']), 'Resolve physical or silkscreen issues before cleanup'
        accepted=[];passes=[]
        for iteration in range(12):
            targets={item['uuid'] for v in drc['violations'] if v['type'] in dangling_types for item in v['items']}
            keys=[copper_key(t) for t in b.GetTracks() if t.m_Uuid.AsString() in targets]
            if not keys:break
            def attempt(selected):
                nonlocal index
                index+=1;key_path=temp/('keys_'+str(index)+'.json');trim=temp/('trim_'+str(index)+'.kicad_pcb')
                key_path.write_text(json.dumps(selected))
                subprocess.run([sys.executable,str(Path(__file__).with_name('trim_simcircle_seed_copper.py')),str(current),str(trim),str(key_path)],check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                trial=private_load(trim,temp,'reload_'+str(index));path,report=check(trial,'checked_'+str(index))
                valid=not report['unconnected_items'] and all(v['type'] in dangling_types for v in report['violations'])
                return valid,trial,path,report
            ok,trial,path,report=attempt(keys)
            if ok:
                b,current,drc=trial,path,report;accepted.extend(keys);passes.append({'removed':len(keys),'unconnected_after':0});continue
            progress=False
            for key in keys:
                # Recheck a single deletion when a long dangling segment also
                # contains a live intermediate junction; never break that net.
                if key not in {copper_key(t) for t in b.GetTracks()}:continue
                ok,trial,path,report=attempt([key])
                if ok:b,current,drc=trial,path,report;accepted.append(key);progress=True
            passes.append({'batch_rejected_to_preserve_connectivity':True,'individual_progress':progress})
            if not progress:break
        assert not drc['violations'] and not drc['unconnected_items'],'Cleanup incomplete; no final board published'
        assert_electrical_compatibility(b,base);assert edges(b)==edges(base)
        shutil.copyfile(current,a.output)
        shutil.copyfile(SOURCE/'simcircle_lcd_mate.kicad_pro',a.output.with_suffix('.kicad_pro'))
        shutil.copyfile(SOURCE/'fp-lib-table',a.output.parent/'fp-lib-table')
        shutil.copytree(SOURCE/'SimCircle_RevB.pretty',a.output.parent/'SimCircle_RevB.pretty',dirs_exist_ok=True)
        if uart_variant:shutil.copyfile(ROUTED_FOOTPRINTS/uart_variant,a.output.parent/'SimCircle_RevB.pretty'/uart_variant)
        if boot_variant:shutil.copyfile(ROUTED_FOOTPRINTS/boot_variant,a.output.parent/'SimCircle_RevB.pretty'/boot_variant)
        if ntc_variant:shutil.copyfile(ROUTED_FOOTPRINTS/ntc_variant,a.output.parent/'SimCircle_RevB.pretty'/ntc_variant)
        shutil.copyfile(current.with_suffix('.drc.json'),a.output.with_suffix('.drc.json'))
        report={'source':str(a.board),'source_sha256':source_hash,'output_sha256':sha(a.output),
                'native_counts':{k:len(drc[k]) for k in ['violations','unconnected_items','schematic_parity']},
                'removed_unused_copper':accepted,'passes':passes,'updated_wire_labels':moved_labels,
                'unchanged_source':sha(a.board)==source_hash,'schematic_parity':'Checked later against synchronized staged schematic'}
        a.output.with_suffix('.cleanup.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({k:v for k,v in report.items() if k not in ('removed_unused_copper','passes','updated_wire_labels')}))
    assert sha(a.board)==source_hash

if __name__=='__main__':main()
