"""Check uploaded derelicts and a naturally earned boss on COM39.

Uses ordinary game entry/fire/boost/bomb commands, without cheats, calibration writes
or reset. Restores live input, fluid and the observed automatic saver setting.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import time

import serial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='COM39')
    parser.add_argument('--output-dir', type=Path, default=Path('build/space-expansion/device'))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('monitor', Path(__file__).with_name('check-rickroll-device.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr, port.rts, port.port = True, False, args.port
    original_auto, restored = None, False
    with (args.output_dir / 'device.log').open('w', encoding='utf-8') as log:
        monitor = module.Monitor(port, log)
        monitor.deadline = monitor.started + 90

        def latest(prefix, mark=0):
            rows = monitor.rows(prefix, mark)
            assert rows, 'Missing ' + prefix
            return rows[-1]['fields']

        try:
            port.open()
            monitor.collect(4.3)
            assert monitor.auto is not None and monitor.error_baseline is not None
            original_auto = monitor.auto
            monitor.set_auto(False)
            mark = len(monitor.records)
            monitor.command('A3')
            # Refresh the speed boost while following the initial exploration
            # route. Boost leaves rocks and static derelicts in the world.
            for _ in range(20):
                monitor.command('e')
                monitor.collect(.3)
            scene = latest('DERELICT ', mark)
            state = latest('ASTEROIDS state=', mark)
            assert int(scene['structures']) > 0 and int(scene['visible']) > 0, scene
            assert int(scene['gates']) == 0 and int(scene['cargo']) == 0, scene
            assert state['paused'] == '0' and state['fired'] == '0', state
            assert float(state['fps']) >= 35, state
            assert not monitor.rows('ASTEROIDS exit ', mark), 'Exploration flight ended before reaching the gate'
            primary_actions = monitor.rows('ARCADE primary source=serial ', mark)
            assert primary_actions and all(row['fields'].get('action') == 'boost' and
                                           row['fields'].get('accepted') == '1' and
                                           row['fields'].get('threats_before') == row['fields'].get('threats_after')
                                           for row in primary_actions), primary_actions
            monitor.passed('Derelict world survives repeated boosts at playable frame rate', scene=scene, state=state)

            mark = len(monitor.records)
            monitor.command('n')
            monitor.collect(2.1)
            scene = latest('DERELICT ', mark)
            assert int(scene['gates']) >= 1, scene
            monitor.passed('Manual fire opens the station gate from hull contact', scene=scene)

            mark = len(monitor.records)
            monitor.command('B4')
            # Bomb ordinary waves as they enter view. This earns the first boss
            # through the same kill counter as shooting, and prevents early
            # ordinary enemies from filling the field during this smoke check.
            limit = time.monotonic() + 40
            while time.monotonic() < limit:
                monitor.command('e')
                monitor.collect(.35)
                bosses = monitor.rows('BOSS ', mark)
                if bosses and bosses[-1]['fields'].get('active') == '1':
                    break
            boss = latest('BOSS ', mark)
            assert boss['active'] == '1' and int(boss['kills']) >= 5, boss
            assert boss['encounter'] == '1' and boss['stage'] == '1' and boss['stages'] == '1', boss
            hp = boss['hp']
            monitor.passed('Five ordinary kills naturally summon a one-stage boss', boss=boss)

            mark = len(monitor.records)
            for _ in range(6):
                monitor.command('e')
                monitor.collect(.4)
            after = latest('BOSS ', mark)
            state = latest('BULLETHELL state=', mark)
            assert after['active'] == '1' and after['hp'] == hp and after['defeats'] == '0', after
            assert state['paused'] == '0' and float(state['fps']) >= 45, state
            monitor.passed('Boss resists repeated bombs and renders at playable frame rate', boss=after, state=state)

            monitor.command('w0')
            mark = len(monitor.records)
            monitor.collect(2.3)
            imu = latest('IMU mode=', mark)
            assert imu['mode'] == '0', imu
            assert int(latest('MEMORY ', mark)['free']) > 20000
            monitor.passed('Live sensor input and retained fluid remain healthy after expanded games')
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
            }, indent=2) + '\n', encoding='utf-8')
        assert restored and not monitor.faults
        assert monitor.error_latest == monitor.error_baseline, 'IMU errors increased'
        print('PASS derelict persistence, natural boss threshold, boss bomb immunity, runtime health and restored live controls')


if __name__ == '__main__':
    main()
