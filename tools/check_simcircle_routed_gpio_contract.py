"""Exercise allowed atomic GPIO groups and reject partial/mistaken remaps."""
from pathlib import Path
from itertools import combinations
import json, tempfile
import pcbnew as p
from review_simcircle_lcd_routing import private_load, BASE, assert_electrical_compatibility, sha
from simcircle_lcd_routed_profile import GROUPS, PAD_REMAP
from stage_simcircle_lcd_routed import schematic_gpio_remap

def main():
    digest=sha(BASE);positive=[];negative=[]
    with tempfile.TemporaryDirectory(prefix='mate_gpio_contract_') as tmp:
        root=Path(tmp);base=private_load(BASE,root,'baseline');serial=0
        def make(groups):
            nonlocal serial
            serial+=1;b=private_load(BASE,root,'case'+str(serial))
            pads={q.GetNumber():q for f in b.GetFootprints() if f.GetReference()=='U1' for q in f.Pads() if q.GetNumber()}
            for group in groups:
                for pin in GROUPS[group]:
                    net=PAD_REMAP[pin][1];obj=b.FindNet(net)
                    if not obj or obj.GetNetname()!=net:obj=p.NETINFO_ITEM(b,net);b.Add(obj)
                    pads[pin].SetNet(obj)
            return b,pads
        for n in range(len(GROUPS)+1):
            for groups in combinations(GROUPS,n):
                board,pads=make(groups);assert_electrical_compatibility(board,base);positive.append(list(groups))
        def reject(name,b):
            try:assert_electrical_compatibility(b,base)
            except AssertionError as error:negative.append({'case':name,'rejected':str(error)})
            else:raise AssertionError('Accepted invalid GPIO mutation: '+name)
        for group in GROUPS:
            for pin in sorted(GROUPS[group]):
                b,pads=make(GROUPS);pads[pin].SetNet(b.FindNet(PAD_REMAP[pin][0]));reject('partial '+group+' pad '+pin,b)
        b,pads=make(GROUPS);pads['40'].SetNet(b.FindNet('GND'));reject('unrelated pad40 net',b)
        b,pads=make(GROUPS);pads['38'].SetSize(p.VECTOR2I(pads['38'].GetSize().x+10000,pads['38'].GetSize().y));reject('changed pad38 geometry',b)
    schematic=BASE.with_suffix('.kicad_sch').read_text(encoding='utf-8')
    assert schematic_gpio_remap(schematic_gpio_remap(schematic),reverse=True)==schematic
    assert sha(BASE)==digest
    report={'status':'PASS','allowed_group_combinations':positive,'negative_cases':negative,
            'schematic_exact_round_trip':True,'baseline_unchanged':True}
    dest=BASE.parents[2]/'../tmp/lcd_mate_routing/final_gpio_contract.json'
    dest=dest.resolve();dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'PASS','allowed':len(positive),'rejected':len(negative),'report':str(dest)}))

if __name__=='__main__':main()
