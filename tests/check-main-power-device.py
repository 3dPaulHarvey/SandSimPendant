"""Check the integrated latch without changing main app settings. USB only."""
import argparse
from pathlib import Path
import re
import time

import serial

parser = argparse.ArgumentParser()
parser.add_argument('--port', default='COM32')
args = parser.parse_args()
log_path = Path(__file__).resolve().parents[1] / 'build/Gravity_Sand/power-device-check.log'
log_path.parent.mkdir(parents=True, exist_ok=True)
lines = []


def capture(port, seconds):
    rows = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        line = port.readline().decode('utf-8', errors='replace').strip()
        if not line:
            continue
        lines.append(line)
        fields = dict(re.findall(r'(\w+)=([^\s]+)', line))
        rows.append((line, fields))
        if line.startswith(('POWER', 'IMU mode=', 'WAIT mode=', 'PERF ', 'SENSOR ', 'MEMORY ')):
            print(line, flush=True)
        if re.search(r'Guru Meditation|assert failed|CORRUPT HEAP|Brownout|Task watchdog|ESP-ROM:', line):
            raise RuntimeError('Reset/fault during live check: ' + line)
    return rows


def power_rows(rows):
    return [fields for line, fields in rows if line.startswith('POWER ')]


port = serial.Serial(port=None, baudrate=115200, timeout=0.25, write_timeout=1)
port.dtr = True
port.rts = False
port.port = args.port
sent_off = False
try:
    port.open()
    # Uppercase P/O/R are power commands. Lowercase s/o/r retain game/mount uses.
    port.write(b'P')
    initial = capture(port, 8)
    configs = [fields for line, fields in initial if line.startswith('POWER_CONFIG ')]
    assert configs and all(row.get('version') == '2' and row.get('sense') == '5' and
                           row.get('hold') == '6' and row.get('debounce_ms') == '2' and
                           row.get('auto_off_ms') == '60000' and row.get('auto_off_mode') == 'screensaver' and
                           row.get('uptime_auto_off_ms') == '0' and row.get('led_order') == 'RGB'
                           for row in configs), 'Main power firmware/configuration not confirmed'
    states = power_rows(initial)
    assert len(states) >= 3, 'Missing live power telemetry'
    assert all(row['usb_guard'] == '1' and row['hold6'] == 'HIGH' and row['read6'] == '1'
               and row['reason'] == 'none' for row in states), 'USB guard/HOLD not stable'
    assert states[-1]['state'] == 'RUN' and states[-1]['raw5'] == '0', 'Released button not confirmed'
    assert all(int(b['ms']) > int(a['ms']) for a, b in zip(states, states[1:])), 'Uptime reset/stalled'
    motion = [fields for line, fields in initial if line.startswith('IMU mode=')]
    sensors = [fields for line, fields in initial if line.startswith('SENSOR ')]
    frames = [fields for line, fields in initial if line.startswith('PERF ')]
    assert motion and all(int(row['errors']) == 0 for row in motion), 'IMU missing or reports errors'
    assert sensors and all(row['ready'] == '1' and row['shakeTrusted'] == '1' for row in sensors), 'IMU not ready/trusted'
    assert frames and all(float(row['fps']) > 0 for row in frames), 'No completed display frames'

    port.write(b'O')
    sent_off = True
    pending = power_rows(capture(port, 3))
    assert any(row['state'] == 'OFF_WAIT_USB' and row['reason'] == 'serial' for row in pending), 'OFF deferral missing'
    assert all(row['hold6'] == 'HIGH' and row['read6'] == '1' for row in pending), 'HOLD dropped despite USB host'

    port.write(b'R')
    restored = power_rows(capture(port, 3))
    assert restored and restored[-1]['state'] == 'RUN' and restored[-1]['reason'] == 'none', 'Power test did not reset'
    assert restored[-1]['hold6'] == 'HIGH' and restored[-1]['read6'] == '1', 'HOLD not restored'
    sent_off = False
    print('PASS: main app, 2ms latch, IMU, display frames, USB OFF deferral and reset. Battery cutoff remains physical.')
finally:
    if port.is_open:
        if sent_off:
            port.write(b'R')
            capture(port, 2)
        port.close()
    log_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
