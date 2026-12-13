"""Build an offline, single-file sourcing review. Check the cross-report invariants."""
from pathlib import Path
import csv,json,hashlib,html,base64
from collections import Counter
H=Path(__file__).resolve().parent
P=H/'procurement'
def load(n):return json.loads((H/n).read_bytes())
def esc(s):return html.escape(str(s),quote=True)
pr=load('procurement/summary.json')
via=load('vias/summary.json')
u=load('usb/native_drc.json')
imu=load('imu/imu_results.json')
po=load('power/calculated_limits.json')
f=H.parent/'simcircle_jlc_rev1'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert digest(f/'simcircle_jlc_rev1.kicad_pcb')==via['source_sha256']==u['source_sha256']['simcircle_jlc_rev1.kicad_pcb']
assert all(digest(f/n)==d for n,d in u['source_sha256'].items() if (f/n).is_file())
assert digest(f/'assembly/jlc_bom.csv')==load('procurement/catalog_snapshot.json')['source_bom_sha256']
assert len(imu['host']['runs'])==4 and all(x['status']=='pass' for x in imu['host']['runs'])
assert imu['inputs_unchanged']
a=next(z for z in u['cases'] if z['case']=='center_forward_045')
assert a['untouched_segments']==1825 and not any(a[k] for k in ('violations','parity_errors','unconnected'))
assert all(r['violations']==n for r,n in [(next(x for x in via['cases'] if x['case']==k),v) for k,v in [('uniform_045',0),('uniform_049',143),('uniform_050',259),('uniform_045_original_rules',88)]])
parts=list(csv.DictReader((P/'parts_and_prices.csv').open(encoding='utf-8-sig')))
bom=list(csv.DictReader((P/'JLC02_BOM_quote_only.csv').open(encoding='utf-8-sig')))
assert len(parts)==len(bom)==40
assert all(q['Footprint'] and q['Comment'] for q in bom)
assert all((q['Manufacturer Part'],q['LCSC Part #'],q['Designator'])==(r['MPN'],r['JLC_code'],r['References']) for q,r in zip(bom,parts))
assert len({i for row in parts for i in row['References'].split(',')})==sum(int(p['Qty_per_board']) for p in parts)==72
s={x['batch']:x for x in pr['batches'] if x['scenario']=='Candidate'}
assert all(not r['shortages'] and not r['xray'] and r['standard_only']==['C2879807'] for r in s.values())
assert all(abs(s[n]['model_usd']-sum(float(r[f'Batch_USD_{n}']) for r in parts))<1e-5 for n in s)
rows=''
for r in sorted(parts,key=lambda r:-float(r['Batch_USD_25'])):
 highlight=' class="edit"' if r['References'] in ['U2','U3','J2','R11,R12,R14'] else ''
 cols=''.join('<td>'+esc(k)+'</td>' for k in [r['References'].replace(',',', '),r['Qty_per_board']])
 cols+='<td><b>'+esc(r['MPN'])+'</b><small>'+esc(r['Manufacturer'])+' · '+esc(r['Package'])+'</small></td>'
 cols+='<td><a href="'+esc(r['Link'])+'" target="_blank" rel="noopener">'+esc(r['JLC_code'])+'</a><small>'+esc(r['Library'])+'</small></td>'
 cols+=f"<td>{int(r['Available']):,}</td>"
 for q in (10,25,50):
  cols+=f'''<td class="q q{q}">{r[f"Buy_{q}"]}</td><td class="q q{q}">{float(r[f"Unit_USD_{q}"]):.4f}</td><td class="q q{q}"><b>{float(r[f"Batch_USD_{q}"]):.3f}</b></td>'''
 rows+='<tr'+highlight+'>'+cols+'</tr>\n'
