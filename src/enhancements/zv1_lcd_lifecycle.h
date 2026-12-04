/* SPDX-License-Identifier: GPL-3.0-only
 * Service-only lifecycle support. No libc, new preload entry, or flash RAM
 * checkpoint. The journal belongs to the verified tmpfs and is fail-closed.
 */
#ifndef LCD_SERVICE_HEALTH_HOOK
#define LCD_SERVICE_HEALTH_HOOK() 0
#endif
#ifndef LCD_SERVICE_FAULT_HOOK
#define LCD_SERVICE_FAULT_HOOK(error) ((void)(error))
#endif
#define LCD_JOURNAL "/tmp_network/zvc-lcd.journal"
typedef struct {uint32_t magic,version,stage,pid,signal;int32_t error;char boot_id[36];uint32_t crc;} LcdLifeRecord;
typedef struct {uint32_t magic,version;char boot_id[36];LcdCore core;uint32_t crc;} LcdJournal;
static LcdJournal lcd_journal;
static char lcd_boot_id[36];
static int lcd_prior_unclean;

static int lcd_epoch_init(void) {
    char id[40];int n=read_file_all("/proc/sys/kernel/random/boot_id",(u8 *)id,sizeof(id));
    if(n!=37 || id[36]!='\n')return -19;
    for(unsigned i=0;i<36;i++) {
        if(i==8 || i==13 || i==18 || i==23){if(id[i]!='-')return -19;}
        else if(!((id[i]>='0'&&id[i]<='9')||(id[i]>='a'&&id[i]<='f')))return -19;
        lcd_boot_id[i]=id[i];
    }
    LcdLifeRecord old;n=lcd_sread("/setting/zvc/runtime.guard",&old,sizeof(old));
    lcd_prior_unclean=0;
    if(n==-2)return 0;
    if(n!=sizeof(old) || old.magic!=0x32464c5a || old.version!=2 || old.crc!=zvp_cal_crc32(&old,sizeof(old)-4)) {
        lcd_prior_unclean=1;return 0;
    }
    lcd_prior_unclean=lcd_equal(old.boot_id,lcd_boot_id,36) && old.stage!=3;
    return 0;
}

