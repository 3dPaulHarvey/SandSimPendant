"""Carve only documented USB entry/ESD crossings out of front routing guards.

Independent copper audit still checks the original reserves against the exact
crossing envelopes, rather than trusting these larger router-clearance windows.
"""
from pathlib import Path
import argparse, json


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--quiet',type=Path,required=True)
    arg.add_argument('--logic-audit',type=Path,required=True)
    arg.add_argument('--output',type=Path,required=True)
    a=arg.parse_args()
    quiet=json.loads(a.quiet.read_text())
    raw=json.loads(a.logic_audit.read_text())['front_exceptions']
    exceptions=[{'net':e['net'],'reason':e['kind'],'bounds_absolute_mm':e['region_mm']} for e in raw]
    windows=[[v-100+(-.20 if i<2 else .20) for i,v in enumerate(e['bounds_absolute_mm'])] for e in exceptions]
    guards=[]
    for region in quiet:
        x0,y0,x1,y1=region['box']
        relevant=[q for q in windows if q[0]<x1 and q[2]>x0 and q[1]<y1 and q[3]>y0]
        if not relevant:
            guards.append(region);continue
        xs=sorted(set([x0,x1]+[max(x0,min(x1,q[i])) for q in relevant for i in [0,2]]))
        ys=sorted(set([y0,y1]+[max(y0,min(y1,q[i])) for q in relevant for i in [1,3]]))
        count=0
        for xa,xb in zip(xs,xs[1:]):
            for ya,yb in zip(ys,ys[1:]):
                cx,cy=(xa+xb)/2,(ya+yb)/2
                if any(q[0]<=cx<=q[2] and q[1]<=cy<=q[3] for q in relevant):continue
                count+=1
                guards.append({**region,'name':region['name']+' / guard '+str(count),'box':[xa,ya,xb,yb]})
    a.output.mkdir(parents=True,exist_ok=True)
    for name,data in [('quiet_original.json',quiet),('quiet_router.json',guards),('usb_exceptions.json',exceptions)]:
        (a.output/name).write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps({'guards':len(guards),'original_regions':len(quiet),'documented_exceptions':len(exceptions)}))


if __name__=='__main__':main()
