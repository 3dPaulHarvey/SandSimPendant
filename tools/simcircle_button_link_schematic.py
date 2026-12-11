"""Add only the declared game crossover resistors to the original schematic."""
from pathlib import Path
import math, re, uuid
import build_simcircle_rev_b_schematic as s
from simcircle_button_links import LINKS

BASE=Path(__file__).resolve().parents[1]/'hardware/pcb/simcircle_lcd_mate/simcircle_lcd_mate.kicad_sch'

def apply(text,records,reverse=False):
    if not records:return text
    byref={r['reference']:r for r in records};assert set(byref)==set(LINKS)
    source=BASE.read_text(encoding='utf-8');root=s.parse(source)
    root_id=s.child(root,'uuid')[1]
    symbols=s.children(root,'symbol');libraries=s.children(s.child(root,'lib_symbols'),'symbol')
    def instance(ref):
        return next(n for n in symbols if any(p[1:3]==['Reference',ref] for p in s.children(n,'property')))
    def library(instance):
        return next(n for n in libraries if n[1]==s.child(instance,'lib_id')[1])
    def terminal(instance,pin):
        at=s.child(instance,'at');assert float(at[3])==0
        item=next(q for unit in s.children(library(instance),'symbol') for q in s.children(unit,'pin') if s.child(q,'number')[1]==pin)
        pos=s.child(item,'at')
        return float(at[1])+float(pos[1]),float(at[2])-float(pos[2]),float(pos[3])
    def uid(key):return str(uuid.uuid5(uuid.UUID(root_id),'routed-button-link:'+key))
    replacements=[];blocks=[]
    resistor_lib=s.child(instance('R28'),'lib_id')[1]
    resistor_pins={s.child(q,'number')[1]:s.child(q,'at')[1:] for unit in s.children(library(instance('R28')),'symbol') for q in s.children(unit,'pin')}
    for ref,xy in [('R29',(668.02,452.12)),('R30',(739.14,452.12))]:
        record=byref[ref];spec=LINKS[ref];x,y=xy
        cx,cy,ca=terminal(instance(spec['connector']),'1')
        ex,ey=cx-5.08*math.cos(math.radians(ca)),cy+5.08*math.sin(math.radians(ca))
        choices=[]
        for match in re.finditer(r'\(global_label\s+"'+re.escape(spec['mcu_net'])+r'"\s',source):
            block=s.block_text(source,match.start());node=s.parse(block);at=s.child(node,'at')
            if math.dist((float(at[1]),float(at[2])),(ex,ey))<1e-5:choices.append(block)
        assert len(choices)==1,(ref,'Connector global label is not unique')
        old=choices[0];new=old.replace(s.q(spec['mcu_net']),s.q(spec['button_net']),1);replacements.append((old,new))
        symbol_id=record['schematic_path'].rsplit('/',1)[1]
        assert record['schematic_path']=='/'+root_id+'/'+symbol_id
        body=[f'(symbol (lib_id {s.q(resistor_lib)}) (at {s.num(x)} {s.num(y)} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {s.q(symbol_id)})',
            s.prop('Reference',ref,x+3.81,y-3.81,size=1.2),s.prop('Value','0',x+3.81,y-1.27,size=.95),
            s.prop('Footprint',record['footprint'],x,y,True),s.prop('Datasheet',record['datasheet'],x,y,True),
            s.prop('MPN',record['mpn'],x,y,True),s.prop('Block','INTERFACE',x,y,True)]
        body.extend(f'(pin {s.q(pin)} (uuid {s.q(uid(ref+":pin:"+pin))}))' for pin in resistor_pins)
        body.append(f'(instances (project "simcircle_lcd_mate" (path {s.q("/"+root_id)} (reference {s.q(ref)}) (unit 1)))))')
        blocks.append('\n'.join(body))
        for pin,coords in resistor_pins.items():
            px,py,angle=x+float(coords[0]),y-float(coords[1]),float(coords[2])
            ex,ey=px-5.08*math.cos(math.radians(angle)),py+5.08*math.sin(math.radians(angle));lx=ex-7.62
            for a,b,suffix in [((px,py),(ex,ey),'a'),((ex,ey),(lx,ey),'b')]:
                blocks.append(f'(wire (pts (xy {s.num(a[0])} {s.num(a[1])}) (xy {s.num(b[0])} {s.num(b[1])})) (stroke (width 0) (type default)) (uuid {s.q(uid(ref+pin+suffix))}))')
            blocks.append(f'(global_label {s.q(record["pins"][pin])} (shape input) (at {s.num(lx)} {s.num(ey)} 180) {s.effects(.95,"right")} (uuid {s.q(uid(ref+pin+"label"))}))')
    blocks.append(f'(text "R29/R30: fitted 0-ohm crossover links on LCD-facing side. Buttons remain remote at J6/J7." (at 656.59 403.86 0) {s.effects(.95,"left")} (uuid {s.q(uid("note"))}))')
    addition='\n'+'\n'.join(blocks)+'\n'
    if reverse:
        assert text.count(addition)==1;text=text.replace(addition,'',1)
    for before,after in replacements:
        a,b=(after,before) if reverse else (before,after)
        assert text.count(a)==1;text=text.replace(a,b,1)
    if not reverse:
        pos=text.rfind(')');text=text[:pos]+addition+text[pos:]
    return text
