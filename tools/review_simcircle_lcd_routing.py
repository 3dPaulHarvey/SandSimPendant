"""Merge private routing seeds and inspect copper without modifying sources.

Run with KiCad Python. Native operations load unique private project copies.
"""
from pathlib import Path
from collections import Counter, defaultdict
import argparse, hashlib, json, shutil, subprocess, tempfile, sys, math
import pcbnew as p

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'hardware/pcb/simcircle_lcd_mate'
BASE = SOURCE / 'simcircle_lcd_mate.kicad_pcb'
CLI = Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
ROUTED_FOOTPRINTS = ROOT / 'tools/pcb_footprints/SimCircle_Routed.pretty'
from simcircle_lcd_routed_profile import PAD_REMAP, NEW_NC_NETS, GROUPS, remap_groups, detail as routed_profile_detail
from simcircle_button_links import LINKS as BUTTON_LINKS, normalize_contract as normalize_button_links
_CANONICAL_FOOTPRINTS={}


def canonical_footprint(library,name,flipped=True):
    """Keep every native reference board and owned footprint alive together.

    Native KiCad/SWIG objects must not outlive or race destruction of their
    parent board. Reference objects are immutable after this one-time setup.
    """
    library=Path(library);path=library/(name+'.kicad_mod')
    key=(str(library),name,bool(flipped),hashlib.sha256(path.read_bytes()).hexdigest())
    if key not in _CANONICAL_FOOTPRINTS:
        holder=p.BOARD();footprint=p.FootprintLoad(str(library),name)
        assert footprint,'Canonical footprint unavailable: '+str(path)
        holder.Add(footprint)
        if flipped:footprint.Flip(footprint.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
        _CANONICAL_FOOTPRINTS[key]=(holder,footprint)
    return _CANONICAL_FOOTPRINTS[key]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def xy(v):
    return [round(p.ToMM(v.x), 6), round(p.ToMM(v.y), 6)]


def copper_key(t):
    if t.Type() == p.PCB_VIA_T:
        return ('via', t.GetNetname(), t.GetPosition().x, t.GetPosition().y,
                t.GetWidth(p.F_Cu), t.GetDrillValue())
    ends = sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])
    return ('track', t.GetNetname(), t.GetLayer(), t.GetWidth(), *ends[0], *ends[1])


def contract(b):
    out = []
    for f in b.GetFootprints():
        pads = []
        for q in f.Pads():
            pads.append((q.GetNumber(), q.GetNetname(), q.GetPosition().x,
                q.GetPosition().y, q.GetSize().x, q.GetSize().y,
                q.GetDrillSize().x, q.GetDrillSize().y, int(q.GetShape()),
                int(q.GetAttribute()), q.GetOrientationDegrees(),
                tuple(q.GetLayerSet().Seq())))
        out.append((f.GetReference(), f.GetValue(), f.GetFPIDAsString(),
            f.GetFieldText('MPN'), f.GetPosition().x, f.GetPosition().y,
            f.GetOrientationDegrees(), f.IsFlipped(), f.GetPath().AsString(),
            sorted(pads)))
    return sorted(out)


def electrical_contract(b):
    """Value/part/pad/net identity independent of an authorized rigid placement."""
    out = []
    for f in b.GetFootprints():
        pads = []
        for q in f.Pads():
            v = q.GetFPRelativePosition()
            pads.append((q.GetNumber(), q.GetNetname(), round(v.x/100), round(v.y/100),
                q.GetSize().x, q.GetSize().y, q.GetDrillSize().x, q.GetDrillSize().y,
                int(q.GetShape()), int(q.GetAttribute()),
                round(q.GetFPRelativeOrientation().AsDegrees() % 360, 6),
                tuple(q.GetLayerSet().Seq())))
        out.append((f.GetReference(), f.GetValue(), f.GetFPIDAsString(),
                    f.GetFieldText('MPN') if f.GetField('MPN') else '', f.IsFlipped(), f.GetPath().AsString(), sorted(pads)))
    return sorted(out)


