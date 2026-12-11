"""Render native-extracted PCB copper geometry as an engineering preview."""
from pathlib import Path
import argparse, json, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Rectangle


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('geometry', type=Path)
    arg.add_argument('--output', type=Path, required=True)
    arg.add_argument('--title', default='SimCircle LCD mate — routing study')
    arg.add_argument('--status', default='Engineering preview; electrical and mechanical qualification pending')
    a = arg.parse_args()
    d = json.loads(a.geometry.read_text())
    fig, axes = plt.subplots(1, 2, figsize=(13, 9), facecolor='#111a23')
    colors = {'F.Cu': '#e77568', 'B.Cu': '#63d0c6'}
    for ax, layer in zip(axes, ['B.Cu', 'F.Cu']):
        ax.set_facecolor('#111a23')
        outline = []
        r = 18.5
        start = math.atan2(math.sqrt(r*r - 11.5**2), -11.5)
        stop = math.atan2(math.sqrt(r*r - 11.5**2), 11.5) + 2*math.pi
        for i in range(201):
            angle = start + (stop-start) * i / 200
            outline.append([100+r*math.cos(angle), 100+r*math.sin(angle)])
        outline.extend([[111.5, 127], [88.5, 127]])
        ax.add_patch(Polygon(outline, facecolor='#1c303b', edgecolor='white', lw=1, zorder=0))
        for zone in d['zones']:
            if zone['layer'] != layer:
                continue
            for poly in zone['polygons']:
                ax.add_patch(Polygon(poly['shell'], fc=colors[layer], ec='none', alpha=.12, zorder=1))
                for hole in poly['holes']:
                    ax.add_patch(Polygon(hole, fc='#1c303b', ec='none', zorder=1.1))
        for part in d['parts']:
            for polygon in part['courtyard']:
                ax.add_patch(Polygon(polygon['shell'], fill=False, ec='#70818a', lw=.45, alpha=.6, zorder=1.5))
            if layer == 'B.Cu':
                x, y = part['position']
                ax.text(x, y, part['ref'], fontsize=5, ha='center', va='center', color='#fff6d8',
                        bbox={'facecolor': '#1c303b', 'edgecolor': 'none', 'pad': .3}, zorder=6)
            for pad in part['pads']:
                for poly in pad['copper'].get(layer, []):
                    ax.add_patch(Polygon(poly['shell'], fc='#e5b868', ec='none', zorder=4))
                if max(pad['drill']) > 0:
                    ax.add_patch(Circle(pad['position'], max(pad['drill'])/2, fc='#111a23', ec='#e5b868', lw=.3, zorder=5))
        for track in d['tracks']:
            if track['kind'] == 'track' and track['layer'] == layer:
                x, y = zip(track['start'], track['end'])
                # Data coordinates use mm; approximate stroke scaling for this fixed plot.
                ax.plot(x, y, c=colors[layer], lw=max(.5, track['width']*8), solid_capstyle='round', zorder=3)
            elif track['kind'] == 'via':
                ax.add_patch(Circle(track['position'], track['width']/2, fc=colors[layer], ec='none', zorder=4))
                ax.add_patch(Circle(track['position'], track['drill']/2, fc='#111a23', ec='none', zorder=5))
        ax.set_xlim(79, 121)
        ax.set_ylim(129, 77)
        ax.set_aspect('equal')
        ax.set_title('Rear component copper (B.Cu)' if layer == 'B.Cu' else 'Front reference copper (F.Cu)',
                     color='white', fontsize=13, pad=18)
        ax.axis('off')
    fig.suptitle(a.title, color='white', fontsize=20, y=.96)
    fig.text(.5, .045, a.status, color='#e7c998', fontsize=10, ha='center')
    fig.text(.5, .025, 'Both layers shown in LCD front-view coordinates; rear component view is not mirrored.',
             color='#b9c6cf', fontsize=9, ha='center')
    plt.subplots_adjust(top=.90, bottom=.08, left=.04, right=.96, wspace=.07)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.output, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == '__main__':
    main()
