from pathlib import Path
import json,csv
OUT=Path(__file__).resolve().parent
audit=json.loads((OUT/'sourcing_audit.json').read_text())
assert not audit['errors'] and all(p['mpn_matches'] for p in audit['parts'].values())
rows=[]
for code,p in audit['parts'].items():
    count=len(p['refs']);tiers=p['catalog']['price_tiers']
    row={'code':code,'mpn':p['mpn'],'refs':p['refs'],'quantity_per_board':count,'costs':{}}
    for boards in [10,25,50]:
        usage=count*boards
        tier=next(t for t in tiers if t['min_qty']<=usage and (t['max_qty']<0 or usage<=t['max_qty']))
        row['costs'][str(boards)]={'usage_quantity':usage,'unit_usd':tier['unit_usd'],
            'per_board_usd':count*tier['unit_usd'],'batch_usage_usd':usage*tier['unit_usd']}
    rows.append(row)
totals={str(n):{'per_board_usd':round(sum(r['costs'][str(n)]['per_board_usd'] for r in rows),6),
    'batch_usage_usd':round(sum(r['costs'][str(n)]['batch_usage_usd'] for r in rows),6)} for n in [10,25,50]}
out={'basis':'Read-only public JLC catalog price tiers at exact fitted usage. Not a quotation.',
    'excluded':'PCB fabrication, assembly, setup/feeders, X-ray, stencil, tooling/panelization, any fabrication surcharges, purchasing overage/loss/minimums, freight, duty, tax.',
    'catalog_timestamp_range_utc':[min(p['catalog']['fetched_at_utc'] for p in audit['parts'].values()),max(p['catalog']['fetched_at_utc'] for p in audit['parts'].values())],
    'fitted_parts_per_board':audit['fitted_references'],'distinct_codes':audit['unique_codes'],'totals':totals,'rows':rows}
(OUT/'material_cost_estimate.json').write_text(json.dumps(out,indent=2))
with (OUT/'material_cost_estimate.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['JLC code','MPN','References','Qty/board','Unit USD @10-board use','USD/board @10','Unit USD @25-board use','USD/board @25','Unit USD @50-board use','USD/board @50'])
    for r in rows:w.writerow([r['code'],r['mpn'],','.join(r['refs']),r['quantity_per_board']]+[v for n in [10,25,50] for v in [r['costs'][str(n)]['unit_usd'],round(r['costs'][str(n)]['per_board_usd'],6)]])
print(json.dumps({'totals':totals,'top_material_items_at_25':[{k:r[k] for k in ['code','mpn','refs','quantity_per_board']}|{'per_board_usd':r['costs']['25']['per_board_usd']} for r in sorted(rows,key=lambda r:r['costs']['25']['per_board_usd'],reverse=True)[:8]]},indent=2))
