"""Package verified Rev B outputs; verify every ZIP payload after writing.

No KiCad mutation occurs here. Reports, source hashes and fabrication files
must agree before either fabrication or editable-project ZIP is produced.
Large research PDFs, HTML downloads and intermediate placement images are
excluded. Embedded footprints, symbols and source notes remain included.
"""
from pathlib import Path
import csv
import hashlib
import io
import json
import re
import time
import zipfile

REPO = Path(__file__).resolve().parents[1]
HERE = REPO/'hardware'/'pcb'/'simcircle_rev_b'
SOURCE_EXTS = {'.kicad_pcb','.kicad_pro','.kicad_sch','.kicad_sym','.kicad_mod',
               '.kicad_dru','.json','.py','.csv','.md','.txt','.net','.svg','.asc','.dsn','.ses'}
FIRMWARE_EXTS = {'.ino','.h','.hpp','.c','.cpp','.s','.inc'}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read(path):
    for attempt in range(20):
        try:
            return path.read_bytes()
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.2)


def write(path, data):
    for attempt in range(20):
        try:
            path.write_bytes(data)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.2)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def report(name):
    return json.loads(read(HERE/name))


def archive(path, payload):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(payload.items()):
            z.writestr(name, data)
    data = buffer.getvalue()
    write(path, data)
    with zipfile.ZipFile(io.BytesIO(read(path))) as z:
        require(z.testzip() is None, 'ZIP CRC error')
        require(set(z.namelist()) == set(payload), 'ZIP member list differs')
        for name, item in payload.items():
            require(digest(z.read(name)) == digest(item), 'ZIP content mismatch: '+name)
    return {'file':path.name,'entries':len(payload),'bytes':len(data),
            'sha256':digest(data),'all_payload_hashes_match':True}


def include_project_source(relative):
    """Keep only release sources, never working placement/routing snapshots."""
    parts = tuple(part.lower() for part in relative.parts)
    if '__pycache__' in parts or parts[0] == 'gerbers':
        return False
    if any(part.startswith(('routing_work', 'routing_seed', 'routing_escape_debug', 'route_progress', 'placement_drc'))
           or (part.startswith('placement') and Path(part).suffix.lower() != '.csv')
           for part in parts):
        return False
    if relative.name in {'SHA256SUMS.txt','package_verification.json','schematic_paths.json'}:
        return False
    if parts[0] == 'schematic_preview':
        return relative.as_posix() in {
            'schematic_preview/simcircle_rev_b.pdf',
            'schematic_preview/simcircle_rev_b.png',
            'schematic_preview/simcircle_rev_b.svg'}
    return relative.suffix.lower() in SOURCE_EXTS or relative.name in {
        'fp-lib-table','sym-lib-table','preview_top.png','preview_bottom.png',
        'assembly_top.pdf','assembly_top.png'}


def external_parts_csv(design):
    """One row per authoritative offboard item, separate from PCB SMT purchases."""
    rows = design['external_items']
    fields = ['item','quantity','manufacturer','mpn','connect_to','rating','assembly','source','identity_note']
    require(all(set(row) <= set(fields) for row in rows), 'Unmapped external-item CSV field')
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode('utf8')


def verified_assembly_payload(assembly):
    """Reject stale drawing/positions data before either release ZIP is written."""
    require(assembly['status'] == 'PASS' and not assembly.get('errors')
            and assembly['source_files_unchanged'], 'Assembly export failed or modified sources')
    source_names = {'simcircle_rev_b.kicad_pcb','simcircle_rev_b.kicad_pro','design.json'}
    current = {name:digest(read(HERE/name)) for name in source_names}
    require(assembly['source_sha256'] == current, 'Assembly source board/design/project hashes are stale')
    output_names = {'assembly_positions.csv','assembly_top.pdf','assembly_top.png','assembly_conventions.txt'}
    require(output_names <= set(assembly['output_sha256']), 'Assembly export is missing required output hashes')
    payload = {}
    for name, expected in assembly['output_sha256'].items():
        data = read(HERE/name)
        require(digest(data) == expected, 'Changed assembly output after audit: '+name)
        payload[name] = data
    return payload


