"""Render the actual 36 mm placement PCB without opening the source project.

Requires KiCad 10 CLI and Pillow. Each native process gets its own project copy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

CLI = Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')
FONTS = Path('C:/Windows/Fonts')


def font(size, bold=False):
    return ImageFont.truetype(str(FONTS / ('segoeuib.ttf' if bold else 'segoeui.ttf')), size)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(project, output, compose_only=False, remote_buttons=False):
    project = project.resolve()
    boards = list(project.glob('*.kicad_pcb'))
    assert len(boards) == 1, 'Expected one PCB in the selected project'
    pcb = boards[0]
    pro = pcb.with_suffix('.kicad_pro')
    original = {p: sha(p) for p in [pcb, pro]}
    output.mkdir(parents=True, exist_ok=True)
    for side in ([] if compose_only else ['top', 'bottom']):
        with tempfile.TemporaryDirectory(prefix='simcircle_36mm_render_' + side + '_') as work:
            private = Path(work)
            for path in [pcb, pro]:
                shutil.copy2(path, private / path.name)
            shutil.copytree(project / '3d_models', private / '3d_models')
            subprocess.run([
                str(CLI), 'pcb', 'render', '--side', side, '--quality', 'high',
                '--width', '1600', '--height', '1600', '--background', 'transparent',
                '--zoom', '0.72' if remote_buttons else '0.86',
                '--output', str((output / (side + '.png')).resolve()),
                str(private / pcb.name),
            ], check=True)
        assert all(sha(p) == h for p, h in original.items()), 'Source project changed'

    canvas = Image.new('RGB', (2400, 1610), '#f3f5f5')
    d = ImageDraw.Draw(canvas)
    d.text((90, 55), 'SimCircle / 36 mm', font=font(64, True), fill='#132828')
    subtitle = '2 copper layers  |  Components on both faces'
    if remote_buttons:
        subtitle += '  |  USB overhang'
    d.text((94, 145), subtitle, font=font(35), fill='#426060')
    d.rounded_rectangle((1740, 66, 2310, 135), radius=15, fill='#fff0cc')
    d.text((1770, 77), 'PLACEMENT · UNROUTED', font=font(32, True), fill='#694600')
    for side, x, title in [('top', 75, 'TOP'), ('bottom', 1235, 'BOTTOM')]:
        d.rounded_rectangle((x, 245, x + 1090, 1410), radius=28, fill='white')
        d.text((x + 40, 275), title, font=font(34, True), fill='#204646')
        raw = Image.open(output / (side + '.png')).convert('RGBA')
        bbox = raw.getchannel('A').getbbox()
        assert bbox, side + ': empty native render'
        # Ray-tracer postprocessing can leave almost-transparent fringe pixels
        # at the canvas border. Check substantial visible alpha for clipping.
        visible = raw.getchannel('A').point(lambda a: 255 if a >= 32 else 0).getbbox()
        assert visible and visible[0] > 0 and visible[1] > 0 and visible[2] < raw.width and visible[3] < raw.height, side + ': visible native render may be clipped'
        raw = raw.crop(bbox)
        raw.thumbnail((990, 990), Image.Resampling.LANCZOS)
        center = (x + 545, 880)
        canvas.paste(raw, (center[0] - raw.width // 2, center[1] - raw.height // 2), raw)
    caption = 'Ø36.0 mm controller PCB · Full circuit retained · Display separate'
    if remote_buttons:
        caption = 'Ø36.0 mm PCB · Remote POWER / GAME1 / GAME2 · No onboard pushbuttons or LEDs'
    assert d.textbbox((0, 0), caption, font=font(36, True))[2] <= 2220
    d.text((90, 1460), caption, font=font(36, True), fill='#183737')
    d.text((90, 1520), 'KiCad placement preview; some package models approximate. Copper routing and fabrication checks remain.', font=font(30), fill='#526868')
    canvas.save(output / 'sample_board.png')
    assert all(sha(p) == h for p, h in original.items()), 'Source project changed'
    manifest = {'source_board': pcb.name, 'board_sha256': original[pcb],
                'project_sha256': original[pro], 'remote_button_revision': remote_buttons,
                'images': {name: sha(output / name) for name in ['top.png', 'bottom.png', 'sample_board.png']}}
    (output / 'render_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(str(output / 'sample_board.png'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project', type=Path, default=Path('hardware/pcb/simcircle_36mm'))
    ap.add_argument('--output', type=Path, default=Path('hardware/pcb/simcircle_36mm/preview'))
    ap.add_argument('--compose-only', action='store_true', help='Recompose existing native top/bottom PNGs without rerendering.')
    ap.add_argument('--remote-buttons', action='store_true', help='Use remote-button revision labels and framing.')
    args = ap.parse_args()
    main(args.project, args.output, args.compose_only, args.remote_buttons)
