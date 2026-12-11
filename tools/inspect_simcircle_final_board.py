"""Extract native final copper and verify preserved contracts without resaving it."""
from pathlib import Path
import argparse,hashlib,json,tempfile
from review_simcircle_lcd_routing import private_load,extract,assert_electrical_compatibility,authorized_gpio_remap,authorized_button_links,placements,edges,BASE

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--board',type=Path,required=True);arg.add_argument('--output',type=Path,required=True)
    a=arg.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    source_hash=sha(a.board);baseline_hash=sha(BASE)
    with tempfile.TemporaryDirectory(prefix='mate_final_inspect_') as temp:
        b=private_load(a.board,Path(temp),'final');base=private_load(BASE,Path(temp),'original')
        replacements=assert_electrical_compatibility(b,base)
        assert edges(b)==edges(base),'Mechanical outline changed'
        now,old=placements(b),placements(base)
        fixed=['J2','J3','J5','J6','J7','H1','H2']
        assert all(now[ref]==old[ref] for ref in fixed),'Fixed interface moved'
        assert b.GetCopperLayerCount()==2
        geom=extract(b)
        geom['source_board']={'path':str(a.board.resolve()),'sha256':source_hash,'saved_without_refill':True}
        report={'source_board_sha256':source_hash,'baseline_board_sha256':baseline_hash,
                'electrical_contract_preserved':True,'outline_preserved':True,'fixed_interfaces':fixed,
                'authorized_same_value_package_replacements':replacements,
                'authorized_LCD_MATE_gpio_remap':authorized_gpio_remap(b,base),
                'authorized_button_links':authorized_button_links(b,base),
                'copper_layers':2,'footprint_count':len(now),
                'internal_moves':{ref:{'original':old[ref],'routed':pos} for ref,pos in now.items() if ref in old and pos!=old[ref]},
                'native_source_was_not_resaved':True}
        (a.output/'board.geometry.json').write_text(json.dumps(geom,indent=2)+'\n',encoding='utf-8')
        (a.output/'native_contract_audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    assert sha(a.board)==source_hash and sha(BASE)==baseline_hash
    print(json.dumps({'source_sha256':source_hash,'contracts':'PASS','output':str(a.output)}))

if __name__=='__main__':main()
