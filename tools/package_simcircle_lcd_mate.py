"""Publish the checked, unrouted measured-LCD sample without replacing prior boards."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hardware/pcb/simcircle_lcd_mate"
NAME = "simcircle_lcd_mate"
MECH = ROOT / "tmp/simcircle_lcd_mechanical"
WORK = ROOT / "tmp/simcircle_mating_board"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


README = '''# SimCircle measured LCD mating board

**UNROUTED PLACEMENT SAMPLE. This is an editable PCB and mechanical study, not a working-board or fabrication release. No Gerbers are included.**

Open [the KiCad project](simcircle_lcd_mate.kicad_pro), [the preview](preview/sample_board.png), or [the sandwich STEP assembly](mechanical/simcircle_sandwich.step). The STEP can be opened in SolidWorks or FreeCAD. The KiCad board shows the controller alone; the assembly STEP and stack previews include the LCD.

All 69 SMT components and the USB connector fit on the motherboard rear. The front has no fitted components, but through-hole leads and solder can project into the gap. Two populated faces would provide more placement freedom; one populated face is geometrically feasible here and supports the closer display sandwich. Complete two-layer routing has not yet been established.

## Mechanical construction

The outline follows the analytic geometry of the owner's measured STEP, corroborated against the STL. Its circle is **37.00 mm**, despite the filename saying38mm. It has a **23.00 mm-wide lower neck/tab** and **45.50 mm overall height**. Two2.00mm nonplated holes match the LCD model at X=+/-9.625mm,Y=21.15mm relative to the circle center. Select mounting hardware and final hole clearance before manufacturing; a2mm modeled hole is not a qualified M2 fastener clearance specification.

The motherboard remains two copper layers and nominal1.6mm finished thickness. The model's display PCB is1.4mm thick, its front display body extends to3mm from the LCD PCB underside, and its two rear component blocks protrude1mm.

The working assembly has **2.5mm between PCB faces**, leaving1.5mm under the modeled LCD rear blocks. This is provisional: actual header plastic, pin lengths, lead trimming, solder, spacers and tolerances can require more. Use enclosure supports or appropriate spacers to support the display and cable loads. Do not rely on the seven soldered electrical pins alone.

The nominal CAD envelope including rear components and USB is about37mm wide,47.95mm long and10.59mm thick. It excludes the battery, wires, enclosure, mounting hardware and mating USB plug/cable. Several package bodies are approximate; these are not final enclosure tolerances. KiCad's STEP exporter emits a1.51mm dielectric body; the sandwich CAD adds a symmetric0.045mm envelope on each face to represent the nominal1.6mm copper/mask stack.

USB exits at12o'clock in the screen's front view. The GCT USB4085 body extends **2.45mm** beyond the circle. The approximate3.5mm request was reduced to keep all mounting lands and drills supported: the checked minimum copper-edge clearance is0.411mm and drill-edge clearance0.561mm. Physical cable housing and enclosure mating are still unverified.

The original SolidWorks, STEP and STL files are preserved in `reference/user_models/`. `reference/lcd_mechanical_contract.json` identifies measured geometry and uncertain features. The derived LCD body model removes the dummy header bars; preview pins are illustrative0.64mm squares, not measured pin dimensions.

## LCD header and remote wiring

J3 uses seven plated **1.10mm holes at2.54mm pitch**, consistent with the reported breadboard fit. The row center is provisionally X=0,Y=24.75mm; pin1 is X=-7.62mm and pin7 is X=+7.62mm. Its absolute location comes from the dummy-header region and must be checked on the actual module.

Viewed from the screen/front, left to right:

| J3 pin | LCD label | Motherboard net / GPIO |
|---|---|---|
| 1, square | RST | LCD_RST / GPIO8 |
| 2 | CS | LCD_CS / GPIO1 |
| 3 | DC | LCD_DC / GPIO2 |
| 4 | SDA | LCD_MOSI / GPIO9 |
| 5 | SCL | LCD_SCK / GPIO7 |
| 6 | GND | system GND |
| 7 | VCC | SYS_SW, switched module supply |

VCC is not regulated3.3V. The retained circuit assumes the purchased3-5V display module; do not substitute a bare panel on this rail. No extra display RAM chip is needed; ESP32-S3FH4R2 retains its in-package4MB flash and2MB QSPI PSRAM.

Three remote-button wire pairs sit at the lower left in the screen's front view. Rear views mirror their apparent position. Each normally-open switch connects its red and black wires when pressed:

| Button | Header | Red, square pad1 | Black, round pad2 |
|---|---|---|---|
| POWER | J5 | GATE | system GND |
| GAME1 | J6 | GAME1 / GPIO10 | system GND |
| GAME2 | J7 | GAME2 / GPIO11 | system GND |

Black button wires must not connect to raw battery negative CELL_N. J1 is raw cell BAT_POS/CELL_N; its square pad1 is positive. J4 connects the cell-mounted103AT-2 thermistor; J8 is UART TX/RX/systemGND. No onboard user pushbuttons or status/RGB LEDs are fitted. D1 is a required latch Schottky diode, not an LED; the screen's backlight remains.

Print [the mating template](mechanical/mating_fit_template.pdf) at100%/Actual Size and verify its50mm scale before comparing the real module. It checks nominal XY alignment, not solder or manufacturing tolerances.

## Verification and remaining work

Fresh native KiCad checks: **0 geometric violations,0 schematic-parity findings and0 ERC findings**. The design has82 references:80 preserved electrical references plus two mounting holes, with56 active nets and38 singleton NC nets. There are **201 unconnected items and no routed tracks/copper pours**. This is deliberately an unrouted sample.

Independent review checks native geometry, all80 retained value/MPN/footprint/pad/net contracts, mounting holes, header order/pitch, component faces, package overlaps, copper/drill edge clearance and14 quiet-ground reserve checks. It reports0 issues/0 warnings; its22 negative-mutation tests reject representative corruptions. These checks do not establish electrical operation or routing feasibility.

The MCU/clock and IMU clusters retain their relative geometry. The converter input capacitors were improved to approximately2.197mm and1.493mm from VIN. FET gate bleeders were moved near their FETs. **Protection routing remains a significant constraint:** battery negative to the FET pair spans about30.9mm and a FET-to-shunt connection about33.6mm. Wide current paths, voltage drop, thermal behavior and Kelvin sensing need review during routing; placement may need to change. Keep the front reference ground continuous under the reserved MCU/clock/IMU/converter/USB regions.

All28 thermal holes under U1/U3/U4 retain their requirement for filled, planarized, copper-capped vias. Vendor acceptance and cost for that two-layer process, stencil/hidden-joint inspection and final silkscreen capability remain manufacturing checks. Charging remains approximately100mA for the500mAh cell; the battery's25C discharge marking is not a charge-current rating.

The new opt-in firmware profile accounts for U2 on B.Cu at0degrees. Both sketches compile and targeted mapping/calibration regressions pass. See [firmware instructions](README_FIRMWARE.md). Actual PSRAM, heap, four-direction tilt, startup/latch, USB, charging/protection and display operation still require a built prototype. No device was flashed.

Reproduction tools are in the repository's `tools/`: `stage_simcircle_lcd_mate.py`, `render_simcircle_lcd_mate.py`, `export_simcircle_lcd_mate.py`, `build_simcircle_sandwich_step.py`, `make_lcd_mating_template.py` and `package_simcircle_lcd_mate.py`. The placement workflow and exact review evidence are under `placement_review/`. Earlier PCB projects and original user models were not overwritten.
'''

FIRMWARE = '''# LCD-mate firmware profile

This board uses the same electrical GPIO assignments as RevB, but its IMU is mounted on the rear at native KiCad0degrees. Build with **both** `SIMCIRCLE_REV_B=1` and `SIMCIRCLE_LCD_MATE=1`; the latter alone is rejected. Use the repository-root compile-only helper:

```powershell
.\\build-lcd-mate-firmware.ps1 -Sketch Gravity_Sand
.\\build-lcd-mate-firmware.ps1 -Sketch MPU_Visualizer
```

The existing prototype and RevB profiles retain their behavior. The new profile uses swap=true,flipX=false,flipY=true to preserve the baseline screen response when rear placement preserves chipX and reverses chipY/Z. Raw accelerometer and gyro vectors remain in the same physical chip frame. The visualizer's flat calibration expects DISPLAY UP (chip down). Confirm real LCD rotation with four-direction tilt after assembly.

Saved screen mapping uses `gravity-mate`; raw ICM calibration uses `motion-mate`, separate from existing profiles. Both sketches successfully compiled with4MB DIO flash and2MB QSPI PSRAM enabled. Native tests cover four-direction physical tilt equivalence, face-down flat calibration, unchanged raw axes and old profiles, GPIO/charger/no-RGB behavior and invalid profile rejection; existing motion and power regressions also pass. No hardware was flashed.

Gravity_Sand uses1,066,292 bytes of its1,310,720-byte app slot. Its exact remaining static `dram0_0_seg` linker margin is only **1,672 bytes** (340,088/341,760 used/reserved, including the IRAM-overlap reservation). Arduino's42,376-byte summary difference is not that linker margin or measured runtime heap. Runtime heap/DMA availability and PSRAM initialization remain unmeasured. MPU_Visualizer uses366,624 bytes flash and29,792 bytes reported static RAM. See `reference/firmware_validation.json` for exact source/binary/map hashes and limitations.

TP1 EN, TP2 BOOT and TP3 GND are flat rear-side service contacts. To enter ROM USB download, hold the remote POWER switch, short BOOT to GND, briefly short EN to GND, then release BOOT after ROM entry. Keep POWER held while flashing; the ROM does not assert the firmware power latch. There are no onboard boot/reset switches.

The full application source lives in the surrounding SimCircle repository, not this PCB ZIP. This is a build-tested orientation profile, not physical board validation. There is no firmware upload or production programming image in this package.
'''


def main(stage):
    stage = stage.resolve()
    assert not OUT.exists(), "Publish to a new folder; do not silently replace a user project"
    independent = read(MECH / "candidate_review.json")
    preserve = read(stage / "circuit_preservation_audit.json")
    status = read(stage / "stage_status.json")
    assert independent["status"] == "PASS" and not independent["issues"] and not independent["warnings"]
    assert independent["candidate_sha256"] == preserve["candidate_sha256"] == sha(WORK / "placement_candidate.kicad_pcb")
    assert status["checks"] == {"violations": 0, "unconnected_items": 201, "schematic_parity": 0}
    assert status["board_sha256"] == sha(stage / (NAME + ".kicad_pcb"))
    assert read(stage / "preview/render_manifest.json")["source_board_sha256"] == status["board_sha256"]
    assert read(stage / "schematic_net_audit.json")["status"] == "PASS"
    firmware = read(WORK / "independent_review/firmware_validation.json")
    assert all(build["status"] == "PASS" for build in firmware["builds"].values())
    assert all(sha(ROOT / path) == checksum for path, checksum in firmware["source_sha256"].items())
    shutil.copytree(stage, OUT, ignore=shutil.ignore_patterns("*.kicad_prl", "*.lck", "~*", "*.FCStd1"))
    review = OUT / "placement_review"
    review.mkdir()
    for filename in ["candidate_review.json", "checker_mutation_tests.json", "INDEPENDENT_REVIEW.md", "check_integrated_candidate.py", "test_candidate_checker.py"]:
        shutil.copyfile(MECH / filename, review / filename)
    for filename in ["placements.json", "README.md", "prepare.py", "pack.py", "polish.py", "local_revision.py", "build_candidate.py"]:
        shutil.copyfile(WORK / filename, review / ("placement_" + filename if filename == "README.md" else filename))
    for filename in ["REAR_INTEGRATION_REVIEW.md", "firmware_task_diff.json"]:
        shutil.copyfile(WORK / "independent_review" / filename, review / filename)
    for filename in ["lcd_user_full_normalized.step", "lcd_body_no_dummy_header.step", "model_orthographic.png"]:
        shutil.copyfile(MECH / filename, OUT / "reference" / filename)
    write = lambda path, data: path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    write(OUT / "reference/firmware_validation.json", firmware)
    old_profile = OUT / "reference/firmware_profile.json"
    old_profile.rename(old_profile.with_name("baseline_firmware_profile.json"))
    write(OUT / "reference/firmware_profile.json", {"flags": ["SIMCIRCLE_REV_B=1", "SIMCIRCLE_LCD_MATE=1"],
          "U2": "B.Cu native0degrees", "validation": "firmware_validation.json", "instructions": "../README_FIRMWARE.md"})
    models = OUT / "reference/user_models"
    models.mkdir()
    originals = [Path("C:/Users/kirkpc/Desktop") / name for name in ["37648490724969314078.STEP", "Circular TFT Screen 38mm DIMENSIOSN.STL", "Circular TFT Screen 38mm DIMENSIOSN.SLDPRT"]]
    source_hashes = {}
    for source in originals:
        source_hashes[str(source)] = sha(source)
        shutil.copyfile(source, models / source.name)
        assert sha(models / source.name) == source_hashes[str(source)]
    write(models / "source_manifest.json", source_hashes)
    for ext in ["pdf", "png"]:
        old = OUT / "schematic_preview" / ("simcircle_rev_b." + ext)
        if old.exists():
            old.rename(old.with_name(NAME + "." + ext))
    template = __import__("make_lcd_mating_template")
    template.main(OUT / "mechanical")
    cad_report = read(OUT / "mechanical/assembly_fit_report.json")
    cad_report["source_board_sha256"] = status["board_sha256"]
    cad_report["CAD_files_sha256"] = {p.name: sha(p) for p in (OUT / "mechanical").glob("*.step")}
    write(OUT / "mechanical/assembly_fit_report.json", cad_report)
    (OUT / "README.md").write_text(README, encoding="utf-8")
    (OUT / "README_FIRMWARE.md").write_text(FIRMWARE, encoding="utf-8")
    (OUT / "FABRICATION_NOTES.txt").write_text("UNROUTED PLACEMENT SAMPLE - NO GERBERS\n\n201 unconnected items remain. Do not order as a working PCB.\nTwo copper layers;69SMT plus USB on rear. Header position and2.5mm gap provisional.\nRetain28 filled, planarized, copper-capped thermal holes; vendor process review required.\nComplete routing, current/Kelvin/ground review, physical mating checks and prototype tests before release.\n", encoding="utf-8")
    manifest = {"status": "UNROUTED PLACEMENT SAMPLE", "board_sha256": status["board_sha256"],
        "candidate_sha256": preserve["candidate_sha256"], "checks": status["checks"],
        "source_user_model_hashes": source_hashes, "files": {}}
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            manifest["files"][path.relative_to(OUT).as_posix()] = sha(path)
    write(OUT / "sample_manifest.json", manifest)
    archive = OUT.with_name(NAME + "_placement_sample.zip")
    assert not archive.exists()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():z.write(path, (Path(OUT.name) / path.relative_to(OUT)).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for rel, checksum in manifest["files"].items():
            assert hashlib.sha256(z.read(OUT.name + "/" + rel)).hexdigest() == checksum
    assert all(sha(path) == checksum for path, checksum in source_hashes.items())
    print(json.dumps({"project": str(OUT), "archive": str(archive), "archive_sha256": sha(archive),
        "archive_bytes": archive.stat().st_size, "files": len(manifest["files"])+1, "checks": status["checks"]}))


if __name__ == "__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--stage",type=Path,required=True)
    main(ap.parse_args().stage)
