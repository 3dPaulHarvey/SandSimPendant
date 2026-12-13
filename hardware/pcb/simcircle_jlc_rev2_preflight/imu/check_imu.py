"""Check U2 and run baseline and ICM-42607-C host tests entirely in a temporary tree.

By default, no network access or permanent writes. --datasheets downloads the candidate
PDF into memory and compares it to the archived baseline with PyMuPDF. --record writes
the JSON report next to this script only after all checks succeed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REV1 = HERE.parent.parent / "simcircle_jlc_rev1"
PCB = REV1 / "simcircle_jlc_rev1.kicad_pcb"
OLD_PDF = REV1.parent / "simcircle_rev_b/reference/icm42670_datasheet_v1.0_mirror.pdf"
NEW_PDF = "https://atta.szlcsc.com/upload/public/pdf/source/20210820/C2879807_61BF821874ACAC6762CAFA3579D953BD.pdf"
SUITES = ["icm42670_driver_test", "lcd_mate_profile_test"]
REGS = [2, *range(9, 23), 31, 32, 33, 35, 36, 53, 54, 57, 58, 117]


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_board():
    # Read the embedded footprint on the actual routed revision, including the
    # bottom-side local pad centres. This is deliberately specific to KiCad 10.
    blocks = PCB.read_text(encoding="utf8").split('\n\t(footprint ')[1:]
    by_ref = {}
    for block in blocks:
        fp = block.split('\n\t)')[0]
        props = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', fp))
        by_ref[props["Reference"]] = (fp, props)
    u2, props = by_ref["U2"]
    require(props["MPN"] == "ICM-42670-P" and props["LCSC"] == "C3288646", "Wrong baseline")
    require('(layer "B.Cu")' in u2 and '(at 91.41 93.115)' in u2, "Placement changed")
    pads = u2.split('\n\t\t(pad ')[1:]
    expected = ['GND', None, None, None, '3V3', 'GND', 'GND', '3V3',
                None, None, None, '3V3', 'IMU_SCL', 'IMU_SDA']
    centres = ([(-1.1625, y) for y in (.75, .25, -.25, -.75)] +
               [(x, -.9125) for x in (-.5, 0, .5)] +
               [(1.1625, y) for y in (-.75, -.25, .25, .75)] +
               [(x, .9125) for x in (.5, 0, -.5)])
    require(len(pads) == len(expected), "U2 pad count")
    pin_map = {}
    for p in pads:
        idx = int(p.split('"')[1]) - 1
        net = re.search(r'\(net "([^"]+)"', p)[1]
        if net.startswith('unconnected-(U2-'):
            net = None
        xy, wh = [tuple(map(float, re.search(r'\(' + key + r' ([^)]+)\)', p)[1].split()))
                  for key in ('at', 'size')]
        size = (.475, .25) if abs(centres[idx][0]) > 1 else (.25, .475)
        require(net == expected[idx] and xy == centres[idx] and wh == size, f"U2 pin {idx+1}")
        require('(layers "B.Cu" "B.Mask" "B.Paste")' in p, "U2 pad layer")
        pin_map[idx + 1] = net
    require(len(pin_map) == 14, "Repeated pin")
    passives = {"C13": ("10nF", "C15195", "GND"), "C14": ("100nF", "C1525", "GND"),
                "C15": ("2.2uF", "C100082", "GND"), "R11": ("4.7k", "C23162", "IMU_SCL"),
                "R12": ("4.7k", "C23162", "IMU_SDA")}
    for ref, (value, code, net) in passives.items():
        fp, props = by_ref[ref]
        require((props["Value"], props["LCSC"]) == (value, code), ref)
        require(re.findall(r'\(net "([^"]+)"', fp) == ["3V3", net], f"{ref} connections")
    return {"U2_pin_map": pin_map, "passives_value_code_return": passives,
            "land_centres_mm_local_bottom": centres, "position_mm_KiCad": [91.41, 93.115]}


def compare_datasheets():
    import pymupdf
    with urllib.request.urlopen(NEW_PDF, timeout=30) as r:
        candidate = r.read()
    pattern = re.compile(r'Name:\s*(\w+) Address:\s*(\d+) \(([0-9A-Fa-f]+)h\) '
                         r'Serial IF: (\S+) Reset value: (0x\w+)')
    def extract(data, name):
        rows = {}
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            require(name in doc[0].get_text(), f"Incorrect PDF for {name}")
            for page in range(40, 72):
                s = ' '.join(doc[page-1].get_text().split())
                for label, decimal, hexa, access, reset in pattern.findall(s):
                    i = int(decimal)
                    if i in REGS:
                        require(i == int(hexa, 16) and i not in rows, label)
                        rows[i] = (label, access, reset, page)
        require(set(rows) == set(REGS), "Unrecognized register table")
        return rows
    old = OLD_PDF.read_bytes()
    before = extract(old, "ICM-42670-P")
    after = extract(candidate, "ICM-42607-C")
    require(all(before[i][:2] == after[i][:2] for i in REGS), "Name/access difference")
    require([i for i in REGS if before[i][2] != after[i][2]] == [0x75], "Unexpected reset")
    require((before[0x75][2], after[0x75][2]) == ("0x67", "0x61"), "Wrong identity")
    return {"DS-000451_sha256": digest(old), "DS-000398_sha256": digest(candidate),
            "candidate_source": NEW_PDF, "registers": [
                dict(address=hex(i), name=after[i][0], access=after[i][1],
                     old_reset=before[i][2], candidate_reset=after[i][2],
                     old_page=before[i][3], candidate_page=after[i][3]) for i in REGS]}


def replace(path, old, new, count=1):
    data = path.read_text(encoding='utf8')
    require(data.count(old) == count, f"Source changed in {path.name} at {old}")
    path.write_text(data.replace(old, new), encoding='utf8')


def stage_candidate(work):
    # These four substitutions are the only changes to firmware in the scratch tree.
    replace(work/'shared/ICM42670Motion.h', 'identity == 0x67', 'identity == 0x61')
    replace(work/'shared/ICM42670Motion.h', '"motion-mate"', '"motion-607-mate"')
    replace(work/'shared/BoardMotion.h', '"ICM-42670-P"', '"ICM-42607-C"')
    replace(work/'shared/BoardMotion.h', 'kBoardImuExpectedId = 0x67', 'kBoardImuExpectedId = 0x61')
    # Match the fake device and assertions to the new silicon. Keep all logic tests.
    replace(work/'tests/icm_mocks/Wire.h', 'identity = 0x67', 'identity = 0x61')
    replace(work/'tests/icm42670_driver_test.cpp', '0x67', '0x61', 2)
    replace(work/'tests/lcd_mate_profile_test.cpp', '"motion-mate"', '"motion-607-mate"')
    replace(work/'tests/lcd_mate_profile_test.cpp', 'old.begin("motion-icm"', 'old.begin("motion-mate"')


def run_host(compiler):
    flags = ["-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-DSIMCIRCLE_REV_B=1",
             "-DSIMCIRCLE_LCD_MATE=1", "-Itests/icm_mocks", "-Itests/mocks"]
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ["PATH"])
    results = []
    with tempfile.TemporaryDirectory(prefix="simcircle-imu-") as tmp:
        work = Path(tmp)
        for folder in ("shared", "tests/mocks", "tests/icm_mocks"):
            shutil.copytree(ROOT/folder, work/folder)
        for suite in SUITES:
            shutil.copyfile(ROOT/f"tests/{suite}.cpp", work/f"tests/{suite}.cpp")
        test = work/'tests/icm42670_driver_test.cpp'
        for variant in ('baseline', 'candidate'):
            if variant == 'candidate':
                stage_candidate(work)
            wrong_id, name = ('0x61', 'ICM-42670-P') if variant == 'baseline' else ('0x67', 'ICM-42607-C')
            original = test.read_bytes()
            extra = f"""int main() {{
  TwoWire other({wrong_id});
  motion::BoardMotion wrongChip(other);
  assert(!wrongChip.begin() && other.dataWrites == 0);
  assert(strcmp(motion::kBoardImuName, "{name}") == 0);
  assert(motion::kBoardImuExpectedId == Wire.registers[0x75]);
"""
            replace(test, "int main() {", extra)
            for suite in SUITES:
                exe = work/(suite + ".exe")
                subprocess.run([str(compiler), *flags, f"tests/{suite}.cpp", "-o", str(exe)],
                               cwd=work, env=env, check=True, timeout=60)
                out = subprocess.run([str(exe)], cwd=work, env=env, check=True,
                                     capture_output=True, text=True, timeout=15)
                results.append(dict(profile=variant, suite=suite, status="pass", log=out.stdout.strip()))
            test.write_bytes(original)
    return {"compiler": subprocess.check_output([str(compiler), "--version"], env=env,
            text=True).splitlines()[0], "flags": flags, "runs": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=os.environ.get('CXX') or shutil.which('g++')
                        or r"C:\msys64\ucrt64\bin\g++.exe")
    parser.add_argument("--datasheets", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    compiler = Path(shutil.which(args.compiler) or args.compiler).resolve(strict=True)
    files = [PCB, *(ROOT/"shared").glob("*.h"), *(ROOT/"tests/icm_mocks").glob("*.h"),
             *(ROOT/"tests/mocks").rglob("*.h"), *(ROOT/f"tests/{s}.cpp" for s in SUITES)]
    def hashes():
        return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in sorted(files)}
    original = hashes()
    result = {"scope": "Routed JLC-01 U2 and simulated ICM-42607-C profile. No hardware test.",
              "inputs_sha256": original, "board": check_board(),
              "datasheets": compare_datasheets() if args.datasheets else "skipped",
              "host": run_host(compiler)}
    require(hashes() == original, "Inputs changed during verification")
    result["inputs_unchanged"] = True
    if args.record:
        require(args.datasheets, "Recorded report must include both datasheets")
        (HERE/'imu_results.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print("PASS 14 U2 pads and five supporting parts. Four host suites passed. Inputs unchanged.")
    if args.datasheets:
        print("PASS 25 register addresses, names and access modes. Sole reset delta WHO_AM_I.")


if __name__ == "__main__":
    main()
