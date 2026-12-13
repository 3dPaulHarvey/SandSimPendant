from pathlib import Path
import json,csv,sys,collections,concurrent.futures
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[4]
sys.path.insert(0,str(ROOT/'hardware/pcb/cost_optimization/power'))
import jlc_api_parts
jlc_api_parts.BASE=OUT/'catalog'
jlc_api_parts.BASE.mkdir(exist_ok=True)
rows=list(csv.DictReader((OUT.parent/'jlc_bom.csv').open(encoding='utf-8-sig')))
parts={}
for r in rows:
    code=r['LCSC Part #'];p=parts.setdefault(code,{'refs':[],'mpn':r['Manufacturer Part'],'footprints':[]})
    p['refs']+=r['Designator'].split(',')
    if r['Footprint'] not in p['footprints']:p['footprints'].append(r['Footprint'])
def collect(code):
    try:
        if '--cached' in sys.argv:
            return code,json.loads((OUT/'catalog'/f'{code}.json').read_text(encoding='utf-8')),None
        return code,jlc_api_parts.fetch(code),None
    except Exception as e:return code,None,str(e)
errors=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for code,d,err in pool.map(collect,parts):
    p=parts[code]
    if err:errors.append({'code':code,'error':err});continue
    p['catalog']=d
    p['mpn_matches']=p['mpn']==d['info']['componentModelEn']
    p['qty_for_50_boards']=50*len(p['refs'])
    stock=d['info'].get('canPresaleNumber')
    p['reported_stock_covers_50_usage']=isinstance(stock,(int,float)) and stock>=p['qty_for_50_boards']
    print(json.dumps({'code':code,'match':p['mpn_matches'],'stock':stock,'needed50':p['qty_for_50_boards'],'mode':d['info']['assemblyMode']}),flush=True)
result={'unique_codes':len(parts),'fitted_references':sum(len(x['refs']) for x in parts.values()),'errors':errors,
    'identity_mismatches':[code for code,p in parts.items() if p.get('mpn_matches') is False],
    'stock_shortfall_at_50_usage':[code for code,p in parts.items() if p.get('reported_stock_covers_50_usage') is False],
    'note':'Read-only public catalog snapshot. No stock reserved, BOM/PCBA order acceptance not established. Allow for order-specific loss and minimum purchase quantities.',
    'parts':parts}
(OUT/'sourcing_audit.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='parts'},indent=2))
