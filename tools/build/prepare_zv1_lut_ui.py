#!/usr/bin/env python3
"""Prepare/build experimental ZV-1 UI blobs. Does not install them on a camera."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from build_zv1_lut import ROOT, Toolchain
from map_zv1_lut_ui import Library, map_function
from prepare_zv1_lut import UPSTREAM

ZV1_VIEW_SHA = '6df626f5ea17970ddd48aeca52eeb924d119b22b8ed491ee643c907b033a840e'
GATES = {'root': (0x7F4D30, '044600af51b100f5c23303f52b731960'),
         'enter': (0x7F572C, '00f5c23303f52c73'),
         'action': (0x867140, 'b0b5044600af1629'),
         'exit': (0x865B88, 'b0b5044600afd0f85401'),
         'cursor': (0x864844, '98b50c4600af062a'),
         'value': (0x7F50CC, 'daf80030'),
         'hide': (0x7F40B2, '0123'),
         'rect1': (0x9F0CF0, '0000000000000000'),
         'rect2': (0x9F0D70, '0000000000000000'),
         'title': (0x8636B0, 'e7e00402')}


def prepare(upstream, old_dir, new_dir, out, qemu):
    new = Library(new_dir / 'viewUnified2.so')
    if hashlib.sha256(new.raw).hexdigest() != ZV1_VIEW_SHA: raise ValueError('Unexpected ZV-1 UI firmware')
    for name, (address, original) in GATES.items():
        if new.at(address, len(bytes.fromhex(original))) != bytes.fromhex(original):
            raise ValueError('UI gate mismatch: ' + name)
    source = (upstream / 'src/lut_view/lut_view.c').read_text()
    metadata=json.loads((ROOT/'manifests/zv1-ui-map.json').read_text())
    mapping={int(k,16):int(v,16) for k,v in metadata['mapping'].items()}
    evidence={'mapping':'fixed, verified ZV-1 2.01 profile'}
    # Unlike .text RVAs, these RW data RVAs differ from file offsets by 0x8000.
    if new.at(0xCF8710, 12) != bytes.fromhex('1884cf001300000061000000'):
        raise ValueError('Native 19-row table layout changed')
    for index, tag in [(0, 0x1D5), (1, 0x1D6), (2, 0x1D7), (6, 0x1DB)]:
        if int.from_bytes(new.at(0xCF8418 + index * 40 + 24, 4), 'little') != tag:
            raise ValueError('Native icon tag changed')
    src = out / 'src'
    src.mkdir(parents=True, exist_ok=True)
    for directory in ('style_menu', 'lut_view', 'fl4_kmod', 'zvc_boot'):
        target = src / directory
        target.mkdir(exist_ok=True)
        for path in (upstream / 'src' / directory).iterdir():
            if path.is_file() and path.suffix in ('.c', '.h', '.S', '.py'):
                shutil.copy2(path, target / path.name)
    shutil.copy2(upstream / 'src/arm_toolchain.py', src / 'arm_toolchain.py')
    shutil.copy2(upstream / 'LICENSE', out / 'LICENSE.upstream')
    def substitute(match):
        number = int(match[0][:-1], 16)
        return f'{mapping[number]:#x}u' if number in mapping else match[0]
    source = re.sub(r'0x[0-9A-Fa-f]+u', substitute, source)
    # ZV-1 IdSoTable registers ViewCreativeStyleToInstance as view 32.
    source = source.replace('(0x21, 0)', '(0x20, 0)').replace('(view_obj, 0x21u)', '(view_obj, 0x20u)')
    # Resource IDs remain the same; the native icon-tag numbering differs.
    for old_tag, new_tag in [('0x0000020B', '0x000001D5'), ('0x0000020C', '0x000001D6'),
                             ('0x0000020D', '0x000001D7'), ('0x20B', '0x1D5'),
                             ('0x20b', '0x1d5'), ('0x211', '0x1db'), ('0x20D', '0x1D7')]:
        source = source.replace(old_tag + 'u', new_tag + 'u')
    if qemu: source = source.replace('/setting/zvc/', '/tmp/zv1lut/')
    if qemu:
        source = source.replace('static long lv_sc3(u32 n, u32 a, u32 b, u32 c)\n{',
            'static long lv_sc3(u32 n, u32 a, u32 b, u32 c)\n{\n    if (n == 4 && a >= 0x7e57 && a <= 0x7e5e) return 0;')
        source = source.replace('static int refresh_preview(u32 view_obj, i32 sharpness)\n{',
            'static int refresh_preview(u32 view_obj, i32 sharpness)\n{\n    return 0; /* QEMU: no ISP transaction. */')
    (src / 'lut_view/lut_view.c').write_text(source, encoding='utf-8')
    hooks = (src / 'lut_view/lut_view_hooks.S').read_text().replace('0x862293', '0x7f50db')
    (src / 'lut_view/lut_view_hooks.S').write_text(hooks, encoding='utf-8')
    menu_builder = (src / 'style_menu/build.py').read_text()
    # Build blobs only. The upstream standalone guard is E10-specific and must
    # never be emitted alongside the ZV-1 experimental package.
    boundary = menu_builder.index('    # ---- image-resource hook:')
    menu_builder = menu_builder[:boundary] + '\n\nif __name__ == "__main__":\n    main()\n'
    for old_value, new_value in [('0x861EE8', '0x7F4D30'), ('0x861EF8', '0x7F4D40'),
                                  ('0x861F04', '0x7F4D4C'), ('0x86292C', '0x7F572C'),
                                  ('0x862934', '0x7F5734')]:
        menu_builder = menu_builder.replace(old_value, new_value)
    (src / 'style_menu/build.py').write_text(menu_builder, encoding='utf-8')
    lv_builder = (src / 'lut_view/build_lut_view.py').read_text()
    for old_value, new_value in [('0x8ce9a4', '0x867140'), ('0x8cd3f0', '0x865b88'),
                                  ('0x862284', '0x7f50cc')]:
        lv_builder = lv_builder.replace(old_value, new_value)
    (src / 'lut_view/build_lut_view.py').write_text(lv_builder, encoding='utf-8')
    report = {'status': 'ui_sources_prepared_not_installed', 'qemu_isp_mock': qemu,
              'ui_visual_verified': False, 'hardware_ui_verified': False,
              'upstream_commit': UPSTREAM, 'view_sha256': ZV1_VIEW_SHA,
              'gates': {n: {'rva': hex(a), 'original': v} for n, (a, v) in GATES.items()},
              'mapping': {hex(k): hex(v) for k, v in mapping.items()}, 'evidence': evidence,
              'requires_owned_executable_arena': True}
    (out / 'ui-profile.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    tc = Toolchain()
    def run_python(path, *args):
        command = ['wsl', '-e', 'python3', tc.path(path), *args] if tc.wsl else ['python3', str(path), *args]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode: raise RuntimeError(result.stdout + result.stderr)
    run_python(src / 'style_menu/build.py', '--variant', 'DA')
    run_python(src / 'lut_view/build_lut_view.py')
    menu_manifest_path = src / 'style_menu/build_DA/manifest.json'
    menu_manifest = json.loads(menu_manifest_path.read_text())
    menu_manifest.pop('cave', None)
    menu_manifest['arena'] = {'owner': 'loader_allocation_required', 'offset': 0}
    menu_manifest_path.write_text(json.dumps(menu_manifest, indent=2) + '\n', encoding='utf-8')
    report['status'] = 'ui_blobs_compiled_not_installed'
    (out / 'ui-profile.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--e10-lib', type=Path, default=Path('.'))
    parser.add_argument('--zv1-lib', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT / 'build_out/zv1-lut-ui')
    parser.add_argument('--qemu', action='store_true')
    args = parser.parse_args()
    report = prepare(args.upstream.resolve(), args.e10_lib.resolve(), args.zv1_lib.resolve(), args.out.resolve(), args.qemu)
    print(json.dumps({k: v for k, v in report.items() if k not in ('mapping', 'evidence', 'gates')}, indent=2))
