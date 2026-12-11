"""Check both arcade modes on the uploaded board; leave fresh Bullet Hell active."""
import argparse
import json
import math
from pathlib import Path
import runpy
import time

import serial

helpers = runpy.run_path(str(Path(__file__).with_name('check-asteroids-device.py')))
Monitor, require, number = (helpers[name] for name in ('Monitor', 'require', 'number'))


def game_samples(monitor, mark):
    return [r for r in monitor.samples('game', mark)
            if r['line'].startswith('BULLETHELL state=')
            and r['fields'].get('state') == 'play' and r['fields'].get('paused') == '0']


def observe(monitor, command, name, duration):
    mark = monitor.begin(name)
    monitor.command(command)
    started = monitor.elapsed()
    retry_mark = mark

    def retry_over():
        nonlocal retry_mark
        newest = monitor.samples('game', retry_mark)
        if newest and newest[-1]['fields'].get('state') == 'over':
            retry_mark = len(monitor.records)
            monitor.command('r')

    monitor.collect(duration, retry_over)
    samples = [r for r in game_samples(monitor, mark) if r['at'] - started >= 1]
    require(samples, name + ': no fresh active Bullet Hell telemetry')
    require(not monitor.event('SAVER enter ', mark), name + ': entered a saver')
    for sample in samples:
        radius = math.hypot(number(sample, 'x'), number(sample, 'y'))
        require(63.5 <= radius <= 106.5, 'Ship left its lower arc')
        require(number(sample, 'y') >= 50, 'Ship moved too close to screen center')
    return mark, samples


