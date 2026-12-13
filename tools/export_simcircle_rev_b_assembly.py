"""Export Rev B assembly positions and a native KiCad fabrication-layer drawing.

Run with system Python after final routing/DRC.  pcbnew work is delegated to
KiCad's Python and performed on an isolated snapshot; final PCB/project files
are never saved or modified.  The drawing adds reference labels/leader lines
only to that disposable copy.  Manufacturer rotations still need the
assembler's usual footprint-to-machine orientation review.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOARD_DIR = ROOT / "hardware/pcb/simcircle_rev_b"
KICAD_BIN = Path("C:/Program Files/KiCad/10.0/bin")
PROJECT = "simcircle_rev_b"
ORIGIN_MM = (100.0, 100.0)
EXPECTED_SMT_COUNT = 74
CSV_FIELDS = ["Reference", "Value", "MPN", "X_mm_from_left", "Y_mm_from_top",
              "Side", "KiCad_angle_deg_CCW", "Footprint", "DNP"]


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return sha_bytes(Path(path).read_bytes())


def natural(ref):
    m = re.fullmatch(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, -1)


def is_smt(part):
    # This is an assembly classification, not a test for absence of drilled
    # pads. USB connector anchors and thermal-via ICs are intentionally included.
    return (part["block"] != "MECHANICAL"
            and not part["footprint"].startswith("SimCircle_RevB:WirePads_"))


def rect_overlap(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0]
                or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def ray_edge(center, target, rect):
    """Exit point from an axis-aligned box, along a center-to-target ray."""
    dx, dy = target[0] - center[0], target[1] - center[1]
    choices = []
    if dx > 0: choices.append((rect[2] - center[0]) / dx)
    if dx < 0: choices.append((rect[0] - center[0]) / dx)
    if dy > 0: choices.append((rect[3] - center[1]) / dy)
    if dy < 0: choices.append((rect[1] - center[1]) / dy)
    t = min((v for v in choices if v >= 0), default=0)
    return (center[0] + t * dx, center[1] + t * dy)


def remove_native_fab_text(text):
    """Remove duplicate graphical text from the disposable native input.

    Editing these complete S-expression blocks before pcbnew loads the copy
    avoids KiCad 10 SWIG down-casts/visibility handling for graphical FP text.
    Genuine one-character polarity/pin-1 text is retained.
    """
    removals, removed, retained = [], [], []
    for match in re.finditer(r"\(fp_text\s", text):
        depth, quoted, escaped = 0, False, False
        end = None
        for index in range(match.start(), len(text)):
            char = text[index]
            if quoted:
                if escaped: escaped = False
                elif char == "\\": escaped = True
                elif char == '"': quoted = False
            elif char == '"': quoted = True
            elif char == "(": depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        if end is None: raise RuntimeError("Unbalanced native fp_text block")
        block = text[match.start():end]
        if not re.search(r'\(layer\s+"F\.Fab"\)', block): continue
        value_match = re.match(r'\(fp_text\s+\S+\s+("(?:\\.|[^"\\])*")', block)
        if not value_match: raise RuntimeError("Unrecognized native graphical text")
        value = json.loads(value_match.group(1))
        record = {"text": value}
        if value in {"1", "+", "-", "A", "K"}:
            retained.append(record)
        else:
            removals.append((match.start(), end)); removed.append(record)
    for start, end in reversed(removals): text = text[:start] + text[end:]
    return text, removed, retained


def annotate_copy(board, footprints, p, label_bounds=(97, 98, 168, 153), search_steps=22, allow_body_labels=False):
    """Place all references legibly on F.Fab; annotate only the loaded snapshot."""
    def vec(x, y):
        return p.VECTOR2I(p.FromMM(x), p.FromMM(y))

    bodies = {}
    for ref, fp in footprints.items():
        for field in fp.GetFields():
            field.SetVisible(False)
        box = fp.GetBoundingBox(False, False)
        bodies[ref] = (p.ToMM(box.GetLeft()), p.ToMM(box.GetTop()),
                       p.ToMM(box.GetRight()), p.ToMM(box.GetBottom()))
    for drawing in list(board.GetDrawings()):
        # Original board notes/graphics may be placed on F.Fab. Keep footprint
        # body geometry but use one controlled assembly annotation set.
        if drawing.GetLayer() == p.F_Fab:
            board.Remove(drawing)

    def line(a, b, width=0.075):
        if math.dist(a, b) < 0.01: return
        seg = p.PCB_SHAPE(board)
        seg.SetShape(p.SHAPE_T_SEGMENT)
        seg.SetStart(vec(*a)); seg.SetEnd(vec(*b))
        seg.SetWidth(p.FromMM(width)); seg.SetLayer(p.F_Fab)
        board.Add(seg)

    def note(text, x, y, size=0.85):
        item = p.PCB_TEXT(board)
        item.SetText(text); item.SetPosition(vec(x, y)); item.SetLayer(p.F_Fab)
        item.SetTextSize(vec(size, size)); item.SetTextThickness(p.FromMM(0.1))
        item.SetHorizJustify(p.GR_TEXT_H_ALIGN_LEFT)
        board.Add(item)

    def circle(center, radius, width=0.075):
        item = p.PCB_SHAPE(board)
        item.SetShape(p.SHAPE_T_CIRCLE)
        item.SetStart(vec(*center)); item.SetEnd(vec(center[0] + radius, center[1]))
        item.SetWidth(p.FromMM(width)); item.SetLayer(p.F_Fab); board.Add(item)

    # Pad-number sketching would put enormous/repeated EP numbers (57/17/15)
    # over the IC bodies. Keep native body/pin-1/cathode graphics, and explicitly
    # outline wire pads/mounting holes without drawing any automatic pad numbers.
    for ref, fp in footprints.items():
        if str(fp.GetFPID().GetLibItemName()).startswith("WirePads_"):
            for pad in fp.Pads():
                cx, cy = p.ToMM(pad.GetPosition().x), p.ToMM(pad.GetPosition().y)
                if pad.GetShape() == p.PAD_SHAPE_CIRCLE:
                    circle((cx, cy), p.ToMM(pad.GetSizeX()) / 2)
                else:
                    box = pad.GetBoundingBox()
                    corners = [(p.ToMM(box.GetLeft()), p.ToMM(box.GetTop())),
                               (p.ToMM(box.GetRight()), p.ToMM(box.GetTop())),
                               (p.ToMM(box.GetRight()), p.ToMM(box.GetBottom())),
                               (p.ToMM(box.GetLeft()), p.ToMM(box.GetBottom()))]
                    for a, b in zip(corners, corners[1:] + corners[:1]): line(a, b)
                circle((cx, cy), p.ToMM(pad.GetDrillSize().x) / 2)
        elif ref.startswith("H"):
            for pad in fp.Pads():
                circle((p.ToMM(pad.GetPosition().x), p.ToMM(pad.GetPosition().y)),
                       p.ToMM(pad.GetDrillSize().x) / 2)

    centers = {ref: ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
               for ref, box in bodies.items()}
    # Place labels in dense neighborhoods first. Searching all directions allows
    # close 0402 components to use nearby whitespace rather than overlapping.
    refs = sorted(footprints, key=lambda ref: (
        -sum(math.dist(centers[ref], c) < 5 for c in centers.values()), natural(ref)))
    label_rects, placements = [], []
    for ref in refs:
        fp, body, center = footprints[ref], bodies[ref], centers[ref]
        half_w = max(0.55, len(ref) * 0.75 * 0.38 + 0.15)
        half_h = 0.55
        candidates = []
        # A half-millimeter lattice is fine enough for labels, while remaining
        # independent of the copper grid and the footprint placement precision.
        for ix in range(-search_steps, search_steps + 1):
            for iy in range(-search_steps, search_steps + 1):
                x, y = center[0] + ix * 0.5, center[1] + iy * 0.5
                rect = (x - half_w, y - half_h, x + half_w, y + half_h)
                if not (label_bounds[0] <= rect[0] and rect[2] <= label_bounds[2]
                        and label_bounds[1] <= rect[1] and rect[3] <= label_bounds[3]):
                    continue
                if any(rect_overlap(rect, box, 0.12) and not (
                        allow_body_labels and other == ref
                        and (ref.startswith('U') or ref in ['Q4','Q5','L1','R25','R26','Y1','J2'])
                        and rect[0] >= box[0] + 0.15 and rect[1] >= box[1] + 0.15
                        and rect[2] <= box[2] - 0.15 and rect[3] <= box[3] - 0.15)
                        for other, box in bodies.items()):
                    continue
                if any(rect_overlap(rect, box, 0.22) for box in label_rects):
                    continue
                distance = math.dist(center, (x, y))
                # Favor short mostly vertical callouts for easy visual tracing.
                score = distance + abs(ix) * 0.015 + (0 if iy < 0 else 0.03)
                candidates.append((score, x, y, rect))
        if not candidates:
            raise RuntimeError(f"No nonoverlapping assembly label position for {ref}")
        _, x, y, rect = min(candidates)
        label_rects.append(rect)
        field = fp.Reference()
        field.SetLayer(p.F_Fab); field.SetVisible(True)
        field.SetTextSize(vec(0.75, 0.75)); field.SetTextThickness(p.FromMM(0.1))
        field.SetTextAngle(p.EDA_ANGLE(0, p.DEGREES_T))
        field.SetHorizJustify(p.GR_TEXT_H_ALIGN_CENTER)
        field.SetVertJustify(p.GR_TEXT_V_ALIGN_CENTER)
        field.SetPosition(vec(x, y))
        if hasattr(field, "SetKeepUpright"): field.SetKeepUpright(False)
        label_center = (x, y)
        start = ray_edge(center, label_center, body)
        end = ray_edge(label_center, center, rect)
        inside_body = body[0] <= x <= body[2] and body[1] <= y <= body[3]
        if not inside_body and math.dist(start, end) > 0.3:
            line(start, end)
        placements.append({"reference": ref, "label_xy_mm_absolute": [x, y],
                           "label_box_mm_absolute": list(rect), "leader_from_mm": list(start),
                           "leader_to_mm": list(end)})

    note("SIMCIRCLE REV B - TOP ASSEMBLY DRAWING", 100, 92, 1.25)
    note("View from component side. All reference labels are on F.Fab.", 100, 95, 0.85)
    note("CSV origin: upper-left Edge.Cuts corner (100,100 mm in KiCad).", 100, 156, 0.85)
    note("X increases right; Y increases down. Units: mm. All SMT parts: Top.", 100, 158.3, 0.85)
    note("Rotation = KiCad footprint CCW degrees, normalized to 0..359.999999.", 100, 160.6, 0.85)
    note("Check assembler library orientation and pad 1 before placement.", 100, 162.9, 0.85)
    note("Engineering prototype. U1/U3/U4 EP vias require VIPPO; see fabrication notes.", 100, 165.2, 0.85)
    note("Pin 1/polarity: native body notches, square wire pads and diode marks.", 100, 167.5, 0.85)
    # Mark the documented mechanical origin and axis directions outside copper.
    line((100, 100), (96.5, 100), 0.1)
    line((100, 100), (100, 96.8), 0.1)
    note("0,0", 96, 97, 0.75)
    return {"reference_label_placements": placements,
            "drawing_reference_count": len(placements),
            "automatic_pad_numbers_plotted": False}


def native_worker(work_dir):
    import pcbnew as p

    work = Path(work_dir)
    design = json.loads((work / "design.json").read_text(encoding="utf-8"))
    native_text = (work / (PROJECT + ".kicad_pcb")).read_text(encoding="utf-8")
    clean_text, removed_fab_texts, retained_polarity_texts = remove_native_fab_text(native_text)
    clean_input = work / "assembly_clean_input.kicad_pcb"
    clean_input.write_text(clean_text, encoding="utf-8")
    board = p.LoadBoard(str(clean_input))
    parts = {part["ref"]: part for part in design["parts"]}
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    errors = []
    if len(parts) != len(design["parts"]): errors.append("Duplicate manifest reference")
    if len(fps) != len(list(board.GetFootprints())): errors.append("Duplicate PCB reference")
    if set(parts) != set(fps): errors.append(f"PCB/manifest reference mismatch: {sorted(set(parts) ^ set(fps))}")
    rows, component_audit = [], []
    selected = sorted((part for part in parts.values() if is_smt(part)), key=lambda part: natural(part["ref"]))
    if len(selected) != EXPECTED_SMT_COUNT:
        errors.append(f"Expected {EXPECTED_SMT_COUNT} SMT refs; manifest classifies {len(selected)}")
    for part in selected:
        ref = part["ref"]
        if ref not in fps: continue
        fp = fps[ref]
        x = p.ToMM(fp.GetPosition().x) - ORIGIN_MM[0]
        y = p.ToMM(fp.GetPosition().y) - ORIGIN_MM[1]
        angle = fp.GetOrientationDegrees() % 360
        side = "Bottom" if fp.IsFlipped() else "Top"
        fpid = fp.GetFPID()
        footprint = f"{fpid.GetLibNickname()}:{fpid.GetLibItemName()}"
        mpn = fp.GetFieldText("MPN") if fp.HasField("MPN") else None
        smd_pad_count = sum(pad.GetAttribute() == p.PAD_ATTRIB_SMD and bool(pad.GetNumber()) for pad in fp.Pads())
        checks = {
            "x": abs(x - part["x"]) <= 0.00001,
            "y": abs(y - part["y"]) <= 0.00001,
            "angle": abs((angle - part["angle"] + 180) % 360 - 180) <= 0.00001,
            "side": side == part.get("side", "Top"),
            "value": fp.GetValue() == part["value"],
            "footprint": footprint == part["footprint"],
            "mpn": mpn == part["mpn"],
            "contains_numbered_smd_pads": smd_pad_count > 0,
        }
        for key, passed in checks.items():
            if not passed: errors.append(f"{ref}: PCB/manifest {key} mismatch")
        component_audit.append({"reference": ref, "checks": checks, "pcb_mpn": mpn,
                                "manifest_mpn": part["mpn"], "numbered_smd_pads": smd_pad_count})
        rows.append({"Reference": ref, "Value": fp.GetValue(), "MPN": mpn or "",
                     "X_mm_from_left": f"{x:.6f}", "Y_mm_from_top": f"{y:.6f}",
                     "Side": side, "KiCad_angle_deg_CCW": f"{angle:.6f}",
                     "Footprint": footprint, "DNP": "yes" if part.get("dnp") else "no"})

    edges = [item for item in board.GetDrawings() if item.GetLayer() == p.Edge_Cuts]
    points = [point for edge in edges for point in (edge.GetStart(), edge.GetEnd())]
    min_xy = [min(p.ToMM(point.x) for point in points), min(p.ToMM(point.y) for point in points)]
    if any(abs(v - expected) > 0.00001 for v, expected in zip(min_xy, ORIGIN_MM)):
        errors.append(f"Edge.Cuts origin is {min_xy}, expected {ORIGIN_MM}")
    if board.GetCopperLayerCount() != 2: errors.append("Board does not have two copper layers")
    result = {"status": "FAIL" if errors else "PASS", "errors": errors,
              "smt_count": len(rows), "smt_references": [row["Reference"] for row in rows],
              "excluded_tht_and_mechanical_references": sorted(set(parts) - {row["Reference"] for row in rows}, key=natural),
              "component_audit": component_audit}
    if errors:
        (work / "worker_audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        raise SystemExit("Assembly export input audit failed: " + "; ".join(errors))
    with (work / "assembly_positions.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader(); writer.writerows(rows)

    result.update(annotate_copy(board, fps, p))
    result["removed_native_fab_texts"] = removed_fab_texts
    result["retained_native_polarity_texts"] = retained_polarity_texts
    plot_board = work / "assembly_plot.kicad_pcb"
    p.SaveBoard(str(plot_board), board)
    # PAGE_INFO is not exposed by KiCad 10's pcbnew Python bindings. Change only
    # the page declaration in the disposable native plot copy.
    text = plot_board.read_text(encoding="utf-8")
    text, count = re.subn(r'\(paper\s+"[^"]+"(?:\s+portrait)?\)', '(paper "A3")', text, count=1)
    if count != 1: raise RuntimeError("Could not set isolated assembly drawing to A3")
    plot_board.write_text(text, encoding="utf-8")
    (work / "assembly_plot.kicad_pro").write_text("{}\n", encoding="utf-8")
    (work / "worker_audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def export(board_dir):
    # Import before any work to fail clearly when the system rendering Python is
    # unavailable. KiCad Python is used only in the isolated worker subprocess.
    import pymupdf

    board_dir = Path(board_dir).resolve()
    source_names = [PROJECT + ".kicad_pcb", PROJECT + ".kicad_pro", "design.json"]
    source_bytes = {name: (board_dir / name).read_bytes() for name in source_names}
    before = {name: sha_bytes(data) for name, data in source_bytes.items()}
    audit_path = board_dir / "assembly_export_audit.json"
    try:
        with tempfile.TemporaryDirectory(prefix="simcircle_rev_b_assembly_") as temp:
            work = Path(temp)
            for name, data in source_bytes.items(): (work / name).write_bytes(data)
            result = subprocess.run([str(KICAD_BIN / "python.exe"), str(Path(__file__).resolve()),
                                     "--native-worker", str(work)], capture_output=True, text=True,
                                    timeout=120)
            if result.returncode:
                details = (work / "worker_audit.json").read_text() if (work / "worker_audit.json").exists() else ""
                raise RuntimeError(result.stdout + result.stderr + details)
            worker = json.loads((work / "worker_audit.json").read_text(encoding="utf-8"))
            pdf_path = work / "assembly_top.pdf"
            command = [str(KICAD_BIN / "kicad-cli.exe"), "pcb", "export", "pdf",
                       "--layers", "F.Fab,Edge.Cuts", "--mode-single", "--black-and-white",
                       "--exclude-value", "--scale", "3.5",
                       "--no-property-popups", "--output", str(pdf_path), str(work / "assembly_plot.kicad_pcb")]
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=120)
            with pymupdf.open(pdf_path) as doc:
                if len(doc) != 1: raise RuntimeError(f"Expected one assembly drawing page; found {len(doc)}")
                page = doc[0]
                # A3 landscape at 150 dpi provides a readable standalone image.
                page.get_pixmap(matrix=pymupdf.Matrix(150 / 72, 150 / 72), alpha=False).save(work / "assembly_top.png")
                worker["drawing_page_size_pt"] = list(page.rect)
            after = {name: sha(board_dir / name) for name in source_names}
            if before != after:
                raise RuntimeError("Source board/project/manifest changed during assembly export; rerun on the final snapshot")
            generated = ["assembly_positions.csv", "assembly_top.pdf", "assembly_top.png"]
            for name in generated: shutil.copy2(work / name, board_dir / name)
            audit = {**worker, "source_sha256": before,
                     "source_files_unchanged": True,
                     "output_sha256": {name: sha(board_dir / name) for name in generated},
                     "coordinate_convention": {
                         "units": "mm", "origin": "Top-left Edge.Cuts centerline corner",
                         "origin_absolute_kicad_mm": list(ORIGIN_MM),
                         "x_axis": "right", "y_axis": "down", "view": "component side / top",
                         "position": "KiCad footprint anchor, not geometric pad centroid",
                         "angle": "KiCad footprint CCW degrees, normalized modulo 360",
                         "side": "Top for every selected component; no mirroring applied"},
                     "classification": "74 SMT references; includes J2 plated retention slots and IC thermal vias. Excludes seven remote-wire TH connectors and four mounting holes.",
                     "native_plot_command": command[:command.index("--output")],
                     "limitations": ["Assembler must verify its footprint library zero orientation/pad 1; KiCad angle is not a machine-vendor rotation transform.",
                                     "Placement audit does not replace PCB DRC, electrical validation or assembly process qualification."]}
            audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
            convention = (
                "SimCircle Rev B assembly positions\n"
                "=================================\n"
                "assembly_positions.csv contains 74 SMT references, including USB-C J2 and ICs with thermal vias.\n"
                "Seven through-hole remote-wire connectors and four mounting holes are excluded from SMT placement.\n"
                "X/Y are millimeters from the TOP-LEFT Edge.Cuts corner, absolute KiCad (100.000000,100.000000) mm.\n"
                "X increases RIGHT. Y increases DOWN. These are footprint-anchor coordinates, not pad centroids.\n"
                "Side is TOP; this is the component-side view. No mirroring or bottom-side rotation conversion is used.\n"
                "KiCad_angle_deg_CCW is the native footprint rotation, normalized to [0,360).\n"
                "The assembler must verify its library zero orientation and pin-1 alignment using the drawing.\n"
                "MPNs, values, footprint IDs, positions, rotations and sides were checked against both design.json and the actual board.\n"
                "The PDF/PNG are generated by native KiCad from an isolated copy with every reference made visible on F.Fab.\n"
                "The production board and project were not modified; source and output SHA256 hashes are in assembly_export_audit.json.\n"
                "Drawing print scale is 3.5:1 on A3; do not use the drawing as a fabrication master.\n"
            )
            (board_dir / "assembly_conventions.txt").write_text(convention, encoding="utf-8")
            # Include the accompanying instructions in the same integrity record.
            audit["output_sha256"]["assembly_conventions.txt"] = sha(board_dir / "assembly_conventions.txt")
            audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"status": audit["status"], "smt_count": audit["smt_count"],
                              "drawing_reference_count": audit["drawing_reference_count"],
                              "source_files_unchanged": True, "outputs": list(audit["output_sha256"])}, indent=2))
    except Exception as exc:
        audit_path.write_text(json.dumps({"status": "FAIL", "source_sha256": before,
                                         "error": str(exc)}, indent=2) + "\n", encoding="utf-8")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board-dir", type=Path, default=DEFAULT_BOARD_DIR)
    parser.add_argument("--native-worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.native_worker:
        native_worker(args.native_worker)
    else:
        export(args.board_dir)
