"""Screen the manufacturer's distinct 0.15 mm different-net SMD pad gap."""
from pathlib import Path
import json,hashlib,itertools,pcbnew as p
OUT=Path(__file__).resolve().parent;fn=OUT.parents[1]/'simcircle_jlc_rev1.kicad_pcb';b=p.LoadBoard(str(fn))
pads=[];findings=[]
for f in b.GetFootprints():
    for q in f.Pads():
        if q.GetAttribute()!=p.PAD_ATTRIB_SMD:continue
        for layer in (p.F_Cu,p.B_Cu):
            if q.IsOnLayer(layer):pads.append((q,layer,q.GetEffectiveShape(layer),f.GetReference()))
for a,z in itertools.combinations(pads,2):
    q,la,sa,ra=a;r,lb,sb,rb=z
    if la!=lb or (q.GetNetname() and q.GetNetname()==r.GetNetname()):continue
    if sa.Collide(sb,p.FromMM(.15)-1):
        lo=0;hi=p.FromMM(.15)
        for _ in range(24):
            mid=(lo+hi)//2
            if sa.Collide(sb,mid):hi=mid
            else:lo=mid+1
        findings.append({'a':ra+':'+q.GetNumber(),'a_net':q.GetNetname(),'b':rb+':'+r.GetNumber(),'b_net':r.GetNetname(),'gap_mm_approx':p.ToMM(hi)})
out={'board_sha256':hashlib.sha256(fn.read_bytes()).hexdigest(),'rule_mm':.15,'pad_count':len(pads),'findings':findings}
(OUT/'final_smd_pad_spacing_audit.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,indent=2))
