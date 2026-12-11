"""Exercise the uploaded Asteroids firmware without toggling USB reset lines.

Run after uploading: python tests/check-asteroids-device.py --port COM32
Requires pyserial. Saves the complete serial stream and a structured summary.
"""

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

import serial


class CheckFailure(RuntimeError):
    pass


class Monitor:
    def __init__(self, port, log, duration):
        self.port = port
        self.log = log
        self.start = time.monotonic()
        self.deadline = self.start + duration
        self.pending = ""
        self.records = []
        self.checks = []
        self.faults = []
        self.phase = "probe"
        self.auto = None
        self.application_seen = False
        self.cleaning = False

    def elapsed(self):
        return time.monotonic() - self.start

    def marker(self, message):
        line = f"# {self.elapsed():.3f}s {message}"
        self.log.write(line + "\n")
        self.log.flush()
        print(line, flush=True)

    def begin(self, name):
        self.phase = name
        self.marker("CHECK " + name)
        return len(self.records)

    def passed(self, name, **evidence):
        self.checks.append({"name": name, "passed": True, **evidence})
        self.marker("PASS " + name)

    def read(self):
        chunk = self.port.read(max(1, self.port.in_waiting)).decode(errors="replace")
        if not chunk:
            return
        self.log.write(chunk)
        self.log.flush()
        self.pending += chunk
        faults = []
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            line = line.rstrip("\r")
            fields = dict(re.findall(r"(\w+)=([^\s]+)", line))
            if line.startswith("SCENE "):
                kind = "scene"
                self.application_seen = True
                if fields.get("auto") in ("0", "1"):
                    self.auto = fields["auto"] == "1"
            elif line.startswith(("ASTEROIDS state=", "BULLETHELL state=")):
                kind = "game"
            elif line.startswith("PERF "):
                kind = "perf"
            elif line.startswith(("IMU mode=", "WAIT mode=")):
                kind = "imu"
            elif line.startswith("STAGES "):
                kind = "stages"
            else:
                kind = "event"
            if line.startswith("SAVER auto=") and fields.get("auto") in ("0", "1"):
                self.auto = fields["auto"] == "1"
            record = {"at": round(self.elapsed(), 3), "phase": self.phase,
                      "kind": kind, "fields": fields, "line": line}
            self.records.append(record)
            if kind in ("scene", "game") or line.startswith(("ASTEROIDS enter", "ASTEROIDS exit", "SAVER enter", "SAVER wake", "SAVER auto=")):
                print(f"{record['at']:6.2f}s {line}", flush=True)
            fatal = re.search(
                r"Guru Meditation|assert failed|Stack canary|stack smashing|"
                r"CORRUPT HEAP|heap corruption|abort\(\)|Task watchdog|"
                r"Brownout|handoff rejected|LCD task allocation failed|"
                r"PANIC|panic'ed|boot loop", line, re.IGNORECASE)
            if fatal:
                faults.append(line)
            if kind == "imu" and int(fields.get("errors", "0")) > 0:
                faults.append("IMU reports errors: " + line)
            if self.application_seen and line.startswith("ESP-ROM:"):
                faults.append("Unexpected reset during checks: " + line)
        for fault in faults:
            if fault not in self.faults:
                self.faults.append(fault)
        if faults and not self.cleaning:
            raise CheckFailure(faults[0])

    def command(self, text):
        if not self.application_seen and text != "?":
            raise CheckFailure("Refusing commands before live SCENE telemetry")
        self.marker("SEND " + text)
        self.port.write(text.encode("ascii"))
        self.port.flush()

    def samples(self, kind, after=0):
        return [r for r in self.records[after:] if r["kind"] == kind]

    def event(self, prefix, after=0):
        return next((r for r in self.records[after:] if r["line"].startswith(prefix)), None)

    def wait(self, predicate, seconds=3.0, description="expected telemetry"):
        until = min(self.deadline, time.monotonic() + seconds)
        while time.monotonic() < until:
            if predicate():
                return
            self.read()
        if predicate():
            return
        raise CheckFailure(f"Timed out waiting for {description} in {self.phase}")

    def collect(self, seconds, on_read=None):
        until = time.monotonic() + seconds
        if until > self.deadline:
            raise CheckFailure("Overall device-check time budget exhausted")
        while time.monotonic() < until:
            self.read()
            if on_read:
                on_read()

    def scene(self, state, after, seconds=3.0):
        self.wait(lambda: any(r["fields"].get("state") == state
                             for r in self.samples("scene", after)),
                  seconds, "fresh SCENE state=" + state)

    def set_auto(self, desired):
        if self.auto is None:
            raise CheckFailure("Saver auto state is unknown")
        if self.auto == desired:
            return
        mark = len(self.records)
        self.command("a")
        self.wait(lambda: self.auto == desired and self.event("SAVER auto=", mark),
                  2.0, "saver auto acknowledgement")


