"""Build a fixed-range, read-only LCD RAM sampler; never connects a camera."""
import hashlib
import json
import struct

from build_zv1_lut import ROOT, CFLAGS, Toolchain
from map_lcd_modes import main as map_modes


def decode_capture(data, manifest):
    regions = manifest['regions']
    length = sum(r['size'] for r in regions)
    header = struct.pack('<4I', 0x434c565a, 1, len(regions), length)
    layout = b''.join(struct.pack('<II', r['address'], r['size']) for r in regions)
    if len(data) != 16 + len(layout) + length or data[:16+len(layout)] != header+layout:
        raise ValueError('LCD capture layout or length mismatch')
    offset = 16+len(layout)
    result = []
    for region in regions:
        blob = data[offset:offset+region['size']]
        result.append({**region, 'data_hex': blob.hex(), 'sha256': hashlib.sha256(blob).hexdigest()})
        offset += region['size']
    return result


def main():
    map_modes()
    out = ROOT/'build_out/enhancements'
    mapping = json.loads((out/'lcd-modes.json').read_text())
    regions = [dict(r, address=r['address']-0x60000000) for r in mapping['regions']]
    regions += [dict(kind='control', name=name, address=address, size=size, slot=None)
                for name, address, size in (
                    ('active_slot', 0x04468004, 4), ('enable', 0x0455fd67, 1),
                    ('sub_enable', 0x0455f663, 1), ('override', 0x0455f9a9, 1))]
    gates = [dict(g, address=g['address']-0x60000000) for g in mapping['gates']]
    for r in regions:
        if not 0x035c6000 <= r['address'] < r['address']+r['size'] <= 0x04661000:
            raise ValueError('Diagnostic region outside audited RAM')
    header = ('#define LCD_REGION_COUNT %d\n#define LCD_GATE_COUNT %d\n#define LCD_PROBE_BYTES %d\n'
              % (len(regions), len(gates), sum(r['size'] for r in regions)))
    header += 'static const struct {uint32_t address, size;} lcd_regions[] = {\n'
    header += ''.join('{%#xu,%du},\n' % (r['address'], r['size']) for r in regions)+'};\n'
    header += 'static const struct {uint32_t address; uint8_t original[8];} lcd_gates[] = {\n'
    for gate in gates:
        header += '{%#xu,{' % gate['address']+','.join(str(b) for b in bytes.fromhex(gate['original']))+'}},\n'
    header += '};\n'
    (out/'lcd_probe_regions.h').write_text(header, encoding='ascii')
    tc = Toolchain()
    target = out/'lcd-probe.elf'
    source = ROOT/'src/enhancements/zv1_lcd_probe.c'
    tc.run('gcc', *CFLAGS, '-Werror', '-nostdlib', '-static', '-Wl,--build-id=none',
           '-Wl,-e,_start', '-I', tc.path(out), tc.path(source), '-o', tc.path(target))
    report = dict(status='compiled_read_only_not_device_validated', regions=regions, gates=gates,
                  firmware_sha256=mapping['firmware_sha256'], memory_writes=False,
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  mapping_sha256=hashlib.sha256((out/'lcd-modes.json').read_bytes()).hexdigest(),
                  artifact_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                  artifact_bytes=target.stat().st_size,
                  capture_bytes=16+len(regions)*8+sum(r['size'] for r in regions))
    (out/'lcd-probe-build.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','artifact_bytes','capture_bytes','artifact_sha256')}, indent=2))
    return report


if __name__ == '__main__':
    main()
