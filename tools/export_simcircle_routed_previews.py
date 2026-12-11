"""Export source-bound schematic and copper views from the staged native project."""
from pathlib import Path
import argparse,hashlib,json,math,shutil,subprocess,tempfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch,Circle
from audit_simcircle_lcd_copper import shape,copper_shape
from shapely.geometry.polygon import orient
import pymupdf

NAME='simcircle_lcd_mate'
CLI=Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def patch(ax,g,color,alpha=1):
    if g.is_empty:return
    if g.geom_type!='Polygon':
        for item in getattr(g,'geoms',[]):patch(ax,item,color,alpha)
        return
    g=orient(g,sign=1.0);vertices=[];codes=[]
    for ring in [g.exterior,*g.interiors]:
        points=list(ring.coords);vertices.extend(points)
        codes.extend([MPath.MOVETO]+[MPath.LINETO]*(len(points)-2)+[MPath.CLOSEPOLY])
    ax.add_patch(PathPatch(MPath(vertices,codes),facecolor=color,edgecolor='none',alpha=alpha))

def edge_points(edge):
    kind,start,end=edge[:3]
    if kind==0:return np.array([start,end])
    assert kind==2,'Unsupported board outline primitive'
    a,b,c=np.array([start,edge[4],end],float)
    center=np.linalg.solve(2*np.array([b-a,c-a]),np.array([b@b-a@a,c@c-a@a]))
    angles=[math.atan2(*(p-center)[::-1]) for p in [a,b,c]]
    delta=(angles[2]-angles[0])%(2*math.pi)
    if (angles[1]-angles[0])%(2*math.pi)>delta:delta-=2*math.pi
    ts=np.linspace(angles[0],angles[0]+delta,200);r=np.linalg.norm(a-center)
    return center+r*np.stack([np.cos(ts),np.sin(ts)],axis=1)

def main(project,geometry):
    project=project.resolve();out=project/'preview';out.mkdir(exist_ok=True)
    board=project/(NAME+'.kicad_pcb');sch=project/(NAME+'.kicad_sch')
    protected={str(p):sha(p) for p in [board,sch,project/(NAME+'.kicad_pro')]}
    data=json.loads(geometry.read_text())
    geometry_manifest=None
    if 'source_board' in data:
        assert data['source_board']['sha256']==sha(board),'Geometry does not describe the staged board'
    else:
        geometry_manifest=geometry.parent/'layout_review_manifest.json'
        binding=json.loads(geometry_manifest.read_text())
        assert binding['board_sha256']==sha(board) and binding['files_sha256'][geometry.name]==sha(geometry),'Independent geometry binding does not match the staged board'
    with tempfile.TemporaryDirectory(prefix='simcircle_schematic_view_') as temp:
        temp=Path(temp)
        for name in [NAME+'.kicad_sch',NAME+'.kicad_pro','SimCircleRevB.kicad_sym','sym-lib-table']:
            shutil.copy2(project/name,temp/name)
        target=project/'schematic_preview';target.mkdir(exist_ok=True)
        subprocess.run([str(CLI),'sch','export','svg','--output',str(target),str(temp/sch.name)],check=True)
    svg=target/(NAME+'.svg');assert svg.exists()
    with pymupdf.open(svg) as document:
        page=document[0];scale=4000/page.rect.width
        page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False).save(target/(NAME+'.png'))
    fig,axes=plt.subplots(1,2,figsize=(13,8.8),facecolor='#f5f7fa')
    for ax,layer,color,label in zip(axes,['F.Cu','B.Cu'],['#b33b4a','#286fa8'],['LCD-facing copper','Rear copper (viewed through board)']):
        ax.set_facecolor('#ffffff')
        for z in data['zones']:
            if z['layer']==layer:patch(ax,shape(z['polygons']),color,.17)
        for t in data['tracks']:
            if t['kind']=='via' or t['layer']==layer:patch(ax,copper_shape(t),color)
        for part in data['parts']:
            for pad in part['pads']:
                patch(ax,shape(pad['copper'].get(layer,[])),color)
            if part['side']==layer and (part['ref'].startswith(('U','J','Q')) or part['ref'] in ['R3','R4','R16','R17','R29','R30']):
                ax.text(*part['position'],part['ref'],fontsize=5.5,color='#111111',ha='center',va='center',bbox={'facecolor':'white','alpha':.75,'edgecolor':'none','pad':.2})
        for t in data['tracks']:
            if t['kind']=='via':ax.add_patch(Circle(t['position'],t['drill']/2,facecolor='white',edgecolor='none'))
        for part in data['parts']:
            for pad in part['pads']:
                if max(pad['drill'])==0:continue
                hole=pad.get('hole_capsule')
                if hole:patch(ax,copper_shape({'kind':'track',**hole}),'white')
                else:
                    assert pad['drill'][0]==pad['drill'][1],'Native slot capsule is missing'
                    ax.add_patch(Circle(pad['position'],pad['drill'][0]/2,facecolor='white',edgecolor='none'))
        for edge in data['edges']:
            points=edge_points(edge);ax.plot(points[:,0],points[:,1],color='#1d2a35',lw=.8)
        ax.set_xlim(79,121);ax.set_ylim(129,78.5);ax.set_aspect('equal');ax.axis('off');ax.set_title(label,fontsize=14,pad=14)
    fig.suptitle('SimCircle — actual two-layer copper routing',fontsize=20,y=.98)
    fig.text(.5,.045,'Both panels use the LCD front-view coordinates. Pale areas are filled copper; holes are white.\nNative geometric view, not a fabrication film. Physical and electrical prototype tests remain.',ha='center',fontsize=10,color='#465563')
    fig.subplots_adjust(top=.9,bottom=.09,wspace=.06)
    fig.savefig(out/'copper_routing.png',dpi=220,facecolor=fig.get_facecolor());plt.close(fig)
    assert all(sha(p)==h for p,h in protected.items()),'Preview export changed native sources'
    report={'source_sha256':protected,'geometry_sha256':sha(geometry),'source_project_unchanged':True,
            'files':{str(p.relative_to(project)):sha(p) for p in [svg,target/(NAME+'.png'),out/'copper_routing.png']}}
    if geometry_manifest:report['geometry_binding_manifest_sha256']=sha(geometry_manifest)
    (out/'engineering_preview_manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(out),'schematic':str(svg)}))

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--project',type=Path,required=True);a.add_argument('--geometry',type=Path,required=True)
    args=a.parse_args();main(args.project,args.geometry)
