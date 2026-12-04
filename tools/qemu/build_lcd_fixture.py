"""Build an explicitly QEMU-only VPH RAM initializer; never part of install set."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/build'))
from build_zv1_lut import Toolchain,CFLAGS

SOURCE=r'''
#include <stdint.h>
#include "zv1_lcd_profile.h"
#include "zv1_lcd_templates.h"
void *memcpy(void *d,const void *s,unsigned n){uint8_t *a=d;const uint8_t *b=s;while(n--)*a++=*b++;return d;}
static long call(long n,long a,long b,long c){
 register long r0 __asm__("r0")=a,r1 __asm__("r1")=b,r2 __asm__("r2")=c,r7 __asm__("r7")=n;
 __asm__ volatile("svc 0":"+r"(r0):"r"(r1),"r"(r2),"r"(r7):"memory","cc");return r0;
}
static int put(long fd,uint32_t a,const void *p,unsigned n){return call(19,fd,a,0)==a && call(4,fd,(long)p,n)==n?0:1;}
static int setup(void){
 long fd=call(5,(long)"/dev/mem",2,0);if(fd<0)return 1;
 for(unsigned i=0;i<sizeof(lcd_code_gates)/sizeof(*lcd_code_gates);i++)if(put(fd,lcd_code_gates[i].address,lcd_code_gates[i].bytes,16))return 2;
 uint32_t zero=0;uint8_t one=1;
 if(put(fd,LCD_PANEL,&zero,4)||put(fd,LCD_ACTIVE,&zero,4)||put(fd,LCD_VARIANT_FLAG,&zero,1)||
    put(fd,LCD_VARIANT_FALLBACK,&zero,1)||put(fd,LCD_OVERRIDE,&zero,1)||
    put(fd,LCD_ENABLE,&one,1)||put(fd,LCD_SUB_ENABLE,&one,1))return 3;
 uint16_t matrix[9]={512,0,0,0,512,0,0,0,512},curve[33];
 for(unsigned i=0;i<17;i++){
   uint32_t m=i==16?LCD_MATRIX:lcd_sources[i].matrix,l=i==16?LCD_LUT:lcd_sources[i].lut;
   for(unsigned j=0;j<33;j++)curve[j]=j*(50+(i==16?0:i%12));
   if(put(fd,m,matrix,18))return 4;
   for(unsigned c=0;c<3;c++)if(put(fd,l+c*80,curve,66))return 5;
 }
 call(6,fd,0,0);return 0;
}
__attribute__((noreturn)) void _start(void){int rc=setup();call(1,rc,0,0);for(;;){}}
'''
def main():
    out=ROOT/'build_out/lcd-service-qemu';out.mkdir(parents=True,exist_ok=True)
    source=out/'qemu-only-vph-fixture.c';source.write_text(SOURCE)
    tc=Toolchain();target=out/'qemu-only-vph-fixture.elf'
    tc.run('gcc',*CFLAGS,'-nostdlib','-static','-Wl,--build-id=none','-Wl,-e,_start',
      '-I',tc.path(ROOT/'src/enhancements'),tc.path(source),'-lgcc','-o',tc.path(target))
    print(target)
if __name__=='__main__':main()
