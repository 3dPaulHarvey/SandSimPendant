"""Synchronize KiCad schematic metadata on a NEW board copy, preserving copper.

Run with KiCad Python. Input and output must be different paths. The 58 active
nets are checked, never reassigned. Only 37 explicit NC terminals receive their
exact singleton net names from the native schematic XML export. No tracks,
vias, zones, pads, footprint positions or physical layer geometry are changed.
"""
from pathlib import Path
import argparse
from decimal import Decimal
import hashlib
import json
import re
import tempfile
import xml.etree.ElementTree as ET

import pcbnew as p

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESIGN = ROOT / "hardware/pcb/simcircle_rev_b"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse(text):
    root, stack = [], []
    current = root
    for token in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text):
        if token == "(":
            new = []; current.append(new); stack.append(current); current = new
        elif token == ")":
            current = stack.pop()
        else:
            current.append(json.loads(token) if token.startswith('"') else token)
    if stack: raise ValueError("Unbalanced native board S-expression")
    return root[0]


def canonical(node):
    if isinstance(node, list): return [canonical(x) for x in node]
    if re.fullmatch(r"[-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?", node):
        value = Decimal(node)
        return str(value.normalize()) if value else "0"
    return node


def geometry_fingerprint(data):
    """Hash all routed copper, zones, pads, board outline and footprint artwork.

    Custom fields, BOM/position flags, NC net names and pin-function metadata are
    excluded deliberately. Physical pad attributes and numbered-pad geometry
    remain included, including all custom copper primitives and plated holes.
    """
    board = parse(data.decode("utf-8"))
    records = []
    for item in board:
        if not isinstance(item, list) or not item: continue
        kind = item[0]
        if kind in {"segment", "arc", "via", "zone", "gr_line", "gr_arc", "gr_circle", "gr_poly", "gr_rect"}:
            records.append(item)
        elif kind == "footprint":
            ref = next(x[2] for x in item if isinstance(x, list) and x[:2] == ["property", "Reference"])
            geometry = ["footprint", ref]
            for node in item:
                if not isinstance(node, list) or not node: continue
                if node[0] == "pad":
                    geometry.append([x for x in node if not (isinstance(x, list) and x and x[0] in {"net", "pinfunction", "pintype"})])
                elif node[0] in {"at", "layer", "fp_line", "fp_arc", "fp_circle", "fp_rect", "fp_poly", "zone"}:
                    geometry.append(node)
            records.append(geometry)
    encoded = sorted(json.dumps(canonical(record), sort_keys=True, separators=(",", ":")) for record in records)
    return digest("\n".join(encoded).encode("utf-8"))


def is_feature(part):
    return part["block"] == "MECHANICAL" or part["footprint"].startswith("SimCircle_RevB:WirePads_")


