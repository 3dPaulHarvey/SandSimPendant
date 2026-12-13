from pathlib import Path
import argparse,json,hashlib,pcbnew
BOARDS=[]
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[4]
REV=OUT.parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--board',type=Path,default=OUT/'thermal_seed.kicad_pcb');ap.add_argument('--output',type=Path,default=OUT/'thermal_native_audit.json');args=ap.parse_args()
def vec(v):return [round(pcbnew.ToMM(v.x),7),round(pcbnew.ToMM(v.y),7)]
def pad(p,onboard=True):
    return {'number':p.GetNumber(),'xy':vec(p.GetPosition()),'local_xy':vec(p.GetFPRelativePosition()),
      'size':vec(p.GetSize()),'angle':p.GetOrientationDegrees(),'local_angle':p.GetFPRelativeOrientation().AsDegrees(),
      'layers':p.GetLayerSet().FmtBin(),'layer_names':[pcbnew.LayerName(x) for x in p.GetLayerSet().Seq()],
      'drill':vec(p.GetDrillSize()),'shape':p.GetShape(),'attr':p.GetAttribute(),'net':p.GetNetname(),
      'property':p.GetProperty(),
      'mask_expansion':pcbnew.ToMM(p.GetSolderMaskExpansion(pcbnew.B_Mask)) if onboard else None,'paste_margin':vec(p.GetSolderPasteMargin(pcbnew.B_Paste)) if onboard else None,
      'uuid':p.m_Uuid.AsString()}
def data(path):
    b=pcbnew.LoadBoard(str(path));BOARDS.append(b);result={}
    for f in b.GetFootprints():
      if f.GetReference() in ['U1','U3']:
        result[f.GetReference()]={'id':str(f.GetFPID().GetLibItemName()),'xy':vec(f.GetPosition()),
          'angle':f.GetOrientationDegrees(),'pads':[pad(p) for p in f.Pads()]}
    return result
current=data(args.board)
original=data(ROOT/'hardware/pcb/simcircle_lcd_mate_routed/simcircle_lcd_mate.kicad_pcb')
out={'board':str(args.board),'board_sha256':hashlib.sha256(args.board.read_bytes()).hexdigest(),'comparison_basis':'Perimeter local geometry and nets relative to original body; library transformed to final actual placement. Body translations are allowed.','current':current,'perimeter_differences':[],'library_differences':[]}
for ref in current:
    a={p['number']:p for p in original[ref]['pads'] if p['number'] and int(p['number'])< (57 if ref=='U1' else 17)}
    z={p['number']:p for p in current[ref]['pads'] if p['number'] and int(p['number'])< (57 if ref=='U1' else 17)}
    for n,p in a.items():
      for k in ['local_xy','size','local_angle','drill','shape','attr','net','layer_names']:
        if p[k]!=z[n][k]:out['perimeter_differences'].append([ref,n,k,p[k],z[n][k]])
    name=current[ref]['id']
    fp=pcbnew.FootprintLoad(str(REV/'power_library/SimCircle_JLC.pretty'),name)
    lib_board=pcbnew.BOARD();BOARDS.append(lib_board);lib_board.Add(fp)
    # Recreate board transforms on an in-memory library copy only.
    fp.Flip(pcbnew.VECTOR2I(0,0),False)
    fp.SetOrientationDegrees(current[ref]['angle'])
    fp.SetPosition(pcbnew.VECTOR2I(*[pcbnew.FromMM(x) for x in current[ref]['xy']]))
    lp=[pad(p,False) for p in fp.Pads()]
    def key(p):return (p['number'],tuple(p['xy']),tuple(p['size']),p['angle'],tuple(p['drill']),p['shape'],p['attr'],p['property'],tuple(p['layer_names']))
    ak=sorted([key(p) for p in current[ref]['pads']]);bk=sorted([key(p) for p in lp])
    if ak!=bk:out['library_differences'].append({'ref':ref,'board_only':[x for x in ak if x not in bk],'library_only':[x for x in bk if x not in ak]})
args.output.write_text(json.dumps(out,indent=2))
print(json.dumps({k:out[k] for k in ['board_sha256','perimeter_differences','library_differences']},indent=2))
