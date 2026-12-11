"""Compare fresh IMU telemetry in fluid and Rickroll; never reflash or reset."""
import argparse
import importlib.util
import json
from pathlib import Path
import time
import serial

spec = importlib.util.spec_from_file_location('rickroll_monitor', Path(__file__).with_name('check-rickroll-device.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--port', required=True)
parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parents[1] / 'build/imu-rickroll-comparison')
args = parser.parse_args()
args.output_dir.mkdir(parents=True, exist_ok=True)
port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
port.dtr, port.rts, port.port = True, False, args.port
windows = []
original_auto = None
failure = None
restored = False

with (args.output_dir / 'device.log').open('w', encoding='utf-8') as log:
    monitor = module.Monitor(port, log)
    monitor.deadline = monitor.started + 110

    def phase(name, seconds):
        monitor.marker('BEGIN ' + name)
        start = monitor.elapsed()
        monitor.collect(seconds)
        windows.append({'phase': name, 'start': start, 'end': monitor.elapsed()})
        monitor.marker('END ' + name)

    def diagnose(label):
        monitor.marker('DIAGNOSTIC ' + label + ' (excluded from measurement windows)')
        monitor.command('m')
        monitor.collect(1)

    try:
        port.open()
        # Consume historical USB output and then observe several new reports.
        # Never treat a cached first counter as the beginning of a timed window.
        monitor.collect(4.5)
        monitor.wait(lambda: monitor.auto is not None and monitor.rows('IMU mode=')
                     and monitor.rows('SENSOR '), 4, 'current sensor/scene telemetry')
        original_auto = monitor.auto
        original_mode = monitor.rows('IMU mode=')[-1]['fields']['mode']
        diagnose('before comparison')
        monitor.set_auto(False)
        mark = len(monitor.records)
        monitor.command('w')
        monitor.fluid(mark)
        monitor.collect(1)
        phase('fluid_before', 14)
        for index in range(4):
            # Enter ~1.65s after a report, leaving two complete telemetry samples
            # inside the three-second clip for a clean counter-delta interval.
            last_imu = monitor.rows('IMU mode=')[-1]['at']
            monitor.collect(max(0, last_imu + 1.65 - monitor.elapsed()))
            mark = len(monitor.records)
            monitor.command('K')
            monitor.wait(lambda: monitor.rows('RICKROLL enter reason=serial ', mark), 1, 'clip entry')
            start = monitor.rows('RICKROLL enter reason=serial ', mark)[0]['at']
            monitor.wait(lambda: monitor.rows('RICKROLL exit reason=timeout;', mark), 3.6, 'clip exit')
            end = monitor.rows('RICKROLL exit reason=timeout;', mark)[0]['at']
            windows.append({'phase': 'clip_' + str(index + 1), 'start': start, 'end': end})
            phase('fluid_between_' + str(index + 1), 6)
        diagnose('after four clips')
        phase('fluid_after', 14)
        diagnose('final')
    except Exception as exc:
        failure = str(exc)
        monitor.marker('FAIL ' + failure)
    finally:
        if port.is_open and original_auto is not None:
            monitor.cleaning = True
            monitor.deadline = time.monotonic() + 4
            try:
                monitor.command('w')
                monitor.set_auto(original_auto)
                monitor.collect(2.2)
                restored = monitor.auto == original_auto
            except Exception as exc:
                failure = (failure + '; ' if failure else '') + 'restore: ' + str(exc)
        if port.is_open:
            port.close()

    results = []
    for window in windows:
        result = dict(window)
        for prefix, key, name in [('IMU mode=', 'errors', 'errors'), ('SENSOR ', 'rejected', 'rejected')]:
            rows = [r for r in monitor.rows(prefix)
                    if window['start'] + .05 <= r['at'] <= window['end']]
            if len(rows) > 1:
                first, last = rows[0], rows[-1]
                seconds = last['at'] - first['at']
                delta = int(last['fields'][key]) - int(first['fields'][key])
                result[name] = {'first': int(first['fields'][key]), 'last': int(last['fields'][key]),
                                'delta': delta, 'seconds': round(seconds, 3), 'per_second': round(delta / seconds, 2),
                                'samples': len(rows)}
        sensor_rows = [r for r in monitor.rows('SENSOR ') if window['start'] <= r['at'] <= window['end']]
        result['trust_samples'] = [r['fields'].get('shakeTrusted') for r in sensor_rows]
        results.append(result)
        print(json.dumps(result), flush=True)
    summary = {'port': args.port, 'duration_seconds': round(monitor.elapsed(), 3),
               'failure': failure, 'restored': restored, 'original_auto': original_auto,
               'windows': results, 'diagnostics': [r for r in monitor.records if r['line'].startswith(('Last rejected ', 'Gyro raw=', '0x68 WHO', 'POWER '))],
               'records': monitor.records}
    (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    if failure:
        raise SystemExit(failure)
