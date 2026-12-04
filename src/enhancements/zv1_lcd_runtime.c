/* SPDX-License-Identifier: GPL-3.0-only
 * Menu-side client. The boot service is the only owner of LCD RAM/baselines.
 */
#include "zv1_lcd_protocol.h"
static LcdConfig lcd_config={.magic=0x3144434cu,.version=1};
static int lcd_loaded,lcd_error,lcd_compare,lcd_command_error;
static unsigned lcd_sequence;
static unsigned lcd_pending_owner,lcd_pending_seq;
static int lcd_service_alive(void)
{
    const LcdSocketAddress address=LCD_SERVICE_ADDRESS;
    long fd=CALL(281,1,0x80002,0);if(fd<0)return 0;
    long rc=CALL(283,fd,&address,sizeof(address));CALL(6,fd,0,0);
    return rc==0;
}
static int lcd_status(LcdStatus *s)
{
    int n=read_all(CALL(5,LCD_STATUS_PATH,0x8000,0),(uint8_t *)s,sizeof(*s));
    return n==sizeof(*s) && s->magic==LCD_STATUS_MAGIC && s->pid &&
        s->crc==zvp_cal_crc32(s,sizeof(*s)-4) && lcd_config_valid(&s->config);
}
static void lcd_load(void)
{
    LcdConfig disk;LcdStatus status;lcd_loaded=1;
    int n=read_all(CALL(5,LCD_CONFIG_PATH,0x8000,0),(uint8_t *)&disk,sizeof(disk));
    if(n==-2)disk=lcd_default();
    else if(n!=sizeof(disk) || !lcd_config_valid(&disk)){lcd_error=-22;return;}
    lcd_config=disk;
    if(!lcd_service_alive() || !lcd_status(&status)){lcd_error=-19;lcd_compare=0;return;}
    if(lcd_command_error==-110 && status.owner==lcd_pending_owner && status.seq==lcd_pending_seq)
        lcd_command_error=status.result==-11?0:status.result;
    lcd_compare=status.compare;
    lcd_error=lcd_command_error?lcd_command_error:!lcd_equal(&disk,&status.config,sizeof(disk))?-11:status.error;
}
/* UI paint snapshot: tmpfs status is authoritative, never rescan FAT per row.
 * Commands retain lcd_load() and the service's disk compare-before-write gate. */
static unsigned lcd_view_stamp;
static int lcd_view_valid;
static void lcd_view_load(void)
{
    struct {long sec,nsec;} now;
    int clock_ok=CALL(263,1,&now,0)==0; /* ARM clock_gettime(CLOCK_MONOTONIC) */
    unsigned stamp=clock_ok?(unsigned)now.sec*1024u+((unsigned)now.nsec>>20):0;
    if(lcd_view_valid && (!clock_ok || stamp-lcd_view_stamp<256u))return;
    lcd_view_valid=1;lcd_view_stamp=stamp;
    LcdStatus status;
    if(lcd_service_alive() && lcd_status(&status)) {
        lcd_loaded=1;lcd_config=status.config;lcd_compare=status.compare;
        if(lcd_command_error==-110 && status.owner==lcd_pending_owner && status.seq==lcd_pending_seq)
            lcd_command_error=status.result==-11?0:status.result;
        lcd_error=lcd_command_error?lcd_command_error:status.error;
    } else if(!lcd_loaded)lcd_load();
    else {lcd_error=-19;lcd_compare=0;}
}
static int lcd_send(LcdConfig desired,int compare)
{
    lcd_view_valid=0;
    if(!lcd_config_valid(&desired))return lcd_error=-22;
    lcd_command_error=0;lcd_load();
    if(!lcd_service_alive())return lcd_error=-19;
    const LcdSocketAddress address=LCD_CLIENT_ADDRESS;
    long lock=CALL(281,1,0x80002,0);if(lock<0)return lcd_error=(int)lock;
    int rc=(int)CALL(282,lock,&address,sizeof(address));
    if(rc){CALL(6,lock,0,0);return lcd_error=rc;}
    LcdStatus status;LcdRequest request;
    lcd_zero(&request,sizeof(request));request.magic=LCD_REQUEST_MAGIC;
    request.owner=CALL(20,0,0,0);
    if(lcd_status(&status) && lcd_sequence<=status.seq)lcd_sequence=status.seq;
    request.seq=++lcd_sequence;if(!request.seq)request.seq=++lcd_sequence;
    lcd_pending_owner=request.owner;lcd_pending_seq=request.seq;
    request.compare=desired.enabled && compare;
    request.expected=lcd_config;request.desired=desired;
    request.crc=zvp_cal_crc32(&request,sizeof(request)-4);
    rc=replace_file(LCD_REQUEST_PATH,LCD_REQUEST_PATH ".new",(uint8_t *)&request,sizeof(request));
    if(!rc) {
        rc=-110;
        for(unsigned i=0;i<30;i++) {
            if(lcd_status(&status) && status.owner==request.owner && status.seq==request.seq) {
                lcd_config=status.config;lcd_compare=status.compare;rc=status.result;
                if(!rc && (!lcd_equal(&desired,&status.config,sizeof(desired)) || status.compare!=request.compare))rc=-116;
                /* Accepted but waiting for native VPH initialization. */
                if(rc==-11 && lcd_equal(&desired,&status.config,sizeof(desired)))rc=0;
                break;
            }
            const long delay[2]={0,100000000};CALL(162,delay,0,0);
        }
    }
    CALL(6,lock,0,0);
    lcd_error=lcd_command_error=rc;return rc;
}
static int lcd_commit(zvp_cal_params_t params,int enabled)
{
    lcd_load();LcdConfig next=lcd_config;next.params=params;next.enabled=enabled;
    if(!lcd_equal(&params,&lcd_config.params,sizeof(params)))next.preset=0;
    next.crc=zvp_cal_crc32(&next,sizeof(next)-4);
    return lcd_send(next,0);
}
static int lcd_select_preset(unsigned n)
{
    if(n>=ZVP_CAL_PRESET_COUNT)return -22;
    lcd_load();LcdConfig next=lcd_config;next.enabled=1;next.preset=n;
    if(n)next.params=zvp_cal_get_preset(n)->params;
    next.crc=zvp_cal_crc32(&next,sizeof(next)-4);return lcd_send(next,0);
}
static int lcd_reset(void){return lcd_send(lcd_default(),0);}
static int lcd_toggle_compare(void)
{
    lcd_load();LcdConfig next=lcd_config;
    int compare=next.enabled?!lcd_compare:0;next.enabled=1;
    next.crc=zvp_cal_crc32(&next,sizeof(next)-4);
    return lcd_send(next,compare);
}
