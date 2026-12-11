"""Generate the remote-button, no-LED circular placement schematic.

The design manifest remains the assembly/net authority.  Symbols are embedded;
installed KiCad libraries are used only to copy standard graphical primitives.
Run with normal Python; native kicad-cli performs the actual parser/ERC/net export.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import shutil
import tempfile
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hardware/pcb/simcircle_36mm_remote"
LIB = Path("C:/Program Files/KiCad/10.0/share/kicad/symbols")
CLI = Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
NS = uuid.UUID("db148181-9b37-4f7d-9f98-7a3f6fb39cd4")
PROJECT = "simcircle_36mm_remote"
ROOT_UUID = str(uuid.uuid5(NS, "root"))
# Spread placement coordinates on A1 while retaining native symbol/font sizes.
# Global labels occupy more horizontal and vertical space than local labels.
LAYOUT_SPACING = 1.4


def layout_xy(x, y):
    return 10 + (x - 10) * LAYOUT_SPACING, 15 + (y - 15) * LAYOUT_SPACING


DATASHEETS = {
    "U1": "https://documentation.espressif.com/esp32-s3_datasheet_en.pdf",
    "U2": "https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000451-icm-42670-p.pdf",
    "U3": "https://www.ti.com/lit/ds/symlink/bq24074.pdf",
    "U4": "https://www.ti.com/lit/ds/symlink/tps63021.pdf",
    "U6": "https://www.ti.com/lit/ds/symlink/bq2970.pdf",
    "Q1": "https://www.diodes.com/datasheet/download/DMP2035U.pdf",
    "Q2": "https://assets.nexperia.com/documents/data-sheet/MMBT3904.pdf",
    "Q3": "https://assets.nexperia.com/documents/data-sheet/MMBT3904.pdf",
    "D1": "https://assets.nexperia.com/documents/data-sheet/BAT54GW.pdf",
    "Y1": "https://ecsxtal.com/store/pdf/ECX-1637B.pdf",
    "L1": "https://www.coilcraft.com/getmedia/50632d43-da1b-4cdb-8ab4-3029cab51df3/xfl4020.pdf",
}


def uid(key):
    return str(uuid.uuid5(NS, str(key)))


def q(s):
    return json.dumps(str(s), ensure_ascii=False)


def num(v):
    return f"{v:.5f}".rstrip("0").rstrip(".") or "0"


def parse(text):
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text)
    stack, root = [], []
    cur = root
    for t in tokens:
        if t == "(":
            a = []
            cur.append(a)
            stack.append(cur)
            cur = a
        elif t == ")":
            cur = stack.pop()
        else:
            cur.append(json.loads(t) if t.startswith('"') else t)
    assert not stack
    return root[0]


def child(node, key, default=None):
    return next((x for x in node if isinstance(x, list) and x and x[0] == key), default)


def children(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def block_text(text, start):
    level, quote, escape = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if quote:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                quote = False
        elif c == '"':
            quote = True
        elif c == "(":
            level += 1
        elif c == ")":
            level -= 1
            if not level:
                return text[start:i + 1]
    raise ValueError("Unbalanced symbol")


def library_symbol(lib, name):
    text = (LIB / (lib + ".kicad_sym")).read_text(encoding="utf-8")
    match = re.search(r'\(symbol\s+"' + re.escape(name) + r'"\s', text)
    if not match:
        raise ValueError(f"Missing library symbol {lib}:{name}")
    result = block_text(text, match.start())
    if child(parse(result), "extends"):
        raise ValueError(f"Use a non-derived base symbol for {name}")
    return result.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)


def symbol_pins(text):
    n = parse(text)
    pins = {}
    for unit in children(n, "symbol"):
        for pin in children(unit, "pin"):
            no = child(pin, "number")[1]
            a = child(pin, "at")
            pins[no] = dict(name=child(pin, "name")[1], kind=pin[1], x=float(a[1]), y=float(a[2]), angle=float(a[3]))
    return pins


def effects(size=1.0, justify="", hide=False):
    return f'(effects (font (size {size} {size}))' + (f' (justify {justify})' if justify else '') + (' (hide yes)' if hide else '') + ')'


def prop(name, value, x, y, hide=False, size=1.0, justify="left"):
    return f'(property {q(name)} {q(value)} (at {num(x)} {num(y)} 0) {effects(size, justify, hide)})'


def rectangle_symbol(name, pin_defs, ref="U"):
    """Every physical terminal is visible and separately numbered, including NC."""
    count = len(pin_defs)
    left_count = math.ceil(count / 2)
    rows = max(left_count, 1)
    # A wider MCU body prevents long memory-pin names colliding at the center.
    half_width = 25.4 if count > 40 else 15.24 if count > 10 else 10.16
    pitch = 2.54
    half_height = (rows + 1) * pitch / 2
    s = [f'(symbol {q("SimCircle:" + name)} (pin_names (offset 0.762)) (in_bom yes) (on_board yes)',
         prop("Reference", ref, 0, half_height + 2.54), prop("Value", name, 0, half_height + 5.08),
         f'(symbol {q(name + "_0_1")} (rectangle (start {-half_width} {half_height}) (end {half_width} {-half_height}) (stroke (width 0.254) (type default)) (fill (type background))))',
         f'(symbol {q(name + "_1_1")}']
    for i, (no, pname, kind) in enumerate(pin_defs):
        left = i < left_count
        row = i if left else i - left_count
        yy = half_height - (row + 1) * pitch
        xx = -half_width - 5.08 if left else half_width + 5.08
        ang = 0 if left else 180
        s.append(f'(pin {kind} line (at {xx} {yy} {ang}) (length 5.08) (name {q(pname)} {effects(0.9)}) (number {q(no)} {effects(0.9)}))')
    s += ["))"]
    return "\n".join(s), half_width, half_height


def pin_names(parts):
    esp = symbol_pins(library_symbol("MCU_Espressif", "ESP32-S3"))
    names = {"U1": {p: v["name"] for p, v in esp.items()}}
    power = json.loads((OUT / "reference/power_notes.json").read_text(encoding="utf-8"))
    names.update({ref: power[key]["pins"] for ref, key in [("U3", "charger"), ("U4", "regulator"), ("U6", "protection")]})
    names["U6"] = {"1": "NC", "2": "COUT", "3": "DOUT", "4": "VSS", "5": "BAT", "6": "V-"}
    names["U1"]["57"] = "EP_GND"
    names["U2"] = dict(zip(map(str, range(1, 15)), ["AP_SDO / AP_AD0", "RESV", "RESV", "INT1 / INT", "VDDIO", "GND", "FSYNC", "VDD", "INT2", "RESV", "RESV", "AP_CS", "AP_SCL / AP_SCLK", "AP_SDA / AP_SDIO / AP_SDI"]))
    names["U5"] = {"1": "I/O1", "2": "GND", "3": "I/O2", "4": "I/O2", "5": "VBUS", "6": "I/O1"}
    names["J2"] = {p: "GND" if p in ("A1", "A12", "B1", "B12") else "VBUS" if p in ("A4", "A9", "B4", "B9") else "D+" if p in ("A6", "B6") else "D-" if p in ("A7", "B7") else "SBU1" if p == "A8" else "SBU2" if p == "B8" else "SHIELD" if p in ("SH", "S1") else "CC1" if p == "A5" else "CC2" for p in next(x for x in parts if x["ref"] == "J2")["pins"]}
    names["J3"] = dict(zip(map(str, range(1, 8)), ["RST", "CS", "DC", "SDA / MOSI", "SCL / SCK", "GND", "VCC"]))
    return names


def pin_kind(ref, no, net):
    if ref == "U1":
        if no == "1": return "input"
        if no in {"28", "30", "31", "32", "33", "34", "35"}: return "passive"  # In-package memory connections, externally NC.
        if no in {"2", "3", "20", "46", "55", "56", "57"}: return "power_in"
        if no == "29": return "power_out"  # Internally supplied VDD_SPI output.
        if no in {"4", "5", "8", "50", "51", "52", "54"}: return "input"
        if no in {"49", "53"}: return "output"
        return "bidirectional"
    if ref == "U2":
        if no in {"2", "3", "10", "11"}: return "passive"  # Reserved, NC per datasheet.
        if no in {"5", "6", "8"}: return "power_in"
        if no in {"1", "7", "12", "13"}: return "input"
        return "bidirectional" if no == "14" else "output"
    if ref == "U3":
        if no in {"8", "13", "17"}: return "power_in"
        if no == "10": return "power_out"
        if no == "11": return "passive"  # Same internal OUT node as pin 10.
        if no in {"4", "5", "6"}: return "input"
        if no in {"7", "9"}: return "open_collector"
        return "passive"
    if ref == "U4":
        if no in {"1", "4"}: return "power_out"  # VINA is internally filtered VIN.
        if no == "5": return "passive"  # Same internal VOUT node as pin 4.
        if no in {"2", "10", "11", "15"}: return "power_in"
        if no in {"3", "12", "13"}: return "input"
        if no == "14": return "open_collector"
        return "passive"
    if ref == "U6":
        if no == "1": return "passive"
        if no in {"4", "5"}: return "power_in"
        if no in {"2", "3"}: return "output"
        return "input"
    return "passive"


def standard_for(part):
    r = part["ref"]
    if r.startswith("TP"): return "Connector", "TestPoint"
    if r.startswith("R"): return "Device", "R"
    if r.startswith("C"): return "Device", "C"
    if r.startswith("L"): return "Device", "L"
    if r == "D1": return "Device", "D_Schottky"
    if r == "D2": return "Device", "LED"
    if r == "Y1": return "Device", "Crystal_GND24"
    if r in {"Q2", "Q3"}: return "Transistor_BJT", "Q_NPN_BEC"
    if r == "Q1": return "Transistor_FET", "Q_PMOS_GSD"
    if r in {"Q4", "Q5"} and len(part["pins"]) == 3: return "Transistor_FET", "Q_NMOS_GSD"
    if r.startswith("S"): return "Switch", "SW_Push"
    if r.startswith("H"): return "Mechanical", "MountingHole"
    return None


def generate():
    design_bytes = (OUT / "design.json").read_bytes()
    design = json.loads(design_bytes)
    parts = design["parts"]
    names = pin_names(parts)
    lib_defs, specs, heights = {}, {}, {}
    for part in parts:
        ref = part["ref"]
        standard = standard_for(part)
        if standard:
            lib_id = ":".join(standard)
            if lib_id not in lib_defs:
                lib_defs[lib_id] = library_symbol(*standard)
                # Extend stock symbol filters only for the source-reviewed
                # custom power-component packages used by this design.
                if lib_id == "Device:R":
                    lib_defs[lib_id] = lib_defs[lib_id].replace('"ki_fp_filters" "R_*"', '"ki_fp_filters" "R_* WSL2512_18_7m_40m"')
                if lib_id == "Device:L":
                    lib_defs[lib_id] = lib_defs[lib_id].replace('"ki_fp_filters" "Choke_* *Coil* Inductor_* L_*"', '"ki_fp_filters" "Choke_* *Coil* Inductor_* L_* XFL4020"')
            half_width, half_height = 5.08, 5.08
        else:
            lib_id = "SimCircle:" + ref
            pn = names.get(ref, {})
            if ref in {"Q4", "Q5"} and len(part["pins"]) > 3:
                pn = {p: "S" if p in {"1", "2", "3"} else "G" if p == "4" else "D" for p in part["pins"]}
            defs = [(p, pn.get(p, p), pin_kind(ref, p, net)) for p, net in part["pins"].items()]
            lib_defs[lib_id], half_width, half_height = rectangle_symbol(ref, defs, re.sub(r"\d", "", ref))
        pins = symbol_pins(lib_defs[lib_id])
        if set(pins) != set(part["pins"]):
            raise ValueError(f"{ref} symbol/manifest pin mismatch {set(pins) ^ set(part['pins'])}")
        specs[ref] = (lib_id, pins, half_width, half_height)

    items, paths = [], {}
    emitted_wires, emitted_labels = set(), set()
    def text(s, x, y, size=1.2, justify="left"):
        x, y = layout_xy(x, y)
        items.append(f'(text {q(s)} (at {num(x)} {num(y)} 0) {effects(size, justify)} (uuid {q(uid("text:" + s))}))')

    def wire(x1, y1, x2, y2, key):
        geometry = tuple(sorted(((num(x1), num(y1)), (num(x2), num(y2)))))
        if geometry in emitted_wires:
            return  # Standard crystal symbol stacks its two grounded case pins.
        emitted_wires.add(geometry)
        items.append(f'(wire (pts (xy {num(x1)} {num(y1)}) (xy {num(x2)} {num(y2)})) (stroke (width 0) (type default)) (uuid {q(uid("wire:" + key))}))')

    def label(net, x, y, key, right=False):
        geometry = (net, num(x), num(y), right)
        if geometry in emitted_labels:
            return
        emitted_labels.add(geometry)
        items.append(f'(global_label {q(net)} (shape input) (at {num(x)} {num(y)} {0 if right else 180}) {effects(0.95, "left" if right else "right")} (uuid {q(uid("label:" + key))}))')

    def place(part, x, y):
        x, y = layout_xy(x, y)
        x, y = round(x / 1.27) * 1.27, round(y / 1.27) * 1.27
        ref = part["ref"]
        lib_id, pins, hw, hh = specs[ref]
        syid = uid("symbol:" + ref)
        paths[ref] = {"uuid": syid, "sheet_path": "/" + ROOT_UUID, "path": "/" + ROOT_UUID + "/" + syid}
        large = ref.startswith("U") or ref.startswith("J") or (ref.startswith("Q") and len(pins) > 3)
        py = y - hh - 5.08 if large else y - 3.81
        px = x - hw if large else x + 3.81
        if ref.startswith("D") or ref.startswith("S"):
            px, py = x - 3.81, y - 8.89
        if ref.startswith("Y"):
            px, py = x + 12.7, y - 7.62
        val = part["value"]
        # Full connector pin legend is already drawn inside the connector.
        display_size = 0.75 if len(val) > 22 else 0.95
        board_feature = part["block"] == "MECHANICAL" or part["footprint"].startswith("SimCircle_RevB:WirePads_") or ref.startswith("TP")
        body = [f'(symbol (lib_id {q(lib_id)}) (at {num(x)} {num(y)} 0) (unit 1) (exclude_from_sim no) (in_bom {"no" if board_feature else "yes"}) (on_board yes) (dnp {"yes" if part.get("dnp") else "no"}) (uuid {q(syid)})',
                prop("Reference", ref, px, py, size=1.2), prop("Value", val, px, py + 2.54, size=display_size),
                prop("Footprint", part["footprint"], x, y, True), prop("Datasheet", DATASHEETS.get(ref, ""), x, y, True), prop("MPN", part.get("mpn", val), x, y, True), prop("Block", part["block"], x, y, True)]
        body.extend(f'(pin {q(p)} (uuid {q(uid(ref + ":pin:" + p))}))' for p in pins)
        body.append(f'(instances (project {q(PROJECT)} (path {q("/" + ROOT_UUID)} (reference {q(ref)}) (unit 1)))))')
        items.append("\n".join(body))
        for p, pd in pins.items():
            net = part["pins"][p]
            xx, yy = x + pd["x"], y - pd["y"]
            key = ref + ":" + p
            if net is None:
                items.append(f'(no_connect (at {num(xx)} {num(yy)}) (uuid {q(uid("nc:" + key))}))')
                continue
            # Extend outward from each symbol terminal on a 50 mil grid.
            a = math.radians(pd["angle"])
            ex, ey = xx - 5.08 * math.cos(a), yy + 5.08 * math.sin(a)
            wire(xx, yy, ex, ey, key)
            if abs(math.sin(a)) > 0.5:
                lx = ex - 7.62
                wire(ex, ey, lx, ey, key + "b")
                label(net, lx, ey, key)
            else:
                label(net, ex, ey, key, right=(pd["angle"] == 180))

    def frame(title, x, y, w, h, note=""):
        xx, yy = layout_xy(x, y)
        ex, ey = layout_xy(x + w, y + h)
        items.append(f'(rectangle (start {num(xx)} {num(yy)}) (end {num(ex)} {num(ey)})(stroke(width 0.254)(type dash))(fill(type none))(uuid {q(uid("frame:" + title))}))')
        text(title, x + 3.81, y + 5.08, 1.8)
        if note: text(note, x + 3.81, y + 10.16, 0.95)

    byref = {p["ref"]: p for p in parts}
    placed = set()
    def at(ref, x, y):
        place(byref[ref], x, y)
        placed.add(ref)

    # Fixed function blocks; individual passive allocation is data-driven.
    frame("MCU / 40 MHz / decoupling", 10, 15, 190, 210, "ESP32-S3FH4R2: 4 MB flash + 2 MB PSRAM. No radio or RGB.")
    at("U1", 105.41, 69.85)
    mcu_rest = [p for p in parts if p["block"] == "MCU" and p["ref"] != "U1"]
    for i, p in enumerate(mcu_rest):
        at(p["ref"], 26.67 + (i % 4) * 45.72 + (5.08 if p["ref"] == "Y1" else 0), 120.65 + (i // 4) * 20.32)
    text("VDD_SPI is an internal output. LNA_IN and memory pads are NC.\nCrystal load capacitors are provisional; verify clock on assembled board.\nRF supply pins remain powered although wireless is omitted.", 13.81, 218, 0.95)

    layouts = {
        "CHARGER": (210, 15, 180, 150, "USB charger / power path", "100 mA nominal charge; external 10k NTC required.", "U3", 285.75, 53.34, 231.14, 91.44, 53.34, 19.05),
        "REGULATOR": (400, 15, 180, 135, "3.3 V buck-boost", "VINA is internally filtered from VIN; do not externally bridge.", "U4", 472.44, 53.34, 421.64, 91.44, 53.34, 19.05),
        "IMU": (10, 235, 190, 95, "6-axis IMU / I2C", "ICM-42670-P, address 0x68; Rev B firmware driver required.", "U2", 77.47, 267.97, 30.48, 298.45, 58.42, 20.32),
        "PROTECTION": (210, 175, 180, 95, "Raw cell / protection", "CELL_N is isolated from system GND through protection FETs.", "U6", 243.84, 209.55, 226.06, 236.22, 40.64, 20.32),
        "LATCH": (400, 160, 180, 105, "Remote power latch", "GPIO6 holds power; GPIO5 reads the remote power switch.", None, 0, 0, 421.64, 187.96, 53.34, 22.86),
        "USB": (210, 280, 180, 115, "USB-C / ESD / programming", "Keep remote POWER held. Short TP2 to TP3, briefly short TP1 to TP3; then release TP2.\nTP1 EN / TP2 BOOT / TP3 GND: flat service contacts, not user buttons.", "J2", 248.92, 319.40, 231.14, 357.00, 53.34, 19.05),
        "INTERFACE": (400, 275, 180, 120, "Three remote buttons / service pads", "J5 POWER, J6 GAME1, J7 GAME2: pad1 RED signal; pad2 BLACK system GND.\nExactly three external normally-open SPST buttons. Black is not raw battery negative.", "J3", 449.58, 312.42, 429.26, 347.98, 50.8, 19.05),
    }
    for block, (x, y, w, h, title, note, main, mx, my, gx, gy, dx, dy) in layouts.items():
        frame(title, x, y, w, h, note)
        if main: at(main, mx, my)
        rest = [p for p in parts if p["block"] == block and p["ref"] != main]
        # Other rectangular ICs sit beside the main IC instead of in passive rows.
        specials = {"USB": {"U5": (342.9, 319.4)}, "PROTECTION": {"Q4": (303.53, 210.82), "Q5": (359.41, 210.82)}}.get(block, {})
        for ref, pos in specials.items():
            if ref in byref: at(ref, *pos)
        rest = [p for p in rest if p["ref"] not in specials]
        columns = 4 if block == "PROTECTION" else 3
        for i, p in enumerate(rest):
            at(p["ref"], gx + (i % columns) * dx, gy + (i // columns) * dy)

    frame("Mechanical / manufacturing", 10, 335, 190, 60)
    for i, p in enumerate(p for p in parts if p["block"] == "MECHANICAL"):
        at(p["ref"], 27.94 + i * 43.18, 353.06)
    text("Two copper layers, 1.6 mm FR-4, 65 x 50 mm.\nU1: nine resin-filled, planarized, copper-capped EP vias (VIPPO).\nQualified stencil/reflow and prototype validation required.\nNet labels of the same name are electrically connected on this sheet.", 13.81, 366, 1.0)
    assert placed == set(byref), f"Unplaced schematic parts: {set(byref) - placed}"

    # Explicit source flags only on externally supplied or passive-filtered rails.
    flag_nets = ["GND", "CELL_N", "VBUS", "BAT_POS", "SYS_SW", "RF_3V3", "PROT_VDD"]
    lib_defs["power:PWR_FLAG"] = library_symbol("power", "PWR_FLAG")
    for i, net in enumerate(flag_nets):
        x, y = layout_xy(15.24 + i * 24.13, 403.86)
        x, y = round(x / 1.27) * 1.27, round(y / 1.27) * 1.27
        ref = f"#FLG0{i+1:02}"
        syid = uid(ref)
        items.append(f'(symbol(lib_id "power:PWR_FLAG")(at {x} {y} 0)(unit 1)(in_bom no)(on_board no)(dnp no)(uuid {q(syid)}) {prop("Reference",ref,x,y,True)} {prop("Value","PWR_FLAG",x,y-3.81,True)} (pin "1"(uuid {q(uid(ref+":1"))}))(instances(project {q(PROJECT)}(path {q("/"+ROOT_UUID)}(reference {q(ref)})(unit 1)))))')
        wire(x, y, x + 5.08, y, ref)
        label(net, x + 5.08, y, ref)

    # Bundle every copied standard symbol locally as well as embedding it.  ERC
    # can therefore resolve definitions without a machine's global library table.
    remapped, library_entries = {}, []
    for old_id, definition in lib_defs.items():
        old_base = old_id.split(":", 1)[1]
        new_base = old_id.replace(":", "_")
        new_id = "SimCircleRevB:" + new_base
        definition = definition.replace(f'(symbol {q(old_id)}', f'(symbol {q(new_id)}', 1)
        definition = re.sub(r'\(symbol "' + re.escape(old_base) + r'(_\d_\d)"', lambda m: '(symbol "' + new_base + m.group(1) + '"', definition)
        remapped[new_id] = definition
        library_entries.append(definition.replace(f'(symbol {q(new_id)}', f'(symbol {q(new_base)}', 1))
        items = [s.replace(f'(lib_id {q(old_id)}', f'(lib_id {q(new_id)}') for s in items]
    lib_defs = remapped
    (OUT / "SimCircleRevB.kicad_sym").write_text('(kicad_symbol_lib (version 20250114) (generator "kicad_symbol_editor")\n' + '\n'.join(library_entries) + '\n)\n', encoding="utf-8")
    (OUT / "sym-lib-table").write_text('(sym_lib_table (version 7) (lib (name "SimCircleRevB") (type "KiCad") (uri "${KIPRJMOD}/SimCircleRevB.kicad_sym") (options "") (descr "Self-contained Rev B schematic symbols")))\n', encoding="utf-8")
    header = f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "10.0") (uuid {q(ROOT_UUID)}) (paper "A1") (title_block(title "SimCircle Rev B - bare IC, wired functions")(date "2026-12-09")(rev "B PROTOTYPE")(company "SimCircle")(comment 1 "Engineering prototype; production/USB compliance not validated"))'
    schematic = header + '\n(lib_symbols\n' + '\n'.join(lib_defs.values()) + ')\n' + '\n'.join(items) + '\n(embedded_fonts no)\n)\n'
    parse(schematic)  # Catch malformed generated S-expressions before invoking KiCad.
    path = OUT / (PROJECT + ".kicad_sch")
    path.write_text(schematic, encoding="utf-8")
    metadata = {"root_uuid": ROOT_UUID, "project": PROJECT, "design_sha256": hashlib.sha256(design_bytes).hexdigest(), "symbols": paths}
    (OUT / "schematic_paths.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return design, path


def run_checks(design, sch, isolated=False):
    # KiCad ERC persists project settings even in a headless run.  Never let its
    # default .kicad_pro overwrite the PCB designer's rules or concurrently open
    # project state.  Validate an exact byte copy in a separate directory.
    if not isolated:
        with tempfile.TemporaryDirectory(prefix="simcircle_rev_b_schematic_") as temp:
            temp = Path(temp)
            for name in [sch.name, "SimCircleRevB.kicad_sym", "sym-lib-table", "fp-lib-table"]:
                shutil.copy2(OUT / name, temp / name)
            shutil.copytree(OUT / "SimCircle_RevB.pretty", temp / "SimCircle_RevB.pretty")
            # Include the four checks that KiCad disables in its stock project;
            # there is no schematic-level blanket exclusion of a rule category.
            erc_project = {"erc": {"erc_exclusions": [], "rule_severities": {
                "single_global_label": "warning", "four_way_junction": "warning",
                "simulation_model_issue": "warning", "footprint_filter": "warning"}}}
            (temp / (PROJECT + ".kicad_pro")).write_text(json.dumps(erc_project) + "\n", encoding="utf-8")
            run_checks(design, temp / sch.name, isolated=True)
        return
    net_path = OUT / (PROJECT + ".net")
    subprocess.run([str(CLI), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net_path), str(sch)], check=True)
    root = ET.parse(net_path).getroot()
    expected = collections.defaultdict(set)
    for p in design["parts"]:
        for pin, net in p["pins"].items():
            if net is not None: expected[net].add((p["ref"], pin))
    actual = {}
    for net in root.findall("./nets/net"):
        members = {(x.attrib["ref"], x.attrib["pin"]) for x in net.findall("node") if not x.attrib["ref"].startswith("#")}
        # Global labels deliberately preserve literal PCB net names.  Do not
        # strip hierarchy prefixes: that would conceal native PCB parity errors.
        name = net.attrib["name"]
        if name.startswith("unconnected-"): continue
        if members: actual[name] = members
    errors = []
    for net in set(expected) | set(actual):
        if expected.get(net, set()) != actual.get(net, set()):
            errors.append({"net": net, "missing": sorted(expected.get(net, set()) - actual.get(net, set())), "extra": sorted(actual.get(net, set()) - expected.get(net, set()))})
    comps = {x.attrib["ref"] for x in root.findall("./components/comp")}
    if comps != {p["ref"] for p in design["parts"]}: errors.append({"component_mismatch": sorted(comps ^ {p["ref"] for p in design["parts"]})})
    report = {"status": "PASS" if not errors else "FAIL", "authority": "design.json", "net_count": len(expected), "component_count": len(comps), "connected_pin_count": sum(map(len, expected.values())), "errors": errors, "nets": {n: [f"{r}.{p}" for r, p in sorted(m)] for n, m in sorted(actual.items())}, "limitation": "Manifest parity is not an independent electrical-design validation."}
    (OUT / "schematic_net_audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    subprocess.run([str(CLI), "sch", "erc", "--format", "json", "-o", str(OUT / "schematic_erc.json"), str(sch)], check=True)
    erc = json.loads((OUT / "schematic_erc.json").read_text(encoding="utf-8"))
    violations = [v for sheet in erc["sheets"] for v in sheet["violations"]]
    report["erc_violation_count"] = len(violations)
    report["erc_ignored_checks"] = erc.get("ignored_checks", [])
    report["erc_isolated_project"] = True
    report["schematic_sha256"] = hashlib.sha256(sch.read_bytes()).hexdigest()
    report["status"] = "PASS" if not errors and not violations else "FAIL"
    (OUT / "schematic_net_audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    subprocess.run([str(CLI), "sch", "export", "svg", "-o", str(OUT / "schematic_preview"), str(sch)], check=True)
    subprocess.run([str(CLI), "sch", "export", "pdf", "-o", str(OUT / "schematic_preview/simcircle_rev_b.pdf"), str(sch)], check=True)
    preview_png = OUT / "schematic_preview/simcircle_rev_b.png"
    try:
        import pymupdf
    except ImportError:
        # Never leave a previous revision's raster preview alongside new PDF/SVG.
        if preview_png.exists():
            preview_png.unlink()
    else:
        with pymupdf.open(OUT / "schematic_preview/simcircle_rev_b.pdf") as pdf:
            pdf[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(preview_png)
    print(json.dumps({k: report[k] for k in ["status", "net_count", "component_count", "connected_pin_count", "errors"]}, indent=2))
    if errors or violations: raise SystemExit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate-only", action="store_true")
    args = ap.parse_args()
    manifest, schematic_path = generate()
    if not args.generate_only: run_checks(manifest, schematic_path)