def authorized_gpio_remap(board, baseline):
    """Admit only complete declared LCD-mate GPIO groups."""
    a=next(x for x in electrical_contract(board) if x[0]=='U1')
    old=next(x for x in electrical_contract(baseline) if x[0]=='U1')
    if a==old:return None
    assert a[:-1]==old[:-1], 'GPIO remap changed MCU identity or side'
    groups=remap_groups({q[0]:q[1] for q in a[-1]})
    active=set().union(*(GROUPS[group] for group in groups))
    expected=[];seen=Counter()
    for q in old[-1]:
        if q[0] in active:
            before,after=PAD_REMAP[q[0]]
            assert q[1]==before, 'GPIO remap baseline differs at U1.'+q[0]
            expected.append((q[0],after,*q[2:]));seen[q[0]]+=1
        else:expected.append(q)
    assert seen==Counter({pin:1 for pin in active}), 'GPIO remap pad inventory changed'
    assert sorted(expected)==a[-1], 'Only the declared exact LCD-mate U1 pad nets may change'
    actual_fp=next(f for f in board.GetFootprints() if f.GetReference()=='U1')
    original_fp=next(f for f in baseline.GetFootprints() if f.GetReference()=='U1')
    assert sorted((q.GetNumber(),q.GetRoundRectRadiusRatio()) for q in actual_fp.Pads())==sorted((q.GetNumber(),q.GetRoundRectRadiusRatio()) for q in original_fp.Pads()), 'MCU pad corner geometry changed'
    return routed_profile_detail(groups)


def authorized_button_links(board, baseline):
    """Return separately audited fitted links, without changing legacy boards."""
    actual={x[0]:x for x in electrical_contract(board)}
    expected={x[0]:x for x in electrical_contract(baseline)}
    return normalize_button_links(board,baseline,actual,expected,electrical_contract)[1]


