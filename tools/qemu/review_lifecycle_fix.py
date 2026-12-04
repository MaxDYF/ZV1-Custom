"""Bind lifecycle regressions and native UI replay to the exact offline package.

No camera access. A passing report does not establish real Sony power/ISP
stability or identify the earlier device reboot's root cause.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cycles', type=Path, required=True)
    p.add_argument('--functional', type=Path, required=True)
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--marks', type=Path, required=True)
    p.add_argument('--performance-baseline', type=Path, required=True)
    p.add_argument('--network-fix', action='store_true', help='Require native suspend/client regression and account for the socket liveness probe')
    a = p.parse_args()
    subprocess.run([sys.executable, str(ROOT/'tools/build/review_lut.py')], check=True, cwd=ROOT)
    out = ROOT/('build_out/network-fix' if a.network_fix else 'build_out/lifecycle-fix')
    out.mkdir(parents=True, exist_ok=True)
    package = ROOT/'build_out/zv1-lut-upstream'
    review = read(package/'install-review.json')
    profile = read(a.profile)
    hashes = review['files_sha256']
    assert profile['qemu_only'] and profile['lcd_fixture']
    assert profile['production_preload_sha256'] == hashes['libzvc_preload.so']
    assert profile['production_boot_sha256'] == hashes['zvc_boot.elf']
    runs = {}
    for label, directory in [('cycles', a.cycles), ('functional', a.functional)]:
        inputs = read(directory/'input-verification.json')
        execution = read(directory/'execution-profile.json')
        assert execution['initrd_sha256'] == profile['initrd_sha256']
        assert inputs['qemu_exit_code'] == 0 and inputs['all_inputs_delivered']
        assert inputs['commands_consumed'] == inputs['commands_total']
        serial = (directory/'serial.log').read_bytes()
        assert serial.count(b'input.posted ') == inputs['keys_expected'] == inputs['keys_posted']
        for bad in (b'input.rejected', b'UNSUPPORTED', b'Illegal instruction', b'Segmentation fault', b'Kernel panic',
                    b'LCD: status publish failed', b'runtime fault:', b'LDEC.cpu.failed', b'GEMINI.cpu.unsupported'):
            assert bad not in serial, (label, bad)
        backs = re.findall(rb'incident.back.consumed ([^\r\n]+)', serial)
        if label == 'cycles':
            assert inputs['keys_posted'] == 147 and backs == [b'0x1', b'0']*10
        else:
            assert inputs['keys_posted'] == 52 and backs == [b'0', b'0', b'0x1', b'0x1', b'0x1']
            assert b'ZVAN1' in serial, 'native View32 cancel action was not observed'
        runs[label] = {'directory': str(directory.resolve()), 'inputs': inputs,
                       'serial_sha256': sha(directory/'serial.log'), 'execution': execution,
                       'back_consumed': [int(x, 16) for x in backs]}
    marks = read(a.marks)
    factory = struct.pack('<9H',512,0,0,0,512,0,0,0,512)
    calibrated = struct.pack('<9H',548,0,0,0,500,0,0,0,480)
    saved = struct.pack('<9H',552,0,0,0,499,0,0,0,474)
    curve = struct.pack('<33H',*[i*50 for i in range(33)])
    checks = {}
    for name, i in marks.items():
        matrix = (a.functional/f'lcd-{i:03d}-matrix.bin').read_bytes()
        source = (a.functional/f'lcd-{i:03d}-source-matrix.bin').read_bytes()
        assert matrix == source, (name, 'source/Slot0 mismatch')
        expected = factory if name in ('compare_factory','disabled','reset') else saved if name in ('edit_saved','reopened') else calibrated
        assert matrix == expected, (name, 'matrix mismatch')
        if expected == factory:
            lut = (a.functional/f'lcd-{i:03d}-lut.bin').read_bytes()
            assert all(lut[c*80:c*80+66] == curve for c in range(3)), (name, 'factory curve mismatch')
        checks[name] = sha(a.functional/f'lcd-{i:03d}-matrix.bin')
    for path in a.cycles.glob('lcd-*-matrix.bin'):
        assert path.read_bytes() == calibrated, path.name
    performance = read(package/'menu-performance.json')
    baseline = read(a.performance_baseline)
    assert performance['preload_sha256'] == hashes['libzvc_preload.so']
    if a.network_fix:
        network=read(ROOT/'build_out/lcd-network-regression/review.json')
        assert network['status']=='lcd_native_network_suspend_passed' and network['cycles']=={'off':20,'on':20}
        assert network['boot_sha256']==hashes['zvc_boot.elf'] and network['preload_sha256']==hashes['libzvc_preload.so']
        assert set(performance['workloads'])==set(baseline['workloads'])
        for name,after in performance['workloads'].items():
            before=baseline['workloads'][name]
            if name=='lcd_two_pages':
                # Socket address setup replaces filesystem flock probing.
                # Allow at most 1% extra ARM instructions, no extra syscalls,
                # flash opens, mprotect calls or label updates.
                assert after['instructions']<=before['instructions']*1.01
                assert {k:v for k,v in after.items() if k!='instructions'}=={k:v for k,v in before.items() if k!='instructions'}
            else:assert after==before
    else:
        assert performance['workloads'] == baseline['workloads'], 'menu workload regressed/changed; review required'
    process = read(ROOT/'build_out/lcd-process-regression/investigation.json')
    assert process['status'] == 'lcd_process_lifecycle_passed' and all(process['markers'].values())
    expected_files = {'libzvc_preload.so','zvc_boot.elf','lut_view.bin','style_menu.bin','zvc_fl4.ko','zve10_looks.bin'}
    assert set(hashes) == expected_files
    candidate = out/('candidate-'+hashes['zvc_boot.elf'][:12])
    candidate.mkdir(exist_ok=True)
    for name in sorted(expected_files | {'manifest.json'}):
        shutil.copy2(package/'prebuilt'/name,candidate/name)
        assert sha(candidate/name) == sha(package/'prebuilt'/name)
    (candidate/'README.txt').write_text(
        'Offline ZV-1 2.01 repair candidate. Not installed on camera.\n'
        'Use the controlled upgrade path, preserving the camera current LUT bundle, zvc.cfg and lcd.cfg.\n'
        'The included LUT bundle is the original18 build default. Do not directly overwrite camera files.\n'
        'Full Sony power/ISP stability and the earlier reboot root cause remain unverified.\n',encoding='utf-8')
    result = {
        'status': 'offline_network_suspend_fix_verified' if a.network_fix else 'offline_lifecycle_fix_qemu_verified', 'camera_written': False,
        'hardware_verified': False, 'real_power_cycle_verified': False, 'prior_reboot_root_cause_proven': False,
        'files_sha256': hashes, 'native_ui_runs': runs, 'functional_ram_checkpoints': checks,
        'candidate_directory': str(candidate),
        'process_regression_markers': process['markers'], 'menu_workloads_unchanged': performance['workloads']==baseline['workloads'],
        'menu_workloads': performance['workloads'],
        'scope': 'Actual Sony UI with raster/ISP substitutes; real Linux process faults with synthetic VPH RAM',
        'evidence_sha256': {str(p.resolve()):sha(p) for p in (
            a.profile, a.marks, a.performance_baseline,
            ROOT/'tools/qemu/review_lifecycle_fix.py', package/'install-review.json',
            ROOT/'build_out/lcd-process-regression/investigation.json')},
    }
    if a.network_fix:
        result['network_regression']=network
        result['evidence_sha256'][str((ROOT/'build_out/lcd-network-regression/review.json').resolve())]=sha(ROOT/'build_out/lcd-network-regression/review.json')
    (out/'review.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
