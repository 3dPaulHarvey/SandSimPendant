"""Generate SimCircle SVG, PNG and vector A3 PDF from the accepted wiring.

Functional pin positions, not a physical header layout. Source: FINAL_WIRING.md.
Requires reportlab, svglib, pymupdf and Windows Segoe UI fonts.
"""
from collections import defaultdict
from pathlib import Path
import json
import xml.etree.ElementTree as ET
from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfgen import canvas
from svglib.fonts import register_font_family
from svglib.svglib import svg2rlg
import pymupdf

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
W, H = 2520, 1782
NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)
svg = ET.Element(f'{{{NS}}}svg', width=str(W), height=str(H), viewBox=f'0 0 {W} {H}')
ET.SubElement(svg, f'{{{NS}}}title').text = 'SimCircle - complete wiring'
ET.SubElement(svg, f'{{{NS}}}desc').text = (
    'Accepted Schottky circuit. LiPo, LP0701, two 2N2222s, five resistors, '
    'Schottky D1, ESP32-S3 Super Mini, GC9A01, GY-521 and three momentary switches. '
    'All GND symbols join. Follow GPIO labels, not drawn pin positions.')
C = dict(ink='#213E43', muted='#607477', border='#D4DEDC', paper='#FCFCF9',
         white='#FFFFFF', raw='#B94750', switched='#BD572B', regulated='#7956A3',
         gate='#A57918', signal='#137B80', ground='#607176')
COLORS = dict(BAT_RAW=C['raw'], BAT_SW=C['switched'], GATE=C['gate'],
              **{'3V3': C['regulated'], 'GND': C['ground']})
ports, wires, ground_points = {}, [], []

def el(tag, **attrs):
    return ET.SubElement(svg, f'{{{NS}}}{tag}',
                         {k.replace('_', '-'): str(v) for k, v in attrs.items()})

def text(x, y, value, size=32, color=None, weight='bold', anchor='start'):
    node = el('text', x=x, y=y, font_family='Segoe UI', font_size=size,
              fill=color or C['ink'], font_weight=weight, text_anchor=anchor)
    node.text = value
    return node

def rect(x, y, w, h, fill=None, stroke=None, rx=12, width=2):
    return el('rect', x=x, y=y, width=w, height=h, rx=rx,
              fill=fill or C['white'], stroke=stroke or C['border'], stroke_width=width)

def line(points, color=None, width=3.5, **attrs):
    return el('polyline', points=' '.join(f'{x},{y}' for x, y in points),
              fill='none', stroke=color or C['ink'], stroke_width=width,
              stroke_linecap='round', stroke_linejoin='round', **attrs)

def dot(x, y, color=None, r=5):
    return el('circle', cx=x, cy=y, r=r, fill=color or C['ink'])

def port(name, net, x, y):
    assert name not in ports, name
    ports[name] = dict(net=net, x=x, y=y)
    dot(x, y, COLORS.get(net, C['signal']), 4.5)

def wire(net, *points):
    wires.append(dict(net=net, points=points))
    line(points, COLORS.get(net, C['signal']), data_net=net)

def junction(net, x, y):
    dot(x, y, COLORS.get(net, C['signal']), 6)

def ground(x, y):
    ground_points.append((x, y))
    line([(x, y), (x, y+12)], C['ground'], 3)
    for offset, half in [(12, 17), (21, 11), (30, 4)]:
        line([(x-half, y+offset), (x+half, y+offset)], C['ground'], 3)