def assert_electrical_compatibility(board, baseline):
    """Preserve the circuit; admit explicit same-value resistor/service-pad changes.

    The new pad geometry is checked against the installed KiCad stock footprint,
    not accepted merely because the footprint name matches. Nets, value, side,
    schematic identity and all other components retain the original contract.
    """
    actual = {x[0]: x for x in electrical_contract(board)}
    expected = {x[0]: x for x in electrical_contract(baseline)}
    actual, _ = normalize_button_links(board,baseline,actual,expected,electrical_contract)
    assert set(actual) == set(expected), 'Component inventory changed'
    changed = [ref for ref in actual if actual[ref] != expected[ref]]
    assert set(changed) <= {'U1','R2','R3','R4', 'R7', 'R8', 'R9', 'R10', 'R16', 'R17', 'R21', 'R22', 'J4', 'J8', 'TP2'}, 'Unexpected electrical component change: '+str(changed)
    authorized_gpio_remap(board,baseline)
    if not changed:
        return []
    stock_board,stock=canonical_footprint('C:/Program Files/KiCad/10.0/share/kicad/footprints/Resistor_SMD.pretty','R_0402_1005Metric')
    stock_pads = electrical_contract(stock_board)[0][-1]
    shape = lambda pads: [(q[0], *q[2:]) for q in pads]
    native = {f.GetReference():f for f in board.GetFootprints()}
    stock_ratios = {q.GetNumber():q.GetRoundRectRadiusRatio() for q in stock.Pads()}
    replacements = []
    for ref in sorted(changed):
        a, old = actual[ref], expected[ref]
        if ref=='U1':continue # Exact declared pad remap was validated separately.
        if ref=='J4':
            assert old[1:4]==('NTC 103AT-2','SimCircle_RevB:WirePads_1x2_P2.54',''), 'Original NTC wire interface changed'
            assert a[1]=='NTC 103AT-2' and a[3]=='' and a[2] in ('SimCircle_RevB:NTC_WirePads_1x2_P1.50_D0.60','SimCircle_RevB:NTC_WirePads_1x2_P1.50_SMD'), 'Unexpected NTC wire interface replacement'
            assert a[4:6]==old[4:6] and a[4] is True, 'NTC side or schematic identity changed'
            assert [(q[0],q[1]) for q in a[-1]]==[('1','BAT_TS'),('2','GND')], 'NTC pin/net mapping changed'
            ntc_name=a[2].split(':')[1];reference_board,reference=canonical_footprint(ROUTED_FOOTPRINTS,ntc_name)
            assert shape(a[-1])==shape(electrical_contract(reference_board)[0][-1]), 'NTC wire land/drill geometry differs from canonical footprint'
            assert native[ref].GetAttributes()==reference.GetAttributes() and not native[ref].IsDNP(), 'NTC wire feature assembly flags changed'
            replacements.append({'reference':ref,'value':a[1],'old_footprint':old[2],'footprint':a[2],'old_mpn':'','mpn':'','pad_nets_preserved':True,'reason':('Rear NTC solder lands: 1.5 mm pitch, 1.2 mm round lands, no drill/paste/fitted connector; external lead strain relief required' if ntc_name.endswith('_SMD') else 'Compact rear NTC wire pads: 1.5 mm pitch, 1.2 mm round lands and 0.6 mm plated holes; no fitted connector'),'canonical_footprint_sha256':sha(ROUTED_FOOTPRINTS/(ntc_name+'.kicad_mod'))})
            continue
        if ref == 'TP2':
            assert old[1:4]==('BOOT SERVICE','TestPoint:TestPoint_Pad_D1.0mm',''), 'Original BOOT service pad changed'
            assert a[1:4]==('BOOT SERVICE','SimCircle_RevB:BOOT_ProbePad_D0.8mm',''), 'Unexpected BOOT service replacement'
            assert a[4:6]==old[4:6] and a[4] is True, 'BOOT service side or schematic identity changed'
            assert [(q[0],q[1]) for q in a[-1]]==[('1','BOOT')], 'BOOT service pin/net changed'
            reference_board,reference=canonical_footprint(ROUTED_FOOTPRINTS,'BOOT_ProbePad_D0.8mm')
            assert shape(a[-1])==shape(electrical_contract(reference_board)[0][-1]), 'BOOT probe geometry differs from canonical footprint'
            assert native[ref].GetAttributes()==reference.GetAttributes(), 'BOOT probe BOM/position/assembly flags changed'
            replacements.append({'reference':ref,'value':a[1],'old_footprint':old[2],'footprint':a[2],'old_mpn':'','mpn':'','pad_nets_preserved':True,'reason':'Compact rear exposed 0.8 mm BOOT probe pad, no hole or paste; short local service access','canonical_footprint_sha256':sha(ROUTED_FOOTPRINTS/'BOOT_ProbePad_D0.8mm.kicad_mod')})
            continue
        if ref == 'J8':
            assert old[1:4] == ('UART TX RX GND','SimCircle_RevB:WirePads_1x3_P2.54',''), 'Original UART service pads changed'
            uart_name=a[2].split(':')[-1]
            assert a[1]=='UART TX RX GND' and a[3]=='' and a[2] in ('SimCircle_RevB:WirePads_1x3_P1.27','SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD'), 'Unexpected UART service replacement'
            assert a[4:6] == old[4:6] and a[4] is True, 'UART side or schematic identity changed'
            assert [(q[0],q[1]) for q in a[-1]] == [(q[0],q[1]) for q in old[-1]], 'UART pad/net mapping changed'
            reference_board,reference=canonical_footprint(ROUTED_FOOTPRINTS,uart_name)
            assert shape(a[-1]) == shape(electrical_contract(reference_board)[0][-1]), 'Compact UART geometry differs from its canonical footprint'
            assert {q.GetNumber():q.GetRoundRectRadiusRatio() for q in native[ref].Pads()} == {q.GetNumber():q.GetRoundRectRadiusRatio() for q in reference.Pads()}, 'UART land corner geometry changed'
            replacements.append({'reference':ref,'value':a[1],'old_footprint':old[2],'footprint':a[2],
                'old_mpn':'','mpn':'','pad_nets_preserved':True,'reason':('Rear exposed 0.8 mm UART probe pads at 1.27 mm pitch, no holes or paste; fixed remote-button and LCD holes preserved' if 'ProbePads' in uart_name else 'Compact 1.27 mm UART wire service pads; fixed remote-button and LCD holes preserved'),
                'canonical_footprint_sha256':sha(ROUTED_FOOTPRINTS/(uart_name+'.kicad_mod'))})
            continue
        value, old_mpn, new_mpn = (('470','RC0603FR-07470RL','RC1206FR-07470RL' if a[2]=='Resistor_SMD:R_1206_3216Metric' else 'RC0603FR-07470RL') if ref=='R4' else
            ('4.7k','RC0603FR-074K7L','RC0402FR-074K7L') if ref=='R2' else
            ('100k','RC0603FR-07100KL','RC0402FR-07100KL') if ref in ('R3','R16','R17') else
            ('22','RC0402FR-0722RL','RC0603FR-0722RL') if ref in ('R21','R22') else
            ('10k','RC0603FR-0710KL','RC0402FR-0710KL'))
        old_fp,new_fp='Resistor_SMD:R_0603_1608Metric','Resistor_SMD:R_0402_1005Metric'
        wanted_pads,wanted_ratios=stock_pads,stock_ratios
        reason='Smaller same-value resistor to clear local routing'
        front_exception=ref in ('R3','R4') or (ref in ('R16','R17') and not a[4])
        if front_exception:
            if ref=='R4':new_fp='Resistor_SMD:R_1206_3216Metric' if new_mpn=='RC1206FR-07470RL' else old_fp
            front_board,front=canonical_footprint('C:/Program Files/KiCad/10.0/share/kicad/footprints/Resistor_SMD.pretty',new_fp.split(':')[1],False)
            wanted_pads=electrical_contract(front_board)[0][-1]
            wanted_ratios={q.GetNumber():q.GetRoundRectRadiusRatio() for q in front.Pads()}
            reason=('Same-value front 0402 charger-enable pulldown clears local signal escape; original pad nets preserved' if ref in ('R16','R17') else 'Same-value front 0402 Q2 base pulldown removes a long control-net branch' if ref=='R3' else 'Same-value 470 ohm 1206 gate resistor on front provides a wider body crossover; pad nets preserved' if new_mpn=='RC1206FR-07470RL' else 'Existing 470 ohm 0603 gate resistor moves to front with unchanged part and pad nets')
        if ref in ('R21','R22'):
            old_fp,new_fp=new_fp,old_fp
            larger_board,larger=canonical_footprint('C:/Program Files/KiCad/10.0/share/kicad/footprints/Resistor_SMD.pretty','R_0603_1608Metric')
            wanted_pads=electrical_contract(larger_board)[0][-1]
            wanted_ratios={q.GetNumber():q.GetRoundRectRadiusRatio() for q in larger.Pads()}
            reason='Same-value 0603 USB series resistor provides a legal rear routing gap for both charger controls'
        assert old[1:4] == (value, old_fp, old_mpn), ref+' original part mismatch'
        assert a[1:4] == (value, new_fp, new_mpn), ref+' unauthorized replacement'
        assert a[5]==old[5] and old[4] is True and a[4] is (False if front_exception else True), ref+' side or schematic identity changed'
        assert [(q[0],q[1]) for q in a[-1]] == [(q[0],q[1]) for q in old[-1]], ref+' pad/net mapping changed'
        assert shape(a[-1]) == shape(wanted_pads), ref+' replacement differs from stock pad geometry'
        assert {q.GetNumber():q.GetRoundRectRadiusRatio() for q in native[ref].Pads()} == wanted_ratios, ref+' corner radius changed'
        replacements.append({'reference':ref,'value':value,'old_footprint':old[2],'footprint':a[2],
                             'old_mpn':old[3],'mpn':a[3],'pad_nets_preserved':True,
                             'old_side':'Bottom','side':'Top' if front_exception else 'Bottom',
                             'reason':reason})
    return replacements


