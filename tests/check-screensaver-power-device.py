"""Verify the real 60-second screensaver timer on USB without releasing HOLD.

Keep the prototype stationary. USB prevents cutoff; native latch/timer tests
cover the battery release. Every changed app setting is restored before exit.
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
    parser.add_argument('--output-dir', type=Path, default=Path('build/com39-saver-shutdown'))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('rickroll_monitor', Path(__file__).with_name('check-rickroll-device.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr, port.rts, port.port = True, False, args.port
    original_auto = None
    restored = False
    with (args.output_dir / 'timer-device.log').open('w', encoding='utf-8') as log:
        monitor = module.Monitor(port, log)
        monitor.deadline = monitor.started + 115

        def powers(mark=0):
            return monitor.rows('POWER ', mark)

        def latest(mark=0):
            rows = powers(mark)
            assert rows, 'Missing power telemetry'
            return rows[-1]['fields']

        try:
            port.open()
            monitor.collect(4.5)
            monitor.command('P')
            monitor.collect(1)
            assert monitor.auto is not None, 'Missing current auto-screensaver setting'
            original_auto = monitor.auto
            configs = monitor.rows('POWER_CONFIG ')
            assert configs and configs[-1]['fields'].get('auto_off_mode') == 'screensaver'
            assert configs[-1]['fields'].get('uptime_auto_off_ms') == '0'
            assert configs[-1]['fields'].get('auto_off_ms') == '60000'
            assert latest()['usb_guard'] == '1', 'USB guard is required for this live test'
            monitor.set_auto(False)
            mark = len(monitor.records)
            monitor.command('w0')
            monitor.collect(6)
            assert len(powers(mark)) >= 4
            assert all(r['fields']['saver'] == '0' and r['fields']['saver_ms'] == '0'
                       and r['fields']['remaining_ms'] == '60000' for r in powers(mark))
            monitor.passed('normal fluid keeps the full idle interval')

            mark = len(monitor.records)
            monitor.command('z')
            monitor.wait(lambda: monitor.rows('SAVER enter ', mark), 1, 'manual saver entry')
            monitor.collect(7.2)
            before_change = int(latest(mark)['saver_ms'])
            assert before_change >= 5000
            monitor.command('z')
            monitor.collect(2.2)
            assert int(latest(mark)['saver_ms']) > before_change
            monitor.passed('scene-only changes retain elapsed saver time')

            mark = len(monitor.records)
            monitor.command('wz')  # Both changes can occur in one serial batch.
            monitor.wait(lambda: monitor.rows('SAVER wake ', mark) and monitor.rows('SAVER enter ', mark),
                         1, 'same-batch wake and re-entry')
            entry = monitor.rows('SAVER enter ', mark)[-1]
            episode_mark = monitor.records.index(entry) + 1
            monitor.collect(2.2)
            assert 0 < int(latest(mark)['saver_ms']) < 3000
            monitor.passed('wake and immediate re-entry restart the full minute')

            while monitor.elapsed() - entry['at'] < 64 and int(latest(mark)['remaining_ms']) > 0:
                monitor.collect(10)
                value = latest(mark)
                monitor.marker('SAVER countdown: elapsed=' + value['saver_ms'] + 'ms remaining=' + value['remaining_ms'] + 'ms')
                assert not monitor.rows('SAVER wake ', episode_mark), 'Device moved or sensor requalified during timing check'
                assert value['saver'] == '1', 'Screensaver exited during timing check'
            rows = powers(mark)
            expired = [r for r in rows if r['fields']['remaining_ms'] == '0']
            assert expired and expired[0]['fields']['saver_ms'] == '60000'
            assert 59.0 <= expired[0]['at'] - entry['at'] <= 62.0, 'Expiry was not one uninterrupted minute'
            assert all(r['fields']['usb_guard'] == '1' and r['fields']['hold6'] == 'HIGH'
                       and r['fields']['reason'] == 'none' for r in rows), 'USB guard queued/released shutdown'
            monitor.passed('real 60-second expiry; USB holds power without queuing OFF',
                           seconds=round(expired[0]['at']-entry['at'], 3))

            mark = len(monitor.records)
            monitor.command('w')
            monitor.collect(2.2)
            assert latest(mark)['saver_ms'] == '0' and latest(mark)['remaining_ms'] == '60000'
            assert latest(mark)['reason'] == 'none'
            monitor.passed('wake also clears an episode that expired on USB')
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
            (args.output_dir / 'timer-device-summary.json').write_text(json.dumps({
                'restored': restored, 'original_auto': original_auto,
                'checks': monitor.checks, 'faults': monitor.faults,
                'error_baseline': monitor.error_baseline, 'error_latest': monitor.error_latest,
                'records': monitor.records,
            }, indent=2) + '\n')
        assert restored and not monitor.faults
        print('PASS screensaver-only timer, scene continuity, wake resets, and 60-second USB expiry')


if __name__ == '__main__':
    main()
