"""Verify manual fire, Asteroids boost, and Bullet Hell bombs on a prototype.

Uses serial equivalents under fixed tilt, then restores live IMU and the
original automatic-saver setting. No power or calibration commands are sent.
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
    parser.add_argument('--output-dir', type=Path, default=Path('build/manual-shooters'))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('device_monitor', Path(__file__).with_name('check-rickroll-device.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr, port.rts, port.port = True, False, args.port
    original_auto, restored = None, False
    with (args.output_dir / 'device.log').open('w', encoding='utf-8') as log:
        monitor = module.Monitor(port, log)
        monitor.deadline = monitor.started + 40

        def primary(game, expected):
            mark = len(monitor.records)
            monitor.command('e')
            monitor.wait(lambda: monitor.rows('ARCADE primary source=serial ', mark), 1, 'primary action')
            fields = monitor.rows('ARCADE primary source=serial ', mark)[-1]['fields']
            assert fields['game'] == game
            assert fields['action'] == expected and fields['accepted'] == '1'
            return fields

        def tetris_rotate(allow_square=False):
            mark = len(monitor.records)
            monitor.command('n')
            monitor.wait(lambda: monitor.rows('ARCADE secondary source=serial ', mark), 1, 'Tetris rotation')
            fields = monitor.rows('ARCADE secondary source=serial ', mark)[-1]['fields']
            assert fields['game'] == 'tetris'
            assert (fields['action'] == 'rotate' and fields['accepted'] == '1') or (
                allow_square and fields['action'] == 'ignored' and fields['accepted'] == '0')
            return fields

        try:
            port.open()
            monitor.collect(4.5)
            assert monitor.auto is not None, 'Missing automatic-saver telemetry'
            original_auto = monitor.auto
            monitor.set_auto(False)
            monitor.command('w4')
            for command, game, prefix in (('A4', 'asteroids', 'ASTEROIDS'), ('B2', 'bullet-hell', 'BULLETHELL')):
                mark = len(monitor.records)
                monitor.command(command)
                monitor.wait(lambda: monitor.rows(prefix + ' enter reason=serial ', mark), 1, 'shooter entry')
                # Asteroids thrust / mounted Bullet Hell forward tilt formerly fired.
                # Stay inside launch protection while proving these no longer shoot.
                # Boost does not clear rocks or extend the entry shield. Keep
                # the Asteroids checks short enough to finish under that shield.
                monitor.collect(1.0 if game == 'asteroids' else 1.9)
                expected_primary = 'boost' if game == 'asteroids' else 'bomb'
                action = primary(game, expected_primary)
                assert int(action['shots_fired']) == 0, 'Tilt still fires automatically'
                if game == 'asteroids':
                    assert action['threats_after'] == action['threats_before'], 'Boost removed rocks'
                    check = ' tilt stays silent and Explode boosts without clearing rocks'
                else:
                    assert int(action['threats_after']) < int(action['threats_before']), 'Bomb did not clear any real threats'
                    check = ' tilt stays silent and Explode clears enemies'
                monitor.passed(game + check,
                               threats_before=int(action['threats_before']), threats_after=int(action['threats_after']))
                fire_mark = len(monitor.records)
                monitor.command('n')
                monitor.wait(lambda: monitor.rows('ARCADE secondary source=serial ', fire_mark), 1, 'manual fire pulse')
                fire = monitor.rows('ARCADE secondary source=serial ', fire_mark)[-1]['fields']
                assert fire['game'] == game and fire['action'] == 'fire-pulse' and fire['accepted'] == '1'
                monitor.collect(.4)
                after_fire = primary(game, expected_primary)
                assert int(after_fire['shots_fired']) > 0, 'Randomize failed to shoot'
                monitor.collect(.65)
                stopped = primary(game, expected_primary)
                assert stopped['shots_fired'] == after_fire['shots_fired'], 'Fire continued after manual pulse expired'
                assert not monitor.rows(prefix + ' exit ', mark), 'A button action exited the game'
                monitor.passed(game + ' Randomize fires then stops, alternate action keeps the game running',
                               shots_fired=int(stopped['shots_fired']))

            # A square legitimately ignores rotation. Restart the diagnostic
            # run a bounded number of times so rotation and drop can be checked
            # on an otherwise empty board without a random square rotation.
            for attempt in range(8):
                mark = len(monitor.records)
                monitor.command('T4')
                monitor.wait(lambda: monitor.rows('TETRIS enter reason=serial ', mark), 1, 'Tetris entry')
                retained_mark = len(monitor.records)
                rotation = tetris_rotate(allow_square=True)
                if rotation['action'] == 'rotate':
                    break
            else:
                raise AssertionError('No rotatable Tetris piece after eight diagnostic restarts')
            exploded = primary('tetris', 'hard-drop')
            assert int(exploded['score'].rstrip(';')) > int(rotation['score'].rstrip(';')), 'Explode did not drop the piece'
            assert not monitor.rows('TETRIS exit ', retained_mark), 'A Tetris button exited the game'
            assert not monitor.rows('Randomize dots=', retained_mark), 'A Tetris button randomized fluid'
            monitor.passed('Tetris Randomize rotates and Explode hard-drops without leaving the game', restarts=attempt)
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
                'restored': restored, 'original_auto': original_auto,
                'checks': monitor.checks, 'faults': monitor.faults,
                'error_baseline': monitor.error_baseline, 'error_latest': monitor.error_latest,
                'records': monitor.records,
            }, indent=2) + '\n')
        assert restored and not monitor.faults
        assert monitor.error_latest == monitor.error_baseline, 'IMU errors increased'
        print('PASS manual shooting, Asteroids boost, Bullet Hell bomb, Tetris controls and restored live input')


if __name__ == '__main__':
    main()
