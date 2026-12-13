"""J2 dimensional feasibility check against untouched JLC-01.

Uses the native coordinates in the released engineering prototype. No KiCad
process, CAD write, copper refill, fabrication output, cart or library changes.
Run with python -B. Requires Shapely 2.1 and the reviewed input board.
"""
from pathlib import Path
import hashlib
import json
import math
import re
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
BASE = OUT.parents[1] / 'simcircle_jlc_rev1'
sys.path.insert(0, str(ROOT / 'tmp/revc36_models/_validator_deps'))
from shapely import make_valid
from shapely.affinity import rotate, translate
from shapely.geometry import Point, Polygon, LineString, box

board = BASE / 'simcircle_jlc_rev1.kicad_pcb'
ast_hash = hashlib.sha256(board.read_bytes()).hexdigest()
assert ast_hash == '11023303943d5fde38ba463a6ef055ecb54f5f6834578beebf9ce03849100948', 'Re-check board identity and assumptions'
source = board.read_text(encoding='utf8')
contract = json.loads((BASE/'review/usb_contract.json').read_text())
assert '(start 100 81.5)' in source and '(mid 118.5 100)' in source
assert '(arc\n' not in source

def blocks(text, key, depth=1):
    prefix = '\n' + '\t'*depth
    for item in text.split(prefix + '(' + key)[1:]:
        if item[0] in (' ', '\n'):
            yield item.split(prefix + ')')[0]

def field(text, key, default=''):
    m = re.search(r'\(' + key + r' (.*?)\)', text)
    return m[1].strip('"') if m else default

def floats(text, key):
    return [float(i) for i in field(text, key, '0').split()]

def shape(x,y,w,h,ratio):
    r = min(w,h)*ratio
    core = box(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r)
    return core.buffer(r,quad_segs=64) if r else core

def zone(text):
    g = Polygon([(float(x),float(y)) for x,y in re.findall(r'\(xy (\S+) (\S+?)\)',text)])
    return g if g.is_valid else make_valid(g)

def eligible(g):
    return g.intersects(box(91,79,109,92))

# (layer, kind, net, geometry). Traces and filled polygons reflect prior routing.
other = []
holes = []
old = {}
nfp = 0
near_vias = []
for fp in blocks(source,'footprint'):
    nfp += 1
    ref = fp.split('(property "Reference" "')[1].split('"')[0]
    x0,y0,t = (floats(fp,'at')+[0])[:3]
    if ref=='J2':
        assert (x0,y0,t)==(100,84.85,0) and field(fp,'layer')=='B.Cu'
    for p in blocks(fp, 'pad',2):
        pin,kind,form = p.split()[:3]
        pin = pin.strip('"')
        x,y,r = (floats(p,'at')+[0])[:3]
        center = translate(rotate(Point(x,y),-t,(0,0)),x0,y0)
        x,y = center.x,center.y
        w,h = floats(p,'size')
        net = field(p,'net','--')
        if kind in ('thru_hole','np_thru_hole'):
            if ref!='J2':
                holes.append((center,floats(p,'drill')[0]))
            else:
                assert abs(abs(x-100)-2.89)<1e-5 and abs(y-87.455)<1e-5 and w==h==.65
        if '.Cu' not in field(p,'layers') or kind=='np_thru_hole':
            continue
        assert form in ('rect','roundrect','circle')
        g = center.buffer(w/2,quad_segs=64) if form=='circle' else rotate(shape(x,y,w,h,floats(p,'roundrect_rratio')[0]),-r,(x,y))
        if ref=='J2':
            expected = contract['pins'][pin]
            assert (net==expected if expected else net.startswith('unconnected-'))
            key = pin if pin!='SH' else ('front' if y<85 else 'rear')+('L' if x<100 else 'R')
            old[key] = (net,g)
        elif eligible(g):
            other.append(('both' if '*.' in field(p,'layers') else ('B.Cu' if 'B.Cu' in field(p,'layers') else 'F.Cu'),'pad '+ref,net,g))
for seg in blocks(source,'segment'):
    g = LineString([floats(seg,'start'),floats(seg,'end')]).buffer(floats(seg,'width')[0]/2,quad_segs=32)
    if eligible(g):
        other.append((field(seg,'layer'),'trace',field(seg,'net'),g))
for v in blocks(source,'via'):
    c = Point(*floats(v,'at'))
    diameter = floats(v,'size')[0]
    drill = floats(v,'drill')[0]
    holes.append((c,drill))
    if eligible(c):
        near_vias.append((c,diameter,drill,field(v,'net')))
for z in blocks(source,'zone'):
    for island in blocks(z,'filled_polygon',2):
        g = zone(island)
        if eligible(g):
            other.append((field(island,'layer'),'existing pour',field(z,'net'),g))
