"""Critical routing seed for the integrated Rev B prototype.

Creates the reviewed power paths, top-side clock/USB traces, GPIO lead exits
and short ground fanouts. The dedicated Freerouting workflow finishes ordinary
signals and fills the bottom plane. A seed is never a fabrication-ready board.
"""
import heapq,json,math,time
import numpy as np
import pcbnew as p

STEP=.05
NX,NY=1301,1001
LAYERS=(p.F_Cu,p.B_Cu)

def route_board(b,out,seed_only=True):
    if not seed_only:raise ValueError('Generate a routing seed, then use the dedicated routing workflow')
    def at(x,y):return p.VECTOR2I(p.FromMM(100+x),p.FromMM(100+y))
    def xy(v):return (round(p.ToMM(v.x)-100,6),round(p.ToMM(v.y)-100,6))
    pads=[];segments=[];vias=[];lookup={}
    netcodes={n.GetNetname():n for n in b.GetNetsByNetcode().values() if n.GetNetname()}
    for fp in b.GetFootprints():
        for pd in fp.Pads():
            if not any(pd.IsOnLayer(l) for l in LAYERS):continue
            x,y=xy(pd.GetPosition());ang=round(pd.GetOrientationDegrees())%180
            sx,sy=p.ToMM(pd.GetSizeX()),p.ToMM(pd.GetSizeY())
            if ang==90:sx,sy=sy,sx
            if pd.GetShape()==p.PAD_SHAPE_CUSTOM:
                bb=pd.GetBoundingBox();sx=p.ToMM(bb.GetWidth());sy=p.ToMM(bb.GetHeight())
                x,y=xy(bb.GetCenter())
            a=dict(ref=fp.GetReference(),pin=pd.GetNumber(),net=pd.GetNetname(),x=x,y=y,
                   point=xy(pd.GetPosition()),sx=sx,sy=sy,
                   layers=[i for i,l in enumerate(LAYERS) if pd.IsOnLayer(l)],
                   round=pd.GetShape()==p.PAD_SHAPE_CIRCLE,drill=p.ToMM(pd.GetDrillSize().x),pad=pd)
            pads.append(a);lookup.setdefault((a['ref'],a['pin']),[]).append(a)
    # Keep ground below the MCU body, oscillator, USB pair and IMU/regulator;
    # peripheral signal fanout may use bottom copper outside those regions.
    plane_only=[(28.5,25.5,35.5,32.5),(28.2,19.2,35.2,22.4),(29.6,22.4,31.2,25.5),
                (32.5,32.5,37.2,43.1),(13.9,22.9,18.1,27.1),(47.5,22.5,52.5,28)]
    keepouts=[(15.075,24.325,16.925,25.675)]

    def window(x0,y0,x1,y1):
        ix0=max(0,int(math.floor(x0/STEP)));iy0=max(0,int(math.floor(y0/STEP)))
        ix1=min(NX,int(math.ceil(x1/STEP))+1);iy1=min(NY,int(math.ceil(y1/STEP))+1)
        return ix0,iy0,ix1,iy1,np.arange(ix0,ix1,dtype=np.float32)[:,None]*STEP,np.arange(iy0,iy1,dtype=np.float32)[None,:]*STEP

    def mask_for(net,width,via=False):
        margin=width/2+.127+.018
        m=np.zeros((2,NX,NY),dtype=np.bool_)
        edge=int(math.ceil((.35+width/2+.02)/STEP))
        m[:,:edge,:]=True;m[:,-edge:,:]=True;m[:,:,:edge]=True;m[:,:,-edge:]=True
        if net!='GND':
            for x0,y0,x1,y1 in plane_only:
                i,j,k,l,xx,yy=window(x0,y0,x1,y1);m[1,i:k,j:l]=True
        for x0,y0,x1,y1 in keepouts:
            i,j,k,l,xx,yy=window(x0-width/2,y0-width/2,x1+width/2,y1+width/2)
            m[0,i:k,j:l]|=(xx>=x0-width/2)&(xx<=x1+width/2)&(yy>=y0-width/2)&(yy<=y1+width/2)
        for a in pads:
            if a['net']==net and not(via and a['drill']==0):continue
            # Vias must not land in component pads: only explicit thermal VIPPO
            # pads are in-pad. Signal/GND fanout vias stay outside their solder land.
            x,y,sx,sy=a['x'],a['y'],a['sx'],a['sy']
            gap=margin if a['net']!=net else width/2+.10
            i,j,k,l,xx,yy=window(x-sx/2-gap,y-sy/2-gap,x+sx/2+gap,y+sy/2+gap)
            if a['round']:
                ob=(xx-x)**2+(yy-y)**2<(sx/2+gap)**2
            else:
                dx=np.maximum(np.abs(xx-x)-sx/2,0);dy=np.maximum(np.abs(yy-y)-sy/2,0)
                ob=dx*dx+dy*dy<gap*gap
            for layer in a['layers']:m[layer,i:k,j:l]|=ob
        for n,layer,a,c,w in segments:
            if n==net:continue
            gap=w/2+margin
            i,j,k,l,xx,yy=window(min(a[0],c[0])-gap,min(a[1],c[1])-gap,max(a[0],c[0])+gap,max(a[1],c[1])+gap)
            dx,dy=c[0]-a[0],c[1]-a[1];den=dx*dx+dy*dy
            if not den:continue
            u=np.clip(((xx-a[0])*dx+(yy-a[1])*dy)/den,0,1)
            ob=(xx-a[0]-u*dx)**2+(yy-a[1]-u*dy)**2<gap*gap
            m[layer,i:k,j:l]|=ob
        for n,x,y,diameter in vias:
            # Even same-net holes need spacing; they may not overlap just
            # because the copper belongs to the same electrical connection.
            if n==net and not via:continue
            gap=diameter/2+margin;i,j,k,l,xx,yy=window(x-gap,y-gap,x+gap,y+gap)
            ob=(xx-x)**2+(yy-y)**2<gap*gap
            m[0,i:k,j:l]|=ob;m[1,i:k,j:l]|=ob
        return m

    def segment(net,layer,a,c,width):
        if math.dist(a,c)<.000001:return
        t=p.PCB_TRACK(b);t.SetStart(at(*a));t.SetEnd(at(*c));t.SetWidth(p.FromMM(width))
        t.SetLayer(LAYERS[layer]);t.SetNet(netcodes[net]);b.Add(t)
        segments.append((net,layer,a,c,width))

    def via(net,x,y,size=.6,drill=.3):
        key=(net,round(x,4),round(y,4),size)
        if any(v[:3]==key[:3] for v in vias):return
        v=p.PCB_VIA(b);v.SetPosition(at(x,y));v.SetWidth(p.FromMM(size));v.SetDrill(p.FromMM(drill))
        v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNet(netcodes[net]);b.Add(v)
        vias.append(key)

    def search(a,c,net,width,prefer=0,only_front=False):
        m=mask_for(net,width);vm=mask_for(net,.6,via=True);vm=vm[0]|vm[1]
        sx,sy=round(a['point'][0]/STEP),round(a['point'][1]/STEP)
        tx,ty=round(c['point'][0]/STEP),round(c['point'][1]/STEP)
        if all(m[l,sx,sy] for l in a['layers']) or all(m[l,tx,ty] for l in c['layers']):
            raise RuntimeError(f'Blocked terminal {net} {a.get("ref")}:{a.get("pin")} {a["point"]} -> {c.get("ref")}:{c.get("pin")} {c["point"]} width={width}')
        def heur(x,y):
            dx,dy=abs(tx-x),abs(ty-y);return max(dx,dy)+(math.sqrt(2)-1)*min(dx,dy)
        dist={};prev={};q=[]
        for layer in a['layers']:
            if only_front and layer:continue
            u=(layer,sx,sy)
            if m[u]:continue
            dist[u]=0;heapq.heappush(q,(heur(sx,sy),0,u))
        dirs=[(1,0,1),(-1,0,1),(0,1,1),(0,-1,1),(1,1,math.sqrt(2)),(-1,-1,math.sqrt(2)),(-1,1,math.sqrt(2)),(1,-1,math.sqrt(2))]
        end=None
        while q:
            _,cost,u=heapq.heappop(q)
            if cost>dist.get(u,float('inf'))+1e-8:continue
            layer,x,y=u
            if (x,y)==(tx,ty) and layer in c['layers']:end=u;break
            opts=[]
            for dx,dy,d in dirs:
                xx,yy=x+dx,y+dy
                if not(0<=xx<NX and 0<=yy<NY) or m[layer,xx,yy]:continue
                if dx and dy and (m[layer,x+dx,y] or m[layer,x,y+dy]):continue
                opts.append(((layer,xx,yy),d*(1 if layer==prefer else 1.08)))
            if not only_front and not vm[x,y]:opts.append(((1-layer,x,y),20))
            for v,extra in opts:
                nc=cost+extra
                if nc+1e-8<dist.get(v,float('inf')):
                    dist[v]=nc;prev[v]=u;heapq.heappush(q,(nc+heur(v[1],v[2]),nc,v))
        if end is None:raise RuntimeError(f'Route failed {net} {a.get("ref")}:{a.get("pin")} {a["point"]} -> {c.get("ref")}:{c.get("pin")} {c["point"]} width={width}; blocked starts={[bool(m[l,sx,sy]) for l in a["layers"]]}, goals={[bool(m[l,tx,ty]) for l in c["layers"]]} visited={len(dist)}')
        path=[end]
        while path[-1] in prev:path.append(prev[path[-1]])
        path.reverse()
        # Connect exact CAD terminal centers to the conservative routing grid.
        segment(net,path[0][0],a['point'],(path[0][1]*STEP,path[0][2]*STEP),width)
        start=path[0];last=start;direction=None
        for u in path[1:]:
            if u[0]!=last[0]:
                segment(net,last[0],(start[1]*STEP,start[2]*STEP),(last[1]*STEP,last[2]*STEP),width)
                via(net,last[1]*STEP,last[2]*STEP);start=u;last=u;direction=None;continue
            dd=(u[1]-last[1],u[2]-last[2])
            if direction is not None and direction!=dd:
                segment(net,last[0],(start[1]*STEP,start[2]*STEP),(last[1]*STEP,last[2]*STEP),width)
                start=last
            direction=dd;last=u
        segment(net,last[0],(start[1]*STEP,start[2]*STEP),(last[1]*STEP,last[2]*STEP),width)
        segment(net,last[0],(last[1]*STEP,last[2]*STEP),c['point'],width)
        return path

    def point(ref,pin):return lookup[(ref,str(pin))][0]['point']
    def path(net,coords,width):
        for a,c in zip(coords,coords[1:]):segment(net,0,a,c,width)
    # One short bottom VBUS bridge underneath the ESD body provides its rail
    # clamp reference without signal vias. The surrounding bottom copper stays
    # GND; only this explicit 1.3 mm bridge is excepted from the routing guard.
    via('GND',35.6,38.6,.45,.2);path('GND',[point('U5',2),(35.6,38.6)],.18)
    via('VBUS',35.6,37.8,.45,.2);via('VBUS',36.9,37.8,.45,.2)
    path('VBUS',[point('U5',5),(35.6,37.8)],.20)
    segment('VBUS',1,(35.6,37.8),(36.9,37.8),.20)
    lookup[('U5','5')][0]['point']=(36.9,37.8)
    # Fine-pitch BOOT escape must be reserved before the EN/decoupling tracks.
    path('BOOT',[point('U1',5),(27.5,28.0)],.15);via('BOOT',27.5,28.0,.45,.2)
    lookup[('U1','5')][0]['point']=(27.5,28.0)
    lookup[('U1','5')][0]['layers']=[0,1]
    path('EN',[point('U1',4),(28.1,27.6),(27.75,27.25),(27.75,27.2)],.15);via('EN',27.75,27.2,.45,.2)
    lookup[('U1','4')][0]['point']=(27.75,27.2)
    lookup[('U1','4')][0]['layers']=[0,1]
    # Parallel lead exits preserve each neighboring pin's routing corridor.
    gpio_pins=[6,7,8,10,11,12,13,14,15,16,17,18,19,21,49,50,51,52]
    for pin in gpio_pins:
        a=lookup[('U1',str(pin))][0];q=a['point']
        target=(27.9,q[1]) if pin<=14 else ((q[0],33.1) if pin<=21 else (q[0],24.9))
        path(a['net'],[q,target],.15);a['point']=target
    # High fault-current return path stays on top copper. Do not replace these
    # paths with the signal router's narrow tracks or a single ground via.
    path('FET_MID',[point('Q4',5),(57.3575,34.1),(63.3,34.1),(63.3,36.8),point('Q5',5)],1.0)
    path('CELL_N',[point('J1',2),(58,31.14),(56.44,32.7),(55.8,32.7),(55.8,36.47),point('Q4',2)],.8)
    for ref,n in [('Q4','CELL_N'),('Q5','SENSE_IN')]:
        path(n,[point(ref,1),point(ref,2)],.6)
        path(n,[point(ref,2),point(ref,3)],.25)
    path('SENSE_IN',[point('Q5',2),(59.4,36.47),(59.4,42.655),point('R25',1)],.8)
    path('SENSE_MID',[point('R25',2),point('R26',1)],1.2)
    path('GND',[point('R26',2),(42.8,43.8)],1.2)
    path('GND',[(42.8,42.6),(42.8,45.0)],1.0)
    for y in [42.6,43.4,44.2,45.0]:via('GND',42.8,y)
    # Battery-positive trunk runs around the board's right/top perimeter on
    # bottom copper, with a wide local charger capacitor connection on top.
    via('BAT_POS',45.3,10.35)
    bat_path=[point('J1',1),(63.3,28.6),(63.3,6),(45.3,6),(45.3,10.35)]
    for a,c in zip(bat_path,bat_path[1:]):segment('BAT_POS',1,a,c,.8)
    path('BAT_POS',[(45.3,10.35),point('C17',1),(48.4,10.0)],.8)
    for pin in [2,3]:
        q=point('U3',pin);path('BAT_POS',[(48.4,10.0),(48.4,q[1]),q],.30)
    for pin in [10,11]:
        q=point('U3',pin);path('SYS_RAW',[q,(52.7,q[1]),(52.7,10.0)],.30)
    path('SYS_RAW',[(52.7,10.0),(53.0,10.0),(53.0,15.1),(49.55,15.1),point('C18',1)],.8)
    path('VBUS',[point('U3',13),(51.25,7.8)],.30)
    path('VBUS',[(51.25,7.8),(53.975,7.8),point('C16',1),(55.5,8.225)],.5)
    via('VBUS',55.5,8.225)
    # Two short and wide switching-node loops; stay on the component side.
    for n,idx,dest,x in [('SW_L1',[8,9],2,52.7),('SW_L2',[6,7],1,47.3)]:
        pp=[point('U4',i) for i in idx];cy=sum(v[1] for v in pp)/2
        port=(x,cy)
        for q in pp:segment(n,0,q,(x,q[1]),.30);segment(n,0,(x,q[1]),port,.30)
        target=point('L1',dest)
        bend=(x,target[1]-abs(x-target[0]))
        segment(n,0,port,bend,.8);segment(n,0,bend,target,.8)

    # Converter input/output pin fanouts are made before its control wiring so
    # VINA cannot surround the VIN terminals and force a long current loop.
    for pin in [10,11]:
        q=point('U4',pin);path('SYS_SW',[q,(52.1,q[1]),(52.1,25.25)],.30)
    path('SYS_SW',[(52.1,25.25),(54.1,25.25),point('C20',1),point('C21',1)],.8)
    for pin in [3,4,5]:
        q=point('U4',pin);path('3V3',[q,(47.9,q[1]),(47.9,25)],.30)
    path('3V3',[(47.9,25),(47.7,24.8),point('C22',1),point('C23',1),point('C24',1)],.8)

    # SMD ground lands need a short top connection to a plane via. Ground
    # electrodes with thermal PTHs already reach the plane and are skipped.
    gnd=[a for a in pads if a['net']=='GND' and a['pin'] and a['layers']==[0]]
    ground_th=[a for a in pads if a['net']=='GND' and (1 in a['layers'])]
    ground_th += [dict(point=(x,y),layers=[0,1],ref='GND-via',pin='') for n,x,y,size in vias if n=='GND']
    connected_positions=set()
    for a in gnd:
        if a['point'] in connected_positions:continue
        connected_positions.add(a['point'])
        b.BuildConnectivity()
        if any(v.GetClass()=='PCB_VIA' or (v.GetClass()=='PAD' and v.IsOnLayer(p.B_Cu))
               for v in b.GetConnectivity().GetConnectedItems(a['pad'])):continue
        if any(math.dist(a['point'],c['point'])<.05 for c in ground_th):continue
        # Connect to an existing nearby thermal via before adding another.
        near=sorted(ground_th,key=lambda c:math.dist(a['point'],c['point']))
        target=near[0] if near and math.dist(a['point'],near[0]['point'])<1.2 else None
        if target:
            try:search(a,target,'GND',.18,only_front=True);continue
            except RuntimeError:pass
        vm=mask_for('GND',.6,via=True);blocked=vm[0]|vm[1]
        candidates=[]
        ax,ay=a['point']
        radius=round(2/STEP)
        for dx in range(-radius,radius+1):
            for dy in range(-radius,radius+1):
                if not(dx or dy):continue
                x,y=round(ax/STEP)+dx,round(ay/STEP)+dy
                if not(0<x<NX and 0<y<NY) or blocked[x,y]:continue
                candidates.append((dx*dx+dy*dy,x,y))
        success=False
        for _,ix,iy in sorted(candidates)[:30]:
            t=dict(point=(ix*STEP,iy*STEP),layers=[0],ref='GND-via',pin='')
            try:
                search(a,t,'GND',.18,only_front=True);via('GND',*t['point']);ground_th.append(t);success=True;break
            except RuntimeError:pass
        if not success:raise RuntimeError(f'Ground escape failed {a["ref"]}.{a["pin"]}')

    order=['XTAL_P','XTAL_LOAD','XTAL_N','USB_DM_MCU','USB_DP_MCU','USB_DM','USB_DP',
           'VINA','VDD_SPI','RF_3V3']
    for n in order:
        unique={a['point']:a for a in pads if a['net']==n}
        pp=list(unique.values());connected=[pp.pop(0)]
        width=.15
        while pp:
            b.BuildConnectivity()
            linked={xy(v.GetPosition()) for a in connected for v in b.GetConnectivity().GetConnectedItems(a['pad']) if v.GetClass()=='PAD'}
            for a in pp[:]:
                if xy(a['pad'].GetPosition()) in linked:connected.append(a);pp.remove(a)
            if not pp:break
            choices=sorted(((math.dist(a['point'],c['point']),a,c) for a in connected for c in pp),key=lambda z:z[0])
            failed=[]
            for _,a,c in choices:
                try:
                    search(a,c,n,width,only_front=n.startswith('XTAL') or n.startswith('USB_D'))
                    connected.append(c);pp.remove(c);break
                except RuntimeError as ex:
                    failed.append(str(ex));print(str(ex),flush=True)
            else:raise RuntimeError('\n'.join(failed[:3]))
        print('Routed '+n,flush=True)
        p.SaveBoard(str(out/'routing_work.kicad_pcb'),b)
        if n=='RF_3V3':
            (out/'routing_seed_summary.json').write_text(json.dumps({'status':'CRITICAL ROUTING SEED; SIGNAL ROUTING INCOMPLETE',
                'segments':len(segments),'vias':len(vias),'bottom_signal_keepouts_mm':plane_only,
                'explicit_bottom_exception':{'net':'VBUS','start_mm':[35.6,37.8],'end_mm':[36.9,37.8],'width_mm':.20}},indent=2)+'\n')
            return
