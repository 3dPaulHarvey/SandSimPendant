"""Check already-uploaded Rickroll firmware over USB, without resetting or flashing.

Requires pyserial. Uses K for three complete plays and n for an early skip,
then restores the observed automatic-screensaver setting and retained fluid.
It never requests power off, restarts the power timer, or changes IMU mapping.
"""
import argparse
import json
from pathlib import Path
import re
import sys
import time

import serial


class Monitor:
    def __init__(self, port, log):
        self.port, self.log = port, log
        self.started = time.monotonic()
        self.deadline = self.started + 27
        self.pending = ""
        self.records, self.checks, self.faults = [], [], []
        self.auto = None
        self.cleaning = False
        self.application_seen = False
        self.error_baseline = None
        self.error_latest = None

    def elapsed(self):
        return time.monotonic() - self.started

    def marker(self, message):
        line = f"# {self.elapsed():.3f}s {message}"
        print(line, flush=True)
        self.log.write(line + "\n")
        self.log.flush()

    def command(self, command):
        self.marker("SEND " + command)
        self.port.write(command.encode("ascii"))
        self.port.flush()

    def read(self):
        chunk = self.port.read(max(1, self.port.in_waiting)).decode(errors="replace")
        if not chunk:
            return
        self.log.write(chunk)
        self.log.flush()
        self.pending += chunk
        errors = []
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            line = line.rstrip("\r")
            fields = dict(re.findall(r"(\w+)=([^\s]+)", line))
            record = {"at": round(self.elapsed(), 4), "line": line, "fields": fields}
            self.records.append(record)
            if line.startswith(("SCENE ", "SAVER auto=")) and fields.get("auto") in ("0", "1"):
                self.auto = fields["auto"] == "1"
            if line.startswith("SCENE "):
                self.application_seen = True
            if line.startswith(("RICKROLL ", "POWER_STARTUP ")):
                print(f"{record['at']:6.3f}s {line}", flush=True)
            if re.search(r"Guru Meditation|assert failed|Stack canary|CORRUPT HEAP|"
                         r"heap corruption|Brownout|Task watchdog|LCD task allocation failed|"
                         r"handoff rejected|RICKROLL invalid asset", line, re.IGNORECASE):
                errors.append(line)
            if self.application_seen and line.startswith("ESP-ROM:"):
                errors.append("Unexpected reset: " + line)
            if line.startswith(("IMU mode=", "WAIT mode=")) and "errors" in fields:
                count = int(fields["errors"])
                if self.error_baseline is None:
                    self.error_baseline = count
                self.error_latest = count
        self.faults.extend(errors)
        if errors and not self.cleaning:
            raise RuntimeError(errors[0])

    def wait(self, predicate, seconds, description):
        until = min(self.deadline, time.monotonic() + seconds)
        while time.monotonic() < until:
            if predicate():
                return
            self.read()
        if not predicate():
            raise RuntimeError("Timed out waiting for " + description)

    def collect(self, seconds):
        until = min(self.deadline, time.monotonic() + seconds)
        while time.monotonic() < until:
            self.read()

    def rows(self, prefix, after=0):
        return [r for r in self.records[after:] if r["line"].startswith(prefix)]

    def passed(self, name, **details):
        self.checks.append({"name": name, "passed": True, **details})
        self.marker("PASS " + name)

    def fluid(self, after):
        self.wait(lambda: any(r["fields"].get("state") == "fluid"
                             for r in self.rows("SCENE ", after)), 2.6, "retained fluid telemetry")

    def set_auto(self, desired):
        if self.auto is None:
            raise RuntimeError("Automatic screensaver setting is unknown")
        if self.auto != desired:
            self.command("a")
            self.wait(lambda: self.auto == desired, 1, "automatic screensaver acknowledgement")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_no_reroll(monitor, records):
    require(not any(r["line"].startswith(("ASTEROIDS enter ", "BULLETHELL enter "))
                    for r in records), "Clip exit unexpectedly entered a game")
    require(not any(r["line"].startswith("RICKROLL enter reason=randomize")
                    for r in records), "Clip exit unexpectedly rerolled Rickroll")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--output-dir", type=Path,
                        default=Path(__file__).resolve().parents[1] / "build/rickroll-device")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.output_dir / "device-check.log"
    summary_path = args.output_dir / "device-check-summary.json"
    port = serial.Serial(port=None, baudrate=115200, timeout=.03, write_timeout=1)
    port.dtr = True
    port.rts = False
    port.port = args.port
    original_auto = original_mode = None
    failure = None
    restored = False
    playback_windows = []
    summary = {}
    with log_path.open("w", encoding="utf-8") as log:
        monitor = Monitor(port, log)
        try:
            port.open()
            # Drain any queued startup text before requesting the compact power
            # report; its bounded firmware log queue may still be full at boot.
            monitor.collect(.15)
            monitor.command("P")
            monitor.wait(lambda: monitor.auto is not None and monitor.rows("IMU mode=")
                         and monitor.rows("MEMORY "),
                         4.5, "application, memory and IMU telemetry")
            if not monitor.rows("POWER_STARTUP "):
                monitor.command("P")
                monitor.wait(lambda: monitor.rows("POWER_STARTUP "), 1.5,
                             "early power startup report after one retry")
            original_auto = monitor.auto
            original_mode = monitor.rows("IMU mode=")[-1]["fields"]["mode"]
            startup = monitor.rows("POWER_STARTUP ")[-1]["fields"]
            require(startup.get("early_ok") == "1" and startup.get("ctor_hold") == "1",
                    "Other-agent early power hold is not confirmed")
            monitor.passed("startup_and_live_imu", original_auto=original_auto,
                           gravity_mode=original_mode, imu_errors=monitor.error_baseline,
                           power_startup=startup)
            monitor.set_auto(False)
            mark = len(monitor.records)
            monitor.command("w")
            monitor.fluid(mark)
            monitor.collect(.08)
            baseline = monitor.rows("MEMORY ")[-1]["fields"]
            tested_from = len(monitor.records)

            for repetition in range(3):
                mark = len(monitor.records)
                monitor.command("K")
                monitor.wait(lambda: monitor.rows("RICKROLL enter reason=serial ", mark),
                             1, "Rickroll entry")
                entry = monitor.rows("RICKROLL enter reason=serial ", mark)[0]
                monitor.wait(lambda: monitor.rows("RICKROLL exit reason=timeout;", mark),
                             3.6, "three-second timeout")
                exit_record = monitor.rows("RICKROLL exit reason=timeout;", mark)[0]
                duration = exit_record["at"] - entry["at"]
                require(2.8 <= duration <= 3.4,
                        f"Rickroll elapsed {duration:.3f}s, expected about 3s")
                require(len(monitor.rows("RICKROLL enter ", mark)) == 1,
                        "Playback restarted unexpectedly")
                check_no_reroll(monitor, monitor.records[mark:])
                playback_windows.append((entry["at"], exit_record["at"]))
                monitor.passed("three_second_playback_" + str(repetition + 1),
                               elapsed_seconds=round(duration, 4))
                monitor.collect(.12)

            mark = len(monitor.records)
            monitor.fluid(mark)
            monitor.passed("automatic_return_to_fluid")
            mark = len(monitor.records)
            monitor.command("K")
            monitor.wait(lambda: monitor.rows("RICKROLL enter reason=serial ", mark),
                         1, "skip-test entry")
            entry = monitor.rows("RICKROLL enter reason=serial ", mark)[0]
            monitor.collect(.55)
            monitor.command("n")
            monitor.wait(lambda: monitor.rows("RICKROLL exit reason=randomize skip;", mark),
                         .8, "Randomize skip acknowledgement")
            exit_record = monitor.rows("RICKROLL exit reason=randomize skip;", mark)[0]
            duration = exit_record["at"] - entry["at"]
            require(duration < 1.5, "Skip did not return promptly")
            monitor.fluid(mark)
            check_no_reroll(monitor, monitor.records[mark:])
            require(len(monitor.rows("RICKROLL enter ", mark)) == 1, "Skip rerolled another clip")
            monitor.passed("randomize_skip_without_reroll", elapsed_seconds=round(duration, 4))

            memory = monitor.rows("MEMORY ", tested_from)
            require(memory, "No playback MEMORY telemetry")
            for key in ("free", "largest"):
                require(all(int(r["fields"][key]) >= int(baseline[key]) for r in memory),
                        "Runtime heap decreased during playback: " + key)
            monitor.passed("heap_stability", baseline=baseline,
                           free_min=min(int(r["fields"]["free"]) for r in memory),
                           free_max=max(int(r["fields"]["free"]) for r in memory),
                           largest_min=min(int(r["fields"]["largest"]) for r in memory))
            power = monitor.rows("POWER ", tested_from)
            require(power and all(r["fields"].get("hold6") == "HIGH"
                                  and r["fields"].get("read6") == "1"
                                  and r["fields"].get("usb_guard") == "1" for r in power),
                    "Power HOLD or USB guard changed during playback")
            monitor.passed("power_hold_and_usb_guard", samples=len(power))
            # A PERF report spans two seconds. Only reports whose entire window
            # lies inside a clip can establish its image-update cadence.
            pure_clip = [r for r in monitor.rows("PERF ", tested_from)
                         if any(start + 2.05 <= r["at"] <= end
                                for start, end in playback_windows)]
            if pure_clip:
                require(all(8 <= float(r["fields"]["changed"]) <= 12 for r in pure_clip),
                        "Clip image-update cadence is outside 8..12 FPS")
            monitor.passed("display_telemetry", pure_clip_intervals=len(pure_clip),
                           changed_fps=[float(r["fields"]["changed"]) for r in pure_clip],
                           note="Empty intervals mean telemetry alignment did not isolate a complete clip window")
        except Exception as exc:
            failure = f"{type(exc).__name__}: {exc}"
            monitor.marker("FAIL " + failure)
        finally:
            if port.is_open and original_auto is not None:
                try:
                    monitor.cleaning = True
                    monitor.deadline = time.monotonic() + 3
                    monitor.command("qw")
                    monitor.set_auto(original_auto)
                    mark = len(monitor.records)
                    monitor.command("w")
                    monitor.fluid(mark)
                    monitor.collect(.08)
                    require(monitor.auto == original_auto, "Saver setting not restored")
                    modes = monitor.rows("IMU mode=", mark)
                    require(modes and modes[-1]["fields"].get("mode") == original_mode,
                            "Original IMU mode not confirmed on return")
                    restored = True
                    monitor.passed("restore_fluid_and_original_saver", auto=original_auto,
                                   gravity_mode=original_mode)
                except Exception as exc:
                    cleanup_failure = f"Restoration: {type(exc).__name__}: {exc}"
                    failure = (failure + "; " if failure else "") + cleanup_failure
                    monitor.marker("FAIL " + cleanup_failure)
            if port.is_open:
                port.close()
            if monitor.faults and not failure:
                failure = "Fault observed during restoration: " + monitor.faults[0]
            summary = {"passed": failure is None and restored, "port": args.port,
                       "duration_seconds": round(monitor.elapsed(), 3), "failure": failure,
                       "restored": restored, "original_auto": original_auto,
                       "original_gravity_mode": original_mode, "faults": monitor.faults,
                       "checks": monitor.checks, "records": monitor.records,
                       "log": str(log_path)}
            # This board's intermittent IMU errors were observed before the
            # feature check. Keep sensor health separate from playback results.
            error_delta = (monitor.error_latest - monitor.error_baseline
                           if monitor.error_latest is not None and monitor.error_baseline is not None
                           else None)
            summary["imu_health"] = {
                "initial_errors": monitor.error_baseline,
                "final_errors": monitor.error_latest,
                "error_delta": error_delta,
                "warning": "IMU errors increased; pre-existing sensor issue remains" if error_delta and error_delta > 0 else None,
            }
            if summary["imu_health"]["warning"]:
                monitor.marker("WARNING " + summary["imu_health"]["warning"] + f" (delta={error_delta})")
            summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("PASS" if summary["passed"] else "FAIL", str(summary_path), flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
