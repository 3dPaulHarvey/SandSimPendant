"""Check mounted game controls and tilt-following Rickroll on uploaded firmware.

Native renderer tests verify pixel direction. This USB check verifies matching
input mapping, mode transitions, playback, and restoration of live tilt/auto.
Tilt the device during the repeated clips to inspect physical video rotation.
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
    parser.add_argument('--output-dir', type=Path, default=Path('build/com39-orientation'))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('rickroll_monitor', Path(__file__).with_name('check-rickroll-device.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr, port.rts, port.port = True, False, args.port
    original_auto = None
    restored = False
    with (args.output_dir / 'device.log').open('w', encoding='utf-8') as log:
        monitor = module.Monitor(port, log)
        monitor.deadline = monitor.started + 65
        try:
            port.open()
            monitor.collect(4.5)
            monitor.wait(lambda: monitor.auto is not None and monitor.rows('IMU mode='), 3, 'application telemetry')
            original_auto = monitor.auto
            monitor.set_auto(False)
            monitor.command('w0')
            for command, label, expect in (
                ('B2', 'panel left advances and fires left', lambda f: f['fire'] == '1' and abs(float(f['y'])-64) < 2),
                ('B4', 'panel right retreats without auto-fire', lambda f: f['fire'] == '0' and abs(float(f['y'])-106) < 2),
                ('B3', 'panel up steers upward along right arc', lambda f: float(f['x']) > 60 and f['fire'] == '0'),
                ('B1', 'panel down steers downward along right arc', lambda f: float(f['x']) < -60 and f['fire'] == '0'),
            ):
                mark = len(monitor.records)
                monitor.command(command)
                monitor.collect(2.35)  # Fresh run remains inside its 2.4 s shield.
                rows = monitor.rows('BULLETHELL state=', mark)
                assert any(expect(r['fields']) for r in rows), label + ': unexpected local game coordinates'
                assert monitor.rows('ARCADE orientation=ccw90 ', mark), 'Missing mounted orientation acknowledgement'
                monitor.passed(label, samples=[r['line'] for r in rows])
            for command in ('T3', 'T2'):
                mark = len(monitor.records)
                monitor.command(command)
                monitor.collect(2.4)
                assert monitor.rows('TETRIS ', mark), 'No running Tetris telemetry'
                assert monitor.rows('ARCADE orientation=ccw90 ', mark), 'Tetris orientation not acknowledged'
                assert not monitor.rows('SAVER enter ', mark), 'Game unexpectedly entered screensaver'
                monitor.passed('Tetris mounted controls and rendering: ' + command)
            monitor.command('w0')
            monitor.collect(.8)
            for attempt in range(4):
                mark = len(monitor.records)
                monitor.command('K')
                monitor.wait(lambda: monitor.rows('RICKROLL enter reason=serial ', mark), 1, 'clip entry')
                monitor.wait(lambda: monitor.rows('RICKROLL exit reason=timeout;', mark), 3.7, 'three-second clip completion')
                assert monitor.rows('RICKROLL orientation=gravity ', mark), 'No tilt-following orientation acknowledgement'
                monitor.collect(.4)
                monitor.passed('tilt-following Rickroll playback ' + str(attempt+1))
        finally:
            if port.is_open and original_auto is not None:
                monitor.cleaning = True
                monitor.deadline = time.monotonic() + 8
                monitor.command('w0')
                monitor.set_auto(original_auto)
                monitor.collect(4.5)
                restored = monitor.auto == original_auto
            if port.is_open:
                port.close()
            (args.output_dir / 'device-summary.json').write_text(json.dumps({
                'restored': restored, 'original_auto': original_auto,
                'checks': monitor.checks, 'faults': monitor.faults,
                'error_baseline': monitor.error_baseline, 'error_latest': monitor.error_latest,
                'records': monitor.records,
            }, indent=2) + '\n')
        assert restored and not monitor.faults
        print('PASS mounted controls, Tetris, four clips, and restored live tilt/automatic saver')


if __name__ == '__main__':
    main()