/* 1: live, 2: stopped/unknown (no writes), 0: gone/zombie/PID reused. */
static int lcd_process_state(void) {
    char path[48]="/proc/",digits[12],buf[1024];unsigned used=6,n=0,pid=lcd_im_pid;
    if(!pid)return 0;
    do {
        unsigned q=(unsigned)(((uint64_t)pid*0xcccccccdu)>>35);
        digits[n++]=(char)('0'+pid-q*10);pid=q;
    }while(pid);
    while(n)path[used++]=digits[--n];
    const char tail[]="/stat";for(unsigned i=0;i<sizeof(tail);i++)path[used++]=tail[i];
    int size=read_file_all(path,(u8 *)buf,sizeof(buf));
    if(size==-2 || size==-3)return 0;
    if(size<=0 || size==(int)sizeof(buf))return 2;
    int end=-1;for(int i=0;i<size;i++)if(buf[i]==')')end=i;
    if(end<0 || end+3>=size || buf[end+1]!=' ')return 2;
    char state=buf[end+2];if(state=='Z'||state=='X'||state=='x')return 0;
    int pos=end+4;uint64_t start=0;
    for(unsigned field=4;field<=22;field++) {
        while(pos<size && buf[pos]==' ')pos++;
        int first=pos;
        while(pos<size && buf[pos]!=' ' && buf[pos]!='\n')pos++;
        if(first==pos)return 2;
        if(field==22)for(int i=first;i<pos;i++){if(buf[i]<'0'||buf[i]>'9')return 2;start=start*10+(buf[i]-'0');}
    }
    if(!lcd_im_start)lcd_im_start=start;
    if(!start || lcd_im_start!=start)return 0;
    return state=='R'||state=='S'||state=='D'?1:2;
}
static int lcd_write_allowed(void) {
    return !lcd_managed || (lcd_process_state()==1 && lcd_rpc_ready);
}
static void lcd_signal(int sig) {lcd_stop_signal=sig;}
static int lcd_signals_install(void) {
    /* ARM Linux rt_sigaction: handler, flags, restorer, 64-bit kernel mask.
     * With flags=0 ARM supplies its sigreturn trampoline. Handler only stores
     * a flag; all I/O and restoration stay in the normal service loop. */
    struct {uintptr_t handler;unsigned long flags,restorer;uint32_t mask[2];} act;
    lcd_zero(&act,sizeof(act));act.handler=(uintptr_t)lcd_signal;
    const int signals[]={1,2,15};
    for(unsigned i=0;i<3;i++)if(sc6(174,signals[i],(long)&act,0,8,0,0))return -5;
    return 0;
}
static void lcd_life_record(unsigned stage,int error) {
    LcdLifeRecord r;
    lcd_zero(&r,sizeof(r));r.magic=0x32464c5a;r.version=2;r.stage=stage;r.pid=lcd_im_pid;r.signal=lcd_stop_signal;r.error=error;
    for(unsigned i=0;i<36;i++)r.boot_id[i]=lcd_boot_id[i];
    r.crc=zvp_cal_crc32(&r,sizeof(r)-4);
    /* Only start/healthy/fault/exit transitions, never a periodic flash write. */
    if(lcd_swrite("/setting/zvc/runtime.guard","/setting/zvc/runtime.guard.new","/setting/zvc",&r,sizeof(r)))
        log_s("LCD: runtime.guard write failed\n");
}
static int lcd_transaction_prepare(const LcdCore *core) {
    if(!lcd_managed)return 0;
    if((lcd_stop_signal && !lcd_cleanup) || !lcd_write_allowed() || !lcd_ram_mount())return -11;
    lcd_zero(&lcd_journal,sizeof(lcd_journal));lcd_journal.magic=0x324a434c;lcd_journal.version=2;lcd_journal.core=*core;
    for(unsigned i=0;i<36;i++)lcd_journal.boot_id[i]=lcd_boot_id[i];
    lcd_journal.crc=zvp_cal_crc32(&lcd_journal,sizeof(lcd_journal)-4);
    return lcd_swrite(LCD_JOURNAL,LCD_JOURNAL ".new",LCD_RPC_ROOT,&lcd_journal,sizeof(lcd_journal));
}
static int lcd_known_piece(const void *p,const LcdCore *s,unsigned i,unsigned off,unsigned size) {
    const LcdPayload *known[]={&s->factory[i],&s->applied[i],&s->before[i],&s->target[i]};
    for(unsigned k=0;k<4;k++)if((k<2 || s->planned[i]) && lcd_equal(p,(const u8 *)known[k]+off,size))return 1;
    return 0;
}
static int lcd_journal_recover(void) {
    if(!lcd_ram_mount())return -11;
    int n=lcd_sread(LCD_JOURNAL,&lcd_journal,sizeof(lcd_journal));
    if(n==-2) {
        if(!lcd_deferred) {
            /* Identity matrices do NOT prove factory curves: contrast/gamma
             * can leave the matrix untouched. Never recapture after an
             * unclean service exit within the same kernel boot without proof. */
            return lcd_prior_unclean && !lcd_engine.count ? -117 : 0;
        }
        /* A mount-over may hide the journal mid-transaction. The same process
         * still owns its CRC-sealed intent; a new process cannot use this path. */
        n=sizeof(lcd_journal);
    }
    if(n!=sizeof(lcd_journal) || lcd_journal.magic!=0x324a434c || lcd_journal.version!=2 ||
       !lcd_equal(lcd_journal.boot_id,lcd_boot_id,36) ||
       lcd_journal.crc!=zvp_cal_crc32(&lcd_journal,sizeof(lcd_journal)-4))return -117;
    LcdCore *saved=&lcd_journal.core;unsigned count=0,bank;uint32_t active;
    if(lcd_core_gate(&bank,&active))return -117;
    for(unsigned i=0;i<66;i++) {
        if(saved->owned[i]>1 || saved->planned[i]>1)return -117;
        if(!saved->owned[i])continue;
        count++;if(!lcd_factory_valid(&saved->factory[i]))return -117;
        LcdPayload p;if(lcd_payload_at(i,&p,0))return -5;
        /* Slot0 may be copied by Sony from another owned source template. */
        if(i==65)for(unsigned j=bank*16;j<(bank==4?65:bank*16+16);j++)if(saved->owned[j] &&
            (lcd_equal(&p,&saved->factory[j],sizeof(p)) || lcd_equal(&p,&saved->applied[j],sizeof(p)) ||
             (saved->planned[j] && lcd_equal(&p,&saved->target[j],sizeof(p))))) {
                saved->factory[i]=saved->factory[j];saved->applied[i]=p;break;
            }
        /* The native dispatcher can switch to a new, unowned source bank
         * while this service is gone. Accept Slot0 only after an exact match
         * to a validated factory source in the currently selected bank. */
        if(i==65 && lcd_factory_valid(&p)) {
            for(unsigned j=bank*16;j<(bank==4?65:bank*16+16);j++)if(!saved->owned[j]) {
                LcdPayload source;if(lcd_payload_at(j,&source,0))return -5;
                if(lcd_factory_valid(&source) && lcd_equal(&source,&p,sizeof(p))) {
                    saved->factory[j]=saved->applied[j]=source;saved->owned[j]=1;saved->planned[j]=0;
                    saved->count++;count++;saved->factory[65]=source;saved->applied[65]=p;break;
                }
            }
        }
        if(!lcd_known_piece(p.mtx_a,saved,i,0,18))return -117;
        for(unsigned c=0;c<3;c++)if(!lcd_known_piece(p.lut_ch[c],saved,i,18+c*66,66))return -117;
        saved->applied[i]=p;
    }
    if(count!=saved->count || !saved->owned[65])return -117;
    saved->poisoned=0;lcd_engine=*saved;return 0;
}
