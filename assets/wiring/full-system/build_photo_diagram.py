"""Photo-based physical GPIO guide, with the full latch drawing as PDF page 2.

The original photographs are embedded unchanged. SVG image transforms and a
clipped rear inset provide layout only; pad coordinates come from the photos.
Run build_diagram.py first to refresh the companion circuit drawing.
"""
from pathlib import Path
import base64
from io import BytesIO
import json
import xml.etree.ElementTree as ET

import pymupdf
from PIL import Image
from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from svglib.fonts import register_font_family
from svglib.svglib import svg2rlg

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
W, H = 2520, 1782
NS = 'http://www.w3.org/2000/svg'
XLINK = 'http://www.w3.org/1999/xlink'
ET.register_namespace('', NS)
ET.register_namespace('xlink', XLINK)
svg = ET.Element(f'{{{NS}}}svg', width=str(W), height=str(H), viewBox=f'0 0 {W} {H}')
ET.SubElement(svg, f'{{{NS}}}title').text = 'SimCircle - ESP32-S3 physical GPIO wiring'
ET.SubElement(svg, f'{{{NS}}}desc').text = (
    'Front photo with USB at top. Each colored line ends on the actual header '
    'hole. Rear inset shows B+ and B- pads on the same board. All electrical '
    'connections follow FINAL_WIRING.md; full latch circuit is PDF page 2.')

C = dict(ink='#213E43', muted='#607477', border='#D4DEDC', paper='#FCFCF9',
         signal='#137B80', imu='#2D7394', button='#7859A2', hold='#A57918',
         sense='#B56B38', regulated='#7956A3', switched='#BD572B', ground='#607176')

def el(tag, parent=None, **attrs):
    return ET.SubElement(parent if parent is not None else svg, f'{{{NS}}}{tag}',
                         {k.replace('_', '-'): str(v) for k, v in attrs.items()})

def text(x, y, value, size=36, color=None, anchor='start'):
    n = el('text', x=x, y=y, fill=color or C['ink'], font_family='Segoe UI',
           font_size=size, font_weight='bold', text_anchor=anchor)
    n.text = value

def rect(x, y, w, h, fill='white', stroke=None, rx=10):
    return el('rect', x=x, y=y, width=w, height=h, rx=rx, fill=fill,
              stroke=stroke or C['border'], stroke_width=2)

def line(points, color, width=5, **attrs):
    return el('polyline', points=' '.join(f'{x},{y}' for x, y in points),
              fill='none', stroke=color, stroke_width=width,
              stroke_linejoin='round', stroke_linecap='round', **attrs)

def dot(x, y, color, r=6):
    el('circle', cx=x, cy=y, r=r, fill=color)

def landing(x, y, color):
    el('circle', cx=x, cy=y, r=14, fill='none', stroke='white', stroke_width=8)
    el('circle', cx=x, cy=y, r=14, fill='none', stroke=color, stroke_width=5)
    dot(x, y, color, 5)

def photo(path, x, y, width, height, parent=None, **attrs):
    mime, data = 'image/jpeg', path.read_bytes()
    if path.suffix == '.webp':
        # Lossless format conversion only: svglib does not accept WebP URIs.
        # Keep the original dimensions, pixels and alpha channel unchanged.
        buffer = BytesIO()
        with Image.open(path) as source:
            source.save(buffer, format='PNG')
        mime, data = 'image/png', buffer.getvalue()
    n = el('image', parent=parent, x=x, y=y, width=width, height=height, **attrs)
    n.set(f'{{{XLINK}}}href', f'data:{mime};base64,'+base64.b64encode(data).decode())
    return n

rect(0, 0, W, H, C['paper'], C['paper'], 0)
text(80, 76, 'SIMCIRCLE', 34, C['signal'])
text(77, 169, 'GPIO wiring', 82)
text(2440, 102, 'ESP32-S3 SUPER MINI', 42, anchor='end')
text(2440, 155, 'FRONT VIEW', 32, C['signal'], 'end')
text(1360, 263, 'USB AT TOP', 32, anchor='middle')

# Place the untouched 960 px photograph with a 90-degree clockwise-axis
# coordinate transform: (u, v) -> (713 + 1.35*v, 1436 - 1.35*u).
# This is -90 degrees in SVG screen coordinates, so USB is at the top.
photo(ROOT/'reference'/'esp32s3-front.webp', 0, 0, 960, 960,
      transform='matrix(0 -1.35 1.35 0 713 1436)')

