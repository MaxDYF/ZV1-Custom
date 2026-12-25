#!/usr/bin/env python3
"""Bounded ZV-1 terminal metadata probe; no module upload or memory writes."""
import argparse
import json
from pathlib import Path
import sys
import time
import hashlib
import secrets
from io import BytesIO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pmca-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--gate-module', type=Path, help='Explicitly load the read-only diagnostic in RAM, then unload')
    parser.add_argument('--research-root', type=Path, help='Repository root providing bounded terminal transport')
    args = parser.parse_args()
    if args.gate_module and not args.research_root: parser.error('--gate-module requires --research-root')
    module = None
    if args.gate_module:
        module = args.gate_module.read_bytes()
        build = json.loads((args.gate_module.parent / 'probe-build.json').read_text())
        if len(module) > 8192 or build['sha256'] != hashlib.sha256(module).hexdigest() or build['hooks_installed'] is not False:
            raise ValueError('Diagnostic build fingerprint mismatch')
        sys.path.insert(0, str(args.research_root.resolve()))
        from zvcolor.ramhello import exchange
        from zvcolor.acquisition import read_runtime_file
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(args.pmca_root.resolve()))
    from pmca.commands.usb import senserShellCommand
    sections = {
        'VERSION': 'cat /version.txt', 'UNAME': 'uname -a',
        'MOUNTS': 'cat /proc/mounts', 'MODULES': 'cat /proc/modules',
        'LIRO': 'for n in adr fn load; do echo "$n"; cat /sys/module/liro/parameters/$n; done',
        'PROCESSES': 'ps',
        'PRELOAD': 'ls -l /etc/ld.so.preload; cat /etc/ld.so.preload',
    }
    command = "printf '\\nZVLUT_BEGIN\\n'; " + '; '.join(
        f"printf '\\nZVLUT_{name}\\n'; {shell}" for name, shell in sections.items()) + "; printf '\\nZVLUT_DONE\\n'\n"
    if len(command) > 1000: raise ValueError('Terminal line limit exceeded')
    result = {'status': 'not_connected', 'module_uploaded': False, 'memory_write_requested': False}
    raw = bytearray()

    def terminal(camera, enable):
        failures = []
        for method, ids, payload in (
            (camera._sendProductInfoPacket, camera.SONY_PRODUCT_INFO_TERM_CHANGE, bytes([int(enable)])),
            (camera._sendAdjustControlPacket, camera.SONY_ADJUST_SENSER_TERM_MODE, bytes([2 if enable else 0]))):
            try: method(*ids, payload)
            except Exception as error:
                failures.append(str(error))
                if enable: break
        if failures: raise RuntimeError('; '.join(failures))

    def connected(camera):
        result['status'] = 'reading'
        try:
            camera.readHasp()
            terminal(camera, False)
            terminal(camera, True)
            for _ in range(20):
                if not camera.dev.readTerminal(): break
            camera.dev.writeTerminal(command.encode('ascii'))
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                raw.extend(camera.dev.readTerminal())
                if len(raw) > 262144: raise ValueError('Output limit exceeded')
                if b'\nZVLUT_DONE\n' in raw.replace(b'\r', b''): break
            else: raise TimeoutError('Terminal probe timed out')
            lines = raw.decode('utf-8', 'replace').replace('\r', '').splitlines()
            markers = ['ZVLUT_BEGIN', *('ZVLUT_' + n for n in sections), 'ZVLUT_DONE']
            if any(lines.count(m) != 1 for m in markers): raise ValueError('Ambiguous response')
            positions = [lines.index(m) for m in markers]
            if positions != sorted(positions): raise ValueError('Out-of-order response')
            observed = {name: '\n'.join(lines[positions[i+1]+1:positions[i+2]]).strip()
                        for i, name in enumerate(sections)}
            if observed['VERSION'] != '29114_04.2021031701': raise ValueError('Wrong camera version')
            result.update(status='success', sections=observed)
            if module is not None:
                if observed['LIRO'].splitlines() != ['adr', '1666998272', 'fn', 'load', '0']:
                    raise ValueError('Unexpected runtime LIRO metadata')
                mounts = [line.split() for line in observed['MOUNTS'].splitlines()]
                ram = [m for m in mounts if len(m) == 6 and m[1] == '/tmp_network']
                if len(ram) != 1 or ram[0][2] != 'tmpfs' or 'rw' not in ram[0][3].split(','):
                    raise ValueError('RAM filesystem not verified')
                # Use the bounded transport's established diagnostic pathname
                # convention. The .elf suffix is valid for a kernel ET_REL too.
                directory = '/tmp_network/zvcolor_' + secrets.token_hex(8)
                remote = directory + '/hello.elf'
                transcript = bytearray()
                created = False
                attempted = False
                def step(command, tag): return exchange(camera, command, tag, transcript)
                try:
                    from zv1_storage import observe
                    import itertools
                    tags = itertools.count()
                    profile, storage = observe(camera, lambda cmd: step(cmd, f'storage{next(tags)}'))
                    result['storage_profile'] = profile.name
                    result['storage'] = storage
                    if profile.warning:
                        result['storage_warning'] = profile.warning
                        print('WARNING:', profile.warning, file=sys.stderr)
                    step(f'umask 077; /bin/busybox mkdir -m 700 {directory}', 'mkdir')
                    created = True
                    for index, offset in enumerate(range(0, len(module), 64)):
                        escaped = ''.join('\\%03o' % byte for byte in module[offset:offset+64])
                        step(f"printf '{escaped}' {'>' if offset == 0 else '>>'} {remote}", f'upload_{index}')
                    result['module_uploaded'] = True
                    readback = BytesIO()
                    read_runtime_file(camera.dev, remote, readback, expected_bytes=len(module))
                    if readback.getvalue() != module: raise ValueError('Diagnostic readback mismatch')
                    result['module_readback_verified'] = True
                    attempted = True
                    step(f'/bin/busybox insmod {remote}', 'insmod')
                    messages = step('/bin/busybox dmesg | /bin/busybox grep ZV1LUT_PROBE', 'messages')
                    result['gate_messages'] = messages
                    if 'ZV1LUT_PROBE success gates=4 no_hooks=1' not in messages:
                        raise ValueError('Missing successful gate diagnostic')
                    result['runtime_gate_bytes_verified'] = True
                finally:
                    try:
                        if attempted:
                            step("if /bin/busybox grep -q '^zv1_lut_probe ' /proc/modules; then /bin/busybox rmmod zv1_lut_probe; fi", 'unload')
                            step("if /bin/busybox grep -q '^zv1_lut_probe ' /proc/modules; then false; fi", 'absent')
                            result['diagnostic_unloaded'] = True
                        if created:
                            step(f'/bin/busybox rm -f {remote} && /bin/busybox rmdir {directory}', 'remove')
                            result['ram_files_removed'] = True
                    finally:
                        (args.output / 'diagnostic-terminal.bin').write_bytes(transcript)
        except Exception as error:
            result.update(status='failed', error=f'{type(error).__name__}: {error}')
        finally:
            try:
                terminal(camera, False)
                result['terminal_disable_acknowledged'] = True
            except Exception as error:
                result.update(status='cleanup_failed', cleanup_error=str(error))

    try: senserShellCommand(driverName='libusb', complete=connected)
    except Exception as error: result.update(status='failed', error=f'{type(error).__name__}: {error}')
    (args.output / 'terminal.bin').write_bytes(raw)
    (args.output / 'probe.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'success' else 2 if result['status'] == 'not_connected' else 1


if __name__ == '__main__': raise SystemExit(main())
