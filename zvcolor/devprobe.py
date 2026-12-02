"""Fixed, bounded terminal observations; no file transfer or memory write API."""
import json
from pathlib import Path
import time

EXPECTED_VERSION = '29114_04.2021031701'
SECTIONS = {
    'VERSION': 'cat /version.txt',
    'UNAME': 'uname -a',
    'MOUNTS': 'cat /proc/mounts',
    'CPU': 'cat /proc/cpuinfo',
    'PROCESSES': 'ps',
    'MODULES': 'cat /proc/modules',
    'IOMEM': 'cat /proc/iomem',
    'RAM_PATHS': 'ls -ld /dev/shm /run /var/run /tmp /mnt /dev',
    'TOOLS': 'ls -l /bin/busybox /bin/chmod /usr/bin/cksum /usr/bin/sha256sum /usr/bin/base64',
}
MAX_OUTPUT = 262144


def set_terminal(camera, enable):
    """Require both existing PMCA control replies, without swallowed failures.

    Reply success acknowledges the commands, not a proof of all camera state.
    Disable attempts both controls even when one fails.
    """
    errors = []
    commands = ((camera._sendProductInfoPacket, camera.SONY_PRODUCT_INFO_TERM_CHANGE, bytes([1 if enable else 0])),
                (camera._sendAdjustControlPacket, camera.SONY_ADJUST_SENSER_TERM_MODE, bytes([2 if enable else 0])))
    for method, identifiers, payload in commands:
        try:
            method(*identifiers, payload)
        except Exception as error:
            errors.append(str(error))
            if enable:
                break
    if errors:
        raise RuntimeError('Terminal control not acknowledged: ' + '; '.join(errors))


def command():
    parts = ["printf '\\nZVDEV_BEGIN\\n'"]
    for name, shell in SECTIONS.items():
        parts.extend([f"printf '\\nZVDEV_{name}\\n'", shell])
    parts.append("printf '\\nZVDEV_DONE\\n'")
    return ('; '.join(parts) + '\n').encode('ascii')


def parse(raw):
    if len(raw) > MAX_OUTPUT:
        raise ValueError('Output exceeds bound')
    lines = raw.decode('utf-8', 'replace').replace('\r', '').splitlines()
    markers = ['ZVDEV_BEGIN', *('ZVDEV_' + name for name in SECTIONS), 'ZVDEV_DONE']
    positions = []
    for marker in markers:
        matches = [i for i, line in enumerate(lines) if line == marker]
        if len(matches) != 1:
            raise ValueError('Missing or ambiguous marker ' + marker)
        positions.append(matches[0])
    if positions != sorted(positions):
        raise ValueError('Out-of-order terminal response')
    sections = {name: '\n'.join(lines[positions[i+1]+1:positions[i+2]]).strip()
                for i, name in enumerate(SECTIONS)}
    if sections['VERSION'] != EXPECTED_VERSION:
        raise ValueError('Target rootfs version differs from audited image')
    mounts = []
    for line in sections['MOUNTS'].splitlines():
        fields = line.split()
        if len(fields) != 6:
            raise ValueError('Malformed mount record')
        mounts.append(dict(source=fields[0], path=fields[1], filesystem=fields[2], options=fields[3].split(',')))
    candidates = [m for m in mounts if m['filesystem'] in ('tmpfs', 'ramfs')
                  and 'rw' in m['options'] and 'noexec' not in m['options']]
    return {'sections': sections, 'mounts': mounts, 'ram_mount_candidates': candidates,
            'ram_execution_verified': False, 'camera_color_verified': False}


def run_session(camera, output, clock=time.monotonic):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    result = {'schema': 'zvcolor.dev-probe.v1', 'status': 'starting',
              'terminal_disabled': False, 'commands': command().decode('ascii')}
    raw = bytearray()
    try:
        camera.readHasp()
        set_terminal(camera, False)
        set_terminal(camera, True)
        for _ in range(20):
            if not camera.dev.readTerminal():
                break
        camera.dev.writeTerminal(command())
        deadline = clock() + 45
        while clock() < deadline:
            block = camera.dev.readTerminal()
            if len(raw) + len(block) > MAX_OUTPUT:
                raise ValueError('Terminal output exceeds bound')
            raw.extend(block)
            if b'\nZVDEV_DONE\n' in bytes(raw).replace(b'\r', b''):
                result.update(parse(raw))
                result['status'] = 'success'
                break
        else:
            raise TimeoutError('Environment probe deadline exceeded')
    except Exception as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
    finally:
        try:
            set_terminal(camera, False)
            result['terminal_disabled'] = True
            result['terminal_disable_evidence'] = 'Both control requests acknowledged; no independent process-state proof'
        except Exception as error:
            result.update(status='cleanup_failed', cleanup_error=str(error))
        (output / 'terminal.bin').write_bytes(raw)
        (output / 'probe.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result
