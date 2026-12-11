"""Independent, read-only review of LCD-outline controller placement.

Run in system Python; geometry is extracted in native KiCad Python from private
copies. This verifies a placement sample, never routing or factory readiness.
"""
from __future__ import annotations
import argparse, collections, hashlib, importlib.util, json, math, shutil
import subprocess, sys, tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
KPY=Path('C:/Program Files/KiCad/10.0/bin/python.exe')
REFERENCE=ROOT/'hardware/pcb/simcircle_36mm_remote/simcircle_36mm_remote.kicad_pcb'
REV_B=ROOT/'hardware/pcb/simcircle_rev_b/simcircle_rev_b.kicad_pcb'
DESIGN=ROOT/'hardware/pcb/simcircle_36mm_remote/design.json'
ORIGIN=(100.,100.)
POLY_ERROR=.001

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def native(path):
 import pcbnew as p
 b=p.LoadBoard(str(path))
 def xy(v):return [p.ToMM(v.x),p.ToMM(v.y)]
 def polygons(poly):
  def chain(c):return [xy(c.CPoint(i)) for i in range(c.PointCount())]
  return [{'shell':chain(poly.COutline(i)),'holes':[chain(poly.Hole(i,j)) for j in range(poly.HoleCount(i))]} for i in range(poly.OutlineCount())]
 def shape_points(g):
  if g.GetShape()==p.SHAPE_T_SEGMENT:return [xy(g.GetStart()),xy(g.GetEnd())]
  if g.GetShape()==p.SHAPE_T_RECT:
   a,z=xy(g.GetStart()),xy(g.GetEnd());return [a,[a[0],z[1]],z,[z[0],a[1]]]
  if g.GetShape()==p.SHAPE_T_CIRCLE:
   c,r=xy(g.GetCenter()),p.ToMM(g.GetRadius())
   return [[c[0]+r*math.cos(t*math.pi/64),c[1]+r*math.sin(t*math.pi/64)] for t in range(128)]
  poly=p.SHAPE_POLY_SET();g.TransformShapeToPolygon(poly,g.GetLayer(),0,p.FromMM(POLY_ERROR),p.ERROR_OUTSIDE,False)
  return [pt for item in polygons(poly) for pt in item['shell']]
 out={'layers':b.GetCopperLayerCount(),'thickness_mm':p.ToMM(b.GetDesignSettings().GetBoardThickness()),'tracks_and_vias':len(list(b.GetTracks())),'zones':b.GetAreaCount(),'edges':[],'parts':[]}
 for g in b.GetDrawings():
  if g.GetLayer()!=p.Edge_Cuts:continue
  edge={'kind':str(g.GetShape()),'start':xy(g.GetStart()),'end':xy(g.GetEnd())}
  if g.GetShape()==p.SHAPE_T_SEGMENT:edge['type']='line'
  elif g.GetShape()==p.SHAPE_T_ARC:
   edge.update(type='arc',center=xy(g.GetCenter()),mid=xy(g.GetArcMid()),radius_mm=p.ToMM(g.GetRadius()),angle_degrees=g.GetArcAngle().AsDegrees())
  elif g.GetShape()==p.SHAPE_T_CIRCLE:edge.update(type='circle',center=xy(g.GetCenter()),radius_mm=p.ToMM(g.GetRadius()))
  else:edge['type']='unsupported'
  out['edges'].append(edge)
 for f in b.GetFootprints():
  f.BuildCourtyardCaches();side='B' if f.IsFlipped() else 'F'
  z={'ref':f.GetReference(),'value':f.GetValue(),'mpn':f.GetField('MPN').GetText() if f.GetField('MPN') else '', 'footprint':f.GetFPID().GetUniStringLibId(),'side':side,'position':xy(f.GetPosition()),'orientation_deg':f.GetOrientationDegrees(),'dnp':f.IsDNP(),'excluded_from_bom':f.IsExcludedFromBOM(),'excluded_from_positions':f.IsExcludedFromPosFiles(),'courtyards':polygons(f.GetCourtyard(p.B_CrtYd if f.IsFlipped() else p.F_CrtYd)),'fab_points':[],'pads':[]}
  for g in f.GraphicalItems():
   if g.GetClass()=='PCB_SHAPE' and g.GetLayer()==(p.B_Fab if f.IsFlipped() else p.F_Fab):z['fab_points'].extend(shape_points(g))
  for idx,pad in enumerate(f.Pads()):
   q={'index':idx,'number':pad.GetNumber(),'net':pad.GetNetname(),'attribute':int(pad.GetAttribute()),'npth':pad.GetAttribute()==p.PAD_ATTRIB_NPTH,'through_hole':pad.GetAttribute() in (p.PAD_ATTRIB_PTH,p.PAD_ATTRIB_NPTH),'drill_size_mm':xy(pad.GetDrillSize()),'size_mm':xy(pad.GetSize()),'shape':int(pad.GetShape()),'position':xy(pad.GetPosition()),'copper':{},'hole':[]}
   q.update(paste_layers=[k for k,l in [('F',p.F_Paste),('B',p.B_Paste)] if pad.IsOnLayer(l)],mask_layers=[k for k,l in [('F',p.F_Mask),('B',p.B_Mask)] if pad.IsOnLayer(l)],local_position_mm=xy(pad.GetFPRelativePosition()),relative_angle_deg=pad.GetFPRelativeOrientation().AsDegrees())
   for key,layer in [('F',p.F_Cu),('B',p.B_Cu)]:
    if pad.IsOnLayer(layer) and not q['npth']:
     poly=p.SHAPE_POLY_SET();pad.TransformShapeToPolygon(poly,layer,0,p.FromMM(POLY_ERROR),p.ERROR_OUTSIDE,False);q['copper'][key]=polygons(poly)
   if max(q['drill_size_mm'])>0:
    poly=p.SHAPE_POLY_SET();pad.TransformHoleToPolygon(poly,0,p.FromMM(POLY_ERROR),p.ERROR_OUTSIDE);q['hole']=polygons(poly)
   z['pads'].append(q)
  out['parts'].append(z)
 return out