def resistor(ref, value, net1, net2, p1, p2, side=1):
    x1, y1 = p1
    x2, y2 = p2
    port(ref+'.1', net1, x1, y1)
    port(ref+'.2', net2, x2, y2)
    if y1 == y2:
        mid = (x1+x2)/2
        line([(x1, y1), (mid-39, y1)], COLORS.get(net1, C['signal']))
        rect(mid-39, y1-12, 78, 24, stroke=C['ink'], rx=1, width=2.5)
        line([(mid+39, y1), (x2, y2)], COLORS.get(net2, C['signal']))
        text(mid, y1-31, ref+'  '+value, 32, anchor='middle')
    else:
        mid = (y1+y2)/2
        line([(x1, y1), (x1, mid-34)], COLORS.get(net1, C['signal']))
        rect(x1-12, mid-34, 24, 68, stroke=C['ink'], rx=1, width=2.5)
        line([(x2, mid+34), (x2, y2)], COLORS.get(net2, C['signal']))
        tx, anchor = x1+side*28, 'start' if side > 0 else 'end'
        text(tx, mid-8, ref, 30, anchor=anchor)
        text(tx, mid+29, value, 32, anchor=anchor)

def switch(ref, label, net, x, top, bottom, labelx=None):
    port(ref+'.1', net, x, top)
    port(ref+'.2', 'GND', x, bottom)
    line([(x, bottom), (x+27, top+20)], width=3)
    for yy in [top, bottom]:
        el('circle', cx=x, cy=yy, r=5.5, fill=C['white'], stroke=C['ink'], stroke_width=2.5)
    text(labelx or x+44, top+12, ref, 28)
    text(labelx or x+44, top+52, label, 34)

def section(x, number, label, end):
    text(x, 294, label, 32)
    line([(x, 312), (end, 312)], C['border'], 1.5)

# Restrained palette and a single reading hierarchy.
rect(0, 0, W, H, C['paper'], C['paper'], 0, 0)
text(80, 76, 'SIMCIRCLE', 34, C['signal'])
text(77, 169, 'Wiring diagram', 82)
for x, color, label in [(84, C['raw'], 'BAT+'), (441, C['switched'], 'SWITCHED BAT+'),
                         (902, C['regulated'], '3V3'), (1220, C['gate'], 'GATE'),
                         (1712, C['signal'], 'SIGNAL'), (2090, C['ground'], 'GND')]:
    line([(x, 238), (x+37, 238)], color, 5)
    text(x+51, 248, label, 30)
section(80, '01', 'POWER + LATCH', 1110)
section(1270, '02', 'CONTROLLER', 1660)
section(1900, '03', 'LCD + IMU', 2440)

# Battery and Q1. Component boxes expose functional terminals explicitly.
rect(105, 426, 180, 145, '#FCF0EF', '#DAB9B9')
text(195, 474, '1S LiPo', 34, anchor='middle')
text(195, 531, '3.7 V', 32, anchor='middle')
port('BAT.+', 'BAT_RAW', 285, 490); port('BAT.-', 'GND', 195, 571)
text(299, 477, '+', 34, C['raw'])
wire('GND', (195, 571), (195, 601)); ground(195, 601)
rect(520, 426, 280, 126, stroke=C['ink'], width=2.5)
text(660, 470, 'Q1', 38, anchor='middle')
text(660, 516, 'LP0701N3-G', 32, anchor='middle')
port('Q1.S', 'BAT_RAW', 520, 490); port('Q1.D', 'BAT_SW', 800, 490); port('Q1.G', 'GATE', 640, 552)
text(505, 528, '1 S', 28, anchor='end')
text(817, 528, '3 D', 28)
text(660, 589, '2 G', 28)
wire('BAT_RAW', (285, 490), (520, 490))
resistor('R1', '1k', 'BAT_RAW', 'GATE', (390, 520), (390, 650), side=-1)
wire('BAT_RAW', (390, 490), (390, 520)); junction('BAT_RAW', 390, 490)
wire('GATE', (390, 650), (390, 680), (640, 680))
wire('GATE', (640, 552), (640, 930), (780, 930))
wire('GATE', (390, 680), (195, 680), (195, 735))
junction('GATE', 390, 680); junction('GATE', 640, 680)
text(420, 719, 'GATE', 32, C['gate'])
switch('S1', 'POWER', 'GATE', 195, 735, 813, 242)
wire('GND', (195, 813), (195, 849)); ground(195, 849)

