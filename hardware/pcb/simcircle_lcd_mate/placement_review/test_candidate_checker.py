"""Negative mutations of audit snapshots; never modifies a PCB."""
import argparse, copy, importlib.util, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('review',HERE/'check_integrated_candidate.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
sys.path.insert(0,str(m.ROOT/'tmp/revc36_models/_validator_deps'))
original=json.loads((HERE/'candidate_native_geometry.json').read_text())
args=argparse.Namespace(copper_edge=.35,hole_edge=.25,placement_spec=None)
def fp(d,ref):return next(x for x in d['candidate']['parts'] if x['ref']==ref)
def pad(d,ref,num):return next(x for x in fp(d,ref)['pads'] if x['number']==num)
cases=[]
def case(label,kind,change):cases.append((label,kind,change))
case('missing Schottky','reference_contract',lambda d:d['candidate']['parts'].remove(fp(d,'D1')))
case('MCU wrong MPN','unchanged_component_metadata',lambda d:fp(d,'U1').update(mpn='WRONG'))
case('front SMT','electrical_footprint_not_on_rear',lambda d:fp(d,'R1').update(side='F'))
case('front USB','electrical_footprint_not_on_rear',lambda d:fp(d,'J2').update(side='F'))
case('IMU wrong angle','imu_firmware_orientation_contract',lambda d:fp(d,'U2').update(orientation_deg=90))
case('three layers','copper_layer_count',lambda d:d['candidate'].update(layers=3))
case('wrong thickness','board_thickness',lambda d:d['candidate'].update(thickness_mm=.8))
case('hole shifted','mount_hole_center',lambda d:fp(d,'H1').update(position=[90.5,121.15]))
case('hole drilled small','mount_hole_contract',lambda d:fp(d,'H2')['pads'][0].update(drill_size_mm=[1.8,1.8]))
case('hole accidentally plated','mount_hole_contract',lambda d:fp(d,'H2')['pads'][0].update(npth=False))
case('reversed LCD pin one','assumed_LCD_header_row_contract',lambda d:pad(d,'J3','1').update(position=[107.62,124.75]))
case('LCD pin wrong net','assumed_LCD_header_row_contract',lambda d:pad(d,'J3','1').update(net='GND'))
case('button black raw battery','remote_button_pair',lambda d:pad(d,'J5','2').update(net='CELL_N'))
case('button on upper right','buttons_not_lower_left_in_display_front_view',lambda d:pad(d,'J6','1').update(position=[110,90]))
case('wrong MCU physical pad size','physical_pad_net_contract',lambda d:pad(d,'U1','1').update(size_mm=[1,1]))
case('wrong MCU local pin position','physical_pad_net_contract',lambda d:pad(d,'U1','1').update(local_position_mm=[5,5]))
case('wrong USB slot drill','physical_pad_net_contract',lambda d:pad(d,'J2','SH').update(drill_size_mm=[.4,.4]))
case('lost thermal via','thermal_vippo_count',lambda d:next(q for q in fp(d,'U1')['pads'] if q['number']=='57' and q['through_hole']).update(drill_size_mm=[.2,.2]))
case('changed NC net','physical_pad_net_contract',lambda d:pad(d,'U3','9').update(net='CHG_N'))
case('changed physical footprint','unchanged_component_metadata',lambda d:fp(d,'Q4').update(footprint='Package_TO_SOT_SMD:SOT-23'))
case('incorrect BOM flag','unchanged_component_metadata',lambda d:fp(d,'TP1').update(excluded_from_bom=False))
case('crystal island moved','clock_island_transform_changed',lambda d:fp(d,'Y1').update(position=[100,100]))
results=[]
for label,expected,change in cases:
 data=copy.deepcopy(original);change(data)
 try:out=m.analyze(data,args)
 except (KeyError,StopIteration,ValueError) as e:
  # A missing dependency must be reported as a rejection, not a pass. Only
  # the deliberately removed diode test can omit a reference used later.
  if label!='missing Schottky':raise
  results.append({'case':label,'rejected':True,'reason':type(e).__name__});continue
 kinds={x['kind'] for x in out['issues']}
 assert expected in kinds,(label,expected,kinds)
 results.append({'case':label,'rejected':True,'expected_issue':expected})
report={'status':'PASS','tests':len(results),'snapshot_sha256':m.digest(HERE/'candidate_native_geometry.json'),'validator_sha256':m.digest(HERE/'check_integrated_candidate.py'),'tests_sha256':m.digest(__file__),'cases':results}
(HERE/'checker_mutation_tests.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':'PASS','negative_mutations_rejected':len(results)}))
