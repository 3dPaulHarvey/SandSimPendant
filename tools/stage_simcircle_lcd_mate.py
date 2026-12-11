"""Stage a private, unrouted LCD-mating candidate as a new KiCad project.

Normal Python orchestrates; KiCad's bundled Python performs native board work.
The source projects and user-supplied mechanical files are never modified.
"""
from pathlib import Path
import argparse
import collections
import copy
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "hardware/pcb/simcircle_36mm_remote"
NAME = "simcircle_lcd_mate"
KPY = Path("C:/Program Files/KiCad/10.0/bin/python.exe")
CLI = KPY.with_name("kicad-cli.exe")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def native_stage(out, source):
    import pcbnew as p
    generator = load_module("mate_sch_native", ROOT / "tools/build_simcircle_36mm_remote_schematic.py")
    design = json.loads((BASE / "design.json").read_text(encoding="utf-8"))
    parts = {part["ref"]: copy.deepcopy(part) for part in design["parts"]}
    with tempfile.TemporaryDirectory(prefix="simcircle_mate_native_") as tmp:
        private = Path(tmp)
        for label, src in [("base", BASE / "simcircle_36mm_remote.kicad_pcb"), ("candidate", source)]:
            d = private / label
            d.mkdir()
            shutil.copyfile(src, d / "work.kicad_pcb")
            shutil.copyfile(BASE / "simcircle_36mm_remote.kicad_pro", d / "work.kicad_pro")
        baseline = p.LoadBoard(str(private / "base/work.kicad_pcb"))
        board = p.LoadBoard(str(private / "candidate/work.kicad_pcb"))
        bf = {f.GetReference(): f for f in baseline.GetFootprints()}
        fps = {f.GetReference(): f for f in board.GetFootprints()}
        assert set(fps) == set(bf) | {"H1", "H2"}
        assert board.GetCopperLayerCount() == 2
        assert len(board.GetTracks()) == 0
        assert all(zone.GetIsRuleArea() for zone in board.Zones()), "No routed copper zones in placement sample"

        def physical_contract(f):
            return collections.Counter((pad.GetNumber(), pad.GetNetname(), int(pad.GetAttribute()),
                pad.GetSize().x, pad.GetSize().y, pad.GetDrillSize().x, pad.GetDrillSize().y,
                int(pad.GetShape())) for pad in f.Pads())

        for ref, f in fps.items():
            if ref in bf:
                assert physical_contract(f) == physical_contract(bf[ref]), ref + " pad/net/size/drill changed"
                assert f.GetFPID().GetUniStringLibId() == bf[ref].GetFPID().GetUniStringLibId(), ref + " footprint changed"
                assert f.GetValue() == bf[ref].GetValue(), ref + " value changed"
                assert f.GetFieldText("MPN") == bf[ref].GetFieldText("MPN"), ref + " MPN changed"
                if parts[ref]["assembly_kind"] in {"SMT component", "THT component"}:
                    assert f.IsFlipped(), ref + " installed component is not on rear"
            else:
                assert all(pad.GetAttribute() == p.PAD_ATTRIB_NPTH and not pad.GetNetname() for pad in f.Pads())
                parts[ref] = dict(ref=ref, value=f.GetValue(), mpn="", footprint=f.GetFPID().GetUniStringLibId(),
                    pins={}, block="MECHANICAL", dnp=False, assembly_kind="PCB feature")
                f.SetAttributes(f.GetAttributes() | p.FP_EXCLUDE_FROM_BOM | p.FP_EXCLUDE_FROM_POS_FILES)
            parts[ref].update(x=round(p.ToMM(f.GetPosition().x) - 81.5, 6),
                y=round(p.ToMM(f.GetPosition().y) - 81.5, 6),
                angle=round(f.GetOrientationDegrees() % 360, 6), side="Bottom" if f.IsFlipped() else "Top")
            f.SetPath(p.KIID_PATH("/" + generator.ROOT_UUID + "/" + generator.uid("symbol:" + ref)))
            f.SetSheetfile(NAME + ".kicad_sch")
            f.SetSheetname("Root")
        assert len([part for part in parts.values() if part["assembly_kind"] == "SMT component"]) == 69
        assert len([part for part in parts.values() if part["assembly_kind"] == "THT component"]) == 1
        assert not ({"S1", "S2", "D2", "R18"} & fps.keys())
        assert parts["D1"]["mpn"] == "BAT54GW,115"
        for ref, signal in [("J5", "GATE"), ("J6", "GAME1"), ("J7", "GAME2")]:
            assert parts[ref]["pins"] == {"1": signal, "2": "GND"}
        pad_by = lambda ref, pin: next(pad for pad in fps[ref].Pads() if pad.GetNumber() == pin)
        row = [[p.ToMM(pad_by("J3", str(i)).GetPosition().x) - 100,
                p.ToMM(pad_by("J3", str(i)).GetPosition().y) - 100] for i in range(1, 8)]
        for i, (x, y) in enumerate(row):
            assert abs(x - (-7.62 + 2.54 * i)) < 1e-5 and abs(y - 24.75) < 1e-5, "LCD mating row convention changed"
        design["parts"] = list(parts.values())
        design["project"] = NAME
        design["status"] = "UNROUTED PLACEMENT SAMPLE"
        design["placement_coordinate_system"] = {"origin_absolute_mm": [81.5, 81.5], "circle_center_absolute_mm": [100, 100],
            "x": "right in LCD front view", "y": "down in LCD front view", "component_face": "rear B.Cu"}
        design["mechanical_authority"] = "reference/lcd_mechanical_contract.json"
        design["mating_header"] = {"pitch_mm": 2.54, "pin_positions_relative_to_circle_center_mm": row,
            "position_status": "Centered row inferred from user dummy-header region; verify with physical LCD before manufacture"}
        design["notes"] = ["Inherited electrical circuit, now placed on rear of measured LCD-shaped motherboard.",
            "Header absolute position and soldered stack height are provisional; pitch2.54mm follows breadboard-fit evidence.",
            "IMU rear-face placement requires the orientation mapping recorded in README_FIRMWARE.md."]
        title = board.GetTitleBlock()
        title.SetTitle("SimCircle LCD sandwich - rear components")
        title.SetRevision("LCD MATE UNROUTED")
        title.SetComment(0, "Placement study only; header position and stack height provisional")
        board.SetTitleBlock(title)
        board.GetDesignSettings().SetAuxOrigin(p.VECTOR2I(p.FromMM(81.5), p.FromMM(81.5)))
        p.SaveBoard(str(out / (NAME + ".kicad_pcb")), board)
    write_json(out / "design.json", design)
    write_json(out / "circuit_preservation_audit.json", {
        "status": "PASS", "baseline_sha256": sha(BASE / "simcircle_36mm_remote.kicad_pcb"),
        "candidate_sha256": sha(source), "electrical_references": 80, "mechanical_holes": 2,
        "total_references": 82, "installed_SMT": 69, "installed_THT": 1,
        "all_installed_components_rear": True, "physical_pad_net_size_drill_contract_unchanged": True,
        "limitation": "Circuit preservation does not establish routing, electrical performance or physical header fit."})


