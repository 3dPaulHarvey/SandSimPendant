"""Export IPC-D-356 with lossless long-name aliases using KiCad 10.0.6.

Run with KiCad's bundled Python. Only a disposable board copy has its long
net names replaced by deterministic short aliases before native export. The
original PCB is never saved. NNAME records retain exact full names, and the
independent fabrication auditor compares every exported point to that PCB.

KiCad 10.0.6 silently shortens long net names; KiCad 10.0.7 added NNAME:
https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.7/pcbnew/exporters/export_d356.cpp
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import pcbnew as p


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT/'hardware'/'pcb'/'simcircle_rev_b'
AUDITOR = DEFAULT_DIR/'verify_fabrication.py'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def alias_map(net_names):
    """Reserve every original canonical token; change only names over 14 chars."""
    reserved = {name.upper() for name in net_names} | {'N/C'}
    aliases = {}
    counter = 0
    digits = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    for name in sorted(name for name in net_names if len(name) > 14):
        require(len(name) <= 58 and re.fullmatch(r'[!-~]+', name),
                'Full IPC NNAME must fit 58 printable nonspace ASCII characters: '+name)
        while True:
            require(counter < 36**4, 'Exhausted five-character IPC alias space')
            value = counter
            suffix = ''
            for _ in range(4):
                suffix = digits[value % 36] + suffix
                value //= 36
            counter += 1
            alias = 'M' + suffix
            if alias not in reserved:
                break
        reserved.add(alias)
        aliases[alias] = name
    return aliases


def without_net_names(text):
    """Keep the entire native serialization, including net codes and geometry."""
    return re.sub(r'(\(net\s+(?:\d+\s+)?)"(?:\\.|[^"\\])*"(?=\))',
                  lambda match: match[1] + '"<NETNAME>"', text)


def export(board_path, output_path, report_path, cli):
    board_path, output_path, report_path = map(Path, (board_path, output_path, report_path))
    source_paths = [board_path]
    if board_path.with_suffix('.kicad_pro').exists():
        source_paths.append(board_path.with_suffix('.kicad_pro'))
    sources = {path.name:path.read_bytes() for path in source_paths}
    source_hashes = {name:digest(data) for name,data in sources.items()}
    audit = {'status':'FAIL','board_sha256':source_hashes[board_path.name],
             'source_sha256':source_hashes,'helper_sha256':digest(Path(__file__).read_bytes()),
             'auditor_sha256':digest(AUDITOR.read_bytes()),'kicad_version':p.Version()}
    try:
        source_board = p.LoadBoard(str(board_path))
        names = {net.GetNetname() for net in source_board.GetNetsByNetcode().values()
                 if net.GetNetname()}
        aliases = alias_map(names)
        replacements = {name:alias for alias,name in aliases.items()}
        with tempfile.TemporaryDirectory(prefix='simcircle-revb-ipc-') as folder:
            work = Path(folder)
            clone_path = work/board_path.name
            for name,data in sources.items():
                (work/name).write_bytes(data)
            clone = p.LoadBoard(str(clone_path))
            # Normalize both snapshots through the same serializer. No routed
            # object, pad, footprint, zone, origin, stackup or net code is edited.
            p.SaveBoard(str(clone_path), clone)
            before = clone_path.read_text(encoding='utf8')
            renamed = []
            for net in clone.GetNetsByNetcode().values():
                name = net.GetNetname()
                if name in replacements:
                    net.SetNetname(replacements[name])
                    renamed.append(name)
            require(set(renamed) == set(replacements) and len(renamed) == len(replacements),
                    'Clone net table does not match the exact alias source names')
            p.SaveBoard(str(clone_path), clone)
            after = clone_path.read_text(encoding='utf8')
            geometry_before, geometry_after = without_net_names(before), without_net_names(after)
            require(geometry_before == geometry_after,
                    'Temporary alias conversion changed native serialization beyond net names')
            # Re-load the saved clone rather than trusting in-memory references.
            reloaded = p.LoadBoard(str(clone_path))
            actual_names = {net.GetNetname() for net in reloaded.GetNetsByNetcode().values()
                            if net.GetNetname()}
            require(actual_names == (names-set(replacements)) | set(aliases),
                    'Saved alias clone has missing, duplicate or unexpected net names')
            raw_ipc = work/'native_aliases.d356'
            command = [str(cli),'pcb','export','ipcd356','-o',str(raw_ipc),str(clone_path)]
            completed = subprocess.run(command, capture_output=True, text=True, timeout=120)
            require(completed.returncode == 0, 'Native IPC export failed: '+completed.stdout+completed.stderr)
            raw = raw_ipc.read_bytes()
            lines = raw.decode('ascii').splitlines()
            require(not any(re.match(r'^P\s+NNAME', line) for line in lines),
                    'Native alias clone unexpectedly required additional NNAME mappings')
            record_index = next(i for i,line in enumerate(lines) if line.startswith(('317','327','367')))
            # Match KiCad 10.0.7's fixed-column NNAME layout. The full name fits
            # columns 15-72; padding extends each parameter to 80 columns.
            declarations = [f'P  NNAME{alias:<5} {name:<66}' for alias,name in aliases.items()]
            header = [] if any(line.rstrip() == 'P  IMAGE PRIMARY' for line in lines[:record_index]) else ['P  IMAGE PRIMARY']
            lines[record_index:record_index] = header + declarations
            candidate = work/'lossless.d356'
            data = ('\n'.join(lines)+'\n').encode('ascii')
            candidate.write_bytes(data)

            spec = importlib.util.spec_from_file_location('independent_fabrication_auditor', AUDITOR)
            verifier = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(verifier)
            ipc = verifier.read_ipc(candidate, source_board)
            require(not verifier.ERRORS, 'Independent IPC comparison failed: '+repr(verifier.ERRORS))
            require(ipc['nname_aliases'] == aliases, 'Independent parser resolved a different alias mapping')
            require(all(path.read_bytes() == sources[path.name] for path in source_paths),
                    'Source PCB/project changed during IPC export')
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(data)
            require(output_path.read_bytes() == data, 'IPC output did not persist unchanged')
            audit.update({'status':'PASS','source_files_unchanged':True,
                          'only_long_names_aliased':True,'clone_geometry_unchanged':True,
                          'clone_geometry_sha256':digest(geometry_before.encode('utf8')),
                          'raw_native_ipc_sha256':digest(raw),'aliases':aliases,'alias_count':len(aliases),
                          'output_file':output_path.name,'output_sha256':digest(data),
                          'independent_ipc_audit':ipc,
                          'compatibility_method':'Temporary clone renames only nets longer than 14 characters; native KiCad exports all geometry; explicit NNAME records restore exact names. No mapping is inferred from truncated native output.'})
    except Exception as exc:
        audit['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(audit,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'status':audit['status'],'alias_count':audit['alias_count'],
                      'singleton_nc_net_count':ipc['singleton_nc_net_count'],
                      'records':ipc['exported_records'],'output':str(output_path)},indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board',type=Path,default=DEFAULT_DIR/'simcircle_rev_b.kicad_pcb')
    parser.add_argument('--output',type=Path,default=DEFAULT_DIR/'gerbers'/'simcircle_rev_b.d356')
    parser.add_argument('--report',type=Path,default=DEFAULT_DIR/'ipc_export_audit.json')
    parser.add_argument('--kicad-cli',type=Path,default=Path(sys.executable).with_name('kicad-cli.exe'))
    args = parser.parse_args()
    export(args.board.resolve(),args.output.resolve(),args.report.resolve(),args.kicad_cli)
