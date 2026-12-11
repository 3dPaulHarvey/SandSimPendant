"""Exercise serial equivalents of game buttons and the cube scene.

Uses n for the same action as GPIO11, with q/w kept for diagnostic navigation.
Restores live IMU and the original automatic-screensaver setting on exit.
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
    parser.add_argument('--output-dir', type=Path, default=Path('build/game-actions-geometry'))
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
        monitor.deadline = monitor.started + 95
        try:
            port.open()
            monitor.collect(4.5)
            assert monitor.auto is not None, 'Missing automatic-saver telemetry'
            original_auto = monitor.auto
            monitor.set_auto(False)
            monitor.command('w0')
            for command, game, prefix in (('A4', 'asteroids', 'ASTEROIDS'), ('B4', 'bullet-hell', 'BULLETHELL')):
                mark = len(monitor.records)
                monitor.command(command)
                monitor.wait(lambda: monitor.rows(prefix + ' enter reason=serial ', mark), 1, 'game entry')
                for _ in range(3):
                    action_mark = len(monitor.records)
                    monitor.command('n')
                    monitor.wait(lambda: monitor.rows('ARCADE secondary source=serial ', action_mark), 1, 'secondary action')
                    action = monitor.rows('ARCADE secondary source=serial ', action_mark)[-1]['fields']
                    assert action['game'] == game and action['action'] == 'fire-pulse' and action['accepted'] == '1'
                    monitor.collect(.22)
                # These button actions occur inside the launch shield.
                assert not monitor.rows(prefix + ' exit ', mark), 'Secondary action exited the game'
                assert not monitor.rows('Randomize dots=', mark), 'Secondary action randomized fluid'
                monitor.passed(game + ' secondary repeats fire without leaving game')

            # The O piece ignores rotation. Use
            # bounded diagnostic restarts to obtain a rotatable starting piece.
            for attempt in range(8):
                mark = len(monitor.records)
                monitor.command('T4')
                monitor.wait(lambda: monitor.rows('TETRIS enter reason=serial ', mark), 1, 'Tetris entry')
                retained_mark = len(monitor.records)
                action_mark = len(monitor.records)
                monitor.command('n')
                monitor.wait(lambda: monitor.rows('ARCADE secondary source=serial ', action_mark), 1, 'Tetris rotation')
                action = monitor.rows('ARCADE secondary source=serial ', action_mark)[-1]['fields']
                assert action['game'] == 'tetris'
                assert (action['action'], action['accepted']) in (('rotate', '1'), ('ignored', '0'))
                if action['action'] == 'rotate':
                    break
            else:
                raise AssertionError('No rotatable Tetris piece after eight diagnostic restarts')
            rotation_score = action['score']
            for command, button, expected in (('n', 'secondary', 'rotate'), ('n', 'secondary', 'rotate'), ('e', 'primary', 'hard-drop')):
                action_mark = len(monitor.records)
                prefix = 'ARCADE ' + button + ' source=serial '
                monitor.command(command)
                monitor.wait(lambda: monitor.rows(prefix, action_mark), 1, 'Tetris ' + button + ' action')
                action = monitor.rows(prefix, action_mark)[-1]['fields']
                assert action['game'] == 'tetris' and action['action'] == expected and action['accepted'] == '1'
                if expected == 'rotate':
                    assert action['score'] == rotation_score, 'Randomize dropped the piece'
                else:
                    assert int(action['score'].rstrip(';')) > int(rotation_score.rstrip(';')), 'Explode did not drop the piece'
            assert not monitor.rows('TETRIS exit ', retained_mark), 'A Tetris button exited the game'
            assert not monitor.rows('Randomize dots=', retained_mark), 'A Tetris button randomized fluid'
            assert not monitor.rows('ASTEROIDS enter ', retained_mark) and not monitor.rows('BULLETHELL enter ', retained_mark)
            # Native tests cover top-out; one drop on an empty board retains the game.
            monitor.passed('Tetris Randomize rotates, Explode hard-drops, and both retain the game', accepted=4, restarts=attempt)

            monitor.command('w0')
            for _ in range(29):
                mark = len(monitor.records)
                monitor.command('z')
                monitor.wait(lambda: monitor.rows('SAVER enter ', mark) or monitor.rows('SAVER effect=', mark), 1, 'saver selection')
                rows = monitor.rows('SAVER enter ', mark) + monitor.rows('SAVER effect=', mark)
                if any(r['fields'].get('effect') == 'illusion-cube' for r in rows):
                    break
            else:
                raise AssertionError('Cube missing from the twenty-five-scene catalog')
            mark = len(monitor.records)
            monitor.collect(13)
            scenes = monitor.rows('SCENE ', mark)
            assert len(scenes) >= 5 and all(r['fields'].get('effect') == 'illusion-cube'
                                          and r['fields'].get('state') == 'saver' for r in scenes)
            monitor.passed('cube scene remains active through more than a quarter-turn')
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
        print('PASS game-button actions, Tetris rotate/drop controls, cube playback, and restored controls')


if __name__ == '__main__':
    main()
