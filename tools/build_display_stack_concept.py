"""Generate an explicitly non-dimensional display integration study.

This does not modify any KiCad board or emit fabrication files.
"""
from pathlib import Path
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hardware/pcb/simcircle_display_stack_concept"
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = ROOT / "hardware/pcb/simcircle_36mm_remote/simcircle_36mm_remote.kicad_pcb"
expected = "c697f27501a79390b0c4373d6a9db45127eda500a04fa2bbb0dc07cc3bebe2bc"
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == expected

svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1080" viewBox="0 0 1600 1080">
<defs>
  <marker id="arrow" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8" fill="none" stroke="#64748b" stroke-width="1.2"/></marker>
  <style>
    text{font-family:Arial,sans-serif;fill:#183044} .title{font-size:36px;font-weight:700}
    .h{font-size:24px;font-weight:700} .body{font-size:21px} .small{font-size:18px}
    .muted{fill:#526779} .white{fill:white} .line{stroke:#64748b;stroke-width:2;fill:none}
    .dash{stroke:#64748b;stroke-width:2;stroke-dasharray:7 6;fill:none}
  </style>
</defs>
<rect width="1600" height="1080" fill="#f4f7fa"/>
<text x="50" y="65" class="title">SIMCIRCLE / DISPLAY STACK CONCEPT</text>
<text x="50" y="104" class="body muted">5–10 prototypes · two copper layers · proposed one-face SMT assembly</text>
<rect x="50" y="128" width="1500" height="42" rx="9" fill="#ffedc2"/>
<text x="70" y="156" class="small">CONCEPT ONLY — not to scale; outline, connector locations and mounting geometry are unverified.</text>

<rect x="50" y="192" width="690" height="560" rx="18" fill="white" stroke="#d8e1e8"/>
<text x="78" y="232" class="h">Exploded front view</text>
<text x="78" y="263" class="small muted">Display and controller remain two separate PCBs.</text>
<g transform="translate(68 92) scale(0.85)">
<!-- Rear controller silhouette: deliberately illustrative, not a cut path. -->
<path d="M265 550 A150 150 0 1 1 465 550 L465 648 L265 648 Z" fill="#d0ece1" stroke="#237d61" stroke-width="4"/>
<rect x="502" y="407" width="92" height="55" rx="8" fill="#c1cad4" stroke="#566779" stroke-width="3"/>
<rect x="577" y="414" width="14" height="41" rx="5" fill="#3e4b5b"/>
<path d="M594 435 L641 435 L641 365" class="line"/>
<text x="539" y="323" class="small">USB side exit</text>
<text x="539" y="347" class="small muted">proposed</text>
<!-- Display module silhouette. -->
<path d="M210 485 A150 150 0 1 1 410 485 L410 583 L210 583 Z" fill="#1c5982" stroke="#154463" stroke-width="4"/>
<circle cx="310" cy="373" r="137" fill="#14202b" stroke="#8da7ba" stroke-width="3"/>
<text x="310" y="365" text-anchor="middle" class="h white">Existing round</text>
<text x="310" y="399" text-anchor="middle" class="h white">GC9A01 display</text>
<rect x="255" y="516" width="110" height="10" rx="3" fill="#a9bac9"/>
'''
for i in range(7):
    x = 244 + 22 * i
    svg += f'<path d="M{x} 558 L{x+55} 623" class="dash"/><circle cx="{x+55}" cy="623" r="6" fill="white" stroke="#237d61" stroke-width="3"/><circle cx="{x}" cy="558" r="6" fill="#dfc77d" stroke="#806a31" stroke-width="2"/>\n'
svg += '''</g><path d="M437 628 L543 669" class="line"/>
<text x="450" y="696" class="small">Matching 7-hole row</text>
<text x="450" y="720" class="small muted">Pitch + position to measure</text>
<text x="79" y="685" class="small">Green: custom motherboard</text>
<text x="79" y="714" class="small muted">SMT parts on its rear face</text>

<rect x="766" y="192" width="784" height="560" rx="18" fill="white" stroke="#d8e1e8"/>
<text x="795" y="232" class="h">Side view / assembly principle</text>
<text x="795" y="263" class="small muted">Representative section; heights and pin lengths are not specified.</text>
<rect x="868" y="310" width="483" height="24" rx="6" fill="#14202b"/>
<text x="1380" y="330" class="small">LCD</text>
<rect x="841" y="355" width="536" height="17" fill="#24648b"/>
<text x="850" y="302" class="small muted">Viewing side</text>
<rect x="888" y="372" width="24" height="92" fill="#e5e9ee" stroke="#70849a" stroke-width="2"/>
<rect x="1256" y="372" width="24" height="92" fill="#e5e9ee" stroke="#70849a" stroke-width="2"/>
<rect x="1015" y="372" width="69" height="22" fill="#778598"/>
<rect x="1110" y="372" width="45" height="16" fill="#778598"/>
<rect x="1313" y="365" width="10" height="121" fill="#d3b65c" stroke="#90772d"/>
<rect x="1304" y="386" width="28" height="15" fill="#2d3540"/>
<rect x="841" y="464" width="536" height="18" fill="#3c9475"/>
<path d="M1305 482 L1313 477 L1323 477 L1331 482 Z" fill="#9aa8b3"/>
<rect x="937" y="482" width="84" height="40" fill="#293a4c"/>
<rect x="1041" y="482" width="36" height="20" fill="#a69572"/>
<rect x="1099" y="482" width="67" height="48" fill="#293a4c"/>
<rect x="1184" y="482" width="37" height="23" fill="#a69572"/>
<path d="M1410 355 L1460 355 L1460 372 L1410 372" class="line"/>
<text x="1395" y="400" class="small">Module PCB</text>
<text x="945" y="431" class="small">Clearance for display electronics</text>
<text x="945" y="454" class="small muted">and insulation; gap to measure</text>
<path d="M900 416 L806 416 L806 552" class="line"/>
<text x="798" y="580" class="small">Spacers / enclosure supports carry load</text>
<text x="798" y="628" class="small">All controller SMT components face the rear</text>
<text x="798" y="660" class="small">Display pins solder through motherboard holes</text>
<text x="798" y="696" class="small muted">A matching socket is an optional, taller serviceable variant.</text>
<text x="798" y="724" class="small muted">Supports must avoid the LCD, flex and solder joints.</text>

<rect x="50" y="777" width="1500" height="251" rx="18" fill="white" stroke="#d8e1e8"/>
<text x="78" y="819" class="h">Design carried forward</text>
<text x="78" y="855" class="body">Bare ESP32-S3FH4R2 + IMU + charger, protection and power latch</text>
<text x="78" y="889" class="body">Three remote-button solder pairs: POWER / GAME 1 / GAME 2</text>
<text x="78" y="923" class="body">No status LEDs · LCD backlight retained · existing GPIO map preserved</text>
<text x="78" y="963" class="small muted">Area study is promising; all components have not yet been placed or routed on one face.</text>
<text x="78" y="994" class="small muted">Next mechanical inputs: PCB outline, pin pitch and row position, pin lengths, mounting and rear-component heights.</text>
</svg>'''
svg_root = ET.fromstring(svg)
# MuPDF's SVG reader does not apply stylesheet class selectors consistently.
# Bake presentation attributes into each element for identical SVG/PNG output.
class_attrs = {
    "title": {"font-size": "36", "font-weight": "bold"},
    "h": {"font-size": "24", "font-weight": "bold"},
    "body": {"font-size": "21"},
    "small": {"font-size": "18"},
    "muted": {"fill": "#526779"},
    "white": {"fill": "white"},
    "line": {"stroke": "#64748b", "stroke-width": "2", "fill": "none"},
    "dash": {"stroke": "#64748b", "stroke-width": "2", "stroke-dasharray": "7 6", "fill": "none"},
}
for element in svg_root.iter():
    if element.tag.endswith("}text"):
        element.set("font-family", "Arial, Helvetica, sans-serif")
        element.set("fill", "#183044")
    for class_name in element.attrib.get("class", "").split():
        element.attrib.update(class_attrs.get(class_name, {}))
ET.register_namespace("", "http://www.w3.org/2000/svg")
svg = ET.tostring(svg_root, encoding="unicode")
(OUT / "display_stack_concept.svg").write_text(svg, encoding="utf-8")
import pymupdf
doc = pymupdf.open(stream=svg.encode("utf-8"), filetype="svg")
pdf = pymupdf.open(stream=doc.convert_to_pdf(), filetype="pdf")
pdf[0].get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False).save(OUT / "display_stack_concept.png")

for src, dst in [
    ("tmp/screen_stack_feasibility/area_feasibility.json", "area_feasibility.json"),
    ("tmp/simcircle_display_integration/architecture_report.json", "panel_architecture_research.json"),
]:
    shutil.copyfile(ROOT / src, OUT / dst)

research_path = OUT / "panel_architecture_research.json"
research = json.loads(research_path.read_text(encoding="utf-8"))
research["mechanical_identity"]["owner_purchase_url"] = "https://www.amazon.com/dp/B0GFDQ7MWW"
research["unknowns"][0] = "Purchase ASIN B0GFDQ7MWW now supplied by owner; exact-ASIN mechanical drawing and physical sample geometry remain unverified."
research_path.write_text(json.dumps(research, indent=2) + "\n", encoding="utf-8")

contract = {
    "status": "Concept only. No dimensional fit, one-face placement, routing or manufacturing release.",
    "source_pcb_sha256": expected,
    "display_identity": {
        "owner_purchase_url": "https://www.amazon.com/dp/B0GFDQ7MWW",
        "asin": "B0GFDQ7MWW",
        "access_result": "Web fetch inaccessible; direct page returned shopping challenge; browser pipe unavailable. No exact-ASIN mechanical drawing verified.",
        "owner_listing_dimensions_mm": [45.5, 48, 11.5],
        "earlier_repository_dimensions_mm": [38, 45.5, 3.2],
        "dimension_conflict_resolved": False,
        "related_listing": "https://www.neweggbusiness.com/p/9B-3C6-03VM-03G51",
        "related_listing_qualification": "Identical description and visually similar 7-pin module, but not confirmed to be the Amazon ASIN or exact purchased hardware. Images have no dimensional drawing."
    },
    "proposed_architecture": {
        "copper_layers": 2,
        "SMT_faces": "One rear face, subject to placement and routing feasibility",
        "display_attachment": "Aligned seven plated holes; solder existing straight pins after SMT assembly. Mechanically support the screen separately.",
        "optional_socket": "Use a suitable socket only after verifying pin size, length and stack height; allows prototype replacement.",
        "USB": "Proposed side-edge exit to separate USB mounting/drills from the lower display row; physical enclosure fit pending.",
        "outline": "Screen-like round body with a lower tab. No manufacturing coordinates selected.",
        "button_pairs": ["POWER/GND", "GAME1/GND", "GAME2/GND"],
        "LEDs": "No added status/RGB LEDs; display backlight retained.",
        "firmware": "Existing display driver and GPIO map retained; no additional RAM IC required by this mechanical integration."
    },
    "mechanical_inputs_required": [
        "Actual module maximum width/height and tab width/shape",
        "Seven-pin center spacing (first to last pin distance divided by six)",
        "Pin row XY position relative to outline and per-pin electrical identity",
        "Pin cross-section, protrusion and plastic spacer dimensions",
        "Mounting hole center coordinates and diameters, or verified enclosure supports",
        "Display rear components/flex height and insulating clearance",
        "USB cable-shell access and final battery/enclosure volume"
    ],
    "standard_assembly_fixed_fee_example_usd": {
        "source": "https://jlcpcb.com/help/article/pcb-assembly-price",
        "verified_date": "2026-12-09",
        "single_setup": 25.56, "single_stencil": 8.21,
        "double_setup": 51.12, "double_stencil": 16.42,
        "difference_per_batch": 33.77,
        "difference_per_unit_5": 6.754,
        "difference_per_unit_10": 3.377,
        "scope": "Only Standard setup and stencil, not a quotation. Excludes PCB, components, feeding, inspection, manual/display assembly, panelization, shipping, tax and process surcharges."
    },
    "fabrication_open_issue": "Current board uses28 filled/planarized/copper-capped thermal holes. Two-layer VIPPO availability and price require vendor review; one-face assembly alone does not establish low-cost production eligibility."
}
(OUT / "design_contract.json").write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
manifest = {"source_pcb_sha256": expected, "outputs": {}}
for p in sorted(OUT.iterdir()):
    if p.is_file() and p.name != "manifest.json":
        manifest["outputs"][p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == expected
print(json.dumps({"output": str(OUT), "status": contract["status"], "baseline_unchanged": True}))
