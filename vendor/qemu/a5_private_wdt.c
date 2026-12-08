/* ARM DDI0434B9.4 diagnostic watchdog; GPL-2.0-or-later.
 * External Sony WDRESETREQ routing and debug clock pause remain unsupported. */
#include "qemu/osdep.h"
#include "hw/sysbus.h"
#include "hw/hw.h"
#include "hw/irq.h"
#include "hw/ptimer.h"
#include "hw/qdev-properties.h"
#include "hw/core/cpu.h"
#include "cpu.h"
#include "qemu/log.h"
#include "qapi/error.h"
#define TYPE_PRIVATE_WDT "a5_private_wdt_observe"
typedef struct PrivateWdt PrivateWdt;
typedef struct WdtCore {
    PrivateWdt *owner;
    uint32_t index, control, status, resetstat, unlock;
    ptimer_state *timer;
    qemu_irq irq;
    MemoryRegion mmio;
} WdtCore;
struct PrivateWdt { SysBusDevice parent; uint32_t num_cpu, freq; WdtCore core[4]; MemoryRegion mmio; };
static void wdt_bad(WdtCore *c, const char *reason, hwaddr addr, uint64_t value)
{
    qemu_log_mask(LOG_UNIMP, "a5-wdt unsupported %s cpu=%u pc=%" PRIx64 " offset=%" HWADDR_PRIx " value=%" PRIx64 " control=%08x load=%" PRIu64 " count=%" PRIu64 " freq=%u\n", reason, c->index, current_cpu ? (uint64_t)ARM_CPU(current_cpu)->env.regs[15] : 0, addr, value, c->control, ptimer_get_limit(c->timer), ptimer_get_count(c->timer), c->owner->freq);
}
static void wdt_irq(WdtCore *c) { qemu_set_irq(c->irq, c->status && (c->control & 4) && !(c->control & 8)); }
static void wdt_tick(void *opaque)
{
    WdtCore *c=opaque;
    if (c->control & 8) { c->resetstat=1; wdt_bad(c,"Sony WDRESETREQ route",0,0); }
    else { c->status=1; wdt_irq(c); }
}
static uint64_t wdt_read(void *opaque, hwaddr addr, unsigned size)
{
    WdtCore *c=opaque;
    if (size!=4) { wdt_bad(c,"read width",addr,size); return 0; }
    switch(addr) {
    case 0:return ptimer_get_limit(c->timer);
    case 4:return ptimer_get_count(c->timer);
    case 8:return c->control;
    case 12:return c->status;
    case 16:return c->resetstat;
    default:wdt_bad(c,"read offset",addr,0);return 0;
    }
}
static void wdt_write(void *opaque, hwaddr addr, uint64_t value, unsigned size)
{
    WdtCore *c=opaque; uint32_t div=((value>>8)&255)+1;
    uint32_t pending=c->unlock; c->unlock=0;
    if(size!=4) { wdt_bad(c,"write width",addr,value);return; }
    if(addr==20) {
        if(value==0x12345678) { c->unlock=1; }
        else if(value==0x87654321 && pending) {
            c->control &= ~8U;
            ptimer_transaction_begin(c->timer);
            ptimer_stop(c->timer);
            if(c->control&1) { ptimer_run(c->timer, !(c->control&2)); }
            ptimer_transaction_commit(c->timer);
            wdt_irq(c);
        }
        return;
    }
    if(addr==16) { c->resetstat &= ~(value&1);return; }
    if(addr==12) { c->status &= ~(value&1);wdt_irq(c);return; }
    if(addr==4 && (c->control&8)) { return; } /* Architectural write inaccessible. */
    if(addr!=0 && addr!=4 && addr!=8) { wdt_bad(c,"write offset",addr,value);return; }
    if(addr==8 && (value & ~0xff0fULL)) { wdt_bad(c,"control reserved",addr,value);return; }
    if(addr==8 && c->owner->freq % div) { wdt_bad(c,"nonintegral tick frequency",addr,value);return; }
    ptimer_transaction_begin(c->timer);
    if(addr==0) { ptimer_set_limit(c->timer,value,1); }
    else if(addr==4) { ptimer_set_count(c->timer,value); }
    else {
        ptimer_stop(c->timer);
        c->control=(value&0xff0f)|(c->control&8);
        ptimer_set_freq(c->timer,c->owner->freq/div);
    }
    if(c->control&1) { ptimer_run(c->timer, (c->control&8) || !(c->control&2)); }
    else { ptimer_stop(c->timer); }
    ptimer_transaction_commit(c->timer);wdt_irq(c);
}
static WdtCore *wdt_current(PrivateWdt *s)
{
    unsigned i=current_cpu ? current_cpu->cpu_index : 0;
    if(i>=s->num_cpu) { hw_error("a5-wdt invalid core%u",i); }
    return &s->core[i];
}
static uint64_t wdt_alias_read(void *o,hwaddr a,unsigned z) { return wdt_read(wdt_current(o),a,z); }
static void wdt_alias_write(void *o,hwaddr a,uint64_t v,unsigned z) { wdt_write(wdt_current(o),a,v,z); }
static const MemoryRegionOps wdt_ops={.read=wdt_read,.write=wdt_write,.endianness=DEVICE_LITTLE_ENDIAN,.valid.min_access_size=4,.valid.max_access_size=4};
static const MemoryRegionOps alias_ops={.read=wdt_alias_read,.write=wdt_alias_write,.endianness=DEVICE_LITTLE_ENDIAN,.valid.min_access_size=4,.valid.max_access_size=4};
static void wdt_normal_reset(DeviceState *dev)
{
    PrivateWdt *s=(PrivateWdt*)dev; unsigned i;
    for(i=0;i<s->num_cpu;i++) {
        WdtCore *c=&s->core[i]; c->control=c->status=c->unlock=0;
        /* RESETSTAT survives ordinary core reset; separate nWDRESET is not wired. */
        ptimer_transaction_begin(c->timer);ptimer_stop(c->timer);ptimer_set_freq(c->timer,s->freq);ptimer_set_limit(c->timer,0,1);ptimer_transaction_commit(c->timer);wdt_irq(c);
    }
}
static void wdt_realize(DeviceState *dev,Error **errp)
{
    PrivateWdt *s=(PrivateWdt*)dev; SysBusDevice *b=SYS_BUS_DEVICE(dev); unsigned i;
    if(!s->freq || s->num_cpu<1 || s->num_cpu>4) { error_setg(errp,"a5-wdt requires1..4 CPUs and frequency");return; }
    memory_region_init_io(&s->mmio,OBJECT(dev),&alias_ops,s,"a5-wdt-current",0x20);sysbus_init_mmio(b,&s->mmio);
    for(i=0;i<s->num_cpu;i++) {
        WdtCore *c=&s->core[i];c->owner=s;c->index=i;
        c->timer=ptimer_init(wdt_tick,c,PTIMER_POLICY_NO_IMMEDIATE_TRIGGER | PTIMER_POLICY_NO_COUNTER_ROUND_DOWN);
        ptimer_transaction_begin(c->timer);ptimer_set_freq(c->timer,s->freq);ptimer_transaction_commit(c->timer);
        memory_region_init_io(&c->mmio,OBJECT(dev),&wdt_ops,c,"a5-wdt-core",0x20);sysbus_init_mmio(b,&c->mmio);sysbus_init_irq(b,&c->irq);
    }
}
static Property wdt_properties[]={DEFINE_PROP_UINT32("num-cpu",PrivateWdt,num_cpu,1),DEFINE_PROP_UINT32("freq",PrivateWdt,freq,264000000),DEFINE_PROP_END_OF_LIST()};
static void wdt_class(ObjectClass *klass,void *data) { DeviceClass *dc=DEVICE_CLASS(klass);dc->realize=wdt_realize;dc->reset=wdt_normal_reset;device_class_set_props(dc,wdt_properties); }
static const TypeInfo wdt_info={.name=TYPE_PRIVATE_WDT,.parent=TYPE_SYS_BUS_DEVICE,.instance_size=sizeof(PrivateWdt),.class_init=wdt_class};
static void wdt_register(void) { type_register_static(&wdt_info); }
type_init(wdt_register)
