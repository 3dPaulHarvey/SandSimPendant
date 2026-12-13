"""Technical footprint plot from native KiCad readback, all dimensions millimeters."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Circle
HERE=Path(__file__).resolve().parent
data=json.loads((HERE/'validation.json').read_text())['pads']
fig,axes=plt.subplots(2,3,figsize=(15,10),layout='constrained')
names=['TPS63802_DLA10','CSD13202Q2_2x2','Murata_DFE201612E','HoLLR2512_3W','ESP32S3_QFN56_7x7_TentedThermal','BQ24074_RGT16_TentedThermal']
for ax,name in zip(axes.flat,names):
    pads=data[name]
    for p in pads:
        if p['copper']:
            ax.add_patch(Rectangle((p['x']-p['width']/2,p['y']-p['height']/2),p['width'],p['height'],facecolor='#ddb050',edgecolor='#876522',lw=.5,zorder=1))
    for p in pads:
        if p['paste']:
            ax.add_patch(Rectangle((p['x']-p['width']/2,p['y']-p['height']/2),p['width'],p['height'],facecolor='#71869d',edgecolor='none',alpha=.65,zorder=2))
        if p['drill']:
            ax.add_patch(Rectangle((p['x']-.2,p['y']-.2),.4,.4,facecolor='#156b3a',edgecolor='none',zorder=3))
            ax.add_patch(Circle((p['x'],p['y']),p['drill']/2,facecolor='white',edgecolor='black',lw=.4,zorder=4))
        elif p['number'] and not (name.endswith('Thermal') and p['width']>1.5):
            ax.text(p['x'],p['y'],p['number'],ha='center',va='center',fontsize=6,zorder=5)
    ax.set_xlim(min(p['x']-p['width']/2 for p in pads)-.3,max(p['x']+p['width']/2 for p in pads)+.3)
    ax.set_ylim(max(p['y']+p['height']/2 for p in pads)+.3,min(p['y']-p['height']/2 for p in pads)-.3)
    ax.set_aspect('equal');ax.set_title(name,fontsize=10)
    ax.set_xlabel('x (mm)');ax.set_ylabel('y (mm)');ax.grid(alpha=.2)
fig.suptitle('SimCircle JLC land patterns - component-side view\nGold: copper | blue-gray: paste | green: thermal-hole solder-mask islands | white: plated drill',fontsize=14)
fig.savefig(HERE/'power_footprints.png',dpi=180)
fig.savefig(HERE/'power_footprints.pdf')
print('Saved native geometry plots')