def firmware_payload():
    """Preserve relative includes and everything required to compile both sketches."""
    sources = []
    for folder in ('Gravity_Sand','MPU_Visualizer','shared'):
        sources.extend(path for path in (REPO/folder).rglob('*')
                       if path.is_file() and path.suffix.lower() in FIRMWARE_EXTS)
    for name in ('build-revb-firmware.ps1','tests/run-imu-native.ps1',
                 'tests/mpu6050_driver_test.cpp','tests/icm42670_driver_test.cpp',
                 'tests/motion_calibration_test.cpp','tests/motion_health_test.cpp',
                 'tests/arcade_motion_input_test.cpp','tests/tilt_rgb_led_test.cpp',
                 'tests/revb_rgb_disabled_test.cpp','tests/revb_power_test.cpp',
                 'tests/run-revb-power-native.ps1','tests/verify_power_startup.py'):
        sources.append(REPO/name)
    for folder in ('tests/mocks','tests/icm_mocks'):
        sources.extend((REPO/folder).rglob('*.h'))
    payload = {'firmware/'+path.relative_to(REPO).as_posix():read(path) for path in sources}
    # A missing quoted include means an apparently complete archive cannot compile.
    source_set = {path.resolve() for path in sources}
    for path in sources:
        if path.suffix.lower() not in FIRMWARE_EXTS:
            continue
        for include in re.findall(r'^\s*#\s*include\s*"([^\"]+)"', read(path).decode('utf8'), re.M):
            require((path.parent/include).resolve() in source_set,
                    'Firmware archive is missing a local include: '+str(path)+': '+include)
    payload['firmware/README.md'] = (
        '# Rev B firmware sources\n\n'
        'This folder is a standalone source tree for both sketches. No firmware binaries,\n'
        'build caches or external Arduino libraries are bundled. The generated RickrollAsset.h\n'
        'is required by the sketch and is included.\n\n'
        'Install Arduino CLI, Espressif ESP32 core 3.3.12, Adafruit GC9A01A 1.2.0,\n'
        'Adafruit GFX Library 2.0.0 and Adafruit BusIO 1.17.4. Then, from this folder\n'
        'in PowerShell, run:\n\n'
        '```powershell\n'
        './build-revb-firmware.ps1 -Sketch Gravity_Sand\n'
        './build-revb-firmware.ps1 -Sketch MPU_Visualizer\n'
        '```\n\n'
        'These commands compile only and select SIMCIRCLE_REV_B=1, 4 MB flash, QSPI PSRAM\n'
        'and hardware USB CDC. They do not flash a device. Native IMU driver tests can be\n'
        'run with ./tests/run-imu-native.ps1; its Compiler parameter accepts a GCC path.\n'
        'Run ./tests/run-revb-power-native.ps1 for the Rev B diagnostic power adapter.\n'
        'See ../README_FIRMWARE.md and ../reference/firmware_profile.json for hardware\n'
        'limitations, validation results and the 100 mA charger input policy.\n'
    ).encode('ascii')
    return payload


