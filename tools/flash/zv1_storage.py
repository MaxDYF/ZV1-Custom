"""ZV-1 2.01 storage policy. Only read /proc and /sys via the terminal."""
from enum import Enum
import hashlib
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = '29114_04.2021031701'
PARTINF = ROOT / 'firmware/zv1-2.01/firmware.tar_unpacked/0300_partconf/partinf.conf'
PARTINF_SHA = 'ef8e3fc0a1fe2ca8d2c5cb2a167e7864066810bc6f120932ff1d60b9995b9810'
USER = '/dev/nflasha'
RAW = (USER, USER+'B0', USER+'B1', USER+'5')
SERIAL_PROPERTY = 0x00e70003  # PMCA BackupInterface.serialNumber
MIB = 1024**2


class Profile(Enum):
    ORIGINAL = (1864, 4, 4)
    ALT_1888 = (1888, 2, 2)

    @property
    def sizes(self):
        return dict(zip((*RAW, USER+'2', USER+'10'),
                        (n*MIB for n in (*self.value, 60, 20, 12)), strict=True))

    @property
    def hardware_verified(self):
        return self is Profile.ORIGINAL

    @property
    def warning(self):
        if self is Profile.ALT_1888:
            return ('1888/2/2 MiB eMMC variant has not been hardware-verified by maintainers; '
                    'ensure stable power, keep full double backups, and stop immediately on any mismatch.')
        return None

    def require_installable(self):
        if not isinstance(self, Profile):
            raise ValueError('Unsupported ZV-1 storage profile')


def partition_table():
    data = PARTINF.read_bytes()
    if hashlib.sha256(data).hexdigest() != PARTINF_SHA:
        raise ValueError('Unknown ZV-1 2.01 partinf.conf')
    rows = [line.split(b'#', 1)[0].strip() for line in data.splitlines()]
    table = {}
    for number, row in enumerate(filter(None, rows), 1):
        start, size, _, _ = (int(value, 0) for value in row.split(b','))
        if size:
            table[number] = (start, size)
    return table


def identify(partitions, table):
    observed = {}
    for line in partitions.splitlines():
        if 'nflasha' not in line:
            continue
        major, minor, kib, name = line.split()
        if name in observed or major != '252' or not minor.isdecimal() or not kib.isdecimal():
            raise ValueError('Duplicate or malformed flash device')
        observed[name] = (int(minor), int(kib)*1024)
    expected = {f'nflasha{i}': (i, size) for i, (_, size) in table.items()}
    for profile in Profile:
        for path, minor in zip(RAW[:3], (0, 126, 127), strict=True):
            expected[path[5:]] = (minor, profile.sizes[path])
        if observed == expected:
            return profile
    raise ValueError('Unknown ZV-1 user/boot combination or partition map')


# Fixed names only. Each cat must succeed, and every returned field is checked.
def geometry_command(table):
    numbers = ' '.join(map(str, table))
    return ('(for n in nflasha nflashaB0 nflashaB1; do p=/sys/class/block/$n; '
            'echo "$n"; cat "$p/dev" "$p/size" || exit 1; done; '
            f'for i in {numbers}; do p=/sys/class/block/nflasha$i; echo "nflasha$i"; '
            'cat "$p/dev" "$p/start" "$p/size" || exit 1; done)')


def check_geometry(profile, table, output):
    expected = []
    for path, minor in zip(RAW[:3], (0, 126, 127), strict=True):
        expected.extend([path[5:], f'252:{minor}', str(profile.sizes[path]//512)])
    for number, (start, size) in table.items():
        expected.extend([f'nflasha{number}', f'252:{number}', str(start//512), str(size//512)])
    if output.split() != expected:
        raise ValueError('Incomplete or mismatched sysfs device, start or sector count')


def body_digest(serial):
    if not isinstance(serial, (bytes, bytearray)) or len(serial) != 4 or serial in (bytes(4), b'\xff'*4):
        raise ValueError('Missing or invalid camera identity')
    return hashlib.sha256(b'ZV-1/2.01\0' + serial).hexdigest()


def settings_body(image):
    from fwtool.archive.fat import readFat
    from pmca.backup import BackupFile
    ids = []
    for entry in readFat(io.BytesIO(image)):
        if entry.path.lower() == '/backup.bin':
            data = entry.contents.read()
            if len(data) != entry.size:
                raise ValueError('Short settings database')
            ids.append(body_digest(BackupFile(io.BytesIO(data)).getProperty(SERIAL_PROPERTY).data))
    if len(ids) != 1:
        raise ValueError('Missing or ambiguous settings database')
    return ids[0]


def observe(camera, run):
    if run('cat /version.txt') != VERSION:
        raise ValueError('Unknown camera version')
    table = partition_table()
    partitions = run('cat /proc/partitions')
    profile = identify(partitions, table)
    geometry = run(geometry_command(table))
    check_geometry(profile, table, geometry)
    body = body_digest(camera.readBackup(SERIAL_PROPERTY))
    return profile, dict(profile=profile.name, partitions=partitions, geometry=geometry, body_sha256=body)
