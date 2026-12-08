/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Original grm_gles register-control subset; no GPU engine or completion. */
#include "qemu/osdep.h"
#include "hw/sysbus.h"
#include "qemu/log.h"
#include "qemu/module.h"
#include "migration/vmstate.h"
#define TYPE_GLES_CLOCK_CONFIG "zv1_gles_clock_config"
typedef struct GlesClockConfig GlesClockConfig;
typedef struct { GlesClockConfig *state; unsigned index; } GlesClockPort;
struct GlesClockConfig {
    SysBusDevice parent;
    MemoryRegion mmio[6];
    GlesClockPort ports[6];
    uint32_t state[6];
};
static MemTxResult config_read(void *opaque, hwaddr offset, uint64_t *value,
                              unsigned size, MemTxAttrs attrs)
{
    GlesClockPort *p = opaque;
    if (size == 4 && offset == 0) {
        *value = p->state->state[p->index];
        return MEMTX_OK;
    }
    qemu_log_mask(LOG_GUEST_ERROR, "gles-clock unsupported read csr=%u offset=%x size=%u\n",
                  p->index, (unsigned)offset, size);
    return MEMTX_ERROR;
}
static MemTxResult config_write(void *opaque, hwaddr offset, uint64_t value,
                               unsigned size, MemTxAttrs attrs)
{
    GlesClockPort *p = opaque;
    uint32_t *state = &p->state->state[p->index];
    uint32_t mask = p->index == 4 ? 0x15 : 0x10;
    if (size != 4 || value > UINT32_MAX) { goto bad; }
    if (p->index < 4) {
        if (offset || ((value ^ *state) & ~UINT64_C(0xf)) ||
            ((value & 0xf) != 6 && (value & 0xf) != 7)) { goto bad; }
        *state = value;
    } else {
        if ((offset != 0 && offset != 4) || (value & ~((uint64_t)mask))) { goto bad; }
        if (offset == 0) { *state |= value; }
        else { *state &= ~value; }
    }
    return MEMTX_OK;
bad:
    qemu_log_mask(LOG_GUEST_ERROR, "gles-clock unsupported write csr=%u offset=%x size=%u value=%" PRIx64 "\n",
                  p->index, (unsigned)offset, size, value);
    return MEMTX_ERROR;
}
static const MemoryRegionOps config_ops = {
    .read_with_attrs=config_read, .write_with_attrs=config_write,
    .endianness=DEVICE_LITTLE_ENDIAN,
    .valid.min_access_size=4, .valid.max_access_size=4, .valid.unaligned=false,
};
static void config_reset(DeviceState *dev)
{
    GlesClockConfig *s = OBJECT_CHECK(GlesClockConfig, dev, TYPE_GLES_CLOCK_CONFIG);
    unsigned i;
    /* Explicit simulated initial values, not silicon reset evidence. */
    for (i=0; i<6; i++) { s->state[i] = i<4 ? 7 : 0; }
}
static const VMStateDescription config_vmstate = {
    .name=TYPE_GLES_CLOCK_CONFIG, .version_id=1, .minimum_version_id=1,
    .fields=(VMStateField[]){VMSTATE_UINT32_ARRAY(state,GlesClockConfig,6),VMSTATE_END_OF_LIST()}
};
static void config_init(Object *obj)
{
    GlesClockConfig *s = OBJECT_CHECK(GlesClockConfig,obj,TYPE_GLES_CLOCK_CONFIG);
    unsigned i;
    for(i=0;i<6;i++) {
        s->ports[i].state=s; s->ports[i].index=i;
        memory_region_init_io(&s->mmio[i],obj,&config_ops,&s->ports[i],
                              TYPE_GLES_CLOCK_CONFIG,i<4?4:8);
        sysbus_init_mmio(SYS_BUS_DEVICE(s),&s->mmio[i]);
    }
}
static void config_class(ObjectClass *klass, void *data)
{
    DeviceClass *dc=DEVICE_CLASS(klass);
    dc->reset=config_reset; dc->vmsd=&config_vmstate;
}
static const TypeInfo config_type={.name=TYPE_GLES_CLOCK_CONFIG,.parent=TYPE_SYS_BUS_DEVICE,
    .instance_size=sizeof(GlesClockConfig),.instance_init=config_init,.class_init=config_class};
static void register_config(void) { type_register_static(&config_type); }
type_init(register_config)