def native_metadata(out):
    import pcbnew as p
    root = ET.parse(out / (NAME + ".net")).getroot()
    comps = {c.attrib["ref"]: c for c in root.findall("./components/comp")}
    pinmeta = {(n.attrib["ref"], n.attrib["pin"]): (net.attrib["name"], n.attrib)
        for net in root.findall("./nets/net") for n in net.findall("node") if not n.attrib["ref"].startswith("#")}
    normalizer = load_module("mate_normalizer", ROOT / "tools/normalize_simcircle_rev_b.py")
    with tempfile.TemporaryDirectory(prefix="mate_metadata_") as tmp:
        tmp = Path(tmp)
        for suffix in [".kicad_pcb", ".kicad_pro"]:
            shutil.copyfile(out / (NAME + suffix), tmp / (NAME + suffix))
        path = tmp / (NAME + ".kicad_pcb")
        b = p.LoadBoard(str(path))
        p.SaveBoard(str(path), b)
        before = normalizer.geometry_fingerprint(path.read_bytes())
        for f in b.GetFootprints():
            ref = f.GetReference()
            c = comps[ref]
            fields = {field.attrib["name"]: field.text or "" for field in c.findall("./fields/field")}
            for key in ["MPN", "Block", "Datasheet", "Description"]:
                f.SetField(key, fields.get(key, ""))
                f.GetField(key).SetVisible(False)
            feature = ref.startswith(("TP", "H")) or f.GetFPID().GetUniStringLibId().startswith("SimCircle_RevB:WirePads_")
            flags = p.FP_EXCLUDE_FROM_BOM | p.FP_EXCLUDE_FROM_POS_FILES
            f.SetAttributes(f.GetAttributes() | flags if feature else f.GetAttributes() & ~flags)
            for pad in f.Pads():
                if not pad.GetNumber():
                    continue
                net, meta = pinmeta[(ref, pad.GetNumber())]
                assert pad.GetNetname() == net
                pad.SetPinFunction(meta.get("pinfunction", ""))
                pad.SetPinType(meta.get("pintype", "passive"))
        p.SaveBoard(str(path), b)
        assert normalizer.geometry_fingerprint(path.read_bytes()) == before, "Metadata changed physical geometry"
        shutil.copyfile(path, out / path.name)


