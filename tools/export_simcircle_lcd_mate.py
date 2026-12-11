"""Export CAD from unique native project copies, then assemble the measured LCD."""
from pathlib import Path
import argparse
import hashlib
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
CLI = Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
FPY = Path("C:/Program Files/FreeCAD 1.1/bin/python.exe")
NAME = "simcircle_lcd_mate"


def one(project, board_only):
    label = "controller_outline" if board_only else "controller_with_components"
    with tempfile.TemporaryDirectory(prefix="mate_step_" + label + "_") as tmp:
        tmp = Path(tmp)
        for suffix in [".kicad_pcb", ".kicad_pro"]:
            shutil.copyfile(project / (NAME + suffix), tmp / (NAME + suffix))
        shutil.copytree(project / "3d_models", tmp / "3d_models")
        cmd = [str(CLI), "pcb", "export", "step", "--subst-models", "--user-origin", "100x100mm", "--force",
               "--output", str(project / "mechanical" / (label + ".step"))]
        if board_only:
            cmd.append("--board-only")
        cmd.append(str(tmp / (NAME + ".kicad_pcb")))
        result = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        (project / "mechanical" / (label + "_export.log")).write_text(result.stdout, encoding="utf-8")
        print(label + " exported", flush=True)


def main(project):
    project = project.resolve()
    hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in [project / (NAME + ".kicad_pcb"), project / (NAME + ".kicad_pro")]}
    (project / "mechanical").mkdir(exist_ok=True)
    subprocess.run([str(FPY), str(ROOT / "tools/build_simcircle_sandwich_step.py"), "--project", str(project), "--substitutes"], check=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(one, project, kind) for kind in [True, False]]
        for job in jobs:
            job.result()
    subprocess.run([str(FPY), str(ROOT / "tools/build_simcircle_sandwich_step.py"), "--project", str(project)], check=True)
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == h for p, h in hashes.items())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    main(ap.parse_args().project)
