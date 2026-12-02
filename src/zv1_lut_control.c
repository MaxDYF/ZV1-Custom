/* Freestanding ARM CLI for a temporary ZV-1 LUT session. No autostart writes. */
#include "dyn_look.h"
#ifdef ZV1_INSTALLED
#include "zvc_boot/look_bundle.h"
#endif

extern void zv1_load_bundle(const char *path);

static long call(long nr, long a, long b, long c)
{
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = nr;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
}

static int equal(const char *a, const char *b)
{
    while (*a && *a == *b) { a++; b++; }
    return *a == *b;
}

static void message(const char *s)
{
    unsigned n = 0;
    while (s[n]) n++;
    call(4, 1, (long)s, n);
}

#ifdef ZV1_INSTALLED
static int read_fixed(const char *path, void *buffer, unsigned capacity)
{
    long fd=call(5,(long)path,0,0); if(fd<0)return -1;
    unsigned used=0;
    while(used<capacity) {
        long n=call(3,fd,(long)((unsigned char *)buffer+used),capacity-used);
        if(n==-4)continue;
        if(n<0){call(6,fd,0,0);return -1;}
        if(!n)break;
        used+=(unsigned)n;
    }
    call(6,fd,0,0);return used;
}

static long restore_saved(void)
{
    static unsigned char bundle[BUNDLE_MAX];
    static LvState view;
    ZvcConfigState config;
    uint32_t digest;
    int n=read_fixed("/setting/zvc/zve10_looks.bin",bundle,sizeof(bundle));
    if(zvc_parse_bundle(bundle,n,&view,&digest))return -22;
    unsigned selected=9; char text[8];
    n=read_fixed("/setting/zvc/selected.txt",text,sizeof(text));
    if(n>0){selected=0;for(int i=0;i<n&&text[i]>='0'&&text[i]<='9';i++)selected=selected*10+(text[i]-'0');}
    if(selected>=view.num_slots)selected=0;
    ZvcLookAdjust adjust=view.adjust[selected];
    if(read_fixed("/setting/zvc/zvc.cfg",&config,sizeof(config))==sizeof(config)&&zvc_cfg_valid(&config)) {
        if(!config.selected_id[0])selected=0;
        for(unsigned i=1;i<view.num_slots;i++)if(zvc_id_equal(config.selected_id,view.look_ids[i]))selected=i;
        adjust=view.adjust[selected];
        if(selected)for(unsigned j=0;j<ZVC_VISIBLE_LOOKS;j++)
            if(zvc_id_equal(config.looks[j].id,view.look_ids[selected])&&zvc_adjust_valid(config.looks[j].adjust)) {
                adjust=config.looks[j].adjust;break;
            }
    }
    return call(4,ZVC_FD_APPLY,zvc_pack_adjust(adjust),selected);
}
#endif

int zv1_control_main(int argc, char **argv)
{
    long rc;
#ifdef ZV1_INSTALLED
    if(argc==2 && equal(argv[1],"restore")) {
        rc=restore_saved();
        message(rc?"ZV1LUT_CONTROL failed\n":"ZV1LUT_CONTROL success\n");
        return rc?1:0;
    }
#endif
    if (argc == 2 && equal(argv[1], "status")) {
        rc = call(4, 0x7E59, 0, 0);
    } else if (argc == 2 && equal(argv[1], "load")) {
        zv1_load_bundle("/tmp_network/zv1lut/looks.bin");
        return 1;
    } else if (argc == 2 && equal(argv[1], "off")) {
        ZvcLookAdjust adjust = {0, 0, 0, 0, 0, 10};
        rc = call(4, ZVC_FD_APPLY, zvc_pack_adjust(adjust), 0);
    } else if (argc == 3 && equal(argv[1], "apply")) {
        unsigned index = 0;
        const char *p = argv[2];
        if (!*p) return 2;
        while (*p) {
            if (*p < '0' || *p > '9' || index > 18) return 2;
            index = index * 10 + (unsigned)(*p++ - '0');
        }
        if (index < 1 || index > ZVC_VISIBLE_LOOKS) return 2;
        ZvcLookAdjust adjust = {0, 0, 0, 0, 0, 10};
        rc = call(4, ZVC_FD_APPLY, zvc_pack_adjust(adjust), index);
    } else {
        message("Usage: control.elf status|load|off|apply INDEX\n");
        return 2;
    }
    if (rc) {
        message("ZV1LUT_CONTROL failed\n");
        return 1;
    }
    message("ZV1LUT_CONTROL success\n");
    return 0;
}

__attribute__((naked)) void _start(void)
{
    __asm__ volatile(
        "ldr r0, [sp]\n"
        "add r1, sp, #4\n"
        "bl zv1_control_main\n"
        "mov r7, #1\n"
        "svc #0\n"
    );
}
