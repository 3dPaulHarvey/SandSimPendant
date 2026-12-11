"""Exact breadboard artwork and machine-readable connection plan. No AI artwork."""
from pathlib import Path
from copy import deepcopy
import json
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PARTS = ROOT / 'parts'
PARTS.mkdir(exist_ok=True)
NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)

def el(parent, tag, **attrs):
    return ET.SubElement(parent, '{'+NS+'}'+tag,
                         {k.replace('_', '-'):str(v) for k,v in attrs.items()})

def text(parent, x, y, value, size=4, fill='#27334a', anchor='start', weight='normal'):
    node = el(parent, 'text', x=x, y=y, font_size=size, fill=fill,
              text_anchor=anchor, font_family='Arial, sans-serif', font_weight=weight)
    node.text = value
    return node

parts = []
wires = []
def add_part(id, kind, label, x, y, width, height, ports, buses=None, placements=None):
    part = dict(id=id, kind=kind, label=label, x=x, y=y, width=width, height=height,
                asset=f'parts/{id}.svg', ports=ports, buses=buses or [], placements=placements or {})
    parts.append(part)
    return part

def port(x, y, label=''):
    return dict(x=x, y=y, label=label)

# Horizontal half-size breadboard: same-number a..e and f..j strips are separate.
bb_ports = {}
rows = dict(a=54,b=63,c=72,d=81,e=90,f=117,g=126,h=135,i=144,j=153)
for letter, y in rows.items():
    for n in range(1,31): bb_ports[f'{letter}{n}'] = port(20+(n-1)*9,y)
for prefix,y in [('p',18),('gnd',27),('p2_',171),('gnd2_',180)]:
    for n in range(1,31): bb_ports[f'{prefix}{n}'] = port(20+(n-1)*9,y)
buses = [[f'{letter}{n}' for letter in 'abcde'] for n in range(1,31)]
buses += [[f'{letter}{n}' for letter in 'fghij'] for n in range(1,31)]
buses += [[f'{prefix}{n}' for n in range(1,31)] for prefix in ['p','gnd','p2_','gnd2_']]
add_part('BB1','breadboard','30-strip breadboard',25,130,300,195,bb_ports,buses)

add_part('BAT','battery','1S LiPo',25,65,55,32,
         {'PLUS':port(55,8,'+'),'MINUS':port(55,24,'-')})
add_part('S1','button','SPST momentary',98,66,52,44,
         {'A':port(10,44,'A'),'B':port(46,44,'B')})

for id,center,labels,holes,kind,label in [
    ('Q1',72,['S','G','D'],['b3','b4','b5'],'pmos','LP0701'),
    ('Q2',162,['E','B','C'],['b13','b14','b15'],'npn','2N2222'),
    ('Q3',252,['E','B','C'],['b23','b24','b25'],'npn','2N2222')]:
    add_part(id,kind,label,center-15,164,30,32,
             {name:port(6+i*9,29,f'{i+1} {name}') for i,name in enumerate(labels)},
             placements=dict(zip(labels,holes)))

def bbxy(name):
    p=bb_ports[name]
    return (25+p['x'],130+p['y'])

resistor_specs = [('R1','1 kΩ','d3','d8'),('R4','470 Ω','c8','c12'),
                  ('R2','4.7 kΩ','d14','d19'),('R3','100 kΩ','g14','g19'),
                  ('R5','22 kΩ','d24','d29')]
for id,value,h1,h2 in resistor_specs:
    x1,y1=bbxy(h1);x2,y2=bbxy(h2)
    add_part(id,'resistor',value,x1,y1-8,x2-x1,16,
             {'1':port(0,8),'2':port(x2-x1,8)},placements={'1':h1,'2':h2})

esp_ports = {}
for i,label in enumerate(['TX','RX','GPIO1','GPIO2','GPIO3','GPIO4','GPIO5','GPIO6','GPIO7']):
    esp_ports[label]=port(0,15+i*9,label)
for i,label in enumerate(['5V','GND','3V3','GPIO13','GPIO12','GPIO11','GPIO10','GPIO9','GPIO8']):
    esp_ports[label]=port(86,15+i*9,label)
esp_ports['BPLUS']=port(24,161,'B+ (rear)')
esp_ports['BMINUS']=port(62,161,'B- (rear)')
add_part('ESP','esp32','ESP32-S3 Super Mini',365,85,86,180,esp_ports,[['GND','BMINUS']])

def xy(ref):
    part=next(p for p in parts if p['id']==ref[0]); pt=part['ports'][ref[1]]
    return [part['x']+pt['x'],part['y']+pt['y']]

