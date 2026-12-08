"""Host tests for portable GPL enhancement logic; never opens a camera."""
from pathlib import Path
import os
import subprocess
import hashlib
import json
from build_zv1_lut import ROOT, Toolchain

def main():
    out = ROOT / 'build_out/enhancements'
    out.mkdir(parents=True, exist_ok=True)
    report=out/'lcd-runtime-tests.json'
    report.write_text(json.dumps({'status':'running'})+'\n')
    tc = Toolchain()
    host_cc = tc.host_gcc()
    exe = '.exe' if (os.name == 'nt' and not tc.wsl) else ''
    args = [host_cc, '-std=c11', '-Wall', '-Wextra', '-Werror',
            '-I' + tc.path(ROOT / 'src/enhancements'),
            *[tc.path(ROOT / p) for p in ('tools/build/test_enhancement_logic.c',
              'src/enhancements/zvp_color_cal.c', 'src/enhancements/zvp_menu_touch.c')],
            '-o', tc.path(out / f'logic-test{exe}')]
    subprocess.run((['wsl', '-e'] if tc.wsl else []) + args, check=True)
    subprocess.run((['wsl', '-e'] if tc.wsl else []) + [tc.path(out / f'logic-test{exe}')], check=True)
    firmware=ROOT/'firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/av-cam.bin'
    assert hashlib.sha256(firmware.read_bytes()).hexdigest()=='48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa'
    args=[host_cc,'-std=c11','-Wall','-Wextra','-Wno-sign-compare','-Werror',
          '-I'+tc.path(ROOT/'src/enhancements'),tc.path(ROOT/'tools/build/test_lcd_runtime.c'),
          tc.path(ROOT/'src/enhancements/zvp_color_cal.c'),'-o',tc.path(out/f'lcd-runtime-test{exe}')]
    subprocess.run((['wsl','-e'] if tc.wsl else [])+args,check=True)
    subprocess.run((['wsl','-e'] if tc.wsl else [])+[tc.path(out/f'lcd-runtime-test{exe}'),tc.path(firmware)],check=True)
    sources=['src/enhancements/zv1_lcd_lifecycle.h','src/enhancements/zv1_lcd_runtime.c','src/enhancements/zv1_lcd_profile.h',
             'src/enhancements/zv1_lcd_core.h','src/enhancements/zv1_lcd_protocol.h',
             'src/enhancements/zv1_lcd_templates.h','src/enhancements/zv1_lcd_service.c',
             'src/enhancements/zvp_color_cal.c','src/enhancements/zvp_color_cal.h','tools/build/test_lcd_runtime.c']
    report.write_text(json.dumps({'status':'lcd_runtime_tests_passed','hardware_verified':False,
        'boot_service_and_rpc':True,'template_banks_and_mode_copies':True,'compare_restore_and_failure_rollback':True,
        'sources_sha256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in sources}},indent=2)+'\n')

if __name__ == '__main__':
    main()
