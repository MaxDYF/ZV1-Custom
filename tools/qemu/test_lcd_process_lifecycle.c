/* SPDX-License-Identifier: GPL-3.0-only
 * QEMU ONLY: executes the production service with real Linux processes/files
 * and /dev/mem containing a synthetic VPH fixture. Never install on a camera.
 * Regression tests for termination, retained RAM, pause, and recovery faults.
 * Not a Sony power cycle or real ISP test.
 */
#include <stdint.h>
#include "lcd_test_libc.h"
typedef uint32_t u32; typedef uint8_t u8;
static volatile unsigned *writes;
static int monitored_pid;
static long sc6(long n,long a,long b,long c,long d,long e,long f) {
    register long r0 __asm__("r0")=a,r1 __asm__("r1")=b,r2 __asm__("r2")=c;
    register long r3 __asm__("r3")=d,r4 __asm__("r4")=e,r5 __asm__("r5")=f,r7 __asm__("r7")=n;
    __asm__ volatile("svc 0":"+r"(r0):"r"(r1),"r"(r2),"r"(r3),"r"(r4),"r"(r5),"r"(r7):"memory","cc");return r0;
}
#define SC(n,a,b,c) sc6(n,(long)(a),(long)(b),(long)(c),0,0,0)
static long pread64_(long fd,void *p,u32 n,u32 a) {
    return SC(19,fd,a,0)==a?SC(3,fd,p,n):-5;
}
static long pwrite64_(long fd,const void *p,u32 n,u32 a) {
    if(writes)(*writes)++;
    long rc=SC(19,fd,a,0)==a?SC(4,fd,p,n):-5;
    if(writes && writes[3] && *writes==writes[3])SC(37,SC(20,0,0,0),9,0);
    if(writes && writes[4] && *writes==writes[4]){writes[4]=0;SC(37,monitored_pid,19,0);}
    if(writes && writes[5] && *writes==writes[5]){writes[5]=0;SC(37,SC(20,0,0,0),15,0);}
    return rc;
}
static int read_file_all(const char *p,u8 *out,u32 cap) {
    long fd=SC(5,p,0,0);if(fd<0)return fd;
    long n=SC(3,fd,out,cap);SC(6,fd,0,0);return n;
}
static int file_exists(const char *p) {long fd=SC(5,p,0,0);if(fd<0)return 0;SC(6,fd,0,0);return 1;}
static int str_contains(const char *s,u32 n,const char *q) {
    unsigned m=strlen(q);for(unsigned i=0;i+m<=n;i++)if(!memcmp(s+i,q,m))return 1;return 0;
}
static void log_s(const char *s){SC(4,1,s,strlen(s));}
static void log_hex(u32 n){char s[9];for(unsigned i=0;i<8;i++)s[i]="0123456789abcdef"[(n>>(28-4*i))&15];s[8]=0;log_s(s);}
static void msleep(unsigned n){long ts[2]={n/1000,(n%1000)*1000000};SC(162,ts,0,0);}
static int test_health(void){writes[1]++;return 0;}
static void test_fault(int error){(void)error;writes[2]++;}
#define LCD_SERVICE_HEALTH_HOOK() test_health()
#define LCD_SERVICE_FAULT_HOOK(error) test_fault(error)
#include "zv1_lcd_service.c"
static LcdPayload factory[17];
static int im_pid;
static void put(u32 a,const void *p,unsigned n) {assert(pwrite64_(lcd_memfd,p,n,a)==(long)n);}
static void fixture(void) {
    SC(10,"/setting/zvc/zvc.disable",0,0);
    SC(10,LCD_JOURNAL,0,0);
    SC(10,"/setting/zvc/runtime.guard",0,0); /* The fixture explicitly resets VPH RAM. */
    for(unsigned i=0;i<sizeof(lcd_code_gates)/sizeof(*lcd_code_gates);i++)put(lcd_code_gates[i].address,lcd_code_gates[i].bytes,16);
    u32 zero=0;u8 one=1;
    put(LCD_PANEL,&zero,4);put(LCD_ACTIVE,&zero,4);put(LCD_OVERRIDE,&zero,1);
    put(LCD_VARIANT_FLAG,&zero,1);put(LCD_VARIANT_VALUE,&zero,1);put(LCD_VARIANT_FALLBACK,&zero,1);
    put(LCD_SUB_ENABLE,&one,1);
    for(unsigned i=0;i<17;i++) {
        LcdPayload *p=&factory[i];lcd_zero(p,sizeof(*p));p->mtx_a[0]=p->mtx_a[4]=p->mtx_a[8]=512;
        for(unsigned c=0;c<3;c++)for(unsigned j=0;j<33;j++)p->lut_ch[c][j]=j*(50+(i==16?0:i%12));
        assert(!lcd_payload_at(i==16?65:i,p,1));
    }
    LcdConfig cfg=lcd_default();cfg.enabled=1;cfg.preset=1;
    cfg.params.vals[0]=6;cfg.params.vals[1]=2;cfg.params.vals[3]=2;cfg.crc=zvp_cal_crc32(&cfg,sizeof(cfg)-4);
    assert(!lcd_swrite(LCD_CONFIG_PATH,LCD_CONFIG_PATH ".new","/setting/zvc",&cfg,sizeof(cfg)));
    lcd_zero(&lcd_engine,sizeof(lcd_engine));SC(10,LCD_STATUS_PATH,0,0);*writes=writes[1]=writes[2]=writes[3]=writes[4]=writes[5]=0;
}
static int spawn_service(void) {
    int child=SC(2,0,0,0);assert(child>=0);
    if(!child){zvc_lcd_service(im_pid);SC(1,0,0,0);for(;;){}}
    return child;
}
static LcdStatus status(void) {
    LcdStatus s;assert(lcd_sread(LCD_STATUS_PATH,&s,sizeof(s))==sizeof(s));
    assert(s.crc==zvp_cal_crc32(&s,sizeof(s)-4));return s;
}
static void wait_ready(void) {
    for(unsigned i=0;i<120;i++){LcdStatus s;if(lcd_sread(LCD_STATUS_PATH,&s,sizeof(s))==sizeof(s) && s.ready && s.crc==zvp_cal_crc32(&s,sizeof(s)-4))return;msleep(50);}
    assert(0);
}
static unsigned changed(void) {
    unsigned count=0;for(unsigned i=0;i<17;i++){LcdPayload p;assert(!lcd_payload_at(i==16?65:i,&p,0));if(!lcd_equal(&p,&factory[i],sizeof(p)))count++;}return count;
}
static void correct_calibration(void) {
    LcdConfig cfg;assert(!lcd_read_config(&cfg));
    for(unsigned i=0;i<17;i++) {
        LcdPayload got,want;assert(!lcd_payload_at(i==16?65:i,&got,0));
        zvp_cal_build_payload(&factory[i],&cfg.params,&want);assert(lcd_equal(&got,&want,sizeof(got)));
    }
}
static int reap(int child) {int status=0;assert(SC(114,child,&status,0)==child);return status;}
static void graceful(int child) {
    long fd=SC(5,"/setting/zvc/zvc.disable",0x41,0600);assert(fd>=0);SC(6,fd,0,0);assert(reap(child)==0);
}
int main(void) {
    writes=(void *)sc6(192,0,4096,3,0x21,-1,0);assert((long)writes>0);
    lcd_memfd=SC(5,"/dev/mem",2,0);assert(lcd_memfd>=0);
    im_pid=SC(2,0,0,0);assert(im_pid>=0);
    if(!im_pid){for(;;)SC(29,0,0,0);}
    monitored_pid=im_pid;
    const LcdSocketAddress endpoint=LCD_SERVICE_ADDRESS;
    long held=SC(281,1,0x80002,0),other=SC(281,1,0x80002,0);assert(held>=0 && other>=0);
    assert(!SC(282,held,&endpoint,sizeof(endpoint)));
    assert(SC(282,other,&endpoint,sizeof(endpoint))==-98);
    assert(!SC(52,LCD_RPC_ROOT,0,0));
    assert(!sc6(21,(long)"none",(long)LCD_RPC_ROOT,(long)"tmpfs",0,(long)"size=1024k",0));
    assert(SC(282,other,&endpoint,sizeof(endpoint))==-98);
    SC(6,held,0,0);assert(!SC(282,other,&endpoint,sizeof(endpoint)));SC(6,other,0,0);
    puts("LIFECYCLE_SOCKET_OWNERSHIP_SURVIVES_UNMOUNT");
    fixture();int child=spawn_service();wait_ready();assert(changed()==17);
    assert(!writes[1]);msleep(5500);assert(writes[1]==1);
    puts("LIFECYCLE_HEALTH_CONFIRMED_AFTER_LIVE_WINDOW");
    graceful(child);assert(changed()==0);assert(status().pid==0);
    puts("LIFECYCLE_GRACEFUL_RESTORE_ALL_17");

    fixture();child=spawn_service();wait_ready();assert(changed()==17);
    assert(!SC(37,child,15,0));assert(reap(child)==0);assert(changed()==0);
    puts("LIFECYCLE_SIGTERM_RESTORES_ALL_17");
    assert(!SC(10,LCD_JOURNAL,0,0)); /* Clean exit permits fresh factory capture. */
    SC(10,LCD_STATUS_PATH,0,0);child=spawn_service();wait_ready();correct_calibration();
    puts("LIFECYCLE_RESTART_AFTER_SIGTERM_OK");
    graceful(child);

    fixture();child=spawn_service();wait_ready();
    int duplicate=spawn_service();msleep(600);assert(status().pid==(unsigned)child);correct_calibration();
    assert(!SC(37,duplicate,15,0));assert(reap(duplicate)==0);assert(status().pid==(unsigned)child);
    puts("LIFECYCLE_DUPLICATE_SERVICE_NO_WRITES_OR_STATUS_TAKEOVER");
    assert(!SC(37,child,9,0));assert((reap(child)&127)==9);assert(changed()==17);
    SC(10,LCD_STATUS_PATH,0,0);child=spawn_service();wait_ready();correct_calibration();
    puts("LIFECYCLE_SIGKILL_RETAINED_RAM_RECOVERED_NO_COMPOUNDING");
    graceful(child);

    fixture();child=spawn_service();wait_ready();
    assert(!SC(37,child,9,0));assert((reap(child)&127)==9);
    /* Native panel/mode changed while the service was gone. Slot0 is copied
     * from a previously unowned but verifiably factory source bank. */
    for(unsigned j=16;j<32;j++) {
        LcdPayload fresh;lcd_zero(&fresh,sizeof(fresh));fresh.mtx_a[0]=fresh.mtx_a[4]=fresh.mtx_a[8]=512;
        for(unsigned c=0;c<3;c++)for(unsigned k=0;k<33;k++)fresh.lut_ch[c][k]=k*(50+j%12);
        assert(!lcd_payload_at(j,&fresh,1));if(j==16)factory[16]=fresh;
    }
    u8 bank1=1;put(LCD_VARIANT_FALLBACK,&bank1,1);assert(!lcd_payload_at(65,&factory[16],1));
    SC(10,LCD_STATUS_PATH,0,0);child=spawn_service();wait_ready();correct_calibration();
    assert(status().sources==32);
    puts("LIFECYCLE_RESTART_AFTER_NATIVE_BANK_CHANGE_RECOVERED");graceful(child);

    fixture();LcdConfig curve_only=lcd_default();curve_only.enabled=1;
    curve_only.params.vals[3]=12;curve_only.params.vals[4]=3;curve_only.crc=zvp_cal_crc32(&curve_only,sizeof(curve_only)-4);
    assert(!lcd_swrite(LCD_CONFIG_PATH,LCD_CONFIG_PATH ".new","/setting/zvc",&curve_only,sizeof(curve_only)));
    child=spawn_service();wait_ready();correct_calibration();assert(!SC(37,child,9,0));assert((reap(child)&127)==9);
    assert(!SC(10,LCD_JOURNAL,0,0));SC(10,LCD_STATUS_PATH,0,0);*writes=0;
    child=spawn_service();msleep(800);assert(status().error==-117 && !status().ready && !*writes);
    puts("LIFECYCLE_LOST_JOURNAL_CURVE_ONLY_REFUSES_RECAPTURE");graceful(child);

    const unsigned kill_points[]={1,2,3,4,5,16,32,64,65,66,67,68,69,70};
    for(unsigned i=0;i<sizeof(kill_points)/sizeof(*kill_points);i++) {
        fixture();writes[3]=kill_points[i];child=spawn_service();assert((reap(child)&127)==9);writes[3]=0;
        SC(10,LCD_STATUS_PATH,0,0);child=spawn_service();wait_ready();correct_calibration();graceful(child);
    }
    puts("LIFECYCLE_SIGKILL_14_WRITE_BOUNDARIES_RECOVERED");
    const unsigned term_points[]={1,3,68,70};
    for(unsigned i=0;i<4;i++) {
        fixture();writes[5]=term_points[i];child=spawn_service();assert(reap(child)==0);assert(changed()==0);
    }
    puts("LIFECYCLE_SIGTERM_4_WRITE_BOUNDARIES_RESTORED");

    fixture();writes[4]=3;child=spawn_service();int interrupted=0;
    assert(SC(114,im_pid,&interrupted,2)==im_pid && (interrupted&255)==127);
    msleep(800);assert(*writes==3);assert(!SC(37,im_pid,18,0));wait_ready();correct_calibration();
    puts("LIFECYCLE_PAUSE_MID_PAYLOAD_RECOVERED");graceful(child);

    fixture();writes[4]=3;child=spawn_service();
    assert(SC(114,im_pid,&interrupted,2)==im_pid);msleep(500);
    assert(!SC(10,LCD_JOURNAL,0,0));assert(!SC(37,im_pid,18,0));wait_ready();correct_calibration();
    puts("LIFECYCLE_JOURNAL_LOST_DURING_PAUSE_USES_SAME_PROCESS_INTENT");graceful(child);

    fixture();child=spawn_service();wait_ready();
    assert(!SC(37,im_pid,19,0));int stopped=0;assert(SC(114,im_pid,&stopped,2)==im_pid);assert((stopped&255)==127);
    msleep(500);
    u8 zero=0;put(LCD_ENABLE,&zero,1);put(LCD_SUB_ENABLE,&zero,1);
    for(unsigned i=0;i<17;i++)assert(!lcd_payload_at(i==16?65:i,&factory[i],1));
    *writes=0;msleep(1600);assert(*writes==0 && changed()==0);
    puts("LIFECYCLE_PAUSED_IM_ZERO_RAM_WRITES");
    assert(!SC(37,im_pid,18,0));wait_ready();correct_calibration();
    puts("LIFECYCLE_RESUMED_IM_REAPPLIES_CORRECTLY");
    graceful(child);assert(changed()==0);

    fixture();child=spawn_service();wait_ready();
    assert(!SC(37,im_pid,19,0));assert(SC(114,im_pid,&stopped,2)==im_pid);msleep(500);
    *writes=0;assert(!SC(37,child,15,0));assert(reap(child)==0);assert(!*writes);
    assert(!SC(37,im_pid,18,0));SC(10,LCD_STATUS_PATH,0,0);child=spawn_service();wait_ready();correct_calibration();
    puts("LIFECYCLE_TERMINATION_DURING_PAUSE_DEFERS_AND_RECOVERS");
    graceful(child);

    fixture();child=spawn_service();wait_ready();graceful(child);
    SC(10,"/setting/zvc/zvc.disable",0,0);SC(10,LCD_STATUS_PATH,0,0);
    long fd=SC(5,LCD_JOURNAL,2,0);assert(fd>=0);u32 wrong=0;assert(SC(4,fd,&wrong,4)==4);SC(6,fd,0,0);
    *writes=0;child=spawn_service();msleep(800);
    assert(status().error==-117 && !status().ready && !*writes && writes[2]==1);
    puts("LIFECYCLE_CORRUPT_JOURNAL_FAILS_CLOSED_NO_RAM_WRITES");
    graceful(child);

    fixture();child=spawn_service();wait_ready();graceful(child);
    SC(10,"/setting/zvc/zvc.disable",0,0);SC(10,LCD_STATUS_PATH,0,0);
    assert(lcd_sread(LCD_JOURNAL,&lcd_journal,sizeof(lcd_journal))==sizeof(lcd_journal));
    lcd_journal.boot_id[0]=lcd_journal.boot_id[0]=='a'?'b':'a';
    lcd_journal.crc=zvp_cal_crc32(&lcd_journal,sizeof(lcd_journal)-4);
    assert(!lcd_swrite(LCD_JOURNAL,LCD_JOURNAL ".new",LCD_RPC_ROOT,&lcd_journal,sizeof(lcd_journal)));
    *writes=0;child=spawn_service();msleep(800);assert(status().error==-117 && !*writes);
    puts("LIFECYCLE_FOREIGN_BOOT_JOURNAL_REJECTED_NO_RAM_WRITES");graceful(child);

    fixture();SC(10,LCD_JOURNAL ".new",0,0);assert(!SC(39,LCD_JOURNAL ".new",0700,0));
    *writes=0;child=spawn_service();msleep(800);assert(!status().ready && status().error && !*writes);
    puts("LIFECYCLE_JOURNAL_SAVE_FAILURE_ZERO_RAM_WRITES");graceful(child);assert(!SC(40,LCD_JOURNAL ".new",0,0));

    fixture();child=spawn_service();wait_ready();correct_calibration();*writes=0;
    assert(!SC(37,im_pid,9,0));assert((reap(im_pid)&127)==9);
    assert(reap(child)==0 && !*writes);
    puts("LIFECYCLE_DEAD_IM_NO_RAM_WRITES");
    puts("LCD_QEMU_PASS");return 0;
}
__attribute__((noreturn)) void _start(void){SC(1,main(),0,0);for(;;){}}
