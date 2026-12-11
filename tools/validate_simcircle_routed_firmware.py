"""Build the final LCD-mate profile and bind the results to current sources.

Compile only: this tool never opens a serial port or flashes hardware.
"""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
from simcircle_lcd_routed_profile import SIGNAL_MOVES

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'tmp/lcd_mate_routing/firmware_routed_validation.json'
LOCAL=Path(os.environ['LOCALAPPDATA'])

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def snapshot():
    files=[]
    for folder in ['shared','Gravity_Sand','MPU_Visualizer']:
        files.extend(p for p in (ROOT/folder).rglob('*') if p.suffix in ['.h','.cpp','.ino'])
    return {str(p.relative_to(ROOT)):sha(p) for p in sorted(files)}
def run(script,*args):
    result=subprocess.run(['powershell.exe','-NoProfile','-File',str(ROOT/script),*args],cwd=ROOT,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
    print(result.stdout,flush=True)
    if result.returncode:raise RuntimeError(str(script)+' failed: '+str(result.returncode))
    return result.stdout

def main():
    before=snapshot()
    old=json.loads(DEST.read_text(encoding='utf-8')) if DEST.exists() else None
    if old:
        archive=DEST.with_name('firmware_routed_validation_'+sha(DEST)[:12]+'.json')
        if not archive.exists():archive.write_bytes(DEST.read_bytes())
    run(Path('tests/run-lcd-mate-native.ps1'))
    run(Path('tests/run-revb-power-native.ps1'))
    apps={}
    for name in ['Gravity_Sand','MPU_Visualizer']:
        log=run(Path('build-lcd-mate-firmware.ps1'),'-Sketch',name)
        flash=re.search(r'Sketch uses (\d+) bytes.*?Maximum is (\d+) bytes',log)
        ram=re.search(r'Global variables use (\d+) bytes.*?leaving (\d+) bytes.*?Maximum is (\d+) bytes',log)
        assert flash and ram, 'Missing Arduino build size summary'
        build=LOCAL/'SimCircle/build/LCDMate'/name
        mapping=(build/(name+'.ino.map')).read_text(encoding='utf-8')
        region=re.search(r'^dram0_0_seg\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)',mapping,re.M)
        tail=re.search(r'^\s*(0x[0-9a-f]+)\s+_bss_end =',mapping,re.M)
        assert region and tail
        origin,length,end=int(region[1],16),int(region[2],16),int(tail[1],16)
        assert 0<=end-origin<=length
        options=json.loads((build/'build.options.json').read_text())
        fqbn=options['fqbn']
        assert all(s in fqbn for s in ['FlashSize=4M','PSRAM=enabled','FlashMode=dio'])
        opts=json.dumps(options)
        assert 'SIMCIRCLE_REV_B=1' in opts and 'SIMCIRCLE_LCD_MATE=1' in opts
        config=(build/'sdkconfig').read_text()
        assert 'CONFIG_SPIRAM_MODE_QUAD=y' in config and 'CONFIG_SPIRAM_MODE_OCT=y' not in config
        artifacts={}
        for file in [name+'.ino.elf',name+'.ino.bin',name+'.ino.map','build.options.json','sdkconfig']:
            path=build/file;artifacts[file]={'path':str(path),'sha256':sha(path),'bytes':path.stat().st_size}
        apps[name]={'compile_exit_code':0,'flash_bytes':int(flash[1]),'app_partition_bytes':int(flash[2]),
                    'Arduino_reported_static_RAM_bytes':int(ram[1]),'Arduino_summary_remaining_bytes':int(ram[2]),
                    'dram0_region_origin':hex(origin),'dram0_region_bytes':length,'dram0_bss_end':hex(end),
                    'dram0_used_and_reserved_bytes':end-origin,'dram0_linker_margin_bytes':origin+length-end,
                    'artifacts':artifacts,'compile_log_sha256':sha(ROOT/'build/LCDMate'/name/'compile.log'),
                    'fqbn':fqbn}
    assert snapshot()==before,'Firmware sources changed during validation'
    native={}
    for name in ['prototype.log','revb.log','lcd_mate.log','profile_guard.log']:
        path=ROOT/'build/LCDMate/native'/name
        native[name]={'sha256':sha(path),'result':'PASS'}
    native['revb_power_test']={'sha256':sha(ROOT/'build/revb-power/native-test.log'),'result':'PASS'}
    report={'status':'COMPILE_AND_NATIVE_PROFILE_TESTS_PASSED','profile':'SIMCIRCLE_REV_B=1 and SIMCIRCLE_LCD_MATE=1',
            'GPIO':{net:change['gpio'] for net,change in SIGNAL_MOVES.items()},
            'legacy_RevB_and_prototype_maps_unchanged':True,'USB_input_limit_mA':100,
            'source_hashes':before,'build_scripts_sha256':{p:sha(ROOT/p) for p in ['build-lcd-mate-firmware.ps1','tests/run-lcd-mate-native.ps1','tools/validate_simcircle_routed_firmware.py']},
            'native_tests':native,'applications':apps,'no_hardware_flashed':True,
            'memory_compatibility_review':{'part':'ESP32-S3FH4R2, 4 MB Quad flash and 2 MB Quad PSRAM',
                'current_linker_results':{name:{key:row[key] for key in ['dram0_linker_margin_bytes','Arduino_summary_remaining_bytes']} for name,row in apps.items()},
                'margin_meaning':'The DRAM linker tail is not total runtime free heap. Neither it nor the Arduino summary is a measured heap figure.',
                'profile_verified':'4 MB flash, enabled Quad PSRAM; no Octal memory configuration',
                'not_measured':['Physical PSRAM initialization and capacity','Runtime internal heap and largest contiguous block','Task/queue creation and stack high-water marks','USB, display, motion and charging operation']},
            'limits':['Compile success is not physical/runtime validation.','The charger still defaults to 100 mA total USB input.']}
    DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(DEST),'status':report['status'],'GPIO':report['GPIO'],
        'builds':{n:{k:v for k,v in a.items() if k not in ['artifacts','fqbn']} for n,a in apps.items()}}),flush=True)

if __name__=='__main__':main()
