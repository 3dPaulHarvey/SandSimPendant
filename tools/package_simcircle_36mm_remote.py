"""Package the checked remote-button/no-LED circular placement sample."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware/pcb/simcircle_36mm_remote'
WORK = ROOT / 'tmp/revc36_remote_usb'
ZIP = OUT.with_name('simcircle_36mm_remote_placement_sample.zip')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    preserve = read(OUT / 'candidate_preservation_audit.json')
    independent = read(WORK / 'independent_placement_audit.json')
    assert independent['status'] == 'PASS' and not independent['issues'] and not independent['warnings']
    assert independent['candidate_sha256'] == preserve['candidate_sha256']
    pcb = OUT / 'simcircle_36mm_remote.kicad_pcb'
    assert digest(pcb) == preserve['staged_board_sha256']
    assert digest(OUT / 'simcircle_36mm_remote.kicad_sch') == preserve['schematic_sha256']
    assert preserve['component_count'] == 80 and preserve['circle']['diameter_mm'] == 36
    assert preserve['active_net_count'] == 56 and preserve['nc_singleton_net_count'] == 38
    assert preserve['track_and_via_count'] == 0
    parts = {p['ref']: p for p in read(OUT / 'design.json')['parts']}
    assert not ({'S1', 'S2', 'D2', 'R18'} & parts.keys())
    original_parts = {p['ref']: p for p in read(ROOT / 'hardware/pcb/simcircle_rev_b/design.json')['parts']}
    assert parts['D1']['mpn'] == original_parts['D1']['mpn']
    assert parts['J2']['mpn'] == 'USB4085-GF-A'
    assert not any(p['footprint'].startswith('LED_') for p in parts.values())
    for ref, net in [('J5', 'GATE'), ('J6', 'GAME1'), ('J7', 'GAME2')]:
        assert parts[ref]['pins'] == {'1': net, '2': 'GND'}
    for ref, net in [('TP1', 'EN'), ('TP2', 'BOOT'), ('TP3', 'GND')]:
        assert parts[ref]['pins'] == {'1': net}
    drc = read(OUT / 'placement_checks.json')
    assert not drc['violations'] and not drc['schematic_parity'] and not drc['ignored_checks']
    assert len(drc['unconnected_items']) > 0, 'Unrouted sample packager only'
    erc = read(OUT / 'schematic_erc.json')
    assert not erc['ignored_checks'] and not any(s['violations'] for s in erc['sheets'])
    protected = {
        ROOT / 'hardware/pcb/simcircle_rev_b/simcircle_rev_b.kicad_pcb': '0b51455e61cf20b844c95769e68569cb6ed84d064eb294f1e7841f56c2ebbba6',
        ROOT / 'hardware/pcb/simcircle_36mm/simcircle_36mm.kicad_pcb': '876448a262993f77a7b50a17069f4f9d10716eb6156be96f5e2d64b05449636a',
        ROOT / 'hardware/pcb/simcircle_36mm_placement_sample.zip': '6f1025939ad80884d31cb7f3803ded9f5e7a299fdfd83e2cf8bec7f16792a632',
    }
    assert all(digest(p) == h for p, h in protected.items()), 'Prior design changed'
    for name in ['sample_board.png', 'top.png', 'bottom.png']:
        assert (OUT / 'preview' / name).is_file()
    rendered = read(OUT / 'preview/render_manifest.json')
    assert rendered['board_sha256'] == digest(pcb), 'Preview is from a different PCB revision'
    assert all(digest(OUT / 'preview' / name) == h for name, h in rendered['images'].items())
    review = OUT / 'placement_review'
    review.mkdir(exist_ok=True)
    for name in ['independent_placement_audit.json', 'candidate_changes.json', 'usb_part_contract.json',
                 'usb_mechanical_audit.json', 'placements.json', 'remote_button_firmware_contract.json']:
        shutil.copy2(WORK / name, review / name)
    files = sorted(p for p in OUT.rglob('*') if p.is_file() and p.name != 'sample_manifest.json')
    assert not any(p.suffix.lower() in ['.gbr', '.drl', '.gko', '.zip'] for p in files)
    assert not any(p.name.startswith('~') or p.suffix in ['.lck', '.kicad_prl'] for p in files)
    manifest = {
        'status': 'PLACEMENT SAMPLE - UNROUTED; NOT FOR FABRICATION',
        'board_sha256': digest(pcb), 'diameter_mm': 36, 'copper_layers': 2,
        'references': 80, 'smt_components': 69, 'through_hole_USB_connectors': 1,
        'remote_button_pairs': 3, 'onboard_pushbuttons': 0, 'LEDs': 0,
        'flat_programming_contacts': 3, 'placement_sides': preserve['placement_sides'],
        'usb_fit': preserve['usb_fit'],
        'native_geometry_findings': 0, 'native_schematic_parity_findings': 0,
        'unconnected_items': len(drc['unconnected_items']),
        'independent_placement_issues': 0, 'independent_placement_warnings': 0,
        'remaining_work': ['Copper routing', 'Physical cable and enclosure fit', 'Fabrication exports and checks', 'Prototype validation'],
        'files': {p.relative_to(OUT).as_posix(): {'sha256': digest(p), 'bytes': p.stat().st_size} for p in files},
    }
    mf = OUT / 'sample_manifest.json'
    mf.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    files.append(mf)
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, 'simcircle_36mm_remote/' + path.relative_to(OUT).as_posix())
    with zipfile.ZipFile(ZIP) as archive:
        assert archive.testzip() is None
        for path in files:
            payload = archive.read('simcircle_36mm_remote/' + path.relative_to(OUT).as_posix())
            assert hashlib.sha256(payload).hexdigest() == digest(path)
        assert len(archive.namelist()) == len(files)
    print(json.dumps({'archive': str(ZIP), 'files': len(files), 'bytes': ZIP.stat().st_size,
                      'sha256': digest(ZIP), 'status': manifest['status']}, indent=2))


if __name__ == '__main__':
    main()
