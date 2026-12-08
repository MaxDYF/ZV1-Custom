#!/usr/bin/env python3
"""Compile the prepared experimental imaging port (no camera operations)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[2]
CFLAGS = ["-march=armv5te", "-marm", "-Os", "-ffreestanding", "-fno-builtin",
          "-fno-pic", "-fno-stack-protector", "-Wall", "-Wextra"]


class Toolchain:
    def __init__(self):
        arm_env = os.environ.get("ZVC_ARM_TOOLCHAIN")
        self.arm_dir = str(Path(arm_env).expanduser()) if arm_env else None
        self.arm_gcc = shutil.which("arm-none-eabi-gcc", path=self.arm_dir) if self.arm_dir else shutil.which("arm-none-eabi-gcc")
        self.wsl = os.name == "nt" and self.arm_gcc is None

    def path(self, path):
        path = str(Path(path).resolve())
        if self.wsl:
            return subprocess.check_output(["wsl", "-e", "wslpath", "-a", path], text=True).strip()
        return path

    def run(self, tool, *args):
        exe = "arm-none-eabi-" + tool
        if not self.wsl:
            exe = (shutil.which(exe, path=self.arm_dir) if self.arm_dir else shutil.which(exe)) or exe
        command = (["wsl", "-e"] if self.wsl else []) + [exe, *map(str, args)]
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        if result.stderr:
            print(result.stderr, end="")
        return result.stdout

    def host_gcc(self):
        if self.wsl:
            return "gcc"
        gcc_env = os.environ.get("ZVC_HOST_GCC")
        resolved = (shutil.which(gcc_env) or (gcc_env if gcc_env and Path(gcc_env).is_file() else None)) if gcc_env else shutil.which("gcc")
        if resolved is None:
            raise SystemExit(
                "Host C compiler 'gcc' not found for pure-Windows tests. "
                "Install MinGW-w64 (MSYS2 / WinLibs) on PATH, set ZVC_HOST_GCC, or use WSL."
            )
        return resolved


def build(directory):
    tc = Toolchain()
    profile = json.loads((directory / "profile.json").read_text())
    if profile["model"] != "ZV-1" or profile["firmware"] != "2.01":
        raise ValueError("Expected prepared ZV-1 2.01 sources")
    objects = []
    for name in ("module_fl4.c", "stub_fl4.c"):
        obj = directory / (Path(name).stem + ".o")
        tc.run("gcc", *CFLAGS, "-c", tc.path(directory / name), "-o", tc.path(obj))
        objects.append(tc.path(obj))
    meta = directory / "meta_fl4.o"
    tc.run("as", "-march=armv5te", "-o", tc.path(meta), tc.path(directory / "meta_fl4.S"))
    target = directory / "zv1_fl4_experimental.ko"
    tc.run("ld", "-r", "-o", tc.path(target), *objects, tc.path(meta))
    loader = directory / "load_looks.elf"
    tc.run("gcc", *CFLAGS, "-nostdlib", "-static", "-Wl,--build-id=none", "-Wl,-e,_start",
           tc.path(directory / "load_looks.c"), "-o", tc.path(loader))
    bundle_source = (directory / "load_looks.c").read_text()
    if bundle_source.count('void _start(void)') != 1:
        raise ValueError('Unexpected bundle loader entry')
    bundle_source = bundle_source.replace('void _start(void)', 'void zv1_load_bundle(const char *path)')
    bundle_source = bundle_source.replace('(long)"/setting/zvc/zve10_looks.bin"', '(long)path')
    (directory / 'load_bundle.c').write_text(bundle_source, encoding='utf-8')
    control = directory / 'control.elf'
    tc.run('gcc', *CFLAGS, '-nostdlib', '-static', '-Wl,--build-id=none', '-Wl,-e,_start',
           '-I', tc.path(directory), tc.path(ROOT / 'src/zv1_lut_control.c'),
           tc.path(directory / 'load_bundle.c'), '-o', tc.path(control))
    with target.open("rb") as stream:
        elf = ELFFile(stream)
        if elf["e_type"] != "ET_REL" or elf["e_machine"] != "EM_ARM" or elf.elfclass != 32:
            raise ValueError("Unexpected kernel ELF ABI")
        relocations = {r["r_info_type"] for section in elf.iter_sections()
                       if section["sh_type"] == "SHT_REL" for r in section.iter_relocations()}
        if not relocations <= {2, 28, 29}:
            raise ValueError(f"Unsupported kernel relocation types: {relocations}")
        symbols = elf.get_section_by_name(".symtab")
        if not symbols.get_symbol_by_name("init_module") or not symbols.get_symbol_by_name("__this_module"):
            raise ValueError("Missing kernel entry symbols")
    report = {"status": "compiled_not_device_validated", "hardware_validated": False,
              "menu_ported": False, "relocation_types": sorted(relocations),
              "source_sha256": {n: hashlib.sha256((directory / n).read_bytes()).hexdigest()
                  for n in ('module_fl4.c', 'stub_fl4.c', 'dyn_look.h', 'fl4_data.h')},
              "compiler": tc.run("gcc", "--version").splitlines()[0],
              "artifacts": {p.name: {"bytes": p.stat().st_size,
                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in (target, loader, control)}}
    (directory / "build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT / "build_out/zv1-lut")
    args = parser.parse_args()
    print(json.dumps(build(args.directory.resolve()), indent=2))
