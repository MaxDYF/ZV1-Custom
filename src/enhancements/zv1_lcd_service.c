/* SPDX-License-Identifier: GPL-3.0-only
 * Included by the static boot executable after the original injector helpers.
 * No new executable/startup entry, no libc or dynamic loader dependencies.
 */
#define LCD_LIFECYCLE 1
#include "zv1_lcd_core.h"
static LcdCore lcd_engine;
static long lcd_memfd=-1;
static int lcd_rpc_ready;
static int lcd_managed, lcd_cleanup, lcd_deferred, lcd_im_pid;
static uint64_t lcd_im_start;
static volatile int lcd_stop_signal;
static int lcd_write_allowed(void);
static int lcd_core_io(uint32_t address,void *data,unsigned n,int write) {
    if(write && lcd_managed && !lcd_write_allowed()){lcd_deferred=1;return -11;}
    if(lcd_memfd<0)lcd_memfd=sc6(5,(long)"/dev/mem",0x8002,0,0,0,0);
    if(lcd_memfd<0)return lcd_memfd==-2?-11:(int)lcd_memfd;
    long rc=write?pwrite64_(lcd_memfd,data,n,address):pread64_(lcd_memfd,data,n,address);
    return rc==(long)n?0:-5;
}
static int lcd_sread(const char *path,void *buf,unsigned cap) {
    long fd=sc6(5,(long)path,0x8000,0,0,0,0);if(fd<0)return fd;
    unsigned used=0;long n=0;
    while(used<cap) {n=sc6(3,fd,(long)((u8 *)buf+used),cap-used,0,0,0);if(n<=0)break;used+=n;}
    if(used==cap){u8 extra;n=sc6(3,fd,(long)&extra,1,0,0,0);if(n>0)n=-27;}
    sc6(6,fd,0,0,0,0,0);return n<0?(int)n:(int)used;
}
static int lcd_swrite(const char *path,const char *tmp,const char *dir,const void *data,unsigned n) {
    u8 check[256];
    long fd=sc6(5,(long)tmp,0x8241,0600,0,0,0);if(fd<0)return fd;
    long wrote=sc6(4,fd,(long)data,n,0,0,0);int rc=wrote==(long)n?0:-5;
    if(!rc && sc6(118,fd,0,0,0,0,0))rc=-5;
    sc6(6,fd,0,0,0,0,0);
    if(!rc) {
        fd=sc6(5,(long)tmp,0x8000,0,0,0,0);
        if(fd<0)rc=-5;
        else {
            for(unsigned pos=0;!rc && pos<n;) {
                unsigned size=n-pos;if(size>sizeof(check))size=sizeof(check);
                if(sc6(3,fd,(long)check,size,0,0,0)!=(long)size || !lcd_equal((const u8 *)data+pos,check,size))rc=-5;
                pos+=size;
            }
            if(!rc && sc6(3,fd,(long)check,1,0,0,0)!=0)rc=-5;
            sc6(6,fd,0,0,0,0,0);
        }
    }
    if(!rc && sc6(38,(long)tmp,(long)path,0,0,0,0))rc=-5;
    fd=sc6(5,(long)dir,0xc000,0,0,0,0);
    if(fd<0)rc=-5;else {if(sc6(118,fd,0,0,0,0,0))rc=-5;sc6(6,fd,0,0,0,0,0);}
    return rc;
}
static int lcd_ram_mount(void) {
    static char mounts[16384];int n=read_file_all("/proc/mounts",(u8 *)mounts,sizeof(mounts));
    if(n<=0)return 0;
    int ram=0;
    for(int start=0;start<n;) {
        int end=start;while(end<n && mounts[end]!='\n')end++;
        if(str_contains(mounts+start,end-start," /tmp_network "))
            ram=str_contains(mounts+start,end-start," /tmp_network tmpfs rw,") || str_contains(mounts+start,end-start," /tmp_network tmpfs rw ");
        start=end+1;
    }
    return ram;
}
#include "zv1_lcd_lifecycle.h"
static int lcd_read_config(LcdConfig *cfg) {
    int n=lcd_sread(LCD_CONFIG_PATH,cfg,sizeof(*cfg));
    if(n==-2){*cfg=lcd_default();return 0;}
    return n==sizeof(*cfg) && lcd_config_valid(cfg)?0:-22;
}
static int lcd_publish(LcdStatus *status) {
    if(!lcd_rpc_ready)return -11;
    status->ready=status->pid && lcd_engine.owned[65] && !status->error;
    status->sources=lcd_engine.count-(lcd_engine.owned[65]?1:0);
    status->reapplies=lcd_engine.reapplies;
    status->crc=zvp_cal_crc32(status,sizeof(*status)-4);
    int rc=lcd_swrite(LCD_STATUS_PATH,LCD_STATUS_PATH ".new",LCD_RPC_ROOT,status,sizeof(*status));
    if(rc){log_s("LCD: status publish failed ");log_hex(rc);log_s("\n");}
    return rc;
}
static int lcd_service_request(LcdStatus *s,const LcdRequest *q) {
    LcdConfig disk;
    if(lcd_read_config(&disk) || !lcd_equal(&disk,&q->expected,sizeof(disk)) ||
       !lcd_equal(&disk,&s->config,sizeof(disk)))return -116;
    int rc=lcd_core_apply(&lcd_engine,&q->desired.params,q->desired.enabled,q->compare);
    if(rc && rc!=-11)return rc;
    int saved=lcd_equal(&q->desired,&s->config,sizeof(s->config))?0:
        lcd_swrite(LCD_CONFIG_PATH,LCD_CONFIG_PATH ".new","/setting/zvc",&q->desired,sizeof(q->desired));
    if(saved) {
        int restore=lcd_swrite(LCD_CONFIG_PATH,LCD_CONFIG_PATH ".new","/setting/zvc",&s->config,sizeof(s->config));
        if(lcd_core_apply(&lcd_engine,&s->config.params,s->config.enabled,s->compare) || restore){lcd_engine.poisoned=1;return -117;}
        return saved;
    }
    s->config=q->desired;s->compare=q->compare;return rc;
}
static void lcd_service_step(LcdStatus *s,unsigned *ticks) {
        if(lcd_managed && (!lcd_write_allowed() || lcd_stop_signal))return;
        LcdRequest request;
        if(lcd_rpc_ready && lcd_sread(LCD_REQUEST_PATH,&request,sizeof(request))==sizeof(request) &&
           request.magic==LCD_REQUEST_MAGIC && request.seq && request.owner && request.compare<=1 &&
           request.crc==zvp_cal_crc32(&request,sizeof(request)-4) &&
           lcd_config_valid(&request.expected) && lcd_config_valid(&request.desired) &&
           (request.owner!=s->owner || request.seq!=s->seq)) {
            s->owner=request.owner;s->seq=request.seq;
            s->error=lcd_service_request(s,&request);s->result=s->error;lcd_publish(s);
        }
        if(++*ticks>=4) {
            *ticks=0;
            if(lcd_engine.poisoned)return;
            LcdConfig disk;
            if(lcd_read_config(&disk)) {s->error=-22;lcd_publish(s);}
            else if(!lcd_equal(&disk,&s->config,sizeof(disk))) {
                int rc=lcd_core_apply(&lcd_engine,&disk.params,disk.enabled,0);
                if(!rc || rc==-11){s->config=disk;s->compare=0;}s->error=rc;lcd_publish(s);
            } else if(s->config.enabled || lcd_engine.applied_on || !lcd_engine.owned[65] || s->error==-11) {
                unsigned prior=lcd_engine.reapplies;
                int capture=!s->config.enabled && !lcd_engine.owned[65];
                int rc=lcd_core_apply(&lcd_engine,&s->config.params,capture?1:s->config.enabled,capture?1:s->compare);
                if(capture && rc==-116){lcd_engine.poisoned=1;rc=-117;}
                if(rc!=s->error || prior!=lcd_engine.reapplies){s->error=rc;lcd_publish(s);}
            }
        }
}
static void lcd_service_activate(LcdStatus *status,unsigned pid) {
    lcd_zero(status,sizeof(*status));status->magic=LCD_STATUS_MAGIC;status->pid=pid;status->config=lcd_default();
    status->error=lcd_read_config(&status->config);
    if(!status->error)status->error=lcd_core_apply(&lcd_engine,&status->config.params,1,1);
    if(status->error==-116){lcd_engine.poisoned=1;status->error=-117;}
    if(!status->error && lcd_managed)status->error=lcd_transaction_prepare(&lcd_engine);
    if(!status->error && status->config.enabled)
        status->error=lcd_core_apply(&lcd_engine,&status->config.params,1,0);
    lcd_publish(status);
}
static void lcd_service_restore(LcdStatus *status) {
    status->error=lcd_core_apply(&lcd_engine,&status->config.params,0,0);
    status->pid=0;status->ready=0;lcd_publish(status);
}
/* Native network suspend must be able to unmount /tmp_network. Keep singleton
 * ownership in an abstract socket, never in an open file on that mount.
 * Recreate IPC/journal after remount using the same process's owned baseline. */
