"""Conservative two-layer local routing helper for the measured LCD PCB.

Geometry screening supplements, and never replaces, native KiCad DRC.
Coordinates are absolute KiCad millimetres. No source board is loaded here.
"""
import heapq, math
import numpy as np
import pcbnew as p


class LocalRouter:
    def __init__(self, board, quiet=(), step=.05):
        self.b = board
        self.step = step
        self.origin = (80., 80.)
        self.nx, self.ny = int(40/step)+1, int(48/step)+1
        self.layers = (p.F_Cu, p.B_Cu)
        self.quiet = quiet

    @staticmethod
    def xy(v):
        return (p.ToMM(v.x), p.ToMM(v.y))

    @staticmethod
    def point(v):
        return p.VECTOR2I(p.FromMM(v[0]), p.FromMM(v[1]))

    def pad(self, ref, pin):
        f = next(f for f in self.b.GetFootprints() if f.GetReference() == ref)
        return next(q for q in f.Pads() if q.GetNumber() == str(pin))

    def segment(self, net, a, z, width, layer=p.B_Cu, lock=True):
        if math.dist(a, z) < 1e-6:
            return
        t = p.PCB_TRACK(self.b)
        t.SetStart(self.point(a)); t.SetEnd(self.point(z)); t.SetLayer(layer)
        t.SetWidth(p.FromMM(width)); t.SetNet(self.b.FindNet(net)); t.SetLocked(lock)
        self.b.Add(t)
        return t

    def path(self, net, points, width, layer=p.B_Cu, lock=True):
        for a, z in zip(points, points[1:]):
            self.segment(net, a, z, width, layer, lock)

    def via(self, net, pos, diameter=.45, drill=.2, lock=True):
        for t in self.b.GetTracks():
            if t.Type() == p.PCB_VIA_T and t.GetNetname() == net and math.dist(self.xy(t.GetPosition()), pos) < 1e-6:
                return t
        v = p.PCB_VIA(self.b); v.SetPosition(self.point(pos))
        v.SetWidth(p.FromMM(diameter)); v.SetDrill(p.FromMM(drill))
        v.SetViaType(p.VIATYPE_THROUGH); v.SetLayerPair(p.F_Cu, p.B_Cu)
        v.SetNet(self.b.FindNet(net)); v.SetLocked(lock); self.b.Add(v)
        return v

    def window(self, x0, y0, x1, y1):
        ox, oy = self.origin; s = self.step
        i = max(0, int(math.floor((x0-ox)/s)))
        j = max(0, int(math.floor((y0-oy)/s)))
        k = min(self.nx, int(math.ceil((x1-ox)/s))+1)
        l = min(self.ny, int(math.ceil((y1-oy)/s))+1)
        return i, j, k, l, ox+np.arange(i,k,dtype=np.float32)[:,None]*s, oy+np.arange(j,l,dtype=np.float32)[None,:]*s

    def mask(self, net, width, via=False):
        ox, oy = self.origin
        xx = ox+np.arange(self.nx,dtype=np.float32)[:,None]*self.step
        yy = oy+np.arange(self.ny,dtype=np.float32)[None,:]*self.step
        margin = .127 + .018 + width/2
        edge = .35 + .025 + width/2
        circle = (xx-100)**2+(yy-100)**2 < (18.5-edge)**2
        neck = (np.abs(xx-100)<11.5-edge) & (yy>=100) & (yy<127-edge)
        m = np.repeat((~(circle|neck))[None,:,:],2,axis=0)
        if net != 'GND':
            for area in self.quiet:
                box = area['box'] if isinstance(area,dict) else area
                # Reserve metadata is relative to circle centre, unless marked absolute.
                absolute = isinstance(area,dict) and area.get('absolute',False)
                x0,y0,x1,y1 = box if absolute else [v+100 for v in box]
                i,j,k,l,x,y = self.window(x0-width/2,y0-width/2,x1+width/2,y1+width/2)
                m[0,i:k,j:l] = True
                if via:
                    m[1,i:k,j:l] = True
        for f in self.b.GetFootprints():
            for q in f.Pads():
                same = q.GetNetname() == net
                npth = q.GetAttribute() == p.PAD_ATTRIB_NPTH
                if same and not via and not npth:
                    continue
                x,y = self.xy(q.GetPosition())
                sx,sy = self.xy(q.GetSize())
                angle = round(q.GetOrientationDegrees())%180
                if angle == 90: sx,sy = sy,sx
                if q.GetShape() == p.PAD_SHAPE_CUSTOM:
                    bb=q.GetBoundingBox(); x,y=self.xy(bb.GetCenter())
                    sx,sy=p.ToMM(bb.GetWidth()),p.ToMM(bb.GetHeight())
                gap = width/2+.10 if same else margin
                i,j,k,l,rx,ry = self.window(x-sx/2-gap,y-sy/2-gap,x+sx/2+gap,y+sy/2+gap)
                if q.GetShape() == p.PAD_SHAPE_CIRCLE:
                    block=(rx-x)**2+(ry-y)**2 < (sx/2+gap)**2
                else:
                    dx=np.maximum(np.abs(rx-x)-sx/2,0)
                    dy=np.maximum(np.abs(ry-y)-sy/2,0)
                    block=dx*dx+dy*dy < gap*gap
                for layer in range(2):
                    if q.IsOnLayer(self.layers[layer]) or npth:
                        m[layer,i:k,j:l] |= block
        for t in self.b.GetTracks():
            isvia=t.Type()==p.PCB_VIA_T
            if t.GetNetname()==net and not (via and isvia):
                continue
            if isvia:
                x,y=self.xy(t.GetPosition()); gap=p.ToMM(t.GetWidth(p.F_Cu))/2+margin
                i,j,k,l,rx,ry=self.window(x-gap,y-gap,x+gap,y+gap)
                block=(rx-x)**2+(ry-y)**2 < gap*gap
                m[:,i:k,j:l] |= block
            else:
                a,z=self.xy(t.GetStart()),self.xy(t.GetEnd()); gap=p.ToMM(t.GetWidth())/2+margin
                i,j,k,l,rx,ry=self.window(min(a[0],z[0])-gap,min(a[1],z[1])-gap,max(a[0],z[0])+gap,max(a[1],z[1])+gap)
                dx,dy=z[0]-a[0],z[1]-a[1]; den=dx*dx+dy*dy
                if not den: continue
                u=np.clip(((rx-a[0])*dx+(ry-a[1])*dy)/den,0,1)
                block=(rx-a[0]-u*dx)**2+(ry-a[1]-u*dy)**2 < gap*gap
                m[self.layers.index(t.GetLayer()),i:k,j:l] |= block
        return m

    def route(self, net, start, end, width=.15, start_layers=(1,), end_layers=(1,),
              allow_vias=False, prefer=1, max_nodes=500000, via_diameter=.45, via_drill=.2):
        """Route a single connection. Layer indices: 0=front, 1=rear."""
        s=self.step; ox,oy=self.origin
        sx,sy=round((start[0]-ox)/s),round((start[1]-oy)/s)
        tx,ty=round((end[0]-ox)/s),round((end[1]-oy)/s)
        m=self.mask(net,width)
        vm=self.mask(net,via_diameter,True).any(axis=0) if allow_vias else None
        existing_vias={}
        if allow_vias:
            # An existing same-net via is a legal layer transition, not an
            # obstacle requiring a second adjacent via. Preserve its exact
            # centre even when the search grid rounds that centre.
            for item in self.b.GetTracks():
                if item.Type()!=p.PCB_VIA_T or item.GetNetname()!=net:continue
                pt=self.xy(item.GetPosition());ix=round((pt[0]-ox)/s);iy=round((pt[1]-oy)/s)
                if 0<=ix<self.nx and 0<=iy<self.ny and not m[:,ix,iy].any():
                    existing_vias[(ix,iy)]=pt;vm[ix,iy]=False
        def heuristic(x,y):
            dx,dy=abs(tx-x),abs(ty-y)
            return max(dx,dy)+(.41421356237)*min(dx,dy)
        best={}; previous={}; heap=[]
        for layer in start_layers:
            node=(layer,sx,sy)
            if not m[node]:
                best[node]=0.; heapq.heappush(heap,(heuristic(sx,sy),0.,node))
        if not heap or all(m[layer,tx,ty] for layer in end_layers):
            raise RuntimeError(f'Blocked terminal {net}: {start} -> {end}, width={width}')
        dirs=[(1,0,1),(-1,0,1),(0,1,1),(0,-1,1),(1,1,2**.5),(-1,1,2**.5),(1,-1,2**.5),(-1,-1,2**.5)]
        goal=None
        while heap:
            _,cost,node=heapq.heappop(heap)
            if cost>best[node]+1e-9: continue
            layer,x,y=node
            if (x,y)==(tx,ty) and layer in end_layers:
                goal=node; break
            if len(best)>max_nodes:
                raise RuntimeError(f'Local route node budget exceeded for {net}')
            choices=[]
            for dx,dy,distance in dirs:
                nx,ny=x+dx,y+dy
                if not (0<=nx<self.nx and 0<=ny<self.ny) or m[layer,nx,ny]: continue
                if dx and dy and (m[layer,x+dx,y] or m[layer,x,y+dy]): continue
                choices.append(((layer,nx,ny),distance*(1 if layer==prefer else 1.1)))
            if allow_vias and not vm[x,y]: choices.append(((1-layer,x,y),30))
            for other,extra in choices:
                new=cost+extra
                if new+1e-9<best.get(other,float('inf')):
                    best[other]=new; previous[other]=node
                    heapq.heappush(heap,(new+heuristic(other[1],other[2]),new,other))
        if goal is None: raise RuntimeError(f'No local path for {net}: {start} -> {end}')
        path=[goal]
        while path[-1] in previous: path.append(previous[path[-1]])
        path.reverse()
        def coord(node): return (ox+node[1]*s,oy+node[2]*s)
        anchor=last=path[0]; anchor_xy=start; direction=None
        for node in path[1:]:
            if node[0]!=last[0]:
                at=existing_vias.get((last[1],last[2]),coord(last))
                self.segment(net,anchor_xy,at,width,self.layers[last[0]])
                self.via(net,at,via_diameter,via_drill)
                anchor=last=node; anchor_xy=at; direction=None; continue
            delta=(node[1]-last[1],node[2]-last[2])
            if direction is not None and direction!=delta:
                self.segment(net,anchor_xy,coord(last),width,self.layers[last[0]])
                anchor=last;anchor_xy=coord(last)
            direction=delta; last=node
        self.segment(net,anchor_xy,end,width,self.layers[last[0]])
        return path
