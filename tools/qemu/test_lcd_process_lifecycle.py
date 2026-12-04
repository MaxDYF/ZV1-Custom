"""Exercise LCD signal, retained-RAM recovery and process lifecycle in Sony QEMU.

Uses synthetic VPH RAM with real guest Linux processes, signals and /dev/mem.
This is not an emulation of the complete Sony power or ISP hardware.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/build'))
from build_zv1_lut import Toolchain


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qemu', type=Path, required=True)
    parser.add_argument('--kernel', type=Path, required=True)
    parser.add_argument('--qemu-bin-dir', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build_out/lcd-process-regression')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / 'investigation.json'
    report_path.write_text('{"status":"running","camera_access":false}\n')
    tc = Toolchain()
    cal = (ROOT / 'src/enhancements/zvp_color_cal.c').read_text(encoding='utf-8')
    for header in ('errno.h', 'stdio.h', 'string.h'):
        cal = cal.replace('#include <' + header + '>', '')
    (out / 'cal_math.c').write_text(
        '#include "zvp_color_cal.h"\nvoid *memcpy(void *,const void *,size_t);\n'
        'void *memset(void *,int,size_t);\n' + cal, encoding='utf-8')
    binary = out / 'qemu-only-lcd-process.elf'
    tc.run('gcc', '-march=armv7-a', '-marm', '-mfpu=vfpv3-d16', '-mfloat-abi=softfp',
           '-Os', '-ffreestanding', '-fno-builtin', '-fno-stack-protector', '-nostdlib', '-static',
           '-Wl,--build-id=none', '-Wl,-e,_start', '-I', tc.path(ROOT / 'src/enhancements'),
           '-I', tc.path(ROOT / 'tools/build'), tc.path(ROOT / 'tools/qemu/test_lcd_process_lifecycle.c'),
           tc.path(out / 'cal_math.c'), '-lgcc', '-o', tc.path(binary))
    command = [sys.executable, str(ROOT / 'tools/qemu/test_zv1_lut_loader_qemu.py'),
               '--qemu', str(args.qemu), '--kernel', str(args.kernel),
               '--output', str(out / 'guest'), '--lcd-probe', str(binary), '--lcd-real-processes']
    if args.qemu_bin_dir:
        command += ['--qemu-bin-dir', str(args.qemu_bin_dir)]
    (out / 'command.json').write_text(json.dumps(command, indent=2) + '\n')
    run = subprocess.run(command, capture_output=True, text=True)
    (out / 'run.log').write_text(run.stdout + run.stderr, encoding='utf-8')
    serial_path = out / 'guest/serial.log'
    serial = serial_path.read_bytes() if serial_path.exists() else b''
    markers = [
        'LIFECYCLE_SOCKET_OWNERSHIP_SURVIVES_UNMOUNT',
        'LIFECYCLE_HEALTH_CONFIRMED_AFTER_LIVE_WINDOW',
        'LIFECYCLE_GRACEFUL_RESTORE_ALL_17',
        'LIFECYCLE_SIGTERM_RESTORES_ALL_17',
        'LIFECYCLE_RESTART_AFTER_SIGTERM_OK',
        'LIFECYCLE_DUPLICATE_SERVICE_NO_WRITES_OR_STATUS_TAKEOVER',
        'LIFECYCLE_SIGKILL_RETAINED_RAM_RECOVERED_NO_COMPOUNDING',
        'LIFECYCLE_RESTART_AFTER_NATIVE_BANK_CHANGE_RECOVERED',
        'LIFECYCLE_LOST_JOURNAL_CURVE_ONLY_REFUSES_RECAPTURE',
        'LIFECYCLE_SIGKILL_14_WRITE_BOUNDARIES_RECOVERED',
        'LIFECYCLE_SIGTERM_4_WRITE_BOUNDARIES_RESTORED',
        'LIFECYCLE_PAUSE_MID_PAYLOAD_RECOVERED',
        'LIFECYCLE_JOURNAL_LOST_DURING_PAUSE_USES_SAME_PROCESS_INTENT',
        'LIFECYCLE_PAUSED_IM_ZERO_RAM_WRITES',
        'LIFECYCLE_RESUMED_IM_REAPPLIES_CORRECTLY',
        'LIFECYCLE_TERMINATION_DURING_PAUSE_DEFERS_AND_RECOVERS',
        'LIFECYCLE_CORRUPT_JOURNAL_FAILS_CLOSED_NO_RAM_WRITES',
        'LIFECYCLE_FOREIGN_BOOT_JOURNAL_REJECTED_NO_RAM_WRITES',
        'LIFECYCLE_JOURNAL_SAVE_FAILURE_ZERO_RAM_WRITES',
        'LIFECYCLE_DEAD_IM_NO_RAM_WRITES',
        'LCD_QEMU_PASS',
    ]
    found = {m: m.encode() in serial for m in markers}
    reproduced = run.returncode == 0 and all(found.values())
    paths = [ROOT / 'tools/qemu/test_lcd_process_lifecycle.c',
             ROOT / 'tools/qemu/test_lcd_process_lifecycle.py',
             ROOT / 'tools/qemu/test_zv1_lut_loader_qemu.py', binary, args.kernel.resolve()]
    paths += [ROOT / 'src/enhancements' / name for name in (
        'zv1_lcd_service.c', 'zv1_lcd_lifecycle.h', 'zv1_lcd_core.h', 'zv1_lcd_protocol.h',
        'zv1_lcd_profile.h', 'zv1_lcd_templates.h', 'zvp_color_cal.c', 'zvp_color_cal.h')]
    report = {
        'status': 'lcd_process_lifecycle_passed' if reproduced else 'diagnostic_failed',
        'camera_access': False, 'device_reboot_root_cause_proven': False,
        'real_linux_processes_signals_files_and_devmem': True,
        'vph_ram_fixture_synthetic': True, 'sony_power_cycle_exercised': False,
        'production_service_source_unchanged': True,
        'boot_sha256': hashlib.sha256((ROOT / 'build_out/zv1-lut-upstream/prebuilt/zvc_boot.elf').read_bytes()).hexdigest(),
        'markers': found, 'runner_exit_code': run.returncode,
        'sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
    }
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    if not reproduced:
        print(run.stdout + run.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
