"""Check fabrication exports independently against the saved KiCad PCB.

Run with KiCad's bundled Python after Gerber, Excellon and IPC-D-356 export.
This checker supports circular drills, G85 oval slots, SMD/NPTH/PTH IPC nodes,
duplicate pad numbers, paste-only pads and a straight closed outline. It
fails on unsupported geometry instead of silently omitting it. It does not
replace an electrical audit, native DRC, or the fabricator's CAM review.
"""
from collections import Counter, defaultdict
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import pcbnew as p


HERE = Path(__file__).resolve().parent
BOARD = HERE / "simcircle_rev_b.kicad_pcb"
EXPORTS = HERE / "gerbers"
REPORT = HERE / "fabrication_audit.json"
ERRORS = []


def check(condition, message):
    if not condition:
        ERRORS.append(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mm(value):
    return round(p.ToMM(value), 6)


def point(value):
    return (mm(value.x), mm(value.y))


def segment(a, b):
    return tuple(sorted((tuple(a), tuple(b))))


def compare_counters(expected, actual, label):
    missing = expected - actual
    extra = actual - expected
    check(not missing and not extra,
          f"{label}: missing={dict(missing)}, extra={dict(extra)}")


def expected_drills(board):
    hits = Counter()
    for pad in board.GetPads():
        drill = pad.GetDrillSize()
        if not drill.x and not drill.y:
            continue
        plated = pad.GetAttribute() == p.PAD_ATTRIB_PTH
        check(pad.GetAttribute() in (p.PAD_ATTRIB_PTH, p.PAD_ATTRIB_NPTH),
              "Unsupported drilled pad attribute")
        # The native Excellon writer multiplies integer IU by 1/IU_PER_MM,
        # then formats 3 decimals. Division/pre-rounding can flip a .0005-mm
        # floating-point tie by one micron. Preserve that conversion order.
        xy = tuple(v * (1.0 / p.FromMM(1)) for v in (pad.GetPosition().x, pad.GetPosition().y))
        width, height = mm(drill.x), mm(drill.y)
        if width == height:
            start = end = xy
        else:
            check(pad.GetDrillShape() == p.PAD_DRILL_SHAPE_OBLONG,
                  'Noncircular drill must be an oblong slot')
            dx, dy = (max(0, width-height)/2, max(0, height-width)/2)
            angle = math.radians(-pad.GetOrientationDegrees())
            rx = dx*math.cos(angle) - dy*math.sin(angle)
            ry = dx*math.sin(angle) + dy*math.cos(angle)
            start, end = (xy[0]-rx, xy[1]-ry), (xy[0]+rx, xy[1]+ry)
        hits[drill_key(plated, min(width, height), start, end)] += 1
    for track in board.GetTracks():
        if track.Type() != p.PCB_VIA_T:
            continue
        check(track.GetViaType() == p.VIATYPE_THROUGH, "Unsupported blind/buried via")
        xy = tuple(v * (1.0 / p.FromMM(1)) for v in (track.GetPosition().x, track.GetPosition().y))
        hits[drill_key(True, mm(track.GetDrillValue()), xy, xy)] += 1
    return hits


def drill_key(plated, diameter, start, end):
    endpoints = sorted(tuple(round(v, 3) for v in xy) for xy in (start, end))
    return (plated, round(diameter, 3), *endpoints[0], *endpoints[1])


def read_excellon(path):
    data = path.read_text(encoding="utf-8")
    check("METRIC" in data, f"{path.name}: expected metric Excellon")
    check("decimal" in data.lower(), f"{path.name}: expected decimal Excellon format")
    check("G90" in data, f"{path.name}: expected absolute coordinates")
    function = re.search(r"TF.FileFunction,([^\r\n*]+)", data)
    check(function is not None, f"{path.name}: missing drill FileFunction")
    function = function.group(1) if function else "UNKNOWN"
    if function.startswith("NonPlated,"):
        plated = False
    elif function.startswith("Plated,"):
        plated = True
    else:
        raise ValueError(f"{path.name}: unsupported drill function {function}")
    sizes = {}
    selected = None
    x = y = None
    hits = Counter()
    for line in data.splitlines():
        line = line.strip()
        definition = re.fullmatch(r"T(\d+)C([\d.]+)", line)
        if definition:
            sizes[int(definition[1])] = float(definition[2])
            continue
        selection = re.fullmatch(r"T(\d+)", line)
        if selection:
            selected = int(selection[1])
            continue
        if 'G85' in line:
            match = re.fullmatch(r'X([+-]?[\d.]+)Y([+-]?[\d.]+)G85X([+-]?[\d.]+)Y([+-]?[\d.]+)', line)
            if not match or selected not in sizes:
                raise ValueError(f'{path.name}: invalid G85 slot {line}')
            x1, y1, x, y = map(float, match.groups())
            hits[drill_key(plated, sizes[selected], (x1, -y1), (x, -y))] += 1
            continue
        if line.startswith(("G00", "G01", "G02", "G03")):
            raise ValueError(f"{path.name}: unsupported routed drill command {line}")
        if line.startswith(("X", "Y")):
            match = re.fullmatch(r"(?:X([+-]?[\d.]+))?(?:Y([+-]?[\d.]+))?", line)
            if not match:
                raise ValueError(f"{path.name}: unsupported drill coordinate {line}")
            if match[1] is not None:
                x = float(match[1])
            if match[2] is not None:
                y = float(match[2])
            if x is None or y is None or selected not in sizes:
                raise ValueError(f"{path.name}: incomplete drill state")
            # KiCad PCB Y increases down; Gerber/Excellon Y increases up.
            hits[drill_key(plated, sizes[selected], (x, -y), (x, -y))] += 1
        elif line and not (line.startswith(';') or line in ('M48','FMAT,2','METRIC','%','G90','G05','M30')):
            raise ValueError(f'{path.name}: unsupported Excellon command {line}')
    return hits, {"file": path.name, "function": function, "tools_mm": sizes,
                  "holes_and_slots": sum(hits.values()),
                  "slots": sum(n for k,n in hits.items() if k[2:4] != k[4:6])}


def read_profile(path):
    data = path.read_text(encoding="utf-8")
    check("%MOMM*%" in data, "Profile Gerber must use millimeters")
    fmt = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", data)
    if not fmt or fmt[2] != fmt[4]:
        raise ValueError("Unsupported profile Gerber coordinate format")
    scale = 10 ** int(fmt[2])
    check("G02*" not in data and "G03*" not in data,
          "Profile contains unsupported circular interpolation")
    current = None
    segments = Counter()
    for line in data.splitlines():
        for command in line.split("*"):
            if not command.startswith(("X", "Y")):
                continue
            match = re.fullmatch(r"(?:X([+-]?\d+))?(?:Y([+-]?\d+))?D0([12])", command)
            if not match:
                raise ValueError(f"Unsupported profile coordinate: {command}")
            x = int(match[1]) / scale if match[1] else current[0]
            y = -int(match[2]) / scale if match[2] else current[1]
            target = (round(x, 6), round(y, 6))
            if match[3] == "1":
                if current is None:
                    raise ValueError("Profile draws without starting coordinate")
                segments[segment(current, target)] += 1
            current = target
    return segments


def read_ipc_aliases(lines, board_net_names):
    """Read KiCad/IPC-D-356A NNAME fields without guessing truncated names.

    KiCad 10.0.7 writes alias in columns 9-13 and the full, case-preserved
    name beginning at column 15. Only exact complete PCB names are accepted;
    a truncated 58-character tail cannot silently identify a longer net.
    """
    aliases = {}
    names = set()
    reserved = {name.upper() for name in board_net_names} | {'N/C'}
    for line in lines:
        if not re.match(r'^P\s+NNAME', line):
            continue
        match = re.fullmatch(r'P  NNAME([!-~]{1,5}) * ([!-~]{1,58}) *', line)
        if not match:
            raise ValueError(f'Malformed IPC NNAME declaration: {line}')
        alias, full_name = match.groups()
        if alias in aliases:
            raise ValueError(f'Duplicate IPC NNAME alias: {alias}')
        if full_name in names:
            raise ValueError(f'Duplicate IPC NNAME target: {full_name}')
        if alias != alias.upper() or alias in reserved:
            raise ValueError(f'IPC NNAME alias shadows a PCB/reserved net: {alias}')
        if full_name not in board_net_names:
            raise ValueError(f'IPC NNAME target is not an exact PCB net name: {full_name}')
        aliases[alias] = full_name
        names.add(full_name)
    return aliases


def read_ipc(path, board):
    """Check all test records, including vias and unplated mounting holes.

    IPC-D-356 CUST 0 units are 0.0001 inch, hence 0.00254 mm. Board
    positions and drills are independently quantized to that output precision.
    """
    lines = [line.rstrip(' ') for line in path.read_text(encoding="utf-8").splitlines()]
    check("P  UNITS CUST 0" in lines, "Expected inch IPC-D-356 units")
    check(any(re.fullmatch(r'P  CODE +00', line) for line in lines), "Expected ASCII IPC-D-356 code page")
    check(bool(lines) and lines[-1] == "999", "Missing IPC-D-356 end record")
    quantum = 0.00254
    board_net_names = {pad.GetNetname() for pad in board.GetPads() if pad.GetNetname()}
    board_net_names.update(track.GetNetname() for track in board.GetTracks() if track.GetNetname())
    aliases = read_ipc_aliases(lines, board_net_names)
    direct_names = defaultdict(set)
    for name in board_net_names:
        if len(name) <= 14 and re.fullmatch(r'[!-~]+', name):
            direct_names[name.upper()].add(name)
    used_aliases = set()

    def resolve_net(token):
        if token in aliases:
            used_aliases.add(token)
            return aliases[token]
        if token == 'N/C':
            return token
        candidates = direct_names.get(token, set())
        if len(candidates) != 1:
            raise ValueError(f'Unresolved or ambiguous IPC net token (missing NNAME): {token}')
        return next(iter(candidates))

    def quantize(value):
        magnitude = math.floor(abs(value) / quantum + 0.5)
        return -magnitude if value < 0 else magnitude

    actual = Counter()
    nets = Counter()
    pattern = re.compile(
        r"^(317|327|367)(.{14})   (.{6})(.{5})([ M])(?:(D)(\d{4})([PU])|      )"
        r"A(\d{2})X([+-]\d{6})Y([+-]\d{6})X(\d{4})Y(\d{4})R(\d{3}) ?S([0-3])$")
    for line in lines:
        if line.startswith(("P ", "C ")) or line == "999":
            continue
        match = pattern.fullmatch(line)
        if not match:
            raise ValueError(f"Unsupported IPC-D-356 record: {line}")
        code, net, ref, pin, midpoint, drill_marker, drill, plating, access, x, y, *_ = match.groups()
        net, ref, pin = net.strip(), ref.strip(), pin.strip().removeprefix("-")
        net = resolve_net(net)
        check((code == '327') == (drill_marker is None), 'IPC SMD drill field mismatch')
        check((code == "367") == (plating == "U"), "IPC record type/plating mismatch")
        key = (net, ref, pin, int(x), -int(y), int(drill or 0), plating == "P", midpoint == "M", code, int(access))
        actual[key] += 1
        nets[net] += 1

    expected = Counter()
    skipped = 0
    for pad in board.GetPads():
        if not any(pad.IsOnLayer(layer) for layer in (p.F_Cu, p.B_Cu)):
            check(not pad.GetNetCode(), 'Non-copper paste/mask pad has an assigned net')
            skipped += 1
            continue
        xy = point(pad.GetPosition())
        plated = pad.GetAttribute() == p.PAD_ATTRIB_PTH
        drilled = bool(pad.GetDrillSize().x or pad.GetDrillSize().y)
        code = '317' if plated else ('367' if drilled else '327')
        access = 0 if drilled else (1 if pad.IsOnLayer(p.F_Cu) else 2)
        if not drilled:
            check(pad.IsOnLayer(p.F_Cu) != pad.IsOnLayer(p.B_Cu),
                  'Unsupported undrilled pad on both copper sides')
        check(len(pad.GetParentFootprint().GetReference()) <= 6 and len(pad.GetNumber()) <= 4,
              'IPC reference or pin field would be truncated')
        expected[(pad.GetNetname() or "N/C", pad.GetParentFootprint().GetReference(),
                  pad.GetNumber(), quantize(xy[0]), quantize(xy[1]),
                  quantize(mm(min(pad.GetDrillSize().x, pad.GetDrillSize().y))), plated, False,
                  code, access)] += 1
    for via in board.GetTracks():
        if via.Type() != p.PCB_VIA_T:
            continue
        xy = point(via.GetPosition())
        expected[(via.GetNetname() or "N/C", "VIA", "", quantize(xy[0]), quantize(xy[1]),
                  quantize(mm(via.GetDrillValue())), True, True, "317", 0)] += 1
    compare_counters(expected, actual, "IPC node/net/position/drill comparison")
    check(used_aliases == set(aliases), f'Unused IPC NNAME aliases: {sorted(set(aliases)-used_aliases)}')
    singleton_nc = {name for name in board_net_names if name.startswith('unconnected-(')}
    expected_nets = Counter()
    for key, count in expected.items():
        expected_nets[key[0]] += count
    check(all(expected_nets[name] == 1 and nets[name] == 1 for name in singleton_nc),
          'Named unconnected PCB nets must remain distinct single-record IPC nets')
    return {"file": path.name, "expected_records": sum(expected.values()),
            "exported_records": sum(actual.values()), "coordinate_resolution_mm": quantum,
            "non_copper_pads_excluded": skipped,
            "nname_aliases": dict(sorted(aliases.items())), "nname_alias_count": len(aliases),
            "singleton_nc_net_count": len(singleton_nc),
            "net_record_counts": dict(sorted(nets.items()))}


def main():
    global BOARD, EXPORTS, REPORT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', type=Path, default=BOARD)
    parser.add_argument('--exports', type=Path, default=EXPORTS)
    parser.add_argument('--report', type=Path, default=REPORT)
    args = parser.parse_args()
    BOARD, EXPORTS, REPORT = args.board, args.exports, args.report
    board = p.LoadBoard(str(BOARD))
    check(board.GetCopperLayerCount() == 2, "Board copper count is not two")
    check(mm(board.GetDesignSettings().GetBoardThickness()) == 1.6,
          "Board thickness is not 1.6 mm")
    check(EXPORTS.is_dir(), "Fabrication export directory is absent")
    result = {"board": BOARD.name, "board_sha256": sha(BOARD),
              "checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "kicad_version": p.Version(), "scope":
              "Saved-board comparison of drill hits, X2 layer functions, outline geometry and IPC nodes"}
    files = list(EXPORTS.iterdir()) if EXPORTS.is_dir() else []
    drills = sorted(f for f in files if f.suffix.lower() == ".drl")
    check(len(drills) == 2, "Expected separate plated and nonplated Excellon files")
    actual = Counter()
    result["drills"] = []
    for path in drills:
        hits, metadata = read_excellon(path)
        actual.update(hits)
        result["drills"].append(metadata)
    expected = expected_drills(board)
    compare_counters(expected, actual, "Excellon hole comparison")
    result["drill_counts"] = {"expected": sum(expected.values()), "exported": sum(actual.values()),
                              "plated": sum(n for k, n in actual.items() if k[0]),
                              "nonplated": sum(n for k, n in actual.items() if not k[0]),
                              "slots": sum(n for k,n in actual.items() if k[2:4] != k[4:6])}
    functions = defaultdict(list)
    for path in files:
        if not re.fullmatch(r"\.g(?:br|tl|bl|ts|bs|to|bo|m\d+|ko|tp|bp|\d+)", path.suffix.lower()):
            continue
        data = path.read_text(encoding="utf-8")
        match = re.search(r"%TF.FileFunction,([^*]+)\*%", data)
        check(match is not None, f"{path.name}: missing Gerber X2 FileFunction")
        if match:
            functions[match[1]].append(path)
    required = {"Copper,L1,Top", "Copper,L2,Bot", "Soldermask,Top", "Soldermask,Bot",
                "Legend,Top", "Legend,Bot", "Paste,Top", "Paste,Bot", "Profile,NP"}
    check(set(functions) == required, f"Gerber functions differ: {sorted(functions)}")
    check(all(len(paths) == 1 for paths in functions.values()), "Duplicate Gerber layer functions")
    result["gerber_layers"] = {k: [x.name for x in v] for k, v in functions.items()}
    expected_edges = Counter()
    for edge in board.GetDrawings():
        if edge.GetLayer() != p.Edge_Cuts:
            continue
        check(edge.GetShape() == p.SHAPE_T_SEGMENT, "Unsupported non-straight board edge")
        expected_edges[segment(point(edge.GetStart()), point(edge.GetEnd()))] += 1
    if "Profile,NP" in functions:
        outline = read_profile(functions["Profile,NP"][0])
        compare_counters(expected_edges, outline, "Gerber profile segments")
        degree = Counter(v for (a, b), count in outline.items() for v in (a, b) for _ in range(count))
        check(degree and all(n == 2 for n in degree.values()), "Profile is not a closed outline")
        adjacency = defaultdict(set)
        for (a, b) in outline:
            adjacency[a].add(b)
            adjacency[b].add(a)
        visited, pending = set(), list(degree)[:1]
        while pending:
            v = pending.pop()
            if v not in visited:
                visited.add(v)
                pending.extend(adjacency[v] - visited)
        check(len(visited) == len(degree), 'Profile contains disconnected outlines')
        xs, ys = [v[0] for v in degree], [v[1] for v in degree]
        dimensions = [round(max(xs) - min(xs), 6), round(max(ys) - min(ys), 6)]
        result["outline"] = {"dimensions_mm": dimensions, "segments": sum(outline.values()),
                             "closed": all(n == 2 for n in degree.values())}
    ipc_files = [f for f in files if f.suffix.lower() in (".ipc", ".d356", ".net")]
    check(len(ipc_files) == 1, "Expected exactly one IPC-D-356 netlist")
    if len(ipc_files) == 1:
        result["ipc"] = read_ipc(ipc_files[0], board)
    result["export_sha256"] = {x.name: sha(x) for x in files if x.is_file()}
    result["errors"] = ERRORS
    result["passed"] = not ERRORS
    REPORT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": not ERRORS, "errors": ERRORS, "report": str(REPORT)}, indent=2))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        ERRORS.append(f"Audit failed: {type(exc).__name__}: {exc}")
        REPORT.write_text(json.dumps({"passed": False, "errors": ERRORS}, indent=2) + "\n", encoding="utf-8")
        raise
