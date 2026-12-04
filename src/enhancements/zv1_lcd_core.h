/* SPDX-License-Identifier: GPL-3.0-only
 * ZV-1 adaptation of ZVE10-Plugin's factory/source-template lifecycle.
 * A single boot service owns baselines and writes. No MMIO/flash access.
 */
#pragma once
#include "zv1_lcd_protocol.h"
#include "zv1_lcd_profile.h"
#include "zv1_lcd_templates.h"
typedef zvp_cal_hw_payload_t LcdPayload;
typedef struct {
    LcdPayload factory[66],applied[66],before[66],target[66];
    uint8_t owned[66],planned[66],written[66];
    unsigned count,reapplies; int applied_on,poisoned;
} LcdCore;
#ifdef LCD_LIFECYCLE
static int lcd_transaction_prepare(const LcdCore *);
#endif
/* Supplied by the service/test adapter; exact-size reads/writes only. */
static int lcd_core_io(uint32_t,void *,unsigned,int);
static int lcd_payload_at(unsigned index,LcdPayload *p,int write) {
    uint32_t m=index==65?LCD_MATRIX:lcd_sources[index].matrix;
    uint32_t l=index==65?LCD_LUT:lcd_sources[index].lut;
    int rc=lcd_core_io(m,p->mtx_a,18,write);
    for(unsigned c=0;!rc && c<3;c++)rc=lcd_core_io(l+c*80,p->lut_ch[c],66,write);
    return rc;
}
static int lcd_factory_valid(const LcdPayload *p) {
    for(unsigned i=0;i<9;i++)if(p->mtx_a[i]!=(i==0||i==4||i==8?512:0))return 0;
    for(unsigned c=0;c<3;c++) {
        if(p->lut_ch[c][0] || !p->lut_ch[c][16] || p->lut_ch[c][16]>=p->lut_ch[c][32] || p->lut_ch[c][32]<1024)return 0;
        for(unsigned i=0;i<33;i++)if(p->lut_ch[c][i]>2047 || (i && p->lut_ch[c][i]<p->lut_ch[c][i-1]))return 0;
    }
    return 1;
}
static int lcd_core_gate(unsigned *bank,uint32_t *active) {
    uint8_t bytes[16];
    for(unsigned i=0;i<sizeof(lcd_code_gates)/sizeof(*lcd_code_gates);i++) {
        if(lcd_core_io(lcd_code_gates[i].address,bytes,16,0))return -5;
        if(!lcd_equal(bytes,lcd_code_gates[i].bytes,16)) {
            unsigned nonzero=0;for(unsigned j=0;j<16;j++)nonzero|=bytes[j];
            return nonzero?-19:-11;
        }
    }
    uint32_t panel;uint8_t flag,value,fallback,over;
    if(lcd_core_io(LCD_PANEL,&panel,4,0) || lcd_core_io(LCD_ACTIVE,active,4,0) ||
       lcd_core_io(LCD_OVERRIDE,&over,1,0))return -5;
    if(panel>3 || *active>4 || over)return -19;
    if(panel==1)*bank=2;
    else if(panel==3)*bank=3;
    else if(panel==2)*bank=4;
    else {
        if(lcd_core_io(LCD_VARIANT_FLAG,&flag,1,0) || lcd_core_io(LCD_VARIANT_VALUE,&value,1,0) ||
           lcd_core_io(LCD_VARIANT_FALLBACK,&fallback,1,0))return -5;
        unsigned variant=flag && value ? value>>4:fallback;
        *bank=variant?1:0;
    }
    return 0;
}
static int lcd_core_trigger(uint32_t active) {
    if(lcd_core_io(LCD_ACTIVE,&active,4,0))return -5;
    if(active!=0)return 0; /* Other output slots are never selected by this service. */
    uint32_t slot=0;uint8_t dirty=1;
    int rc=lcd_core_io(LCD_DIRTY_SLOT,&slot,4,1);
    return rc?rc:lcd_core_io(LCD_DIRTY,&dirty,1,1);
}
static int lcd_core_apply(LcdCore *s,const zvp_cal_params_t *params,int enabled,int compare) {
    if(s->poisoned)return -117;
    if(!enabled && !s->count)return 0;
    unsigned bank;uint32_t active;int rc=lcd_core_gate(&bank,&active);
    if(rc)return rc;
    unsigned first=bank*16,end=bank==4?65:first+16;
    lcd_zero(s->planned,sizeof(s->planned));lcd_zero(s->written,sizeof(s->written));
    unsigned available=0;
    for(unsigned i=0;i<66;i++) {
        if(!s->owned[i] && !(i>=first && i<end) && i!=65)continue;
        if(lcd_payload_at(i,&s->before[i],0))return -5;
        if(!s->owned[i]) {
            if(!lcd_factory_valid(&s->before[i])) {
                if(i==65) return s->before[i].lut_ch[0][32]>=1024?-116:-11;
                continue;
            }
            s->factory[i]=s->applied[i]=s->before[i];s->owned[i]=1;s->count++;
        }
        if(i>=first && i<end)available++;
        if(i==65) {
            /* Native mode changes copy one of the owned factory/calibrated
             * sources into Slot0. Preserve that mode's curve, never compound it. */
            int matched=0;
            for(unsigned j=first;j<end;j++)if(s->owned[j] &&
                (lcd_equal(&s->before[i],&s->factory[j],sizeof(LcdPayload)) ||
                 lcd_equal(&s->before[i],&s->applied[j],sizeof(LcdPayload)))) {
                    s->factory[65]=s->factory[j];matched=1;break;
                }
            if(!matched && !lcd_equal(&s->before[i],&s->factory[i],sizeof(LcdPayload)) &&
                          !lcd_equal(&s->before[i],&s->applied[i],sizeof(LcdPayload)))return -116;
        } else if(!lcd_equal(&s->before[i],&s->factory[i],sizeof(LcdPayload)) &&
                  !lcd_equal(&s->before[i],&s->applied[i],sizeof(LcdPayload)))return -116;
        s->target[i]=s->factory[i];
        if(enabled && !compare)zvp_cal_build_payload(&s->factory[i],params,&s->target[i]);
        s->planned[i]=1;
    }
    if(!available && enabled && !compare)return -11;
    unsigned check_bank;uint32_t check_active;
    if(lcd_core_gate(&check_bank,&check_active) || check_bank!=bank || check_active!=active)return -11;
    LcdPayload verify;unsigned changed=0;
#ifdef LCD_LIFECYCLE
    /* Persist intent and trusted baselines before the first RAM mutation. */
    for(unsigned i=0;i<66;i++)if(s->planned[i] && !lcd_equal(&s->before[i],&s->target[i],sizeof(verify)))changed=1;
    if(changed && (rc=lcd_transaction_prepare(s)))return rc;
    changed=0;
#endif
    for(unsigned i=0;i<66;i++)if(s->planned[i] && !lcd_equal(&s->before[i],&s->target[i],sizeof(verify))) {
        s->written[i]=1;changed=1;
        rc=lcd_payload_at(i,&s->target[i],1);
        if(!rc)rc=lcd_payload_at(i,&verify,0);
        if(!rc && !lcd_equal(&verify,&s->target[i],sizeof(verify)))rc=-5;
        if(rc)break;
    }
    if(!rc && changed)rc=lcd_core_trigger(active);
    if(rc) {
        int restore=0;
        for(unsigned i=0;i<66;i++)if(s->written[i])
            if(lcd_payload_at(i,&s->before[i],1) || lcd_payload_at(i,&verify,0) ||
               !lcd_equal(&verify,&s->before[i],sizeof(verify)))restore=-117;
        if(changed && lcd_core_trigger(active))restore=-117;
        if(restore){s->poisoned=1;return restore;}
        return rc;
    }
    for(unsigned i=0;i<66;i++)if(s->planned[i])s->applied[i]=s->target[i];
    s->applied_on=enabled && !compare;if(changed)s->reapplies++;
    return 0;
}