def number(record, key):
    value = record["fields"].get(key, "")
    match = re.match(r"[-+]?\d+(?:\.\d+)?", value)
    return float(match.group()) if match else None


def require(condition, message):
    if not condition:
        raise CheckFailure(message)


def angle_difference(a, b):
    return abs(math.atan2(math.sin(a - b), math.cos(a - b)))


def game_records(monitor, after):
    return [r for r in monitor.samples("game", after)
            if r["fields"].get("state") == "play"
            and r["fields"].get("paused") == "0"]


def observe_flight(monitor, command, name, seconds, heading=None):
    mark = monitor.begin(name)
    started = monitor.elapsed()
    monitor.command(command)
    restarted_at = mark
    retries = 0

    def retry_if_needed():
        nonlocal restarted_at, retries
        newest = monitor.samples("game", restarted_at)
        if newest and newest[-1]["fields"].get("state") == "over":
            restarted_at = len(monitor.records)
            retries += 1
            monitor.command("r")

    monitor.collect(seconds, retry_if_needed)
    # An early telemetry interval may contain the preceding control state.
    active = [r for r in game_records(monitor, mark) if r["at"] - started >= 1.2]
    moving = [r for r in active if (number(r, "speed") or 0) > 20]
    require(moving, name + ": no moving, unpaused game sample")
    require(any((number(r, "shots") or 0) > 0 for r in moving),
            name + ": no active auto-fired bullets observed")
    require(not monitor.event("SAVER enter ", mark), name + ": entered a saver")
    scenes = [r for r in monitor.samples("scene", mark) if r["at"] - started >= 1.2]
    require(scenes and all(r["fields"].get("state") == "game" for r in scenes),
            name + ": left the game unexpectedly")
    if heading is not None:
        require(any(angle_difference(number(r, "heading"), heading) < .25 for r in moving),
                name + ": heading did not follow the selected tilt")
    else:
        headings = [number(r, "heading") for r in moving]
        require(len(headings) >= 2 and any(angle_difference(a, b) > .5
                for a in headings for b in headings), name + ": demo heading did not change")
    monitor.passed(name, samples=len(active), retries=retries,
                   speeds=[number(r, "speed") for r in moving],
                   headings=[number(r, "heading") for r in moving])


def fluid_signature(monitor, after):
    def ready():
        scenes = monitor.samples("scene", after)
        perf = monitor.samples("perf", after)
        return (scenes and perf and scenes[-1]["fields"].get("state") == "fluid"
                and perf[-1]["at"] >= scenes[-1]["at"])

    monitor.wait(ready,
                 3.0, "fresh fluid scene and performance samples")
    scene = monitor.samples("scene", after)[-1]["fields"]
    perf = monitor.samples("perf", after)[-1]["fields"]
    require(scene.get("state") == "fluid", "Expected fluid state")
    return {"dots": scene.get("dots"), "mixed": scene.get("mixed"),
            "size": perf.get("size"), "shape": perf.get("shape")}


