from pathlib import Path
import json,math,argparse
OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path,default=OUT/'thermal_native_audit.json');ap.add_argument('--prefix',default='');args=ap.parse_args()
d=json.loads(args.input.read_text())
def box(p,margin=0):
    x,y=p['xy'];w,h=p['size']
    if round(p['angle'])%180: w,h=h,w
    return (x-w/2-margin,y-h/2-margin,x+w/2+margin,y+h/2+margin)
def area(rects):
    xs=sorted(set(v for r in rects for v in [r[0],r[2]]));total=0
    for a,b in zip(xs,xs[1:]):
        intervals=sorted((r[1],r[3]) for r in rects if r[0]<b-1e-9 and r[2]>a+1e-9)
        top=None;length=0
        for y,z in intervals:
            if top is None or y>top: length+=z-y;top=z
            elif z>top: length+=z-top;top=z
        total+=(b-a)*length
    return total
def dist_to_rect(x,y,r):return math.hypot(max(r[0]-x,0,x-r[2]),max(r[1]-y,0,y-r[3]))
out={}
for ref,f in d['current'].items():
    pads=f['pads'];epnum='57' if ref=='U1' else '17'
    holes=[p for p in pads if p['number']==epnum and p['drill'][0]>0]
    masks=[p for p in pads if p['layer_names']==['B.Mask']]
    pastes=[p for p in pads if p['layer_names']==['B.Paste']]
    mb=[box(p,p['mask_expansion']) for p in masks];pb=[box(p) for p in pastes]
    area_ep=5.7**2 if ref=='U1' else 1.6**2
    out[ref]={'holes':len(holes),'drill_diameters':sorted(set(p['drill'][0] for p in holes)),
      'annular_rings_mm':sorted(set(round((p['size'][0]-p['drill'][0])/2,5) for p in holes)),
      'mask_open_area_mm2':area(mb),'paste_area_mm2':area(pb),'paste_percentage':100*area(pb)/area_ep,
      'minimum_mask_over_drill_margin_mm':min(dist_to_rect(*p['xy'],r)-p['drill'][0]/2 for p in holes for r in mb),
      'minimum_paste_to_drill_clearance_mm':min(dist_to_rect(*p['xy'],r)-p['drill'][0]/2 for p in holes for r in pb),
      'minimum_paste_aperture_width_mm':min(min(p['size']) for p in pastes),
      'mask_aperture_expansions_mm':sorted(set(p['mask_expansion'] for p in masks)),
      'mask_over_drill_if_plus_0p05_mask_expansion_mm':min(dist_to_rect(*p['xy'],box(m,0.05))-p['drill'][0]/2 for p in holes for m in masks)}
    # Plan-view illustration: nominal copper pad / mask apertures / paste / holes.
    x,y=f['xy'];S=80;ex=4.5 if ref=='U1' else 2.5
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{(x-ex)*S} {(y-ex)*S} {2*ex*S} {2*ex*S}">',
      f'<rect x="{(x-ex)*S}" y="{(y-ex)*S}" width="{2*ex*S}" height="{2*ex*S}" fill="#173f32"/>']
    for p in pads:
      if 'B.Cu' in p['layer_names'] and p['number']!=epnum:
        a,b,c,e=box(p);svg.append(f'<rect x="{a*S}" y="{b*S}" width="{(c-a)*S}" height="{(e-b)*S}" fill="#bb7733"/>')
    for rects,color,opacity in [(mb,'#e7b95b',1),(pb,'#d8dde5',.85)]:
      for a,b,c,e in rects:svg.append(f'<rect x="{a*S}" y="{b*S}" width="{(c-a)*S}" height="{(e-b)*S}" fill="{color}" opacity="{opacity}"/>')
    for p in holes:svg.append(f'<circle cx="{p["xy"][0]*S}" cy="{p["xy"][1]*S}" r="{p["drill"][0]*S/2}" fill="#051b15" stroke="#6aac88" stroke-width="1"/>')
    svg.append('</svg>');(OUT/(args.prefix+ref+'_thermal_apertures.svg')).write_text('\n'.join(svg))
(OUT/(args.prefix+'thermal_geometry_measurements.json')).write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
