"""JLC-02 sourcing review. Never uploads files, credentials, footprints, or nets.
The only POST is a public quantity calculator with anonymous counts/allowances.
Run without options to regenerate CSVs from the local timestamped snapshot.
"""
from pathlib import Path
import sys,csv,json,time,math,datetime,hashlib,collections,urllib.request,argparse,copy
here=Path(__file__).resolve().parent
base=here.parents[1]/"simcircle_jlc_rev1"
url='https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode='
qtyurl='https://jlcpcb.com/api/overseas-core-platform/shoppingCart/smtGood/calculateComponentOrderQty'
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(path,obj):path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def table(path,records):
 with path.open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,list(records[0]));w.writeheader();w.writerows(records)
def price(d,q):
 return next(p[2] for p in d['tiers'] if p[0]<=q and (p[1] in (None,-1,0) or q<=p[1]))
def fetch(req):
 for attempt in range(3):
  try:
   with urllib.request.urlopen(req,timeout=24) as f:
    raw=f.read();r=json.loads(raw)
    if r['code']!=200 or r['data'] is None:raise ValueError('Missing catalog/quantity response')
    return r['data'],dict(utc=utc(),server_date=f.headers.get('Date'),response_sha256=sha(raw))
  except Exception:
   if attempt==2:raise
   time.sleep(4+4*attempt)
def getdata(c):
 x,meta=fetch(url+c)
 assert c==x['componentCode']
 keys='componentModelEn componentBrandEn componentSpecificationEn componentLibraryType assemblyMode componentProductType minPurchaseNum preMinPurchaseNum leastPatchNumber lossNumber encapsulationNumber largeUsageLossRatio stockCount canPresaleNumber overseasStockCount xrayFlag fixtureFlag'.split()
 return {**meta,'source':url+c,**{k:x.get(k) for k in keys},'tiers':[[p['startNumber'],p['endNumber'],p['productPrice']] for p in x['prices']]}
src=base/'assembly/jlc_bom.csv'
old=list(csv.DictReader(src.open(encoding='utf-8-sig')))
code='LCSC Part #';mpn='Manufacturer Part'
changes={'C5143397':('J2','C42400246','HYCW445-USBC16-730B','SMD 16-contact / 4 SMT shell anchors / 2 pegs'),
 'C54313':('U3','C528622','BQ24232RGTR','TI RGT-16 3x3 exposed pad'),
 'C3288646':('U2','C2879807','ICM-42607-C','LGA-14 2.5x3 mm')}
def refs(rows):
 result={}
 for r in rows:
  rr=r['Designator'].split(',')
  assert len(rr)==int(r['Quantity'])
  for ref in rr:
   assert ref not in result
   result[ref]=r[code]
 return result
cand=[]
for r in copy.deepcopy(old):
 if r[code] in changes:
  ref,r[code],r[mpn],r['Footprint']=changes[r[code]]
  assert ref==r['Designator']
  r['Comment']=r[mpn]
 elif r[code]=='C22994':
  assert r['Designator']=='R14' and '0603' in r['Footprint']
  continue
 elif r[code]=='C23162':
  assert r['Designator']=='R11,R12' and '0603' in r['Footprint']
  r.update(Designator='R11,R12,R14',Quantity='3',Comment='4.7k 1%')
 cand.append(r)
oldrefs,newrefs=refs(old),refs(cand)
assert len(oldrefs)==len(newrefs)==72 and set(oldrefs)==set(newrefs)
assert {k for k in oldrefs if oldrefs[k]!=newrefs[k]}=={'R14','U2','U3','J2'}
assert len(cand)==len(set(newrefs.values()))==40
assert len(old)==41
pairs={r[code]:r[mpn] for r in old+cand}
assert len(pairs)==44
sizes=(10,25,50)
args=argparse.ArgumentParser()
args.add_argument('--refresh',action='store_true')
refresh=args.parse_args().refresh
snap=here/'catalog_snapshot.json'
if refresh:
 data={}
 for c in pairs:
  data[c]=getdata(c)
  time.sleep(.52)
else:
 cached=json.loads(snap.read_bytes())
 data=cached['catalog']
 assert cached['source_bom_sha256']==sha(src.read_bytes())
for c,x in data.items():
 assert x['componentModelEn']==pairs[c],(c,pairs[c],x['componentModelEn'])
 assert x['componentProductType'] in [0,2] and x['assemblyMode']=='smtWeld',(c,x)
tasks=[];labels=[]
for n in sizes:
 for mode,rows in [('Current',old),('Candidate',cand)]:
  for r in rows:
   x=data[r[code]]; m=int(r['Quantity'])
   tasks.append(dict(assemblySide='single',pasteNumber=n,componentDesignator=m,lossNumber=x['lossNumber'],leastPatchNumber=x['leastPatchNumber'],encapsulationNumber=x['encapsulationNumber']))
   labels.append((n,mode,r))
