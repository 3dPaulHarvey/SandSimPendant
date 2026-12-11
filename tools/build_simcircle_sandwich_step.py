"""FreeCAD worker for a nominal 2.5mm LCD sandwich, exported as editable STEP.

Run using FreeCAD's bundled Python. The controller is exported separately by
KiCad; six approximate package STEP substitutes are generated from the same
documented envelopes used by its visual models.
"""
from pathlib import Path
import argparse
import hashlib
import json
import FreeCAD as App
import Part


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def substitutes(project):
    manifest = json.loads((project / "3d_models/model_manifest.json").read_text())
    records = []
    for asset in manifest["assets"]:
        x, y = asset["nominal_xy_mm"]
        z = asset["rendered_max_z_mm"]
        shape = Part.makeBox(x, y, z, App.Vector(-x / 2, -y / 2, 0))
        path = (project / "3d_models" / asset["file"]).with_suffix(".step")
        shape.exportStep(str(path))
        records.append({"file": path.name, "references": asset["references"], "bbox_mm": [x, y, z],
            "sha256": digest(path), "classification": "Approximate nominal package body only; contacts and tolerance envelope not represented"})
    (project / "3d_models/step_substitute_manifest.json").write_text(json.dumps(records, indent=2) + "\n")


def bbox(shape):
    b = shape.BoundBox
    return {"min": [b.XMin, b.YMin, b.ZMin], "max": [b.XMax, b.YMax, b.ZMax]}


def assembly(project):
    cad = project / "mechanical"
    board = Part.read(str(cad / "controller_with_components.step"))
    outline = Part.read(str(cad / "controller_outline.step"))
    # KiCad's default STEP board-only export is the1.51mm dielectric: the
    # nominal1.60mm finished stack also has copper/mask outside that body.
    # Represent the symmetric missing outer envelope explicitly for fit CAD.
    native_substrate_thickness = outline.BoundBox.ZLength
    coating = (1.6 - native_substrate_thickness) / 2
    assert -.00001 <= coating <= .05
    zmax, zmin = outline.BoundBox.ZMax, outline.BoundBox.ZMin
    top_faces = [f for f in outline.Faces if abs(f.BoundBox.ZMin-zmax)<1e-7 and abs(f.BoundBox.ZMax-zmax)<1e-7]
    bottom_faces = [f for f in outline.Faces if abs(f.BoundBox.ZMin-zmin)<1e-7 and abs(f.BoundBox.ZMax-zmin)<1e-7]
    top, bottom = max(top_faces, key=lambda f:f.Area), max(bottom_faces, key=lambda f:f.Area)
    finished_outline = outline.fuse(top.extrude(App.Vector(0,0,coating))).fuse(bottom.extrude(App.Vector(0,0,-coating))).removeSplitter()
    substrate_solids = [s for s in board.Solids if abs(s.BoundBox.XLength-37)<.01 and abs(s.BoundBox.YLength-45.5)<.01 and abs(s.BoundBox.ZLength-native_substrate_thickness)<.01]
    assert len(substrate_solids)==1
    native_substrate = substrate_solids[0]
    component_solids = [s for s in board.Solids if not s.isSame(native_substrate)]
    board = Part.makeCompound([finished_outline] + component_solids)
    outline = finished_outline
    z_offset = -outline.BoundBox.ZMax
    board.translate(App.Vector(0, 0, z_offset))
    outline.translate(App.Vector(0, 0, z_offset))
    assert abs(outline.BoundBox.XMin + 18.5) < .01
    assert abs(outline.BoundBox.XMax - 18.5) < .01
    assert abs(outline.BoundBox.YMin + 27) < .01
    assert abs(outline.BoundBox.YMax - 18.5) < .01
    assert abs(outline.BoundBox.ZMax) < 1e-6
    assert abs(outline.BoundBox.ZMin + 1.6) < .01
    lcd_file = project / "reference/lcd_body_no_dummy_header.step"
    lcd = Part.read(str(lcd_file))
    lcd.translate(App.Vector(0, 0, 2.5))
    # These are illustrative pin solids, not claimed dimensions of the purchased
    # header. The user model intentionally omitted real pin geometry.
    pins = [Part.makeBox(.64, .64, 4.6, App.Vector(-7.62 + 2.54 * i - .32, -24.75 - .32, -2.1)) for i in range(7)]
    doc = App.newDocument("SimCircle_LCD_Sandwich")
    design=json.loads((project/'design.json').read_text())
    controller_label=('Routed controller; '+design.get('placement_summary','see placement manifest')) if design.get('status')=='ROUTED PROTOTYPE' else 'Placement controller; see placement manifest'
    shapes = [("Controller", controller_label, board),
              ("LCD", "User-measured LCD; placeholder header removed; gap2.5mm provisional", lcd),
              ("Pins", "Illustrative seven0.64mm pins at2.54mm pitch; rowposition provisional", Part.makeCompound(pins))]
    objects = []
    for name, label, shape in shapes:
        obj = doc.addObject("PartDesign::Feature", name)
        obj.Label = label
        obj.Shape = shape
        objects.append(obj)
    doc.recompute()
    doc.saveAs(str(cad / "simcircle_sandwich.FCStd"))
    Part.export(objects, str(cad / "simcircle_sandwich.step"))
    compound = Part.makeCompound([s[2] for s in shapes])
    common = board.common(lcd)
    pin_board = outline.common(Part.makeCompound(pins))
    report = {
        "status": "Nominal assembly model only; no physical mating qualification",
        "units": "mm", "controller_front_plane_Z": 0,
        "LCD_underside_plane_Z": 2.5, "PCB_to_PCB_gap_mm": 2.5,
        "controller_top_offset_from_KiCad_export_mm": z_offset,
        "KiCad_exported_dielectric_thickness_mm": native_substrate_thickness,
        "nominal_finished_board_thickness_mm": 1.6,
        "symmetric_outer_envelope_added_per_face_mm": coating,
        "controller_bounds": bbox(board), "LCD_bounds": bbox(lcd), "assembly_bounds": bbox(compound),
        "source_LCD_model_sha256": digest(lcd_file),
        "controller_LCD_intersection_volume_mm3": common.Volume,
        "minimum_modeled_controller_to_LCD_distance_mm": board.distToShape(lcd)[0],
        "illustrative_pin_controller_substrate_intersection_mm3": pin_board.Volume,
        "LCD_underside_blocks_clearance_to_main_front_mm": 1.5,
        "illustrative_pin_section_mm": [.64, .64],
        "header_pitch_mm": 2.54,
        "nominal_header_row_center_front_XY_mm": [0, 24.75],
        "limitations": [
            "LCD header absolute position, actual pin shape/length, plastic spacer, solder and tolerances unverified.",
            "LCD source has no drilled seven-pin holes; illustrative pins touch its underside only.",
            "Some controller packages use approximate body-only STEP substitutes; no pin-level 3D collision qualification.",
            "CAD adds a symmetric copper/mask envelope to the native dielectric to represent nominal1.6mm finished thickness; final factory stackup/tolerances are not qualified.",
            "Battery, wires, connector cable-shell mating envelope, enclosure, spacers and fasteners not modeled.",
            "Two2mm mounting holes mirror the user model; select fastener and clearance dimensions before manufacture."
        ],
    }
    assert abs(common.Volume) < 1e-5, "Nominal controller intersects LCD"
    assert abs(pin_board.Volume) < 1e-5, "Illustrative header pins intersect motherboard substrate"
    (cad / "assembly_fit_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--substitutes", action="store_true")
    args = ap.parse_args()
    (substitutes if args.substitutes else assembly)(args.project.resolve())
