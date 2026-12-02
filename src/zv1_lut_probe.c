/* Read-only kernel diagnostic for the ZV-1 2.01 imaging port. No hooks.
 * Generated zv1_lut_gates.h binds these reads to the audited firmware.
 */
#include <stdint.h>
#include "zv1_lut_gates.h"

extern unsigned long kallsyms_lookup_name(const char *name);
extern int printk(const char *format, ...);

int init_module(void)
{
    long (*read_kernel)(void *, const void *, unsigned long) =
        (void *)kallsyms_lookup_name("probe_kernel_read");
    if (!read_kernel) {
        printk("ZV1LUT_PROBE missing probe_kernel_read\n");
        return -38;
    }
    unsigned char observed[20];
    for (unsigned i = 0; i < sizeof(zv1_gates) / sizeof(*zv1_gates); i++) {
        const struct Zv1Gate *gate = &zv1_gates[i];
        if (read_kernel(observed, (const void *)gate->address, gate->size)) {
            printk("ZV1LUT_PROBE read_failed site=%u\n", i);
            return -14;
        }
        for (unsigned j = 0; j < gate->size; j++) {
            if (observed[j] != gate->original[j]) {
                printk("ZV1LUT_PROBE mismatch site=%u byte=%u got=%02x expected=%02x\n",
                       i, j, observed[j], gate->original[j]);
                return -22;
            }
        }
        printk("ZV1LUT_PROBE match site=%u address=%08lx size=%u\n", i, gate->address, gate->size);
    }
    printk("ZV1LUT_PROBE success gates=4 no_hooks=1\n");
    return 0;
}

void cleanup_module(void)
{
    printk("ZV1LUT_PROBE unloaded\n");
}
