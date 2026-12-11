"""Inspect linked firmware: early HOLD must survive linking and precede constructors."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess


def symbols(nm, elf):
    text = subprocess.check_output([str(nm), '-C', str(elf)], text=True)
    result = {}
    for line in text.splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) == 3:
            try:
                result[fields[2]] = int(fields[0], 16)
            except ValueError:
                pass
    return result


def mapped_bytes(elf, address, size):
    data = elf.read_bytes()
    assert data[:6] == b'\x7fELF\x01\x01', 'Expected ESP32 ELF32 little-endian firmware'
    header = struct.unpack_from('<16sHHIIIIIHHHHHH', data)
    for index in range(header[12]):
        section = struct.unpack_from('<IIIIIIIIII', data, header[6] + index * header[11])
        base, offset, length = section[3:6]
        if base <= address and address + size <= base + length:
            return data[offset + address - base:offset + address - base + size]
    raise AssertionError('Constructor array is not mapped in ELF')


def verify_enabled(nm, elf, constructor):
    names = symbols(nm, elf)
    entry = '(anonymous namespace)::esp_system_init_fn_assert_power_hold'
    checkpoint = '(anonymous namespace)::recordPowerHoldCheckpoint()'
    assert entry in names and checkpoint in names, 'Early HOLD or constructor checkpoint was discarded'
    assert names[entry] == names['_esp_system_init_fn_array_start'], 'HOLD must be first CORE startup entry'
    start, end = names['__init_array_start'], names['__init_array_end']
    values = struct.unpack('<' + 'I' * ((end - start) // 4), mapped_bytes(elf, start, end - start))
    before, after = values.index(names[checkpoint]), values.index(names[constructor])
    # ESP-IDF 5.5.5 startup.c executes Xtensa's array from end to start.
    # https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_system/startup.c
    assert before > after, 'HOLD checkpoint must precede sketch global constructors'
    return {'elf': str(elf), 'sha256': hashlib.sha256(elf.read_bytes()).hexdigest(),
            'first_core_entry': entry, 'checkpoint_constructor_index': before,
            'sketch_constructor_index': after, 'constructor_execution_order': 'descending index (Xtensa ESP-IDF 5.5.5)'}


def main():
    local = Path(os.environ.get('LOCALAPPDATA', '.'))
    parser = argparse.ArgumentParser()
    parser.add_argument('--tool-dir', type=Path,
                        default=local / 'Arduino15/packages/esp32/tools/esp-x32/2601/bin')
    parser.add_argument('--revb-visualizer', type=Path,
                        default=local / 'SimCircle/build/RevB/MPU_Visualizer/MPU_Visualizer.ino.elf')
    parser.add_argument('--default-visualizer', type=Path,
                        default=local / 'SimCircle/build/MPU_Visualizer/MPU_Visualizer.ino.elf')
    parser.add_argument('--gravity-elf', type=Path)
    parser.add_argument('--output', type=Path, default=Path('build/revb-power/startup_audit.json'))
    args = parser.parse_args()
    nm = args.tool_dir / 'xtensa-esp-elf-nm.exe'
    enabled = [verify_enabled(nm, args.revb_visualizer, '_GLOBAL__sub_I_boardPower')]
    if args.gravity_elf:
        enabled.append(verify_enabled(nm, args.gravity_elf, '_GLOBAL__sub_I_tft'))
    default = symbols(nm, args.default_visualizer)
    assert not any('powerhold::' in name or 'assert_power_hold' in name or
                   'RevBPower' in name for name in default), 'Default diagnostic behavior must remain unchanged'
    report = {'status': 'PASS', 'enabled_profiles': enabled,
              'default_visualizer_sha256': hashlib.sha256(args.default_visualizer.read_bytes()).hexdigest(),
              'default_visualizer_has_no_latch_hook': True,
              'limitation': 'Verifies linked startup ordering, not physical voltage or boot duration.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: HOLD is first CORE startup entry; checkpoint precedes sketch globals; default visualizer has no latch hook.')


if __name__ == '__main__':
    main()
