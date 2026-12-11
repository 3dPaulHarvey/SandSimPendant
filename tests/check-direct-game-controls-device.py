"""Check flight controls, Bullet Hell boost, and Tetris falling/rotation.

Fixed tilt checks establish mounted positions and rate endpoints; native tests
cover intermediate inputs and single-tick response. Restore live IMU and the
original automatic screensaver setting. Never change power or calibration.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import time
import serial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='COM39')
    parser.add_argument('--output-dir', type=Path, default=Path('build/direct-game-controls'))
    args = parser.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('monitor', Path(__file__).with_name('check-rickroll-device.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr, port.rts, port.port = True, False, args.port
    original_auto, restored = None, False
    with (out / 'device.log').open('w', encoding='utf-8') as log:
        monitor = module.Monitor(port, log)
        monitor.deadline = monitor.started + 65

        def action(command, prefix, expected, game):
            mark = len(monitor.records)
            monitor.command(command)
            monitor.wait(lambda: monitor.rows(prefix, mark), 1, 'game button action')
            fields = monitor.rows(prefix, mark)[-1]['fields']
            assert fields['game'] == game and fields['action'] in expected, fields
            assert fields['accepted'] == ('0' if fields['action'] == 'ignored' else '1'), fields
            return fields

        try:
            port.open()
            monitor.collect(4.5)
            assert monitor.auto is not None
            original_auto = monitor.auto
            monitor.set_auto(False)
            for command in ('A1', 'A3'):
                # Align entry just after a periodic report, so the next game
                # sample measures cruising speed rather than the first 200ms.
                sync_mark = len(monitor.records)
                monitor.wait(lambda: monitor.rows('IMU mode=', sync_mark), 2.5, 'next telemetry interval')
                mark = len(monitor.records)
                monitor.command(command)
                monitor.collect(2.3)
                rows = monitor.rows('ASTEROIDS state=', mark)
                assert rows, 'Missing Asteroids telemetry'
                state = rows[-1]['fields']
                assert state['paused'] == '0' and 47 <= float(state['speed']) <= 48.1 and state['fired'] == '0', state
                # Asteroids' existing vector renderer was measured at 39–60
                # FPS. Its busier rock field is not the 50+ FPS Bullet Hell case.
                assert float(state['fps']) >= 35, state
                monitor.passed(command + ' slower 48px/s tilt travel cap', state=state)
            mark = len(monitor.records)
            monitor.command('A0')
            monitor.collect(2.1)
            rows = monitor.rows('ASTEROIDS state=', mark)
            assert rows and all(r['fields']['paused'] == '0' for r in rows)
            monitor.passed('Asteroids live sensor control active')
            for command, x, y in [('B1', -80*math.sin(1.15), 80*math.cos(1.15)),
                                  ('B3', 80*math.sin(1.15), 80*math.cos(1.15)),
                                  ('B2', 0, 64), ('B4', 0, 106)]:
                sync_mark = len(monitor.records)
                monitor.wait(lambda: monitor.rows('IMU mode=', sync_mark), 2.5, 'next telemetry interval')
                mark = len(monitor.records)
                monitor.command(command)
                monitor.collect(2.1)
                rows = monitor.rows('BULLETHELL state=', mark)
                assert rows, 'Missing Bullet Hell telemetry'
                state = rows[-1]['fields']
                assert abs(float(state['x']) - x) < .11 and abs(float(state['y']) - y) < .11, state
                assert state['paused'] == '0' and state['fire'] == '0' and state['fired'] == '0', state
                assert float(state['boost']) == (1.8 if command == 'B2' else 1.0), state
                assert float(state['fps']) >= 50, state
                assert not monitor.rows('BULLETHELL evade ', mark)
                monitor.passed(command + ' smoothed mounted position, forward boost and manual-only fire', state=state)

            monitor.command('B4')
            action('n', 'ARCADE secondary source=serial ', ('fire-pulse',), 'bullet-hell')
            monitor.collect(.3)
            bomb = action('e', 'ARCADE primary source=serial ', ('bomb',), 'bullet-hell')
            assert int(bomb['shots_fired']) > 0
            monitor.passed('Bullet Hell fire and bomb remain available')

            for command, drop_tilt, rate in [('T4', 1, 1.25), ('T2', -1, 3.75), ('T1', 0, 1.25)]:
                mark = len(monitor.records)
                monitor.command(command)
                monitor.collect(2.1)
                rows = monitor.rows('TETRIS score=', mark)
                assert rows, 'Missing Tetris telemetry'
                state = rows[-1]['fields']
                assert float(state['dropTilt']) == drop_tilt and float(state['fallRate']) == rate, state
                assert state['paused'] == '0' and float(state['fps']) >= 50, state
                assert not monitor.rows('SAVER enter ', mark)
                monitor.passed(command + ' one-way bounded fall rate', state=state)

            for attempt in range(6):
                monitor.command('T4')
                secondary = action('n', 'ARCADE secondary source=serial ', ('rotate', 'ignored'), 'tetris')
                assert int(secondary['score'].rstrip(';')) == 0, 'Randomize dropped the piece'
                if secondary['action'] == 'rotate':
                    break
            else:
                raise AssertionError('Could not test Randomize rotation on a nonsquare piece')
            primary = action('e', 'ARCADE primary source=serial ', ('hard-drop',), 'tetris')
            assert int(primary['score'].rstrip(';')) > int(secondary['score'].rstrip(';')), 'Explode did not drop the piece'
            monitor.passed('Tetris Randomize rotates and Explode hard-drops')

            mark = len(monitor.records)
            monitor.command('T0')
            monitor.collect(2.1)
            rows = monitor.rows('TETRIS score=', mark)
            assert rows and all(r['fields']['paused'] == '0' for r in rows)
            monitor.passed('Tetris live sensor control active without shake-recovery gate')

            mark = len(monitor.records)
            monitor.command('B0')
            monitor.collect(2.1)
            rows = monitor.rows('BULLETHELL state=', mark)
            assert rows and all(r['fields']['paused'] == '0' for r in rows)
            monitor.passed('Bullet Hell live sensor control active')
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
            (out / 'device-summary.json').write_text(json.dumps({
                'restored': restored, 'original_auto': original_auto, 'checks': monitor.checks,
                'faults': monitor.faults, 'error_baseline': monitor.error_baseline,
                'error_latest': monitor.error_latest, 'records': monitor.records,
            }, indent=2) + '\n')
        assert restored and not monitor.faults
        assert monitor.error_latest == monitor.error_baseline, 'IMU errors increased'
        print('PASS responsive flight, Bullet Hell smoothing/boost, Tetris fall boost and rotate/drop buttons, and restored live controls')


if __name__ == '__main__':
    main()