def main():
    board_hash = digest(read(HERE/'simcircle_rev_b.kicad_pcb'))
    drc, logical, fab = report('drc.json'), report('connection_audit.json'), report('fabrication_audit.json')
    manifest, parser = report('export_manifest.json'), report('fabrication_parser_validation.json')
    schematic, erc = report('schematic_net_audit.json'), report('schematic_erc.json')
    require(not drc['violations'] and not drc['unconnected_items'] and not drc['ignored_checks']
            and not drc.get('schematic_parity'), 'Native DRC is not clean')
    require(manifest['board_sha256'] == board_hash and manifest['board_unchanged_during_export']
            and manifest['drc_sha256'] == digest(read(HERE/'drc.json')), 'DRC/export provenance mismatch')
    require(logical['status'] == 'PASS' and logical['board_sha256'] == board_hash, 'Connectivity audit is stale/failed')
    require(logical['design_sha256'] == digest(read(HERE/'design.json')), 'Connectivity design hash is stale')
    require(fab['passed'] and fab['board_sha256'] == board_hash, 'Fabrication audit is stale/failed')
    require(parser['passed'] and parser['board_sha256'] == board_hash
            and parser['auditor_sha256'] == digest(read(HERE/'verify_fabrication.py')), 'Parser validation is stale/failed')
    require(schematic['status'] == 'PASS' and not schematic['errors']
            and schematic['schematic_sha256'] == digest(read(HERE/'simcircle_rev_b.kicad_sch')),
            'Schematic audit is stale/failed')
    require(not erc['ignored_checks'] and all(not sheet.get('violations') for sheet in erc['sheets']), 'Native ERC is not clean')
    assembly = verified_assembly_payload(report('assembly_export_audit.json'))
    ipc_export = report('ipc_export_audit.json')
    require(ipc_export['status'] == 'PASS' and ipc_export['source_files_unchanged']
            and ipc_export['clone_geometry_unchanged'] and ipc_export['only_long_names_aliased'],
            'Lossless IPC export failed or changed source/clone geometry')
    require(ipc_export['board_sha256'] == board_hash, 'IPC export board hash is stale')
    for name, expected in ipc_export['source_sha256'].items():
        require(digest(read(HERE/name)) == expected, 'IPC export source hash is stale: '+name)
    require(ipc_export['helper_sha256'] == digest(read(REPO/'tools'/'export_simcircle_rev_b_ipc.py'))
            and ipc_export['auditor_sha256'] == digest(read(HERE/'verify_fabrication.py')),
            'IPC export helper/auditor provenance is stale')
    require(ipc_export['output_file'] == fab['ipc']['file']
            and ipc_export['output_sha256'] == digest(read(HERE/'gerbers'/fab['ipc']['file']))
            and ipc_export['aliases'] == fab['ipc']['nname_aliases'],
            'IPC export output or resolved alias map differs from fabrication audit')
    for name, expected in fab['export_sha256'].items():
        if name == 'FABRICATION.txt':
            continue  # Generated below from the static specification plus audited counts.
        require(digest(read(HERE/'gerbers'/name)) == expected, 'Changed export after audit: '+name)

    layer_files = [names[0] for names in fab['gerber_layers'].values()]
    drill_files = [item['file'] for item in fab['drills']]
    names = layer_files + drill_files + [fab['ipc']['file']]
    require(len(layer_files) == 9 and len(drill_files) == 2 and len(set(names)) == 12,
            'Expected9 Gerber layers,2 drill files and1 IPC netlist')
    notes = read(HERE/'FABRICATION_NOTES.txt').decode('utf8')
    dims, counts = fab['outline']['dimensions_mm'], fab['drill_counts']
    notes += (f'\nVERIFIED EXPORT SUMMARY\nBoard SHA256: {board_hash}\n'
              f'Outline: {dims[0]:.3f} x {dims[1]:.3f} mm.\n'
              f'Plated drill/slot features: {counts["plated"]}; '
              f'nonplated holes: {counts["nonplated"]}; plated/NPTH slots total: {counts["slots"]}.\n'
              f'IPC physical records: {fab["ipc"]["exported_records"]}.\n'
              f'IPC full-name NNAME aliases: {fab["ipc"]["nname_alias_count"]}; '
              'retain these parameter records for electrical testing.\n')
    write(HERE/'gerbers'/'FABRICATION.txt', notes.encode('utf8'))
    fabrication = {name:read(HERE/'gerbers'/name) for name in names}
    fabrication['FABRICATION.txt'] = notes.encode('utf8')
    first = archive(HERE/'simcircle_rev_b-gerbers.zip', fabrication)

    write(HERE/'offboard_parts.csv', external_parts_csv(report('design.json')))
    project = {}
    for path in HERE.rglob('*'):
        if not path.is_file():
            continue
        relative = path.relative_to(HERE)
        if include_project_source(relative):
            project[relative.as_posix()] = read(path)
    for name, data in fabrication.items():
        project['gerbers/'+name] = data
    project.update(assembly)
    project[first['file']] = read(HERE/first['file'])
    for name in ('export_simcircle_rev_b.ps1','package_simcircle_rev_b.py',
                 'export_simcircle_rev_b_assembly.py','export_simcircle_rev_b_ipc.py','build_simcircle_rev_b.py',
                 'route_simcircle_rev_b.py','build_simcircle_rev_b_schematic.py',
                 'finalize_simcircle_rev_b.py','normalize_simcircle_rev_b.py',
                 'import_simcircle_rev_b_routing.py'):
        path = REPO/'tools'/name
        if path.is_file():
            project['source_tools/'+name] = read(path)
    project['source_tools/README.txt'] = (
        'These scripts preserve build/export provenance. They assume the original SimCircle\n'
        'repository layout. Open simcircle_rev_b.kicad_pro at the archive root to edit the\n'
        'self-contained native PCB/schematic project. The firmware/ directory preserves\n'
        'both sketches, their local dependencies and the Rev B compile script; see its README.\n'
        'The assembly exporter uses system Python with PyMuPDF plus KiCad 10 Python/CLI.\n'
        'export_simcircle_rev_b.ps1 accepts -SystemPython to select that Python executable.\n'
        'The IPC helper preserves long net names with explicit NNAME records and an\n'
        'independent point-by-point comparison; see ipc_export_audit.json. The routing/\n'
        'folder retains native input, DSN/SES and reproduction hashes, without the router binary.\n'
        'Routing/placement working snapshots and compiled firmware are excluded.\n').encode('ascii')
    firmware = firmware_payload()
    project.update(firmware)
    checksums = ''.join(f'{digest(data)}  {name}\n' for name,data in sorted(project.items()))
    write(HERE/'SHA256SUMS.txt', checksums.encode('ascii'))
    project['SHA256SUMS.txt'] = checksums.encode('ascii')
    second = archive(HERE/'simcircle_rev_b-project.zip', project)
    result = {'package_verification':'PASS','board_sha256':board_hash,'archives':[first,second],
              'research_PDFs_excluded':True,'routing_placement_intermediates_excluded':True,
              'assembly_export_verified':True,'assembly_output_entries':len(assembly),
              'ipc_full_net_names_verified':True,'ipc_nname_alias_count':ipc_export['alias_count'],
              'firmware_source_entries':len(firmware),'manufacturing_payload_entries':len(fabrication)}
    write(HERE/'package_verification.json', (json.dumps(result,indent=2)+'\n').encode('utf8'))
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
