"""Route ordinary LCD-mate signals in an explicit private scratch directory.

Run with normal Python. Native KiCad workers use its bundled Python. Source PCB,
project and libraries are never modified. Power, clock and USB nets are excluded
from automatic routing; finish those critical connections in the supplied seed.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "hardware/pcb/simcircle_lcd_mate"
OWNED = ROOT / "tmp/lcd_mate_routing/router"
KPY = Path("C:/Program Files/KiCad/10.0/bin/python.exe")
CLI = KPY.with_name("kicad-cli.exe")
ROUTER = ROOT / "tmp/freerouting_tool/freerouting-cli.exe"
SPEC = ROOT / "tmp/simcircle_mating_board/placements.json"
POWER = {"BAT_POS", "CELL_N", "FET_MID", "FET_COMMON", "SENSE_IN", "SENSE_MID",
         "SYS_RAW", "SYS_SW", "VBUS", "3V3", "RF_3V3", "VDD_SPI"}
CRITICAL = {"USB_DM", "USB_DP", "USB_DM_MCU", "USB_DP_MCU", "XTAL_N", "XTAL_P",
            "XTAL_P_MCU", "XTAL_LOAD", "SW1", "SW2", "SW_L1", "SW_L2", "DCDC_L1", "DCDC_L2"}
SUPPORT = {"VINA", "PROT_VDD"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def copper_key(t, p):
    if t.Type() == p.PCB_VIA_T:
        return ("via", t.GetNetname(), t.GetPosition().x, t.GetPosition().y,
                t.GetWidth(p.F_Cu), t.GetDrillValue(), int(t.TopLayer()), int(t.BottomLayer()))
    ends = sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])
    if t.Type() == p.PCB_ARC_T:
        return ("arc", t.GetNetname(), int(t.GetLayer()), t.GetWidth(),
                *ends[0], *ends[1], t.GetMid().x, t.GetMid().y)
    return ("track", t.GetNetname(), int(t.GetLayer()), t.GetWidth(), *ends[0], *ends[1])


def footprint_key(board):
    result = []
    for f in board.GetFootprints():
        pads = []
        for q in f.Pads():
            pads.append((q.GetNumber(), q.GetNetname(), q.GetPosition().x, q.GetPosition().y,
                         q.GetSize().x, q.GetSize().y, q.GetDrillSize().x, q.GetDrillSize().y,
                         int(q.GetAttribute()), int(q.GetShape()), q.GetOrientationDegrees(),
                         str(q.GetLayerSet().FmtBin())))
        result.append((f.GetReference(), f.GetValue(), f.GetFPIDAsString(), f.GetPath().AsString(),
                       f.GetFieldText("MPN"), bool(f.IsDNP()), bool(f.IsExcludedFromBOM()),
                       f.GetPosition().x, f.GetPosition().y, f.GetOrientationDegrees(),
                       bool(f.IsFlipped()), sorted(pads)))
    return sorted(result)


def zone_key(zone):
    o = zone.Outline()
    rings = []
    for i in range(o.OutlineCount()):
        c = o.COutline(i)
        rings.append([[c.CPoint(j).x, c.CPoint(j).y] for j in range(c.PointCount())])
    return [zone.GetZoneName(), zone.GetNetname(), str(zone.GetLayerSet().FmtBin()),
            zone.GetIsRuleArea(), rings]


def sexpressions(text):
    """Parse DSN while retaining each atom's original spelling/quoting."""
    text = text.replace('(string_quote ")', '(string_quote __DSN_QUOTE__)')
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text)
    stack = [[]]
    for token in tokens:
        if token == "(":
            child = []
            stack[-1].append(child)
            stack.append(child)
        elif token == ")":
            if len(stack) == 1:
                raise ValueError("Unbalanced DSN close parenthesis")
            stack.pop()
        else:
            stack[-1].append(token)
    if len(stack) != 1:
        raise ValueError("Unbalanced DSN open parenthesis")
    return stack[0]


def emit(node):
    if isinstance(node, str):
        return '"' if node == '__DSN_QUOTE__' else node
    return "(" + " ".join(emit(x) for x in node) + ")"


