"""Read-only ZV-1 touch-hook reconnaissance. Candidates are NOT a runtime profile."""
import hashlib
import json
from pathlib import Path
from io import BytesIO
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / 'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev'
PREFIXES = {
    'release': '2de9f04788b04ff014080122',
    'press': '2de9f04788b04ff014090122',
    'move': '2de9f0478ab04ff0140804af',
}

def main():
    if (DEV/'nflasha7_unpacked/version.txt').read_text().strip() != '29114_04.2021031701':
        raise ValueError('Unsupported firmware')
    raw = (DEV/'nflasha15_unpacked/lib/libObj.so').read_bytes()
    elf = ELFFile(BytesIO(raw))
    text = elf.get_section_by_name('.text')
    code = text.data()
    candidates = {}
    for name, prefix in PREFIXES.items():
        needle = bytes.fromhex(prefix)
        offsets = []
        pos = 0
        while (pos := code.find(needle, pos)) >= 0:
            if pos % 2 == 0:
                offsets.append(hex(text['sh_addr'] + pos))
            pos += 1
        candidates[name] = {'prefix': prefix, 'rvas': offsets, 'approved': False}
    exports = {s.name: hex(s['st_value']) for s in elf.get_section_by_name('.dynsym').iter_symbols()
               if s.name == 'pViewManager' and s['st_value']}
    report = {'status': 'research_only_not_installable',
              'libobj_sha256': hashlib.sha256(raw).hexdigest(),
              'touch_hook_candidates': candidates, 'exports': exports,
              'lcd_ram_profile': 'src/enhancements/zv1_lcd_profile.h',
              'lcd_backend': 'boot service and menu RPC integrated; LCD Slot 0 plus selected native templates; hardware acceptance pending', 'mtf2_runtime_profile': None,
              'missing_evidence': ['LCD-only output routing and hardware RGB order',
                  'touch message ABI, coordinates and multi-touch availability',
                  'native menu/Fn/playback object offsets and action dispatch',
                  'hook coexistence with the seventh LUT tab',
                  'camera RAM preflight and owner functional acceptance'],
              'camera_access': False}
    out = ROOT/'build_out/enhancements'
    out.mkdir(parents=True, exist_ok=True)
    (out/'target-audit.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
