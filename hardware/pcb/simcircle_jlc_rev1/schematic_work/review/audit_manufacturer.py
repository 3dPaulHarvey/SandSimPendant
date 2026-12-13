from pathlib import Path
import pcbnew as p,json,collections,math,hashlib,argparse
OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--board',type=Path,default=OUT/'manufacturer_seed.kicad_pcb');ap.add_argument('--output',type=Path,default=OUT/'manufacturer_capability_audit.json');args=ap.parse_args()
FILE=args.board
b=p.LoadBoard(str(FILE))
def xy(v):return [p.ToMM(v.x),p.ToMM(v.y)]
def ptseg(q,a,z):
    dx=z[0]-a[0];dy=z[1]-a[1];l=dx*dx+dy*dy
    t=max(0,min(1,((q[0]-a[0])*dx+(q[1]-a[1])*dy)/l)) if l else 0
    return math.hypot(q[0]-a[0]-t*dx,q[1]-a[1]-t*dy)
def cross(a,z,q):return (z[0]-a[0])*(q[1]-a[1])-(z[1]-a[1])*(q[0]-a[0])
def segdist(a,z,c,d):
    if cross(a,z,c)*cross(a,z,d)<0 and cross(c,d,a)*cross(c,d,z)<0:return 0
    return min(ptseg(a,c,d),ptseg(z,c,d),ptseg(c,a,z),ptseg(d,a,z))
holes=[];via_sizes=collections.Counter();track_sizes=collections.Counter();tracks=[];ring_failures=[]
for f in b.GetFootprints():
  for pad in f.Pads():
    if max(pad.GetDrillSize().x,pad.GetDrillSize().y)<=0:continue
    h=pad.GetEffectiveHoleShape();s=h.GetSeg();drill=xy(pad.GetDrillSize());size=xy(pad.GetSize())
    kind='NPTH' if pad.GetAttribute()==p.PAD_ATTRIB_NPTH else 'thermal_via' if pad.GetProperty()==p.PAD_PROP_HEATSINK else 'component_or_wire_PTH'
    ring=min((v-w)/2 for v,w in zip(size,drill))
    rec={'ref':f.GetReference(),'pad':pad.GetNumber(),'kind':kind,'net':pad.GetNetname(),'position':xy(pad.GetPosition()),
      'size_mm':size,'drill_mm':drill,'annular_ring_mm':ring,'hole_segment':[xy(s.A),xy(s.B)],'hole_width':p.ToMM(h.GetWidth())}
    if kind=='component_or_wire_PTH' and ring<.18-1e-8:ring_failures.append(rec)
    holes.append(rec)
for t in b.GetTracks():
  if t.Type()==p.PCB_VIA_T:
    size=p.ToMM(t.GetWidth(p.F_Cu));drill=p.ToMM(t.GetDrillValue());via_sizes[(size,drill)]+=1
    holes.append({'ref':'via','pad':'','kind':'routing_via','net':t.GetNetname(),'position':xy(t.GetPosition()),'size_mm':[size,size],
      'drill_mm':[drill,drill],'annular_ring_mm':(size-drill)/2,'hole_segment':[xy(t.GetPosition()),xy(t.GetPosition())],'hole_width':drill})
  elif t.Type()==p.PCB_TRACE_T:
    w=p.ToMM(t.GetWidth());track_sizes[w]+=1
    tracks.append({'a':xy(t.GetStart()),'b':xy(t.GetEnd()),'net':t.GetNetname(),'width':w,'uuid':t.m_Uuid.AsString()})
hole_track_findings=[]
for h in holes:
    limit=.28 if h['kind']=='component_or_wire_PTH' else .2
    best=None
    for t in tracks:
        if t['net']==h['net'] and t['net']:continue
        dist=segdist(*h['hole_segment'],t['a'],t['b'])-h['hole_width']/2-t['width']/2
        if best is None or dist<best[0]:best=(dist,t)
    if best and best[0]<limit-1e-6:
        hole_track_findings.append({'hole_ref':h['ref'],'hole_pad':h['pad'],'kind':h['kind'],'hole_net':h['net'],'position':h['position'],
          'clearance_mm':best[0],'screen_limit_mm':limit,'track':best[1]})
out={'board':str(FILE),'board_sha256':hashlib.sha256(FILE.read_bytes()).hexdigest(),'copper_layers':b.GetCopperLayerCount(),'thickness_mm':p.ToMM(b.GetDesignSettings().GetBoardThickness()),
  'via_sizes':[{'pad_mm':a,'drill_mm':z,'count':n,'annular_ring_mm':(a-z)/2,'listed_smallhole_surcharge_condition':(z<.2 or z in [.2,.25] and a<.45)} for (a,z),n in via_sizes.items()],
  'track_widths':[{'width_mm':a,'count':n} for a,n in track_sizes.items()],
  'component_PTH_rings_below_0p18':ring_failures,'hole_to_different_net_trace_findings':hole_track_findings,'holes':holes,
  'notes':'Native manufacturing capability screen; this math-based straight-track distance subset excludes arc-trace checks and filled-zone shape distance. Supplement with native DRC and the native component-PTH copper-shape audit. Do not confuse component PTH rings with thermal/routing via rings.'}
args.output.write_text(json.dumps(out,indent=2))
print(json.dumps({k:out[k] for k in ['board_sha256','copper_layers','thickness_mm','via_sizes','track_widths']},indent=2))
print('component_PTH_ring_findings',len(ring_failures),'hole_to_trace_findings',len(hole_track_findings))
print(json.dumps(hole_track_findings,indent=2))
