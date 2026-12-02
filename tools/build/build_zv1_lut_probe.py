#!/usr/bin/env python3
"""Build a read-only, unloadable diagnostic; does not build/install LUT hooks."""
import argparse
import hashlib
import json
from pathlib import Path

from build_zv1_lut import ROOT, Toolchain, CFLAGS
from prepare_zv1_lut import SITES, BASE


def build(directory):
    profile = json.loads((directory / 'profile.json').read_text())
    if profile['version'] != '29114_04.2021031701': raise ValueError('Wrong prepared profile')
    header = 'struct Zv1Gate { unsigned long address; unsigned size; unsigned char original[20]; };\n'
    header += 'static const struct Zv1Gate zv1_gates[] = {\n'
    for offset, original in SITES.values():
        data = bytes.fromhex(original)
        header += f'{{{BASE + offset:#x}ul, {len(data)}, {{' + ','.join(f'0x{b:02x}' for b in data) + '}},\n'
    header += '};\n'
    (directory / 'zv1_lut_gates.h').write_text(header, encoding='ascii')
    metadata = (directory / 'meta_fl4.S').read_text().replace('zvc_fl4', 'zv1_lut_probe')
    metadata = metadata.replace('.word 0 /* Firmware descriptors may retain pointers until cold boot. */', '.word cleanup_module')
    (directory / 'meta_probe.S').write_text(metadata, encoding='ascii')
    tc = Toolchain()
    tc.run('gcc', *CFLAGS, '-I', tc.path(directory), '-c', tc.path(ROOT / 'src/zv1_lut_probe.c'),
           '-o', tc.path(directory / 'probe.o'))
    tc.run('as', '-march=armv5te', '-o', tc.path(directory / 'meta_probe.o'), tc.path(directory / 'meta_probe.S'))
    target = directory / 'zv1_lut_probe.ko'
    tc.run('ld', '-r', '-o', tc.path(target), tc.path(directory / 'probe.o'), tc.path(directory / 'meta_probe.o'))
    result = {'artifact': target.name, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
              'bytes': target.stat().st_size, 'hooks_installed': False,
              'source_sha256': hashlib.sha256((ROOT / 'src/zv1_lut_probe.c').read_bytes()).hexdigest()}
    (directory / 'probe-build.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT / 'build_out/zv1-lut')
    print(json.dumps(build(parser.parse_args().directory.resolve()), indent=2))
