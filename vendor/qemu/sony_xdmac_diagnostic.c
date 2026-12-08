/* Diagnostic subset, not a complete Sony XDMAC hardware model.
 * Evidence and intentional limitations: INTEGRATION.txt in this directory.
 * No inferred DES readback, reset route, bandwidth or BAM master identity.
 */
#include "qemu/osdep.h"
#include "hw/sysbus.h"
#include "hw/irq.h"
#include "hw/hw.h"
#include "exec/address-spaces.h"
#include "exec/memory.h"
#include "qemu/main-loop.h"
#include "qemu/module.h"

#define TYPE_SONY_XDMAC_DIAGNOSTIC "sony-xdmac-diagnostic"
#define XDMAC(obj) OBJECT_CHECK(XdmacState, (obj), TYPE_SONY_XDMAC_DIAGNOSTIC)
#define CHANNELS 4
/* Resource bound of the diagnostic, not a claimed silicon limit. */
#define MAX_COPY (64ULL * 1024 * 1024)

typedef struct XdmacState XdmacState;
typedef struct XdmacChannel {
    XdmacState *parent;
    unsigned index;
    uint32_t words[6];
    unsigned programmed;
    bool dpc_programmed;
    bool busy;
    uint32_t status;
    uint32_t source, destination;
    uint64_t length;
    QEMUBH *bh;
} XdmacChannel;

struct XdmacState {
    SysBusDevice parent_obj;
    MemoryRegion mmio;
    qemu_irq irq[CHANNELS];
    bool configured;
    XdmacChannel channel[CHANNELS];
};

/* A single resolved ordinary writable RAM region is intentionally required.
 * memory_region_find refs its result; release on every path.
 */
static bool xdmac_ram_span(uint32_t address, uint64_t length,
                           uint64_t *backing)
{
    MemoryRegionSection sec;
    bool valid;

    if (!length || length > MAX_COPY ||
        (uint64_t)address + length > (1ULL << 32)) {
        return false;
    }
    sec = memory_region_find(get_system_memory(), address, length);
    valid = sec.mr &&
        sec.offset_within_address_space == address &&
        int128_ge(sec.size, int128_make64(length)) &&
        memory_region_is_ram(sec.mr) &&
        !sec.readonly && !sec.mr->readonly && !sec.mr->rom_device &&
        !memory_region_is_rom(sec.mr) &&
        !memory_region_is_ram_device(sec.mr);
    if (valid) {
        uint64_t base = memory_region_get_ram_addr(sec.mr);
        uint64_t offset = sec.offset_within_region;
        valid = offset <= UINT64_MAX - base &&
                length <= UINT64_MAX - (base + offset);
        if (valid) {
            *backing = base + offset;
        }
    }
    if (sec.mr) {
        memory_region_unref(sec.mr);
    }
    return valid;
}

static bool xdmac_ram_pair(uint32_t source, uint32_t destination,
                          uint64_t length)
{
    uint64_t source_backing, destination_backing;
    if (!xdmac_ram_span(source, length, &source_backing) ||
        !xdmac_ram_span(destination, length, &destination_backing)) {
        return false;
    }
    /* Global RAM offsets also catch disjoint bus aliases of identical RAM. */
    return !(source_backing < destination_backing + length &&
             destination_backing < source_backing + length);
}

static void xdmac_complete(void *opaque)
{
    XdmacChannel *ch = opaque;
    uint8_t *buffer;
    MemTxResult result;

    if (!ch->busy) {
        hw_error("sony-xdmac-diagnostic: internal completion without start");
    }
    /* Revalidate mapping in the BH before either memory operation. */
    if (!xdmac_ram_pair(ch->source, ch->destination, ch->length)) {
        hw_error("sony-xdmac-diagnostic: RAM map changed for channel %u",
                 ch->index);
    }
    buffer = g_malloc(ch->length);
    result = address_space_read(&address_space_memory, ch->source,
                                MEMTXATTRS_UNSPECIFIED, buffer, ch->length);
    if (result != MEMTX_OK) {
        g_free(buffer);
        hw_error("sony-xdmac-diagnostic: RAM read failed channel %u",
                 ch->index);
    }
    result = address_space_write(&address_space_memory, ch->destination,
                                 MEMTXATTRS_UNSPECIFIED, buffer, ch->length);
    g_free(buffer);
    if (result != MEMTX_OK) {
        hw_error("sony-xdmac-diagnostic: RAM write failed channel %u",
                 ch->index);
    }
    /* Only successful actual data movement publishes normal completion. */
    ch->busy = false;
    ch->status = 8;
    qemu_set_irq(ch->parent->irq[ch->index], 1);
}

static void xdmac_start(XdmacChannel *ch, uint32_t value)
{
    uint64_t length = (uint64_t)ch->words[0] + 1;
    uint64_t source = ch->words[1], destination = ch->words[2];

    if (!ch->parent->configured || ch->busy || ch->status ||
        ch->programmed != 0x3f || !ch->dpc_programmed ||
        value != 0x11108003 || ch->words[3] != 0x00030f00 ||
        ch->words[4] != 0x00030f00 || ch->words[5] != 0 ||
        !xdmac_ram_pair(source, destination, length)) {
        hw_error("sony-xdmac-diagnostic: unsupported start channel %u "
                 "DES=%08x TBC=%08x SSA=%08x DSA=%08x "
                 "SAC=%08x DAC=%08x DCC=%08x busy=%d status=%x",
                 ch->index, value, ch->words[0], ch->words[1], ch->words[2],
                 ch->words[3], ch->words[4], ch->words[5], ch->busy, ch->status);
    }
    ch->source = source;
    ch->destination = destination;
    ch->length = length;
    ch->busy = true;
    ch->programmed = 0;
    ch->dpc_programmed = false;
    /* Idealized asynchronous scheduling; no silicon timing claim. */
    qemu_bh_schedule(ch->bh);
}

