"""Verify first-hit arcade exit on an already-uploaded ESP32 firmware.

Run: python tests/check-first-hit-device.py --port COM32
Uses natural collisions, never changes reset lines, and restores live IMU plus
the original automatic-screensaver setting in the regular fluid simulation.
"""

import argparse
import json
import runpy
import sys
import time
from pathlib import Path

import serial


_helpers = runpy.run_path(str(Path(__file__).with_name("check-asteroids-device.py")))
BaseMonitor = _helpers["Monitor"]
CheckFailure = _helpers["CheckFailure"]
require = _helpers["require"]
number = _helpers["number"]
base_summary = _helpers["summarize"]


class Monitor(BaseMonitor):
    def read(self):
        before = len(self.records)
        super().read()
        for record in self.records[before:]:
            line = record["line"]
            if line.startswith("MEMORY "):
                record["kind"] = "memory"
            if line.startswith(("MEMORY ", "ASTEROIDS first hit ",
                                "BULLETHELL first hit ", "BULLETHELL enter ",
                                "BULLETHELL exit ")):
                print(f"{record['at']:6.2f}s {line}", flush=True)


def matches(monitor, prefix, after=0):
    return [(index, record) for index, record in enumerate(monitor.records[after:], after)
            if record["line"].startswith(prefix)]


def summarize(records):
    result = base_summary(records)
    for field in ("free", "min", "largest"):
        values = [number(record, field) for record in records if record["kind"] == "memory"]
        values = [value for value in values if value is not None]
        if values:
            result["memory_" + field + "_bytes"] = {
                "samples": len(values), "minimum": min(values), "maximum": max(values),
                "average": round(sum(values) / len(values), 3)}
    return result


def probe(monitor):
    monitor.command("?")
    monitor.wait(lambda: monitor.samples("scene") and monitor.samples("imu"),
                 5, "live SCENE and IMU telemetry after active probe")
    require(monitor.auto is not None, "Initial saver auto state is unknown")
    original_auto = monitor.auto
    monitor.passed("active_probe", original_auto=original_auto)
    return original_auto


def first_hit(monitor, name, entry_command, collision_timeout, rotate=False):
    mark = monitor.begin(name.lower() + "_first_hit_returns_to_fluid")
    monitor.command(entry_command)
    monitor.wait(lambda: matches(monitor, name + " enter reason=serial ", mark),
                 3, name + " entry acknowledgement")
    entry_index, entry = matches(monitor, name + " enter reason=serial ", mark)[0]
    after_entry = entry_index + 1

    def launch_sample():
        return next((record for record in monitor.records[after_entry:]
                     if record["line"].startswith(name + " state=")), None)

    monitor.wait(lambda: launch_sample() is not None, 2.5,
                 name + " initial one-life telemetry before launch shield expires")
    initial = launch_sample()
    require(initial["fields"].get("state") == "play"
            and initial["fields"].get("lives") == "1"
            and initial["fields"].get("paused") == "0",
            name + ": expected active one-life launch, received " + initial["line"])
    if rotate:
        # entry_command selected manual right first, so d always enables the
        # rotating test tilt instead of toggling an already-active demo off.
        monitor.command("d")

    monitor.marker(name + " waiting for a natural damaging collision")
    first_hit_prefix = name + " first hit "
    monitor.wait(lambda: matches(monitor, first_hit_prefix, after_entry),
                 collision_timeout, name + " natural first collision (not a forced hit)")
    hit_index, hit = matches(monitor, first_hit_prefix, after_entry)[0]
    require("; applying Randomize." in hit["line"],
            name + ": first-hit event did not apply Randomize")
    exit_prefix = name + " exit reason=randomize "
    monitor.wait(lambda: matches(monitor, exit_prefix, hit_index + 1),
                 3, name + " Randomize exit after first hit")
    exit_index, exit_record = matches(monitor, exit_prefix, hit_index + 1)[0]
    require(exit_record["fields"].get("lives") == "0;"
            or exit_record["fields"].get("lives") == "0",
            name + ": exit did not report the one life consumed")
    require(hit["fields"].get("score", "").rstrip(";")
            == exit_record["fields"].get("score", "").rstrip(";"),
            name + ": score changed between first hit and exit")

    monitor.scene("fluid", exit_index + 1, 4)
    monitor.collect(2.2)
    require(len(matches(monitor, first_hit_prefix, after_entry)) == 1,
            name + ": first-hit handler ran more than once")
    require(len(matches(monitor, exit_prefix, after_entry)) == 1,
            name + ": Randomize exit ran more than once")
    post_exit = monitor.records[exit_index + 1:]
    scenes = [record for record in post_exit if record["kind"] == "scene"]
    require(len(scenes) >= 2 and all(record["fields"].get("state") == "fluid"
                                   for record in scenes),
            name + ": did not remain in regular fluid for two reporting intervals")
    require(not any(record["kind"] == "game" for record in post_exit),
            name + ": game telemetry remained after the Randomize exit")
    require(not any(record["line"].startswith(("ASTEROIDS enter ", "BULLETHELL enter "))
                    for record in post_exit),
            name + ": the exit rolled into another game")
    game_samples = [record for record in monitor.records[after_entry:exit_index]
                    if record["line"].startswith(name + " state=")]
    require(game_samples and all(record["fields"].get("state") == "play"
                                and record["fields"].get("lives") == "1"
                                for record in game_samples),
            name + ": observed a game-over or additional-life state before fluid exit")
    monitor.passed(name.lower() + "_first_hit_returns_to_fluid",
                   seconds_until_hit=round(hit["at"] - entry["at"], 3),
                   score=hit["fields"].get("score", "").rstrip(";"),
                   initial_lives=1, fluid_samples=len(scenes),
                   first_hit_events=1, randomize_exits=1)


