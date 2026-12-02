#!/usr/bin/env python3
"""Explicit temporary imaging experiment on ZV-1 2.01; no autostart or flash writes.

The module remains resident until a cold boot. The default install keeps LUT off.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import struct
import zlib

REMOTE = '/tmp_network/zv1lut'


def validate_bundle(data):
    if len(data) < 24: raise ValueError('Truncated bundle')
    magic, version, count, size = struct.unpack_from('<8sIII', data)
    if magic != b'ZVLOOK01' or version != 1 or not 1 <= count <= 18 or size != 2156:
        raise ValueError('Unsupported bundle header')
    if len(data) != 24 + count * size: raise ValueError('Bundle length mismatch')
    if zlib.crc32(data[:-4]) != struct.unpack_from('<I', data, len(data)-4)[0]:
        raise ValueError('Bundle CRC mismatch')
    for index in range(count):
        entry = data[20 + index * size:20 + (index + 1) * size]
        if zlib.crc32(entry[:-4]) != struct.unpack_from('<I', entry, size-4)[0]:
            raise ValueError('Entry CRC mismatch')
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pmca-root', type=Path, required=True)
    parser.add_argument('--research-root', type=Path, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--looks', type=Path, required=True)
    parser.add_argument('--gate-evidence', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--action', choices=['install-off', 'status', 'apply', 'off'], required=True)
    parser.add_argument('--index', type=int)
    args = parser.parse_args()
    if args.action == 'apply' and (args.index is None or not 1 <= args.index <= 18):
        parser.error('apply requires --index 1..18')
    gate = json.loads(args.gate_evidence.read_text())
    if gate.get('status') != 'success' or gate.get('runtime_gate_bytes_verified') is not True or gate.get('diagnostic_unloaded') is not True:
        raise ValueError('Successful read-only gate evidence required')
    build = json.loads((args.directory / 'build.json').read_text())
    tests = json.loads((args.directory / 'tests.json').read_text())
    if tests['status'] != 'arm_emulation_passed' or 'control_real_arm_bundle_crc_index_apply_and_off' not in tests['checks']:
        raise ValueError('Matching ARM control tests required')
    for name, expected in tests.get('input_sha256', {}).items():
        if hashlib.sha256((args.directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Tested input changed: ' + name)
    blobs = {'fl4.ko': (args.directory / 'zv1_fl4_experimental.ko').read_bytes(),
             'control.elf': (args.directory / 'control.elf').read_bytes(),
             'looks.bin': args.looks.read_bytes()}
    for remote, name in [('fl4.ko', 'zv1_fl4_experimental.ko'), ('control.elf', 'control.elf')]:
        if hashlib.sha256(blobs[remote]).hexdigest() != build['artifacts'][name]['sha256']:
            raise ValueError('Build artifact changed: ' + name)
    if any(not 0 < len(b) <= 65536 for b in blobs.values()): raise ValueError('RAM payload size bound exceeded')
    # Validate complete bundle, including entry CRCs, before sending it.
    count = validate_bundle(blobs['looks.bin'])
    if args.action == 'apply' and args.index > count: raise ValueError('Look index outside the bundle')
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(args.pmca_root.resolve()), str(args.research_root.resolve())]
    from pmca.commands.usb import senserShellCommand
    from zvcolor import devprobe
    from zvcolor.ramhello import exchange
    from zvcolor.acquisition import _read_file
    result = {'status': 'not_connected', 'action': args.action, 'index': args.index,
              'persistent_install': False, 'remote_directory': REMOTE,
              'module_inserted': False, 'readback_verified': False,
              'artifacts': {n: hashlib.sha256(b).hexdigest() for n, b in blobs.items()}}
    transcript = bytearray()

    def connected(camera):
        transport_failed = False
        try:
            # Fixed, bounded metadata commands; never use FileControl on proc/sys.
            old_sections = dict(devprobe.SECTIONS)
            try:
                devprobe.SECTIONS.clear()
                devprobe.SECTIONS.update({'VERSION': 'cat /version.txt', 'UNAME': 'uname -a',
                    'MOUNTS': 'cat /proc/mounts', 'MODULES': 'cat /proc/modules',
                    'LIRO': 'cat /sys/module/liro/parameters/adr'})
                observation = devprobe.run_session(camera, args.output / 'environment')
            finally:
                devprobe.SECTIONS.clear()
                devprobe.SECTIONS.update(old_sections)
            if observation['status'] != 'success' or not observation['terminal_disabled']:
                raise ValueError('Fresh metadata probe did not complete')
            sections = observation['sections']
            if sections['LIRO'] != '1666998272' or '3.0.27_nl-rt106+' not in sections['UNAME']:
                raise ValueError('Runtime mapping/kernel mismatch')
            mounts = [m for m in observation['ram_mount_candidates'] if m['path'] == '/tmp_network' and m['filesystem'] == 'tmpfs']
            if len(mounts) != 1: raise ValueError('Executable RAM filesystem not verified')
            resident = bool(re.search(r'^zvc_fl4 ', sections['MODULES'], re.M))
            if args.action == 'install-off' and resident: raise ValueError('Imaging module already resident')
            if args.action != 'install-off' and not resident: raise ValueError('Imaging module not resident; cold boot may have cleared it')
            devprobe.set_terminal(camera, True)
            for _ in range(20):
                if not camera.dev.readTerminal(): break
            def step(command, tag): return exchange(camera, command, tag, transcript)
            if args.action == 'install-off':
                step(f'test ! -e {REMOTE} && /bin/busybox mkdir -m 700 {REMOTE}', 'mkdir')
                for name, blob in blobs.items():
                    remote = REMOTE + '/' + name
                    camera.writeFile(remote, blob)
                    back = BytesIO()
                    def size_check(n):
                        if n != len(blob): raise ValueError('RAM file size mismatch')
                    try:
                        # The fixed path list above and freshly observed tmpfs
                        # are the caller's scope; the shared low-level reader
                        # enforces exact byte counts, sequence and deadlines.
                        _read_file(camera.dev, remote, back, max_bytes=len(blob), seconds=20, size_check=size_check)
                    except Exception:
                        transport_failed = True
                        raise
                    if back.getvalue() != blob: raise ValueError('RAM file readback differs: ' + name)
                result['readback_verified'] = True
                step(f'/bin/busybox chmod 700 {REMOTE}/control.elf', 'chmod')
                try:
                    step(f'/bin/busybox insmod {REMOTE}/fl4.ko', 'insmod')
                except Exception:
                    result['kernel_diagnostics'] = step('/bin/busybox dmesg | /bin/busybox tail -n 30', 'load_failure')
                    raise
                result['module_inserted'] = True
                step(f'{REMOTE}/control.elf load', 'catalog')
                step(f'{REMOTE}/control.elf off', 'off')
            elif args.action in ('apply', 'off'):
                if args.action == 'apply':
                    step(f'{REMOTE}/control.elf status', 'pre_apply_status')
                    sampled = step("/bin/busybox dmesg | /bin/busybox grep 'zvc_fl4:'", 'pre_apply_samples')
                    result['pre_apply_status'] = sampled
                    hits = re.findall(r'sampled coord=(\d+) photo=(\d+) preview=(\d+) grid=(\d+)', sampled)
                    if not hits or any(int(value) == 0 for value in hits[-1]):
                        raise ValueError('All four bypass hooks must have executed before enabling color')
                command = f'apply {args.index}' if args.action == 'apply' else 'off'
                step(f'{REMOTE}/control.elf {command}', 'select')
            step(f'{REMOTE}/control.elf status', 'status')
            messages = step("/bin/busybox dmesg | /bin/busybox grep 'zvc_fl4:'", 'kernel_status')
            result['kernel_status'] = messages
            result['status'] = 'success'
            result['needs_cold_boot_for_module_removal'] = True
        except Exception as error:
            result.update(status='failed', error=f'{type(error).__name__}: {error}')
            if result['module_inserted'] and not transport_failed:
                try:
                    exchange(camera, f'{REMOTE}/control.elf off', 'failure_off', transcript)
                    result['failure_lut_off_acknowledged'] = True
                except Exception as cleanup:
                    result['cleanup_error'] = str(cleanup)
        finally:
            try:
                devprobe.set_terminal(camera, False)
                result['terminal_disable_acknowledged'] = True
            except Exception as error:
                result.update(status='cleanup_failed', terminal_error=str(error))

    try: senserShellCommand(driverName='libusb', complete=connected)
    except Exception as error: result.update(status='failed', error=f'{type(error).__name__}: {error}')
    (args.output / 'terminal.bin').write_bytes(transcript)
    (args.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'success' else 2 if result['status'] == 'not_connected' else 1


if __name__ == '__main__': raise SystemExit(main())