def placements(b):
    return {f.GetReference(): (f.GetPosition().x, f.GetPosition().y,
                               round(f.GetOrientationDegrees(), 6)) for f in b.GetFootprints()}


def uart_ground_zone_mode(board):
    f=next(f for f in board.GetFootprints() if f.GetReference()=='J8')
    return int(next(q for q in f.Pads() if q.GetNumber()=='3').GetLocalZoneConnection())


def local_courtyard(fp):
    """Canonical courtyard coordinates independent of rigid board placement."""
    fp.BuildCourtyardCaches();poly=fp.GetCourtyard(p.B_CrtYd if fp.IsFlipped() else p.F_CrtYd)
    origin=xy(fp.GetPosition());angle=math.radians(fp.GetOrientationDegrees());result=[]
    for index in range(poly.OutlineCount()):
        chain=poly.COutline(index);points=[]
        for i in range(chain.PointCount()):
            point=xy(chain.CPoint(i));dx,dy=point[0]-origin[0],point[1]-origin[1]
            points.append((round(math.cos(angle)*dx-math.sin(angle)*dy,5),round((math.sin(angle)*dx+math.cos(angle)*dy)*(-1 if fp.IsFlipped() else 1),5)))
        result.append(tuple(sorted(points)))
    return sorted(result)


def edges(b):
    out = []
    for g in b.GetDrawings():
        if g.GetLayer() != p.Edge_Cuts:
            continue
        record = [int(g.GetShape()), xy(g.GetStart()), xy(g.GetEnd()), g.GetWidth()]
        if g.GetShape() == p.SHAPE_T_ARC:
            record.append(xy(g.GetArcMid()))
        elif g.GetShape() == p.SHAPE_T_CIRCLE:
            record.extend([xy(g.GetCenter()), g.GetRadius()])
        out.append(record)
    return sorted(out)


def private_load(src, work, name):
    folder = work / name
    folder.mkdir()
    target = folder / 'board.kicad_pcb'
    shutil.copyfile(src, target)
    pro = Path(src).with_suffix('.kicad_pro')
    shutil.copyfile(pro if pro.exists() else SOURCE / 'simcircle_lcd_mate.kicad_pro',
                    target.with_suffix('.kicad_pro'))
    return p.LoadBoard(str(target))


