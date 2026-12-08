/* SPDX-License-Identifier: GPL-3.0-only */
#include <stdint.h>
#ifdef LCD_QEMU_TEST
#include "lcd_test_libc.h"
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#endif
#if defined(_WIN64) && !defined(LCD_QEMU_TEST)
/* Host-only LLP64 shim: match LP64/ARM pointer-width syscall args without editing camera code. */
#define long long long
#endif
typedef uint32_t u32;typedef uint8_t u8;
static long sc6(long,long,long,long,long,long,long);
static long pread64_(long,void *,u32,u32),pwrite64_(long,const void *,u32,u32);
static int read_file_all(const char *,u8 *,u32),file_exists(const char *);
static int str_contains(const char *s,u32 n,const char *q) {unsigned m=strlen(q);for(unsigned i=0;i+m<=n;i++)if(!memcmp(s+i,q,m))return 1;return 0;}
static void log_s(const char *s) {(void)s;}
static void log_hex(u32 n) {(void)n;}
static void msleep(unsigned n);
#include "zv1_lcd_service.c"
static LcdStatus service_status;
static unsigned ticks;
static int mount_ready=1,acquiring_service;
static int config_reads,status_reads;
static long clock_nsec;
static int running=1,fs_writes,ram_writes,fail_ram,fail_config,fail_status,switch_output_on_write;
static uint8_t memory[0x04800000];
static struct {char name[100];uint8_t data[256];int len,pos,exists;} files[20];
static int file(const char *p) {
    for(int i=0;i<20;i++)if(!strcmp(files[i].name,p))return i;
    for(int i=0;i<20;i++)if(!*files[i].name){strcpy(files[i].name,p);return i;}
    abort();
}
static int allowed_write(u32 a,u32 n) {
    if((a==LCD_DIRTY && n==1) || (a==LCD_DIRTY_SLOT && n==4))return 1;
    for(unsigned i=0;i<66;i++) {
        u32 m=i==65?LCD_MATRIX:lcd_sources[i].matrix,l=i==65?LCD_LUT:lcd_sources[i].lut;
        if(a==m && n==18)return 1;
        for(unsigned c=0;c<3;c++)if(a==l+c*80 && n==66)return 1;
    }
    return 0;
}
static long pread64_(long fd,void *p,u32 n,u32 a) {assert(fd==90 && a+n<=sizeof(memory));memcpy(p,memory+a,n);return n;}
static long pwrite64_(long fd,const void *p,u32 n,u32 a) {
    assert(fd==90 && allowed_write(a,n));ram_writes++;
    if(switch_output_on_write){switch_output_on_write=0;memory[LCD_ACTIVE]=1;}
    if(fail_ram==-1 || ram_writes==fail_ram){memcpy(memory+a,p,n/2);return n/2;}
    memcpy(memory+a,p,n);return n;
}
static long sc6(long nr,long a,long b,long c,long d,long e,long f) {
    (void)d;(void)e;(void)f;
    if(nr==281){assert(a==1 && b==0x80002);return 92;}
    if(nr==282){assert(a==92 && c==sizeof(LcdSocketAddress));return 0;}
    if(nr==283){assert(a==92 && c==sizeof(LcdSocketAddress));return running?0:-111;}
    if(nr==263){long *t=(long *)b;t[0]=100;t[1]=clock_nsec;return 0;}
    if(nr==5) {
        const char *p=(const char *)a;
        if(!strcmp(p,LCD_CONFIG_PATH))config_reads++;
        if(!strcmp(p,LCD_STATUS_PATH))status_reads++;
        if(!strcmp(p,"/dev/mem"))return 90;
        if(!strcmp(p,"/setting/zvc") || !strcmp(p,"/tmp_network"))return 91;
        int i=file(p);if(!files[i].exists && !(b&0x40))return -2;
        files[i].exists=1;files[i].pos=0;if(b&0x200)files[i].len=0;return i+3;
    }
    if(nr==6 || nr==37)return 0;
    if(nr==20)return 77;
    if(nr==143)return !strcmp(files[a-3].name,LCD_RPC_LOCK) && running && !acquiring_service?-11:0;
    if(nr==162){msleep(100);return 0;}
    if(nr==10){files[file((char *)a)].exists=0;return 0;}
    if(nr==38) {
        int from=file((char *)a),to=file((char *)b);
        files[to].len=files[from].len;memcpy(files[to].data,files[from].data,files[from].len);files[to].exists=1;files[from].exists=0;return 0;
    }
    if(nr==118) {
        if(a!=91 && !strcmp(files[a-3].name,LCD_CONFIG_PATH ".new") && fail_config){fail_config=0;return -5;}
        if(a!=91 && !strcmp(files[a-3].name,LCD_STATUS_PATH ".new") && fail_status)return -5;
        return 0;
    }
    assert(a>=3 && a<23);int i=a-3;
    if(nr==3){int n=files[i].len-files[i].pos;if(n>c)n=c;memcpy((void *)b,files[i].data+files[i].pos,n);files[i].pos+=n;return n;}
    assert(nr==4 && files[i].pos+c<=256);
    if(!strcmp(files[i].name,LCD_CONFIG_PATH ".new"))fs_writes++;
    memcpy(files[i].data+files[i].pos,(void *)b,c);files[i].pos+=c;files[i].len=files[i].pos;return c;
}
static int read_file_all(const char *p,u8 *out,u32 cap) {
    if(!strcmp(p,"/proc/mounts")){const char *m=mount_ready?"none /tmp_network tmpfs rw,sync 0 0\n":"none /tmp_network tmpfs rw 0 0\nnone /tmp_network vfat rw 0 0\n";assert(strlen(m)<cap);memcpy(out,m,strlen(m));return strlen(m);}
    return lcd_sread(p,out,cap);
}
static int file_exists(const char *p){return files[file(p)].exists;}
static void msleep(unsigned n){(void)n;if(running)lcd_service_step(&service_status,&ticks);}
#define CALL(n,a,b,c) sc6(n,(long)(a),(long)(b),(long)(c),0,0,0)
static int read_all(long fd,uint8_t *out,u32 cap) {
    if(fd<0)return fd;
    long n=sc6(3,fd,(long)out,cap,0,0,0);uint8_t extra;
    if(n==cap && sc6(3,fd,(long)&extra,1,0,0,0)>0)n=-27;
    sc6(6,fd,0,0,0,0,0);return n;
}
static int replace_file(const char *p,const char *tmp,const uint8_t *data,u32 n){return lcd_swrite(p,tmp,LCD_RPC_ROOT,data,n);}
#include "zv1_lcd_runtime.c"
static LcdPayload factory[65];
static void prepare_bank(unsigned bank) {
    unsigned end=bank==4?65:bank*16+16;
    for(unsigned j=bank*16;j<end;j++) {
        LcdPayload *p=&factory[j];memset(p,0,sizeof(*p));p->mtx_a[0]=p->mtx_a[4]=p->mtx_a[8]=512;
        for(unsigned c=0;c<3;c++)for(unsigned i=0;i<33;i++)p->lut_ch[c][i]=i*(50+j%12);
        assert(!lcd_payload_at(j,p,1));
    }
}
int main(int argc,char **argv) {
#ifdef LCD_QEMU_TEST
    (void)argc;(void)argv;
    for(unsigned i=0;i<sizeof(lcd_code_gates)/sizeof(*lcd_code_gates);i++)memcpy(memory+lcd_code_gates[i].address,lcd_code_gates[i].bytes,16);
#else
    assert(argc==2);FILE *f=fopen(argv[1],"rb");assert(f);assert(fread(memory+0x035c6000,1,17410440,f)==17410440);fclose(f);
#endif
    lcd_rpc_ready=1;lcd_memfd=90;prepare_bank(0);assert(!lcd_payload_at(65,&factory[0],1));
    memset(memory+LCD_PANEL,0,4);memset(memory+LCD_ACTIVE,0,4);
    memory[LCD_OVERRIDE]=memory[LCD_VARIANT_FLAG]=memory[LCD_VARIANT_FALLBACK]=0;
    files[file(LCD_RPC_LOCK)].exists=1;
    lcd_service_activate(&service_status,88);
    int configs_before=config_reads,status_before=status_reads;
    for(unsigned i=0;i<100;i++)lcd_view_load();
    assert(config_reads==configs_before && status_reads==status_before+1);
    clock_nsec=300000000;lcd_view_load();assert(status_reads==status_before+2);
    running=0;clock_nsec=600000000;lcd_view_load();assert(lcd_error==-19);
    running=1;clock_nsec=900000000;lcd_view_load();assert(!lcd_error);

    zvp_cal_params_t warm={{12,3,0,0,0,0,0,0}},neutral={{0}};
    assert(!lcd_commit(warm,1));assert(lcd_engine.count==17 && lcd_config.enabled);
    LcdPayload current,expected;
    assert(!lcd_payload_at(0,&current,0) && memcmp(&current,&factory[0],sizeof(current)));
    int before=ram_writes;
    /* Native mode transition copies a calibrated source into Slot0. */
    assert(!lcd_payload_at(2,&current,0));assert(!lcd_payload_at(65,&current,1));
    before=ram_writes;assert(!lcd_core_apply(&lcd_engine,&warm,1,0));assert(ram_writes==before);
    assert(lcd_equal(&lcd_engine.factory[65],&factory[2],sizeof(current)));
    int saved=fs_writes;assert(!lcd_toggle_compare() && lcd_compare);
    assert(!lcd_payload_at(65,&current,0) && lcd_equal(&current,&factory[2],sizeof(current)));
    assert(!lcd_toggle_compare() && !lcd_compare && fs_writes==saved);
    assert(!lcd_select_preset(2));assert(lcd_config.preset==2);
    assert(!lcd_commit(warm,1) && lcd_config.preset==0);
    LcdConfig old=lcd_config;LcdPayload old_applied=lcd_engine.applied[65];
    fail_config=1;ticks=3;assert(lcd_commit(neutral,0)==-5);
    assert(lcd_equal(&lcd_config,&old,sizeof(old)) && lcd_equal(&lcd_engine.applied[65],&old_applied,sizeof(current)));
    LcdConfig disk;assert(!lcd_read_config(&disk) && lcd_equal(&disk,&old,sizeof(disk)));
    ram_writes=0;fail_ram=3;assert(lcd_commit(neutral,1)==-5);fail_ram=0;
    assert(!lcd_payload_at(65,&current,0) && lcd_equal(&current,&old_applied,sizeof(current)));
    assert(!lcd_commit(warm,0));
    for(unsigned i=0;i<16;i++){assert(!lcd_payload_at(i,&current,0));assert(lcd_equal(&current,&factory[i],sizeof(current)));}
    assert(!lcd_reset() && !lcd_config.enabled && !lcd_config.preset);
    /* Configuration survives shutdown; next startup applies without menu calls. */
    assert(!lcd_commit(warm,1));lcd_service_restore(&service_status);
    assert(!lcd_read_config(&disk) && disk.enabled);
    lcd_zero(&lcd_engine,sizeof(lcd_engine));lcd_service_activate(&service_status,89);
    assert(!service_status.error && lcd_engine.applied_on && lcd_engine.count==17);
    /* Switching to a different native panel bank captures only that bank. */
    prepare_bank(1);memory[LCD_VARIANT_FALLBACK]=1;assert(!lcd_payload_at(65,&factory[16],1));
    assert(!lcd_core_apply(&lcd_engine,&warm,1,0) && lcd_engine.count==33);
    assert(!lcd_payload_at(16,&current,0));zvp_cal_build_payload(&factory[16],&warm,&expected);assert(lcd_equal(&current,&expected,sizeof(current)));
    switch_output_on_write=1;memory[LCD_DIRTY]=0;assert(!lcd_core_apply(&lcd_engine,&neutral,1,0));assert(!memory[LCD_DIRTY] && memory[LCD_ACTIVE]==1);memory[LCD_ACTIVE]=0;
    memory[lcd_code_gates[0].address]^=1;before=ram_writes;assert(lcd_core_apply(&lcd_engine,&warm,1,0)==-19 && ram_writes==before);memory[lcd_code_gates[0].address]^=1;
    memory[LCD_MATRIX]^=1;before=ram_writes;assert(lcd_core_apply(&lcd_engine,&warm,1,0)==-116 && ram_writes==before);memory[LCD_MATRIX]^=1;
    running=0;assert(lcd_commit(warm,1)==-19);running=1;
    fail_status=1;assert(lcd_commit(warm,1)==-110);fail_status=0;
    /* A timeout may have committed: refresh actual state, never blindly retry. */
    long channel_lock=-1;acquiring_service=1;
    assert(!lcd_service_channel(&channel_lock,&service_status));
    int before_rebind=ram_writes;
    files[file(LCD_RPC_LOCK)].exists=files[file(LCD_STATUS_PATH)].exists=0;
    assert(!lcd_service_channel(&channel_lock,&service_status));
    assert(files[file(LCD_STATUS_PATH)].exists && ram_writes==before_rebind);
    mount_ready=0;assert(lcd_service_channel(&channel_lock,&service_status)==-11);
    assert(lcd_publish(&service_status)==-11);
    mount_ready=1;acquiring_service=0;
    assert(!lcd_service_channel(&channel_lock,&service_status));
    lcd_publish(&service_status);lcd_command_error=0;lcd_load();assert(lcd_config_valid(&lcd_config));
    ram_writes=0;fail_ram=-1;assert(lcd_core_apply(&lcd_engine,&neutral,0,0)==-117);fail_ram=0;
    before=ram_writes;assert(lcd_core_apply(&lcd_engine,&warm,1,0)==-117 && ram_writes==before);
    puts("PASS: boot activation, 16-source ownership, mode copy, compare, presets, config/RAM rollback, panel banks, output isolation, timeout, poison gate");
    return 0;
}
#ifdef LCD_QEMU_TEST
__attribute__((noreturn)) void _start(void){int rc=main(0,0);if(!rc)puts("LCD_QEMU_PASS");test_syscall(1,rc,0,0);for(;;){}}
#endif