# Supply route stays outside signal routes: no crossings or bridges.
wire('BAT_SW', (800, 490), (1090, 490), (1090, 354), (2450, 354), (2450, 982), (2390, 982))
wire('BAT_SW', (1455, 354), (1455, 426)); junction('BAT_SW', 1455, 354)
wire('BAT_SW', (2450, 470), (2390, 470)); junction('BAT_SW', 2450, 470)
text(1840, 397, 'SWITCHED BAT+', 34, C['switched'], anchor='middle')

# Q3 sensing: D1 band goes to gate; R5 starts at ESP 3V3.
rect(920, 770, 160, 130, stroke=C['ink'], width=2.5)
text(1000, 818, 'Q3', 38, anchor='middle')
text(1000, 864, '2N2222', 30, anchor='middle')
port('Q3.B', 'Q3_BASE', 920, 820); port('Q3.C', 'SENSE', 1000, 770); port('Q3.E', 'GND', 1000, 900)
text(904, 803, '2 B', 28, anchor='end')
text(1017, 754, '3 C', 28)
text(1017, 933, '1 E', 28)
wire('GND', (1000, 900), (1000, 943)); ground(1000, 943)
wire('SENSE', (1000, 770), (1000, 700), (1165, 700), (1165, 920), (1270, 920))
wire('3V3', (1270, 720), (1200, 720), (1200, 630), (850, 630), (850, 650))
resistor('R5', '22k', '3V3', 'Q3_BASE', (850, 650), (850, 790))
wire('Q3_BASE', (850, 790), (850, 820), (920, 820))
port('D1.K', 'GATE', 700, 820); port('D1.A', 'Q3_BASE', 830, 820)
wire('GATE', (640, 820), (700, 820)); junction('GATE', 640, 820)
line([(700, 820), (715, 820)], C['gate'])
rect(715, 804, 94, 32, '#F4DFB5', '#AE864A', 6, 2)
rect(728, 804, 10, 32, C['ink'], C['ink'], 0, 0)
line([(809, 820), (830, 820)], C['signal'])
wire('Q3_BASE', (830, 820), (850, 820)); junction('Q3_BASE', 850, 820)
text(760, 778, 'D1', 36, anchor='middle')
text(717, 869, 'K / BAND', 28, C['gate'], anchor='middle')
text(830, 869, 'A', 28, C['signal'], anchor='middle')

# Q2 holds gate down. R3 is a parallel base-to-ground pull-down.
resistor('R4', '470 ohm', 'GATE', 'Q2_COLLECTOR', (780, 930), (780, 1050))
rect(700, 1050, 160, 130, stroke=C['ink'], width=2.5)
text(780, 1098, 'Q2', 38, anchor='middle')
text(780, 1144, '2N2222', 30, anchor='middle')
port('Q2.C', 'Q2_COLLECTOR', 780, 1050); port('Q2.B', 'Q2_BASE', 860, 1120); port('Q2.E', 'GND', 780, 1180)
text(755, 1036, '3 C', 28, anchor='end')
text(879, 1103, '2 B', 28)
text(800, 1217, '1 E', 28)
wire('GND', (780, 1180), (780, 1254)); ground(780, 1254)
wire('Q2_BASE', (860, 1120), (1000, 1120))
resistor('R2', '4.7k', 'Q2_BASE', 'HOLD', (1000, 1120), (1140, 1120))
wire('HOLD', (1140, 1120), (1270, 1120))
wire('Q2_BASE', (960, 1120), (960, 1150)); junction('Q2_BASE', 960, 1120)
resistor('R3', '100k', 'Q2_BASE', 'GND', (960, 1150), (960, 1260))
wire('GND', (960, 1260), (960, 1280)); ground(960, 1280)
text(105, 1244, 'R1-R5: 1/8 W', 32)