if refresh:
 qs,meta=fetch(urllib.request.Request(qtyurl,data=json.dumps(tasks).encode(),headers={'Content-Type':'application/json'},method='POST'))
 dump(snap,dict(source_bom_sha256=sha(src.read_bytes()),catalog=data,calculator=dict(**meta,url=qtyurl,input=tasks,output=qs)))
else:
 assert tasks==cached['calculator']['input']
 qs=cached['calculator']['output']
assert len(qs)==len(labels)
lines=[];summary=[]
for (n,mode,r),q,task in zip(labels,qs,tasks):
 c=r[code];x=data[c];m=int(r['Quantity']);fitted=n*m
 p=max(q,x['minPurchaseNum'] or 0)
 assert fitted<=p
 stock=min(x['stockCount'],x['canPresaleNumber'])
 lines.append(dict(batch=n,scenario=mode,designators=r['Designator'],code=c,mpn=r[mpn],per_board=m,fitted=fitted,calc_qty=q,budget_qty=p,extra=p-fitted,available=stock,headroom=stock-p,unit_usd=price(x,p),fitted_usd=round(price(x,fitted)*fitted,6),budget_usd=round(price(x,p)*p,6),part_url='https://jlcpcb.com/partdetail/'+c))
for n in sizes:
 for mode in ['Current','Candidate']:
  a=[s for s in lines if s['scenario']==mode and s['batch']==n]
  def total(k):return round(sum(i[k] for i in a),6)
  assert total('fitted')==72*n
  worst=min(a,key=lambda j:j['available']/j['budget_qty'])
  summary.append(dict(batch=n,scenario=mode,codes=len(a),fitted=total('fitted'),purchased_model=total('budget_qty'),fitted_usd=total('fitted_usd'),model_usd=total('budget_usd'),purchased_usd_board=round(total('budget_usd')/n,5),shortages=[j['code'] for j in a if j['headroom']<0],least_cover=worst['code'],coverage=round(worst['available']/worst['budget_qty'],2),xray=[j['code'] for j in a if data[j['code']]['xrayFlag']],standard_only=[j['code'] for j in a if data[j['code']]['componentProductType']==2]))
notes={'J2':'New land pattern and placement verification required. Do not reuse old CPL.',
 'U2':'Same pin map. Firmware must support WHO_AM_I 0x61 and fresh calibration.',
 'U3':'Check load peaks, protection fault margin, NTC, USB100 and mask/stencil.',
 'R11,R12,R14':'R14 replaces C22994. All three use existing C23162. USB limit stays LOW/LOW.',
 'Q4,Q5':'Verify gate/source/thermal pads with JLC. Retain exact MPN.',
 'U1':'Preserve thermal mask islands and segmented paste.'}
review=[]
for r in cand:
 c=r[code];x=data[c]
 row=dict(References=r['Designator'],Qty_per_board=int(r['Quantity']),Value=r['Comment'],Manufacturer=x['componentBrandEn'],MPN=r[mpn],JLC_code=c,Package=x['componentSpecificationEn'],Supply='JLCPCB stock / bottom SMT',Library='Basic' if x['componentLibraryType']=='base' else 'Extended',Service='Standard only' if x['componentProductType']==2 else 'Economic or Standard',Xray_flag=x['xrayFlag'],Available=min(x['stockCount'],x['canPresaleNumber']))
 for n in sizes:
  j=next(v for v in lines if v['batch']==n and v['scenario']=='Candidate' and v['code']==c)
  row.update({f'Buy_{n}':j['budget_qty'],f'Unit_USD_{n}':j['unit_usd'],f'Batch_USD_{n}':j['budget_usd']})
 row.update(Review=notes.get(r['Designator'],'Retain'),Link='https://jlcpcb.com/partdetail/'+c)
 review.append(row)
table(here/'parts_and_prices.csv',review)
table(here/'purchasing_details.csv',lines)
table(here/'JLC02_BOM_quote_only.csv',[{k:r[k] for k in ['Comment','Designator','Footprint',code,mpn,'Quantity']} for r in cand])
dump(here/'summary.json',dict(status='Pre-route review only. No PCB/CPL release. Unreserved inventory.',snapshot_utc=[min(i['utc'] for i in data.values()),max(i['utc'] for i in data.values())],prices='USD. Single-side calculator quantity or higher ordinary MOQ where given. Excludes factory fees, shipping and tax.',changed=[dict(ref=k,old=oldrefs[k],new=newrefs[k]) for k in sorted(oldrefs) if oldrefs[k]!=newrefs[k]],services=dict(collections.Counter(r['Library'] for r in review)),batches=summary))
for s in summary:print(s)
if any(s['shortages'] for s in summary):sys.exit("See stock shortages")
