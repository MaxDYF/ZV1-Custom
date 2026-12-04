/* SPDX-License-Identifier: MIT
 * Fixed-range LCD diagnostic. Opens /dev/mem read-only; no hooks or MMIO.
 * Emits two byte-identical snapshots only after native-code gates pass twice.
 */
#include <stdint.h>
#include "lcd_probe_regions.h"

static uint8_t snapshot[2][LCD_PROBE_BYTES];
static uint8_t output[16 + LCD_REGION_COUNT * 8 + LCD_PROBE_BYTES];

static long syscall3(long number, long a, long b, long c)
{
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = number;
    __asm__ volatile("svc 0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory", "cc");
    return r0;
}

static int same(const uint8_t *a, const uint8_t *b, unsigned n)
{
    for (unsigned i = 0; i < n; ++i) if (a[i] != b[i]) return 0;
    return 1;
}

static int read_at(long fd, uint32_t address, void *data, unsigned size)
{
    if (syscall3(19, fd, address, 0) != (long)address) return -1;
    return syscall3(3, fd, (long)data, size) == (long)size ? 0 : -1;
}

static int gates(long fd)
{
    uint8_t actual[8];
    for (unsigned i = 0; i < LCD_GATE_COUNT; ++i)
        if (read_at(fd, lcd_gates[i].address, actual, 8) ||
            !same(actual, lcd_gates[i].original, 8)) return -1;
    return 0;
}

static void word(unsigned offset, uint32_t value)
{
    for (unsigned i = 0; i < 4; ++i) output[offset+i] = (uint8_t)(value >> (i*8));
}

static int probe(void)
{
    long fd = syscall3(5, (long)"/dev/mem", 0x8000, 0); /* ARM O_RDONLY | O_NOFOLLOW */
    if (fd < 0) return 10;
    int status = 11;
    if (gates(fd)) goto done;
    for (unsigned pass = 0; pass < 2; ++pass) {
        unsigned offset = 0;
        for (unsigned i = 0; i < LCD_REGION_COUNT; ++i) {
            if (read_at(fd, lcd_regions[i].address, snapshot[pass]+offset, lcd_regions[i].size)) {
                status = 12;
                goto done;
            }
            offset += lcd_regions[i].size;
        }
    }
    if (gates(fd)) goto done;
    if (!same(snapshot[0], snapshot[1], LCD_PROBE_BYTES)) { status = 13; goto done; }
    word(0, 0x434c565a); /* ZVLC */
    word(4, 1);
    word(8, LCD_REGION_COUNT);
    word(12, LCD_PROBE_BYTES);
    for (unsigned i = 0; i < LCD_REGION_COUNT; ++i) {
        word(16+i*8, lcd_regions[i].address);
        word(20+i*8, lcd_regions[i].size);
    }
    for (unsigned i = 0; i < LCD_PROBE_BYTES; ++i)
        output[16+LCD_REGION_COUNT*8+i] = snapshot[0][i];
    status = syscall3(4, 1, (long)output, sizeof(output)) == sizeof(output) ? 0 : 14;
done:
    if (syscall3(6, fd, 0, 0) && !status) status = 15;
    return status;
}

__attribute__((noreturn)) void _start(void)
{
    syscall3(1, probe(), 0, 0);
    for (;;) {}
}
