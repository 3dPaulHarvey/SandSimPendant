"""Parse the isolated host probe; accept Windows PowerShell UTF-16 logs."""
import csv
import io
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2] / 'build' / 'screensaver-preview'
raw = (root / 'size-probe.log').read_bytes()
encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
lines = raw.decode(encoding).splitlines()
csv_lines = [line for line in lines if line.startswith('count,') or (line and line[0].isdigit())]
rows = list(csv.DictReader(io.StringIO('\n'.join(csv_lines))))
assert len(rows) == 12, f'Expected 12 scenarios, found {len(rows)}'
for row in rows:
    for key, value in list(row.items()):
        if key != 'layout':
            row[key] = int(value) if key == 'count' else float(value)
summary = {
    'scope': 'Host-only isolated neighbor search plus density/contact arithmetic. Mixed version is not the complete fluid solver and does not establish MCU FPS.',
    'method': 'Same nominal RMS radius 6px, 16 layouts per case; median of five alternating benchmark runs. Candidate bins use maximum interaction radius. Binned sets checked exactly against brute force.',
    'rows': rows,
    'full_uniform_solver_baseline': [line for line in lines if line.startswith('UNIFORM_SOLVER')],
    'firmware_constraints': [
        'The production solver has one global radius, interaction support, minimum separation, wall boundary, and density tuning.',
        'The production renderer accepts one global radius and does not store per-particle rotation.',
        'The production simulation exposes only const particles and configure/reset cannot preserve arbitrary saver positions.',
        'A true mixed-radius solver needs pair-dependent support/separation, conservative neighbor coverage, per-body wall constraints, and density/mass/timestep review.'
    ],
    'recommendation': 'Preview mixed sizes as an experiment. For the first firmware implementation, import current positions/count/colors and retain visual angles, use a common RMS physical radius, and smoothly blend visual sizes while physics runs. This probe does not justify a hardware frame-rate claim.'
}
(root / 'size-probe-summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
print(f'Parsed {len(rows)} isolated kernel scenarios; mixed overhead {min(row["kernel_change_pct"] for row in rows):.1f}% to {max(row["kernel_change_pct"] for row in rows):.1f}% on this host.')
