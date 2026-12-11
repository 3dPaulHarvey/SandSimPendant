"""Prove that the export auditor rejects representative corrupted outputs.

Works entirely in a temporary directory; never edits the board or real exports.
Run with KiCad's bundled Python after a successful fabrication audit.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--board', type=Path, default=HERE/'simcircle_rev_b.kicad_pcb')
parser.add_argument('--exports', type=Path, default=HERE/'gerbers')
parser.add_argument('--report', type=Path, default=HERE/'fabrication_parser_validation.json')
args = parser.parse_args()


def replace_first(path, pattern, replacement):
    data = path.read_text(encoding='utf8')
    changed, count = re.subn(pattern, replacement, data, count=1, flags=re.M)
    assert count == 1 and changed != data, f'Mutation did not apply: {pattern}'
    path.write_text(changed, encoding='utf8')


cases = [
    ('missing_drill_hit', '*-PTH.drl', r'^X[^\nG]*\n', ''),
    ('incorrect_drill_tool', '*-PTH.drl', r'^T1C[\d.]+$', 'T1C0.987'),
    ('incorrect_slot_endpoint', '*-PTH.drl', r'G85X[+-]?[\d.]+', 'G85X999.0'),
    ('incorrect_plating', '*-NPTH.drl', r'TF.FileFunction,NonPlated,', 'TF.FileFunction,Plated,'),
    ('incorrect_ipc_net', '*.d356', r'^(327).{14}', r'\g<1>WRONG_NET     '),
    ('incorrect_smd_access', '*.d356', r'A01X', 'A02X'),
    ('missing_paste_function', '*.gtp', r'Paste,Top', 'Paste,Bot'),
    ('incorrect_outline', '*.gm1', r'X[+-]?\d+Y', 'X999000000Y'),
    ('missing_nname_alias', '*.d356', r'^P  NNAME[^\n]*\n', ''),
    ('incorrect_nname_target', '*.d356', r'^(P  NNAME.{5} )[^\n]*', r'\g<1>WRONG_FULL_NET'),
    ('malformed_nname_alias', '*.d356', r'^P  NNAME.{5} ', 'P  NNAMEBADALIAS '),
    ('duplicate_nname_alias', '*.d356', r'^P  NNAME[^\n]*\n', r'\g<0>\g<0>'),
    ('nname_alias_shadows_real_net', '*.d356', r'^P  NNAME.{5} ', 'P  NNAMEGND   '),
]


def alias_mutation(path, case):
    """Corrupt the alias relationships, not a guessed truncated net token."""
    data = path.read_text(encoding='utf8')
    declarations = list(re.finditer(r'^P  NNAME([!-~]{1,5}) * ([!-~]{1,58}) *$', data, re.M))
    assert len(declarations) >= 2, 'Alias tests require at least two explicit NNAME declarations'
    first, second = declarations[:2]
    alias1, name1 = first.groups()
    alias2, _ = second.groups()
    if case == 'duplicate_nname_target':
        changed = data[:second.start()] + f'P  NNAME{alias2:<5} {name1}' + data[second.end():]
    elif case == 'truncated_nname_target':
        assert len(name1) > 14
        changed = data[:first.start()] + f'P  NNAME{alias1:<5} {name1[:14]}' + data[first.end():]
    elif case == 'undefined_nname_reference':
        changed, count = re.subn(r'^(3[126]7)' + re.escape(f'{alias1:<14}'),
                                 lambda m: m[1] + f'{"ZZZZZ":<14}', data, count=1, flags=re.M)
        assert count == 1
    elif case == 'merged_singleton_nc_nets':
        assert name1.startswith('unconnected-(') and second[2].startswith('unconnected-(')
        # Merge the second singleton into the first and remove its declaration;
        # mere absence-of-unused-alias checks cannot detect this corruption.
        changed = data[:second.start()] + data[second.end():]
        changed, count = re.subn(r'^(3[126]7)' + re.escape(f'{alias2:<14}'),
                                 lambda m: m[1] + f'{alias1:<14}', changed, flags=re.M)
        assert count == 1
        changed = changed.replace('\n\n', '\n')
    else:
        raise AssertionError(case)
    assert changed != data
    path.write_text(changed, encoding='utf8')


alias_cases = ['duplicate_nname_target','truncated_nname_target',
               'undefined_nname_reference','merged_singleton_nc_nets']
results = []
with tempfile.TemporaryDirectory(prefix='simcircle-revb-audit-') as temp:
    root = Path(temp)
    for name, glob, pattern, replacement in [('baseline',None,None,None)] + cases + [
            (name,'*.d356',None,None) for name in alias_cases]:
        exports = root/name
        shutil.copytree(args.exports, exports)
        if glob:
            candidates = list(exports.glob(glob))
            assert len(candidates) == 1, (glob, candidates)
            if name in alias_cases:
                alias_mutation(candidates[0], name)
            else:
                replace_first(candidates[0], pattern, replacement)
        report = root/(name+'.json')
        completed = subprocess.run([sys.executable, str(HERE/'verify_fabrication.py'),
            '--board', str(args.board.resolve()), '--exports', str(exports),
            '--report', str(report)], capture_output=True, text=True)
        data = json.loads(report.read_text(encoding='utf8'))
        accepted = completed.returncode == 0 and data.get('passed') is True
        success = accepted if name == 'baseline' else not accepted
        if name == 'baseline':
            assert data['ipc']['nname_alias_count'] >= 2, 'No alias support exercised by baseline'
            assert data['ipc']['singleton_nc_net_count'] == 37, 'Rev B singleton NC nets are missing'
        results.append({'case':name,'expected_acceptance':name=='baseline',
                        'accepted':accepted,'passed':success,'error_count':len(data.get('errors',[]))})
        assert success, (name, completed.stdout, completed.stderr)
output = {'passed':True,'board_sha256':hashlib.sha256(args.board.read_bytes()).hexdigest(),
          'auditor_sha256':hashlib.sha256((HERE/'verify_fabrication.py').read_bytes()).hexdigest(),
          'cases':results}
args.report.write_text(json.dumps(output,indent=2)+'\n',encoding='utf8')
print(json.dumps(output,indent=2))