# Original image pixel centers. GPIO numbers follow the printed silkscreen,
# checked against the Nologo pinout, not the chip's default SPI/I2C functions.
raw_pads = {
    'TX': (746, 291), 'RX': (678, 292), 'GPIO1': (610, 292),
    'GPIO2': (541, 293), 'GPIO3': (473, 294), 'GPIO4': (405, 295),
    'GPIO5': (337, 295), 'GPIO6': (268, 296), 'GPIO7': (200, 297),
    '5V': (750, 676), 'GND': (681, 676), '3V3': (612, 676),
    'GPIO13': (544, 677), 'GPIO12': (475, 677), 'GPIO11': (407, 677),
    'GPIO10': (338, 677), 'GPIO9': (269, 677), 'GPIO8': (200, 677),
}
pad_xy = {pin: (713+1.35*y, 1436-1.35*x) for pin, (x, y) in raw_pads.items()}

routes = []

def connect(pin, destination, terminal, net, side, color_key):
    x, y = pad_xy[pin]
    color = C[color_key]
    if side == 'left':
        rect(80, y-37, 535, 74, stroke=color)
        text(108, y+13, destination, 36)
        line([(615, y), (x, y)], color, data_net=net)
        dot(615, y, color)
        text(1010, y-20, pin, 34, color, 'end')
        endpoint = (615, y)
    else:
        rect(1920, y-37, 520, 74, stroke=color)
        text(1948, y+13, destination, 36)
        line([(x, y), (1920, y)], color, data_net=net)
        dot(1920, y, color)
        text(1720, y-20, pin, 34, color)
        endpoint = (1920, y)
    landing(x, y, color)
    routes.append(dict(pin=pin, terminal=terminal, net=net, side=side,
                       source_pixel=raw_pads[pin], picture_point=(x, y),
                       destination_point=endpoint, destination=destination))

connect('GPIO1', 'LCD  CS', 'LCD.CS', 'LCD_CS', 'left', 'signal')
connect('GPIO2', 'LCD  DC', 'LCD.DC', 'LCD_DC', 'left', 'signal')
connect('GPIO4', 'LCD  RST', 'LCD.RST', 'LCD_RST', 'left', 'signal')
connect('GPIO5', 'Q3  COLLECTOR', 'Q3.C', 'SENSE', 'left', 'sense')
connect('GPIO6', 'R2  4.7k', 'R2.2', 'HOLD', 'left', 'hold')
connect('GPIO7', 'LCD  SCL / SCK', 'LCD.SCL', 'LCD_SCK', 'left', 'signal')
connect('GND', 'COMMON GND', 'GND', 'GND', 'right', 'ground')
connect('3V3', 'R5  22k', 'R5.1', '3V3', 'right', 'regulated')
connect('GPIO13', 'GY-521  SCL', 'IMU.SCL', 'IMU_SCL', 'right', 'imu')
connect('GPIO12', 'GY-521  SDA', 'IMU.SDA', 'IMU_SDA', 'right', 'imu')
connect('GPIO11', 'S3  RANDOMIZE', 'S3.1', 'GAME2', 'right', 'button')
connect('GPIO10', 'S2  PRIMARY', 'S2.1', 'GAME1', 'right', 'button')
connect('GPIO9', 'LCD  SDA / MOSI', 'LCD.SDA', 'LCD_MOSI', 'right', 'signal')

text(80, 416, 'LCD = GC9A01', 34, C['signal'])
text(80, 461, 'GPIO labels match the board.', 30)
text(1920, 1192, 'Button other legs to GND.', 30)
text(80, 1260, 'Unmarked pins: unused.', 30, C['muted'])
text(2440, 1260, 'Full latch circuit: page 2', 30, C['muted'], 'end')
line([(80, 1300), (2440, 1300)], C['border'], 2)

# Rear battery-pad close-up from the untouched Nologo photograph. Crop is a
# vector clip, preserving the actual pad shapes and the B+ / B- silkscreen.
text(80, 1380, 'REAR POWER PADS', 36)
text(1230, 1360, 'SAME BOARD / REAR', 28, anchor='middle')
crop_x, crop_y, crop_w, crop_h, scale = 240, 550, 200, 220, 1.2
px, py = 1110, 1390
defs = el('defs')
clip = el('clipPath', parent=defs, id='rear-crop', clipPathUnits='userSpaceOnUse')
el('rect', parent=clip, x=px, y=py, width=crop_w*scale, height=crop_h*scale)
g = el('g', clip_path='url(#rear-crop)')
photo(ROOT/'reference'/'esp32s3-front-back.jpg', px-crop_x*scale,
      py-crop_y*scale, 1260*scale, 1260*scale, parent=g)
