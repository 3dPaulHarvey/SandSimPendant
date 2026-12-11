"""Render current routed LCD-mate geometry using isolated native KiCad projects."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse, hashlib, importlib.util, json
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
NAME='simcircle_lcd_mate'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def compose(out,design):
    fontdir=Path('C:/Windows/Fonts')
    font=lambda n,bold=False:ImageFont.truetype(str(fontdir/('segoeuib.ttf' if bold else 'segoeui.ttf')),n)
    im=Image.new('RGB',(2400,1730),'#f3f6f6');d=ImageDraw.Draw(im)
    d.text((65,35),'SimCircle / routed LCD sandwich',fill='#183936',font=font(57,True))
    front=len(design.get('front_fitted_references',[]));smt=sum(p['assembly_kind']=='SMT component' for p in design['parts'])
    d.text((70,115),f'37 x 45.5 mm motherboard | 2 copper layers | {smt-front} rear SMT + {front} front SMT',fill='#476663',font=font(31))
    d.rounded_rectangle((1810,47,2330,105),12,fill='#ffedbf')
    d.text((1840,55),'ROUTED PROTOTYPE',fill='#775313',font=font(30,True))
    panels=[('front',60,190,'LCD-FACING SIDE','Small passives, ground copper and through-hole solder tails'),
            ('rear',1230,190,'REAR COMPONENT SIDE','Actual routed PCB; rear view mirrors left and right'),
            ('stack',60,880,'ASSEMBLED STACK / CONCEPT','Measured LCD body; inferred header and provisional 2.5 mm gap'),
            ('stack_side',1230,880,'SANDWICH SIDE VIEW','Battery, enclosure and mounting hardware are not included')]
    for name,x,y,title,caption in panels:
        d.rounded_rectangle((x,y,x+1110,y+660),22,fill='white')
        d.text((x+30,y+20),title,fill='#224b45',font=font(27,True))
        raw=Image.open(out/(name+'.png')).convert('RGBA');box=raw.getchannel('A').getbbox();assert box
        raw=raw.crop(box);raw.thumbnail((1040,515),Image.Resampling.LANCZOS)
        im.paste(raw,(x+555-raw.width//2,y+330-raw.height//2),raw)
        d.text((x+25,y+610),caption,fill='#516862',font=font(23))
    d.text((70,1580),'USB exits at 12 o\'clock. Three remote-button wire pairs remain at the lower left in the LCD front view.',fill='#23473e',font=font(29,True))
    d.text((70,1633),'Native KiCad geometry. Display colors, pins and some package bodies are illustrative. Physical and electrical tests remain.',fill='#536b65',font=font(26))
    im.save(out/'sample_board.png')


def main(project,out,compose_only=False):
    project=project.resolve();out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    protected={p:digest(p) for p in [project/(NAME+'.kicad_pcb'),project/(NAME+'.kicad_pro')]}
    spec=importlib.util.spec_from_file_location('lcd_native_renderer',ROOT/'tools/render_simcircle_lcd_mate.py')
    renderer=importlib.util.module_from_spec(spec);spec.loader.exec_module(renderer)
    if not compose_only:
        jobs=[('front','top',None,False),('rear','bottom',None,False),('stack','top','330,0,25',True),('stack_side','right',None,True)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks=[pool.submit(renderer.render_one,project,out,*job) for job in jobs]
            for task in tasks:print('Rendered '+task.result(),flush=True)
    compose(out,json.loads((project/'design.json').read_text()))
    assert all(digest(path)==value for path,value in protected.items()),'Render mutated source project'
    (out/'render_manifest.json').write_text(json.dumps({'status':'ROUTED PROTOTYPE',
        'source_board_sha256':protected[project/(NAME+'.kicad_pcb')],'source_project_unchanged':True,
        'LCD_gap_mm':2.5,'LCD_header':'Illustrative 0.64 mm square pins; 2.54 mm pitch; absolute mating geometry unverified',
        'images':{p.name:digest(p) for p in out.glob('*.png')}},indent=2)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--project',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True);ap.add_argument('--compose-only',action='store_true')
    a=ap.parse_args();main(a.project,a.output,a.compose_only)