static int lcd_service_channel(long *lock,LcdStatus *status) {
    lcd_rpc_ready=lcd_ram_mount();
    if(!lcd_rpc_ready)return -11;
    int acquired=0;
    if(*lock<0) {
        const LcdSocketAddress address=LCD_SERVICE_ADDRESS;
        long next=sc6(281,1,0x80002,0,0,0,0); /* AF_UNIX, DGRAM|CLOEXEC */
        if(next<0){lcd_rpc_ready=0;return next;}
        int rc=sc6(282,next,(long)&address,sizeof(address),0,0,0);
        if(rc){sc6(6,next,0,0,0,0,0);lcd_rpc_ready=0;return rc;}
        *lock=next;acquired=1;sc6(10,(long)LCD_REQUEST_PATH,0,0,0,0,0);
    }
    if(acquired || !file_exists(LCD_STATUS_PATH)) {
        /* Never overwrite the sealed in-flight intent during recovery. */
        if(lcd_engine.count && !lcd_deferred && lcd_transaction_prepare(&lcd_engine))return -11;
        return lcd_publish(status);
    }
    return 0;
}
__attribute__((noinline,used)) static void zvc_lcd_service(int im_pid) {
    long lock=-1;
    lcd_managed=1;lcd_im_pid=im_pid;lcd_im_start=0;lcd_stop_signal=0;lcd_deferred=0;
    if(lcd_signals_install() || lcd_epoch_init() || lcd_process_state()==0) {
        log_s("LCD: no live process/signal boundary; service not started\n");return;
    }
    lcd_memfd=sc6(5,(long)"/dev/mem",0x8002,0,0,0,0);
    LcdStatus status;lcd_zero(&status,sizeof(status));status.magic=LCD_STATUS_MAGIC;status.pid=sc6(20,0,0,0,0,0,0);
    status.config=lcd_default();status.error=-11;
    unsigned tick=0,stable=0;int activated=0,healthy=0,fault_noted=0;
    while(!lcd_stop_signal && !file_exists("/setting/zvc/zvc.disable")) {
        int process=lcd_process_state();
        if(process==0){lcd_life_record(5,-3);break;}
        int channel=lcd_service_channel(&lock,&status);
        if(process!=1 || channel) {
            stable=0;
            if(status.error!=-11){status.error=-11;lcd_publish(&status);}
            msleep(250);continue;
        }
        if(!activated) {
            lcd_life_record(1,0);
            int rc=lcd_journal_recover();
            if(rc){status.error=rc;lcd_engine.poisoned=1;lcd_publish(&status);activated=1;}
            else {lcd_service_activate(&status,status.pid);activated=1;}
        } else if(lcd_deferred) {
            int rc=lcd_journal_recover();lcd_deferred=0;
            if(rc){lcd_engine.poisoned=1;status.error=rc;}
            else {lcd_engine.poisoned=0;status.error=-11;tick=3;}
        }
        lcd_service_step(&status,&tick);
        if(lcd_engine.poisoned && !lcd_deferred && !fault_noted) {
            lcd_life_record(4,status.error?status.error:-117);
            LCD_SERVICE_FAULT_HOOK(status.error?status.error:-117);fault_noted=1;
        }
        if(!healthy && !status.error && !lcd_engine.poisoned) {
            if(++stable>=20) {
                if(!LCD_SERVICE_HEALTH_HOOK()){healthy=1;lcd_life_record(2,0);}
                else {stable=0;lcd_life_record(4,-5);}
            }
        } else if(status.error)stable=0;
        msleep(250);
    }
    lcd_cleanup=1;
    if(activated && lcd_write_allowed())lcd_service_restore(&status);
    else {status.error=-11;status.pid=0;status.ready=0;lcd_publish(&status);}
    if(activated && (lcd_stop_signal || file_exists("/setting/zvc/zvc.disable")))lcd_life_record(status.error?4:3,status.error);
    lcd_cleanup=0;
    if(lcd_memfd>=0)sc6(6,lcd_memfd,0,0,0,0,0);
    if(lock>=0)sc6(6,lock,0,0,0,0,0);
    log_s("LCD: service stopped, restore result ");log_hex(status.error);log_s("\n");
}