COLORS=dict(bat='#df4242',gnd='#30485f',gate='#e09a18',hold='#2380cb',sense='#9b4bd0',base='#187b70',switched='#d2565c')
def wire(id,src,dst,color,bends=()):
    wires.append(dict(id=id,**{'from':src,'to':dst},color=COLORS[color],
                      points=[xy(src),*map(list,bends),xy(dst)]))

wire('W01',['BAT','PLUS'],['BB1','p1'],'bat',[(85,73),(85,140),(45,140)])
wire('W02',['BAT','MINUS'],['BB1','gnd1'],'gnd',[(90,89),(90,154),(45,154)])
wire('W03',['BB1','p3'],['BB1','a3'],'bat',[(51,148),(51,184)])
wire('W04',['BB1','e8'],['BB1','e4'],'gate')
wire('W05',['BB1','e12'],['BB1','e15'],'gate',[(144,216),(171,216)])
wire('W06',['BB1','gnd13'],['BB1','a13'],'gnd',[(140,157),(140,184)])
wire('W07',['ESP','GPIO6'],['BB1','a19'],'hold',[(350,163),(350,126),(213,126),(213,184)])
wire('W08',['BB1','e14'],['BB1','f14'],'base')
wire('W09',['BB1','j19'],['BB1','gnd2_19'],'gnd',[(211,287),(211,306)])
wire('W10',['BB1','gnd23'],['BB1','a23'],'gnd',[(230,157),(230,184)])
wire('W11',['BB1','b8'],['BB1','e29'],'gate',[(115,193),(115,231),(297,231)])
wire('W12',['BB1','c25'],['ESP','GPIO5'],'sense',[(261,198),(276,198),(276,178),(344,178),(344,154)])
wire('W13',['S1','A'],['BB1','a8'],'gate',[(100,110),(100,180)])
wire('W14',['S1','B'],['BB1','gnd9'],'gnd',[(144,120),(122,120),(122,157)])
wire('W15',['BB1','gnd30'],['BB1','gnd2_30'],'gnd',[(322,157),(322,310)])
wire('W16',['BB1','c5'],['ESP','BPLUS'],'switched',[(81,198),(22,198),(22,336),(340,336),(340,246)])
wire('W17',['BB1','gnd2_29'],['ESP','BMINUS'],'gnd',[(490,310),(490,246)])

