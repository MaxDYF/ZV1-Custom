"""Execute the actual ARM LCD sampler, including failures, without device I/O."""
import hashlib
import io
import json
import struct
import importlib.util
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_INTR, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R7, UC_ARM_REG_SP
from build_lcd_probe import main as build, decode_capture
from build_zv1_lut import ROOT


def execute(binary, manifest, fault=None):
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    elf = ELFFile(io.BytesIO(binary))
    allowed = []
    for s in elf.iter_segments():
        if s['p_type'] != 'PT_LOAD':
            continue
        start = s['p_vaddr'] & ~4095
        end = (s['p_vaddr']+s['p_memsz']+4095) & ~4095
        u.mem_map(start, end-start)
        u.mem_write(s['p_vaddr'], s.data())
        if s['p_flags'] & 2:
            allowed.append((s['p_vaddr'], s['p_vaddr']+s['p_memsz']))
    u.mem_map(0x20000000, 0x10000)
    allowed.append((0x20000000, 0x20010000))
    u.reg_write(UC_ARM_REG_SP, 0x2000f000)
    fixture = {}
    for r in manifest['regions']:
        for i in range(r['size']):
            fixture[r['address']+i] = (r['address']+i) & 255
    for gate in manifest['gates']:
        fixture.update({gate['address']+i:b for i,b in enumerate(bytes.fromhex(gate['original']))})
    if fault == 'gate_mismatch':
        fixture[manifest['gates'][0]['address']] ^= 1
    state = dict(position=0, result=None, output=b'', closed=False, reads=0)
    valid_reads = {(r['address'], r['size']) for r in manifest['regions']}
    valid_reads |= {(g['address'], 8) for g in manifest['gates']}

    def write_guard(uc, access, address, size, value, data):
        assert any(lo <= address and address+size <= hi for lo,hi in allowed), hex(address)

    def syscall(uc, interrupt, data):
        nr, a, b, c = [uc.reg_read(reg) for reg in (UC_ARM_REG_R7, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
        rc = 0
        if nr == 1:
            state['result'] = a
            uc.emu_stop()
        elif nr == 5:
            assert bytes(uc.mem_read(a, 9)) == b'/dev/mem\0' and b == 0x8000
            rc = -13 if fault == 'open_denied' else 7
        elif nr == 19:
            assert a == 7 and c == 0
            state['position'] = b
            rc = -5 if fault == 'seek_failed' else b
        elif nr == 3:
            assert a == 7 and (state['position'], c) in valid_reads
            state['reads'] += 1
            blob = bytes(fixture[state['position']+i] for i in range(c))
            if fault == 'short_read':
                blob = blob[:-1]
            if fault == 'unstable' and state['reads'] == len(manifest['gates'])+len(manifest['regions'])+1:
                blob = bytes([blob[0]^1])+blob[1:]
            if fault == 'late_gate' and state['reads'] == len(manifest['gates'])+2*len(manifest['regions'])+1:
                blob = bytes([blob[0]^1])+blob[1:]
            uc.mem_write(b, blob)
            rc = len(blob)
        elif nr == 4:
            assert a == 1 and c == manifest['capture_bytes'], 'Writes must be stdout capture only'
            state['output'] = bytes(uc.mem_read(b, c))
            rc = c-1 if fault == 'short_output' else c
        elif nr == 6:
            assert a == 7
            state['closed'] = True
            rc = -5 if fault == 'close_failed' else 0
        else:
            raise AssertionError('Unexpected syscall '+str(nr))
        uc.reg_write(UC_ARM_REG_R0, rc & 0xffffffff)

    u.hook_add(UC_HOOK_INTR, syscall)
    u.hook_add(UC_HOOK_MEM_WRITE, write_guard)
    u.emu_start(elf['e_entry'], 0, count=20000000)
    assert state['result'] is not None, 'Sampler exceeded instruction bound'
    assert state['closed'] or fault == 'open_denied'
    return state


def main():
    out = ROOT/'build_out/enhancements'
    report = out/'lcd-probe-tests.json'
    out.mkdir(parents=True, exist_ok=True)
    report.write_text('{"status":"running"}\n')
    manifest = build()
    binary = (out/'lcd-probe.elf').read_bytes()
    cases = {None:0, 'open_denied':10, 'gate_mismatch':11, 'seek_failed':11,
             'short_read':11, 'unstable':13, 'late_gate':11, 'short_output':14, 'close_failed':15}
    successful = None
    for fault, expected in cases.items():
        state = execute(binary, manifest, fault)
        assert state['result'] == expected, (fault, state['result'])
        if fault is None:
            successful = state['output']
            assert len(decode_capture(successful, manifest)) == len(manifest['regions'])
        elif expected not in (14,15):
            assert not state['output'], fault
    for bad in (successful[:-1], successful+b'\0', bytes(4)+successful[4:],
                successful[:16]+bytes(4)+successful[20:]):
        try:
            decode_capture(bad, manifest)
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted malformed snapshot')
    spec = importlib.util.spec_from_file_location('probe_lcd', ROOT/'tools/flash/probe_lcd.py')
    transport = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(transport)
    protocol_cases = (None,'version','liro','mount','readback','timeout','truncated','cleanup')
    for fault in protocol_cases:
        commands, terminals = [], []
        camera = SimpleNamespace(readHasp=lambda:None, dev=SimpleNamespace(readTerminal=lambda:b''))
        def exchange(camera, command, tag, transcript, **kwargs):
            commands.append(command)
            if command == 'cat /version.txt': return 'wrong' if fault == 'version' else '29114_04.2021031701'
            if command.startswith('cat /sys/module/liro'): return '0\n0' if fault == 'liro' else '1666998272\n0'
            if command == 'cat /proc/mounts': return 'none /tmp_network '+('vfat' if fault == 'mount' else 'tmpfs')+' rw 0 0'
            if '/hello.elf > ' in command and fault == 'timeout': raise TimeoutError('test timeout')
            if command.startswith('/bin/busybox xxd'): return (successful[:-1] if fault == 'truncated' else successful).hex()
            if command.startswith('/bin/busybox rm') and fault == 'cleanup': raise RuntimeError('test cleanup failure')
            return ''
        def readback(device, path, sink, **kwargs):
            sink.write(binary[:-1] if fault == 'readback' else binary)
        with tempfile.TemporaryDirectory() as temp, patch.object(transport, 'exchange', exchange), \
             patch.object(transport, 'read_runtime_file', readback), \
             patch.object(transport, 'set_terminal', lambda camera, enabled:terminals.append(enabled)):
            result = transport.capture(camera, Path(temp), manifest, binary)
        assert result['status'] == ('captured_read_only' if fault is None else 'failed'), fault
        assert terminals == [False,True,False], fault
        if fault in ('version','liro','mount'):
            assert not any('mkdir' in cmd for cmd in commands), fault
        if fault not in (None,'cleanup'):
            assert not any('/bin/busybox rm' in cmd for cmd in commands), 'Must stop transfers on failure'
    result = dict(status='read_only_lcd_probe_arm_passed', cases=len(cases), malformed_captures_rejected=4,
                  transport_cases=len(protocol_cases),
                  artifact_sha256=hashlib.sha256(binary).hexdigest(), hardware_verified=False,
                  build_sha256=hashlib.sha256((out/'lcd-probe-build.json').read_bytes()).hexdigest(),
                  sources_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in (
                      'tools/flash/probe_lcd.py','tools/build/test_lcd_probe.py',
                      'tools/build/build_lcd_probe.py','tools/build/map_lcd_modes.py')},
                  checks=['only read-only /dev/mem open', 'only stdout writes', 'bounded allowlisted reads',
                          'native gates before and after', 'two identical snapshots', 'close on failures'])
    report.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
