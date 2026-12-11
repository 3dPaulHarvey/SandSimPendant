"""Build an editable, breadboard-only Fritzing project from layout.json.

Uses original SVG artwork and the documented Fritzing XML/archive format.
Validation checks XML/SVG references, reciprocal connections, placement geometry,
and the serialized electrical graph against the layout's expected netlist.
It does not claim that the file has been opened in the Fritzing application.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import json
import math
import re
import zipfile
from xml.etree import ElementTree as ET


SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
VERSION = "1.0.3"


def number(value):
    return f"{float(value):.6f}".rstrip("0").rstrip(".") or "0"


def xml_bytes(root):
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def safe_name(value):
    return re.sub(r"[^A-Za-z0-9_-]", "_", value)


class UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, node):
        self.parent.setdefault(node, node)
        if self.parent[node] != node:
            self.parent[node] = self.find(self.parent[node])
        return self.parent[node]

    def union(self, first, second):
        self.parent[self.find(first)] = self.find(second)


def normalize_svg(source, part, layer):
    root = ET.fromstring(source)
    if root.tag != f"{{{SVG_NS}}}svg":
        raise ValueError(f"{part['id']}: SVG namespace missing")
    ids = [node.get("id") for node in root.iter() if node.get("id")]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{part['id']}: duplicate SVG IDs")
    for name in part["ports"]:
        for identifier in (f"connector_{name}", f"terminal_{name}"):
            if identifier not in ids:
                raise ValueError(f"{part['id']}: missing SVG ID {identifier}")
    root.set("width", f"{part['width'] / 90:.9f}in")
    root.set("height", f"{part['height'] / 90:.9f}in")
    root.set("viewBox", f"0 0 {number(part['width'])} {number(part['height'])}")
    # Put all graphics under the precise layer ID that the FZP requests.
    for node in root.iter():
        if node is not root and node.get("id") == layer:
            node.set("id", f"source_{layer}")
    children = list(root)
    for child in children:
        root.remove(child)
    group = ET.SubElement(root, f"{{{SVG_NS}}}g", {"id": layer})
    group.extend(children)
    return xml_bytes(root)


def make_part_definition(part, module_id, basename, layer):
    root = ET.Element("module", {"moduleId": module_id, "fritzingVersion": VERSION})
    for tag, value in (
        ("version", "1"), ("author", "SimCircle / Codex"),
        ("title", part.get("label", part["id"])), ("label", part["id"]),
        ("date", "2026-12-04"),
        ("description", "Original connection-layout part for the LP0701 latch. "
         "Breadboard view only; no manufacturing PCB footprint or simulation model."),
    ):
        ET.SubElement(root, tag).text = value
    props = ET.SubElement(root, "properties")
    family = "Breadboard" if part["kind"] == "breadboard" else "SimCircle latch " + part["kind"]
    ET.SubElement(props, "property", {"name": "family"}).text = family
    ET.SubElement(props, "property", {"name": "part number"}).text = part.get("label", part["id"])
    views = ET.SubElement(root, "views")
    for view, image, current_layer in (
        ("iconView", f"icon/{basename}.svg", "icon"),
        ("breadboardView", f"breadboard/{basename}.svg", layer),
    ):
        layers = ET.SubElement(ET.SubElement(views, view), "layers", {"image": image})
        ET.SubElement(layers, "layer", {"layerId": current_layer})
    connectors = ET.SubElement(root, "connectors")
    for name, port in part["ports"].items():
        connector = ET.SubElement(connectors, "connector", {
            "id": f"connector_{name}", "name": port.get("label", name),
            "type": "female" if part["kind"] == "breadboard" else "male",
        })
        ET.SubElement(connector, "description").text = port.get("label", name)
        view = ET.SubElement(ET.SubElement(connector, "views"), "breadboardView")
        ET.SubElement(view, "p", {
            "layer": layer, "svgId": f"connector_{name}",
            "terminalId": f"terminal_{name}",
        })
    if part.get("buses"):
        buses = ET.SubElement(root, "buses")
        for index, bus in enumerate(part["buses"]):
            element = ET.SubElement(buses, "bus", {"id": f"bus_{index}"})
            for name in bus:
                if name not in part["ports"]:
                    raise ValueError(f"{part['id']}: unknown bus port {name}")
                ET.SubElement(element, "nodeMember", {"connectorId": f"connector_{name}"})
    return root


def build(plan_path, output_path):
    base = plan_path.parent
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    native = base / "native"
    native.mkdir(exist_ok=True)
    parts = {part["id"]: part for part in plan["parts"]}
    if len(parts) != len(plan["parts"]):
        raise ValueError("Duplicate part IDs")
    models = {name: str(100 + i) for i, name in enumerate(parts)}
    layers = {name: "breadboardbreadboard" if part["kind"] == "breadboard" else "breadboard"
              for name, part in parts.items()}
    modules, assets, connections = {}, {}, defaultdict(set)
    hole_uses = defaultdict(list)

    def endpoint(part_id, port_name):
        if part_id not in parts or port_name not in parts[part_id]["ports"]:
            raise ValueError(f"Unknown endpoint {part_id}.{port_name}")
        return (models[part_id], f"connector_{port_name}", layers[part_id])

    def world(part_id, port_name):
        part, port = parts[part_id], parts[part_id]["ports"][port_name]
        return (part["x"] + port["x"], part["y"] + port["y"])

    def connect(first, second):
        connections[first].add(second)
        connections[second].add(first)

    for part_id, part in parts.items():
        basename = "simcircle_latch_" + safe_name(part_id)
        module_id = "SimCircleLatch_" + safe_name(part_id) + "_20261204_v1"
        if part["kind"] == "breadboard":
            module_id += "BreadboardModuleID"
        modules[part_id] = module_id
        fzp = make_part_definition(part, module_id, basename, layers[part_id])
        assets[f"part.{basename}.fzp"] = xml_bytes(fzp)
        source = (base / part["asset"]).read_bytes()
        assets[f"svg.breadboard.{basename}.svg"] = normalize_svg(source, part, layers[part_id])
        assets[f"svg.icon.{basename}.svg"] = normalize_svg(source, part, "icon")
        for port_name, board_port in part.get("placements", {}).items():
            board_id, hole = (board_port if isinstance(board_port, list) else ("BB1", board_port))
            if math.dist(world(part_id, port_name), world(board_id, hole)) > 0.015:
                raise ValueError(f"{part_id}.{port_name}: placement does not align with {board_id}.{hole}")
            hole_uses[(board_id, hole)].append(f"{part_id}.{port_name}")
            connect(endpoint(part_id, port_name), endpoint(board_id, hole))

    wire_instances = []
    next_wire = 1000
    for wire in plan["wires"]:
        for side in ("from", "to"):
            part_id, port_name = wire[side]
            if parts[part_id]["kind"] == "breadboard":
                hole_uses[(part_id, port_name)].append(f"{wire['id']}.{side}")
        points = [tuple(point) for point in wire["points"]]
        if math.dist(points[0], world(*wire["from"])) > 0.015:
            raise ValueError(f"{wire['id']}: start does not meet endpoint")
        if math.dist(points[-1], world(*wire["to"])) > 0.015:
            raise ValueError(f"{wire['id']}: end does not meet endpoint")
        previous = endpoint(*wire["from"])
        for index, (start, end) in enumerate(zip(points, points[1:])):
            if math.dist(start, end) < 0.001:
                continue
            model = str(next_wire)
            next_wire += 1
            first, second = (model, "connector0", "breadboardWire"), (model, "connector1", "breadboardWire")
            connect(previous, first)
            wire_instances.append({"model": model, "title": f"{wire['id']}.{index + 1}",
                                   "start": start, "end": end, "color": wire["color"]})
            previous = second
        connect(previous, endpoint(*wire["to"]))

    conflicts = {f"{part}.{hole}": uses for (part, hole), uses in hole_uses.items() if len(uses) > 1}
    if conflicts:
        raise ValueError(f"More than one lead/jumper in a breadboard hole: {conflicts}")

    sketch = ET.Element("module", {"fritzingVersion": VERSION, "icon": ".png"})
    view_settings = ET.SubElement(sketch, "views")
    for name in ("breadboardView", "schematicView", "pcbView"):
        ET.SubElement(view_settings, "view", {"name": name, "backgroundColor": "#ffffff",
                      "gridSize": "0.1in", "showGrid": "0", "alignToGrid": "1", "viewFromBelow": "0"})
    instances = ET.SubElement(sketch, "instances")

    def add_connector_links(view, model, connector_ids, layer):
        element = ET.SubElement(view, "connectors")
        for connector_id in connector_ids:
            targets = connections.get((model, connector_id, layer), set())
            if not targets:
                continue
            connector = ET.SubElement(element, "connector", {"connectorId": connector_id, "layer": layer})
            ET.SubElement(connector, "geometry", {"x": "0", "y": "0"})
            connects = ET.SubElement(connector, "connects")
            for target_model, target_id, target_layer in sorted(targets):
                ET.SubElement(connects, "connect", {"connectorId": target_id, "modelIndex": target_model, "layer": target_layer})

    for part_id, part in parts.items():
        basename = "simcircle_latch_" + safe_name(part_id)
        instance = ET.SubElement(instances, "instance", {
            "moduleIdRef": modules[part_id], "modelIndex": models[part_id], "path": basename + ".fzp",
        })
        ET.SubElement(instance, "title").text = part_id
        view = ET.SubElement(ET.SubElement(instance, "views"), "breadboardView", {"layer": layers[part_id]})
        ET.SubElement(view, "geometry", {"z": "1" if part["kind"] == "breadboard" else "2",
                      "x": number(part["x"]), "y": number(part["y"])})
        ET.SubElement(view, "titleGeometry", {"visible": "false", "x": number(part["x"]), "y": number(part["y"]),
                      "z": "4", "xOffset": "0", "yOffset": "0", "textColor": "#000000", "fontSize": "5"})
        add_connector_links(view, models[part_id], [f"connector_{name}" for name in part["ports"]], layers[part_id])

    for wire in wire_instances:
        instance = ET.SubElement(instances, "instance", {"moduleIdRef": "WireModuleID", "modelIndex": wire["model"], "path": "wire.fzp"})
        ET.SubElement(instance, "title").text = wire["title"]
        view = ET.SubElement(ET.SubElement(instance, "views"), "breadboardView", {"layer": "breadboardWire"})
        x, y = wire["start"]
        end_x, end_y = wire["end"]
        ET.SubElement(view, "geometry", {"z": "3", "x": number(x), "y": number(y), "x1": "0", "y1": "0",
                      "x2": number(end_x - x), "y2": number(end_y - y), "wireFlags": "64"})
        ET.SubElement(view, "wireExtras", {"mils": "14", "color": wire["color"], "opacity": "1", "banded": "0"})
        add_connector_links(view, wire["model"], ["connector0", "connector1"], "breadboardWire")

    sketch_data = xml_bytes(sketch)
    assets["momentary-latch.fz"] = sketch_data
    for name, data in assets.items():
        (native / name).write_bytes(data)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in assets.items():
            archive.writestr(name, data)
    report = validate(output_path, plan, models)
    report["occupied_breadboard_holes"] = len(hole_uses)
    report["verified"].append("one lead or jumper per occupied breadboard hole")
    (base / "native-validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def validate(archive_path, plan, models):
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None, "ZIP CRC failure"
        roots = {name: ET.fromstring(archive.read(name)) for name in archive.namelist() if name.endswith((".fz", ".fzp", ".svg"))}
        definitions = {root.get("moduleId"): root for name, root in roots.items() if name.endswith(".fzp")}
        for definition in definitions.values():
            for view in definition.findall("./views/*"):
                image = view.find("layers").get("image")
                svg = roots["svg." + image.replace("/", ".")]
                ids = {node.get("id") for node in svg.iter()}
                for layer in view.findall("./layers/layer"):
                    assert layer.get("layerId") in ids, "Missing requested SVG layer"
                for connector in definition.findall("./connectors/connector"):
                    for mapping in connector.findall(f"./views/{view.tag}/p"):
                        assert mapping.get("svgId") in ids, "Unknown SVG connector"
                        assert mapping.get("terminalId") in ids, "Unknown SVG terminal"

        sketch = roots["momentary-latch.fz"]
        instances = {node.get("modelIndex"): node for node in sketch.findall("./instances/instance")}
        assert len(instances) == len(sketch.findall("./instances/instance")), "Duplicate instance modelIndex"
        known, adjacency, graph = set(), defaultdict(set), UnionFind()
        for model, instance in instances.items():
            module_id = instance.get("moduleIdRef")
            if module_id == "WireModuleID":
                names = ["connector0", "connector1"]
                graph.union((model, names[0]), (model, names[1]))
            else:
                definition = definitions[module_id]
                names = [node.get("id") for node in definition.findall("./connectors/connector")]
                for bus in definition.findall("./buses/bus"):
                    members = [node.get("connectorId") for node in bus.findall("nodeMember")]
                    for member in members[1:]:
                        graph.union((model, members[0]), (model, member))
            for name in names:
                known.add((model, name))
            for connector in instance.findall("./views/breadboardView/connectors/connector"):
                node = (model, connector.get("connectorId"))
                for link in connector.findall("./connects/connect"):
                    target = (link.get("modelIndex"), link.get("connectorId"))
                    adjacency[node].add(target)
                    graph.union(node, target)
        for node, targets in adjacency.items():
            assert node in known, f"Unknown connector {node}"
            for target in targets:
                assert target in known, f"Unknown connection target {target}"
                assert node in adjacency[target], f"Connection not reciprocal: {node} -> {target}"

        net_roots, result_nets = {}, {}
        expected_nodes = set()
        for name, endpoints in plan["expected_nets"].items():
            nodes = [(models[part_id], f"connector_{port}") for part_id, port in endpoints]
            assert nodes and all(node in known for node in nodes), f"Unknown expected endpoint in {name}"
            roots_for_net = {graph.find(node) for node in nodes}
            assert len(roots_for_net) == 1, f"Open net: {name}"
            root = next(iter(roots_for_net))
            assert root not in net_roots, f"Shorted nets: {name} and {net_roots.get(root)}"
            net_roots[root] = name
            expected_nodes.update(nodes)
            result_nets[name] = [f"{part_id}.{port}" for part_id, port in endpoints]
        for part in plan["parts"]:
            if part["kind"] == "breadboard":
                continue
            for port_name in part["ports"]:
                node = (models[part["id"]], f"connector_{port_name}")
                if graph.find(node) in net_roots:
                    assert node in expected_nodes, f"Unexpected component terminal connected: {part['id']}.{port_name}"
        return {
            "status": "PASS", "file": archive_path.name,
            "parts": len(definitions), "wire_segments": sum(node.get("moduleIdRef") == "WireModuleID" for node in instances.values()),
            "verified": ["ZIP CRC", "XML well-formed", "SVG layer/connector references", "placement/endpoint geometry",
                         "reciprocal connector references", "expected nets connected and mutually isolated"],
            "nets": result_nets,
            "limitations": ["Not opened in Fritzing; application not installed", "Breadboard view only; no PCB footprint or simulation validation"],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--layout", type=Path, default=Path(__file__).with_name("layout.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.layout.with_name("momentary-latch.fzz")
    print(json.dumps(build(args.layout.resolve(), output.resolve()), indent=2))