def outline_polygon(edges):
 from shapely.geometry import Polygon, LineString
 from shapely.ops import polygonize, unary_union
 paths=[]
 for e in edges:
  if e['type']=='line':points=[e['start'],e['end']]
  elif e['type']=='arc':
   c=e['center'];a=math.atan2(e['start'][1]-c[1],e['start'][0]-c[0]);z=math.atan2(e['end'][1]-c[1],e['end'][0]-c[0]);m=math.atan2(e['mid'][1]-c[1],e['mid'][0]-c[0]);sweep=(z-a)%(2*math.pi)
   if (m-a)%(2*math.pi)>sweep+1e-8:sweep-=2*math.pi
   steps=max(2,math.ceil(abs(sweep)/.002));points=[[c[0]+e['radius_mm']*math.cos(a+sweep*i/steps),c[1]+e['radius_mm']*math.sin(a+sweep*i/steps)] for i in range(steps+1)]
   points[0],points[-1]=e['start'],e['end']
  elif e['type']=='circle':
   c=e['center'];points=[[c[0]+e['radius_mm']*math.cos(i*math.pi/2000),c[1]+e['radius_mm']*math.sin(i*math.pi/2000)] for i in range(4001)]
   points[-1]=points[0]
  else:raise ValueError('Unsupported Edge.Cuts geometry '+str(e))
  paths.append(LineString(points))
 found=list(polygonize(unary_union(paths)))
 if len(found)!=1:raise ValueError('Expected one closed outer board outline, found '+str(len(found)))
 return found[0]

