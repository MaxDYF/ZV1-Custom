#!/usr/bin/env python3
"""Prepare an experimental ZV-1 2.01 FL4 port; never accesses a camera.

The upstream checkout is an explicit, pinned source dependency. Sony inputs stay
outside source control. This builds only the imaging component, not the E10 UI.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "660c5dcb35c15c13299cb2c5d87329a7c3354427"
FW_SHA = "48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa"
BASE = 0x635C6000
SITES = {
    "coord": (0x82E7A8, "00f0def828462146bde87040"),
    "grid": (0x831EE4, "38b50c46054650b101f19901"),
    "preview": (0x8608F2, "21464ff4c072c7f8240407f51f70"),
    "photo": (0x86C744, "06f57250203005f120012246bde8f0410df608bb"),
}


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Source contract changed: {before[:80]!r}")
    return text.replace(before, after)


def prepare(upstream, firmware, out):
    manifest=json.loads((ROOT/'manifests/custom-lut-source.json').read_text())
    for name,digest in manifest['files'].items():
        if hashlib.sha256((upstream/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Modified vendor input: '+name)
    revision=manifest['commit']
    inputs = ['module_fl4.c','stub_fl4.c','dyn_look.h','fl4_data.h','meta_fl4.S','load_looks.c']
    source=upstream/'src/fl4_kmod'
    raw = (firmware / "nflasha3_unpacked/av-cam.bin").read_bytes()
    if hashlib.sha256(raw).hexdigest() != FW_SHA:
        raise ValueError("Only the verified official ZV-1 2.01 av-cam.bin is supported")
    version = (firmware / "nflasha7_unpacked/version.txt").read_text().strip()
    if version != "29114_04.2021031701":
        raise ValueError(f"Unexpected version: {version}")
    with (firmware / "nflasha15_unpacked/kmod/utimer.ko").open("rb") as stream:
        elf = ELFFile(stream)
        modinfo = elf.get_section_by_name(".modinfo").data()
        if b"vermagic=3.0.27_nl-rt106+ SMP preempt mod_unload ARMv7 " not in modinfo:
            raise ValueError("Kernel ABI mismatch")
        if elf.get_section_by_name(".gnu.linkonce.this_module")["sh_size"] != 0x13C:
            raise ValueError("Kernel module layout mismatch")
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    gates = {}
    for name, (offset, expected) in SITES.items():
        data = bytes.fromhex(expected)
        if raw[offset:offset + len(data)] != data:
            raise ValueError(f"Original instruction mismatch: {name}")
        gates[name] = {"file_offset": hex(offset), "va": hex(BASE + offset), "original": expected,
                       "disassembly": [f"{i.address:#x}: {i.mnemonic} {i.op_str}"
                                       for i in md.disasm(data, BASE + offset)]}
    module = (source / "module_fl4.c").read_text()
    stub = (source / "stub_fl4.c").read_text()
    for old, new in {"0x63de876e": hex(BASE + SITES["coord"][0]),
                     "0x63dec4a8": hex(BASE + SITES["grid"][0]),
                     "0x63e1a9b2": hex(BASE + SITES["preview"][0])}.items():
        module = module.replace(old, new)
    module = re.sub(r"#define GAMMA_SITE_VA.*\n#define GAMMA_CAVE_VA.*\n",
                    f"#define PHOTO_VA {BASE + SITES['photo'][0]:#x}u\n", module)
    old_coord = "0x00, 0xf0, 0xaa, 0xfb, 0x28, 0x46, 0x21, 0x46, 0xbd, 0xe8, 0x70, 0x40"
    module = replace_once(module, old_coord, "0x00, 0xf0, 0xde, 0xf8, 0x28, 0x46, 0x21, 0x46, 0xbd, 0xe8, 0x70, 0x40")
    module, n = re.subn(r"static const unsigned char cave_orig\[12\] = \{.*?\};", "", module, flags=re.S)
    if n != 1: raise ValueError("Missing cave gate")
    photo_bytes = ", ".join(f"0x{x:02x}" for x in bytes.fromhex(SITES["photo"][1]))
    module, n = re.subn(r"static const uint32_t gamma_site_orig.*?static unsigned char coord_patch",
                       f"static const unsigned char photo_orig[20] = {{{photo_bytes}}};\n"
                       "static unsigned char photo_patch[20];\nstatic unsigned char coord_patch", module, flags=re.S)
    if n != 1: raise ValueError("Missing gamma gate")
    module = replace_once(module, "static unsigned char cave_patch[12];\n", "")
    start = module.index("    /* cave at ")
    end = module.index("\n}\n", start)
    module = module[:start] + '''    build_movwt_jump(photo_patch, (uint32_t)(uintptr_t)&photo_gamma_entry, 0);
    for (unsigned int i = 12; i < sizeof(photo_patch); i += 2) {
        photo_patch[i] = 0; photo_patch[i + 1] = 0xbf;
    }''' + module[end:]
    start = module.index("    if (site->address == GAMMA_SITE_VA)")
    end = module.index("    for (unsigned int i = 0;", start)
    module = module[:start] + module[end:]
    module = replace_once(module, "        {GAMMA_CAVE_VA, cave_orig, cave_patch, sizeof(cave_orig)},\n", "")
    module = replace_once(module, "        {GAMMA_SITE_VA, (const unsigned char *)&gamma_site_orig,\n         (const unsigned char *)&gamma_site_patch, sizeof(gamma_site_orig)},",
                          "        {PHOTO_VA, photo_orig, photo_patch, sizeof(photo_orig)},")
    module = replace_once(module, "    flush_line(GAMMA_CAVE_VA);\n    flush_line(GAMMA_CAVE_VA + 11);\n    flush_line(GAMMA_SITE_VA);",
                          "    flush_line(PHOTO_VA);\n    flush_line(PHOTO_VA + 19);")
    # Resume native calls at the ZV-1 targets, preserving the ARM/Thumb state.
    for old, new in {"0x63de8ec7": hex(BASE + 0x82E968 + 1),
                     "0x63b02269": hex(BASE + 0x5550F4 + 1),
                     "0x63c2f02d": hex(BASE + 0x679D68 + 1),
                     "0x63e1a9c5": hex(BASE + 0x860904 + 1)}.items():
        stub = replace_once(stub, old, new)
    # ZV-1 CAP tail reconstructs S+0x3ca0, S+0x3e20 (E10 uses +0x3cc8/+0x3e48).
    start = stub.index('__attribute__((naked, noinline)) void photo_gamma_entry(void)')
    end = stub.index('\nvoid grid_adapter_entry', start)
    stub = stub[:start] + '''__attribute__((naked, noinline)) void photo_gamma_entry(void)
{
    __asm__ volatile(
        "add r0, r6, #0x3c00\\n"
        "add r0, r0, #0xa0\\n"
        "add r1, r5, #0x20\\n"
        "mov r2, r4\\n"
        "pop {r4, r5, r6, r7, r8, lr}\\n"
        "b photo_gamma_submit\\n"
    );
}
\n''' + stub[end:]
    if any(token in module for token in ("GAMMA_CAVE_VA", "GAMMA_SITE_VA", "cave_patch")):
        raise ValueError("Stale E10 patch route")
    out.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        shutil.copy2(source / name, out / name)
    (out / "module_fl4.c").write_text(module, encoding="utf-8")
    (out / "stub_fl4.c").write_text(stub, encoding="utf-8")
    shutil.copy2(upstream / "LICENSE", out / "LICENSE.upstream")
    report = {"model": "ZV-1", "firmware": "2.01", "version": version,
              "upstream_commit": revision, "av_cam_sha256": FW_SHA,
              "status": "offline_source_prepared", "hardware_validated": False,
              "runtime_base_verified_on_device": False, "menu_ported": False,
              "color_calibrated_on_zv1": False, "kernel_abi_checked": True,
              "gates": gates, "photo_uses_code_cave": False}
    (out / "profile.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--firmware-dev", type=Path, required=True,
                        help="Extracted 0700_part_image/dev directory")
    parser.add_argument("--out", type=Path, default=ROOT / "build_out/zv1-lut")
    args = parser.parse_args()
    print(json.dumps(prepare(args.upstream.resolve(), args.firmware_dev.resolve(), args.out.resolve()), indent=2))


if __name__ == "__main__":
    main()