expected={
 'BAT_POS':[['BAT','PLUS'],['Q1','S'],['R1','1']],
 'BOARD_BPLUS':[['Q1','D'],['ESP','BPLUS']],
 'GATE':[['Q1','G'],['R1','2'],['R4','1'],['R5','2'],['S1','A']],
 'HOLD_COLLECTOR':[['Q2','C'],['R4','2']],
 'HOLD_BASE':[['Q2','B'],['R2','1'],['R3','1']],
 'HOLD_GPIO':[['ESP','GPIO6'],['R2','2']],
 'SENSE_BASE':[['Q3','B'],['R5','1']],
 'SENSE_GPIO':[['Q3','C'],['ESP','GPIO5']],
 'GND':[['BAT','MINUS'],['ESP','BMINUS'],['ESP','GND'],['Q2','E'],['Q3','E'],['R3','2'],['S1','B']]
}
plan=dict(canvas=dict(width=550,height=390),parts=parts,wires=wires,expected_nets=expected)
(ROOT/'layout.json').write_text(json.dumps(plan,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def svg(w,h):
    return ET.Element('{'+NS+'}svg',dict(width=f'{w/90}in',height=f'{h/90}in',viewBox=f'0 0 {w} {h}'))

bands={'R1':['#7b461e','#17202a','#17202a','#7b461e','#7b461e'],
       'R2':['#edc448','#8c4da8','#17202a','#7b461e','#7b461e'],
       'R3':['#7b461e','#17202a','#17202a','#ec8539','#7b461e'],
       'R4':['#edc448','#8c4da8','#17202a','#17202a','#7b461e'],
       'R5':['#ce4343','#ce4343','#17202a','#ce4343','#7b461e']}

for p in parts:
    root=svg(p['width'],p['height']);g=el(root,'g',id='breadboard')
    w,h=p['width'],p['height'];kind=p['kind']
    if kind=='breadboard':
        el(g,'rect',x=0,y=0,width=w,height=h,rx=4,fill='#e9e9e2',stroke='#bdc4c7',stroke_width=.7)
        el(g,'rect',x=9,y=43,width=282,height=117,rx=3,fill='#f8f8f3')
        el(g,'rect',x=9,y=96,width=282,height=15,rx=2,fill='#d7d9d5')
        # Highlight all five holes of gate node 8; they are one conductor.
        el(g,'rect',x=79,y=49,width=8,height=47,rx=3,fill='#ffe4ab')
        for y,color in [(12,COLORS['bat']),(33,COLORS['gnd']),(165,'#cdb9b9'),(186,COLORS['gnd'])]:
            el(g,'line',x1=11,y1=y,x2=290,y2=y,stroke=color,stroke_width=.6)
        for letter,y in rows.items():
            text(g,5,y+1.3,letter,3.5,anchor='middle');text(g,295,y+1.3,letter,3.5,anchor='middle')
        for n in range(1,31):
            text(g,20+(n-1)*9,45,str(n),3.3,anchor='middle')
            text(g,20+(n-1)*9,160,str(n),3.3,anchor='middle')
        for label,y in [('+',19),('-',28),('+',172),('-',181)]: text(g,5,y,label,5,anchor='middle',weight='bold')
    elif kind in ('pmos','npn'):
        for name,pt in p['ports'].items():
            el(g,'line',x1=pt['x'],y1=13,x2=pt['x'],y2=pt['y'],stroke='#9ca7b0',stroke_width=1.2)
        el(g,'path',d='M 0,14 L 0,6 Q 0,0 6,0 L 24,0 Q 30,0 30,6 L 30,14 Z',fill='#283140',stroke='#111827',stroke_width=.7)
        text(g,15,5.2,p['id'],4,'#ffffff','middle','bold')
        text(g,15,10.5,p['label'],3.5,'#ffffff','middle')
        for name,pt in p['ports'].items(): text(g,pt['x'],24,pt['label'],3.1,anchor='middle',weight='bold')
    elif kind=='resistor':
        el(g,'line',x1=0,y1=8,x2=w,y2=8,stroke='#8f9da6',stroke_width=1)
        left=w/2-10
        el(g,'rect',x=left,y=4.8,width=20,height=6.4,rx=2.5,fill='#e7d4ac',stroke='#9b8a69',stroke_width=.45)
        for x,color in zip([left+3,left+6,left+9,left+12,left+16],bands[p['id']]):
            el(g,'rect',x=x,y=5,width=1.2,height=6,fill=color)
        text(g,w/2,2.6,p['id']+'  '+p['label'],3.9,anchor='middle',weight='bold')
    elif kind=='battery':
        el(g,'rect',x=0,y=0,width=49,height=32,rx=2,fill='#ced5da',stroke='#80909b',stroke_width=.7)
        el(g,'rect',x=2,y=3,width=43,height=26,rx=1,fill='#eef1f3')
        text(g,24,13,'1S LiPo',5,anchor='middle',weight='bold')
        text(g,24,21,'3.7 V nominal',3.4,anchor='middle')
        for name,pt in p['ports'].items():
            el(g,'line',x1=49,y1=pt['y'],x2=55,y2=pt['y'],stroke=COLORS['bat'] if name=='PLUS' else COLORS['gnd'],stroke_width=1.5)
            text(g,46,pt['y']+1,pt['label'],4,anchor='middle',weight='bold')
    elif kind=='button':
        el(g,'rect',x=0,y=0,width=52,height=34,rx=4,fill='#c7ced4',stroke='#72808b',stroke_width=.7)
        el(g,'circle',cx=26,cy=17,r=11,fill='#303945',stroke='#111827',stroke_width=1)
        for pt in p['ports'].values(): el(g,'line',x1=pt['x'],y1=34,x2=pt['x'],y2=44,stroke='#89959e',stroke_width=1.2)
    elif kind=='esp32':
        el(g,'rect',x=0,y=3,width=86,height=99,rx=3,fill='#252e36',stroke='#111827',stroke_width=.8)
        el(g,'rect',x=28,y=0,width=30,height=21,rx=2,fill='#b7c0c8',stroke='#707e89',stroke_width=.8)
        text(g,43,13,'USB-C',4,anchor='middle',weight='bold')
        el(g,'rect',x=27,y=37,width=33,height=36,rx=1,fill='#444d58',stroke='#929ba6',stroke_width=.6)
        text(g,43,52,'ESP32',4,'#e2e8ee','middle','bold');text(g,43,59,'S3',4,'#e2e8ee','middle')
        text(g,43,93,'SUPER MINI',4,'#ffffff','middle','bold')
        for name,pt in p['ports'].items():
            if name.startswith('BPLUS') or name.startswith('BMINUS'): continue
            label=name.replace('GPIO','')
            active=name in ['GPIO5','GPIO6','GND']
            text(g,6 if pt['x']==0 else 80,pt['y']+1.3,label,3.8,
                 '#fff5a8' if active else '#c4d1db','start' if pt['x']==0 else 'end','bold' if active else 'normal')
        el(g,'rect',x=4,y=132,width=78,height=43,rx=3,fill='#eef1f3',stroke='#778997',stroke_width=.6)
        text(g,43,140,'REAR PADS — inset',4,anchor='middle',weight='bold')
        text(g,24,152,'B+',4.5,anchor='middle',weight='bold');text(g,62,152,'B−',4.5,anchor='middle',weight='bold')
        text(g,43,171,'B− shares GND',3.5,anchor='middle')
    for name,pt in p['ports'].items():
        fill='#d6a84b' if kind=='esp32' else '#c2c8ca'
        radius=1.4 if kind=='breadboard' else 1.6
        el(g,'circle',id='connector_'+name,cx=pt['x'],cy=pt['y'],r=radius,
           fill=fill,stroke='#7c8a93',stroke_width=.35)
        el(g,'circle',cx=pt['x'],cy=pt['y'],r=.65,fill='#46515b')
        el(g,'rect',id='terminal_'+name,x=pt['x']-.1,y=pt['y']-.1,width=.2,height=.2,fill='none')
    ET.ElementTree(root).write(ROOT/p['asset'],encoding='utf-8',xml_declaration=True)

root=svg(550,390)
root.set('width','2200');root.set('height','1560')
el(root,'rect',x=0,y=0,width=550,height=390,fill='#fbfcfe')
text(root,22,21,'ONE BUTTON · SOFT POWER LATCH',10,weight='bold')
text(root,22,32,'LP0701 + two 2N2222s · 1S LiPo · GPIO6 HOLD · GPIO5 SENSE',5.1)
text(root,22,42,'Full circuit reference — Q2 hold works; Q3 input fault is still under diagnosis.',4.2,'#6a5360')
for p in parts:
    group=el(root,'g',transform=f"translate({p['x']} {p['y']})")
    source=ET.parse(ROOT/p['asset']).getroot()
    for child in source: group.append(deepcopy(child))
for wire in wires:
    coords=' '.join(f'{x},{y}' for x,y in wire['points'])
    el(root,'polyline',points=coords,fill='none',stroke='#fbfcfe',stroke_width=3.2,stroke_linecap='round',stroke_linejoin='round')
    el(root,'polyline',points=coords,fill='none',stroke=wire['color'],stroke_width=1.65,stroke_linecap='round',stroke_linejoin='round')
    for x,y in [wire['points'][0],wire['points'][-1]]:
        el(root,'circle',cx=x,cy=y,r=1.65,fill=wire['color'],stroke='#ffffff',stroke_width=.45)

text(root,124,59,'S1 · ONE MOMENTARY BUTTON',4.6,anchor='middle',weight='bold')
text(root,365,69,'ESP32-S3 Super Mini',5.2,weight='bold')
text(root,365,77,'USB at top · match printed pin labels',3.8)
text(root,352,151,'GPIO5',4,COLORS['sense'],'end','bold')
text(root,352,171,'GPIO6',4,COLORS['hold'],'end','bold')
text(root,29,347,'Switched battery + goes to the rear B+ pad.',4.4,COLORS['switched'],weight='bold')
text(root,149,239,'CENTER GAP — upper/lower strips are separate',3.8,'#6b7783','middle')
text(root,420,283,'BREADBOARD CONNECTION RULE',4.6,anchor='middle',weight='bold')
text(root,420,292,'a–e share each numbered strip.',4,anchor='middle')
text(root,420,300,'f–j share a separate numbered strip.',4,anchor='middle')
text(root,420,316,'Only wire endpoints are connections.',4,anchor='middle')
text(root,420,324,'Crossing wires do not join.',4,anchor='middle')
text(root,22,363,'Q1 flat face: 1 S · 2 G · 3 D  |  Q2/Q3: your confirmed 1 E · 2 B · 3 C',4.6,weight='bold')
text(root,22,372,'All resistors 1/8 W. R5 reaches the gate/button node, not Q2 collector. No temporary test pull-up shown.',4.1)
text(root,22,381,'Rails are drawn continuous. Bridge any rail splits on your actual board. Place all transistor legs in different numbered strips.',4.1)
ET.ElementTree(root).write(ROOT/'latch-breadboard.svg',encoding='utf-8',xml_declaration=True)
print('Created layout.json, original SVG parts, and latch-breadboard.svg')