def analyze(data,args):
 from shapely.geometry import Polygon, MultiPoint, GeometryCollection, Point
 from shapely.ops import unary_union
 def geom(items):
  pp=[Polygon(x['shell'],x['holes']) for x in items]
  if any(not x.is_valid for x in pp):raise ValueError('Invalid native geometry')
  return unary_union(pp) if pp else GeometryCollection()
 issues=[];warnings=[]
 def problem(kind,**kw):issues.append({'kind':kind,**kw})
 def warning(kind,**kw):warnings.append({'kind':kind,**kw})
 cand=data['candidate'];fps={x['ref']:x for x in cand['parts']};baseline={x['ref']:x for x in data['reference']['parts']};revb={x['ref']:x for x in data['rev_b']['parts']}
 design={x['ref']:x for x in json.loads(DESIGN.read_text())['parts']}
 expected=set(baseline)|{'H1','H2'}
 if len(fps)!=len(cand['parts']) or set(fps)!=expected:problem('reference_contract',expected_count=len(expected),actual_count=len(fps),missing=sorted(expected-set(fps)),extra=sorted(set(fps)-expected))
 if cand['layers']!=2:problem('copper_layer_count',actual=cand['layers'])
 if abs(cand['thickness_mm']-1.6)>1e-6:problem('board_thickness',actual=cand['thickness_mm'],expected=1.6)
 if cand['tracks_and_vias'] or cand['zones']:warning('candidate_contains_routing_not_covered_by_placement_review',tracks_and_vias=cand['tracks_and_vias'],zones=cand['zones'])
 def contract(f):
  sign=-1 if f['side']=='B' else 1
  def layers(values):return tuple(sorted(('F' if x=='B' else 'B') if sign<0 else x for x in values))
  return collections.Counter((q['number'],q['net'],q['attribute'],tuple(q['size_mm']),tuple(q['drill_size_mm']),q['shape'],layers(q['paste_layers']),layers(q['mask_layers']),layers(q['copper']),round(q['local_position_mm'][0],4),round(q['local_position_mm'][1]*sign,4),round((q['relative_angle_deg']*sign)%180,3)) for q in f['pads'])
 for ref in sorted(set(baseline)&set(fps)):
  a,z=baseline[ref],fps[ref]
  for key in ['value','mpn','footprint','dnp','excluded_from_bom','excluded_from_positions']:
   if a[key]!=z[key]:problem('unchanged_component_metadata',ref=ref,field=key,expected=a[key],actual=z[key])
  if contract(a)!=contract(z):problem('physical_pad_net_contract',ref=ref,missing=[list(x) for x in (contract(a)-contract(z)).elements()],extra=[list(x) for x in (contract(z)-contract(a)).elements()])
  if z['side']!='B':problem('electrical_footprint_not_on_rear',ref=ref,actual_side=z['side'])
 if fps.get('U2',{}).get('orientation_deg')!=0:problem('imu_firmware_orientation_contract',actual=fps.get('U2',{}).get('orientation_deg'),expected=0)
 board=outline_polygon(cand['edges']);cx,cy=ORIGIN
 radius=18.5;join=math.sqrt(radius**2-11.5**2)
 expected_shape=Point(cx,cy).buffer(radius,quad_segs=4096).union(Polygon([(cx-11.5,cy+join),(cx+11.5,cy+join),(cx+11.5,cy+27),(cx-11.5,cy+27)]))
 haus=board.boundary.hausdorff_distance(expected_shape.boundary);symdiff=board.symmetric_difference(expected_shape).area
 if haus>.001 or symdiff>.002:problem('outline_differs_from_analytic_STEP',hausdorff_mm=haus,symmetric_difference_mm2=symdiff)
 for e in cand['edges']:
  if e['type']=='arc' and (math.dist(e['center'],ORIGIN)>2e-6 or abs(e['radius_mm']-18.5)>2e-6):problem('analytic_arc_center_or_radius',edge=e)
 if collections.Counter(x['type'] for x in cand['edges'])!={'arc':2,'line':3}:problem('analytic_outline_entity_contract',edges=cand['edges'])
 for ref,x in [('H1',-9.625),('H2',9.625)]:
  f=fps.get(ref)
  if not f:continue
  if math.dist(f['position'],[cx+x,cy+21.15])>1e-6:problem('mount_hole_center',ref=ref,expected=[cx+x,cy+21.15],actual=f['position'])
  if len(f['pads'])!=1 or not f['pads'][0]['npth'] or f['pads'][0]['drill_size_mm']!=[2.,2.] or f['pads'][0]['net']:problem('mount_hole_contract',ref=ref)
 header=[]
 j3={q['number']:q for q in fps.get('J3',{}).get('pads',[])}
 for number,net in enumerate(['LCD_RST','LCD_CS','LCD_DC','LCD_MOSI','LCD_SCK','GND','SYS_SW'],1):
  q=j3.get(str(number));expected_position=[cx+(number-4)*2.54,cy+24.75]
  if not q or math.dist(q['position'],expected_position)>1e-6 or q['net']!=net:problem('assumed_LCD_header_row_contract',pad=number,expected_net=net,expected_position=expected_position,actual=q)
  else:header.append({'pad':number,'net':net,'position_mm':q['position'],'drill_mm':q['drill_size_mm']})
 remote={}
 for ref,signal in [('J5','GATE'),('J6','GAME1'),('J7','GAME2')]:
  f=fps.get(ref)
  if not f:continue
  if {(q['number'],q['net']) for q in f['pads']}!={('1',signal),('2','GND')}:problem('remote_button_pair',ref=ref)
  if not all(q['position'][0]<cx and q['position'][1]>cy for q in f['pads']):problem('buttons_not_lower_left_in_display_front_view',ref=ref)
  remote[ref]={'signal_red_pad1':signal,'black_pad2':'GND','pad_positions_mm':[q['position'] for q in f['pads']]}
 nc={q['net'] for f in fps.values() for q in f['pads'] if q['net'].startswith('unconnected-')};active={q['net'] for f in fps.values() for q in f['pads'] if q['net'] and not q['net'].startswith('unconnected-')}
 if len(active)!=56 or len(nc)!=38:problem('net_count',active=len(active),nc=len(nc))
 if active!={q['net'] for f in baseline.values() for q in f['pads'] if q['net'] and not q['net'].startswith('unconnected-')}:problem('active_net_identity')
 bodies={};courts={};copper={};holes=[];edge_results=[]
 def edge_clearance(g):
  if g.is_empty:return None
  if board.covers(g):return g.distance(board.boundary)
  outside=g.difference(board)
  return -max(Point(x,y).distance(board) for p in ([outside] if outside.geom_type=='Polygon' else list(outside.geoms)) if p.geom_type=='Polygon' for x,y in p.exterior.coords)
 vippo_spec={'U1':('57',.3,9),'U3':('17',.2,4),'U4':('15',.2,15)};vippo_counts=collections.Counter()
 for ref,f in fps.items():
  bodies[ref]=MultiPoint(f['fab_points']).convex_hull if f['fab_points'] else GeometryCollection();courts[ref]=geom(f['courtyards'])
  if ref not in ('J2','H1','H2') and not bodies[ref].is_empty and not board.buffer(.00001).covers(bodies[ref]):problem('component_body_outside_board',ref=ref,clearance_mm=edge_clearance(bodies[ref]))
  for q in f['pads']:
   for side,polys in q['copper'].items():
    g=geom(polys);copper[(ref,q['index'],side)]=g;clear=edge_clearance(g)
    if clear is not None:
     edge_results.append({'ref':ref,'pad':q['number'],'kind':'copper_'+side,'clearance_mm':clear})
     if clear<args.copper_edge-1e-6:problem('copper_to_general_outline',ref=ref,pad=q['number'],side=side,clearance_mm=clear,required_mm=args.copper_edge)
   if q['hole']:
    g=geom(q['hole']);clear=edge_clearance(g);edge_results.append({'ref':ref,'pad':q['number'],'kind':'drill','clearance_mm':clear})
    if clear<args.hole_edge-1e-6:problem('drill_to_general_outline',ref=ref,pad=q['number'],clearance_mm=clear,required_mm=args.hole_edge)
    spec=vippo_spec.get(ref);vippo=bool(spec and q['number']==spec[0] and q['net']=='GND' and q['drill_size_mm']==[spec[1],spec[1]] and not q['npth'])
    if vippo:vippo_counts[ref]+=1
    holes.append((ref,q,g,vippo))
 for ref,(_,_,count) in vippo_spec.items():
  if vippo_counts[ref]!=count:problem('thermal_vippo_count',ref=ref,actual=vippo_counts[ref],expected=count)
 physical=[ref for ref in fps if design.get(ref,{}).get('assembly_kind')=='SMT component' or ref=='J2'];smt=[ref for ref in physical if ref!='J2']
 if len(smt)!=69:problem('SMT_count',actual=len(smt),expected=69)
 pairs=0
 for i,ref in enumerate(physical):
  if bodies[ref].is_empty or courts[ref].is_empty:problem('missing_body_or_courtyard',ref=ref)
  for other in physical[i+1:]:
   if fps[ref]['side']!=fps[other]['side']:continue
   pairs+=1
   for label,geo in [('body',bodies),('courtyard',courts)]:
    area=geo[ref].intersection(geo[other]).area
    if area>1e-8:problem('same_side_'+label+'_overlap',references=[ref,other],area_mm2=area)
 for ref in ['TP1','TP2','TP3']:
  if ref not in fps:continue
  exposed=unary_union([g for (rr,i,ss),g in copper.items() if rr==ref and ss==fps[ref]['side']])
  for other in physical:
   if fps[ref]['side']==fps[other]['side'] and exposed.intersection(courts[other]).area>1e-8:problem('service_probe_pad_obstructed',ref=ref,component=other)
 projections=0
 for ref,q,hole,vippo in holes:
  for other in physical:
   if ref==other:continue
   side=fps[other]['side'];projections+=1;projection=hole.union(copper.get((ref,q['index'],side),GeometryCollection()))
   body_area=projection.intersection(bodies[other]).area;court_area=projection.intersection(courts[other]).area
   if body_area>1e-8:problem('through_hole_or_land_body_overlap',hole_ref=ref,hole_pad=q['number'],other_ref=other,area_mm2=body_area,vippo=vippo)
   elif court_area>1e-8:warning('through_hole_or_land_courtyard_overlap',hole_ref=ref,hole_pad=q['number'],other_ref=other,area_mm2=court_area,vippo=vippo)
 keys=list(copper)
 for i,key in enumerate(keys):
  ref,idx,side=key
  for key2 in keys[i+1:]:
   other,idx2,side2=key2
   if ref==other or side!=side2:continue
   area=copper[key].intersection(copper[key2]).area
   if area>1e-8:problem('distinct_footprint_copper_overlap',references=[ref,other],indices=[idx,idx2],side=side,area_mm2=area)
 # Infer mirror/rotation from native pad centers, avoiding angle convention guesses.
 def affine(ref):
  a,z=revb[ref],fps[ref];ap={q['number']:q for q in a['pads'] if q['number'] and sum(v['number']==q['number'] for v in a['pads'])==1};zp={q['number']:q for q in z['pads'] if q['number'] in ap};vectors=[([ap[n]['position'][i]-a['position'][i] for i in (0,1)],[zp[n]['position'][i]-z['position'][i] for i in (0,1)]) for n in ap]
  for av,az in vectors:
   for bv,bz in vectors:
    det=av[0]*bv[1]-bv[0]*av[1]
    if abs(det)<.01:continue
    m=[[(az[0]*bv[1]-bz[0]*av[1])/det,(-az[0]*bv[0]+bz[0]*av[0])/det],[(az[1]*bv[1]-bz[1]*av[1])/det,(-az[1]*bv[0]+bz[1]*av[0])/det]]
    if max(math.dist([sum(m[i][j]*v[j] for j in (0,1)) for i in (0,1)],w) for v,w in vectors)>1e-5:raise ValueError('Non-rigid IC pads '+ref)
    return m
  raise ValueError('Insufficient distinct pad geometry '+ref)
 def transform_box(ref,box):
  m=affine(ref);o=fps[ref]['position'];x0,y0,x1,y1=box
  return Polygon([[o[i]+sum(m[i][j]*v[j] for j in (0,1)) for i in (0,1)] for v in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]),m
 constraints=json.loads((ROOT/'tmp/revc36_electrical_constraints.json').read_text());clock=next(x for x in constraints['critical_islands'] if x['name']=='40MHz oscillator')
 reserves=[]
 for label,box in clock['rev_b_quiet_boxes_relative_to_U1_center_mm'].items():
  region,m=transform_box('U1',box);reserves.append((label,'U1',region))
 region,m=transform_box('U2',[-2.1,-2.1,2.1,2.1]);reserves.append(('IMU','U2',region))
 m=affine('U1');clock_residuals={}
 for ref in clock['refs']:
  relative=[revb[ref]['position'][i]-revb['U1']['position'][i] for i in (0,1)];expected_pos=[fps['U1']['position'][i]+sum(m[i][j]*relative[j] for j in (0,1)) for i in (0,1)];residual=math.dist(expected_pos,fps[ref]['position']);clock_residuals[ref]=residual
  if residual>.01:problem('clock_island_transform_changed',ref=ref,residual_mm=residual)
 placement_evidence=None
 if args.placement_spec:
  path=Path(args.placement_spec);spec=json.loads(path.read_text());off=spec['origin_native_mm']
  if set(spec['placements'])|{x['ref'] for x in spec['mounting_holes']}!=set(fps):problem('placement_metadata_ref_set')
  for ref,d in spec['placements'].items():
   if ref not in fps:continue
   expected_pos=[d['origin'][i]+off[i] for i in (0,1)]
   if math.dist(expected_pos,fps[ref]['position'])>1e-5 or d['side']!=fps[ref]['side'] or abs((d['angle']-fps[ref]['orientation_deg']+180)%360-180)>1e-5:problem('placement_metadata_transform',ref=ref,expected=expected_pos,actual=fps[ref]['position'])
  for r in spec['quiet_reserves']:
   x0,y0,x1,y1=r['box'];owner=r['owner'];region=Polygon([(x0+off[0],y0+off[1]),(x1+off[0],y0+off[1]),(x1+off[0],y1+off[1]),(x0+off[0],y1+off[1])])
   if r['side']==fps[owner]['side']:problem('quiet_reserve_not_opposite',name=r['name'])
   reserves.append(('DECLARED '+r['name'],owner,region))
  placement_evidence={'sha256':digest(path),'quiet_reserves':len(spec['quiet_reserves'])}
 quiet=[]
 for label,owner,region in reserves:
  opposite='F' if fps[owner]['side']=='B' else 'B';quiet.append({'name':label,'owner':owner,'opposite_side':opposite,'polygon_mm':[list(pt) for pt in region.exterior.coords]})
  for (ref,idx,side),g in copper.items():
   q=fps[ref]['pads'][idx]
   if side!=opposite or q['net']=='GND':continue
   area=region.intersection(g).area
   if area>1e-8:problem('opposite_non_GND_pad_in_quiet_reserve',reserve=label,owner=owner,ref=ref,pad=q['number'],net=q['net'],area_mm2=area)
  for ref,q,g,vippo in holes:
   if q['npth'] and region.intersection(g).area>1e-8:problem('NPTH_breaks_quiet_ground',reserve=label,ref=ref)
 locality=[]
 def distance(ref,pad,owner,ownerpads):
  a=next(q for q in fps[ref]['pads'] if q['number']==pad);b=[q for q in fps[owner]['pads'] if q['number'] in ownerpads];target=min(b,key=lambda q:math.dist(a['position'],q['position']))
  return math.dist(a['position'],target['position']),a['position'],target['position'],target['number']
 for ref,pad,owner,pins,limit in [('C13','1','U2',['5'],2.5),('C14','1','U2',['8'],2.5),('C15','1','U2',['8'],3.5),('C26','1','U5',['5'],2.5),('C25','1','U6',['5'],3.),('C19','1','U4',['1','12','13'],3.),('C20','1','U4',['10','11'],4.),('C21','1','U4',['10','11'],6.),('C22','1','U4',['3','4','5'],4.),('C23','1','U4',['3','4','5'],6.),('C24','1','U4',['3','4','5'],8.),('C16','1','U3',['13'],3.),('C17','1','U3',['2','3'],3.),('C18','1','U3',['10','11'],5.)]:
  dist,a,b,pin=distance(ref,pad,owner,pins);entry={'ref':ref,'pad':pad,'owner':owner,'owner_pin':pin,'pad_center_distance_mm':dist,'pad_mm':a,'owner_pad_mm':b,'review_threshold_mm':limit};locality.append(entry)
  if dist>limit:warning('local_capacitor_distance_requires_review',**entry)
 protection_spans=[]
 for ref,pad,owner,pins in [('R27','1','Q4',['4']),('R28','1','Q5',['4']),('J1','2','Q4',['1','2','3']),('Q5','1','R25',['1']),('U6','3','Q4',['4']),('U6','2','Q5',['4'])]:
  dist,a,b,pin=distance(ref,pad,owner,pins);protection_spans.append({'from':ref+'.'+pad,'to':owner+'.'+pin,'straight_line_pad_distance_mm':dist,'from_pad_mm':a,'to_pad_mm':b})
  if ref in ['R27','R28'] and dist>6:warning('gate_bleeder_locality',ref=ref,owner=owner,pad_distance_mm=dist)
 # Return actual distances as review evidence; these placement thresholds are
 # not manufacturer-qualified routing inductance limits.
 usb=bodies['J2'];usb_overhang=max(0,cy-18.5-usb.bounds[1]);usb_center=(usb.bounds[0]+usb.bounds[2])/2
 if usb_center<cx-.5 or usb_center>cx+.5 or usb.bounds[1]>=cy-18.5:problem('USB_not_at_display_top_center',bounds_mm=list(usb.bounds))
 return {'status':'FAIL' if issues else ('PASS_WITH_REVIEW_ITEMS' if warnings else 'PASS'),'scope':'Independent placement, mechanical model alignment and electrical preservation only; unrouted sample, not a fabrication or runtime qualification','issues':issues,'warnings':warnings,'component_count':len(fps),'SMT_count':len(smt),'physical_package_count':len(physical),'active_nets':len(active),'NC_nets':len(nc),'placement_sides':dict(collections.Counter(f['side'] for f in fps.values())),'track_and_via_count':cand['tracks_and_vias'],'outline':{'bounds_mm':list(board.bounds),'area_mm2':board.area,'analytic_model_hausdorff_mm':haus,'analytic_model_symmetric_difference_mm2':symdiff,'entity_counts':dict(collections.Counter(e['type'] for e in cand['edges']))},'LCD_header':{'pitch_mm':2.54,'row_source_Z_mm':24.75,'qualification':'WORKING ASSUMPTION from breadboard pitch and approximate dummy header center; actual mating fit unverified','pads':header},'mounting_holes':{'diameter_mm':2.,'centers_mm':[[90.375,121.15],[109.625,121.15]],'qualification':'Aligned to measured user model, not supplier/tolerance-qualified M2 clearance'},'USB_body_front_overhang_mm':usb_overhang,'USB_body_front_view_center_x_mm':usb_center,'USB_mating_cable_fit':'UNVERIFIED','remote_buttons':remote,'thermal_vippo_counts':dict(vippo_counts),'same_side_package_pairs':pairs,'hole_projection_pairs':projections,'native_polygon_error_mm':POLY_ERROR,'minimum_edge_clearances':sorted(edge_results,key=lambda x:x['clearance_mm'])[:25],'declared_placement_evidence':placement_evidence,'quiet_reserve_checks':quiet,'clock_transform_residuals_mm':clock_residuals,'capacitor_locality':locality,'protection_connection_spans':protection_spans,'protection_routing_review':'The FET pair is separated from the lower shunts/protector. These straight-line spans are unrouted lower bounds, not trace lengths. Wide copper, appropriate Kelvin sensing, voltage-drop/protection-trip analysis and uninterrupted quiet-region ground remain unresolved.','required_firmware_profile':'SIMCIRCLE_REV_B=1 plus SIMCIRCLE_LCD_MATE=1; compile-only build-lcd-mate-firmware.ps1; U2 rear0 degrees must not use legacy RevB axis defaults.','remaining_limits':['No traces or functional routing evaluated; preserve continuous front GND in listed quiet regions.','LCD module pin pitch/center/housing/mating lengths require real fit check; source pins are dummy bars.','2.5 mm conceptual PCB spacing clears modeled 1 mm underside components but actual solder/header/standoffs/tolerances are unverified.','USB cable housing and enclosure access require physical mating test.','69 rear-side SMT assembly and U2 B0 orientation are layout contracts; sensor axes and all code require assembled runtime validation.']}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('candidate');ap.add_argument('--output',default=str(HERE/'candidate_review.json'));ap.add_argument('--snapshot',default=str(HERE/'candidate_native_geometry.json'));ap.add_argument('--placement-spec');ap.add_argument('--worker',action='store_true');ap.add_argument('--reference',default=str(REFERENCE));ap.add_argument('--rev-b',default=str(REV_B));ap.add_argument('--copper-edge',type=float,default=.35);ap.add_argument('--hole-edge',type=float,default=.25)
 args=ap.parse_args()
 if args.worker:
  Path(args.output).write_text(json.dumps({'candidate':native(args.candidate),'reference':native(args.reference),'rev_b':native(args.rev_b)}));return
 candidate=Path(args.candidate).resolve();reference=Path(args.reference).resolve();rev_b=Path(args.rev_b).resolve()
 source_hashes={str(p):digest(p) for p in [candidate,reference,rev_b]}
 # Keep native projects outside synced Dropbox. A sync process can transiently
 # hold an otherwise finished directory open during cleanup on Windows.
 with tempfile.TemporaryDirectory(prefix='simcircle_geometry_',ignore_cleanup_errors=True) as temp:
  temp=Path(temp)
  for name,source in [('candidate',candidate),('reference',reference),('rev_b',rev_b)]:
   shutil.copyfile(source,temp/(name+'.kicad_pcb'))
   project=source.with_suffix('.kicad_pro')
   if not project.exists():project=REFERENCE.with_suffix('.kicad_pro')
   if project.exists():shutil.copyfile(project,temp/(name+'.kicad_pro'))
  raw=temp/'raw.json'
  command=[str(KPY),str(Path(__file__).resolve()),str(temp/'candidate.kicad_pcb'),'--reference',str(temp/'reference.kicad_pcb'),'--rev-b',str(temp/'rev_b.kicad_pcb'),'--worker','--output',str(raw)]
  completed=subprocess.run(command,capture_output=True,text=True)
  if completed.returncode:raise RuntimeError(completed.stdout+completed.stderr)
  shutil.copyfile(raw,args.snapshot);data=json.loads(raw.read_text())
 sys.path.insert(0,str(ROOT/'tmp/revc36_models/_validator_deps'))
 result=analyze(data,args)
 assert all(digest(p)==sha for p,sha in source_hashes.items()),'Source changed during read-only review'
 result.update(candidate=str(candidate),candidate_sha256=source_hashes[str(candidate)],reference_sha256=source_hashes[str(reference)],rev_b_sha256=source_hashes[str(rev_b)],sources_unchanged=True,validator_sha256=digest(__file__),native_geometry_sha256=digest(args.snapshot),mechanical_contract_sha256=digest(HERE/'mechanical_contract.json'))
 Path(args.output).write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'status':result['status'],'issues':len(result['issues']),'warnings':len(result['warnings']),'output':args.output}))
 for item in result['issues'][:30]:print(json.dumps(item))
 for item in result['warnings'][:15]:print(json.dumps(item))
 if result['issues']:sys.exit(1)

if __name__=='__main__':main()