def restore(monitor, original_auto):
    monitor.cleaning = True
    monitor.deadline = time.monotonic() + 8
    monitor.begin("restore_live_imu_original_auto_and_fluid")
    # Exit before enabling auto, then rearm rest immediately before checking.
    monitor.command("0w")
    monitor.set_auto(original_auto)
    mark = len(monitor.records)
    monitor.command("w")
    monitor.wait(lambda: any(record["fields"].get("state") == "fluid"
                            for record in monitor.samples("scene", mark))
                 and any(record["fields"].get("mode") == "0"
                         for record in monitor.samples("imu", mark)),
                 2.8, "regular fluid with restored live IMU")
    require(monitor.auto == original_auto, "Automatic screensaver setting was not restored")
    require(not any(record["line"].startswith(("ASTEROIDS enter ", "BULLETHELL enter "))
                    for record in monitor.records[mark:]),
            "Restoration unexpectedly entered an arcade mode")
    monitor.passed("restore_live_imu_original_auto_and_fluid", auto=original_auto)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM32")
    parser.add_argument("--timeout", type=float, default=150,
                        help="Overall check deadline in seconds; restoration gets up to eight additional seconds")
    parser.add_argument("--asteroids-seconds", type=float, default=60,
                        help="Maximum wait for an Asteroids natural collision")
    parser.add_argument("--bullethell-seconds", type=float, default=45,
                        help="Maximum wait for a Bullet Hell natural collision")
    parser.add_argument("--output-dir", type=Path,
                        default=Path(__file__).resolve().parents[1] / "build" / "one-hit-device")
    args = parser.parse_args()
    if args.timeout < 30 or args.asteroids_seconds <= 0 or args.bullethell_seconds <= 0:
        parser.error("Use --timeout >= 30 and positive collision wait limits")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.output_dir / "device-check.log"
    summary_path = args.output_dir / "device-check-summary.json"
    port = serial.Serial(port=None, baudrate=115200, timeout=.05, write_timeout=1)
    port.dtr = False
    port.rts = False
    port.port = args.port
    original_auto = None
    restored = False
    failure = None
    with log_path.open("w", encoding="utf-8") as log:
        monitor = Monitor(port, log, args.timeout)
        try:
            port.open()
            original_auto = probe(monitor)
            monitor.set_auto(False)
            mark = len(monitor.records)
            monitor.command("w")
            monitor.scene("fluid", mark, 4)
            first_hit(monitor, "ASTEROIDS", "A4", args.asteroids_seconds, rotate=True)
            # Manual down holds the ship at the lower wall without shooting.
            # The aimed enemy volleys eventually cross this fixed position.
            first_hit(monitor, "BULLETHELL", "B1", args.bullethell_seconds)
            memory = monitor.samples("memory")
            require(memory, "No MEMORY telemetry was received")
            require(all(all(number(record, key) is not None and number(record, key) > 0
                            for key in ("free", "min", "largest")) for record in memory),
                    "MEMORY telemetry is missing positive free/min/largest values")
            monitor.passed("memory_telemetry", samples=len(memory))
        except Exception as exc:
            failure = f"{type(exc).__name__}: {exc}"
            monitor.marker("FAIL " + failure)
        finally:
            if original_auto is not None and port.is_open:
                try:
                    restore(monitor, original_auto)
                    restored = True
                except Exception as exc:
                    restore_failure = f"Restoration failed: {type(exc).__name__}: {exc}"
                    failure = f"{failure}; {restore_failure}" if failure else restore_failure
                    monitor.marker(restore_failure)
            if port.is_open:
                port.close()
            if monitor.faults and failure is None:
                failure = monitor.faults[0]
            latest = {}
            for record in monitor.records:
                if record["kind"] in ("scene", "imu", "perf", "memory"):
                    latest[record["kind"]] = record["fields"]
            summary = {
                "passed": failure is None and restored, "port": args.port,
                "duration_seconds": round(monitor.elapsed(), 3),
                "original_auto": original_auto, "restored": restored,
                "failure": failure, "faults": monitor.faults,
                "checks": monitor.checks, "metrics": summarize(monitor.records),
                "phase_metrics": {phase: summarize([record for record in monitor.records
                                                    if record["phase"] == phase])
                                  for phase in dict.fromkeys(record["phase"] for record in monitor.records)},
                "final": latest,
                "telemetry": [record for record in monitor.records if record["kind"] != "event"],
                "first_hit_events": [record for record in monitor.records
                                     if " first hit " in record["line"]],
                "raw_log": str(log_path),
            }
            summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            print(f"{'PASS' if summary['passed'] else 'FAIL'}: {summary_path}", flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
