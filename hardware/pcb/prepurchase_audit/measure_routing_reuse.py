"""Read-only inventory of original routed PCB and candidate BOM. No KiCad writes."""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib, json, math, re

OUT = Path(__file__).resolve().parent
PCBROOT = OUT.parent
BOARD = PCBROOT / 'simcircle_lcd_mate_routed/simcircle_lcd_mate.kicad_pcb'
DESIGN = PCBROOT / 'simcircle_lcd_mate_routed/design.json'
BOM = PCBROOT / 'cost_optimization/candidate_bom.json'

def parse_sexpr(text):
    stack = []
    root = None
    for token in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text):
        if token == '(':
            node = []
            if stack:
                stack[-1].append(node)
            stack.append(node)
        elif token == ')':
            root = stack.pop()
        else:
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    if stack:
        raise ValueError('Unbalanced board')
    return root

def child(node, key):
    return next((n for n in node[1:] if isinstance(n, list) and n[0] == key), None)

def children(node, key):
    return [n for n in node[1:] if isinstance(n, list) and n[0] == key]

def scalar(node, key, default=None):
    n = child(node, key)
    return n[1] if n and len(n)>1 else default

def xy(node, key):
    return [float(x) for x in child(node, key)[1:3]]

def arc_length(node):
    # Centerline length through start/mid/end; this board has no top-level arcs.
    p, q, r = [xy(node, k) for k in ('start','mid','end')]
    a,b,c=math.dist(q,r),math.dist(p,r),math.dist(p,q)
    area=abs((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]))/2
    if not area:return math.dist(p,q)+math.dist(q,r)
    radius=a*b*c/(4*area)
    minor=2*math.asin(min(1,b/(2*radius)))
    # Arc through mid is major when it lies opposite the shorter-circle arc.
    angle_at_q=math.acos(max(-1,min(1,(a*a+c*c-b*b)/(2*a*c))))
    return radius*(2*math.pi-2*angle_at_q)

root=parse_sexpr(BOARD.read_text(encoding='utf-8-sig'))
assert root[0]=='kicad_pcb'
net_stats=defaultdict(lambda:{'segments':0,'arcs':0,'vias':0,'trace_length_mm':0.,'layers':Counter()})
for node in root[1:]:
    if not isinstance(node,list) or node[0] not in ('segment','arc','via'):continue
    net=scalar(node,'net','')
    s=net_stats[net]
    if node[0]=='via':s['vias']+=1
    else:
        s['segments' if node[0]=='segment' else 'arcs']+=1
        s['trace_length_mm']+= math.dist(xy(node,'start'),xy(node,'end')) if node[0]=='segment' else arc_length(node)
        s['layers'][scalar(node,'layer')]+=1

design=json.loads(DESIGN.read_text(encoding='utf-8-sig'))
bom=json.loads(BOM.read_text(encoding='utf-8-sig'))
old={p['ref']:p for p in design['parts']}
candidate={ref:row for row in bom['rows'] for ref in row['refs']}
exact_retained=sorted(ref for ref,row in candidate.items() if ref in old and old[ref].get('mpn')==row['mpn'])
same_package=sorted(ref for ref,row in candidate.items() if ref in old and 'same_package_parametric_candidate' in row['decision'])
front=['R3','R4','R29','R30']
known_new_footprints=['U4','L1','Q4','Q5','U5','J2']
conditional_other=['C22','C23','R13','R25','R26','Y1','L3']
removed=sorted(ref for ref,p in old.items() if p.get('assembly_kind') in ['SMT component','THT component'] and ref not in candidate)
source_only=sorted(set(old)-set(candidate))

groups={
 'lcd_signals_priority_preserve':['LCD_RST','LCD_CS','LCD_DC','LCD_MOSI','LCD_SCK'],
 'imu_i2c_priority_preserve':['IMU_SDA','IMU_SCL'],
 'mcu_support_candidates':['BOOT','EN','STRAP3','STRAP45','STRAP46','UART_TX','UART_RX','VDD_SPI','XTAL_N','XTAL_P','RF_3V3'],
 'usb_local_revision':['USB_DP','USB_DM','USB_DP_MCU','USB_DM_MCU','CC1','CC2'],
 'remote_buttons_and_latch_review':['GAME1','GAME1_BUTTON','GAME2','GAME2_BUTTON','GATE','Q2_COL','Q2_BASE','HOLD','SENSE','POWER_BUTTON'],
}
group_stats={}
for name,nets in groups.items():
    used=[n for n in nets if n in net_stats]
    group_stats[name]={
      'nets':used,'segments':sum(net_stats[n]['segments'] for n in used),
      'arcs':sum(net_stats[n]['arcs'] for n in used),
      'vias':sum(net_stats[n]['vias'] for n in used),
      'trace_length_mm':round(sum(net_stats[n]['trace_length_mm'] for n in used),4),
      'interpretation':'Inventory of existing nets, not a guaranteed retained-route percentage.'}

footprints=[]
for fp in children(root,'footprint'):
    props={p[1]:p[2] for p in children(fp,'property')}
    padstats=Counter()
    for pad in children(fp,'pad'):
        padstats[pad[2]]+=1
    footprints.append({'ref':props.get('Reference'),'library_id':fp[1],'layer':scalar(fp,'layer'),'at':child(fp,'at')[1:],'pad_counts':dict(padstats)})

result={
 'status':'READ-ONLY ROUTING REUSE INVENTORY; no newly validated route or manufacturing release',
 'source_sha256':hashlib.sha256(BOARD.read_bytes()).hexdigest(),
 'source_files':{str(p.relative_to(PCBROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (BOARD,DESIGN,BOM)},
 'counts':{'footprints':len(footprints),'segments':sum(s['segments'] for s in net_stats.values()),'arcs':sum(s['arcs'] for s in net_stats.values()),'vias':sum(s['vias'] for s in net_stats.values()),'zones':len(children(root,'zone')),'trace_length_mm':round(sum(s['trace_length_mm'] for s in net_stats.values()),4),'routed_net_count':len(net_stats)},
 'net_metrics':{n:{**s,'trace_length_mm':round(s['trace_length_mm'],4),'layers':dict(s['layers'])} for n,s in sorted(net_stats.items())},
 'priority_groups':group_stats,
 'candidate_comparison':{'candidate_fitted_refs':len(candidate),'exact_mpn_retained':exact_retained,'same_package_parametric_refs':same_package,'same_package_needing_side_change':[r for r in same_package if r in front],'known_new_footprint_refs':known_new_footprints,'conditional_other_refs':conditional_other,'new_refs':sorted(set(candidate)-set(old)),'old_fitted_removed':removed,'original_refs_absent_from_purchasing_bom':source_only},
 'footprints':footprints,
 'limitations':['Trace lengths exclude pads, via barrels and zone spreading.','Groups are net-based inventory and can overlap affected physical areas.','Retained MPN does not imply unchanged thermal pad or placement.','Same nominal package still needs actual land-pattern/pin-map confirmation.','No useful final retained-copper percentage exists before revised placement and routing.']
}
(OUT/'routing_reuse_metrics.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ['counts','priority_groups','candidate_comparison']},indent=2))