def run_checks(monitor):
    # The harmless RX probe wakes native USB telemetry without toggling reset.
    monitor.command("?")
    monitor.wait(lambda: monitor.samples("scene") and monitor.samples("imu"),
                 5.0, "live SCENE and IMU telemetry after active probe")
    require(monitor.auto is not None, "Initial saver auto state unavailable")
    original_auto = monitor.auto
    monitor.passed("active_probe", original_auto=original_auto)
    return original_auto


def exercise(monitor):
    mark = monitor.begin("live_imu_rest_does_not_start_saver")
    monitor.command("A0")
    monitor.wait(lambda: monitor.event("ASTEROIDS enter reason=serial ", mark),
                 2.0, "Asteroids entry")
    monitor.set_auto(True)
    mark = len(monitor.records)
    monitor.collect(5.2)
    scenes = monitor.samples("scene", mark)
    imu = monitor.samples("imu", mark)
    require(len(scenes) >= 2 and all(r["fields"].get("state") == "game" for r in scenes),
            "Live IMU game did not persist beyond the three-second saver timeout")
    require(not monitor.event("SAVER enter ", mark), "Rest entered a screensaver while playing")
    require(imu and all(r["line"].startswith("IMU ") and r["fields"].get("mode") == "0" for r in imu),
            "Live IMU was not online during the rest check")
    games = monitor.samples("game", mark)
    require(games and all(r["fields"].get("paused") == "0" for r in games),
            "Live IMU game was paused; sensor was not qualified")
    monitor.passed("live_imu_rest_does_not_start_saver", seconds=5.2,
                   gravity=[r["fields"].get("g") for r in imu])

    monitor.set_auto(False)
    mark = monitor.begin("retained_fluid_baseline")
    monitor.command("q1")
    baseline = fluid_signature(monitor, mark)
    monitor.passed("retained_fluid_baseline", signature=baseline)

    observe_flight(monitor, "A4", "manual_right", 5.0, 0)
    observe_flight(monitor, "3", "manual_up", 5.0, -math.pi / 2)
    observe_flight(monitor, "d", "demo_navigation", 6.2)

    mark = monitor.begin("retry")
    monitor.command("r")
    monitor.wait(lambda: monitor.event("ASTEROIDS enter reason=serial retry ", mark)
                 and any(r["fields"].get("lives") == "3" for r in game_records(monitor, mark)),
                 2.7, "retry entry and fresh three-life game")
    monitor.passed("retry")

    mark = monitor.begin("q_retains_fluid_population")
    monitor.command("q1")
    monitor.wait(lambda: monitor.event("ASTEROIDS exit reason=serial ", mark),
                 2.0, "game exit acknowledgement")
    retained = fluid_signature(monitor, mark)
    require(retained == baseline, f"Retained fluid population changed: {baseline} -> {retained}")
    monitor.passed("q_retains_fluid_population", signature=retained)

    mark = monitor.begin("screensaver_to_game_handoff")
    monitor.command("z")
    monitor.scene("saver", mark)
    mark = len(monitor.records)
    monitor.command("A")
    monitor.wait(lambda: monitor.event("SAVER wake reason=asteroids ", mark)
                 and monitor.event("ASTEROIDS enter reason=serial ", mark),
                 3.0, "screensaver handoff and game entry acknowledgements")
    monitor.scene("game", mark)
    monitor.passed("screensaver_to_game_handoff")

    mark = monitor.begin("randomize_from_game_always_returns_to_fluid")
    monitor.command("n")
    monitor.wait(lambda: monitor.event("ASTEROIDS exit reason=randomize ", mark),
                 2.0, "randomize exit acknowledgement")
    monitor.scene("fluid", mark)
    # Collect another complete stats interval to catch accidental re-entry.
    monitor.collect(2.1)
    scenes = monitor.samples("scene", mark)
    require(all(r["fields"].get("state") == "fluid" for r in scenes)
            and not monitor.event("ASTEROIDS enter ", mark),
            "Randomize from game re-entered Asteroids instead of returning to fluid")
    monitor.passed("randomize_from_game_always_returns_to_fluid")