static XdmacChannel *xdmac_decode(XdmacState *s, hwaddr offset,
                                  unsigned size, unsigned *reg)
{
    unsigned channel;
    if (size != 4 || (offset & 3) || offset < 0x10) {
        hw_error("sony-xdmac-diagnostic: unsupported access offset=%" HWADDR_PRIx
                 " width=%u", offset, size);
    }
    channel = (offset - 0x10) / 0x30;
    *reg = (offset - 0x10) % 0x30;
    if (channel >= CHANNELS || *reg > 0x20) {
        hw_error("sony-xdmac-diagnostic: unknown register offset=%" HWADDR_PRIx,
                 offset);
    }
    return &s->channel[channel];
}

static uint64_t xdmac_read(void *opaque, hwaddr offset, unsigned size)
{
    XdmacState *s = opaque;
    unsigned reg;
    XdmacChannel *ch = xdmac_decode(s, offset, size, &reg);
    if (reg != 0x20) {
        hw_error("sony-xdmac-diagnostic: unproven readback offset=%" HWADDR_PRIx,
                 offset);
    }
    return ch->status;
}

static void xdmac_write(void *opaque, hwaddr offset,
                         uint64_t value, unsigned size)
{
    XdmacState *s = opaque;
    XdmacChannel *ch;
    unsigned reg, i;

    if (offset == 0 && size == 4 &&
        (value == 0x10000000 || value == 0x11000000)) {
        for (i = 0; i < CHANNELS; i++) {
            if (s->channel[i].busy || s->channel[i].status) {
                hw_error("sony-xdmac-diagnostic: unit configure while active");
            }
        }
        s->configured = true;
        return;
    }
    ch = xdmac_decode(s, offset, size, &reg);
    if (ch->busy) {
        hw_error("sony-xdmac-diagnostic: write while busy channel %u", ch->index);
    }
    if (reg == 0x20) {
        if (value != 0) {
            hw_error("sony-xdmac-diagnostic: unsupported DSD acknowledgement");
        }
        ch->status = 0;
        /* Explicit diagnostic IRQ lifecycle convention; see evidence label. */
        qemu_set_irq(s->irq[ch->index], 0);
        return;
    }
    if (ch->status) {
        hw_error("sony-xdmac-diagnostic: reprogram before acknowledgement");
    }
    if (reg <= 0x14) {
        ch->words[reg / 4] = value;
        ch->programmed |= 1U << (reg / 4);
    } else if (reg == 0x1c && value == 0x11) {
        ch->dpc_programmed = true;
    } else if (reg == 0x18) {
        xdmac_start(ch, value);
    } else {
        hw_error("sony-xdmac-diagnostic: unsupported write offset=%" HWADDR_PRIx
                 " value=%08" PRIx64, offset, value);
    }
}

static const MemoryRegionOps xdmac_ops = {
    .read = xdmac_read,
    .write = xdmac_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    /* Keep 1/2/8-byte and unaligned transactions intact for hard rejection. */
    .valid = { .min_access_size = 1, .max_access_size = 8, .unaligned = true },
    .impl = { .min_access_size = 1, .max_access_size = 8, .unaligned = true },
};

static void xdmac_reset(DeviceState *dev)
{
    XdmacState *s = XDMAC(dev);
    unsigned i;
    s->configured = false;
    for (i = 0; i < CHANNELS; i++) {
        XdmacChannel *ch = &s->channel[i];
        qemu_bh_cancel(ch->bh);
        memset(ch->words, 0, sizeof(ch->words));
        ch->programmed = 0;
        ch->dpc_programmed = false;
        ch->busy = false;
        ch->status = 0;
        qemu_set_irq(s->irq[i], 0);
    }
}

static void xdmac_init(Object *obj)
{
    XdmacState *s = XDMAC(obj);
    unsigned i;
    memory_region_init_io(&s->mmio, obj, &xdmac_ops, s,
                          TYPE_SONY_XDMAC_DIAGNOSTIC, 0x10000);
    sysbus_init_mmio(SYS_BUS_DEVICE(obj), &s->mmio);
    for (i = 0; i < CHANNELS; i++) {
        s->channel[i].parent = s;
        s->channel[i].index = i;
        s->channel[i].bh = qemu_bh_new(xdmac_complete, &s->channel[i]);
        sysbus_init_irq(SYS_BUS_DEVICE(obj), &s->irq[i]);
    }
}

static void xdmac_finalize(Object *obj)
{
    XdmacState *s = XDMAC(obj);
    unsigned i;
    for (i = 0; i < CHANNELS; i++) {
        qemu_bh_delete(s->channel[i].bh);
    }
}

static void xdmac_class_init(ObjectClass *klass, void *data)
{
    DeviceClass *dc = DEVICE_CLASS(klass);
    dc->reset = xdmac_reset;
    dc->user_creatable = false;
    /* Deliberately no migration contract for this isolated diagnostic. */
}

static const TypeInfo xdmac_type = {
    .name = TYPE_SONY_XDMAC_DIAGNOSTIC,
    .parent = TYPE_SYS_BUS_DEVICE,
    .instance_size = sizeof(XdmacState),
    .instance_init = xdmac_init,
    .instance_finalize = xdmac_finalize,
    .class_init = xdmac_class_init,
};

static void xdmac_register_types(void)
{
    type_register_static(&xdmac_type);
}
type_init(xdmac_register_types)
