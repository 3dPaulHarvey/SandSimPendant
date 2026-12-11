"""Independent Rev B pin contract + native pcbnew pad/net audit.

Run with KiCad's bundled Python. No PCB/project mutations are performed.
This checks connectivity, not the analog design, routing or manufacturing DRC.
"""
import hashlib
import json
import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pcbnew as pcb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if not (ROOT / "shared/BoardConfig.h").exists():
    ROOT = HERE / "reference"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(board_path=None, report_path=None):
    design = json.loads((HERE / "design.json").read_text(encoding="utf-8"))
    parts = {x["ref"]: x for x in design["parts"]}
    errors, checks = [], []

    def check(name, condition, detail=None):
        checks.append({"name": name, "passed": bool(condition), "detail": detail})
        if not condition:
            errors.append(name)

    # These maps were transcribed independently from the manufacturers' pin
    # tables/reference schematics and the required firmware GPIO contract.
    # They are deliberately not imported from the PCB or schematic generator.
    esp = {str(i): None for i in range(1, 58)}
    esp.update({str(k): v for k, v in {
        2: "RF_3V3", 3: "RF_3V3", 4: "EN", 5: "BOOT", 6: "LCD_CS", 7: "LCD_DC",
        8: "STRAP3", 10: "SENSE", 11: "HOLD", 12: "LCD_SCK", 13: "LCD_RST",
        14: "LCD_MOSI", 15: "GAME1", 16: "GAME2", 17: "IMU_SDA", 18: "IMU_SCL",
        19: "USB_EN1", 20: "3V3", 21: "USB_EN2", 25: "USB_DM_MCU", 26: "USB_DP_MCU",
        29: "VDD_SPI", 46: "3V3", 49: "UART_TX", 50: "UART_RX", 51: "STRAP45",
        52: "STRAP46", 53: "XTAL_N", 54: "XTAL_P", 55: "3V3", 56: "3V3", 57: "GND"
    }.items()})
    contracts = {
        "U1": esp,
        "U2": dict(zip(map(str, range(1, 15)), ["GND", None, None, None, "3V3", "GND", "GND", "3V3", None, None, None, "3V3", "IMU_SCL", "IMU_SDA"])),
        "U3": dict(zip(map(str, range(1, 18)), ["BAT_TS", "BAT_POS", "BAT_POS", "GND", "USB_EN2", "USB_EN1", None, "GND", "CHG_N", "SYS_RAW", "SYS_RAW", "ILIM", "VBUS", "TMR", None, "ISET", "GND"])),
        "U4": dict(zip(map(str, range(1, 16)), ["VINA", "GND", "3V3", "3V3", "3V3", "SW_L2", "SW_L2", "SW_L1", "SW_L1", "SYS_SW", "SYS_SW", "VINA", "VINA", None, "GND"])),
        "U5": dict(zip(map(str, range(1, 7)), ["USB_DM", "GND", "USB_DP", "USB_DP", "VBUS", "USB_DM"])),
        "U6": dict(zip(map(str, range(1, 7)), [None, "FET_COUT", "FET_DOUT", "CELL_N", "PROT_VDD", "PROT_VM"])),
        "Q1": {"1": "GATE", "2": "SYS_RAW", "3": "SYS_SW"},
        "Q2": {"1": "Q2_BASE", "2": "GND", "3": "Q2_COL"},
        "Q3": {"1": "Q3_BASE", "2": "GND", "3": "SENSE"},
        "Q4": {"1": "CELL_N", "2": "CELL_N", "3": "CELL_N", "4": "FET_DOUT", "5": "FET_MID"},
        "Q5": {"1": "SENSE_IN", "2": "SENSE_IN", "3": "SENSE_IN", "4": "FET_COUT", "5": "FET_MID"},
        "D1": {"1": "GATE", "2": "Q3_BASE"},
        "D2": {"1": "CHG_N", "2": "CHG_LED"},
        "Y1": {"1": "XTAL_LOAD", "2": "GND", "3": "XTAL_N", "4": "GND"},
        "J1": {"1": "BAT_POS", "2": "CELL_N"},
        "J2": {"A1": "GND", "A4": "VBUS", "A5": "CC1", "A6": "USB_DP", "A7": "USB_DM", "A8": None, "A9": "VBUS", "A12": "GND", "B1": "GND", "B4": "VBUS", "B5": "CC2", "B6": "USB_DP", "B7": "USB_DM", "B8": None, "B9": "VBUS", "B12": "GND", "SH": "GND"},
        "J3": dict(zip(map(str, range(1, 8)), ["LCD_RST", "LCD_CS", "LCD_DC", "LCD_MOSI", "LCD_SCK", "GND", "SYS_SW"])),
        "J4": {"1": "BAT_TS", "2": "GND"},
        "J5": {"1": "GATE", "2": "GND"},
        "J6": {"1": "GAME1", "2": "GND"},
        "J7": {"1": "GAME2", "2": "GND"},
        "J8": {"1": "UART_TX", "2": "UART_RX", "3": "GND"},
        "R21": {"1": "USB_DM_MCU", "2": "USB_DM"},
        "R22": {"1": "USB_DP_MCU", "2": "USB_DP"},
        "R23": {"1": "CC1", "2": "GND"},
        "R24": {"1": "CC2", "2": "GND"},
        "R25": {"1": "SENSE_IN", "2": "SENSE_MID"},
        "R26": {"1": "SENSE_MID", "2": "GND"},
        "R27": {"1": "FET_DOUT", "2": "CELL_N"},
        "R28": {"1": "FET_COUT", "2": "SENSE_IN"},
    }
    for ref, pins in contracts.items():
        check(ref + " independently reviewed pin contract", parts.get(ref, {}).get("pins") == pins)

    firmware = (ROOT / "shared/BoardConfig.h").read_text(encoding="utf-8")
    gpio = {"kLcdCS": 1, "kLcdDC": 2, "kLcdReset": 8, "kLcdClock": 7, "kLcdMosi": 9,
            "kI2cSda": 12, "kI2cScl": 13, "kButtonPrimary": 10, "kButtonSecondary": 11,
            "kPowerButton": 5, "kPowerHold": 6}
    for name, value in gpio.items():
        values = {int(v) for v in re.findall(r"\b" + name + r"\s*=\s*(\d+)", firmware)}
        check("Firmware " + name, values == {value}, sorted(values))

    # KiCad represents each explicit no-connect marker by a named singleton net.
    # Require the exact name exported by this schematic, never merely a prefix.
    netlist_path = HERE / "simcircle_rev_b.net"
    xml = ET.parse(netlist_path).getroot()
    nc_nets, nc_by_pin = {}, {}
    for net in xml.findall("./nets/net"):
        name = net.attrib["name"]
        if not name.startswith("unconnected-"):
            continue
        members = {node.attrib["ref"] + "." + node.attrib["pin"] for node in net.findall("node")}
        check("Schematic NC singleton " + name, len(members) == 1, sorted(members))
        nc_nets[name] = members
        for member in members:
            check("Unique schematic NC pin " + member, member not in nc_by_pin)
            nc_by_pin[member] = name
    expected_nc_pins = {ref + "." + no for ref, part in parts.items() for no, net in part["pins"].items() if net is None}
    check("Schematic NC pins exactly match manifest None pins", set(nc_by_pin) == expected_nc_pins,
          sorted(set(nc_by_pin) ^ expected_nc_pins))

    board_path = Path(board_path) if board_path else HERE / "simcircle_rev_b.kicad_pcb"
    report_path = Path(report_path) if report_path else HERE / "connection_audit.json"
    board = pcb.LoadBoard(str(board_path))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    check("PCB reference set equals manifest", set(fps) == set(parts), sorted(set(fps) ^ set(parts)))
    net_members, all_net_members = {}, {}
    pad_count = 0
    for ref, part in parts.items():
        if ref not in fps:
            continue
        pad_numbers = set()
        for pad in fps[ref].Pads():
            no, actual = pad.GetNumber(), pad.GetNetname() or None
            if not no and pad.GetAttribute() == pcb.PAD_ATTRIB_NPTH:
                check(ref + " unconnected mechanical hole", actual is None)
                if ref.startswith("H"):
                    drill = [round(pcb.ToMM(pad.GetDrillSize().x), 3), round(pcb.ToMM(pad.GetDrillSize().y), 3)]
                    check(ref + " M2 2.2 mm drill", drill == [2.2, 2.2], drill)
                continue
            if not no:  # Unnumbered paste-only stencil windows have no net.
                check(ref + " unnumbered stencil pad", actual is None)
                continue
            pad_count += 1
            pad_numbers.add(no)
            logical_pin = ref + "." + no
            expected = part["pins"].get(no)
            if expected is None:
                expected = nc_by_pin.get(logical_pin)
            check(logical_pin + " PCB net", no in part["pins"] and actual == expected,
                  {"actual": actual, "expected": expected})
            if actual:
                all_net_members.setdefault(actual, set()).add(logical_pin)
                if actual not in nc_nets:
                    net_members.setdefault(actual, set()).add(logical_pin)
        check(ref + " physical pin number set", pad_numbers == set(part["pins"]), sorted(pad_numbers ^ set(part["pins"])))
    for name, members in nc_nets.items():
        check("PCB NC net has exactly its declared logical pin: " + name,
              all_net_members.get(name, set()) == members, sorted(all_net_members.get(name, set())))
    routed_nc_items = []
    unexpected_copper_nets = []
    for item in list(board.GetTracks()) + list(board.Zones()):
        name = item.GetNetname()
        if name in nc_nets:
            routed_nc_items.append({"net": name, "kind": item.GetClass()})
        elif isinstance(item, pcb.ZONE) and item.GetIsRuleArea():
            continue  # Unassigned copper keepouts are constraints, not copper.
        elif name not in set(design["nets"]):
            unexpected_copper_nets.append({"net": name, "kind": item.GetClass()})
    check("NC singleton nets have no tracks, vias or zones", not routed_nc_items, routed_nc_items)
    check("Routed copper uses only declared active nets", not unexpected_copper_nets, unexpected_copper_nets)
    check("Exact active net set", set(net_members) == set(design["nets"]), sorted(set(net_members) ^ set(design["nets"])))
    check("Exactly two copper layers", board.GetCopperLayerCount() == 2)
    edges = [s for s in board.GetDrawings() if s.GetLayer() == pcb.Edge_Cuts]
    endpoints = [point for edge in edges for point in (edge.GetStart(), edge.GetEnd())]
    # Fabricated dimensions follow the Edge.Cuts centerline, not its display
    # stroke bounding box (which adds 0.05 mm to both displayed dimensions).
    dims = [round(pcb.ToMM(max(p.x for p in endpoints) - min(p.x for p in endpoints)), 3),
            round(pcb.ToMM(max(p.y for p in endpoints) - min(p.y for p in endpoints)), 3)]
    check("65 x 50 mm outline", dims == [65.0, 50.0], dims)
    check("1.6 mm thickness", abs(pcb.ToMM(board.GetDesignSettings().GetBoardThickness()) - 1.6) < 0.001)
    protected_return = {"U6.4", "Q4.1", "Q4.2", "Q4.3", "R27.2", "C25.2", "J1.2"}
    check("CELL_N has no bypass around protection", net_members.get("CELL_N") == protected_return, sorted(net_members.get("CELL_N", [])))
    check("VINA has only internal-feed loads", net_members.get("VINA") == {"U4.1", "U4.12", "U4.13", "C19.1"})
    check("VDD_SPI remains separate from main 3V3", net_members.get("VDD_SPI") == {"U1.29", "C8.1", "C9.1"})
    check("LNA_IN is its exact isolated schematic NC net",
          next(p for p in fps["U1"].Pads() if p.GetNumber() == "1").GetNetname() == nc_by_pin.get("U1.1"))

    result = {
        "status": "PASS" if not errors else "FAIL",
        "board_sha256": digest(board_path), "design_sha256": digest(HERE / "design.json"),
        "schematic_netlist_sha256": digest(netlist_path),
        "firmware_sha256": digest(ROOT / "shared/BoardConfig.h"),
        "part_count": len(parts), "physical_numbered_pad_count_including_repeated_EP_pads": pad_count,
        "net_count": len(net_members), "active_net_count": len(net_members), "nc_singleton_net_count": len(nc_nets),
        "native_net_count_including_nc": len(all_net_members),
        "nc_nets": {name: sorted(members) for name, members in sorted(nc_nets.items())},
        "copper_layers": board.GetCopperLayerCount(), "dimensions_mm": dims,
        "errors": errors, "checks": checks, "nets": {n: sorted(v) for n, v in sorted(net_members.items())},
        "limits": ["This verifies declared copper connectivity, not routing, analog behavior, assembly, DRC, EMC or USB compliance.", "Clock, battery protection, thermal behavior and startup require physical prototype validation."],
        "primary_sources": ["https://documentation.espressif.com/esp32-s3_datasheet_en.pdf", "https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html", "https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000451-icm-42670-p.pdf", "https://www.ti.com/lit/ds/symlink/bq24074.pdf", "https://www.ti.com/lit/ds/symlink/tps63021.pdf", "https://www.ti.com/lit/ds/symlink/bq2970.pdf"]
    }
    report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ["status", "part_count", "net_count", "copper_layers", "dimensions_mm", "errors"]}, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    main(args.board, args.output)
