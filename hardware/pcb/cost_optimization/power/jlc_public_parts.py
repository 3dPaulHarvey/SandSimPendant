"""Read public JLC part-page payloads; no uploads, authentication or purchase."""
from pathlib import Path
import urllib.request, re, json, datetime, hashlib, sys, concurrent.futures
BASE=Path(__file__).resolve().parent
def fetch(code):
    url='https://jlcpcb.com/partdetail/'+code
    with urllib.request.urlopen(url,timeout=35) as r:
        raw=r.read();server_date=r.headers.get('Date')
    html=raw.decode('utf-8')
    flight=''.join(json.loads(m) for m in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)',html))
    decoder=json.JSONDecoder();records=[]
    for m in re.finditer(r'(?<![\w])([0-9a-f]+):(?=[\[{])',flight):
        try:obj,_=decoder.raw_decode(flight[m.end():])
        except ValueError:continue
        if isinstance(obj,dict) and obj.get('componentCode')==code:records.append(obj)
    info={}
    for record in records:
        for key in ['componentModelEn','componentBrandEn','componentSpecificationEn','componentLibraryType','assemblyMode','preMinPurchaseNum','miniNumLimit','overseasStockCount','canPresaleNumber','initialPrice','xrayFlag','fixtureFlag','dataManualOfficialLink','dataManualUrl','lossNumber','largeUsageLossRatio','leastPatchNumber']:
            if key in record:info[key]=record[key]
    prices=sorted({(o['startNumber'],o['endNumber'],o['productPrice']) for o in records if 'productPrice' in o})
    result={'code':code,'source_url':url,'fetched_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'server_http_date':server_date,'response_sha256':hashlib.sha256(raw).hexdigest(),'info':info,'price_tiers':[{'min_qty':a,'max_qty':b,'unit_usd':v} for a,b,v in prices],'prices_at_quantity':{},'stock_status':'UNVERIFIED: overseasStockCount alone is not local assembly warehouse stock.'}
    for qty in [5,10,25,50]:
        tier=next((v for a,b,v in prices if a<=qty and (b<0 or qty<=b)),None)
        result['prices_at_quantity'][str(qty)]=tier
    (BASE/(code+'.json')).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for code,res in zip(sys.argv[1:],pool.map(fetch,sys.argv[1:])):
            print(json.dumps({'code':code,'info':res['info'],'prices':res['prices_at_quantity']}),flush=True)
