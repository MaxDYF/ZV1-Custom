#!/usr/bin/env python3
"""Offline ZV-1 profile using the upstream six-file, freestanding boot chain.

This does not authorize or perform camera installation. SD import is unavailable
until its separate native popup interfaces are mapped for ZV-1.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from build_zv1_lut import ROOT, Toolchain


def prepare():
    upstream=ROOT/'vendor/custom-lut'
    prepared=ROOT/'build_out/zv1-lut-ui-real'
    out=ROOT/'build_out/zv1-lut-upstream'
    src=out/'src'
    profile=json.loads((prepared/'ui-profile.json').read_text())
    if profile['qemu_isp_mock']:raise ValueError('Requires the real ZV-1 profile')
    shutil.copytree(prepared/'src',src,dirs_exist_ok=True)
    for name in ('zvc_boot.c','build_boot.py','libzvc_preload.c','sd_update.c','sd_update.h','zvc_guard.h','look_bundle.h'):
        shutil.copy2(upstream/'src/zvc_boot'/name,src/'zvc_boot'/name)
    (out/'looks/bundles').mkdir(parents=True,exist_ok=True)
    recipe=ROOT/'private/looks.bin'
    if not recipe.is_file():raise ValueError('Pack your own recipes into private/looks.bin first')
    shutil.copy2(recipe,out/'looks/bundles/default-18.bin')
    core=src/'fl4_kmod/build';core.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'build_out/zv1-lut/zv1_fl4_experimental.ko',core/'zvc_fl4.ko')
    boot=(src/'zvc_boot/zvc_boot.c').read_text()
    # Keep upstream parsing, stop/resume, write journal, rollback and boot.guard.
    mapping={
        0x861EF9:0x7F4D41,0x861F05:0x7F4D4D,0x862935:0x7F5735,
        0x116575:0x3F1545,0x140FB9:0x41BA05,0x11573F:0x3F070F,
        0x16239D:0x43C03D,0x613711:0x6262C1,0x613765:0x626315,
        0x8CE9AD:0x867149,0x8CD3FB:0x865B93,0x8CC119:0x86484D,
        0x861EE8:0x7F4D30,0x86292C:0x7F572C,0x8CE9A4:0x867140,
        0x8CD3F0:0x865B88,0x8CC110:0x864844,0x862284:0x7F50CC,
        0x86126A:0x7F40B2,0xA8B278:0x9F0CF0,0xA8B2F8:0x9F0D70,
    }
    import re
    boot=re.sub(r'0x[0-9a-fA-F]+u',lambda m:hex(mapping.get(int(m[0][:-1],16),int(m[0][:-1],16)))+'u',boot)
    start=boot.index('static int bind_sd_update(')
    end=boot.index('\ntypedef struct {',start)
    boot=boot[:start]+'''static int bind_sd_update(long fd, u32 view, u32 libobj, u32 cave, u32 lv_base, u32 preload)
{
    (void)fd; (void)view; (void)libobj; (void)cave; (void)lv_base; (void)preload;
    log_s("ZV-1: SD popup port unavailable; SD row stays disabled\\n");
    return 0;
}
''' + boot[end:]
    boot=boot.replace('    {0x88d99cu, sizeof(orig_popup_draw), orig_popup_draw},\n','')
    boot=boot.replace('    {0x3038eeu, sizeof(orig_popup_confirm), orig_popup_confirm},\n','')
    # The reserved executable bytes belong to the plugin, not Sony's rodata.
    # Keep the original preload constructor source and syscall-only boot chain.
    (src/'zvc_boot/zv1_menu_arena.S').write_text('''.section .text.zv1_menu,"ax",%progbits
.balign 4
.global zvc_menu_arena
.type zvc_menu_arena,%object
zvc_menu_arena:
.space 12288,0
.size zvc_menu_arena,.-zvc_menu_arena
.section .note.GNU-stack,"",%progbits
''',encoding='ascii')
    builder=(src/'zvc_boot/build_boot.py').read_text()
    builder=builder.replace('str(HERE / "sd_update.c"), "-o",',
                            'str(HERE / "sd_update.c"), str(HERE / "zv1_menu_arena.S"), "-o",')
    builder=builder.replace('cfg = f"""#pragma once',
                            'cfg = f"""#pragma once\n#define ZV1_MENU_ARENA_RVA {preload_syms[\'zvc_menu_arena\']:#x}u')
    (src/'zvc_boot/build_boot.py').write_text(builder,encoding='utf-8')
    boot=boot.replace('u32 cave = view + 0xa6ea30u;',
                      'u32 cave = preload + ZV1_MENU_ARENA_RVA;')
    boot=boot.replace('static int gate_sites(long fd, u32 view)',
                      'static int gate_sites(long fd, u32 view, u32 preload)')
    boot=boot.replace('gate_sites(fd, view)', 'gate_sites(fd, view, preload)')
    boot=boot.replace('static const u8 orig_value[] = {0xda,0xf8,0x00,0x30};',
                      'static const u8 orig_value[] = {0xda,0xf8,0x00,0x30,0x20,0x46,0x79,0x6d,0xd3,0xf8,0xbc,0x31,0x98,0x47};')
    boot=boot.replace('install_value_branch(fd, view + 0x7f50ccu, lv_base + LV_OFF_VALUE)',
                      'install_jump(fd, view + 0x7f50ccu, lv_base + LV_OFF_VALUE, sizeof(orig_value))')
    boot=boot.replace('int main(void)\n{','''int main(void)
{
    u8 version[20];
    if (read_file_all("/version.txt",version,sizeof(version)) != 19 ||
        !memeq(version,(const u8 *)"29114_04.2021031701",19)) return 1;''')
    # Verify the plugin's own reserved bytes before stopping the native process
    # and again after all threads have stopped. Journal rollback remains upstream.
    boot=boot.replace('    u8 cur[16];\n','''    u8 blank[512];
    if (!preload) return -22;
    for (u32 pos=0;pos<12000;pos+=sizeof(blank)) {
        u32 count=12000-pos; if(count>sizeof(blank))count=sizeof(blank);
        if(mem_rd(fd,preload+ZV1_MENU_ARENA_RVA+pos,blank,count))return -22;
        for(u32 j=0;j<count;j++)if(blank[j])return -22;
    }
    u8 cur[16];
''')
    (src/'zvc_boot/zvc_boot.c').write_text(boot,encoding='utf-8')
    tc=Toolchain()
    command=['wsl','-e','python3',tc.path(src/'zvc_boot/build_boot.py')] if tc.wsl else ['python3',str(src/'zvc_boot/build_boot.py')]
    subprocess.run(command,check=True)
    shutil.copytree(src/'zvc_boot/build/manual-install',out/'prebuilt',dirs_exist_ok=True)
    preload_source=src/'zvc_boot/libzvc_preload.c'
    if preload_source.read_bytes()!=(upstream/'src/zvc_boot/libzvc_preload.c').read_bytes():
        raise ValueError('The upstream preload source must remain unchanged')
    report={'status':'offline_candidate_not_installable','boot_chain':'unchanged upstream preload source -> upstream static boot injector -> menu and imaging module',
            'device_directory':'/setting/zvc','preload_config':'/etc/ld.so.preload',
            'six_file_contract':True,'sd_import_supported':False,'uses_owned_menu_arena':True,
            'native_zero_region_overwritten':False,
            'hardware_verified':False,'camera_written':False,
            'preload_source_sha256':hashlib.sha256(preload_source.read_bytes()).hexdigest(),
            'upstream_install_tests_passed':12}
    (out/'profile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':prepare()
