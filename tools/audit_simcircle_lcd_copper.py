"""Independent geometric review of routed copper and quiet ground coverage.

Consumes native geometry from review_simcircle_lcd_routing.py. Does not replace
KiCad connectivity/clearance checks or electrical/thermal prototype tests.
Use --bind-exceptions once on reviewed source geometry and a bounded draft;
later audits require that source hash and the exact unchanged copper items.
"""
from pathlib import Path
import argparse, hashlib, json, math, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tmp/revc36_models/_validator_deps'))
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import make_valid
from shapely.validation import explain_validity


AREA_EPS=1e-7
CONTACT_EPS_MM=1e-6
POLYGON_NORMALIZATIONS={}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')


def shape(polygons):
    geometries=[Polygon(p['shell'],p['holes']) for p in polygons]
    checked=[]
    for g in geometries:
        if not g.is_valid:
            normalized=make_valid(g)
            delta=abs(normalized.area-g.area)
            if delta>1e-6:raise ValueError('Invalid native polygon with nonzero area repair; reject audit input')
            # Native filled contours can contain zero-width slit segments.
            # Their lossless normalization is explicit in the report.
            key=hashlib.sha256(g.wkb).hexdigest()
            POLYGON_NORMALIZATIONS[key]={'native_polygon_sha256':key,'reason':explain_validity(g),'area_change_mm2':delta}
            g=normalized
        checked.append(g)
    return unary_union(checked)


