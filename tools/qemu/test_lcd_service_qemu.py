"""Run LCD service/client/core ARM lifecycle tests plus LUT and Sony loader gates."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/build'))
from build_zv1_lut import Toolchain

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--qemu',type=Path,required=True);p.add_argument('--kernel',type=Path,required=True)
    p.add_argument('--qemu-bin-dir',type=Path);a=p.parse_args()
    out=ROOT/'build_out/lcd-service-qemu';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').write_text('{"status":"running"}\n')
    tc=Toolchain();binary=out/'lcd-service-test.elf'
    cal=(ROOT/'src/enhancements/zvp_color_cal.c').read_text()
    for header in ('errno.h','stdio.h','string.h'):cal=cal.replace('#include <'+header+'>','')
    cal='#include "zvp_color_cal.h"\nvoid *memcpy(void *,const void *,size_t);\nvoid *memset(void *,int,size_t);\n'+cal
    (out/'cal_math.c').write_text(cal)
    tc.run('gcc','-march=armv7-a','-marm','-mfpu=vfpv3-d16','-mfloat-abi=softfp','-Os',
      '-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-static',
      '-DLCD_QEMU_TEST','-Wl,--build-id=none','-Wl,-e,_start','-Wl,-Ttext=0x100000',
      '-I',tc.path(ROOT/'src/enhancements'),tc.path(ROOT/'tools/build/test_lcd_runtime.c'),
      tc.path(out/'cal_math.c'),'-lgcc','-o',tc.path(binary))
    cmd=[sys.executable,str(ROOT/'tools/qemu/test_lut_library_qemu.py'),'--qemu',str(a.qemu),
         '--kernel',str(a.kernel),'--lcd-probe',str(binary)]
    if a.qemu_bin_dir:cmd+=['--qemu-bin-dir',str(a.qemu_bin_dir)]
    run=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    (out/'run.log').write_text(run.stdout+run.stderr)
    serial=(ROOT/'build_out/zv1-lut-upstream/loader-qemu/serial.log').read_bytes()
    if run.returncode or b'LCD_QEMU_PASS' not in serial:raise RuntimeError(run.stdout+run.stderr)
    paths=['src/enhancements/'+n for n in ('zv1_lcd_service.c','zv1_lcd_lifecycle.h','zv1_lcd_runtime.c','zv1_lcd_core.h','zv1_lcd_protocol.h','zv1_lcd_templates.h','zv1_lcd_profile.h','zvp_color_cal.c','zvp_color_cal.h')]
    paths+=['tools/build/test_lcd_runtime.c','tools/build/lcd_test_libc.h','tools/qemu/test_lcd_service_qemu.py']
    report={'status':'lcd_service_arm_qemu_passed','camera_access':False,'hardware_verified':False,
      'system_services_and_ram_mocked':True,'elf_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),
      'sources_sha256':{s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in paths},
      'boot_sha256':hashlib.sha256((ROOT/'build_out/zv1-lut-upstream/prebuilt/zvc_boot.elf').read_bytes()).hexdigest(),
      'checks':['startup activation without opening menu','source-template mode copies','transient original compare',
                'preset persistence','RAM/config rollback','bank selection','output-slot isolation','timeout reconciliation','poison gate']}
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
