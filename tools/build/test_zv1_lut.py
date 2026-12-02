#!/usr/bin/env python3
"""Execute compiled ZV-1 hooks and compare their bypass ABI against stock ARM.

This checks instruction semantics, not ISP behavior or camera stability.
"""
import argparse
import ast
from io import BytesIO
import json
from pathlib import Path
import struct

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_HOOK_INTR
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8,
    UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_CPSR)

from build_zv1_lut import Toolchain, CFLAGS, ROOT
from prepare_zv1_lut import BASE, SITES, FW_SHA
import hashlib

REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
        UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8)
RETURN = 0x70001000
STACK = 0x700FF000
DATA = 0x70010000


def compile_harness(directory, upstream):
    # Reuse upstream arithmetic/catalog regression cases without importing its
    # boot tests (which require E10-only proprietary UI fixtures).
    tree = ast.parse((upstream / 'src/zvc_boot/test_fl4_arm.py').read_text())
    source = next(ast.literal_eval(n.value) for n in tree.body
                  if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SOURCE' for t in n.targets))
    harness = directory / 'kernel_test.c'
    harness.write_text(source, encoding='utf-8')
    target = directory / 'kernel_test.elf'
    tc = Toolchain()
    tc.run('gcc', *CFLAGS, '-nostdlib', '-static', '-Wl,-e,test_main', '-Wl,--build-id=none',
           '-I', tc.path(directory), tc.path(harness), tc.path(directory / 'stub_fl4.c'), '-o', tc.path(target))
    return target.read_bytes()


def machine(raw_elf, firmware):
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    elf = ELFFile(BytesIO(raw_elf))
    segments = [s for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD' and s['p_memsz']]
    pages = {p for s in segments for p in range(s['p_vaddr'] & ~4095,
             (s['p_vaddr'] + s['p_memsz'] + 4095) & ~4095, 4096)}
    for page in sorted(pages): u.mem_map(page, 4096)
    for s in segments: u.mem_write(s['p_vaddr'], s.data())
    u.mem_map(0x70000000, 0x100000)
    u.mem_map(BASE, (len(firmware) + 4095) & ~4095)
    u.mem_write(BASE, firmware)
    symbols = {s.name: s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
    return u, symbols


def execute(u, address, args=(), stack=STACK):
    for reg, value in zip(REGS, args): u.reg_write(reg, value)
    u.reg_write(UC_ARM_REG_SP, stack)
    u.reg_write(UC_ARM_REG_LR, RETURN | 1)
    u.reg_write(UC_ARM_REG_CPSR, (u.reg_read(UC_ARM_REG_CPSR) & ~0x20) | (0x20 if address & 1 else 0))
    u.emu_start(address, RETURN, count=2000000)
    if u.reg_read(UC_ARM_REG_PC) != RETURN:
        raise AssertionError(f'Instruction budget exceeded at {u.reg_read(UC_ARM_REG_PC):#x}')
    return u.reg_read(UC_ARM_REG_R0)


def regression(elf, firmware, patch=False, fault=None, mismatch=None):
    u, syms = machine(elf, firmware)
    if mismatch:
        address = BASE + SITES[mismatch][0]
        u.mem_write(address, bytes([u.mem_read(address, 1)[0] ^ 1]))
    state = {'written': False, 'triggered': False}
    if fault:
        address = BASE + SITES[fault][0]
        def written(uc, access, at, size, value, data): state['written'] = True
        def corrupt(uc, access, at, size, value, data):
            if state['written'] and not state['triggered']:
                uc.mem_write(at, bytes([uc.mem_read(at, 1)[0] ^ 1]))
                state['triggered'] = True
        u.hook_add(UC_HOOK_MEM_WRITE, written, begin=address, end=address)
        u.hook_add(UC_HOOK_MEM_READ, corrupt, begin=address, end=address)
    result = execute(u, syms['test_main'], [int(patch)])
    expected = 0xFFFFFFFB if fault else 0xFFFFFFEA if mismatch else 0
    if result != expected: raise AssertionError(f'{fault=} {mismatch=} result={result:#x} expected={expected:#x}')
    if fault:
        if not state['triggered']: raise AssertionError('Fault not exercised')
        for off, original in SITES.values():
            if bytes(u.mem_read(BASE + off, len(bytes.fromhex(original)))) != bytes.fromhex(original):
                raise AssertionError('Rollback did not restore stock bytes')
    if mismatch:
        for name, (off, original) in SITES.items():
            expected_bytes = bytearray.fromhex(original)
            if name == mismatch: expected_bytes[0] ^= 1
            if bytes(u.mem_read(BASE + off, len(expected_bytes))) != expected_bytes:
                raise AssertionError('Mismatch modified a patch site')


def bypass(elf, firmware, kind, patched):
    u, syms = machine(elf, firmware)
    execute(u, syms['test_setup'])
    if patched: execute(u, syms['test_main'], [1])
    calls = []
    # Intercept native callees only; execute the real stock tail and patched
    # interworking branches, including all stack operations, inside Unicorn.
    targets = {BASE + 0x82E968, BASE + 0x5550F4, BASE + 0x679D68}
    def native(uc, at, size, data):
        if at == BASE + 0x5394A8:
            dest, source, count = (uc.reg_read(r) for r in REGS[:3])
            uc.mem_write(dest, bytes(uc.mem_read(source, count)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            return
        if at in targets:
            calls.append((at, tuple(uc.reg_read(r) for r in REGS[:4])))
            uc.reg_write(UC_ARM_REG_R0, 0x12345678)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE, native)
    saved = (0x44444444, 0x55555555, 0x66666666, 0x77777777, 0x88888888)
    if kind == 'photo':
        u.mem_write(STACK, struct.pack('<6I', *saved, RETURN | 1))
        # r4=context; r5=S+0x3e00; r6=S, as in the original CAP routine.
        args = (1, 2, 3, 0x33333333, DATA + 0x9D4, DATA + 0x3E00, DATA)
        execute(u, BASE + SITES[kind][0] | 1, args)
        if calls != [(BASE + 0x679D68, (DATA + 0x3CA0, DATA + 0x3E20, DATA + 0x9D4, 0x33333333))]:
            raise AssertionError(f'Photo ABI changed: {calls!r}')
        if tuple(u.reg_read(r) for r in REGS[4:9]) != saved: raise AssertionError('Photo callee registers')
        if u.reg_read(UC_ARM_REG_SP) != STACK + 24: raise AssertionError('Photo stack')
    elif kind == 'coord':
        # C and B are valid zeroed structures; the LUT starts disabled.
        u.mem_write(STACK, struct.pack('<4I', *saved[:3], RETURN | 1))
        execute(u, BASE + SITES[kind][0] | 1, (DATA, DATA + 0x100, 3, 4, DATA + 0x100, DATA))
        if [(at, args[:2]) for at, args in calls] != [(BASE + 0x82E968, (DATA, DATA + 0x100)),
                                                             (BASE + 0x5550F4, (DATA, DATA + 0x100))]:
            raise AssertionError(f'Coordinator ABI changed: {calls!r}')
        if tuple(u.reg_read(r) for r in REGS[4:7]) != saved[:3]: raise AssertionError('Coordinator registers')
        if u.reg_read(UC_ARM_REG_SP) != STACK + 16: raise AssertionError('Coordinator stack')
    elif kind == 'grid':
        compact = bytearray((i * 7) & 255 for i in range(0xB1))
        compact[0xAC:0xB0] = struct.pack('<I', DATA + 0x2000)
        compact[0xB0] = 1
        u.mem_write(DATA + 0x500, bytes(compact))
        execute(u, BASE + SITES[kind][0] | 1,
                (DATA + 0x400, DATA + 0x500, 3, 4, *saved))
        if tuple(u.reg_read(r) for r in REGS[4:9]) != saved: raise AssertionError('Grid callee registers')
        if u.reg_read(UC_ARM_REG_SP) != STACK: raise AssertionError('Grid stack')
        return {'output': bytes(u.mem_read(DATA + 0x400, 28)).hex()}
    elif kind == 'preview':
        u.mem_write(DATA + 0x1000, bytes((i * 13) & 255 for i in range(420)))
        for reg, value in zip(REGS, (0x1234, 2, 3, 4, DATA + 0x1000, saved[1], saved[2], DATA + 0x2000, saved[4])):
            u.reg_write(reg, value)
        u.reg_write(UC_ARM_REG_SP, STACK)
        u.emu_start(BASE + SITES[kind][0] | 1, BASE + 0x860904, count=2000000)
        if u.reg_read(UC_ARM_REG_PC) != BASE + 0x860904: raise AssertionError('Preview resume')
        if u.reg_read(UC_ARM_REG_SP) != STACK: raise AssertionError('Preview stack')
        return {'output': bytes(u.mem_read(DATA + 0x2000, 0x428)).hex(),
                'saved': tuple(u.reg_read(r) for r in REGS[4:9])}
    return {'calls': calls, 'sp': u.reg_read(UC_ARM_REG_SP), 'r0': u.reg_read(UC_ARM_REG_R0)}


def diagnostic(directory, firmware):
    source = directory / 'probe_test.c'
    source.write_text('''
unsigned missing_symbol;
static long read_test(void *out, const void *in, unsigned long n) {
    unsigned char *d=out; const unsigned char *s=in;
    while(n--) *d++=*s++;
    return 0;
}
unsigned long kallsyms_lookup_name(const char *s) {
    (void)s; return missing_symbol ? 0 : (unsigned long)&read_test;
}
int printk(const char *s, ...) { (void)s; return 0; }
''', encoding='ascii')
    target = directory / 'probe_test.elf'
    tc = Toolchain()
    tc.run('gcc', *CFLAGS, '-nostdlib', '-static', '-Wl,-e,init_module', '-Wl,--build-id=none',
           '-I', tc.path(directory), tc.path(source), tc.path(ROOT / 'src/zv1_lut_probe.c'), '-o', tc.path(target))
    elf = target.read_bytes()
    for mismatch in (None, *SITES):
        u, syms = machine(elf, firmware)
        if mismatch:
            at = BASE + SITES[mismatch][0]
            u.mem_write(at, bytes([u.mem_read(at, 1)[0] ^ 1]))
        original = bytes(u.mem_read(BASE, len(firmware)))
        result = execute(u, syms['init_module'])
        if result != (0xFFFFFFEA if mismatch else 0): raise AssertionError('Diagnostic gate result')
        if bytes(u.mem_read(BASE, len(firmware))) != original: raise AssertionError('Diagnostic modified firmware RAM')
        execute(u, syms['cleanup_module'])
    u, syms = machine(elf, firmware)
    u.mem_write(syms['missing_symbol'], struct.pack('<I', 1))
    if execute(u, syms['init_module']) != 0xFFFFFFDA: raise AssertionError('Missing safe-read symbol not rejected')


def control_test(directory, upstream, kernel_elf, firmware, *, verify_all_entries=False):
    kernel, symbols = machine(kernel_elf, firmware)
    execute(kernel, symbols['test_setup'])
    import sys
    sys.path.insert(0,str(upstream/'tools'))
    from zve10_look_schema import pack_bundle
    bundle=pack_bundle([{'schema':'zve10-look/1','id':f'test-{i:02}','name':f'Test {i:02}',
        'matrix':[1024,0,0,0,1024,0,0,0,1024],'coef':[0,0,0,0,128,128,128,128],
        'gamma96':[j*1023//95 for j in range(96)],'grid_enabled':False} for i in range(18)])
    def run(args, data=bundle):
        u, syms = machine((directory / 'control.elf').read_bytes(), firmware)
        pointers = []
        position = DATA
        for arg in ['control.elf', *args]:
            pointers.append(position)
            encoded = arg.encode() + b'\0'
            u.mem_write(position, encoded)
            position += len(encoded)
        u.mem_write(STACK, struct.pack('<' + 'I' * (len(pointers) + 2), len(pointers), *pointers, 0))
        state = {'exit': None, 'read_offset': 0}
        def interrupt(uc, number, unused):
            if number != 2: raise AssertionError(f'Unexpected interrupt {number}')
            nr = uc.reg_read(UC_ARM_REG_R7)
            a, b, c = (uc.reg_read(r) for r in REGS[:3])
            result = 0
            if nr == 1:
                state['exit'] = a
                uc.emu_stop()
                return
            if nr == 5:
                path = bytearray()
                while (value := uc.mem_read(a + len(path), 1)) != b'\0': path.extend(value)
                if path != b'/tmp_network/zv1lut/looks.bin' or b != 0: raise AssertionError('Unexpected file access')
                result = 3
            elif nr == 3:
                if a != 3: raise AssertionError('Unexpected read FD')
                part = data[state['read_offset']:state['read_offset'] + c]
                if part: uc.mem_write(b, part)
                state['read_offset'] += len(part)
                result = len(part)
            elif nr == 6:
                if a != 3: raise AssertionError('Unexpected close FD')
            elif nr == 4:
                if a == 1: pass
                elif 0x7E57 <= a <= 0x7E5E:
                    if a == 0x7E5C:
                        kernel.mem_write(DATA, bytes(uc.mem_read(b, c)))
                        b = DATA
                    result = execute(kernel, symbols['zvc_write_hook'], (a, b, c))
                else: raise AssertionError(f'Unexpected write FD {a:#x}')
            else: raise AssertionError(f'Unexpected syscall {nr}')
            uc.reg_write(UC_ARM_REG_R0, result & 0xFFFFFFFF)
        u.hook_add(UC_HOOK_INTR, interrupt)
        u.reg_write(UC_ARM_REG_SP, STACK)
        u.emu_start(syms['_start'], 0, count=15000000)
        if state['exit'] is None: raise AssertionError('Control did not exit')
        return state['exit']
    if run(['apply', '1']) != 1: raise AssertionError('Unloaded catalog accepted')
    if run(['load'], bundle[:-1] + bytes([bundle[-1] ^ 1])) != 4: raise AssertionError('Bad CRC accepted')
    if run(['load']) != 0: raise AssertionError('Default bundle failed')
    if verify_all_entries:
        count, size = struct.unpack_from('<II', bundle, 12)
        for index in range(count):
            start = 20 + index * size
            entry = bundle[start:start + size]
            flags = struct.unpack_from('<I', entry, 100)[0]
            matrix = struct.unpack_from('<9h', entry, 112)
            coef = struct.unpack_from('<8h', entry, 132)
            gamma = struct.unpack_from('<96I', entry, 148)
            grid = [v & 0x007F7F7F for v in struct.unpack_from('<405I', entry, 532)]
            expected = struct.pack('<II9h8hH96I405I', index, flags & 1,
                                   *matrix, *coef, 0, *gamma, *grid)
            observed = bytes(kernel.mem_read(symbols['catalog'] + index * 2048, 2048))
            if observed != expected:
                raise AssertionError(f'Actual ARM catalog arrays differ at slot {index + 1}')
            if run(['apply', str(index + 1)]) != 0 or execute(kernel, symbols['test_selected']) != index + 1:
                raise AssertionError(f'Actual ARM apply failed at slot {index + 1}')
        if count < 18:
            selected_before = execute(kernel, symbols['test_selected'])
            if run(['apply', str(count + 1)]) == 0:
                raise AssertionError('Index beyond loaded catalog accepted')
            if execute(kernel, symbols['test_selected']) != selected_before:
                raise AssertionError('Rejected index changed selected look')
    for invalid in ('0', '19', '-1', '1x', ''):
        if run(['apply', invalid]) != 2: raise AssertionError(f'Invalid index {invalid!r}')
    if run(['apply', '1']) != 0 or execute(kernel, symbols['test_selected']) != 1:
        raise AssertionError('Valid look not selected')
    if run(['off']) != 0 or execute(kernel, symbols['test_selected']) != 0:
        raise AssertionError('LUT off failed')
    if run(['status']) != 0: raise AssertionError('Status failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT / 'build_out/zv1-lut')
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--av-cam', type=Path, required=True)
    args = parser.parse_args()
    firmware = args.av_cam.read_bytes()
    if hashlib.sha256(firmware).hexdigest() != FW_SHA: raise ValueError('Wrong firmware')
    elf = compile_harness(args.directory.resolve(), args.upstream.resolve())
    regression(elf, firmware)
    regression(elf, firmware, patch=True)
    for site in SITES:
        regression(elf, firmware, patch=True, fault=site)
        regression(elf, firmware, patch=True, mismatch=site)
    for kind in ('photo', 'coord', 'grid', 'preview'):
        original = bypass(elf, firmware, kind, False)
        modified = bypass(elf, firmware, kind, True)
        if original != modified: raise AssertionError(f'{kind} bypass differs: {original!r} {modified!r}')
    diagnostic(args.directory.resolve(), firmware)
    control_test(args.directory.resolve(), args.upstream.resolve(), elf, firmware)
    report = {'status': 'arm_emulation_passed', 'hardware_validated': False,
              'input_sha256': {n: hashlib.sha256((args.directory / n).read_bytes()).hexdigest()
                  for n in ('module_fl4.c', 'stub_fl4.c', 'dyn_look.h', 'fl4_data.h',
                            'zv1_fl4_experimental.ko', 'control.elf')},
              'checks': ['upstream_catalog_and_color_arithmetic', 'four_site_patch_install',
                         'four_site_readback_fault_rollback', 'four_site_original_mismatch_rejection',
                         'photo_stock_vs_patched_bypass_abi', 'coord_stock_vs_patched_bypass_abi',
                         'grid_stock_vs_patched_bypass', 'preview_stock_vs_patched_bypass',
                         'read_only_diagnostic_match_mismatch_and_missing_symbol',
                         'control_real_arm_bundle_crc_index_apply_and_off']}
    (args.directory / 'tests.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__': main()