plus = (px+(319-crop_x)*scale, py+(684-crop_y)*scale)
minus = (px+(367-crop_x)*scale, py+(633-crop_y)*scale)
rect(80, 1485, 460, 90, stroke=C['switched'])
text(110, 1542, 'Q1 DRAIN', 40)
line([(540, 1530), (1000, 1530), (1000, plus[1]), plus], C['switched'])
dot(540, 1530, C['switched'])
text(1070, plus[1]-24, 'B+', 36, C['switched'], 'end')
landing(*plus, C['switched'])
rect(610, 1630, 440, 76, stroke=C['switched'])
text(640, 1679, 'LCD + IMU VCC', 36)
line([(830, 1530), (830, 1630)], C['switched'])
dot(830, 1530, C['switched'])
line([minus, (1450, minus[1]), (1450, 1530), (1700, 1530)], C['ground'])
landing(*minus, C['ground'])
text(1400, minus[1]-24, 'B-', 36, C['ground'])
rect(1700, 1485, 740, 90, stroke=C['ground'])
text(1730, 1542, 'COMMON GND', 40)
dot(1700, 1530, C['ground'])
text(1700, 1670, 'All GND connections join.', 32)
text(80, 1750, 'Reference photos: match your board labels.', 28, C['muted'])
text(2440, 1750, 'Photos: ESP32 Bit Pirate / Nologo', 28, C['muted'], 'end')

# Confirm each photo wire has the same net as the authoritative full diagram.
accepted = json.loads((ROOT/'connections.json').read_text(encoding='utf-8'))
for route in routes:
    pin = 'ESP.'+route['pin']
    assert accepted['ports'][pin]['net'] == route['net'], pin
    if route['terminal'] != 'GND':
        assert accepted['ports'][route['terminal']]['net'] == route['net'], route
assert len(routes) == 13
assert set(route['pin'] for route in routes) == {
    'GPIO1', 'GPIO2', 'GPIO4', 'GPIO5', 'GPIO6', 'GPIO7', 'GPIO9',
    'GPIO10', 'GPIO11', 'GPIO12', 'GPIO13', '3V3', 'GND'}
(ROOT/'photo-connections.json').write_text(json.dumps(dict(
    orientation='Front, USB at top', photo='reference/esp32s3-front.webp',
    routes=routes, rear_pads={
        'B+': dict(source_pixel=(319, 684), picture_point=plus, net='BAT_SW'),
        'B-': dict(source_pixel=(367, 633), picture_point=minus, net='GND')},
    source='FINAL_WIRING.md'), indent=2)+'\n', encoding='utf-8')

svg_path = ROOT/'simcircle-photo-wiring.svg'
ET.ElementTree(svg).write(svg_path, encoding='utf-8', xml_declaration=True)
font_dir = Path('C:/Windows/Fonts')
register_font_family('Segoe UI', str(font_dir/'segoeui.ttf'), bold=str(font_dir/'segoeuib.ttf'))
drawing = svg2rlg(str(svg_path))
pdf_path = REPO/'output'/'pdf'/'simcircle-photo-wiring.pdf'
pw, ph = landscape(A3)
c = canvas.Canvas(str(pdf_path), pagesize=(pw, ph))
c.setTitle('SimCircle - physical GPIO wiring and full circuit')
c.setAuthor('SimCircle project')
c.scale(pw/drawing.width, ph/drawing.height)

class AlphaPDFRenderer(renderPDF._PDFRenderer):
    """Keep the board photo's alpha instead of flattening it to black."""
    def drawImage(self, image):
        self._canvas.drawImage(ImageReader(image.path), image.x, image.y,
                               image.width, image.height, mask='auto')

AlphaPDFRenderer().draw(renderPDF.renderScaledDrawing(drawing), c, 0, 0)
c.showPage()
c.save()
with pymupdf.open(str(pdf_path)) as doc:
    with pymupdf.open(str(REPO/'output'/'pdf'/'simcircle-complete-wiring.pdf')) as detail:
        doc.insert_pdf(detail)
    temp = pdf_path.with_suffix('.tmp.pdf')
    doc.save(str(temp))
temp.replace(pdf_path)
with pymupdf.open(str(pdf_path)) as doc:
    assert len(doc) == 2
    doc[0].get_pixmap(matrix=pymupdf.Matrix(W/pw, W/pw), alpha=False).save(
        str(ROOT/'simcircle-photo-wiring.png'))
    assert len(doc[0].get_image_info()) == 2, 'Both reference photos must be embedded'
    assert 'GPIO13' in doc[0].get_text()
print('Created physical pin guide: 13 front connections + B+/B- rear pads.')
print('PDF: photo wiring page + complete circuit page.')
print(pdf_path)