assert nfp==84 and len(old)==20 and len(holes)==202
assert len([*blocks(source,'segment')])==1825
# Native rear-mounted footprint coordinates, x increases in the board editor's
# normal unmirrored view. Position pairs for duplicate contact names are exact.
terms = [
 ('A1/B12',-3.2,'GND'), ('A4/B9',-2.4,'VBUS'),('B8',-1.75,None),
 ('A5',-1.25,'CC1'), ('B7',-.75,'USB_DM'), ('A6',-.25,'USB_DP'),
 ('A7',.25,'USB_DM'),('B6',.75,'USB_DP'),('A8',1.25,None),
 ('B5',1.75,'CC2'),('A9/B4',2.4,'VBUS'),('A12/B1',3.2,'GND')]
for term,x,n in terms:
    for pin in term.split('/'):
        assert contract['pins'][pin]==n and abs(old[pin][1].centroid.x-100-x)<1e-5

def layout(dx,dy,length):
    """HOAUC sheet HYC-2307211159. All coordinates reference the locator centerline."""
    x,y=100+dx,87.455+dy
    peg = [(x-2.89,y),(x+2.89,y)]
    lands = {}
    for term,relx,net in terms:
        pin=term.split('/')[0]
        w=.60 if '/' in term else .30
        lands[term]=(pin,old[pin][0],shape(x+relx,y+1.70-length/2,w,length,.25))
    for sign,side in ((-1,'L'),(1,'R')):
        for label,rel_y,h in (('front',-3.48,1.60),('rear',.50,1.50)):
            key=label+side
            lands[key]=(key,'GND',shape(x+sign*5.17,y+rel_y,1.80,h,.125))
    return lands,peg

def evaluate(dx=0,dy=0,length=1.10,old_vias=True,baseline=False):
    lands,peg = layout(dx,dy,length)
    if baseline:
        lands = {k:(pin,n,old[pin][1]) for k,(pin,n,g) in lands.items()}
    obs=other+[('both','via',net,c.buffer((d if old_vias or drill!=.2 else .50)/2,quad_segs=64)) for c,d,drill,net in near_vias]
    tests = {}
    conflicts = {}
    connections = {}
    lost = {}
    shell = {}
    for k,(pin,n,g) in lands.items():
        # Rounded rectangle distance, fixed copper and current fills separated.
        tests.setdefault('edge',[]).append((18.5-max(math.hypot(x-100,y-100) for x,y in g.exterior.coords),k))
        if pin.startswith(('front','rear')):
            shell[k]=round(100*g.intersection(old[pin][1]).area/g.area,3)
        for k2,(pin2,n2,g2) in lands.items():
            if k2!=k:
                tests.setdefault('land-to-land',[]).append((g.distance(g2),k+' vs '+k2))
        touches=[]
        for idx,(side,kind,net,obj) in enumerate(obs):
            if side=='F.Cu':
                continue
            if n==net:
                if obj.intersects(g):
                    touches.append(kind)
                if kind in ('trace','via') and obj.intersection(old[pin][1]).area>1e-8 and not obj.intersects(g):
                    lost.setdefault(k,[]).append(kind+' '+str(idx))
                continue
            gap = obj.distance(g)
            tag = 'other pad' if kind.startswith('pad') else kind
            desc = k+' vs '+net+' '+kind
            tests.setdefault(tag,[]).append((gap,desc))
            if gap<(.15 if tag=='other pad' else .127)-1e-6:
                conflicts.setdefault(tag,[]).append((round(gap,5),desc))
        connections[k]=sorted(set(touches))
    for c in peg:
        pt=Point(*c)
        for side,kind,n,g in obs+[('B.Cu','J2 '+k,n,g) for k,(pin,n,g) in lands.items()]:
            gap=pt.distance(g)-.325
            cat='peg to pour' if kind=='existing pour' else 'peg to fixed copper'
            desc=(side+' '+kind+' '+n)
            tests.setdefault(cat,[]).append((gap,desc))
            if gap<.20-1e-6:
                conflicts.setdefault(cat,[]).append((round(gap,5),desc))
        for pt2,drill in holes:
            if drill==.2 and not old_vias:drill=.30
            tests.setdefault('peg to hole',[]).append((pt.distance(pt2)-.325-drill/2,str(pt2)))
    gaps={key:[round(min(lst)[0],5),min(lst)[1]] for key,lst in tests.items()}
    return dict(dx=dx,dy=dy,length=length,small_via_diameter=.45 if old_vias else .50,baseline=baseline,
                nearest_mm=gaps,conflicts=conflicts,contacts=connections,lost_prior_track_contacts=lost,
                shell_area_inside_old_lands_pct=shell,
                mouth_overhang_mm=round((.325 if baseline else .295)-dy,4))

