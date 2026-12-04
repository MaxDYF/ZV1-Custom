"""Run actual ARM catalog hooks inside the Sony Linux QEMU guest.

This is a kernel-logic regression with allocation/capability shims, not an ISP
or hardware test. Native Sony loader and native UI QEMU checks remain separate.
"""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
import sys
import zlib
import argparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/build'))
from build_zv1_lut import CFLAGS, Toolchain
from pack_builtin import load_packs

SOURCE = r'''
#include "kernel_test.c"
#include "library_qemu_data.h"
static GridRow banks[8][ZVC_VISIBLE_LOOKS];
static unsigned allocated;
static void *allocate_bank(unsigned long n) {
    return n<=sizeof(banks[0]) && allocated<8 ? banks[allocated++] : 0;
}
static uint32_t le32(const uint8_t *p) {
    return p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}
static int equal(const void *a,const void *b,unsigned n) {
    const uint8_t *x=a,*y=b;
    for(unsigned i=0;i<n;i++)if(x[i]!=y[i])return 0;
    return 1;
}
static void decode(ZvcLookSlotPacket *p,const uint8_t *e,unsigned slot) {
    p->slot_idx=slot;p->grid_enabled=le32(e+100);p->pad0=0;
    memcpy(p->matrix,e+112,sizeof(p->matrix));memcpy(p->coef,e+132,sizeof(p->coef));
    memcpy(p->gamma96,e+148,sizeof(p->gamma96));memcpy(p->grid1620,e+532,sizeof(p->grid1620));
}
static int publish_hot(const uint8_t *raw,unsigned size,uint32_t before) {
    int rc=zvc_write_hook(ZVC_FD_CATALOG,(void *)before,ZVC_CATALOG_HOT_BEGIN+18);
    if(rc)return rc;
    static ZvcLookSlotPacket p;
    for(unsigned i=0;i<18 && !rc;i++) {
        decode(&p,raw+20+i*2156,i);
        rc=zvc_write_hook(ZVC_FD_LOAD,&p,sizeof(p));
    }
    if(!rc)rc=zvc_write_hook(ZVC_FD_CATALOG,(void *)(10u<<24),ZVC_CATALOG_HOT_SELECT);
    if(!rc)rc=zvc_write_hook(ZVC_FD_CATALOG,(void *)le32(raw+size-4),ZVC_CATALOG_HOT_COMMIT);
    if(rc)zvc_write_hook(ZVC_FD_CATALOG,0,ZVC_CATALOG_HOT_ABORT);
    return rc;
}
static int regression(void) {
    test_setup();fn_vmalloc=allocate_bank;
    CHECK(zvc_write_hook(ZVC_FD_CATALOG,0,18)==0);
    static ZvcLookSlotPacket p;
    for(unsigned i=0;i<18;i++) {
        decode(&p,original+20+i*2156,i);
        CHECK(zvc_write_hook(ZVC_FD_LOAD,&p,sizeof(p))==0);
    }
    uint32_t original_crc=le32(original+sizeof(original)-4);
    uint32_t mixed_crc=le32(mixed+sizeof(mixed)-4);
    CHECK(zvc_write_hook(ZVC_FD_CATALOG,(void *)original_crc,ZVC_CATALOG_COMMIT)==0);
    CHECK(publish_hot(mixed,sizeof(mixed),original_crc)==0);
    CHECK(catalog_count==18 && test_selected()==0);
    for(unsigned i=0;i<18;i++) {
        decode(&p,mixed+20+i*2156,i);
        CHECK(equal(catalog[i].matrix,p.matrix,sizeof(p.matrix)));
        CHECK(equal(catalog[i].gamma96,p.gamma96,sizeof(p.gamma96)));
    }
    static ZvcLookSlotPacket prior[18];memcpy(prior,catalog,sizeof(prior));
    CHECK(publish_hot(original,sizeof(original),mixed_crc^1)==-22);
    CHECK(equal(prior,catalog,sizeof(prior)));
    CHECK(zvc_write_hook(ZVC_FD_CATALOG,(void *)mixed_crc,ZVC_CATALOG_HOT_BEGIN+18)==0);
    decode(&p,original+20,18); /* Reject out-of-range destination. */
    CHECK(zvc_write_hook(ZVC_FD_LOAD,&p,sizeof(p))==-22);
    CHECK(zvc_write_hook(ZVC_FD_CATALOG,0,ZVC_CATALOG_HOT_ABORT)==0);
    CHECK(equal(prior,catalog,sizeof(prior)));
    hot_grid_banks=8;
    CHECK(publish_hot(original,sizeof(original),mixed_crc)==-28);
    CHECK(equal(prior,catalog,sizeof(prior)) && test_selected()==0);
    return 0;
}
static long call(long n,long a,long b,long c) {
    register long r0 __asm__("r0")=a,r1 __asm__("r1")=b,r2 __asm__("r2")=c,r7 __asm__("r7")=n;
    __asm__ volatile("svc 0":"+r"(r0):"r"(r1),"r"(r2),"r"(r7):"memory","cc");return r0;
}
__attribute__((noreturn)) void _start(void) {
    int result=regression();
    if(!result)call(4,1,(long)"QEMU_LIBRARY_HOT_OK\n",20);
    else {
        char message[]="QEMU_LIBRARY_FAIL 00000000\n";
        for(unsigned i=0;i<8;i++)message[18+i]="0123456789abcdef"[((unsigned)result>>(28-i*4))&15];
        call(4,1,(long)message,sizeof(message)-1);
    }
    call(1,result?1:0,0,0);for(;;){}
}
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qemu',type=Path,required=True)
    parser.add_argument('--kernel',type=Path,required=True)
    parser.add_argument('--qemu-bin-dir',type=Path)
    parser.add_argument('--lcd-probe',type=Path)
    args=parser.parse_args()
    directory = ROOT/'build_out/zv1-lut'
    out = ROOT/'build_out/lut-library-qemu'
    out.mkdir(parents=True, exist_ok=True)
    (out/'result.json').write_text('{"status":"running"}\n')
    packs = list(load_packs().values())
    original = packs[0][1]
    mixed = bytearray(original)
    for dest,group,index in ((0,1,0),(17,2,8)):
        mixed[20+dest*2156:20+(dest+1)*2156] = packs[group][1][20+index*2156:20+(index+1)*2156]
    mixed[-4:] = struct.pack('<I', zlib.crc32(mixed[:-4]))
    data = ''.join('static const uint8_t %s[]={%s};\n' % (name,','.join(map(str,raw)))
                   for name,raw in (('original',original),('mixed',mixed)))
    (out/'library_qemu_data.h').write_text(data)
    source = out/'library_qemu.c'
    source.write_text(SOURCE)
    binary = out/'library_qemu.elf'
    tc = Toolchain()
    tc.run('gcc', *CFLAGS, '-Wno-unused-parameter', '-nostdlib', '-static', '-Wl,--build-id=none', '-Wl,-e,_start', '-Wl,-Ttext=0x100000',
           '-I',tc.path(directory),tc.path(source),tc.path(directory/'stub_fl4.c'),'-o',tc.path(binary))
    command = [sys.executable,str(ROOT/'tools/qemu/test_zv1_lut_loader_qemu.py'),
               '--qemu',str(args.qemu),'--kernel',str(args.kernel),'--library-probe',str(binary)]
    if args.qemu_bin_dir:command+=['--qemu-bin-dir',str(args.qemu_bin_dir)]
    if args.lcd_probe:command+=['--lcd-probe',str(args.lcd_probe)]
    run = subprocess.run(command, capture_output=True, text=True, timeout=90)
    (out/'stdout.txt').write_text(run.stdout)
    (out/'stderr.txt').write_text(run.stderr)
    serial=(ROOT/'build_out/zv1-lut-upstream/loader-qemu/serial.log').read_text(errors='replace')
    if run.returncode or 'QEMU_LIBRARY_HOT_OK' not in serial:
        raise RuntimeError(f'QEMU catalog test failed ({run.returncode}): {run.stdout} {run.stderr}')
    sources = [directory/name for name in ('module_fl4.c','stub_fl4.c','dyn_look.h','kernel_test.c')]
    result = dict(status='qemu_arm_mixed_catalog_passed', qemu_exit_code=run.returncode,
                  artifact_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                  source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                  module_sha256=hashlib.sha256((ROOT/'build_out/zv1-lut-upstream/prebuilt/zvc_fl4.ko').read_bytes()).hexdigest(),
                  test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  checks=['original18 cold load','Sigma/Fuji mixed 18-slot hot commit','native catalog matrix/gamma',
                          'stale CRC refusal','invalid slot abort','eight-bank limit preserves prior catalog'],
                  kernel_services_mocked=True, physical_isp_verified=False, camera_access=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
