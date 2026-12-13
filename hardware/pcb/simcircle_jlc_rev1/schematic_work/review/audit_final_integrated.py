"""Independent native PCB/manifest/BOM check. Does not change the main board."""
from pathlib import Path
import argparse,json,csv,hashlib,collections,pcbnew as p
OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--board',type=Path,required=True);ap.add_argument('--manifest',type=Path,default=OUT.parent/'design.json');ap.add_argument('--bom',type=Path,default=OUT.parent/'jlc_bom.csv');ap.add_argument('--output',type=Path,default=OUT/'final_integrated_identity_audit.json');args=ap.parse_args()
raw=args.board.read_bytes();b=p.LoadBoard(str(args.board));design=json.loads(args.manifest.read_text())
parts={x['ref']:x for x in design['parts']};fps={f.GetReference():f for f in b.GetFootprints()};issues=[]
for ref in set(parts)-set(fps):issues.append({'type':'missing_footprint','ref':ref})
for ref in set(fps)-set(parts):issues.append({'type':'extra_footprint','ref':ref})
fact=[]
for ref,d in parts.items():
  if ref not in fps:continue
  f=fps[ref]
  if f.GetFPIDAsString()!=d['footprint']:issues.append({'type':'footprint_id','ref':ref,'actual':f.GetFPIDAsString(),'expected':d['footprint']})
  if f.GetPath().AsString()!=d['schematic_path']:issues.append({'type':'schematic_path','ref':ref,'actual':f.GetPath().AsString(),'expected':d['schematic_path']})
  actual=collections.defaultdict(set)
  for pad in f.Pads():
    if pad.GetNumber() and (pad.IsOnLayer(p.F_Cu) or pad.IsOnLayer(p.B_Cu)):actual[pad.GetNumber()].add(pad.GetNetname())
  for pin in set(actual)|set(d['pins']):
    if pin not in d['pins']:issues.append({'type':'extra_copper_pad_number','ref':ref,'pin':pin});continue
    if pin not in actual:issues.append({'type':'missing_copper_pad','ref':ref,'pin':pin});continue
    wanted=d['pins'][pin]
    if wanted is None:
      if any(n and not n.startswith('unconnected-(') for n in actual[pin]):issues.append({'type':'NC_connected','ref':ref,'pin':pin,'actual':list(actual[pin])})
    elif actual[pin]!={wanted}:issues.append({'type':'pad_net','ref':ref,'pin':pin,'actual':list(actual[pin]),'expected':wanted})
  if d.get('jlc_code'):
    fact.append(ref)
    if not f.IsFlipped():issues.append({'type':'factory_part_front','ref':ref})
    if not f.GetAttributes() & p.FP_SMD:issues.append({'type':'factory_part_not_SMD','ref':ref})
    for name,val in [('MPN',d['mpn']),('LCSC',d['jlc_code'])]:
      field=f.GetField(name)
      if not field or field.GetText()!=val:issues.append({'type':'sourcing_field','ref':ref,'field':name,'expected':val,'actual':field.GetText() if field else None})
rows=list(csv.DictReader(args.bom.open(encoding='utf-8-sig')));seen=[]
for row in rows:
    refs=row['Designator'].split(',');seen+=refs
    if int(row['Quantity'])!=len(refs):issues.append({'type':'BOM_quantity','refs':refs})
    for ref in refs:
      d=parts.get(ref,{})
      for field,key in [('LCSC Part #','jlc_code'),('Manufacturer Part','mpn'),('Footprint','footprint')]:
        if row[field]!=d.get(key):issues.append({'type':'BOM_part_identity','ref':ref,'field':field,'actual':row[field],'expected':d.get(key)})
if set(seen)!=set(fact):issues.append({'type':'BOM_reference_inventory','missing':sorted(set(fact)-set(seen)),'extra':sorted(set(seen)-set(fact))})
duplicates=[r for r,n in collections.Counter(seen).items() if n!=1]
if duplicates:issues.append({'type':'BOM_duplicate_references','refs':duplicates})
usb=fps.get('J2');usb_drills=[]
if usb:
  usb_drills=[{'pad':x.GetNumber(),'type':'NPTH' if x.GetAttribute()==p.PAD_ATTRIB_NPTH else 'PTH','drill':[p.ToMM(x.GetDrillSize().x),p.ToMM(x.GetDrillSize().y)]} for x in usb.Pads() if max(x.GetDrillSize().x,x.GetDrillSize().y)>0]
  if usb_drills!=[{'pad':'','type':'NPTH','drill':[.65,.65]}]*2:issues.append({'type':'USB_drill_contract','actual':usb_drills})
out={'status':'PASS' if not issues else 'FAIL','board':str(args.board),'board_sha256':hashlib.sha256(raw).hexdigest(),'footprints':len(fps),'manifest_parts':len(parts),'factory_SMT_count':len(fact),'BOM_rows':len(rows),'BOM_refs':len(seen),'USB_drills':usb_drills,'issues':issues,'main_board_unchanged':args.board.read_bytes()==raw}
args.output.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
raise SystemExit(0 if not issues else 1)