def render_overlay():
    """Native top-view coordinates, including bottom-layer pads."""
    lands,peg = layout(0,-.05,1.10)
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="836" viewBox="0 0 1100 836">',
           '<title>SimCircle J2 · centered HOAUC versus routed GCT</title>',
           '<rect width="1100" height="836" fill="#f7f9fc"/>',
           '<g font-family="Segoe UI,Arial,sans-serif" fill="#172940">',
           '<text x="44" y="50" font-size="29" font-weight="700">J2   /   Centered USB-C candidate</text>',
           '<text x="44" y="82" font-size="17">Native PCB coordinates, looking through the board at the bottom copper. Mouth faces up.</text>',
           '<g transform="translate(550 131) scale(72) translate(-100 -81.155)">',
           '<circle cx="100" cy="100" r="18.5" fill="#e9eff5" stroke="#475b72" stroke-width=".028"/>',
           '<path d="M 95.53 81.155 H 104.47" fill="none" stroke="#146b5d" stroke-width=".04"/>',
           '<path d="M100 81 V89.55" stroke="#8a9aab" stroke-width=".016" stroke-dasharray=".10,.08"/>']
    def path(poly, attrs):
        seq=list(poly.exterior.coords)
        parts.append('<path d="M'+' L'.join(f'{x:.4f} {y:.4f}' for x,y in seq)+'Z" '+attrs+'/>')
    for layer,kind,net,g in other:
        if layer=='B.Cu' and kind=='trace':
            piece=g.intersection(box(93.30,81.40,106.70,89.50))
            if piece.geom_type=='Polygon' and not piece.is_empty:
                path(piece,'fill="#a7b6c6"')
    for term,(pin,n,g) in lands.items():
        path(g,'fill="#128879" stroke="#046158" stroke-width=".012"')
        path(old[pin][1],'fill="none" stroke="#ae5d13" stroke-width=".022"')
        if pin.startswith(('front','rear')):
            continue
        x=g.centroid.x
        label=term.replace('/','·')
        parts.append(f'<text font-size=".15" font-weight="700" x="{x}" y="88.555" fill="white" text-anchor="middle" dominant-baseline="central" transform="rotate(-90 {x} 88.555)">{label}</text>')
    for x,y in peg:
        parts.append(f'<circle cx="{x}" cy="{y+.05}" r=".325" stroke="#ae5d13" stroke-width=".025" fill="none"/>')
        parts.append(f'<circle cx="{x}" cy="{y}" r=".325" stroke="#07655c" stroke-width=".025" fill="white"/>')
    parts.extend(['</g>',
                  '<rect y="739" width="1100" height="97" fill="#fff"/>',
                  '<rect x="44" y="756" width="21" height="16" fill="#128879"/>',
                  '<text x="78" y="770" font-size="16">HOAUC trial lands</text>',
                  '<rect x="267" y="756" width="21" height="16" stroke="#ae5d13" stroke-width="2" fill="none"/>',
                  '<text x="299" y="770" font-size="16">GCT lands</text>',
                  '<rect x="428" y="756" width="21" height="16" fill="#a7b6c6"/>',
                  '<text x="461" y="770" font-size="16">Existing tracks</text>',
                  '<text x="665" y="770" font-size="16" font-weight="700">Peg row 87.405 mm   ·   X center 100 mm</text>',
                  '<text x="44" y="805" font-size="15">Nominal comparison only. Pours, vias, mask, paste and other components omitted. The 1.10 mm signal length is provisional.</text>',
                  '</g></svg>'])
    (OUT/'J2_overlay.svg').write_text('\n'.join(parts)+'\n', encoding='utf8')

def main():
    cases = {
        'original':evaluate(baseline=True),
        'existing_peg_location':evaluate(),
        'forward_50um':evaluate(dy=-.05),
        'forward_50um_larger_vias':evaluate(dy=-.05,old_vias=False),
        'forward_50um_1p15_signal':evaluate(dy=-.05,length=1.15),
        'forward_50um_1p20_signal':evaluate(dy=-.05,length=1.20),
        'left_100um':evaluate(dx=-.10,dy=-.05),
        'right_100um':evaluate(dx=.10,dy=-.05)
    }
    report={'input_sha256':ast_hash,'assumptions':'Screen of candidate geometry against frozen native copper on both layers. Includes stale ground pours. No refill, KiCad DRC, courtyard qualification or manufacturing approval. Dimensions in mm. dx and dy measured from old locators.','cases':cases}
    (OUT/'geometry.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    for k,v in cases.items():
        print(k, {a: b[0] for a,b in v['nearest_mm'].items()}, v['lost_prior_track_contacts'], {a:len(b) for a,b in v['conflicts'].items()})
    print(cases['forward_50um']['contacts'])
    render_overlay()
if __name__=='__main__':
    main()