def polygons(poly):
    def chain(c):
        return [xy(c.CPoint(i)) for i in range(c.PointCount())]
    return [{'shell': chain(poly.COutline(i)),
             'holes': [chain(poly.Hole(i, j)) for j in range(poly.HoleCount(i))]}
            for i in range(poly.OutlineCount())]


def extract(b):
    out = {'parts': [], 'tracks': [], 'zones': [], 'edges': edges(b)}
    for f in b.GetFootprints():
        f.BuildCourtyardCaches()
        side = p.B_Cu if f.IsFlipped() else p.F_Cu
        part = {'ref': f.GetReference(), 'value': f.GetValue(), 'side': b.GetLayerName(side),
                'position': xy(f.GetPosition()), 'pads': [],
                'courtyard': polygons(f.GetCourtyard(p.B_CrtYd if f.IsFlipped() else p.F_CrtYd))}
        for q in f.Pads():
            pad = {'pin': q.GetNumber(), 'net': q.GetNetname(), 'position': xy(q.GetPosition()),
                    'drill': xy(q.GetDrillSize()), 'copper': {}}
            if max(q.GetDrillSize().x,q.GetDrillSize().y)>0:
                hole=q.GetEffectiveHoleShape();segment=hole.GetSeg()
                pad['hole_capsule']={'start':xy(segment.A),'end':xy(segment.B),'width':p.ToMM(hole.GetWidth())}
            for layer in [p.F_Cu, p.B_Cu]:
                if q.IsOnLayer(layer):
                    pad['copper'][b.GetLayerName(layer)] = polygons(q.GetEffectivePolygon(layer))
            part['pads'].append(pad)
        out['parts'].append(part)
    stats = defaultdict(lambda: {'length_mm': 0., 'widths_mm': set(), 'vias': 0, 'tracks': 0})
    for t in b.GetTracks():
        n = t.GetNetname()
        if t.Type() == p.PCB_VIA_T:
            out['tracks'].append({'kind': 'via', 'net': n, 'position': xy(t.GetPosition()),
                'width': p.ToMM(t.GetWidth(p.F_Cu)), 'drill': p.ToMM(t.GetDrillValue())})
            stats[n]['vias'] += 1
        else:
            out['tracks'].append({'kind': 'track', 'net': n, 'layer': b.GetLayerName(t.GetLayer()),
                'start': xy(t.GetStart()), 'end': xy(t.GetEnd()), 'width': p.ToMM(t.GetWidth())})
            stats[n]['tracks'] += 1
            stats[n]['length_mm'] += p.ToMM(t.GetLength())
            stats[n]['widths_mm'].add(round(p.ToMM(t.GetWidth()), 4))
    for value in stats.values():
        value['widths_mm'] = sorted(value['widths_mm'])
        value['length_mm'] = round(value['length_mm'], 4)
    out['net_statistics'] = dict(stats)
    for z in b.Zones():
        if not z.GetIsRuleArea():
            for layer in [p.F_Cu, p.B_Cu]:
                if z.IsOnLayer(layer):
                    out['zones'].append({'net': z.GetNetname(), 'layer': b.GetLayerName(layer),
                        'polygons': polygons(z.GetFilledPolysList(layer))})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', type=Path, default=BASE)
    parser.add_argument('--merge', type=Path, nargs='*', default=[])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--drc', action='store_true')
    parser.add_argument('--allow-moves', action='store_true',
                        help='Permit documented internal placements; preserve all electrical contracts')
    parser.add_argument('--replace-seed',type=Path,nargs=2,action='append',default=[],metavar=('OLD','NEW'),
                        help='Replace only the exact copper delta between two owned seed versions')
    parser.add_argument('--already-removed-net',action='append',default=[],
                        help='Allow an explicitly coordinated common-base removal already applied for this net')
    args = parser.parse_args()
    sources = [BASE, args.board, *args.merge, *[s for pair in args.replace_seed for s in pair]]
    before = {str(f.resolve()): sha(f) for f in sources}
    out = args.output.resolve()
    assert out.parent != SOURCE.resolve(), 'Use a separate output project'
    out.parent.mkdir(parents=True, exist_ok=True)
    assert out.resolve() not in [f.resolve() for f in sources], 'Do not overwrite an input'
    with tempfile.TemporaryDirectory(prefix='simcircle_route_review_') as private:
        private = Path(private)
        baseline = private_load(BASE, private, 'base')
        b = private_load(args.board, private, 'working')
        expected = contract(baseline)
        check = electrical_contract if args.allow_moves else contract
        if args.allow_moves:
            assert_electrical_compatibility(b, baseline)
        else:
            assert check(b) == check(baseline), 'Working footprint/pad/net contract changed'
        assert edges(b) == edges(baseline), 'Working outline changed'
        original_positions = placements(baseline)
        fixed_refs = {'J2', 'J3', 'J5', 'J6', 'J7', 'H1', 'H2'}
        accepted_moves = {r: v for r, v in placements(b).items() if r in original_positions and v != original_positions[r]}
        assert not fixed_refs.intersection(accepted_moves), 'Mechanical interface moved'
        replaced=[]
        delta_seeds=[]
        all_removed=set()
        for delta_index, (old_path,new_path) in enumerate(args.replace_seed):
            old=private_load(old_path,private,'delta_old_'+str(delta_index))
            new=private_load(new_path,private,'delta_new_'+str(delta_index))
            if args.allow_moves:
                assert_electrical_compatibility(old,baseline)
                assert_electrical_compatibility(new,baseline)
            else:
                assert check(old)==check(baseline) and check(new)==check(baseline)
            assert edges(old)==edges(baseline) and edges(new)==edges(baseline)
            old_keys={copper_key(t) for t in old.GetTracks()}
            new_keys={copper_key(t) for t in new.GetTracks()}
            removed=old_keys-new_keys
            all_removed.update(removed)
            delta_seeds.append((new_path,new,new_keys-old_keys,placements(old),{x[0]:x for x in electrical_contract(old)},uart_ground_zone_mode(old)))
            replaced.append({'old':str(old_path),'new':str(new_path),
                       'removed_objects':len(removed),'new_objects':len(new_keys-old_keys)})
        if all_removed:
            found={copper_key(t) for t in b.GetTracks()}
            missing=all_removed-found
            assert all(key[1] in args.already_removed_net for key in missing), 'Expected old seed copper to replace is missing'
            all_removed.intersection_update(found)
            trim_input=private/'trim_input.kicad_pcb'
            trim_output=private/'trim_output.kicad_pcb'
            trim_keys=private/'trim_keys.json'
            p.SaveBoard(str(trim_input),b)
            trim_keys.write_text(json.dumps(sorted(all_removed)))
            subprocess.run([sys.executable,str(ROOT/'tools/trim_simcircle_seed_copper.py'),
                            str(trim_input),str(trim_output),str(trim_keys)],check=True)
            b=private_load(trim_output,private,'trimmed_working')
        existing = {copper_key(t) for t in b.GetTracks()}
        additions = []
        detached_footprints=[]
        seeds=[(source,private_load(source,private,'seed_'+str(i)),None,None,None,None)
               for i,source in enumerate(args.merge)] + delta_seeds
        for source, seed, delta_additions, delta_old_positions, delta_old_contract, old_uart_ground_mode in seeds:
            actual_contract, wanted_contract = check(seed), check(baseline)
            if args.allow_moves:
                assert_electrical_compatibility(seed,baseline)
            elif actual_contract != wanted_contract:
                diffs=[{'ref':x[0],'actual':x,'expected':y} for x,y in zip(actual_contract,wanted_contract) if x!=y]
                raise AssertionError('Seed footprint/pad/net contract changed: '+str(source)+' '+json.dumps(diffs)[:8000])
            assert edges(seed) == edges(baseline), 'Seed outline changed'
            placement_origin=delta_old_positions or original_positions
            origin_contract=delta_old_contract or {x[0]:x for x in electrical_contract(baseline)}
            seed_contract={x[0]:x for x in electrical_contract(seed)}
            board_contract={x[0]:x for x in electrical_contract(b)}
            board_fps={f.GetReference():f for f in b.GetFootprints()}
            seed_fps={f.GetReference():f for f in seed.GetFootprints()}
            if seed_fps['J8'].GetFPIDAsString()==board_fps['J8'].GetFPIDAsString()=='SimCircle_RevB:UART_ProbePads_1x3_P1.27_SMD' and local_courtyard(seed_fps['J8'])!=local_courtyard(board_fps['J8']):
                assert args.allow_moves, 'UART courtyard update requires --allow-moves'
                court_holder,canonical=canonical_footprint(ROUTED_FOOTPRINTS,'UART_ProbePads_1x3_P1.27_SMD',False)
                assert local_courtyard(seed_fps['J8'])==local_courtyard(canonical), 'UART courtyard is not the approved canonical geometry: '+repr((local_courtyard(seed_fps['J8']),local_courtyard(canonical)))
                replacement=p.FOOTPRINT(seed_fps['J8'])
                for pad in replacement.Pads():pad.SetNet(b.FindNet(pad.GetNetname()))
                original=board_fps['J8'];b.Remove(original);detached_footprints.append(original);b.Add(replacement)
                board_fps['J8']=replacement;board_contract['J8']=seed_contract['J8']
            seed_links=authorized_button_links(seed,baseline)
            origin_links=set(BUTTON_LINKS)&set(origin_contract)
            assert not origin_links or seed_links, 'Removing adopted button links is not an authorized delta'
            new_link_refs=set(seed_contract)-set(origin_contract)
            assert not new_link_refs or new_link_refs==set(BUTTON_LINKS), 'Incomplete added link delta'
            if new_link_refs:
                assert args.allow_moves, 'Adding fitted button links requires --allow-moves'
                current_links=set(BUTTON_LINKS)&set(board_contract)
                assert current_links in (set(),set(BUTTON_LINKS)), 'Partial existing button links'
                for record in seed_links:
                    ref=record['reference']
                    if ref in board_contract:
                        assert board_contract[ref]==seed_contract[ref] and placements(b)[ref]==placements(seed)[ref], 'Conflicting added button link: '+ref
                        continue
                    added=p.FOOTPRINT(seed_fps[ref])
                    for pad in added.Pads():
                        name=pad.GetNetname();net=b.FindNet(name)
                        if not net:
                            assert name in {x['button_net'] for x in BUTTON_LINKS.values()}, 'Unexpected link net: '+name
                            net=p.NETINFO_ITEM(b,name);b.Add(net)
                        pad.SetNet(net)
                    b.Add(added)
                for record in seed_links:
                    connector=board_fps[record['connector']]
                    pad=next(q for q in connector.Pads() if q.GetNumber()=='1')
                    assert pad.GetNetname() in (record['mcu_net'],record['button_net']), 'Conflicting button connector split'
                    pad.SetNet(b.FindNet(record['button_net']))
                assert_electrical_compatibility(b,baseline)
                board_contract={x[0]:x for x in electrical_contract(b)}
                board_fps={f.GetReference():f for f in b.GetFootprints()}
            for ref in seed_contract:
                if ref in new_link_refs:continue
                if seed_contract[ref]==origin_contract[ref]:continue
                assert args.allow_moves, 'Package replacement requires --allow-moves'
                if ref=='U1':
                    # Merge the independent atomic charger/LCD groups without
                    # replacing unrelated MCU net assignments from another branch.
                    original_pads={q[0]:q[1] for q in origin_contract[ref][-1]}
                    target_pads={q[0]:q[1] for q in seed_contract[ref][-1]}
                    current_pads={q.GetNumber():q for q in board_fps[ref].Pads()}
                    for pin in original_pads:
                        if original_pads[pin]==target_pads[pin]:continue
                        assert pin in PAD_REMAP, 'Unexpected U1 net delta'
                        pad=current_pads[pin];name=target_pads[pin]
                        assert pad.GetNetname() in (original_pads[pin],name), 'Conflicting U1 pin delta: '+pin
                        net=b.FindNet(name)
                        if not net:
                            assert name in NEW_NC_NETS, 'Unexpected U1 new net: '+name
                            net=p.NETINFO_ITEM(b,name);b.Add(net)
                        pad.SetNet(net)
                    assert_electrical_compatibility(b,baseline)
                    continue
                assert board_contract[ref] in (origin_contract[ref],seed_contract[ref]), 'Conflicting component replacement: '+ref
                if board_contract[ref]==seed_contract[ref]:continue
                replacement=p.FOOTPRINT(seed_fps[ref])
                for pad in replacement.Pads():
                    name=pad.GetNetname();net=b.FindNet(name)
                    if not net:
                        assert ref=='U1' and name in NEW_NC_NETS, 'Unexpected new replacement net: '+name
                        net=p.NETINFO_ITEM(b,name);b.Add(net)
                    pad.SetNet(net)
                original=board_fps[ref];b.Remove(original);detached_footprints.append(original)
                b.Add(replacement)
            original_mode=uart_ground_zone_mode(baseline) if old_uart_ground_mode is None else old_uart_ground_mode
            target_mode=uart_ground_zone_mode(seed)
            if target_mode!=original_mode:
                assert target_mode==int(p.ZONE_CONNECTION_FULL), 'Only the approved J8.3 solid-ground connection may change'
                assert uart_ground_zone_mode(b) in (original_mode,target_mode), 'Conflicting J8.3 ground-zone mode'
                f=next(f for f in b.GetFootprints() if f.GetReference()=='J8')
                next(q for q in f.Pads() if q.GetNumber()=='3').SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
            seed_moves = {r: v for r, v in placements(seed).items() if v != placement_origin.get(r)}
            assert not fixed_refs.intersection(seed_moves), 'Seed mechanical interface moved'
            board_fps = {f.GetReference(): f for f in b.GetFootprints()}
            for ref, pos in seed_moves.items():
                assert args.allow_moves, 'Move requires explicit --allow-moves'
                assert {x[0]:x for x in electrical_contract(seed)}[ref] == {x[0]:x for x in electrical_contract(b)}[ref], 'Use the replacement-footprint board as merge base: '+ref
                current=placements(b)[ref]
                assert current in (placement_origin.get(ref),pos), 'Conflicting move: ' + ref
                accepted_moves[ref] = pos
                f = board_fps[ref]
                f.SetOrientationDegrees(pos[2])
                f.SetPosition(p.VECTOR2I(pos[0], pos[1]))
            count = 0
            for t in seed.GetTracks():
                key = copper_key(t)
                if delta_additions is not None and key not in delta_additions:
                    continue
                if key in existing:
                    continue
                n = b.FindNet(t.GetNetname())
                assert n, 'Unknown seed net'
                if t.Type() == p.PCB_VIA_T:
                    item = p.PCB_VIA(b)
                    item.SetPosition(t.GetPosition())
                    item.SetWidth(t.GetWidth(p.F_Cu))
                    item.SetDrill(t.GetDrillValue())
                    item.SetViaType(p.VIATYPE_THROUGH)
                    item.SetLayerPair(p.F_Cu, p.B_Cu)
                else:
                    item = p.PCB_TRACK(b)
                    item.SetStart(t.GetStart())
                    item.SetEnd(t.GetEnd())
                    item.SetWidth(t.GetWidth())
                    item.SetLayer(t.GetLayer())
                item.SetNet(n)
                item.SetLocked(t.IsLocked())
                b.Add(item)
                existing.add(key)
                count += 1
            additions.append({'source': str(source), 'objects_added': count})
        intended_copper=Counter(copper_key(t) for t in b.GetTracks())
        b.BuildConnectivity()
        if any(not z.GetIsRuleArea() for z in b.Zones()):
            p.ZONE_FILLER(b).Fill(b.Zones())
        assert Counter(copper_key(t) for t in b.GetTracks())==intended_copper, 'Native connectivity/refill changed merged copper geometry or net assignments; inspect conflicting added vias before accepting this merge'
        p.SaveBoard(str(out), b)
        shutil.copyfile(SOURCE / 'simcircle_lcd_mate.kicad_pro', out.with_suffix('.kicad_pro'))
        shutil.copyfile(SOURCE / 'fp-lib-table', out.parent / 'fp-lib-table')
        shutil.copytree(SOURCE / 'SimCircle_RevB.pretty', out.parent / 'SimCircle_RevB.pretty', dirs_exist_ok=True)
        for uart_name in ['WirePads_1x3_P1.27','UART_ProbePads_1x3_P1.27_SMD','BOOT_ProbePad_D0.8mm']:
            if any(f.GetFPIDAsString()=='SimCircle_RevB:'+uart_name for f in b.GetFootprints()):
                shutil.copyfile(ROUTED_FOOTPRINTS/(uart_name+'.kicad_mod'),out.parent/'SimCircle_RevB.pretty'/(uart_name+'.kicad_mod'))
        detail = extract(b)
        report = {'source_hashes': before, 'output': str(out), 'output_sha256': sha(out),
                  'circuit_and_mechanical_interfaces_preserved': True,
                  'authorized_same_value_package_replacements': assert_electrical_compatibility(b,baseline),
                  'authorized_LCD_MATE_gpio_remap': authorized_gpio_remap(b,baseline),
                  'authorized_button_links': authorized_button_links(b,baseline),
                  'all_component_positions_unchanged': not accepted_moves,
                  'authorized_internal_moves': {r: {'before': original_positions.get(r), 'after': pos}
                                                for r, pos in accepted_moves.items()},
                  'copper_objects': len(list(b.GetTracks())), 'additions': additions,
                  'replaced_seed_versions':replaced,
                  'net_statistics': detail['net_statistics']}
        out.with_suffix('.geometry.json').write_text(json.dumps(detail, indent=2) + '\n')
        out.with_suffix('.audit.json').write_text(json.dumps(report, indent=2) + '\n')
    if args.drc:
        drcfile = out.with_suffix('.drc.json')
        subprocess.run([str(CLI), 'pcb', 'drc', '--format', 'json', '--output', str(drcfile), str(out)], check=True)
        drc = json.loads(drcfile.read_text())
        report['native_counts'] = {key: len(drc[key]) for key in ['violations', 'unconnected_items', 'schematic_parity']}
    assert {str(f.resolve()): sha(f) for f in sources} == before, 'An input changed'
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
