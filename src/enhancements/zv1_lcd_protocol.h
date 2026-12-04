/* SPDX-License-Identifier: GPL-3.0-only */
#pragma once
#include "zvp_color_cal.h"
typedef struct { uint32_t magic,version; uint8_t enabled,preset,reserved[2]; zvp_cal_params_t params; uint32_t crc; } LcdConfig;
typedef struct { uint32_t magic,owner,seq,compare; LcdConfig expected,desired; uint32_t crc; } LcdRequest;
typedef struct { uint32_t magic,pid,owner,seq; LcdConfig config; int32_t error,result; uint32_t ready,compare,sources,reapplies,crc; } LcdStatus;
#define LCD_CONFIG_PATH "/setting/zvc/lcd.cfg"
#define LCD_RPC_ROOT "/tmp_network"
#define LCD_RPC_LOCK "/tmp_network/zvc-lcd.service.lock"
#define LCD_CLIENT_LOCK "/tmp_network/zvc-lcd.client.lock"
#define LCD_REQUEST_PATH "/tmp_network/zvc-lcd.request"
#define LCD_STATUS_PATH "/tmp_network/zvc-lcd.status"
#define LCD_REQUEST_MAGIC 0x3151524cu
#define LCD_STATUS_MAGIC 0x3154534cu
/* Abstract AF_UNIX names do not pin the native network tmpfs. The full
 * zero-filled sockaddr length is part of this private protocol. */
typedef struct { uint16_t family; char name[30]; } LcdSocketAddress;
#define LCD_SERVICE_ADDRESS {1,"\0zvc-lcd-service-v3"}
#define LCD_CLIENT_ADDRESS {1,"\0zvc-lcd-client-v3"}
static int lcd_equal(const void *d,const void *s,unsigned n) {const uint8_t *a=d,*b=s;while(n--)if(*a++!=*b++)return 0;return 1;}
static void lcd_zero(void *d,unsigned n) {uint8_t *a=d;while(n--)*a++=0;}
static LcdConfig lcd_default(void) {LcdConfig c={.magic=0x3144434cu,.version=1};c.crc=zvp_cal_crc32(&c,sizeof(c)-4);return c;}
static int lcd_config_valid(const LcdConfig *c) {
    if(c->magic!=0x3144434cu || c->version!=1 || c->enabled>1 || c->preset>=ZVP_CAL_PRESET_COUNT || c->reserved[0] || c->reserved[1] || c->crc!=zvp_cal_crc32(c,sizeof(*c)-4))return 0;
    for(unsigned i=0;i<8;i++)if(c->params.vals[i]<-30 || c->params.vals[i]>30)return 0;
    return 1;
}
_Static_assert(sizeof(LcdConfig)==24,"LCD disk ABI");
