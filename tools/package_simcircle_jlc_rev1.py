"""Package the checked routed JLC revision, excluding intermediate layout work."""
from pathlib import Path
import csv,hashlib,json,shutil,zipfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/pcb/simcircle_jlc_rev1';NAME='simcircle_jlc_rev1'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def main():
    board=OUT/(NAME+'.kicad_pcb');digest=sha(board)
    export=json.loads((OUT/'fabrication/export_manifest.json').read_text())
    assert export['board_sha256']==digest
    assert not any(export['native_checks'].values()) and export['erc_findings']==0
    assert export['assembly_references']==72
    review=OUT/'review';review.mkdir(exist_ok=True)
    source=OUT/'schematic_work/review'
    for name in ['ASSEMBLY_README.md','MANUFACTURER_INSTRUCTIONS.md','MANUFACTURER_CAPABILITY_SCREEN.md','HANDOFF_REVIEW.md','REVIEW.md','USB_REPLACEMENT_REVIEW.md','material_cost_estimate.csv','material_cost_estimate.json','material_cost_from_catalog.py','sourcing_audit.json','usb_contract.json','final_integrated_identity_audit.json','thermal_geometry_measurements.json','U1_thermal_apertures.svg','U3_thermal_apertures.svg']:
        shutil.copy2(source/name,review/name)
    for file in source.glob('final_*.json'):shutil.copy2(file,review/file.name)
    identity=json.loads((review/'final_integrated_identity_audit.json').read_text())
    assert identity['status']=='PASS' and identity['board_sha256']==digest
    for folder in ['catalog']:
        target=review/folder;target.mkdir(exist_ok=True)
        for f in (source/folder).glob('*.json'):shutil.copy2(f,target/f.name)
    reuse=json.loads((OUT/'checks/routing_reuse.json').read_text())
    pct=100*reuse['preserved_length_mm']/reuse['original_length_mm']
    cost=json.loads((review/'material_cost_estimate.json').read_text())['totals']
    prices=' / '.join(f"${cost[str(n)]['per_board_usd']:.2f}" for n in [10,25,50])
    firmware=ROOT/'hardware/pcb/simcircle_lcd_mate_routed/README_FIRMWARE.md'
    text=firmware.read_text(encoding='utf-8')
    text=text.replace('# LCD-mate firmware profile','# Firmware for the JLC-01 controller')
    text=text.replace('`reference/firmware_routed_validation.json`','the original routed project\'s `reference/firmware_routed_validation.json`')
    text+='\nThis JLC-01 revision preserves the MCU, IMU and GPIO assignments. It does not change or rebuild the application firmware; the build measurements above belong to the preceding routed revision.\n'
    (OUT/'README_FIRMWARE.md').write_text(text,encoding='utf-8')
    readme=f'''# SimCircle JLC-01 — routed controller prototype

The cheaper JLCPCB component selection is implemented and routed. This is a two-copper-layer, 37 × 45.5mm keyhole controller with **72 SMT components on the rear face**, using **41 exact JLC part codes**. The purchased LCD, battery, external NTC and three remote buttons are fitted locally. No purchase has been made.

Open [the KiCad project]({NAME}.kicad_pro). Its matching schematic and PCB are in this directory. Use KiCad 10 with its standard libraries, plus the included local symbol/footprint libraries. The original routed project and firmware are preserved.

## What changed

- TPS63802 buck-boost regulator, its inductor/capacitors/feedback network, and the JLC-selected protection MOSFETs and current-sense resistors have their actual reviewed footprints and new copper connections.
- The four formerly front-mounted resistors are now on the rear. The LCD-facing face has no factory-fitted components.
- The measured outline, direct 7-pin LCD row at 2.54mm pitch, battery connection, three remote-button hole pairs, mounting holes, ESP32 and IMU placements are retained.
- J2 is GCT USB4110-GF-A / C5143397. Its contacts and shell anchors are surface mount. The former USB4085 land pattern could not meet JLC's component-through-hole annular-ring and clearance rules without incompatible geometry. This change removes factory through-hole soldering.
- USB still exits at 12 o'clock, but its metal mouth now extends approximately **0.325mm** beyond the circular PCB radius, versus about 2.45mm previously. The wider shell anchors required moving the charger and shrinking C26/R23/R24 to qualified 0402 parts. Check this changed opening against the enclosure and real cable.
- The routing preserves {reuse['preserved_segments']} of {reuse['original_segments']} original trace segments, or **{pct:.1f}% of original trace length at identical geometry**. This conservative comparison does not count reused routes that were split or shortened. Most redevelopment is around the power circuit and USB connector.

## Files for review and quotation

| File | Purpose |
|---|---|
| [Gerber/drill ZIP](fabrication/{NAME}_gerbers.zip) | Two copper layers, mask, silk, outline and plated/non-plated drills |
| [JLC BOM](assembly/jlc_bom.csv) | Exact manufacturer parts and JLC codes; 72 fitted references |
| [JLC CPL](assembly/jlc_cpl.csv) | Native KiCad positions/rotations; all fitted parts on Bottom |
| [Rear assembly drawing](assembly/rear_assembly.pdf) | Component identification and orientation review |
| [Assembly instructions](review/ASSEMBLY_README.md) | Factory scope and local wiring |
| [Manufacturing instructions](review/MANUFACTURER_INSTRUCTIONS.md) | Process details for JLC review |
| [Firmware instructions](README_FIRMWARE.md) | Existing matching LCD-mate profile |

The proposed service remains JLCPCB Standard PCBA, one assembly face, 1.6mm FR-4, 1oz copper and green mask. OSP is the cost-review finish candidate. Factory rails/panel handling and the IMU's required X-ray remain part of the quotation. No filled/capped vias are requested. Preserve the supplied thermal mask and paste geometry; prefer a reviewed 0.10mm stencil. The native CPL still needs its ordinary JLC placement-preview/orientation review.

Fresh public-catalog estimates are about **{prices} fitted materials per board at 10 / 25 / 50 boards**. These are not delivered prices: fabrication, assembly/setup, overages, panel/stencil, X-ray, shipping and tax are additional. See the exact inputs in [material estimates](review/material_cost_estimate.csv). Stock and order prices are not reserved.

## Checks and remaining physical work

Native KiCad checking reports **0 DRC violations, 0 unconnected items, 0 schematic-parity issues and 0 ERC findings**. Checks include all-track-errors and refilled copper zones. An independent audit matches every fitted reference, footprint, pin/net, MPN and JLC code. Gerber/drill origin and drill inventory checks are included. No PCB DRC exclusions are used.

The images in [preview](preview/) use the real placed PCB. Replacement component bodies are dimensioned approximations; the LCD body comes from the supplied measured model. LCD pin cross-section and the 2.5mm stack gap are illustrative. Verify solder-tail length, actual hole fit, spacing, cable access and insulation with the physical parts.

CAD checks do not establish factory acceptance or hardware performance. JLC must review the thermal mask/paste process and final placements. A first assembled prototype still needs supply/load, USB, memory, LCD/IMU, latch, charger, battery protection and heat testing before a larger production order.

Inherited connection legends use 0.7mm text with 0.10mm strokes, below JLC's published 1.0mm/0.15mm legibility guidance. Their readability needs CAM review; the larger assembly drawing and connection table provide the reference labels independently.

R13 = 8.66k sets approximately **103mA nominal battery charge current**. Existing firmware leaves the charger at **100mA total USB input**, shared with the load. Charging while running may therefore be slow or absent. The unidentified cell's 25C discharge marking does not authorize a higher charge rate. No higher charge rate or runtime current measurement is claimed by this revision.

## Reproducibility

[Export manifest](fabrication/export_manifest.json), [routing reuse](checks/routing_reuse.json), [source preservation](checks/source_preservation.json), and [final identity audit](review/final_integrated_identity_audit.json) record the checked revision. Package hashes are in `package_manifest.json`. Intermediate routing boards and lock files are intentionally excluded from the editable-project ZIP.
'''
    (OUT/'README.md').write_text(readme,encoding='utf-8')
    prior=json.loads((OUT/'checks/source_preservation.json').read_text())
    for q in prior:
        q['actual']=sha(ROOT/q['path']);q['unchanged']=q['actual']==q['expected']
    assert all(q['unchanged'] for q in prior)
    write(OUT/'checks/source_preservation.json',prior)
    selected=[OUT/(NAME+ext) for ext in ['.kicad_pcb','.kicad_pro','.kicad_sch']]
    selected += [OUT/n for n in ['fp-lib-table','sym-lib-table','SimCircleRevB.kicad_sym','design.json','README.md','README_FIRMWARE.md',NAME+'_schematic.pdf']]
    for folder in ['SimCircle_JLC.pretty','SimCircle_RevB.pretty','3d_models','preview','assembly','fabrication','review']:
        selected += [p for p in (OUT/folder).rglob('*') if p.is_file() and p.suffix not in ['.lck','.prl'] and not p.name.startswith('~')]
    for name in ['final_drc.json','final_erc.json','routing_reuse.json','native_drills.json','drill_validation.json','gerber_origin_validation.json','source_preservation.json','final_ground_audit.json','final_charger_audit.json','final_power_usb_audit.json']:
        selected.append(OUT/'checks'/name)
    selected=sorted(set(selected));assert all(f.exists() for f in selected)
    write(OUT/'package_manifest.json',dict(status='Routed engineering prototype; not an approved production release',board_sha256=digest,files={p.relative_to(OUT).as_posix():sha(p) for p in selected}))
    selected.append(OUT/'package_manifest.json')
    archive=OUT/(NAME+'_editable_project.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in selected:z.write(p,NAME+'/'+p.relative_to(OUT).as_posix())
    print(json.dumps(dict(project_zip=str(archive),files=len(selected),bytes=archive.stat().st_size,preserved_trace_length_pct=round(pct,2))))

if __name__=='__main__':main()
