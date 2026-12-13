"""Render the final native PCB and a provisional measured-LCD sandwich."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,importlib.util,json,shutil,tempfile
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT/'hardware/pcb/simcircle_jlc_rev1';NAME='simcircle_jlc_rev1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    source=PROJECT/(NAME+'.kicad_pcb');before=sha(source)
    spec=importlib.util.spec_from_file_location('renderer',ROOT/'tools/render_simcircle_lcd_mate.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    out=PROJECT/'preview';out.mkdir(exist_ok=True)
    # The existing native renderer uses a fixed basename; alias only a private copy.
    with tempfile.TemporaryDirectory(prefix='jlc_preview_') as temp:
        private=Path(temp)
        for ext in ['.kicad_pcb','.kicad_pro']:shutil.copy2(PROJECT/(NAME+ext),private/('simcircle_lcd_mate'+ext))
        shutil.copytree(PROJECT/'3d_models',private/'3d_models')
        jobs=[('front','top',None,False),('rear','bottom',None,False),('sandwich','top','330,0,25',True),('sandwich_side','right',None,True)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks=[pool.submit(m.render_one,private,out,*job) for job in jobs]
            for task in tasks:print('Rendered '+task.result(),flush=True)
    assert before==sha(source),'Rendering changed board'
    manifest=dict(source_board_sha256=before,source_unchanged=True,component_geometry='Native placed footprints; replacement bodies are dimensioned approximations',LCD='Measured user body with inferred 0.64mm pins; provisional 2.5mm gap; real mating not verified',images={p.name:sha(p) for p in out.glob('*.png')})
    (out/'render_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':main()