# Controller with GPIOs grouped by function for direct signal runs.
rect(1270, 426, 390, 784, '#EAF1EE', '#8AA29C', 18, 2.5)
port('ESP.B+', 'BAT_SW', 1455, 426)
text(1455, 468, 'B+ (rear)', 30, C['switched'], anchor='middle')
text(1465, 527, 'ESP32-S3', 43, anchor='middle')
text(1465, 565, 'SUPER MINI', 28, anchor='middle')
for pin, net, y, label in [('B-', 'GND', 620, 'B- (rear)'), ('GND', 'GND', 660, 'GND'),
                          ('3V3', '3V3', 720, '3V3'), ('GPIO5', 'SENSE', 920, 'GPIO5'),
                          ('GPIO6', 'HOLD', 1120, 'GPIO6')]:
    port('ESP.'+pin, net, 1270, y)
    text(1290, y+9, label, 32, COLORS.get(net, C['signal']))
wire('GND', (1270, 620), (1240, 620), (1240, 682))
wire('GND', (1270, 660), (1240, 660)); junction('GND', 1240, 660); ground(1240, 682)
text(1290, 965, 'SENSE', 28)
text(1290, 1165, 'HOLD', 28)
lcdrows = [('GPIO1', 'LCD_CS', 590, 'CS'), ('GPIO2', 'LCD_DC', 640, 'DC'),
           ('GPIO4', 'LCD_RST', 690, 'RST'), ('GPIO9', 'LCD_MOSI', 740, 'SDA / MOSI'),
           ('GPIO7', 'LCD_SCK', 790, 'SCL / SCK')]
imurows = [('GPIO12', 'IMU_SDA', 1040, 'SDA'), ('GPIO13', 'IMU_SCL', 1090, 'SCL')]
for pin, net, y, label in lcdrows+imurows:
    port('ESP.'+pin, net, 1660, y)
    text(1640, y+9, pin, 32, C['signal'], anchor='end')
    wire(net, (1660, y), (1900, y))
text(1778, 560, 'SPI', 30, anchor='middle')
text(1778, 1008, 'I2C', 30, anchor='middle')

# Display, with the supply and return on the outside.
rect(1900, 426, 490, 450, stroke='#A4B8B1', width=2.5)
text(1930, 480, 'GC9A01', 44)
text(1930, 521, 'LCD', 30)
port('LCD.VCC', 'BAT_SW', 2390, 470)
text(2371, 480, 'VCC', 32, C['switched'], anchor='end')
for pin, net, y, label in lcdrows:
    port('LCD.'+label.split(' / ')[0], net, 1900, y)
    text(1920, y+9, label, 32)
el('circle', cx=2244, cy=665, r=108, fill='#213E43', stroke='#DDE7E1', stroke_width=8)
for dx, dy, r, color in [(-47, -34, 23, '#A5CEC3'), (16, -42, 31, '#E6B66C'),
                          (50, 15, 28, '#D57862'), (-16, 28, 35, '#6DAFA8'),
                          (-51, 56, 13, '#E7D9AA'), (26, 69, 12, '#C5D8AE')]:
    dot(2244+dx, 665+dy, color, r)
port('LCD.GND', 'GND', 2310, 876)
text(2310, 853, 'GND', 32, C['ground'], anchor='middle')
wire('GND', (2310, 876), (2310, 891)); ground(2310, 891)
text(1900, 922, 'SDA / SCL = SPI', 30)

# Motion sensor.
rect(1900, 946, 490, 240, stroke='#A4B8B1', width=2.5)
text(1930, 1002, 'GY-521', 44)
port('IMU.VCC', 'BAT_SW', 2390, 982)
text(2371, 992, 'VCC', 32, C['switched'], anchor='end')
for pin, net, y, label in imurows:
    port('IMU.'+label, net, 1900, y)
    text(1920, y+9, label, 32)
text(2150, 1055, 'IMU', 32)
text(1930, 1138, 'AD0 LOW', 28)
text(1930, 1174, 'INT / XDA / XCL unused', 28)
port('IMU.GND', 'GND', 2310, 1186)
text(2310, 1150, 'GND', 32, C['ground'], anchor='middle')
wire('GND', (2310, 1186), (2310, 1201)); ground(2310, 1201)

