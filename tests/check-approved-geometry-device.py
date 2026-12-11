"""Check the approved 29-scene catalog and mature selected scenes over USB.

Temporarily uses fixed gravity to keep a moving prototype from interrupting the
measurement. Restores live IMU and the original automatic-saver setting.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import time

import serial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True)
    parser.add_argument('--visualizers', action='store_true', help='Measure the four approved visualizers instead of the geometry pair')
    parser.add_argument('--fish', action='store_true', help='Measure the four approved fish scenes, including the 120-dot triplet')
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    if args.output_dir is None:
        args.output_dir = Path('build/approved-fish' if args.fish else 'build/fish-review' if args.visualizers else 'build/approved-geometry')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('device_monitor', Path(__file__).with_name('check-rickroll-device.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr, port.rts, port.port = True, False, args.port
    original_auto, restored = None, False
    catalog = []
    wanted = ({'fish-koi-triplet': 120, 'fish-manta-glide': 98,
               'fish-seahorse-waltz': 63, 'fish-lanternfish': 65} if args.fish else
              {'visualizer-jellyfish': 108, 'visualizer-magnetic-storm': 112,
               'visualizer-liquid-mirror': 120, 'visualizer-supernova': 120}
              if args.visualizers else {'geometry-gyroscope': 96, 'geometry-torus-knot': 108})
    measured = 0
    with (args.output_dir / 'device.log').open('w', encoding='utf-8') as log:
        monitor = module.Monitor(port, log)
        monitor.deadline = monitor.started + 145
        try:
            port.open()
            monitor.collect(4.5)
            assert monitor.auto is not None, 'Missing automatic-saver telemetry'
            original_auto = monitor.auto
            monitor.set_auto(False)
            monitor.command('w4')
            for _ in range(30):
                mark = len(monitor.records)
                monitor.command('z')
                monitor.wait(lambda: monitor.rows('SAVER enter ', mark) or monitor.rows('SAVER effect=', mark), 1, 'scene acknowledgement')
                rows = monitor.rows('SAVER enter ', mark) + monitor.rows('SAVER effect=', mark)
                effect = rows[-1]['fields']['effect']
                if catalog and effect == catalog[0]:
                    break
                assert effect not in catalog, 'Scene cycle repeated before wrapping'
                catalog.append(effect)
                if effect not in wanted:
                    continue
                # Include the birth/removal interval and the final fade. This
                # also handles a complete triplet following a sparse fish.
                initial_dots = int(rows[-1]['fields']['count'].rstrip('.'))
                monitor.collect(max(6, abs(initial_dots - wanted[effect]) * .22 + 2))
                mature_mark = len(monitor.records)
                monitor.collect(3)
                scenes = monitor.rows('SCENE ', mature_mark)
                assert scenes and all(row['fields'].get('state') == 'saver'
                                      and row['fields'].get('effect') == effect
                                      and int(row['fields']['dots']) == wanted[effect]
                                      and row['fields'].get('alpha') == '0' for row in scenes), 'Incomplete or interrupted selected scene'
                perf = monitor.rows('PERF ', mature_mark)
                assert perf and all(float(row['fields']['fps']) >= 50 for row in perf), 'Selected scene frame rate below 50 FPS'
                monitor.passed(effect + ' complete population and stable rendering',
                               dots=wanted[effect], min_fps=min(float(row['fields']['fps']) for row in perf),
                               max_draw_us=max(int(row['fields']['drawMax'].removesuffix('us')) for row in perf))
                measured += 1
            assert len(catalog) == 29, 'Expected exactly 29 device scenes'
            assert set(wanted).issubset(catalog)
            assert measured == len(wanted), 'Not all selected scenes were measured'
            assert not any(effect in catalog for effect in ('geometry-octahedron', 'geometry-tetrahedra', 'geometry-dodecahedron'))
            assert 'visualizer-signal-glitch' not in catalog
            assert 'fish-silver-shoal' not in catalog and 'fish-koi-duet' not in catalog
            assert {'fish-koi-triplet', 'fish-manta-glide', 'fish-seahorse-waltz', 'fish-lanternfish'}.issubset(catalog)
            monitor.passed('29-scene catalog includes the selected fish and excludes dismissed designs')
            mark = len(monitor.records)
            monitor.command('w')
            monitor.fluid(mark)
            monitor.passed('selected scene wakes into fluid')
        finally:
            if port.is_open and original_auto is not None:
                monitor.cleaning = True
                monitor.deadline = time.monotonic() + 7
                monitor.command('w0')
                monitor.set_auto(original_auto)
                monitor.collect(4.2)
                restored = monitor.auto == original_auto
            if port.is_open:
                port.close()
            (args.output_dir / 'device-summary.json').write_text(json.dumps({
                'restored': restored, 'original_auto': original_auto, 'catalog': catalog,
                'checks': monitor.checks, 'faults': monitor.faults,
                'error_baseline': monitor.error_baseline, 'error_latest': monitor.error_latest,
                'records': monitor.records,
            }, indent=2) + '\n')
        assert restored and not monitor.faults
        assert monitor.error_latest == monitor.error_baseline, 'IMU errors increased'
        print('PASS approved scenes, catalog, rendering, fluid wake and restored live controls')


if __name__ == '__main__':
    main()
