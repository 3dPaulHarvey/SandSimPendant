"""Exact optional two-link circuit addition for the remote game buttons."""
from pathlib import Path
import copy, uuid

PACKAGES={
    'Resistor_SMD:R_0805_2012Metric':{'mpn':'RC0805JR-070RL','body_max_mm':[2.1,1.35,.6]},
    'Resistor_SMD:R_0603_1608Metric':{'mpn':'RC0603JR-070RL','body_max_mm':[1.7,.95,.55]},
}
# Backward-compatible defaults for draft generators. Records always use the
# actual validated package, which may differ between the two fitted links.
FOOTPRINT='Resistor_SMD:R_0805_2012Metric'
MPN=PACKAGES[FOOTPRINT]['mpn']
DATASHEET='https://www.yageogroup.com/component-documentation/download/specsheet/'+MPN
LINKS={
    'R29':{'connector':'J6','mcu_net':'GAME1','button_net':'GAME1_BUTTON'},
    'R30':{'connector':'J7','mcu_net':'GAME2','button_net':'GAME2_BUTTON'},
}
_CANONICAL={}

def _canonical(package):
    """Keep native stock holders alive for the full inspection/merge process."""
    import pcbnew as p
    if package not in _CANONICAL:
        holder=p.BOARD();fp=p.FootprintLoad('C:/Program Files/KiCad/10.0/share/kicad/footprints/Resistor_SMD.pretty',package.split(':')[1]);assert fp
        holder.Add(fp);_CANONICAL[package]=(holder,fp)
    return _CANONICAL[package]

def normalize_contract(board,baseline,actual,expected,electrical_contract):
    """Verify complete links, then normalize only their explicitly split nets."""
    import pcbnew as p
    assert len(actual)==len(list(board.GetFootprints())), 'Duplicate footprint reference'
    assert set(expected)<=set(actual),'An original component is missing'
    refs=set(actual)-set(expected)
    if not refs:return actual,[]
    assert refs==set(LINKS),'Only the complete R29/R30 button link pair may be added'
    native={f.GetReference():f for f in board.GetFootprints()}
    lib=Path('C:/Program Files/KiCad/10.0/share/kicad/footprints/Resistor_SMD.pretty')
    shape=lambda pads:sorted((q[0],*q[2:]) for q in pads)
    old_paths={row[5] for row in expected.values()};new_paths=set();result=dict(actual);records=[]
    root_prefix=expected['R28'][5].rsplit('/',1)[0]
    for ref,spec in LINKS.items():
        row=actual[ref];f=native[ref]
        assert row[2] in PACKAGES,(ref,'Unexpected link footprint')
        package=PACKAGES[row[2]]
        holder,canonical=_canonical(row[2])
        wanted=shape(electrical_contract(holder)[0][-1])
        assert row[1:5]==('0',row[2],package['mpn'],False),(ref,'Unexpected link part, value or side')
        assert shape(row[-1])==wanted,(ref,'Link land geometry differs from stock footprint')
        assert sorted((q.GetNumber(),q.GetRoundRectRadiusRatio()) for q in f.Pads())==sorted((q.GetNumber(),q.GetRoundRectRadiusRatio()) for q in canonical.Pads()),(ref,'Link corner geometry changed')
        assert [(q[0],q[1]) for q in row[-1]]==[('1',spec['mcu_net']),('2',spec['button_net'])]
        assert f.GetAttributes()==canonical.GetAttributes() and not f.IsDNP() and not f.IsExcludedFromBOM() and not f.IsExcludedFromPosFiles(),(ref,'Link must be fitted SMT in BOM and positions')
        assert row[5].rsplit('/',1)[0]==root_prefix and row[5] not in old_paths|new_paths,(ref,'Invalid link schematic identity')
        uuid.UUID(row[5].rsplit('/',1)[1]);new_paths.add(row[5])
        connector=spec['connector'];cr=result[connector];pads=[]
        for q in cr[-1]:
            if q[0]=='1':
                assert q[1]==spec['button_net'],(connector,'Missing exact link net split')
                q=(q[0],spec['mcu_net'],*q[2:])
            pads.append(q)
        result[connector]=(*cr[:-1],sorted(pads));del result[ref]
        members=sorted((rr,q[0]) for rr,rrrow in actual.items() for q in rrrow[-1] if q[1]==spec['button_net'])
        assert members==sorted([(ref,'2'),(connector,'1')]),(ref,'Unexpected split-net pad membership')
        records.append({'reference':ref,'value':'0','mpn':package['mpn'],'footprint':row[2],'side':'Top',
            'position_mm':[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],'orientation_deg':f.GetOrientationDegrees(),
            'schematic_path':row[5],'pins':{'1':spec['mcu_net'],'2':spec['button_net']},**spec,
            'body_max_mm':package['body_max_mm'],'solder_height_allowance_mm':.15,
            'datasheet':'https://www.yageogroup.com/component-documentation/download/specsheet/'+package['mpn']})
    return result,records

def graph_with_links(graph,records):
    result={net:list(nodes) for net,nodes in graph.items()}
    if not records:return result
    assert {r['reference'] for r in records}==set(LINKS)
    for ref,spec in LINKS.items():
        node=(spec['connector'],'1');assert node in result[spec['mcu_net']]
        result[spec['mcu_net']].remove(node);result[spec['mcu_net']].append((ref,'1'))
        assert spec['button_net'] not in result
        result[spec['button_net']]=[node,(ref,'2')]
    return {net:sorted(nodes) for net,nodes in result.items()}

def manifest_parts(records):
    return [{'ref':r['reference'],'value':'0','mpn':r['mpn'],'footprint':r['footprint'],'pins':r['pins'],
             'block':'INTERFACE','assembly_kind':'SMT component','dnp':False} for r in records]
