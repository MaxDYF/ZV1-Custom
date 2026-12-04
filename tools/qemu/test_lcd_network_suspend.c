/* QEMU ONLY. Native Sony partition-unmount code; real Linux umount.
 * Trace/message IPC seams are instrumented, NOT a whole-camera suspend. */
static unsigned char *native;
static int net_errno, fatal_ack=1;
static unsigned char message[64];
#define ATTEMPTS writes[20]
#define BUSY writes[21]
#define DELAYS writes[22]
#define FATAL writes[23]
static int trace(unsigned a,unsigned b,unsigned c){(void)a;(void)b;(void)c;return 0;}
static int native_umount(const char *path) {
 assert(!strcmp(path,"/tmp_network"));ATTEMPTS++;
 long rc=SC(52,path,0,0);if(rc<0){net_errno=-rc;if(rc==-16)BUSY++;return -1;}return rc;
}
static int *native_errno(void){return &net_errno;}
static int delay(unsigned id,const unsigned *msg,unsigned a,unsigned b) {
 assert(id==0x910041 && msg[0]==40 && msg[6]==200000 && !msg[7]);
 (void)a;(void)b;DELAYS++;msleep(200);return 0;
}
static int msg_alloc(unsigned id,void **out,unsigned n,unsigned wait) {
 assert(id==0x8f0139 && n==4 && wait==1);*out=message+16;return 0;
}
static int msg_send(unsigned id,unsigned char *msg) {
 assert(id==0x8f0139 && msg[0]==14);FATAL++;msg[2]=fatal_ack;return 0;
}
static int msg_free(unsigned id,void *msg){(void)id;(void)msg;return 0;}
static void patch_plt(unsigned off,void *fn){unsigned *p=(void *)(native+off);p[0]=0xe51ff004;p[1]=(unsigned)fn;}
static void load_native(void) {
 native=(void *)sc6(192,0,65536,7,0x22,-1,0);assert((long)native>0);
 assert(read_file_all("/test/net-flat.bin",native,65536)>0);
 patch_plt(0x2b00,trace);patch_plt(0x2c38,trace);patch_plt(0x2c94,native_umount);
 patch_plt(0x301c,native_errno);patch_plt(0x2c0c,memset);patch_plt(0x2ff4,delay);
 patch_plt(0x2d3c,msg_alloc);patch_plt(0x3034,msg_send);patch_plt(0x304c,msg_free);
 assert(SC(0xf0002,native,native+65536,0)==0);
}
static int unmount_native(void) {
 ATTEMPTS=BUSY=DELAYS=FATAL=0;
 return ((int (*)(void *))(native+0x3bd5))(0);
}
static void remount(void) {
 assert(sc6(21,(long)"none",(long)"/tmp_network",(long)"tmpfs",0x480,(long)"size=1024k",0)==0);
}

#define CALL(n,a,b,c) sc6(n,(long)(a),(long)(b),(long)(c),0,0,0)
static int read_all(long fd,uint8_t *out,u32 cap) {
 if(fd<0)return fd;long n=SC(3,fd,out,cap);uint8_t extra;
 if(n==cap && SC(3,fd,&extra,1)>0)n=-27;SC(6,fd,0,0);return n;
}
static int replace_file(const char *p,const char *t,const uint8_t *d,u32 n){return lcd_swrite(p,t,LCD_RPC_ROOT,d,n);}
#include "zv1_lcd_runtime.c"
int main(void) {
 writes=(void *)sc6(192,0,4096,3,0x21,-1,0);assert((long)writes>0);load_native();
 lcd_memfd=SC(5,"/dev/mem",2,0);assert(lcd_memfd>=0);
 im_pid=SC(2,0,0,0);assert(im_pid>=0);if(!im_pid){for(;;)SC(29,0,0,0);}
 monitored_pid=im_pid;
 for(unsigned enabled=0;enabled<2;enabled++) {
  fixture();LcdConfig cfg;assert(!lcd_read_config(&cfg));cfg.enabled=enabled;cfg.crc=zvp_cal_crc32(&cfg,sizeof(cfg)-4);
  assert(!lcd_swrite(LCD_CONFIG_PATH,LCD_CONFIG_PATH ".new","/setting/zvc",&cfg,sizeof(cfg)));
  int child=spawn_service();wait_ready();
  lcd_load();assert(!lcd_error && lcd_service_alive());
  const LcdSocketAddress client_endpoint=LCD_CLIENT_ADDRESS;
  long client=SC(281,1,0x80002,0);assert(client>=0);
  assert(!SC(282,client,&client_endpoint,sizeof(client_endpoint)));
  assert(lcd_send(lcd_config,0)==-98); /* another client owns the transaction */
  assert(!unmount_native() && !FATAL);remount();wait_ready();
  SC(6,client,0,0);assert(!lcd_send(lcd_config,0));
  puts("NATIVE_CLIENT_EXCLUSION_WITHOUT_MOUNT_PIN_PASS");
  int duplicate=spawn_service();msleep(500);assert(status().pid==(unsigned)child);
  assert(!SC(37,duplicate,15,0));assert(reap(duplicate)==0);
  /* A duplicate must not publish pid=0 over the live owner's status. */
  assert(status().pid==(unsigned)child);
  for(unsigned cycle=0;cycle<20;cycle++) {
   assert(!unmount_native() && BUSY<50 && !FATAL);msleep(350);remount();
   wait_ready();assert(status().pid==(unsigned)child && !status().error);
   lcd_load();assert(!lcd_error && lcd_service_alive());assert(!lcd_send(lcd_config,0));
   assert(file_exists(LCD_JOURNAL));
   if(enabled)correct_calibration();else assert(!changed());
   puts(enabled?"NATIVE_SOCKET_ON_RESUME_PASS":"NATIVE_SOCKET_OFF_RESUME_PASS");
  }
  graceful(child);assert(!changed());assert(!lcd_service_alive());assert(!unmount_native());remount();
 }
 SC(37,im_pid,9,0);assert((reap(im_pid)&127)==9);
 puts("LCD_QEMU_PASS");return 0;
}
__attribute__((noreturn)) void _start(void){SC(1,main(),0,0);for(;;){}}