def summarize(records):
    definitions = {
        "game_fps": ("game", "fps"), "game_update_average_us": ("game", "avgUs"),
        "game_update_maximum_us": ("game", "maxUs"), "render_average_us": ("perf", "drawAvg"),
        "render_maximum_us": ("perf", "drawMax"), "heap_bytes": ("imu", "heap"),
        "imu_errors": ("imu", "errors")}
    metrics = {}
    for name, (kind, key) in definitions.items():
        values = [number(r, key) for r in records if r["kind"] == kind]
        values = [value for value in values if value is not None]
        if values:
            metrics[name] = {"samples": len(values), "minimum": min(values),
                             "maximum": max(values), "average": round(sum(values) / len(values), 3)}
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM32")
    parser.add_argument("--timeout", type=float, default=70, help="Check deadline in seconds; restoration gets up to six additional seconds")
    parser.add_argument("--output-dir", type=Path,
                        default=Path(__file__).resolve().parents[1] / "build" / "asteroids-device")
    args = parser.parse_args()
    if args.timeout < 45:
        parser.error("--timeout must be at least 45 seconds")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.output_dir / "device-check.log"
    summary_path = args.output_dir / "device-check-summary.json"
    port = serial.Serial(port=None, baudrate=115200, timeout=.05, write_timeout=1)
    port.dtr = False
    port.rts = False
    port.port = args.port
    original_auto = None
    failure = None
    restored = False
    with log_path.open("w", encoding="utf-8") as log:
        monitor = Monitor(port, log, args.timeout)
        try:
            port.open()
            original_auto = run_checks(monitor)
            exercise(monitor)
        except Exception as exc:
            failure = f"{type(exc).__name__}: {exc}"
            monitor.marker("FAIL " + failure)
        finally:
            if original_auto is not None and port.is_open:
                monitor.cleaning = True
                monitor.deadline = time.monotonic() + 6
                monitor.begin("restore_live_imu_and_original_auto_in_fresh_game")
                try:
                    monitor.command("0")
                    monitor.set_auto(original_auto)
                    mark = len(monitor.records)
                    monitor.command("A")
                    monitor.wait(lambda: monitor.event("ASTEROIDS enter reason=serial ", mark)
                                 and any(r["fields"].get("lives") == "3"
                                         for r in monitor.samples("game", mark))
                                 and any(r["fields"].get("mode") == "0"
                                         for r in monitor.samples("imu", mark)),
                                 2.7, "fresh three-life game using live IMU")
                    require(monitor.auto == original_auto, "Original saver setting was not restored")
                    restored = True
                    monitor.passed("restore_live_imu_and_original_auto_in_fresh_game",
                                   auto=original_auto)
                except Exception as exc:
                    restoration_failure = f"Restoration failed: {type(exc).__name__}: {exc}"
                    failure = f"{failure}; {restoration_failure}" if failure else restoration_failure
                    monitor.marker(restoration_failure)
            if port.is_open:
                port.close()
            if monitor.faults and failure is None:
                failure = monitor.faults[0]
            latest = {}
            for record in monitor.records:
                if record["kind"] in ("scene", "game", "imu", "perf"):
                    latest[record["kind"]] = record["fields"]
            summary = {"passed": failure is None and restored,
                       "port": args.port, "duration_seconds": round(monitor.elapsed(), 3),
                       "original_auto": original_auto, "restored": restored,
                       "failure": failure, "faults": monitor.faults,
                       "checks": monitor.checks, "metrics": summarize(monitor.records),
                       "phase_metrics": {phase: summarize([r for r in monitor.records if r["phase"] == phase])
                                         for phase in dict.fromkeys(r["phase"] for r in monitor.records)},
                       "final": latest, "telemetry": [r for r in monitor.records if r["kind"] != "event"],
                       "raw_log": str(log_path)}
            summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            print(f"{'PASS' if summary['passed'] else 'FAIL'}: {summary_path}", flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
