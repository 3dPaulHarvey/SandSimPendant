"""Independent pad/net audit of the saved SimCircle PCB using KiCad pcbnew.

Run with KiCad's bundled Python. This deliberately does not import the builder
or consume its generated manifest as an electrical authority. The expected
circuit below was transcribed independently from FINAL_WIRING.md. GPIO numbers
are also checked against the actual shared/BoardConfig.h firmware constants.

This verifies intended electrical assignments, values, and board structure.
KiCad's native DRC must separately verify routed copper continuity/clearances;
neither check validates the prototype's charging behavior or operating margins.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

import pcbnew as p


HERE = Path(__file__).resolve().parent
# Repository checkout or self-contained project archive with source snapshots.
ROOT = HERE.parents[2] if len(HERE.parents) > 2 else HERE
if not (ROOT / "FINAL_WIRING.md").is_file():
    ROOT = HERE / "reference"
for required_source in (ROOT / "FINAL_WIRING.md", ROOT / "shared" / "BoardConfig.h"):
    if not required_source.is_file():
        raise FileNotFoundError(f"Required independent audit source missing: {required_source}")
BOARD = HERE / "simcircle_rev_a.kicad_pcb"
REPORT = HERE / "connection_audit.json"

# Physical PCB connector pins translate to the actual external terminal labels.
# J2 is a WIRED HARNESS, not the development board's physical header footprint.
# J4 is a four-wire harness, not a claim about GY-521's full header pin order.
HARNESS = {
    "J1": ["BAT.+", "BAT.-"],
    "J2": ["ESP.B+", "ESP.B-", "ESP.GND", "ESP.3V3", "ESP.GPIO5",
           "ESP.GPIO6", "ESP.GPIO1", "ESP.GPIO2", "ESP.GPIO8", "ESP.GPIO9",
           "ESP.GPIO7", "ESP.GPIO12", "ESP.GPIO13", "ESP.GPIO10", "ESP.GPIO11"],
    "J3": ["LCD.RST", "LCD.CS", "LCD.DC", "LCD.SDA", "LCD.SCL", "LCD.GND", "LCD.VCC"],
    "J4": ["IMU.VCC", "IMU.GND", "IMU.SCL", "IMU.SDA"],
    "J5": ["S1.1", "S1.2"],
    "J6": ["S2.1", "S2.2"],
    "J7": ["S3.1", "S3.2"],
}

# Q1 mapping is LP0701N3-G's 1=S, 2=G, 3=D. Q2/Q3 mapping is the
# owner's confirmed installed E/B/C parts, not arbitrary 2N2222 substitutes.
# BAT85 convention is 1=cathode/banded, 2=anode.
DEVICE_TERMINALS = {
    "Q1": ["Q1.S", "Q1.G", "Q1.D"],
    "Q2": ["Q2.E", "Q2.B", "Q2.C"],
    "Q3": ["Q3.E", "Q3.B", "Q3.C"],
    "D1": ["D1.K", "D1.A"],
}
EXPECTED = {
    "BAT_RAW": {"BAT.+", "Q1.S", "R1.1"},
    "BAT_SW": {"Q1.D", "ESP.B+", "LCD.VCC", "IMU.VCC"},
    "GATE": {"Q1.G", "R1.2", "R4.1", "D1.K", "S1.1"},
    "Q2_COLLECTOR": {"Q2.C", "R4.2"},
    "Q2_BASE": {"Q2.B", "R2.1", "R3.1"},
    "HOLD": {"ESP.GPIO6", "R2.2"},
    "3V3": {"ESP.3V3", "R5.1"},
    "Q3_BASE": {"Q3.B", "R5.2", "D1.A"},
    "SENSE": {"ESP.GPIO5", "Q3.C"},
    "LCD_RST": {"ESP.GPIO8", "LCD.RST"},
    "LCD_CS": {"ESP.GPIO1", "LCD.CS"},
    "LCD_DC": {"ESP.GPIO2", "LCD.DC"},
    "LCD_MOSI": {"ESP.GPIO9", "LCD.SDA"},
    "LCD_SCK": {"ESP.GPIO7", "LCD.SCL"},
    "IMU_SDA": {"ESP.GPIO12", "IMU.SDA"},
    "IMU_SCL": {"ESP.GPIO13", "IMU.SCL"},
    "GAME1": {"ESP.GPIO10", "S2.1"},
    "GAME2": {"ESP.GPIO11", "S3.1"},
    "GND": {"BAT.-", "ESP.B-", "ESP.GND", "Q2.E", "Q3.E", "R3.2",
            "S1.2", "S2.2", "S3.2", "LCD.GND", "IMU.GND"},
}
VALUES = {
    "R1": "1k", "R2": "4.7k", "R3": "100k", "R4": "470", "R5": "22k",
    "Q1": "LP0701N3-G", "Q2": "2N2222_EBC", "Q3": "2N2222_EBC", "D1": "BAT85",
    "J1": "BATTERY_1S", "J2": "ESP_WIRED_HARNESS", "J3": "LCD_WIRED_HARNESS",
    "J4": "IMU_WIRED_HARNESS", "J5": "POWER_BUTTON", "J6": "GAME1_BUTTON", "J7": "GAME2_BUTTON",
    **{f"H{i}": "M2_NPTH" for i in range(1, 5)},
}
MOUNTING_CENTERS = {"H1": (102.54, 102.54), "H2": (162.46, 102.54),
                    "H3": (102.54, 147.46), "H4": (162.46, 147.46)}
FIRMWARE = {
    "kLcdCS": 1, "kLcdDC": 2, "kLcdReset": 8, "kLcdClock": 7,
    "kLcdMosi": 9, "kI2cSda": 12, "kI2cScl": 13,
    "kButtonPrimary": 10, "kButtonSecondary": 11, "kPowerButton": 5, "kPowerHold": 6,
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mm(value):
    return round(p.ToMM(value), 6)


def point(value):
    return (mm(value.x), mm(value.y))


def main():
    failures = []

    def require(condition, message):
        if not condition:
            failures.append(message)

    original_hash = sha256(BOARD)
    b = p.LoadBoard(str(BOARD))
    require(b is not None, "KiCad failed to load the PCB")
    config = (ROOT / "shared" / "BoardConfig.h").read_text(encoding="utf-8")
    firmware_actual = {}
    for name, wanted in FIRMWARE.items():
        match = re.search(r"constexpr\s+int\s+" + name + r"\s*=\s*(\d+)\s*;", config)
        firmware_actual[name] = int(match.group(1)) if match else None
        require(firmware_actual[name] == wanted,
                f"Firmware mismatch {name}: expected {wanted}, found {firmware_actual[name]}")

    footprints = list(b.GetFootprints())
    ref_counts = Counter(fp.GetReference() for fp in footprints)
    require(set(ref_counts) == set(VALUES), f"Footprint reference set differs: {dict(ref_counts)}")
    require(all(n == 1 for n in ref_counts.values()), "Duplicate footprint reference")
    actual = defaultdict(set)
    actual_pcb_members = defaultdict(set)
    pads_report = []
    holes_report = []
    physical_keys = set()
    logical_keys = set()
    for fp in footprints:
        ref = fp.GetReference()
        require(fp.GetValue() == VALUES.get(ref), f"Value mismatch {ref}: {fp.GetValue()}")
        actual_numbers = [pad.GetNumber() for pad in fp.Pads()]
        if ref in HARNESS:
            expected_numbers = [str(i) for i in range(1, len(HARNESS[ref]) + 1)]
        elif ref in DEVICE_TERMINALS:
            expected_numbers = [str(i) for i in range(1, len(DEVICE_TERMINALS[ref]) + 1)]
        elif ref.startswith("R"):
            expected_numbers = ["1", "2"]
        else:
            expected_numbers = [""]
        require(Counter(actual_numbers) == Counter(expected_numbers),
                f"Pad number/count mismatch {ref}: {actual_numbers}")
        for pad in fp.Pads():
            number = pad.GetNumber()
            net = pad.GetNetname()
            physical = ref + "." + number
            require(physical not in physical_keys, f"Duplicate pad {physical}")
            physical_keys.add(physical)
            if ref.startswith("H"):
                require(not net, f"Mounting hole {ref} incorrectly has net {net}")
                require(pad.GetAttribute() == p.PAD_ATTRIB_NPTH, f"Mounting hole {ref} is plated")
                require(point(pad.GetDrillSize()) == (2.2, 2.2), f"Mounting hole {ref} drill is not 2.2 mm")
                require(point(pad.GetPosition()) == MOUNTING_CENTERS.get(ref),
                        f"Mounting hole {ref} center differs from the mechanical specification")
                holes_report.append({"reference": ref, "position_mm": point(pad.GetPosition()),
                                     "drill_mm": point(pad.GetDrillSize()), "plated": False})
                continue
            table = HARNESS.get(ref, DEVICE_TERMINALS.get(ref))
            if table and number.isdigit() and 1 <= int(number) <= len(table):
                terminal = table[int(number) - 1]
            else:
                terminal = physical
            require(terminal not in logical_keys, f"Duplicate logical terminal {terminal}")
            logical_keys.add(terminal)
            require(pad.GetAttribute() == p.PAD_ATTRIB_PTH, f"Electrical pad {physical} is not plated through-hole")
            require(pad.IsOnLayer(p.F_Cu) and pad.IsOnLayer(p.B_Cu), f"Electrical pad {physical} missing copper layer")
            actual[net].add(terminal)
            actual_pcb_members[net].add(physical)
            pads_report.append({"pcb_pad": physical, "external_or_device_terminal": terminal,
                                "net": net, "position_mm": point(pad.GetPosition()),
                                "drill_mm": point(pad.GetDrillSize())})

    require(set(actual) == set(EXPECTED), f"Net names differ: actual {sorted(actual)}")
    net_report = {}
    for net in sorted(set(EXPECTED) | set(actual)):
        wanted = EXPECTED.get(net, set())
        found = actual.get(net, set())
        missing, extra = sorted(wanted - found), sorted(found - wanted)
        require(not missing and not extra, f"{net}: missing {missing}, extra {extra}")
        net_report[net] = {"expected_terminals": sorted(wanted), "actual_terminals": sorted(found),
                           "actual_pcb_pads": sorted(actual_pcb_members[net]),
                           "matches": wanted == found}
    require(sum(len(v) for v in actual.values()) == 55, "Electrical terminal count must be 55")

    layer_count = b.GetCopperLayerCount()
    thickness = mm(b.GetDesignSettings().GetBoardThickness())
    require(layer_count == 2, f"Copper layer count {layer_count} is not 2")
    require(thickness == 1.6, f"Board thickness {thickness} is not 1.6 mm")
    edges = [d for d in b.GetDrawings() if d.GetLayer() == p.Edge_Cuts]
    require(len(edges) == 4, f"Expected four outline segments, got {len(edges)}")
    endpoint_counts = Counter()
    edge_report = []
    for edge in edges:
        require(isinstance(edge, p.PCB_SHAPE) and edge.GetShape() == p.SHAPE_T_SEGMENT,
                "Outline has a non-segment item")
        a, z = point(edge.GetStart()), point(edge.GetEnd())
        require(a != z, "Zero-length outline segment")
        require(a[0] == z[0] or a[1] == z[1], "Outline segment is not axis aligned")
        endpoint_counts[a] += 1
        endpoint_counts[z] += 1
        edge_report.append({"start_mm": a, "end_mm": z})
    require(len(endpoint_counts) == 4 and all(n == 2 for n in endpoint_counts.values()),
            "Outline does not have four joined corners")
    xx, yy = [v[0] for v in endpoint_counts], [v[1] for v in endpoint_counts]
    dimensions = [round(max(xx) - min(xx), 6), round(max(yy) - min(yy), 6)] if xx else []
    require(dimensions == [65.0, 50.0], f"Outline size {dimensions} differs from 65 x 50 mm")

    tracks = list(b.GetTracks())
    via_count = sum(isinstance(t, p.PCB_VIA) for t in tracks)
    for track in tracks:
        require(track.GetNetname() in EXPECTED, f"Track/via has unexpected net {track.GetNetname()}")
        if not isinstance(track, p.PCB_VIA):
            require(track.GetLayer() in (p.F_Cu, p.B_Cu), "Track on non-external copper layer")
    for zone in b.Zones():
        require(zone.GetNetname() == "GND", f"Unexpected copper zone net {zone.GetNetname()}")
        require(zone.GetLayer() in (p.F_Cu, p.B_Cu), "Zone on non-external copper layer")
    require(sha256(BOARD) == original_hash, "PCB changed during audit; rerun against a stable file")

    report = {
        "status": "PASS" if not failures else "FAIL",
        "audit_scope": "Independent saved-PCB logical pad assignments, values, firmware pins, and board structure",
        "does_not_replace": "Native KiCad DRC for copper continuity/clearances; physical circuit/charging/fit validation",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "kicad_version": p.GetBuildVersion(),
        "pcb_file": BOARD.name, "pcb_sha256": original_hash,
        "sources": {str(f.relative_to(ROOT)): sha256(f) for f in
                    (ROOT / "FINAL_WIRING.md", ROOT / "shared" / "BoardConfig.h")},
        "expected_source_note": "FINAL_WIRING.md accepted nodes and December 8 GPIO8 reset revision; older diagram JSON is not authority",
        "firmware_gpio_constants": firmware_actual,
        "copper_layers": layer_count, "board_thickness_mm": thickness,
        "outline_dimensions_mm": dimensions, "outline_segments": edge_report,
        "footprints": len(footprints), "electrical_pads": len(pads_report),
        "nets": len(actual), "track_segments": len(tracks) - via_count, "vias": via_count,
        "net_membership": net_report,
        "connector_destinations": HARNESS,
        "pad_details": sorted(pads_report, key=lambda x: x["pcb_pad"]),
        "mounting_holes": sorted(holes_report, key=lambda x: x["reference"]),
        "failures": failures,
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in
                      ("status", "nets", "electrical_pads", "footprints", "copper_layers",
                       "outline_dimensions_mm", "track_segments", "vias", "failures")}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
