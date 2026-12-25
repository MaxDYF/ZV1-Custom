"""Recompute backup evidence from the actual files, including on installation."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO/'tools'/name) for name in ('flash', 'fwtool', 'Sony-PMCA-RE')]
from fwtool.archive.fat import readFat
from backup_integrity import verify_copies
from read_only_state import verify_state
from zv1_storage import (MIB, RAW, USER, VERSION, check_geometry, identify,
                         partition_table, settings_body)

DEFAULT = REPO/'build_out/wifi/preflight-second'
REPORT = 'backup-differences-reviewed.json'


def check_etools(images):
    """Allow only the observed single-cluster .etools and its FAT12 metadata."""
    normalized = []
    clusters = []
    for data in images:
        if (data[54:62] != b'FAT12   ' or struct.unpack_from('<HBHBH', data, 11) != (512,32,1,1,512)
                or struct.unpack_from('<H', data, 22)[0] != 4):
            raise ValueError('Unknown live settings FAT geometry')
        root = 5*512
        offsets = [i for i in range(root, root+512*32, 32) if data[i:i+11] == b'ETOOLS~1   ']
        if len(offsets) != 1:
            raise ValueError('Ambiguous .etools location')
        offset = offsets[0]
        cluster, size = struct.unpack_from('<HI', data, offset+26)
        start = root + 512*32 + (cluster-2)*16384
        if size != 4096 or cluster < 2 or start+size > len(data):
            raise ValueError('Invalid .etools extent')
        files = [e.contents.read() for e in readFat(io.BytesIO(data)) if e.path == '/.etools']
        if files != [data[start:start+size]]:
            raise ValueError('Cannot map .etools to its cluster')
        image = bytearray(data)
        image[offset+22:offset+28] = bytes(6)  # modification time, date, first cluster
        clusters.append((cluster, start))
        normalized.append(image)
    for cluster, start in set(clusters):
        pos = 512 + cluster*3//2
        shift = 4*(cluster % 2)
        for i, image in enumerate(normalized):
            word = struct.unpack_from('<H', image, pos)[0]
            if (word >> shift) & 0xfff != (0xfff if cluster == clusters[i][0] else 0):
                raise ValueError('Unexpected .etools FAT allocation')
            struct.pack_into('<H', image, pos, word & ~(0xfff << shift))
            image[start:start+4096] = bytes(4096)
    if normalized[0] != normalized[1]:
        raise ValueError('Unexplained raw changes in settings')


def compare_users(paths, size, body, wbi_hash):
    table = partition_table()
    settings, length = table[2]
    wbi, wbi_length = table[5]
    changes = []
    with paths[0].open('rb') as a, paths[1].open('rb') as b:
        for start in range(0, size, MIB):
            x, y = a.read(MIB), b.read(MIB)
            if len(x) != MIB or len(y) != MIB:
                raise ValueError('Short user backup')
            if x == y:
                continue
            if not settings <= start < settings+length:
                raise ValueError('Unexplained differences outside settings partition')
            diff = [i for i, (c,d) in enumerate(zip(x,y)) if c != d]
            changes.append(dict(block_start=start, first_difference=start+diff[0],
                                last_difference=start+diff[-1], changed_bytes=len(diff)))
        a.seek(wbi)
        if hashlib.sha256(a.read(wbi_length)).hexdigest() != wbi_hash:
            raise ValueError('WBI does not match user image')
        images = []
        for stream in (a, b):
            stream.seek(settings)
            data = stream.read(length)
            if len(data) != length or settings_body(data) != body:
                raise ValueError('Settings backup belongs to another camera')
            images.append(data)

    snapshots = []
    for data in images:
        values = {}
        for entry in readFat(io.BytesIO(data)):
            if entry.contents is None:
                continue
            blob = entry.contents.read()
            if len(blob) != entry.size or entry.path in values:
                raise ValueError('Short or duplicate FAT entry')
            values[entry.path] = dict(bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest())
        snapshots.append(values)
    first, second = snapshots
    changed = [k for k in first.keys() | second.keys() if first.get(k) != second.get(k)]
    if changed != (['/.etools'] if changes else []):
        raise ValueError('Unexpected settings file differences')
    if changed:
        check_etools(images)
    return dict(only_changed_file='/setting/.etools' if changed else None,
                changed_bytes=sum(c['changed_bytes'] for c in changes), changed_blocks=changes,
                changed_files=[dict(path=k, copy1=first[k], copy2=second[k]) for k in changed])


def review(directory, *, live=None, require_installable=True):
    state = json.loads((directory/'state.json').read_bytes())
    if (state.get('state') != 'closed' or state.get('terminal_disabled') is not True
            or state.get('service_returned') is not True or state.get('write_mode') is not False
            or state.get('versions') != [VERSION]*2):
        raise ValueError('Closed ZV-1 2.01 read-only session required')
    storage = state.get('storage')
    if not storage:
        raise ValueError('Missing geometry and identity evidence. Preserve old backups and use a fresh session.')
    table = partition_table()
    profile = identify(storage['partitions'], table)
    check_geometry(profile, table, storage['geometry'])
    inspection = state['inspection']
    if (storage['profile'] != profile.name or inspection['storage_profile'] != profile.name
            or inspection['partitions'] != storage['partitions'] or inspection['geometry'] != storage['geometry']):
        raise ValueError('Inconsistent storage observations')
    if state['wifi_backup_profile'] not in ('factory', 'known_installed'):
        raise ValueError('Unknown Wi-Fi backup profile')
    verify_state(inspection['properties'], inspection['hashes'].split()[0],
                 state['wifi_backup_profile'] == 'known_installed')
    if live is not None:
        if require_installable:
            profile.require_installable()
        if storage != live:
            raise ValueError('Different camera or storage layout')
    if set(state['backups']) != set(RAW):
        raise ValueError('Incomplete backup set')
    hashes = {}
    seen = set()
    for path in RAW:
        record = state['backups'][path]
        names = [Path(path).name + f'-{n}.bin' for n in (1,2)]
        if [c['file'] for c in record['copies']] != names:
            raise ValueError('Unexpected backup filename')
        for name in names:
            file = directory/name
            info = file.stat()
            key = info.st_dev, info.st_ino
            if file.is_symlink() or key in seen:
                raise ValueError('Aliased raw backup')
            seen.add(key)
        hashes[path] = verify_copies(directory, record, profile.sizes[path], identical=path != USER)
    with (directory/'nflasha5-1.bin').open('rb') as stream:
        header = stream.read(512)
    if (header != bytes(512) and not header.startswith(b'WBI1')) or header.hex() != inspection['wbi_header_hex']:
        raise ValueError('Unknown or changed WBI header')
    paths = [directory/c['file'] for c in state['backups'][USER]['copies']]
    result = compare_users(paths, profile.sizes[USER], storage['body_sha256'], hashes[USER+'5'][0])
    result.update(storage_profile=profile.name, hardware_verified_layout=profile.hardware_verified,
                  body_sha256=storage['body_sha256'], device_hashes=hashes, sha256_copies=hashes[USER],
                  all_other_partitions_byte_identical=True, live_snapshots_not_atomic=True,
                  no_unexplained_differences=True)
    if profile.warning:
        result['storage_warning'] = profile.warning
    if live is not None and result != json.loads((directory/REPORT).read_bytes()):
        raise ValueError('Saved review differs from current backup evidence')
    return result


if __name__ == '__main__':
    result = review(DEFAULT)
    temporary = DEFAULT/(REPORT+'.tmp')
    temporary.write_text(json.dumps(result, indent=2))
    temporary.replace(DEFAULT/REPORT)
    print(json.dumps(result, indent=2))
