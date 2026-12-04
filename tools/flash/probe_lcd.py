"""Check offline readiness, or explicitly capture fixed LCD RAM ranges in tmpfs."""
import argparse
import ctypes
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'tools/build')]
from build_lcd_probe import decode_capture
from zvcolor.acquisition import read_runtime_file
from zvcolor.devprobe import set_terminal
from zvcolor.ramhello import exchange


def prepared():
    out = ROOT/'build_out/enhancements'
    manifest_raw = (out/'lcd-probe-build.json').read_bytes()
    manifest = json.loads(manifest_raw)
    binary = (out/'lcd-probe.elf').read_bytes()
    tests = json.loads((out/'lcd-probe-tests.json').read_text())
    digest = hashlib.sha256(binary).hexdigest()
    if (manifest['artifact_sha256'] != digest or tests['artifact_sha256'] != digest or
        tests['build_sha256'] != hashlib.sha256(manifest_raw).hexdigest() or
        tests['status'] != 'read_only_lcd_probe_arm_passed' or manifest['memory_writes'] is not False or
        not 0 < len(binary) <= 8192 or not 0 < manifest['capture_bytes'] <= 30000 or
        manifest['source_sha256'] != hashlib.sha256((ROOT/'src/enhancements/zv1_lcd_probe.c').read_bytes()).hexdigest() or
        manifest['mapping_sha256'] != hashlib.sha256((out/'lcd-modes.json').read_bytes()).hexdigest()):
        raise ValueError('LCD probe build/test/source fingerprint mismatch')
    for name, expected in tests['sources_sha256'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
            raise ValueError('LCD probe source changed since tests: '+name)
    return manifest, binary


def readiness():
    result = dict(platform=sys.platform, windows_driver_tool=None, administrator=None, powershell7=None)
    if os.name == 'nt':
        result.update(windows_driver_tool=(ROOT/'tools/wdi/x64/wdi-simple.exe').is_file(),
                      administrator=bool(ctypes.windll.shell32.IsUserAnAdmin()), powershell7=bool(shutil.which('pwsh')))
    result['host_ready'] = os.name != 'nt' or all(result[k] for k in ('windows_driver_tool','administrator','powershell7'))
    return result


def capture(camera, output, manifest, binary):
    """One bounded capture. On failure preserve tmpfs files and stop transfers."""
    result = dict(status='starting', camera_memory_writes=False, persistent_writes=False,
                  terminal_disabled=False, capture_sha256=None)
    transcript = bytearray()
    sequence = 0
    def run(command, **kwargs):
        nonlocal sequence
        sequence += 1
        return exchange(camera, command, 'lcd'+str(sequence), transcript, **kwargs)
    try:
        camera.readHasp()
        set_terminal(camera, False)
        set_terminal(camera, True)
        for _ in range(20):
            if not camera.dev.readTerminal():
                break
        if run('cat /version.txt') != '29114_04.2021031701':
            raise ValueError('Unsupported firmware')
        if run('cat /sys/module/liro/parameters/adr /sys/module/liro/parameters/load').splitlines() != ['1666998272','0']:
            raise ValueError('Unexpected LIRO mapping')
        rows = [line.split() for line in run('cat /proc/mounts').splitlines()]
        ram = [r for r in rows if len(r) == 6 and r[1] == '/tmp_network']
        if len(ram) != 1 or ram[0][2] != 'tmpfs' or 'rw' not in ram[0][3].split(',') or 'noexec' in ram[0][3].split(','):
            raise ValueError('Executable tmpfs not verified')
        directory = '/tmp_network/zvcolor_'+secrets.token_hex(8)
        executable = directory+'/hello.elf'
        snapshot = directory+'/capture.bin'
        result['ram_directory'] = directory
        run('umask 077; /bin/busybox mkdir -m 700 '+directory)
        for index, offset in enumerate(range(0, len(binary), 64)):
            escaped = ''.join('\\%03o' % b for b in binary[offset:offset+64])
            run("printf '%s' %s %s" % (escaped, '>' if index == 0 else '>>', executable))
        back = BytesIO()
        read_runtime_file(camera.dev, executable, back, expected_bytes=len(binary))
        if back.getvalue() != binary:
            raise ValueError('Diagnostic upload readback mismatch')
        run('/bin/busybox chmod 700 '+executable)
        run(executable+' > '+snapshot)
        hexdata = run('/bin/busybox xxd -p '+snapshot, limit=65536)
        data = bytes.fromhex(hexdata)
        (output/'capture.bin').write_bytes(data)
        decoded = decode_capture(data, manifest)
        (output/'capture.json').write_text(json.dumps(decoded, indent=2)+'\n')
        result.update(status='captured_read_only', capture_sha256=hashlib.sha256(data).hexdigest(),
                      region_count=len(decoded), artifact_sha256=manifest['artifact_sha256'])
        run('/bin/busybox rm -f '+executable+' '+snapshot+' && /bin/busybox rmdir '+directory)
        result['ram_files_removed'] = True
    except Exception as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
    finally:
        try:
            set_terminal(camera, False)
            result['terminal_disabled'] = True
        except Exception as error:
            result.update(status='cleanup_failed', cleanup_error=str(error))
        (output/'terminal.bin').write_bytes(transcript)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', action='store_true', help='Explicit RAM-helper execution; default only checks local readiness')
    parser.add_argument('--owner-statement', help='Owner authorization for this read-only RAM probe, recorded verbatim')
    parser.add_argument('--output', type=Path, help='Fresh directory below private/')
    args = parser.parse_args()
    manifest, binary = prepared()
    host = readiness()
    if not args.capture:
        print(json.dumps(dict(status='offline_check', **host, camera_access=False,
                              artifact_sha256=manifest['artifact_sha256']), indent=2))
        return 0
    if not args.owner_statement or not args.owner_statement.strip() or args.output is None:
        parser.error('--capture requires --owner-statement and --output')
    if not host['host_ready']:
        raise RuntimeError('Windows requires wdi-simple.exe and administrator PowerShell 7 before USB access')
    output = args.output.resolve()
    if not output.is_relative_to(ROOT/'private') or output == ROOT/'private':
        raise ValueError('Capture output must be a fresh directory below private/')
    output.mkdir(parents=True, exist_ok=False)
    result = dict(status='not_connected', owner_statement=args.owner_statement, host=host)
    sys.path.insert(0, str(ROOT/'tools/Sony-PMCA-RE'))
    # Serialize this diagnostic; no background USB session is started.
    lock = ROOT/'private/lcd-probe-session.lock'
    lock_fd = os.open(lock, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
    attempted = False
    try:
        from pmca.commands.usb import senserShellCommand
        def connected(camera):
            result.update(capture(camera, output, manifest, binary))
        attempted = True
        senserShellCommand(driverName='libusb', complete=connected)
    except Exception as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
    finally:
        if attempted and os.name == 'nt':
            try:
                restore = subprocess.run(['pwsh','-NoProfile','-File',str(ROOT/'scripts/restore_camera_drivers.ps1')],
                                         capture_output=True, text=True, timeout=120)
                (output/'driver-restore.txt').write_text(restore.stdout+restore.stderr)
                result['driver_restore_exit_code'] = restore.returncode
                # A successful restore script is not independent proof of MSC/USBSTOR.
                result['usbstor_verified'] = False
                if restore.returncode:
                    result['status'] = 'cleanup_failed'
            except Exception as error:
                result.update(status='cleanup_failed', driver_error=str(error))
        os.close(lock_fd)
        lock.unlink()
        (output/'probe.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'captured_read_only' else 1


if __name__ == '__main__':
    raise SystemExit(main())
