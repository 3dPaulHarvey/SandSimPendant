"""Read-only routing-mask experiments to identify a power-distribution fence."""
from pathlib import Path
import argparse,json,tempfile,time
import pcbnew as p
from lcd_mate_route_geometry import LocalRouter
from review_simcircle_lcd_routing import private_load,copper_key

class View:
    def __init__(self,b,omit):self.b=b;self.omit=omit
    def GetTracks(self):return [t for t in self.b.GetTracks() if copper_key(t) not in self.omit]
    def __getattr__(self,k):return getattr(self.b,k)

class Probe(LocalRouter):
    def __init__(self,b,quiet,omit):super().__init__(b,quiet);self.omit=omit
    def mask(self,*args,**kw):
        original=self.b;self.b=View(original,self.omit)
        try:return super().mask(*args,**kw)
        finally:self.b=original
    def segment(self,*args,**kw):pass
    def via(self,*args,**kw):pass

a=argparse.ArgumentParser();a.add_argument('board',type=Path);a.add_argument('output',type=Path);args=a.parse_args()
with tempfile.TemporaryDirectory(prefix='mate_uart_probe_') as tmp:
    b=private_load(args.board,Path(tmp),'source');quiet=[]
    for z in b.Zones():
        if z.GetIsRuleArea() and z.IsOnLayer(p.F_Cu) and z.GetDoNotAllowTracks():
            bb=z.Outline().BBox();quiet.append({'absolute':True,'box':[p.ToMM(bb.GetX()),p.ToMM(bb.GetY()),p.ToMM(bb.GetRight()),p.ToMM(bb.GetBottom())]})
    groups={name:[] for name in ['none','all3V3','front3V3','rear3V3','upperrightF','upperrightB','leftrear','bottomF','allSYSRAW']}
    for t in b.GetTracks():
        net=t.GetNetname();key=copper_key(t)
        if net=='SYS_RAW':groups['allSYSRAW'].append(key)
        if net!='3V3':continue
        groups['all3V3'].append(key)
        if t.Type()==p.PCB_VIA_T:continue
        x,y=LocalRouter.xy(t.GetStart());u,v=LocalRouter.xy(t.GetEnd());mx,my=(x+u)/2,(y+v)/2
        front=t.GetLayer()==p.F_Cu
        groups['front3V3' if front else 'rear3V3'].append(key)
        if mx>=107 and my<=98:groups['upperrightF' if front else 'upperrightB'].append(key)
        if not front and 98<=mx<=100.3 and 93<=my<=101:groups['leftrear'].append(key)
        if front and my>=102.3:groups['bottomF'].append(key)
    results=[]
    for name,keys in groups.items():
        r=Probe(b,quiet,set(keys));t=time.monotonic()
        try:
            path=r.route('UART_RX',(108.95,99.05),(84,100.04),.15,start_layers=(0,1),end_layers=(0,1),allow_vias=True,max_nodes=1400000)
            result={'group':name,'routed':True,'nodes':len(path),'omitted':keys}
        except RuntimeError as e:result={'group':name,'routed':False,'error':str(e),'omitted':keys}
        result['seconds']=time.monotonic()-t;results.append(result);print(json.dumps({k:v for k,v in result.items() if k!='omitted'}),flush=True)
    args.output.write_text(json.dumps({'source':str(args.board),'results':results},indent=2)+'\n')