def exercise(monitor):
    mark = monitor.begin('live_imu_and_rest_suppression')
    monitor.command('B0')
    monitor.wait(lambda: monitor.event('BULLETHELL enter reason=serial ', mark),
                 2, 'new game entry')
    monitor.set_auto(True)
    monitor.collect(5.2)
    samples = game_samples(monitor, mark)
    require(len(samples) >= 2, 'Game did not remain active past the rest timeout')
    require(not monitor.event('SAVER enter ', mark), 'Rest entered a saver during the game')
    require(all(r['fields'].get('mode') == '0' for r in monitor.samples('imu', mark)),
            'Live IMU was not selected')
    monitor.passed('live_imu_and_rest_suppression', positions=[
        [number(r, 'x'), number(r, 'y')] for r in samples])
    monitor.set_auto(False)

    for command, name, expected_x, expected_y, fire in (
            ('2', 'left_arc', -48.4, 63.7, '0'),
            ('4', 'right_arc', 48.4, 63.7, '0'),
            ('3', 'forward_advances_and_fires', 0, 64, '1'),
            ('1', 'backward_reaches_rim_without_firing', 0, 106, '0')):
        # Isolate each position check from lives spent while deliberately
        # holding still in the preceding enemy patterns.
        _, samples = observe(monitor, 'r' + command, name, 4.2)
        require(any(abs(number(r, 'x') - expected_x) < 2
                    and abs(number(r, 'y') - expected_y) < 2
                    and r['fields'].get('fire') == fire for r in samples),
                name + ': wrong position or firing state')
        if fire == '1':
            require(any(number(r, 'shots') > 0 for r in samples), 'No upward shots observed')
        monitor.passed(name)

    _, samples = observe(monitor, 'd', 'moving_enemy_patterns', 12.2)
    require(any(number(r, 'enemies') > 0 for r in samples), 'No descending enemies observed')
    require(any(number(r, 'bullets') > 0 for r in samples), 'No enemy bullet patterns observed')
    monitor.passed('moving_enemy_patterns', bullets=[number(r, 'bullets') for r in samples])

    mark = monitor.begin('retry_keeps_selected_game')
    monitor.command('r')
    monitor.wait(lambda: monitor.event('BULLETHELL enter reason=serial retry ', mark)
                 and any(r['fields'].get('lives') == '3' for r in game_samples(monitor, mark)),
                 3, 'fresh three-life retry')
    monitor.passed('retry_keeps_selected_game')

    mark = monitor.begin('shared_arena_asteroids_switch')
    monitor.command('A4')
    monitor.wait(lambda: any(r['line'].startswith('ASTEROIDS state=')
                            and r['fields'].get('state') == 'play'
                            and (number(r, 'speed') or 0) > 20
                            for r in monitor.samples('game', mark)), 3, 'Asteroids after arena switch')
    monitor.passed('shared_arena_asteroids_switch')
    mark = monitor.begin('shared_arena_bullethell_return')
    monitor.command('B3')
    monitor.wait(lambda: game_samples(monitor, mark), 3, 'Bullet Hell after arena switch')
    monitor.passed('shared_arena_bullethell_return')

    mark = monitor.begin('randomize_exits_to_fluid')
    monitor.command('n')
    monitor.wait(lambda: monitor.event('BULLETHELL exit reason=randomize ', mark),
                 2, 'game exit')
    monitor.scene('fluid', mark)
    monitor.collect(2.1)
    require(all(r['fields'].get('state') == 'fluid' for r in monitor.samples('scene', mark)),
            'Randomize re-entered a game')
    monitor.passed('randomize_exits_to_fluid')

    mark = monitor.begin('screensaver_to_bullethell')
    monitor.command('z')
    monitor.scene('saver', mark)
    mark = len(monitor.records)
    monitor.command('B')
    monitor.wait(lambda: monitor.event('SAVER wake reason=bullet-hell ', mark)
                 and game_samples(monitor, mark), 3, 'saver handoff to game')
    monitor.passed('screensaver_to_bullethell')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='COM32')
    args = parser.parse_args()
    output = Path(__file__).resolve().parents[1] / 'build' / 'bullethell-device'
    output.mkdir(parents=True, exist_ok=True)
    port = serial.Serial(port=None, baudrate=115200, timeout=.05, write_timeout=1)
    port.dtr = port.rts = False
    port.port = args.port
    original_auto, failure, restored = None, None, False
    with (output / 'device-check.log').open('w', encoding='utf-8') as log:
        monitor = Monitor(port, log, 85)
        try:
            port.open()
            original_auto = helpers['run_checks'](monitor)
            exercise(monitor)
        except Exception as exc:
            failure = f'{type(exc).__name__}: {exc}'
            monitor.marker('FAIL ' + failure)
        finally:
            if original_auto is not None and port.is_open:
                monitor.cleaning = True
                monitor.deadline = time.monotonic() + 6
                monitor.begin('restore_live_imu_and_fresh_game')
                try:
                    monitor.command('0')
                    monitor.set_auto(original_auto)
                    mark = len(monitor.records)
                    monitor.command('B')
                    monitor.wait(lambda: any(r['fields'].get('lives') == '3'
                                            for r in game_samples(monitor, mark))
                                 and any(r['fields'].get('mode') == '0'
                                         for r in monitor.samples('imu', mark)), 3, 'fresh live-IMU game')
                    require(monitor.auto == original_auto, 'Saver setting not restored')
                    restored = True
                    monitor.passed('restore_live_imu_and_fresh_game')
                except Exception as exc:
                    failure = (failure or '') + f'; restore failed: {exc}'
            if port.is_open:
                port.close()
            if monitor.faults and not failure:
                failure = monitor.faults[0]
            records = [r for r in monitor.records if r['kind'] != 'game'
                       or r['line'].startswith('BULLETHELL state=')]
            summary = {'passed': failure is None and restored, 'failure': failure,
                       'restored': restored, 'original_auto': original_auto,
                       'duration_seconds': round(monitor.elapsed(), 3),
                       'checks': monitor.checks, 'faults': monitor.faults,
                       'metrics': helpers['summarize'](records),
                       'telemetry': [r for r in monitor.records if r['kind'] != 'event']}
            path = output / 'device-check-summary.json'
            path.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
            print(('PASS: ' if summary['passed'] else 'FAIL: ') + str(path), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
