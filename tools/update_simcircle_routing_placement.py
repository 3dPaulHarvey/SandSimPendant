"""Record actual routed-candidate placements and revised quiet-ground regions."""
from pathlib import Path
import argparse, copy, hashlib, json, tempfile
import pcbnew as p
from review_simcircle_lcd_routing import private_load, SOURCE, ROOT, xy

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--board',type=Path,required=True)
    arg.add_argument('--quiet',type=Path,required=True)
    arg.add_argument('--output',type=Path,required=True)
    a=arg.parse_args()
    spec=json.loads((ROOT/'tmp/simcircle_mating_board/placements.json').read_text())
    spec['status']='ROUTING CANDIDATE; physical display fit and hardware operation unverified'
    spec['candidate_sha256']=hashlib.sha256(a.board.read_bytes()).hexdigest()
    spec['native_candidate']=str(a.board.resolve())
    spec['quiet_reserves']=json.loads(a.quiet.read_text())
    spec.pop('groups',None)
    with tempfile.TemporaryDirectory(prefix='mate_route_placement_') as temp:
        board=private_load(a.board,Path(temp),'candidate')
        for f in board.GetFootprints():
            ref=f.GetReference()
            if ref not in spec['placements']:
                spec['placements'][ref]={'ref':ref}
            f.BuildCourtyardCaches()
            c=f.GetCourtyard(p.B_CrtYd if f.IsFlipped() else p.F_CrtYd)
            bb=c.BBox();low=xy(bb.GetOrigin());high=xy(bb.GetEnd())
            bounds=[low[0]-100,low[1]-100,high[0]-100,high[1]-100]
            dest=spec['placements'][ref]
            dest.update(origin=[v-100 for v in xy(f.GetPosition())],
                        angle=f.GetOrientationDegrees()%360,side='B' if f.IsFlipped() else 'F',
                        x=(bounds[0]+bounds[2])/2,y=(bounds[1]+bounds[3])/2,court=bounds)
            # Old approximate body/pad records should not masquerade as updated geometry.
            dest.pop('body',None);dest.pop('pads',None)
        spec['intentional_changes']['routing_placement_note']='Internal placements changed for shorter USB/charger/protection routing; fixed LCD, USB and remote-button interfaces preserved.'
        spec.pop('all_components_side',None)
        spec['component_sides']='Use each native placement side; front crossover passives are recorded explicitly.'
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(spec,indent=2)+'\n')
    print(a.output)

if __name__=='__main__': main()