def item_key(item):
    """Ignore segment direction, but retain exact native geometry and net."""
    item=dict(item)
    if item['kind']=='track':item['start'],item['end']=sorted([item['start'],item['end']])
    return hashlib.sha256(json.dumps(item,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def copper_shape(item):
    if item['kind']=='via':return Point(item['position']).buffer(item['width']/2,quad_segs=64)
    if item['kind']=='track':return LineString([item['start'],item['end']]).buffer(item['width']/2,quad_segs=32)
    if item['kind'] in ('pad','zone'):return shape(item['polygons'])
    raise ValueError('Unsupported copper geometry: '+item['kind'])


def front_items(data):
    for part in data['parts']:
        for pad in part['pads']:
            polygons=pad['copper'].get('F.Cu',[])
            if polygons:
                yield {'kind':'pad','ref':part['ref'],'pin':pad['pin'],'net':pad['net'],
                       'layer':'F.Cu','polygons':polygons}
    for item in data['tracks']:
        if item['kind']=='via' or item['layer']=='F.Cu':yield item
    for zone in data['zones']:
        if zone['layer']=='F.Cu':yield {'kind':'zone',**zone}


def bind_exceptions(geometry,exception_path,output):
    data=json.loads(geometry.read_text());draft=json.loads(exception_path.read_text())
    if not isinstance(draft,list):raise ValueError('Binding input must be a list of bounded exception requests')
    items=list(front_items(data));bound=[]
    for ex in draft:
        if not ex.get('reason') or ex['net']=='GND':raise ValueError('Exception needs a reason and a non-GND net')
        boundary=box(*ex['bounds_absolute_mm'])
        selected={item_key(item):item for item in items if item['net']==ex['net'] and boundary.buffer(CONTACT_EPS_MM).covers(copper_shape(item))}
        if not selected:raise ValueError('No fully bounded source copper for exception '+str(ex))
        clearance=float(ex.get('clearance_mm',.127))
        if not 0<=clearance<=.5:raise ValueError('Exception clearance outside explicit review range 0..0.5 mm')
        bound.append({**ex,'clearance_mm':clearance,'items':[{'sha256':key,'geometry':selected[key]} for key in sorted(selected)]})
    companion=geometry.with_name(geometry.name.replace('.geometry.json','.kicad_pcb'))
    result={'schema':'simcircle.exact-copper-exceptions.v1','source_geometry':str(geometry.resolve()),
            'source_geometry_sha256':sha(geometry),'draft_sha256':sha(exception_path),
            'source_native_board_sha256':sha(companion) if companion.exists() else None,
            'scope':'Only exact listed source copper; ground allowance is its geometry plus stated clearance, not the bounding rectangle.',
            'exceptions':bound}
    write(output,result)
    return result


def load_exceptions(paths,current_items):
    current={item_key(x):x for x in current_items};approved={};problems=[];sources=[]
    for path in paths:
        manifest=json.loads(path.read_text());sources.append({'path':str(path),'sha256':sha(path)})
        if not isinstance(manifest,dict) or manifest.get('schema')!='simcircle.exact-copper-exceptions.v1':
            problems.append({'type':'unbound_copper_exception_manifest','path':str(path)});continue
        source=Path(manifest['source_geometry'])
        if not source.is_absolute():source=path.parent/source
        if not source.is_file() or sha(source)!=manifest['source_geometry_sha256']:
            problems.append({'type':'exception_source_missing_or_changed','path':str(path),'source':str(source)});continue
        source_keys={item_key(x) for x in front_items(json.loads(source.read_text()))}
        for ex in manifest['exceptions']:
            boundary=box(*ex['bounds_absolute_mm']);clearance=float(ex['clearance_mm'])
            if not ex.get('reason') or not 0<=clearance<=.5 or ex['net']=='GND' or not ex.get('items'):
                problems.append({'type':'invalid_exception','exception':ex});continue
            for entry in ex['items']:
                item=entry['geometry'];key=item_key(item);g=copper_shape(item)
                if key!=entry['sha256'] or key not in source_keys or item['net']!=ex['net'] or not boundary.buffer(CONTACT_EPS_MM).covers(g):
                    problems.append({'type':'exception_item_not_bound_to_source','entry':entry});continue
                if key not in current:
                    problems.append({'type':'bound_exception_copper_missing_or_changed','source_item':item});continue
                approved[key]={'net':ex['net'],'reason':ex['reason'],'clearance_mm':clearance,
                               'source_geometry_sha256':manifest['source_geometry_sha256'],
                               'copper_sha256':key,'geometry':item}
    return approved,problems,sources


def audit(data,spec,exception_paths=()):
    POLYGON_NORMALIZATIONS.clear()
    regions=[]
    origin=spec.get('origin_native_mm',[100,100])
    for r in spec['quiet_reserves']:
        if r.get('side','F') not in ('F','F.Cu'):raise ValueError('Quiet coverage audit currently supports F.Cu only')
        bounds=r['box']
        if not r.get('absolute',False):bounds=[bounds[0]+origin[0],bounds[1]+origin[1],bounds[2]+origin[0],bounds[3]+origin[1]]
        if not (bounds[0]<bounds[2] and bounds[1]<bounds[3]):raise ValueError('Invalid quiet rectangle')
        regions.append((r,box(*bounds)))
    items=list(front_items(data));approved,problems,exception_sources=load_exceptions(exception_paths,items)
    ground=[copper_shape(x) for x in items if x['net']=='GND']
    pads=[];drills=[];unsupported_drills=[]
    for part in data['parts']:
        for pad in part['pads']:
            dx,dy=pad['drill']
            if max(dx,dy)==0:
                for layer,polys in pad['copper'].items():
                    g=shape(polys)
                    if not g.is_empty:pads.append((part['ref'],pad['pin'],pad['net'],layer,g))
            elif math.isclose(dx,dy,abs_tol=1e-8):
                drills.append(Point(pad['position']).buffer(dx/2,quad_segs=64))
            elif pad.get('drill_polygons'):
                drills.append(shape(pad['drill_polygons']))
            else:
                # The older extractor omits slot rotation. Never subtract an
                # invented large circle that would conceal missing ground.
                envelope=Point(pad['position']).buffer(max(dx,dy)/2,quad_segs=64)
                unsupported_drills.append({'ref':part['ref'],'pin':pad['pin'],'size':pad['drill']})
                for r,region in regions:
                    if envelope.intersection(region).area>AREA_EPS:
                        problems.append({'type':'slot_geometry_missing_in_quiet_region','region':r['name'],**unsupported_drills[-1]})
    noted=[]
    for t in data['tracks']:
        if t['kind']!='via':continue
        radius=t['width']/2;center=Point(t['position'])
        drills.append(center.buffer(t['drill']/2,quad_segs=64))
        for ref,pin,net,layer,g in pads:
            # Analytic center-to-land distance catches tangent contact too;
            # polygonal circle intersection alone can miss it.
            edge_gap=center.distance(g)-radius
            if edge_gap<=CONTACT_EPS_MM:
                problems.append({'type':'via_annulus_touches_or_overlaps_SMD_land','via':t,'pad':ref+'.'+pin,
                                 'pad_net':net,'layer':layer,'edge_gap_mm':round(edge_gap,9)})
    for item in items:
        if item['net']=='GND':continue
        copper=copper_shape(item);key=item_key(item)
        for r,region in regions:
            area=region.intersection(copper).area
            if area<=AREA_EPS:continue
            record={'type':'non_GND_copper_in_quiet_region','region':r['name'],'copper':item,'area_mm2':area}
            if key in approved:record['exception']=approved[key];noted.append(record)
            else:problems.append(record)
    holes=unary_union(drills);gnd=unary_union(ground).difference(holes)
    # Only exact copper that exists in this board produces an allowed void.
    permitted=unary_union([copper_shape(ex['geometry']).buffer(ex['clearance_mm'],quad_segs=32) for ex in approved.values()])
    coverage=[]
    for r,region in regions:
        target=region.difference(holes);required=target.difference(permitted)
        covered=required.intersection(gnd);missing=required.difference(gnd)
        percent=100*covered.area/required.area if required.area else 100.
        threshold=float(r.get('minimum_ground_coverage_percent',95))
        if not 0<threshold<=100:raise ValueError('Invalid ground coverage threshold')
        components=list(covered.geoms) if hasattr(covered,'geoms') else [covered]
        gaps=list(missing.geoms) if hasattr(missing,'geoms') else [missing]
        record={'region':r['name'],'region_area_mm2':region.area,'nominal_drill_area_excluded_mm2':region.intersection(holes).area,
                'documented_clearance_allowance_area_mm2':target.intersection(permitted).area,
                'required_area_mm2':required.area,'uncovered_area_mm2':missing.area,
                'largest_uncovered_piece_mm2':max((g.area for g in gaps),default=0),
                'front_GND_coverage_percent':round(percent,6),'minimum_coverage_percent':threshold,
                'ground_pieces_larger_than_0_01mm2':sum(g.area>.01 for g in components),
                'uncovered_bounds_mm':list(missing.bounds) if not missing.is_empty else []}
        coverage.append(record)
        if required.area<=AREA_EPS:problems.append({'type':'quiet_region_has_no_required_ground_area',**record})
        elif percent+1e-6<threshold:problems.append({'type':'quiet_ground_coverage_below_threshold',**record})
    return {'scope':'Copper geometry review, not runtime/thermal/impedance or continuous return-path qualification',
            'method':['Front GND includes filled zones, pads, tracks and via annuli; nominal drill apertures are excluded, conservatively including specified filled/capped thermal drills.',
                      'All front non-GND copper, including pads and zones, is checked against quiet regions.',
                      'No ordinary via annulus may touch any SMT land on either copper layer, including the same net.',
                      'Exceptions require exact source geometry and source hash; coverage allowance is actual copper plus explicit clearance.',
                      'Area coverage and piece counts do not establish a continuous ground return path or heat flow.'],
            'issues':problems,'documented_exceptions':noted,'exception_sources':exception_sources,
            'zero_area_native_contour_normalizations':list(POLYGON_NORMALIZATIONS.values()),
            'quiet_ground_coverage':coverage,'slotted_holes_without_native_polygons':unsupported_drills,
            'net_statistics':data['net_statistics'],'status':'PASS' if not problems else 'REVIEW_REQUIRED'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geometry',type=Path)
    parser.add_argument('--placements',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--exceptions',type=Path,nargs='+',default=[])
    parser.add_argument('--bind-exceptions',action='store_true')
    a=parser.parse_args()
    if a.bind_exceptions:
        if len(a.exceptions)!=1:parser.error('--bind-exceptions requires one bounded draft --exceptions file')
        result=bind_exceptions(a.geometry,a.exceptions[0],a.output)
        print(json.dumps({'bound_exceptions':len(result['exceptions']),'items':sum(len(x['items']) for x in result['exceptions']),'output':str(a.output)}));return
    if not a.placements:parser.error('--placements is required for an audit')
    output=audit(json.loads(a.geometry.read_text()),json.loads(a.placements.read_text()),a.exceptions)
    output.update(geometry_sha256=sha(a.geometry),placement_spec_sha256=sha(a.placements))
    write(a.output,output)
    print(json.dumps({'status':output['status'],'issues':len(output['issues']),'output':str(a.output)},indent=2))
    for issue in output['issues'][:20]:print(json.dumps(issue))
    if output['issues']:raise SystemExit(1)


if __name__=='__main__':main()
