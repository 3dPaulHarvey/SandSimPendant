"""Render the real mating-board candidate and a clearly provisional LCD stack.

Each native operation uses a separate temporary project. Display geometry comes
from the measured STEP; colors, mating pins and 2.5mm gap are illustrative.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CLI = Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
KPY = CLI.with_name("python.exe")
NAME = "simcircle_lcd_mate"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make_lcd_wrl(mesh_path, out):
    mesh = json.loads(mesh_path.read_text())
    vertices = mesh["vertices"]
    triangles = mesh.get("triangles", mesh.get("faces"))
    assert triangles
    groups = {"screen": [], "pcb": [], "rear": []}
    for tri in triangles:
        vs = [vertices[i] for i in tri]
        z = sum(v[2] for v in vs) / 3
        r = (sum(v[0] for v in vs) / 3) ** 2 + (sum(v[1] for v in vs) / 3) ** 2
        key = "rear" if z < -1e-5 else "screen" if z > 1.40001 and r <= 17.626 ** 2 else "pcb"
        groups[key].append(tri)
    coords = ",\n".join(" ".join(f"{v/2.54:.8f}" for v in xyz) for xyz in vertices)
    colors = {"screen": ".025 .035 .045", "pcb": ".045 .22 .34", "rear": ".16 .17 .18"}
    text = "#VRML V2.0 utf8\n# Measured LCD body; illustrative colors. Dummy header removed.\n"
    for key, tris in groups.items():
        inds = ",\n".join(" ".join(map(str, tri)) + " -1" for tri in tris)
        text += f"Shape {{ appearance Appearance {{ material Material {{ diffuseColor {colors[key]} }} }} geometry IndexedFaceSet {{ solid FALSE coord Coordinate {{ point [{coords}] }} coordIndex [{inds}] }} }}\n"
    # Assumed0.64mm square pin section; pitch and row position follow the working
    # contract, not the dummy rectangular solid. No socket is implied.
    for i in range(7):
        x, y, z = (-7.62 + 2.54 * i) / 2.54, -24.75 / 2.54, -2.3 / 2.54
        text += f"Transform {{ translation {x} {y} {z} children [Shape {{ appearance Appearance {{ material Material {{ diffuseColor .72 .61 .31 }} }} geometry Box {{ size {.64/2.54} {.64/2.54} {4.6/2.54} }} }}] }}\n"
    out.write_text(text, encoding="utf-8")


def attach_preview(private):
    import pcbnew as p
    path = private / (NAME + ".kicad_pcb")
    b = p.LoadBoard(str(path))
    f = p.FOOTPRINT(b)
    f.SetReference("LCD_PREVIEW_ONLY")
    f.SetValue("Measured LCD body; inferred mating pins")
    f.SetPosition(p.VECTOR2I(p.FromMM(100), p.FromMM(100)))
    f.Reference().SetVisible(False)
    f.Value().SetVisible(False)
    f.SetAttributes(p.FP_EXCLUDE_FROM_BOM | p.FP_EXCLUDE_FROM_POS_FILES)
    model = p.FP_3DMODEL()
    model.m_Filename = "${KIPRJMOD}/3d_models/lcd_stack_preview.wrl"
    model.m_Offset.z = 2.5
    f.Models().append(model)
    b.Add(f)
    p.SaveBoard(str(path), b)


def render_one(project, output, label, side, rotation, stack):
    with tempfile.TemporaryDirectory(prefix="lcd_mate_render_" + label + "_") as tmp:
        private = Path(tmp)
        for suffix in [".kicad_pcb", ".kicad_pro"]:
            shutil.copyfile(project / (NAME + suffix), private / (NAME + suffix))
        shutil.copytree(project / "3d_models", private / "3d_models")
        if stack:
            make_lcd_wrl(ROOT / "tmp/simcircle_lcd_mechanical/lcd_body_no_dummy_header.mesh.json", private / "3d_models/lcd_stack_preview.wrl")
            subprocess.run([str(KPY), str(Path(__file__).resolve()), "--attach", str(private)], check=True)
        cmd = [str(CLI), "pcb", "render", "--side", side, "--quality", "high", "--width", "1600", "--height", "1600",
            "--background", "transparent", "--zoom", "0.70", "--output", str(output / (label + ".png"))]
        if rotation:
            cmd += ["--rotate", rotation]
        cmd += [str(private / (NAME + ".kicad_pcb"))]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(result.stdout.decode("utf-8", errors="replace"))
    im = Image.open(output / (label + ".png")).convert("RGBA")
    box = im.getchannel("A").point(lambda a: 255 if a >= 32 else 0).getbbox()
    assert box and box[0] > 0 and box[1] > 0 and box[2] < im.width and box[3] < im.height, label + ": render clipped"
    return label


def compose(out):
    fontpath = Path("C:/Windows/Fonts")
    font = lambda n, bold=False: ImageFont.truetype(str(fontpath / ("segoeuib.ttf" if bold else "segoeui.ttf")), n)
    im = Image.new("RGB", (2400, 1730), "#f3f6f6")
    d = ImageDraw.Draw(im)
    d.text((65, 35), "SimCircle / measured LCD sandwich", fill="#183936", font=font(57, True))
    d.text((70, 115), "37 x 45.5 mm motherboard | 2 copper layers | All 69 SMT parts on the rear", fill="#476663", font=font(31))
    d.rounded_rectangle((1790, 47, 2330, 105), 12, fill="#ffedbf")
    d.text((1812, 55), "UNROUTED PLACEMENT SAMPLE", fill="#775313", font=font(27, True))
    panels = [
        ("front", 60, 190, "LCD-FACING SIDE", "Flat side; holes and through-hole solder tails remain"),
        ("rear", 1230, 190, "REAR COMPONENT SIDE", "Rear view mirrors left/right; button pairs appear at right"),
        ("stack", 60, 880, "ASSEMBLED STACK / CONCEPT", "Measured LCD body; inferred 2.54 mm header, provisional 2.5 mm gap"),
        ("stack_side", 1230, 880, "SANDWICH SIDE VIEW", "Battery, enclosure and mounting hardware are not included"),
    ]
    for name, x, y, title, caption in panels:
        d.rounded_rectangle((x, y, x + 1110, y + 660), 22, fill="white")
        d.text((x + 30, y + 20), title, fill="#224b45", font=font(27, True))
        raw = Image.open(out / (name + ".png")).convert("RGBA")
        raw = raw.crop(raw.getchannel("A").getbbox())
        raw.thumbnail((1040, 515), Image.Resampling.LANCZOS)
        im.paste(raw, (x + 555 - raw.width // 2, y + 330 - raw.height // 2), raw)
        d.text((x + 25, y + 610), caption, fill="#516862", font=font(23))
    d.text((70, 1580), "USB exits at 12 o'clock. POWER / GAME1 / GAME2 wire pairs sit at the lower left in the screen's front view.", fill="#23473e", font=font(30, True))
    d.text((70, 1633), "Real KiCad geometry. LCD colors, header pins and some package bodies are illustrative. Routing and physical mating checks remain.", fill="#536b65", font=font(27))
    im.save(out / "sample_board.png")


def main(project, out, compose_only=False):
    project, out = project.resolve(), out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    protected = {p: digest(p) for p in [project / (NAME + ".kicad_pcb"), project / (NAME + ".kicad_pro")]}
    if not compose_only:
        jobs = [("front", "top", None, False), ("rear", "bottom", None, False),
                ("stack", "top", "330,0,25", True), ("stack_side", "right", None, True)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(render_one, project, out, *job) for job in jobs]
            for f in futures:
                print("Rendered " + f.result(), flush=True)
    compose(out)
    assert all(digest(p) == h for p, h in protected.items())
    (out / "render_manifest.json").write_text(json.dumps({"source_board_sha256": protected[project / (NAME + ".kicad_pcb")],
        "LCD_gap_mm": 2.5, "LCD_header": "Illustrative0.64mm square pins at inferred2.54mm row; not physical qualification",
        "images": {p.name: digest(p) for p in out.glob("*.png")}}, indent=2) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--attach":
        attach_preview(Path(sys.argv[2]))
    else:
        ap = argparse.ArgumentParser(description=__doc__)
        ap.add_argument("--project", type=Path, required=True)
        ap.add_argument("--output", type=Path, required=True)
        ap.add_argument("--compose-only", action="store_true")
        args = ap.parse_args()
        main(args.project, args.output, args.compose_only)
