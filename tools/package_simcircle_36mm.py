"""Package the checked, explicitly unrouted circular placement sample."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware/pcb/simcircle_36mm'
ZIP = OUT.with_name('simcircle_36mm_placement_sample.zip')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    preserve = read(OUT / 'candidate_preservation_audit.json')
    independent_source = ROOT / 'tmp/revc36_models/placement_audit.json'
    independent = read(independent_source)
    assert independent['status'] == 'PASS' and not independent['issues'] and not independent['warnings']
    assert independent['candidate_sha256'] == preserve['candidate_sha256']
    pcb = OUT / 'simcircle_36mm.kicad_pcb'
    assert digest(pcb) == preserve['staged_board_sha256']
    assert digest(OUT / 'simcircle_36mm.kicad_sch') == preserve['schematic_sha256']
    assert preserve['component_count'] == 81 and preserve['circle']['diameter_mm'] == 36
    assert preserve['track_and_via_count'] == 0
    drc = read(OUT / 'placement_checks.json')
    assert not drc['violations'] and not drc['schematic_parity'] and not drc['ignored_checks']
    assert len(drc['unconnected_items']) > 0, 'This packager is only for an unrouted placement sample'
    erc = read(OUT / 'schematic_erc.json')
    assert not erc['ignored_checks'] and not any(s['violations'] for s in erc['sheets'])
    reference = ROOT / 'hardware/pcb/simcircle_rev_b/simcircle_rev_b.kicad_pcb'
    assert digest(reference) == preserve['reference_board_sha256']
    for name in ['sample_board.png', 'top.png', 'bottom.png']:
        assert (OUT / 'preview' / name).is_file()

    review = OUT / 'placement_review'
    review.mkdir(exist_ok=True)
    shutil.copy2(independent_source, review / 'independent_placement_audit.json')
    for source, name in [
        ('tmp/revc36_feasibility/placements.json', 'placements_and_reserves.json'),
        ('tmp/revc36_feasibility/feasibility_report.json', 'feasibility_report.json'),
        ('tmp/revc36_feasibility/placement_sample.png', 'placement_map.png'),
        ('tmp/revc36_feasibility/placement_sample.svg', 'placement_map.svg'),
        ('tmp/revc36_electrical_constraints.json', 'electrical_constraints.json'),
    ]:
        shutil.copy2(ROOT / source, review / name)

    files = sorted(p for p in OUT.rglob('*') if p.is_file() and p.name != 'sample_manifest.json')
    assert not any(p.suffix.lower() in ['.gbr', '.drl', '.gko', '.zip'] for p in files)
    assert not any(p.name.startswith('~') or p.suffix in ['.lck', '.kicad_prl'] for p in files)
    manifest = {
        'status': 'PLACEMENT SAMPLE - UNROUTED; NOT FOR FABRICATION',
        'board_sha256': digest(pcb),
        'diameter_mm': 36,
        'copper_layers': 2,
        'electrical_references': 81,
        'placement_sides': preserve['placement_sides'],
        'native_geometry_findings': len(drc['violations']),
        'native_schematic_parity_findings': len(drc['schematic_parity']),
        'unconnected_items': len(drc['unconnected_items']),
        'independent_placement_issues': 0,
        'independent_placement_warnings': 0,
        'remaining_work': ['Copper routing', 'USB cable/housing and enclosure clearance', 'Fresh fabrication exports and checks', 'Physical prototype validation'],
        'files': {p.relative_to(OUT).as_posix(): {'sha256': digest(p), 'bytes': p.stat().st_size} for p in files},
    }
    mf = OUT / 'sample_manifest.json'
    mf.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    files.append(mf)
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, 'simcircle_36mm/' + path.relative_to(OUT).as_posix())
    with zipfile.ZipFile(ZIP) as archive:
        assert archive.testzip() is None
        for path in files:
            payload = archive.read('simcircle_36mm/' + path.relative_to(OUT).as_posix())
            assert hashlib.sha256(payload).hexdigest() == digest(path)
        assert len(archive.namelist()) == len(files)
    print(json.dumps({'archive': str(ZIP), 'files': len(files), 'bytes': ZIP.stat().st_size,
                      'sha256': digest(ZIP), 'status': manifest['status']}, indent=2))


if __name__ == '__main__':
    main()