def update_dsn(path, metadata):
    tree = sexpressions(path.with_name("raw.dsn").read_text(encoding="utf-8"))
    pcb = tree[0]
    structure = next(x for x in pcb if isinstance(x, list) and x[0] == "structure")
    network = next(x for x in pcb if isinstance(x, list) and x[0] == "network")
    guards = 0
    # Specctra window polygons are supported by Freerouting's Shape.readAreaScope.
    # Keep native quiet regions intact, but remove DSN-only false obstacles at
    # fixed legal vias. The occupied copper plus its ordinary clearance leaves
    # no space for a new signal inside these subtractions.
    sys.path.insert(0,str(ROOT/'tmp/revc36_models/_validator_deps'))
    from shapely.geometry import Point, Polygon
    library = next(x for x in pcb if isinstance(x, list) and x[0] == 'library')
    diameters={}
    for stack in library:
        if not isinstance(stack,list) or stack[0]!='padstack':continue
        circles=[s[1] for s in stack if isinstance(s,list) and s[0]=='shape'
                 and isinstance(s[1],list) and s[1][0]=='circle']
        if circles:diameters[stack[1]]=max(float(s[2]) for s in circles)
    wiring=next(x for x in pcb if isinstance(x,list) and x[0]=='wiring')
    fixed_vias=[]
    for item in wiring:
        if not isinstance(item,list) or item[0]!='via' or ['type','fix'] not in item:continue
        net=next(s[1].strip('"') for s in item if isinstance(s,list) and s[0]=='net')
        fixed_vias.append((net,float(item[2]),float(item[3]),diameters[item[1]]))
    carving=[];via_guards=[]
    def shape(layer,ring):
        return ['polygon',layer,'0',*[format(float(c),'.6f') for point in list(ring.coords)[:-1] for c in point]]
    for item in list(structure):
        if isinstance(item, list) and item and item[0] == "keepout":
            # KiCad generic keepouts enclosing pads can be dropped by the router.
            # Explicit wire/via forms preserve the intended obstruction.
            shape_item=next(s for s in item if isinstance(s,list) and s[0]=='polygon')
            coords=[float(s) for s in shape_item[3:]]
            original=Polygon(list(zip(coords[::2],coords[1::2])))
            cut=original;accepted=[]
            for net,x,y,diameter in fixed_vias:
                centre=Point(x,y)
                # Positive buffer makes physical-circle testing conservative.
                copper=centre.buffer(diameter/2+0.1,resolution=32)
                halo=centre.buffer(diameter/2+129,resolution=32)
                if not original.intersects(halo):continue
                if net!='GND' and original.intersects(copper):continue
                cut=cut.difference(halo)
                accepted.append({'net':net,'x_um':x,'y_um':y,'diameter_um':diameter,
                                 'reason':'fixed ground via' if net=='GND' else 'fixed via copper outside quiet region'})
            pieces=list(cut.geoms) if cut.geom_type=='MultiPolygon' else [cut]
            index=structure.index(item);wire_guards=[]
            for piece in pieces:
                assert piece.geom_type=='Polygon' and not piece.is_empty and piece.is_valid
                tail=[shape(shape_item[1],piece.exterior)]
                tail.extend([['window',shape(shape_item[1],ring)] for ring in piece.interiors])
                wire_guards.append(['wire_keepout',item[1],*tail])
                via_guards.append(['via_keepout',item[1],*tail])
            structure[index:index+1]=wire_guards
            if accepted:carving.append({'guard_index':guards,'fixed_vias':accepted,'pieces':len(pieces)})
            guards += 1
    structure.extend(via_guards)
    via_name = '"Via[0-1]_450:200_um"'
    library = next(x for x in pcb if isinstance(x, list) and x[0] == "library")
    if not any(isinstance(x, list) and x[:2] == ["padstack", via_name] for x in library):
        library.append(["padstack", via_name,
                        ["shape", ["circle", "F.Cu", "450", "0", "0"]],
                        ["shape", ["circle", "B.Cu", "450", "0", "0"]],
                        ["attach", "off"]])
    via = next(x for x in structure if isinstance(x, list) and x[0] == "via")
    if via_name not in via:
        via.append(via_name)
    nets = [x[1] for x in network if isinstance(x, list) and x[0] == "net"]
    network[:] = [x for x in network if not (isinstance(x, list) and x[0] == "class")]
    grouped = {"ordinary_signals": [], "protected_power": [], "protected_highspeed": [], "protected_support": [], "ground": [], "unused": []}
    for net in nets:
        name = net.strip('"')
        cls = ("ground" if name == "GND" else "protected_power" if name in POWER else
               "protected_highspeed" if name in CRITICAL else "protected_support" if name in SUPPORT else
               "unused" if name.startswith("unconnected-") else "ordinary_signals")
        grouped[cls].append(net)
    widths = {"ordinary_signals": 150, "protected_power": 600, "protected_highspeed": 180,
              "protected_support":180, "ground": 300, "unused": 180}
    for cls, members in grouped.items():
        if members:
            network.append(["class", cls, *members, ["circuit", ["use_via", via_name]],
                            ["rule", ["width", str(widths[cls])], ["clearance", "127"]]])
    path.write_text("\n".join(emit(x) for x in tree) + "\n", encoding="utf-8")
    metadata.update(dsn_wire_and_via_keepout_pairs=guards,
                    dsn_legal_fixed_via_guard_carvings=carving,
                    dsn_classes={k: [x.strip('"') for x in v] for k, v in grouped.items()},
                    dsn_class_widths_um=widths, dsn_sha256=digest(path))


