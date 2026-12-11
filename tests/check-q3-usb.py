"""Check Q3 input pulls, then record physical button transitions. Battery off/USB on."""
import argparse
from pathlib import Path
import re
import time

import serial

parser = argparse.ArgumentParser()
parser.add_argument("--port", default="COM32")
parser.add_argument("--watch-seconds", type=float, default=45)
args = parser.parse_args()
log_path = Path(__file__).resolve().parents[1] / "build/Latch_Bringup/q3-usb-check.log"
log_path.parent.mkdir(parents=True, exist_ok=True)
lines = []


def capture(port, seconds):
    captured = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        line = port.readline().decode("utf-8", errors="replace").strip()
        if line:
            captured.append(line)
            lines.append(line)
            print(line, flush=True)
    return captured


def fields(line):
    return dict(re.findall(r"(\w+)=(\S+)", line))


port = serial.Serial(port=None, baudrate=115200, timeout=0.25, write_timeout=1)
port.dtr = True
port.rts = False
port.port = args.port
try:
    port.open()
    baseline = capture(port, 3)
    telemetry = [fields(line) for line in baseline if line.startswith("LATCH_BRINGUP ")]
    assert len(telemetry) >= 2, "No live diagnostic telemetry"
    assert all(row.get("version") in {"2", "3"} for row in telemetry), "Wrong firmware version"
    assert all(row["hold6_read"] == "1" and row["hold6_cmd"] == "HIGH" for row in telemetry), "HOLD is not HIGH"
    assert all(int(b["ms"]) > int(a["ms"]) for a, b in zip(telemetry, telemetry[1:])), "Device uptime reset/stalled"
    print("AUTOMATIC TEST: leave physical button released.", flush=True)
    port.write(b"t")
    automatic = capture(port, 4)
    phases = [fields(line) for line in automatic if line.startswith("Q3_AUTO phase=")]
    assert [row["phase"] for row in phases] == ["PULLUP_BEFORE", "PULLDOWN", "PULLUP_RESTORED"], "Incomplete input-pull test"
    assert all(row["hold6_read"] == "1" and int(row["lows"]) + int(row["highs"]) > 0 for row in phases), "Automatic test did not preserve HOLD/sample input"
    assert any(line.startswith("Q3_AUTO_END input_mode=PULLUP") for line in automatic), "Normal input pull-up not restored"
    print("AUTOMATIC TEST COMPLETE: GPIO6 HIGH; GPIO5 input pull-up restored.", flush=True)
    print("BUTTON WATCH: press and release the same power button normally a few times. Version 3 shows green while pressed and off when released.", flush=True)
    manual = capture(port, args.watch_seconds)
    states = []
    manual_rows = [fields(line) for line in manual if line.startswith("LATCH_BRINGUP ")]
    for row in manual_rows:
        assert row["hold6_read"] == "1" and row["hold6_cmd"] == "HIGH", "HOLD changed during watch"
        state = int(row["stable5"])
        if not states or state != states[-1]:
            states.append(state)
    assert all(int(b["ms"]) > int(a["ms"]) for a, b in zip(manual_rows, manual_rows[1:])), "Device restarted during watch"
    print(f"OBSERVED STABLE GPIO5 SEQUENCE: {states}", flush=True)
    if any(states[i:i + 3] == [0, 1, 0] for i in range(len(states) - 2)):
        print("OBSERVED: LOW -> HIGH -> LOW; correlate with physical press/release before claiming a button pass.", flush=True)
    else:
        print("NOT YET VERIFIED: no complete LOW -> HIGH -> LOW sequence in this window.", flush=True)
finally:
    port.close()
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
