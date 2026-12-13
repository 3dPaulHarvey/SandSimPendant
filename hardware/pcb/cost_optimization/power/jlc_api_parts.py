"""Public read-only component API; filtered evidence excludes signed asset URLs."""
from pathlib import Path
import urllib.request,json,datetime,hashlib,sys,time
BASE=Path(__file__).resolve().parent
FIELDS='componentModelEn componentBrandEn componentSpecificationEn componentLibraryType assemblyMode preMinPurchaseNum minPurchaseNum miniNumLimit stockCount overseasStockCount canPresaleNumber initialPrice xrayFlag fixtureFlag dataManualOfficialLink dataManualUrl lossNumber largeUsageLossRatio leastPatchNumber'.split()
def fetch(code):
    url='https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode='+code
    with urllib.request.urlopen(url,timeout=30) as r: raw=r.read();date=r.headers.get('Date')
    body=json.loads(raw);d=body['data'];assert body['code']==200 and d['componentCode']==code
    tiers=[{'min_qty':x['startNumber'],'max_qty':x['endNumber'],'unit_usd':x['productPrice']} for x in d.get('prices',[])]
    price=lambda q: next((p['unit_usd'] for p in tiers if p['min_qty']<=q and (p['max_qty']<0 or p['max_qty']>=q)),None)
    out={'code':code,'source_url':url,'part_page':'https://jlcpcb.com/partdetail/'+code,'fetched_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'server_http_date':date,'response_sha256':hashlib.sha256(raw).hexdigest(),'info':{k:d.get(k) for k in FIELDS},'price_tiers':tiers,'prices_at_quantity':{str(q):price(q) for q in [5,10,25,50]},'stock_status':'Public JLC API reported stock; unreserved snapshot. preMinPurchaseNum is pre-purchase minimum, distinct from minPurchaseNum and leastPatchNumber.'}
    (BASE/(code+'.json')).write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
    return out
if __name__=='__main__':
    for code in sys.argv[1:]:
        try:
            r=fetch(code);print(json.dumps({'code':code,'info':r['info'],'prices':r['prices_at_quantity']}),flush=True)
        except Exception as e: print(json.dumps({'code':code,'error':str(e)}),flush=True)
        time.sleep(.7)
