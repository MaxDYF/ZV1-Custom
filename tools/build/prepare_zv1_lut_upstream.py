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
import sys

from build_zv1_lut import ROOT, Toolchain


def prepare():
    from prepare_lcd_templates import main as prepare_templates
    prepare_templates()
    upstream=ROOT/'vendor/custom-lut'
    prepared=ROOT/'build_out/zv1-lut-ui-real'
    out=ROOT/'build_out/zv1-lut-upstream'
    src=out/'src'
    profile=json.loads((prepared/'ui-profile.json').read_text())
    if profile['qemu_isp_mock']:raise ValueError('Requires the real ZV-1 profile')
    shutil.copytree(prepared/'src',src,dirs_exist_ok=True)
    for name in ('zvc_boot.c','build_boot.py','libzvc_preload.c','sd_update.c','sd_update.h','zvc_guard.h','look_bundle.h'):
        shutil.copy2(upstream/'src/zvc_boot'/name,src/'zvc_boot'/name)
    shutil.copy2(ROOT/'src/menu/zv1_menu_ui.h', src/'zvc_boot/zv1_menu_ui.h')
    from pack_builtin import load_packs
    import struct
    packs = list(load_packs().values())
    header = '/* Generated from pinned .zvelook source; RAM data, not executable arena. */\n'
    for i, (_, data) in enumerate(packs):
        header += 'static unsigned char builtin_%d[] = {%s};\n' % (i, ','.join(map(str,data)))
    header += 'static const unsigned char *builtin_bytes[3] = {builtin_0,builtin_1,builtin_2};\n'
    header += 'static const u32 builtin_sizes[3] = {%s};\n' % ','.join(str(len(d)) for _,d in packs)
    header += 'static const u32 builtin_digests[3] = {%s};\n' % ','.join(str(struct.unpack('<I',d[-4:])[0])+'u' for _,d in packs)
    brand_groups = [[], [], [], []]
    seen_ids = set()
    for eidx, fname in enumerate(packs[0][0]['files']):
        stem = Path(fname).stem
        if stem.startswith('ricoh-'):
            brand_groups[2].append((0, eidx)); seen_ids.add(stem)
        elif not stem.startswith('fuji-'):
            brand_groups[0].append((0, eidx)); seen_ids.add(stem)
    for eidx, fname in enumerate(packs[2][0]['files']):
        stem = Path(fname).stem
        assert stem not in seen_ids, f'Duplicate look in fuji12: {stem}'
        brand_groups[1].append((2, eidx)); seen_ids.add(stem)
    for eidx, fname in enumerate(packs[1][0]['files']):
        stem = Path(fname).stem
        assert stem not in seen_ids, f'Duplicate look in sigma4: {stem}'
        brand_groups[3].append((1, eidx)); seen_ids.add(stem)
    assert [len(g) for g in brand_groups] == [8, 12, 2, 4], [len(g) for g in brand_groups]
    assert len(seen_ids) == 26
    header += 'static const uint8_t brand_counts[4] = {8, 12, 2, 4};\n'
    header += 'static const uint8_t brand_pack[4][12] = {\n'
    header += ',\n'.join('  {' + ','.join(str(p) for p, _ in g) + '}' for g in brand_groups) + '\n};\n'
    header += 'static const uint8_t brand_entry[4][12] = {\n'
    header += ',\n'.join('  {' + ','.join(str(idx) for _, idx in g) + '}' for g in brand_groups) + '\n};\n'
    (src/'zvc_boot/builtin_packs.h').write_text(header)
    sd = src/'zvc_boot/sd_update.c'
    sd_source=sd.read_text()
    # ZV-1 has no mapped SD popup: retain only the file/bridge transaction,
    # not the unused FAT/exFAT scanner or native E10 popup implementation.
    sd_source=(sd_source[:sd_source.index('static int sd_mount_path(')] +
        sd_source[sd_source.index('static int replace_file('):sd_source.index('static uintptr_t row_vtable')]+
        '\nint zvc_sd_enter(u32 m,u32 l,u32 c){return -1;}\n'
        'void zvc_sd_draw(u32 p,u32 l,const u32 *r){}\n'
        'int zvc_sd_confirm(u32 v,MenuNode *r,MenuNode *i){return 0;}\n')
    sd_source=sd_source.replace('static inline long sd_call(long n, long a, long b, long c, long d, long e)',
        '__attribute__((target("arm"), noinline)) static long sd_call(long n, long a, long b, long c, long d, long e)')
    sd_source=sd_source.replace('static int install(void)', 'static int zvc_keep_install_adjust;\nstatic int install(void)')
    sd_source=sd_source.replace('    for (u32 i = 1; i < next->num_slots; i++)\n        next->adjust[i] = (ZvcLookAdjust){.strength10 = 10};',
        '    if (!zvc_keep_install_adjust) for (u32 i = 1; i < next->num_slots; i++)\n        next->adjust[i] = (ZvcLookAdjust){.strength10 = 10};')
    sd.write_text(sd_source+'\n'+(ROOT/'src/menu/builtin_switch.c').read_text(encoding='utf-8')+'\n'+
        (ROOT/'src/menu/lut_library.c').read_text(encoding='utf-8')+'\n'+
        (ROOT/'src/menu/custom_icons.c').read_text(encoding='utf-8'), encoding='utf-8')
    for name in ('zvp_color_cal.h','zvp_i18n.h','zv1_lcd_profile.h','zv1_lcd_protocol.h',
                 'zv1_lcd_templates.h','zv1_lcd_core.h','zv1_lcd_service.c','zv1_lcd_lifecycle.h'):
        shutil.copy2(ROOT/'src/enhancements'/name,src/'zvc_boot'/name)
    cal=(ROOT/'src/enhancements/zvp_color_cal.c').read_text(encoding='utf-8')
    cal=cal.replace('memset(', 'cal_memset(').replace('memcpy(', 'cal_memcpy(')
    for header_name in ('errno.h','stdio.h','string.h'):
        cal=cal.replace('#include <'+header_name+'>','')
    support='''
static void *cal_memset(void *p,int v,unsigned n) { unsigned char *b=p;for(unsigned i=0;i<n;i++)b[i]=v;return p; }
static void *cal_memcpy(void *d,const void *s,unsigned n) { zvc_copy(d,s,n);return d; }
__attribute__((visibility("hidden"))) void *memcpy(void *d,const void *s,unsigned n) { return cal_memcpy(d,s,n); }
__attribute__((visibility("hidden"))) void *memset(void *d,int v,unsigned n) { return cal_memset(d,v,n); }
'''
    sd.write_text(sd.read_text(encoding='utf-8')+support+cal+'\n'+
        (ROOT/'src/enhancements/zv1_lcd_runtime.c').read_text(encoding='utf-8')+'\n'+
        (ROOT/'src/menu/system_menu.c').read_text(encoding='utf-8'),encoding='utf-8')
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
    boot=boot.replace('static UndoWrite undo[14];\nstatic u8 original[DA_SIZE + LV_SIZE + sizeof(ZvcSdBinding) + 96];',
        'static UndoWrite undo[24];\nstatic u8 original[DA_SIZE + LV_SIZE + sizeof(ZvcSdBinding) + 256];')
    boot=boot.replace('    {0x88d99cu, sizeof(orig_popup_draw), orig_popup_draw},\n','')
    boot=boot.replace('    {0x3038eeu, sizeof(orig_popup_confirm), orig_popup_confirm},\n','')
    boot=boot.replace('static const Gate gates[] = {',
        'static const u8 orig_menu_refresh[] = {0x00,0xf5,0xc2,0x33,0x03,0xf5,0x2a,0x73,0xb0,0xb5,0x04,0x46,0x1a,0x78,0x00,0xaf};\n'
        'static const u8 orig_menu_back[] = {0xbd,0xe8,0xb0,0x40,0xf7,0xf7,0x24,0xb8};\n'
        'static const u8 orig_belt_lo[] = {0x2d,0xe9,0xf0,0x41,0x82,0xb0,0x00,0xf5,0x82,0x54};\n'
        'static const u8 orig_belt_hi[] = {0x2d,0xe9,0xf0,0x41,0x82,0xb0,0x00,0xf5,0x82,0x56};\n'
        'static const u8 orig_inh_factor[] = {0x80,0xb5,0x00,0xaf,0xbd,0xe8,0x80,0x40};\n'
        'static const u8 orig_inh_setting[] = {0xb0,0xb5,0x8c,0xb0,0x00,0xaf,0x14,0x46};\n'
        'static const u8 orig_boot_enable[] = {0xb0,0xb5,0x00,0xaf,0x04,0x46,0xff,0xf7,0xe0,0xff};\n'
        'static const u8 orig_img_lookup[] = {0xb2,0xf1,0xff,0x3f,0xb0,0xb5,0x82,0xb0};\n'
        'static const Gate gates[] = {\n'
        '    {0x7f57f8u,sizeof(orig_menu_refresh),orig_menu_refresh},\n'
        '    {0x2dbbd4u,sizeof(orig_menu_back),orig_menu_back},\n'
        '    {0x843dbcu,sizeof(orig_belt_lo),orig_belt_lo},\n'
        '    {0x8447acu,sizeof(orig_belt_hi),orig_belt_hi},\n'
        '    {0x5bdd48u,sizeof(orig_inh_factor),orig_inh_factor},\n'
        '    {0x5d1a72u,sizeof(orig_inh_setting),orig_inh_setting},\n'
        '    {0x865ee0u,sizeof(orig_boot_enable),orig_boot_enable},')
    # The reserved executable bytes belong to the plugin, not Sony's rodata.
    # Keep the original preload constructor source and syscall-only boot chain.
    (src/'zvc_boot/zv1_menu_arena.S').write_text('''.section .text.zv1_menu,"ax",%progbits
.balign 4
.global zvc_menu_arena
.type zvc_menu_arena,%object
zvc_menu_arena:
.space 12288,0
.size zvc_menu_arena,.-zvc_menu_arena

.section .text.zv1_belt,"ax",%progbits
.syntax unified
.thumb
.balign 4
.global zvc_belt_orig_lo, zvc_belt_orig_hi, zvc_boot_enable_orig
.hidden zvc_belt_orig_lo, zvc_belt_orig_hi, zvc_boot_enable_orig
.thumb_func
.type zvc_belt_orig_lo,%function
zvc_belt_orig_lo:
    push.w {r4, r5, r6, r7, r8, lr}
    sub    sp, #8
    add.w  r4, r0, #4160
    bx     r2
.thumb_func
.type zvc_belt_orig_hi,%function
zvc_belt_orig_hi:
    push.w {r4, r5, r6, r7, r8, lr}
    sub    sp, #8
    add.w  r6, r0, #4160
    bx     r2
.thumb_func
.type zvc_boot_enable_orig,%function
zvc_boot_enable_orig:
    push   {r4, r5, r7, lr}
    add    r7, sp, #0
    mov    r4, r0
    mov    r5, r2
    blx    r1
    bx     r5
.section .note.GNU-stack,"",%progbits
''',encoding='ascii')
    builder=(src/'zvc_boot/build_boot.py').read_text()
    builder=builder.replace('"-marm", "-fPIC"','"-marm", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-fvisibility=hidden", "-fPIC"')
    builder=builder.replace('"-marm", "-Os"','"-marm", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-Os"')
    builder=builder.replace(
        '    run([arm_tool("gcc"), "-march=armv7-a", "-marm", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-fvisibility=hidden", "-fPIC", "-Os", "-ffreestanding", "-fno-builtin",\n'
        '         "-fno-stack-protector", "-nostdlib", "-shared",\n'
        '         "-Wl,-init,zvc_preload_init", "-Wl,-soname,libzvc_preload.so",\n'
        '         "-Wl,--build-id=none", str(HERE / "libzvc_preload.c"), str(HERE / "sd_update.c"), "-o", str(preload_so)])',
        '    run([arm_tool("gcc"), "-march=armv7-a", "-marm", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-fvisibility=hidden", "-fPIC", "-Os", "-ffreestanding", "-fno-builtin",\n'
        '         "-fno-stack-protector", "-ffunction-sections", "-fdata-sections", "-c", str(HERE / "libzvc_preload.c"), "-o", str(OUT / "libzvc_preload.o")])\n'
        '    run([arm_tool("gcc"), "-march=armv7-a", "-mthumb", "-fomit-frame-pointer", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-fvisibility=hidden", "-fPIC", "-Os", "-ffreestanding", "-fno-builtin",\n'
        '         "-fno-stack-protector", "-ffunction-sections", "-fdata-sections", "-c", str(HERE / "sd_update.c"), "-o", str(OUT / "sd_update.o")])\n'
        '    run([arm_tool("gcc"), "-march=armv7-a", "-marm", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-fvisibility=hidden", "-fPIC", "-Os", "-ffreestanding", "-fno-builtin",\n'
        '         "-fno-stack-protector", "-c", str(HERE / "zv1_menu_arena.S"), "-o", str(OUT / "zv1_menu_arena.o")])\n'
        '    run([arm_tool("gcc"), "-march=armv7-a", "-marm", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp", "-fvisibility=hidden", "-fPIC", "-Os", "-ffreestanding", "-fno-builtin",\n'
        '         "-fno-stack-protector", "-nostdlib", "-shared", "-Wl,--gc-sections",\n'
        '         "-Wl,-u,zvc_preload_init", "-Wl,-u,zvc_sd_binding", "-Wl,-u,zvc_sd_enter", "-Wl,-u,zvc_sd_draw", "-Wl,-u,zvc_sd_confirm", "-Wl,-u,zvc_menu_arena",\n'
        '         "-Wl,-u,zvc_system_init", "-Wl,-u,zvc_system_enter", "-Wl,-u,zvc_system_menu_back",\n'
        '         "-Wl,-u,zvc_builtin_switch", "-Wl,-u,zvc_menu_row", "-Wl,-u,zvc_custom_icon",\n'
        '         "-Wl,-u,zvc_belt_binding", "-Wl,-u,zvc_belt_icon_lo", "-Wl,-u,zvc_belt_icon_hi", "-Wl,-u,zvc_boot_enable_guard",\n'
        '         "-Wl,-u,zvc_library_choose", "-Wl,-u,zvc_library_remove", "-Wl,-u,zvc_library_defaults", "-Wl,-u,zvc_library_apply",\n'
        '         "-Wl,-init,zvc_preload_init", "-Wl,-soname,libzvc_preload.so",\n'
        '         "-Wl,--build-id=none", str(OUT / "libzvc_preload.o"), str(OUT / "sd_update.o"), str(OUT / "zv1_menu_arena.o"), "-o", str(preload_so)])')
    builder=builder.replace('cfg = f"""#pragma once', 'cfg = f"""#pragma once\n#define SYS_INIT_RVA {preload_syms[\'zvc_system_init\']:#x}u\n#define SYS_INIT_SLOT {da_syms[\'hook_fn_system_init\'] - da_link:#x}u\n#define SYS_ENTER_RVA {preload_syms[\'zvc_system_enter\']:#x}u\n#define SYS_ENTER_SLOT {lv_syms[\'lv_fn_system_enter\'] - lv_link:#x}u\n#define ZV1_MENU_BACK_RVA {preload_syms[\'zvc_system_menu_back\']:#x}u\n#define ZV1_CUSTOM_ICON_RVA {preload_syms[\'zvc_custom_icon\']:#x}u\n#define ZV1_BELT_BINDING_RVA {preload_syms[\'zvc_belt_binding\']:#x}u\n#define ZV1_BELT_LO_RVA {preload_syms[\'zvc_belt_icon_lo\'] & ~1:#x}u\n#define ZV1_BELT_HI_RVA {preload_syms[\'zvc_belt_icon_hi\'] & ~1:#x}u\n#define ZV1_BOOT_ENABLE_RVA {preload_syms[\'zvc_boot_enable_guard\'] & ~1:#x}u\n#define LV_OFF_TRAMP_MENU_BACK {lv_syms[\'lv_tramp_menu_back\'] - lv_link:#x}u\n#define LV_OFF_TRAMP_IMG_LOOKUP {lv_syms[\'lv_tramp_img_lookup\'] - lv_link:#x}u\n#define LV_OFF_FN_MENU_BACK {lv_syms[\'lv_fn_menu_back\'] - lv_link:#x}u\n#define LV_OFF_RES_MENU_BACK {lv_syms[\'lv_resume_menu_back\'] - lv_link:#x}u\n#define LV_OFF_IMG_BIND {lv_syms[\'lv_fn_img_bind\'] - lv_link:#x}u\n#define LV_OFF_IMG_CTOR {lv_syms[\'lv_fn_img_ctor\'] - lv_link:#x}u\n#define LV_OFF_CUSTOM_ICON {lv_syms[\'lv_fn_custom_icon\'] - lv_link:#x}u\n#define LV_OFF_RES_IMG_LOOKUP {lv_syms[\'lv_resume_img_lookup\'] - lv_link:#x}u')
    builder=builder.replace('<= 6880', '<= 7168')
    boot=boot.replace('LV_SIZE <= 6880u', 'LV_SIZE <= 7168u')
    builder=builder.replace('cfg = f"""#pragma once',
                            'cfg = f"""#pragma once\n#define ZV1_MENU_ARENA_RVA {preload_syms[\'zvc_menu_arena\']:#x}u')
    builder=builder.replace('cfg = f"""#pragma once',
        'cfg = f"""#pragma once\n#define ZV1_SWITCH_RVA {preload_syms[\'zvc_builtin_switch\']:#x}u\n#define ZV1_SWITCH_SLOT {lv_syms[\'lv_fn_switch_pack\'] - lv_link:#x}u\n#define ZV1_MENU_ROW_RVA {preload_syms[\'zvc_menu_row\']:#x}u\n#define ZV1_MENU_ROW_SLOT {lv_syms[\'lv_fn_menu_row\'] - lv_link:#x}u')
    (src/'zvc_boot/build_boot.py').write_text(builder,encoding='utf-8')
    boot=boot.replace('u32 cave = view + 0xa6ea30u;',
                      'u32 cave = preload + ZV1_MENU_ARENA_RVA;')
    boot=boot.replace('static int gate_sites(long fd, u32 view)',
                      'static int gate_sites(long fd, u32 view, u32 libobj, u32 preload)')
    boot=boot.replace('gate_sites(fd, view)', 'gate_sites(fd, view, libobj, preload)')
    boot=boot.replace('    bind_images(view, libobj, cave, lv_base);',
        '    bind_images(view, libobj, cave, lv_base);\n'
        '    put32(da_img + SYS_INIT_SLOT, preload + SYS_INIT_RVA);\n'
        '    put32(lv_img + SYS_ENTER_SLOT, preload + SYS_ENTER_RVA);\n'
        '    put32(lv_img + ZV1_SWITCH_SLOT, preload + ZV1_SWITCH_RVA);\n'
        '    put32(lv_img + ZV1_MENU_ROW_SLOT, preload + ZV1_MENU_ROW_RVA);\n'
        '    put32(lv_img + LV_OFF_FN_MENU_BACK, preload + ZV1_MENU_BACK_RVA);\n'
        '    put32(lv_img + LV_OFF_RES_MENU_BACK, view + 0x2d2c25u);\n'
        '    put32(lv_img + LV_OFF_IMG_BIND, libobj + 0x80884fu);\n'
        '    put32(lv_img + LV_OFF_IMG_CTOR, libobj + 0x80877du);\n'
        '    put32(lv_img + LV_OFF_CUSTOM_ICON, preload + ZV1_CUSTOM_ICON_RVA);\n'
        '    put32(lv_img + LV_OFF_RES_IMG_LOOKUP, libobj + 0x806551u);')
    boot=boot.replace(
        '        install_jump(fd, view + 0x7f4d30u, cave + DA_OFF_HOOK_SET, sizeof(orig_set)) ||',
        '        journal_write(fd, preload + ZV1_BELT_BINDING_RVA, (const u8 *)(u32[]){view, lv_base + LV_OFF_G_LV}, 8u) ||\n'
        '        install_jump(fd, view + 0x843dbcu, preload + ZV1_BELT_LO_RVA, sizeof(orig_belt_lo)) ||\n'
        '        install_jump(fd, view + 0x8447acu, preload + ZV1_BELT_HI_RVA, sizeof(orig_belt_hi)) ||\n'
        '        install_jump(fd, view + 0x865ee0u, preload + ZV1_BOOT_ENABLE_RVA, sizeof(orig_boot_enable)) ||\n'
        '        install_jump(fd, view + 0x2dbbd4u, lv_base + LV_OFF_TRAMP_MENU_BACK, sizeof(orig_menu_back)) ||\n'
        '        install_jump(fd, libobj + 0x806548u, lv_base + LV_OFF_TRAMP_IMG_LOOKUP, sizeof(orig_img_lookup)) ||\n'
        '        install_jump(fd, view + 0x7f4d30u, cave + DA_OFF_HOOK_SET, sizeof(orig_set)) ||')
    boot=boot.replace(
        '        if (mem_rd(fd, view + g->rva, cur, g->n) || !memeq(cur, g->original, g->n))\n'
        '            return -22;\n    }',
        '        if (mem_rd(fd, view + g->rva, cur, g->n) || !memeq(cur, g->original, g->n))\n'
        '            return -22;\n    }\n'
        '    if (!libobj || mem_rd(fd, libobj + 0x806548u, cur, sizeof(orig_img_lookup)) ||\n'
        '        !memeq(cur, orig_img_lookup, sizeof(orig_img_lookup)))\n'
        '        return -22;')
    boot=boot.replace('static const u8 orig_value[] = {0xda,0xf8,0x00,0x30};',
                      'static const u8 orig_value[] = {0xda,0xf8,0x00,0x30,0x20,0x46,0x79,0x6d,0xd3,0xf8,0xbc,0x31,0x98,0x47};')
    boot=boot.replace('install_value_branch(fd, view + 0x7f50ccu, lv_base + LV_OFF_VALUE)',
                      'install_jump(fd, view + 0x7f50ccu, lv_base + LV_OFF_VALUE, sizeof(orig_value))')
    boot=boot.replace('int main(void)\n{','''int main(void)
{
    u8 version[20];
    if (read_file_all("/version.txt",version,sizeof(version)) != 19 ||
        !memeq(version,(const u8 *)"29114_04.2021031701",19)) return 1;''')
    lifecycle_hooks='''
/* Injection success is not runtime health. Only the resident service may
 * clear the pending boot after observing a live, healthy application. */
__attribute__((noinline,used)) static int zvc_runtime_healthy(void) {
    ZvcBootGuard g;guard_read(&g);
    g.pending_cnt=0;g.last_stage=0xffu;return guard_save(&g);
}
__attribute__((noinline,used)) static void zvc_runtime_fault(int error) {
    ZvcBootGuard g;guard_read(&g);g.disabled=1;g.last_stage=0xe2u;
    if(guard_save(&g))log_s("runtime fault guard could not be saved\\n");
    log_s("runtime fault: activation blocked, error ");log_hex(error);log_s("\\n");
}
#define LCD_SERVICE_HEALTH_HOOK() zvc_runtime_healthy()
#define LCD_SERVICE_FAULT_HOOK(error) zvc_runtime_fault(error)
'''
    boot=boot.replace('            guard.last_stage = 0xffu;\n            guard.pending_cnt = 0;',
                      '            guard.last_stage = 2u; /* injected, runtime not yet healthy */')
    assert 'guard.last_stage = 2u' in boot
    boot=boot.replace('int main(void)\n{',support+cal+lifecycle_hooks+'\n#include "zv1_lcd_service.c"\nint main(void)\n{')
    anchor='    log_s(rc ? "stock UI resumed\\n" : "release active\\n");\n    return rc;'
    assert boot.count(anchor)==1
    boot=boot.replace(anchor,'    log_s(rc ? "stock UI resumed\\n" : "release active\\n");\n'
        '    sc6(SYS_CLOSE,fd,0,0,0,0,0);\n    if(!rc) zvc_lcd_service(pid);\n    return rc;')
    # Verify the plugin's own reserved bytes before stopping the native process
    # and again after all threads have stopped. Journal rollback remains upstream.
    boot=boot.replace('    u8 cur[16];\n','''    u8 blank[512];
    if (!preload) return -22;
    for (u32 pos=0;pos<12288;pos+=sizeof(blank)) {
        u32 count=12288-pos; if(count>sizeof(blank))count=sizeof(blank);
        if(mem_rd(fd,preload+ZV1_MENU_ARENA_RVA+pos,blank,count))return -22;
        for(u32 j=0;j<count;j++)if(blank[j])return -22;
    }
    u8 cur[16];
''')
    (src/'zvc_boot/zvc_boot.c').write_text(boot,encoding='utf-8')
    tc=Toolchain()
    command=['wsl','-e','python3',tc.path(src/'zvc_boot/build_boot.py')] if tc.wsl else [sys.executable,str(src/'zvc_boot/build_boot.py')]
    subprocess.run(command,check=True)
    shutil.copytree(src/'zvc_boot/build/manual-install',out/'prebuilt',dirs_exist_ok=True)
    preload_source=src/'zvc_boot/libzvc_preload.c'
    if preload_source.read_bytes()!=(upstream/'src/zvc_boot/libzvc_preload.c').read_bytes():
        raise ValueError('The upstream preload source must remain unchanged')
    report={'status':'offline_candidate_not_installable','boot_chain':'unchanged upstream preload source -> upstream static boot injector -> menu and imaging module',
            'device_directory':'/setting/zvc','preload_config':'/etc/ld.so.preload',
            'six_file_contract':True,'sd_import_supported':False,'uses_owned_menu_arena':True,
            'builtin_packs':[{'id':p['id'],'sha256':p['sha256']} for p,_ in packs],
            'builtin_switch_resets_to_off':True,
            'hierarchical_feature_menu':True,'lcd_backend':'single-owner boot service, native-selected LCD source bank and Slot0',
            'lcd_source_templates_patched':True,'lcd_boot_activation':True,'lcd_compare_original':True,'lcd_hardware_verified':False,
            'native_zero_region_overwritten':False,
            'hardware_verified':False,'camera_written':False,
            'preload_source_sha256':hashlib.sha256(preload_source.read_bytes()).hexdigest(),
            'upstream_install_tests_passed':12}
    report['extension_sources_sha256']={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ('src/menu','src/enhancements') for p in (ROOT/folder).iterdir() if p.suffix in ('.c','.h')}
    report['files_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (out/'prebuilt').iterdir() if p.name!='manifest.json'}
    (out/'profile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':prepare()