def native_prepare(work, spec_path):
    import pcbnew as p
    b = p.LoadBoard(str(work / "source.kicad_pcb"))
    b.BuildConnectivity()
    original = footprint_key(b)
    for t in b.GetTracks():
        if t.GetNetname() in POWER | CRITICAL | SUPPORT:
            t.SetLocked(True)
    locked = [copper_key(t, p) for t in b.GetTracks() if t.IsLocked()]
    original_zones = [zone_key(z) for z in b.Zones()]
    for f in b.GetFootprints():
        f.SetLocked(True)
    outline = p.SHAPE_POLY_SET()
    if not b.GetBoardPolygonOutlines(outline, False):
        raise ValueError("Native board outline is not closed")
    if outline.OutlineCount() != 1:
        raise ValueError("Expected exactly one outer PCB outline")
    for layer, label in [(p.F_Cu, "F"), (p.B_Cu, "B")]:
        existing_ground = [z for z in b.Zones() if not z.GetIsRuleArea()
                           and z.GetNetname() == "GND" and z.IsOnLayer(layer)]
        if len(existing_ground) > 1:
            raise ValueError("Resolve duplicate seed ground zones before routing")
        new_zone = not existing_ground
        z = p.ZONE(b) if new_zone else existing_ground[0]
        if new_zone:
            z.SetLayer(layer)
        if new_zone:
            z.SetZoneName("LCD_MATE_GND_" + label)
        z.SetNet(b.FindNet("GND"))
        z.SetAssignedPriority(0)
        z.SetLocalClearance(p.FromMM(.127))
        z.SetMinThickness(p.FromMM(.15))
        z.SetPadConnection(p.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(p.FromMM(.20))
        z.SetThermalReliefSpokeWidth(p.FromMM(.25))
        z.SetIslandRemovalMode(p.ISLAND_REMOVAL_MODE_ALWAYS)
        if new_zone:
            z.Outline().Append(outline)
            b.Add(z)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    existing = {z.GetZoneName(): z for z in b.Zones() if z.GetIsRuleArea()}
    quiet = []
    for item in spec["quiet_reserves"]:
        name = item["name"]
        if item["side"] != "F":
            raise ValueError("LCD-mate quiet reference copper is expected on F.Cu")
        if name in existing:
            z = existing[name]
        else:
            z = p.ZONE(b)
            z.SetLayer(p.F_Cu)
            z.SetZoneName(name)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(False)  # Existing thermal/ground vias are permitted.
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetDoNotAllowZoneFills(False)
            x0, y0, x1, y1 = item["box"]
            o = z.Outline()
            o.NewOutline()
            for x, y in [(x0,y0), (x1,y0), (x1,y1), (x0,y1)]:
                o.Append(p.FromMM(x+100), p.FromMM(y+100))
            b.Add(z)
        quiet.append(zone_key(z))
    b.BuildConnectivity()
    p.ZONE_FILLER(b).Fill(b.Zones())
    p.SaveBoard(str(work / "input.kicad_pcb"), b)
    metadata = json.loads((work / "provenance.json").read_text())
    metadata.update(footprints=original, locked_copper=locked, original_zones=original_zones,
                    quiet_regions=quiet, seed_tracks_and_vias=len(list(b.GetTracks())),
                    policy="Protect critical seed copper; F.Cu quiet guards allow GND fills and existing ground vias. New ordinary vias cannot enter quiet guards.")
    # Export-only restriction: no new vias in quiet reference regions, while the
    # native saved project retains its explicit existing GND thermal vias.
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
            z.SetDoNotAllowVias(True)
    if not p.ExportSpecctraDSN(b, str(work / "raw.dsn")):
        raise RuntimeError("Native Specctra DSN export failed")
    save(work / "provenance.json", metadata)
    print(json.dumps({"prepared": str(work), "locked_copper": len(locked), "quiet_guards": len(quiet)}))


def native_import(work):
    import pcbnew as p
    b = p.LoadBoard(str(work / "input.kicad_pcb"))
    b.BuildConnectivity()
    if not p.ImportSpecctraSES(b, str(work / "routed.ses")):
        raise RuntimeError("Native SES import failed")
    b.BuildConnectivity()
    p.ZONE_FILLER(b).Fill(b.Zones())
    p.SaveBoard(str(work / "routed.kicad_pcb"), b)


def native_audit(work):
    import pcbnew as p
    b = p.LoadBoard(str(work / "routed.kicad_pcb"))
    seed = p.LoadBoard(str(work / "input.kicad_pcb"))
    data = json.loads((work / "provenance.json").read_text())
    expected = Counter(tuple(x) for x in data["locked_copper"])
    actual = Counter(copper_key(t, p) for t in b.GetTracks())
    missing = expected - actual
    unchanged = footprint_key(seed) == footprint_key(b)
    old_vias = {copper_key(t, p) for t in seed.GetTracks() if t.Type() == p.PCB_VIA_T}
    pads = [pad for f in b.GetFootprints() for pad in f.Pads() if pad.GetAttribute() == p.PAD_ATTRIB_SMD]
    guards = [z for z in b.Zones() if z.GetIsRuleArea() and z.IsOnLayer(p.F_Cu) and z.GetDoNotAllowTracks()]
    errors = []
    for t in b.GetTracks():
        via = t.Type() == p.PCB_VIA_T
        key = copper_key(t, p)
        if via and key not in old_vias:
            for pad in pads:
                for layer in [p.F_Cu, p.B_Cu]:
                    if pad.IsOnLayer(layer) and pad.GetEffectivePolygon(layer).Collide(t.GetPosition(), t.GetWidth(layer)//2-1):
                        errors.append({"kind":"new_via_overlaps_SMD_land", "pad":pad.GetParentFootprint().GetReference()+"."+pad.GetNumber(), "copper":key})
        if t.GetNetname() == "GND" or (not via and t.GetLayer() != p.F_Cu):
            continue
        for z in guards:
            hit = (z.Outline().Collide(t.GetPosition(), t.GetWidth(p.F_Cu)//2-1) if via else
                   z.Outline().Collide(p.SEG(t.GetStart(), t.GetEnd()), t.GetWidth()//2-1))
            if hit:
                errors.append({"kind":"non_GND_copper_in_quiet_guard", "guard":z.GetZoneName(), "copper":key})
    original_zones = [zone_key(z) for z in b.Zones()]
    preserved_zones = all(z in original_zones for z in data["original_zones"])
    result = {"board":str(work/"routed.kicad_pcb"), "sha256":digest(work/"routed.kicad_pcb"),
              "footprint_contract_preserved":unchanged, "locked_copper_preserved":not missing,
              "missing_locked_copper":[list(k)+[v] for k,v in missing.items()],
              "original_zone_outlines_preserved":preserved_zones,
              "tracks_and_vias":sum(actual.values()), "geometry_errors":errors,
              "limits":"Native DRC, ground continuity, current capacity and USB/clock/power integrity require independent review."}
    save(work / "import_audit.json", result)
    if missing or not unchanged or not preserved_zones or errors:
        raise RuntimeError("Routing contract/geometry checks failed; inspect import_audit.json")
    print(json.dumps({k:v for k,v in result.items() if k != "missing_locked_copper"}))


def worker(kind, work, spec):
    command = [str(KPY), str(Path(__file__).resolve()), "--worker", kind, "--work", str(work), "--placement-json", str(spec)]
    subprocess.run(command, check=True)


def drc(work, stem):
    subprocess.run([str(CLI), "pcb", "drc", "--all-track-errors", "--severity-all", "--format", "json",
                    "--output", str(work/(stem+"_drc.json")), str(work/(stem+".kicad_pcb"))], check=True)
    data = json.loads((work/(stem+"_drc.json")).read_text())
    return {key:len(data.get(key,[])) for key in ["violations", "unconnected_items", "schematic_parity"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--placement-json", type=Path, default=SPEC)
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--route-only", action="store_true", help="Run router on an already prepared private work directory")
    ap.add_argument("--import-only", action="store_true")
    ap.add_argument("--worker", choices=["prepare", "import", "audit"], help=argparse.SUPPRESS)
    ap.add_argument("--max-passes", type=int, default=60)
    ap.add_argument("--timeout", default="00:05:00")
    args = ap.parse_args()
    work = args.work.resolve()
    if not work.is_relative_to(OWNED.resolve()):
        raise ValueError("Work directory must be inside " + str(OWNED))
    spec = args.placement_json.resolve()
    if args.worker:
        {"prepare":lambda:native_prepare(work,spec), "import":lambda:native_import(work),
         "audit":lambda:native_audit(work)}[args.worker]()
        return
    if args.import_only or args.route_only:
        if not (work/"provenance.json").exists():
            raise ValueError("Import requires an existing prepared work directory")
    else:
        if args.seed is None:
            raise ValueError("--seed is required")
        seed = args.seed.resolve()
        if work.exists():
            raise ValueError("Use a new, empty --work path")
        work.mkdir(parents=True)
        project = seed.with_suffix(".kicad_pro")
        if not project.exists():
            project = BASE / "simcircle_lcd_mate.kicad_pro"
        source_hashes = {str(seed):digest(seed), str(project):digest(project), str(spec):digest(spec)}
        shutil.copy2(seed, work/"source.kicad_pcb")
        for stem in ["source", "input", "routed"]:
            shutil.copy2(project, work/(stem+".kicad_pro"))
        for name in ["fp-lib-table", "SimCircle_RevB.pretty"]:
            origin = seed.parent/name
            if not origin.exists():
                origin = BASE/name
            if origin.is_dir():
                shutil.copytree(origin, work/name)
            elif origin.exists():
                shutil.copy2(origin, work/name)
        save(work/"provenance.json", {"seed":str(seed), "source_hashes":source_hashes,
                                      "placement_json":str(spec), "created_local":datetime.now().isoformat()})
        worker("prepare",work,spec)
        metadata = json.loads((work/"provenance.json").read_text())
        update_dsn(work/"input.dsn",metadata)
        save(work/"provenance.json",metadata)
        checks = drc(work,"input")
        save(work/"prepared_status.json",checks)
        if args.prepare_only:
            for path, expected in source_hashes.items():
                if digest(path) != expected:
                    raise RuntimeError("Source changed during preparation: "+path)
            print(json.dumps({"work":str(work), "stage":"prepared", "native_drc":checks}))
            return
    if not args.import_only:
        command = [str(ROUTER), "-de", str(work/"input.dsn"), "-do", str(work/"routed.ses"),
                   "--gui.enabled=false", "--usage_and_diagnostic_data.disable_analytics=true",
                   "--profile.allow_telemetry=false", "--profile.allow_contact=false",
                   "--user_data_path="+str(work/"runtime"), "--logging.file.location="+str(work/"logs"),
                   "--router.autorouter.max_passes="+str(args.max_passes),
                   "--router.autorouter.stagnation_pass_limit=12", "--router.max_threads=3",
                   "--router.optimizer.enabled=false", "--router.job_timeout="+args.timeout,
                   "--router.neck_width_um=150", "--router.autorouter.via_in_pad=false",
                   "--router.copper_to_edge_clearance_um=360",
                   "--router.autorouter.via_touching_pad=false", "--router.fanout.enabled=false",
                   "--router.autorouter.ignore_net_classes=protected_power,protected_highspeed,protected_support,unused,ground",
                   "--router.result_json="+str(work/"router_result.json")]
        save(work/"router_command.json",command)
        with (work/"router_stdout.log").open("w",encoding="utf-8") as output:
            result = subprocess.run(command, stdout=output, stderr=subprocess.STDOUT)
        if not (work/"routed.ses").exists():
            raise RuntimeError("Router did not write an SES file; exit="+str(result.returncode))
    worker("import",work,spec)
    checks = drc(work,"routed")
    # Fresh native process avoids stale SWIG handles after SES import and refill.
    worker("audit",work,spec)
    data = json.loads((work/"provenance.json").read_text())
    for path, expected in data["source_hashes"].items():
        if digest(path) != expected:
            raise RuntimeError("Source changed during routing: "+path)
    save(work/"routing_status.json", {"status":"REVIEW REQUIRED" if checks["violations"] or checks["unconnected_items"] else "NATIVE DRC CLEAN; ENGINEERING REVIEW REQUIRED",
                                      "native_drc":checks,"source_unchanged":True})
    print(json.dumps({"work":str(work),"native_drc":checks,"source_unchanged":True}))


if __name__ == "__main__":
    main()