# Gameplay controls.
for ref, x, pin, net, label in [('S2', 1350, 'GPIO10', 'GAME1', 'PRIMARY'),
                                ('S3', 1605, 'GPIO11', 'GAME2', 'RANDOMIZE')]:
    port('ESP.'+pin, net, x, 1210)
    text(x, 1200, pin, 28, C['signal'], anchor='middle')
    wire(net, (x, 1210), (x, 1280))
    switch(ref, label, net, x, 1280, 1345)
    wire('GND', (x, 1345), (x, 1362)); ground(x, 1362)
text(1900, 1300, 'Buttons: momentary', 32)
text(1900, 1342, 'Normally open', 32)

# Concise reference strip.
line([(80, 1450), (2440, 1450)], C['border'], 2)
text(80, 1510, 'CONNECTIONS', 32, C['signal'])
text(80, 1570, 'All GND symbols connect.', 34)
text(80, 1620, 'Dots = joined wires.', 34)
text(80, 1690, 'Follow GPIO labels, not pin positions.', 30)
text(960, 1510, 'LEADS', 32, C['signal'])
text(960, 1570, 'Q1:  1 S / 2 G / 3 D', 34)
text(960, 1620, 'Q2 + Q3:  1 E / 2 B / 3 C', 34)
text(960, 1690, 'E-B-C: installed 2N2222 parts.', 30)
text(1740, 1510, 'D1 DIODE', 32, C['signal'])
text(1740, 1570, 'BAND TO GATE', 40, C['gate'])
text(1740, 1620, 'Schottky', 34)
text(1740, 1690, 'BAT85 unconfirmed.', 30)

# Checkable terminal manifest.
nets = defaultdict(list)
for name, info in ports.items():
    nets[info['net']].append(name)
assert len(nets) == 19, f'Expected 19 external nets, found {len(nets)}'
assert len(ports) == 55, f'Expected 55 terminal connections, found {len(ports)}'
ROOT.mkdir(parents=True, exist_ok=True)
svg_path = ROOT/'simcircle-complete-wiring.svg'
ET.ElementTree(svg).write(svg_path, encoding='utf-8', xml_declaration=True)
(ROOT/'connections.json').write_text(json.dumps(dict(
    source='FINAL_WIRING.md', nets=nets, ports=ports, wires=wires,
    ground_symbols=ground_points), indent=2)+'\n', encoding='utf-8')

# Embed the same TrueType face used in the editable SVG.
font_dir = Path('C:/Windows/Fonts')
register_font_family('Segoe UI', str(font_dir/'segoeui.ttf'),
                     bold=str(font_dir/'segoeuib.ttf'))
drawing = svg2rlg(str(svg_path))
pdf_dir = REPO/'output'/'pdf'
pdf_dir.mkdir(parents=True, exist_ok=True)
pdf_path = pdf_dir/'simcircle-complete-wiring.pdf'
pw, ph = landscape(A3)
c = canvas.Canvas(str(pdf_path), pagesize=(pw, ph))
c.setTitle('SimCircle - complete wiring')
c.setAuthor('SimCircle project')
c.scale(pw/drawing.width, ph/drawing.height)
renderPDF.draw(drawing, c, 0, 0)
c.showPage()
c.save()
with pymupdf.open(str(pdf_path)) as doc:
    assert len(doc) == 1
    page = doc[0]
    page.get_pixmap(matrix=pymupdf.Matrix(W/pw, W/pw), alpha=False).save(
        str(ROOT/'simcircle-complete-wiring.png'))
    content = page.get_text()
    for expected in ['LP0701N3-G', 'GPIO6', 'GPIO5', '4.7k', '22k', '100k',
                     '470 ohm', 'GY-521', 'GC9A01', 'BAND']:
        assert expected in content, f'PDF missing expected label {expected}'
print(f'Created SVG, PNG and one-page A3 PDF; {len(nets)} nets / {len(ports)} terminals.')
print(pdf_path)
