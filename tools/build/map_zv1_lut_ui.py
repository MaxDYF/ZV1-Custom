#!/usr/bin/env python3
"""Map upstream UI call sites into ZV-1 libraries without modifying firmware.

PLT calls are resolved by their relocation symbol, private functions by an
instruction comparison. Candidate matches are not installation authorization.
"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from elftools.elf.elffile import ELFFile


class Library:
    def __init__(self, path):
        self.path = path
        self.raw = path.read_bytes()
        self.elf = ELFFile(BytesIO(self.raw))
        self.symbols = list(self.elf.get_section_by_name('.dynsym').iter_symbols())
        self.exports = {s.name: s['st_value'] for s in self.symbols if s['st_value']}
        self.plt = self.plt_symbols()

    def at(self, address, size):
        for segment in self.elf.iter_segments():
            if segment['p_type'] == 'PT_LOAD' and segment['p_vaddr'] <= address < segment['p_vaddr'] + segment['p_filesz']:
                offset = segment['p_offset'] + address - segment['p_vaddr']
                return self.raw[offset:offset+size]
        raise ValueError(f'Unmapped RVA {address:#x}')

    def plt_symbols(self):
        plt = self.elf.get_section_by_name('.plt')
        rel = self.elf.get_section_by_name('.rel.plt')
        if not plt or not rel: return {}
        got = {r['r_offset']: self.symbols[r['r_info_sym']].name for r in rel.iter_relocations()}
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        ip = start = None
        result = {}
        for ins in md.disasm(plt.data(), plt['sh_addr']):
            match = re.fullmatch(r'ip, pc, #(0x[0-9a-f]+|\d+)', ins.op_str)
            if ins.mnemonic == 'add' and match:
                start = ins.address
                ip = ins.address + 8 + int(match[1], 0)
                continue
            match = re.fullmatch(r'ip, ip, #(0x[0-9a-f]+|\d+)', ins.op_str)
            if ins.mnemonic == 'add' and match and ip is not None:
                ip += int(match[1], 0)
                continue
            match = re.fullmatch(r'pc, \[ip, #(0x[0-9a-f]+|\d+)\]!?', ins.op_str)
            if ins.mnemonic == 'ldr' and match and ip is not None:
                address = ip + int(match[1], 0)
                if address in got: result[start] = got[address]
                ip = start = None
        return result


def signature(data, address):
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    result = []
    for ins in md.disasm(data, address):
        operands = ins.op_str
        if ins.mnemonic in ('bl', 'blx') and operands.startswith('#'):
            operands = '<callee>'
        elif ins.mnemonic.startswith('b') and operands.startswith('#'):
            operands = str(int(operands[1:], 0) - ins.address)
        elif 'pc,' in operands or '[pc' in operands:
            operands = re.sub(r'#(?:0x[0-9a-f]+|\d+)', '#<literal>', operands)
        result.append((ins.mnemonic, operands))
    return result


def map_function(old, new, address):
    thumb = address & 1
    address &= ~1
    if address in old.plt:
        name = old.plt[address]
        targets = [a for a, n in new.plt.items() if n == name]
        if not targets and name in new.exports:
            targets = [new.exports[name]]
        return {'method': 'plt_symbol', 'symbol': name,
                'candidates': [{'rva': hex(a | thumb), 'score': 1.0} for a in targets]}
    named = [s for s in old.symbols if (s['st_value'] & ~1) == address and s['st_value']]
    for symbol in named:
        if symbol.name in new.exports:
            return {'method': 'export_symbol', 'symbol': symbol.name,
                    'candidates': [{'rva': hex(new.exports[symbol.name]), 'score': 1.0}]}
    data = old.at(address, 96)
    expected = signature(data, address)
    hits = []
    start = 0
    text = new.elf.get_section_by_name('.text')
    raw = text.data()
    # Match the first instruction's bytes, then compare the following block.
    first = next(Cs(CS_ARCH_ARM, CS_MODE_THUMB).disasm(data, address)).size
    anchor = data[:first]
    while (offset := raw.find(anchor, start)) >= 0:
        start = offset + 2
        candidate = text['sh_addr'] + offset
        observed = signature(raw[offset:offset+96], candidate)
        score = sum(a == b for a, b in zip(expected, observed)) / max(len(expected), len(observed))
        if score >= .90:
            hits.append({'rva': hex(candidate | thumb), 'score': round(score, 4)})
    hits.sort(key=lambda h: h['score'], reverse=True)
    return {'method': 'private_instruction_candidate', 'candidates': hits[:12]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--e10-lib', type=Path, required=True)
    parser.add_argument('--zv1-lib', type=Path, required=True)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    old = Library(args.e10_lib / 'viewUnified2.so')
    new = Library(args.zv1_lib / 'viewUnified2.so')
    source = (args.upstream / 'src/lut_view/lut_view.c').read_text()
    addresses = {int(value, 16) for value in re.findall(r'vb \+ (0x[0-9A-Fa-f]+)u', source)}
    addresses -= {0xDA62DC, 0xDA65D4, 0x8CAFB0}
    functions = {hex(a): map_function(old, new, a) for a in sorted(addresses)}
    report = {'status': 'offline_candidates_only', 'ui_verified': False, 'functions': functions,
              'old_plt_symbols': len(old.plt), 'new_plt_symbols': len(new.plt)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    for address, row in functions.items():
        print(address, row['method'], row.get('symbol', ''), row['candidates'][:3])


if __name__ == '__main__': main()