svg=base64.b64encode((H/'usb/J2_overlay.svg').read_bytes()).decode()
cards=''.join(f"""<button type="button" class="choice" data-q="{q}" aria-pressed="{str(q==25).lower()}">{q} boards &nbsp; / &nbsp; {'$%.2f'%s[q]['model_usd']}<small>{s[q]['fitted']:,} placed · {s[q]['purchased_model']:,} budgeted · {'$%.2f'%s[q]['purchased_usd_board']} per board</small></button>""" for q in (10,25,50))
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SimCircle • JLC-02 sourcing review</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#142c41;background:#f4f7f9;font:16px/1.5 'Segoe UI',sans-serif}main{max-width:1160px;margin:auto;padding:24px}
header{background:#102b42;border-radius:14px;padding:29px 32px;color:white}header p{color:#d5e7ed;margin:6px 0}h1{font-size:clamp(29px,4vw,42px);letter-spacing:-1px;margin:8px 0 0;line-height:1.12}
h2{font-size:23px;line-height:1.17;margin:29px 0 12px}h3{font-size:17px;line-height:1.2;margin:8px 0}p{margin:.6em 0}a{color:#006e79;font-weight:600}small{display:block;font-size:12px;font-weight:400;opacity:.83;margin-top:3px}
i{font-style:normal;font-size:12px;font-weight:700;color:#71e2d0;letter-spacing:1.55px;text-transform:uppercase}
.tag{padding:11px 18px;border-left:4px solid #b36706;background:#fff1d3;color:#613912;font-size:14px}
.grid,.choices{display:grid;gap:12px;grid-template-columns:1fr 1fr}.choices{grid-template-columns:repeat(3,1fr)}
section,.choice,details{background:white;padding:16px 20px;border:1px solid #d5dee6;border-radius:10px;font-size:15px}
.choice{color:#16344a;font:600 18px/1.4 'Segoe UI',sans-serif;text-align:left;cursor:pointer}
.choice[aria-pressed=true]{background:#006c69;color:white;border-color:#006c69}table{width:100%;border-collapse:collapse;white-space:nowrap;background:white;font-size:13px;font-variant-numeric:tabular-nums}
th,td{text-align:right;border-bottom:1px solid #d8e2eb;padding:9px 12px}td:first-child,td:nth-child(3),td:nth-child(4),th:first-child,th:nth-child(3),th:nth-child(4){text-align:left}th{background:#16354e;color:white;position:sticky;top:0;z-index:1}
.edit{background:#def6ed}tr:hover{background:#fff4d6}details{margin:12px 0}summary{cursor:pointer;font-weight:650;color:#075958}
img{width:100%;height:auto;max-width:960px;display:block;margin:auto}.tab{max-height:68vh;overflow:auto;border-radius:9px;border:1px solid #cbd7df}.fine{font-size:14px;color:#43596b}input{padding:10px 14px;border-radius:6px;border:1px solid #bbcbd6;max-width:100%;width:360px;font-size:15px;margin:10px 10px 10px 0}
.q{display:none}body[data-q="25"] .q25,body[data-q="10"] .q10,body[data-q="50"] .q50{display:table-cell}
@media(max-width:760px){main{padding:12px}.grid,.choices{grid-template-columns:1fr}header{padding:20px}}
@media print{body,main{background:white;margin:0;padding:0}header,th,.choice{color:#122b40!important;background:white!important}th{position:static}i{color:#006c69}.tab{max-height:none;overflow:visible}table{white-space:normal;font-size:9px}td,th{padding:4px}tr,section{break-inside:avoid}small{font-size:9px}#search,details{display:none}.choice{font-size:12px}}
</style><body data-q="25"><main>
<header><i>SimCircle &nbsp; / &nbsp; JLC-02 &nbsp; / &nbsp; 12 Dec 2026</i><h1>Controller sourcing review</h1><p>37 × 45.5 mm · 1.6 mm FR-4 · 2 copper layers · JLCPCB Standard · bottom assembly</p></header>
<p class="tag"><b>Pre-layout candidate.</b> No production files or factory approval. Do not use this list with JLC-01 Gerbers, placement files or saved orders.</p>
<h2>Parts budget in USD</h2><div class="choices">__CARDS__</div>
<p class="fine">Select a batch to update the list. All 40 codes cover the modeled quantities, including assembly allowances. Prices exclude fabrication, assembly labor, inspection, shipping and duties. Inventory is unreserved.</p>
<div class="grid"><section><h3>U3 · TI BQ24232RGTR</h3>Same charger connections. R14 becomes 4.7 kΩ, sharing R11/R12’s part. R13 requests 100.5 mA. The 95 mA typical USB limit is shared with the running device. Measure net charging during use.</section>
<section><h3>U2 · TDK ICM-42607-C</h3>Matching register layout and motion specifications. Four host test runs passed. The new firmware profile must accept ID 0x61, use separate calibration and verify actual tilt, shake and wake behavior.</section>
<section><h3>J2 · HOAUC HYCW445-USBC16-730B</h3>Keep centered. Moving the pegs 0.05 mm toward the top cleared the combined test with all 1,825 existing track segments unchanged. Verify contact length, height, peg tolerances, 5 V rating and factory placement.</section>
<section><h3>Vias · 0.30 mm drill / 0.45 mm pad</h3>All 88 changed drills passed in temporary KiCad geometry with a 0.075 mm ring minimum. Existing board rules require 0.125 mm. Confirm tenting and the smaller ring with JLCPCB. Retain the other holes and full flying probe.</section></div>
<details><summary>Compare the original and proposed USB lands</summary><img alt="Centered USB-C land pattern comparison" src="data:image/svg+xml;base64,__SVG__"></details>
<h2>72 placements · 40 order codes</h2>
<p class="fine">Green shading marks the four affected lines. Each code opens the JLCPCB listing. “Fit” is per controller. “Buy” includes estimated setup losses and minimums for the selected batch. No extra units are promised as spares.</p>
<input id="search" type="search" placeholder="Filter by code, reference, manufacturer or part" aria-label="Filter the parts list"><span id="count" class="fine">40 lines</span>
<div class="tab"><table><thead><tr><th>References</th><th>Fit</th><th>Part and package</th><th>JLCPCB</th><th>Available</th><th>Buy</th><th>USD each</th><th>USD total</th></tr></thead><tbody>__ROWS__</tbody></table></div>
<h2>Order readiness</h2>
<div class="grid"><section><h3>Before routing</h3>Check the purchased LCD at regulated 3.3 V. Its original supply can fall below 3 V. Prefer regulated, switched 3V3 for J3 pin 7 after confirming load, interface and startup. Keep the display holes and signal locations. Confirm the battery ratings, low-cell latch behavior and protection margin.</section>
<section><h3>Before manufacturing</h3>Verify thermal mask and stencil on U1/U3, connector placement, Q4/Q5 pin mapping and all bottom rotations. Rebuild BOM and placement data together. Screen actual Gerbers and charges. LCD, header, battery, external NTC, remote buttons and firmware are installed locally.</section></div>
<p class="fine">The 25-piece bare-board selector changed by $51.30. The previous assembly draft carried $54.66 in via-related fees. These are alternative comparisons. Only a new assembly review can confirm the final fee and any X-ray savings.</p>
<p class="fine"><a href="https://jlcpcb.com/capabilities/pcb-capabilities">Fabrication limits</a> &nbsp; · &nbsp; <a href="https://jlcpcb.com/help/article/pcb-assembly-price">Assembly fees</a> &nbsp; · &nbsp; <a href="https://jlcpcb.com/help/article/review-before-payment-service-for-pcba-orders">Review before payment</a></p>
</main>
<script>
const buttons=document.querySelectorAll('.choice');
buttons.forEach(b=>b.addEventListener('click',()=>{document.body.dataset.q=b.dataset.q;buttons.forEach(k=>k.setAttribute('aria-pressed',String(k===b)))}));
const filter=document.getElementById('search'),lines=[...document.querySelectorAll('tbody tr')];
filter.addEventListener('input',()=>{const s=filter.value.trim().toLowerCase();lines.forEach(row=>row.hidden=!row.textContent.toLowerCase().includes(s));document.getElementById('count').textContent=lines.filter(r=>!r.hidden).length+' lines'});
</script></body></html>"""
(H/'SimCircle_JLC02.html').write_text(page.replace('__ROWS__',rows).replace('__CARDS__',cards).replace('__SVG__',svg),encoding='utf8')
print('OK: 72 placements, 40 exact codes, 3 cost tiers. Input CAD hashes and combined test checks pass.')
