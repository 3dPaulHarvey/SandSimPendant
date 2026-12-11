"""Verify the separate latch test over native USB, leaving it reset and running."""
import argparse
from pathlib import Path
import re
import time

import serial

parser = argparse.ArgumentParser()
parser.add_argument("--port", default="COM32")
args = parser.parse_args()
log_path = Path(__file__).resolve().parents[1] / "build/Soft_Latch_Test/device-check.log"
log_path.parent.mkdir(parents=True, exist_ok=True)
records = []


def capture(port, seconds):
    found = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        line = port.readline().decode("utf-8", errors="replace").strip()
        if line:
            records.append(line)
        if line.startswith("SOFT_LATCH "):
            print(line, flush=True)
            found.append(dict(re.findall(r"(\w+)=(\S+)", line)))
    return found


port = serial.Serial(port=None, baudrate=115200, timeout=0.25, write_timeout=1)
port.dtr = True
port.rts = False
port.port = args.port
sent_off = False
try:
    port.open()
    port.write(b"s")
    initial = capture(port, 4)
    if len(initial) < 2 or not all(row["usb_guard"] == "1" and row["hold6"] == "HIGH" for row in initial):
        raise RuntimeError("No stable USB guard/hold confirmation; OFF command was not sent.")
    if not all(row.get("version") == "2" and row.get("debounce_ms") == "2" and
               row.get("auto_off_ms") == "60000" and row.get("led_order") == "RGB"
               for row in initial):
        raise RuntimeError("Wrong shutdown-test firmware/configuration; OFF command was not sent.")
    if not all(int(b["ms"]) > int(a["ms"]) for a, b in zip(initial, initial[1:])):
        raise RuntimeError("Device uptime is not increasing.")
    port.write(b"o")
    sent_off = True
    pending = capture(port, 3)
    if not any(row["state"] == "OFF_WAIT_USB" and row["reason"] == "serial" for row in pending):
        raise RuntimeError("Deferred OFF request was not observed.")
    if not all(row["hold6"] == "HIGH" for row in pending):
        raise RuntimeError("GPIO6 command dropped despite USB guard.")
    port.write(b"r")
    final = capture(port, 3)
    if not final or final[-1]["reason"] != "none" or final[-1]["hold6"] != "HIGH":
        raise RuntimeError("Test reset was not confirmed.")
    sent_off = False
    print("PASS: live telemetry, USB guard, deferred OFF, and reset; GPIO6 commanded HIGH.")
    print("Physical GPIO5/button and battery cutoff still require a battery-only test.")
finally:
    if port.is_open:
        if sent_off:
            port.write(b"r")
        port.close()
    log_path.write_text("\n".join(records) + "\n", encoding="utf-8")