def stage(candidate, out):
    assert not out.exists(), "Use a new empty staging directory"
    protected = {p: sha(p) for p in [candidate, BASE / "simcircle_36mm_remote.kicad_pcb", BASE / "simcircle_36mm_remote.kicad_pro"]}
    out.mkdir(parents=True)
    for directory in ["SimCircle_RevB.pretty", "3d_models", "reference"]:
        shutil.copytree(BASE / directory, out / directory)
    shutil.copyfile(BASE / "fp-lib-table", out / "fp-lib-table")
    project = json.loads((BASE / "simcircle_36mm_remote.kicad_pro").read_text(encoding="utf-8"))
    project["meta"]["filename"] = NAME + ".kicad_pro"
    write_json(out / (NAME + ".kicad_pro"), project)
    subprocess.run([str(KPY), str(Path(__file__).resolve()), "--native", str(out), str(candidate)], check=True)
    generator = load_module("mate_generator", ROOT / "tools/build_simcircle_36mm_remote_schematic.py")
    generator.OUT = out
    generator.PROJECT = NAME
    design, schematic = generator.generate()
    text = schematic.read_text(encoding="utf-8")
    old = 'Two copper layers, 1.6 mm FR-4, 65 x 50 mm.\nU1: nine resin-filled, planarized, copper-capped EP vias (VIPPO).\nQualified stencil/reflow and prototype validation required.\nNet labels of the same name are electrically connected on this sheet.'
    new = 'Two copper layers, 1.6 mm FR-4. Measured LCD outline: 37 x 45.5 mm; lower tab 23 mm.\n69 SMT parts and USB on rear face. Three remote buttons; no status LEDs.\nLCD 7-pin row: 2.54 mm pitch; absolute position provisional from dummy model.\nUNROUTED SAMPLE. U1/U3/U4 require filled, capped thermal vias. IMU orientation needs mapping.'
    assert generator.q(old) in text
    text = text.replace(generator.q(old), generator.q(new)).replace("SimCircle Rev B - bare IC, wired functions", "SimCircle LCD Mate - rear components")
    text = text.replace("B PROTOTYPE", "MATE SAMPLE").replace("Engineering prototype; production/USB compliance not validated", "UNROUTED sample; header position and stack height provisional")
    schematic.write_text(text, encoding="utf-8")
    generator.run_checks(design, schematic)
    subprocess.run([str(KPY), str(Path(__file__).resolve()), "--metadata", str(out)], check=True)
    bom = load_module("mate_bom", ROOT / "tools/stage_simcircle_36mm_remote.py")
    bom.write_boms(out, design)
    subprocess.run([str(CLI), "pcb", "drc", "--schematic-parity", "--all-track-errors", "--severity-all", "--format", "json",
        "--output", str(out / "placement_checks.json"), str(out / (NAME + ".kicad_pcb"))], check=True)
    report = json.loads((out / "placement_checks.json").read_text(encoding="utf-8"))
    counts = {key: len(report.get(key, [])) for key in ["violations", "unconnected_items", "schematic_parity"]}
    assert not report.get("ignored_checks"), "No categories may be ignored"
    write_json(out / "stage_status.json", {"status": "UNROUTED SAMPLE", "checks": counts,
        "board_sha256": sha(out / (NAME + ".kicad_pcb")), "schematic_sha256": sha(schematic)})
    assert all(sha(p) == h for p, h in protected.items()), "Source changed"
    print(json.dumps({"output": str(out), "checks": counts}))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--native":
        native_stage(Path(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) > 1 and sys.argv[1] == "--metadata":
        native_metadata(Path(sys.argv[2]))
    else:
        ap = argparse.ArgumentParser(description=__doc__)
        ap.add_argument("--candidate", type=Path, required=True)
        ap.add_argument("--output", type=Path, required=True)
        args = ap.parse_args()
        stage(args.candidate.resolve(), args.output.resolve())