def normalize(input_path, output_path, design_dir):
    source, destination = Path(input_path).resolve(), Path(output_path).resolve()
    design_dir = Path(design_dir).resolve()
    if source == destination: raise ValueError("Input/output must differ; normalization never edits its input")
    source_data = source.read_bytes()
    initial_geometry = geometry_fingerprint(source_data)
    manifest_path, netlist_path = design_dir / "design.json", design_dir / "simcircle_rev_b.net"
    design = json.loads(manifest_path.read_text(encoding="utf-8"))
    parts = {x["ref"]: x for x in design["parts"]}
    paths = json.loads((design_dir / "schematic_paths.json").read_text(encoding="utf-8"))
    xml = ET.parse(netlist_path).getroot()
    components = {x.attrib["ref"]: x for x in xml.findall("./components/comp")}
    pin_net, pin_metadata, nc_names = {}, {}, set()
    for net in xml.findall("./nets/net"):
        name = net.attrib["name"]
        nodes = net.findall("node")
        if name.startswith("unconnected-"):
            if len(nodes) != 1: raise ValueError(f"NC net is not a singleton: {name}")
            nc_names.add(name)
        for node in nodes:
            key = (node.attrib["ref"], node.attrib["pin"])
            if key[0].startswith("#"): continue
            if key in pin_net: raise ValueError(f"Duplicate native schematic node: {key}")
            pin_net[key] = name
            pin_metadata[key] = node.attrib
    active_names = {name for name in pin_net.values() if name not in nc_names}
    if active_names != set(design["nets"]): raise ValueError("Native active net names differ from manifest")
    expected_nc = {(ref, no) for ref, part in parts.items() for no, net in part["pins"].items() if net is None}
    xml_nc = {key for key, net in pin_net.items() if net in nc_names}
    if expected_nc != xml_nc: raise ValueError("Native NC pin set differs from manifest")
    if set(parts) != set(components): raise ValueError("Native schematic reference set differs from manifest")

    with tempfile.TemporaryDirectory(prefix="simcircle_metadata_normalize_") as temp:
        snapshot = Path(temp) / "input.kicad_pcb"
        snapshot.write_bytes(source_data)
        board = p.LoadBoard(str(snapshot))
        fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
        if set(fps) != set(parts): raise ValueError("PCB reference set differs from manifest")
        nets = {net.GetNetname(): net for net in board.GetNetsByNetcode().values()}
        changes = []
        for ref, part in parts.items():
            fp, comp = fps[ref], components[ref]
            fpid = fp.GetFPID()
            actual_id = f"{fpid.GetLibNickname()}:{fpid.GetLibItemName()}"
            if fp.GetValue() != part["value"] or actual_id != part["footprint"]:
                raise ValueError(f"{ref}: value/footprint discrepancy is outside metadata normalization scope")
            if comp.findtext("value") != part["value"] or comp.findtext("footprint") != part["footprint"]:
                raise ValueError(f"{ref}: schematic value/footprint differs from manifest")
            fields = {f.attrib["name"]: f.text or "" for f in comp.findall("./fields/field")}
            if fields.get("MPN", "") != part["mpn"] or fields.get("Block", "") != part["block"]:
                raise ValueError(f"{ref}: schematic MPN/Block differs from manifest")
            for key in ["MPN", "Block", "Datasheet", "Description"]:
                wanted = fields.get(key, "")
                existing = fp.GetFieldText(key) if fp.HasField(key) else None
                if existing != wanted:
                    changes.append({"reference": ref, "field": key, "before": existing, "after": wanted})
                fp.SetField(key, wanted)
                fp.GetField(key).SetVisible(False)
            exclude = is_feature(part)
            schematic_excluded = any(x.attrib.get("name") == "exclude_from_bom" for x in comp.findall("property"))
            if schematic_excluded != exclude: raise ValueError(f"{ref}: schematic BOM exclusion does not match board-feature classification")
            flags = p.FP_EXCLUDE_FROM_BOM | p.FP_EXCLUDE_FROM_POS_FILES
            attributes = fp.GetAttributes()
            fp.SetAttributes(attributes | flags if exclude else attributes & ~flags)
            if fp.GetAttributes() != attributes:
                changes.append({"reference": ref, "field": "BOM/positions flags", "before": attributes, "after": fp.GetAttributes()})
            expected_path = paths["symbols"][ref]["path"]
            if fp.GetPath().AsString() != expected_path:
                raise ValueError(f"{ref}: schematic UUID path mismatch; resolve before normalization")
            for pad in fp.Pads():
                no = pad.GetNumber()
                if not no: continue
                if no not in part["pins"]: raise ValueError(f"{ref}.{no}: unexpected physical terminal")
                key = (ref, no)
                wanted = pin_net[key]
                if part["pins"][no] is None:
                    if wanted not in nc_names: raise ValueError(f"{ref}.{no}: missing exact native NC net")
                    if pad.GetNetname() not in {"", wanted}: raise ValueError(f"{ref}.{no}: NC pad is connected to another net")
                    if wanted not in nets:
                        item = p.NETINFO_ITEM(board, wanted); board.Add(item); nets[wanted] = item
                    if pad.GetNetname() != wanted:
                        changes.append({"reference": ref, "pin": no, "field": "NC net", "before": pad.GetNetname(), "after": wanted})
                    pad.SetNet(nets[wanted])
                elif pad.GetNetname() != wanted or wanted != part["pins"][no]:
                    raise ValueError(f"{ref}.{no}: active net discrepancy; normalization will not reconnect copper")
                pad.SetPinFunction(pin_metadata[key].get("pinfunction", ""))
                pad.SetPinType(pin_metadata[key].get("pintype", "passive"))
        for item in list(board.GetTracks()) + list(board.Zones()):
            if item.GetNetname() in nc_names:
                raise ValueError("An NC net has tracks, vias or a zone")
        temporary_output = Path(temp) / "normalized.kicad_pcb"
        p.SaveBoard(str(temporary_output), board)
        output_data = temporary_output.read_bytes()
    final_geometry = geometry_fingerprint(output_data)
    if initial_geometry != final_geometry: raise RuntimeError("Physical geometry changed during metadata normalization")
    if source.read_bytes() != source_data: raise RuntimeError("Input candidate changed while normalization ran")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(output_data)
    audit = {"status": "PASS", "input": str(source), "output": str(destination),
             "input_sha256": digest(source_data), "output_sha256": digest(output_data),
             "design_sha256": digest(manifest_path.read_bytes()), "netlist_sha256": digest(netlist_path.read_bytes()),
             "physical_geometry_sha256_before": initial_geometry, "physical_geometry_sha256_after": final_geometry,
             "geometry_unchanged": True, "source_unchanged": True, "active_net_count": len(active_names),
             "nc_singleton_net_count": len(nc_names), "feature_count_excluded_from_bom_and_positions": sum(is_feature(x) for x in parts.values()),
             "changes": changes}
    destination.with_suffix(".normalization_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: audit[k] for k in ["status", "output", "geometry_unchanged", "source_unchanged", "active_net_count", "nc_singleton_net_count"]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--design-dir", type=Path, default=DEFAULT_DESIGN)
    args = parser.parse_args()
    normalize(args.input, args.output, args.design_dir)
