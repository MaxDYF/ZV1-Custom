/* SPDX-License-Identifier: MIT
 * Uses the upstream SD transaction's validated staging/rollback engine.
 * Appended to sd_update.c by the ZV-1 build; never mounts SD or opens popups.
 */
#include "builtin_packs.h"
#include "zv1_menu_ui.h"

#define ZV1_CHEVRON " >"

static int system_render(u32 button, u32 marker, u32 set_dir);
static void system_refresh_heading(u32 ctx, u32 menu, u32 set_dir, u32 code);
static u32 library_set_dir;

static uint8_t active_pack_known;
static uint8_t active_pack_id; /* 0=original18, 1=sigma4, 2=fuji12, 3=custom */
static i32 switch_error;
static u32 row_buttons[ZV1_DASHBOARD_ROWS];
static u32 row_buttons_menu;
static u32 row_buttons_gen;

static int identify_bundle_bytes(const uint8_t *buf, int size)
{
    if (size < (int)(BUNDLE_HEADER + 4u))
        return -1;
    u32 digest = zvc_le32(buf + size - 4);
    if (zvc_crc32(buf, (u32)size - 4u) != digest)
        return -1;
    for (u32 i = 0; i < 3u; i++) {
        if ((u32)size == builtin_sizes[i] && digest == builtin_digests[i] &&
            zvc_bytes_equal(buf, builtin_bytes[i], (u32)size))
            return (int)i;
    }
    return 3;
}

static void ensure_active_pack_known(void)
{
    if (active_pack_known)
        return;
    int size = read_all(CALL(5, ZVC_LOOK_PATH, O_NOFOLLOW, 0),
                        preview.previous, BUNDLE_MAX);
    int id = identify_bundle_bytes(preview.previous, size);
    active_pack_id = (uint8_t)(id >= 0 ? id : 3);
    active_pack_known = 1u;
}

static char *append_str(char *dst, const char *src)
{
    while (*src)
        *dst++ = *src++;
    *dst = 0;
    return dst;
}

/* Avoid / and % on 10 in freestanding ARM so libgcc __aeabi_uidiv is never linked. */
static char *append_uint(char *dst, u32 n)
{
    char digits[10];
    u32 count = 0;
    do {
        u32 q = 0;
        while (n >= 10u) {
            n -= 10u;
            q++;
        }
        digits[count++] = (char)('0' + n);
        n = q;
    } while (n != 0u && count < sizeof(digits));
    while (count > 0u)
        *dst++ = digits[--count];
    *dst = 0;
    return dst;
}

static char *append_signed(char *dst, i32 v)
{
    if (v == 0)
        return append_str(dst, "\xc2\xb1" "0");
    if (v > 0) {
        *dst++ = '+';
        return append_uint(dst, (u32)v);
    }
    *dst++ = '-';
    return append_uint(dst, (u32)(-v));
}

static void format_strength(char *dst, u32 s10)
{
    if (s10 >= 1u && s10 <= 10u) {
        dst = append_uint(dst, s10 * 10u);
        *dst++ = '%';
        *dst = 0;
    } else {
        append_str(dst, "--");
    }
}

static void format_tone_pair(char *dst, i32 hi, i32 sh)
{
    dst = append_signed(dst, hi);
    *dst++ = '/';
    append_signed(dst, sh);
}

static void format_pack_label(char *dst, const LvState *live)
{
    if (switch_error == -28) {
        append_str(dst, "\xe9\x9c\x80\xe5\x86\xb7\xe5\x90\xaf\xe5\x8a\xa8\xe5\x86\x8d\xe5\x88\x87"); /* 需冷启动再切 */
        return;
    }
    if (switch_error != 0) {
        append_str(dst, "\xe5\x88\x87\xe6\x8d\xa2\xe5\xa4\xb1\xe8\xb4\xa5"); /* 切换失败 */
        return;
    }
    u32 count = live->num_slots > 1u ? live->num_slots - 1u : 0u;
    if (active_pack_id == 0u)
        dst = append_str(dst, "\xe5\x8e\x9f\xe9\xa1\xb9\xe7\x9b\xae 18 \xe6\xac\xbe"); /* 原项目 18 款 */
    else if (active_pack_id == 1u)
        dst = append_str(dst, "\xe9\x80\x82\xe9\xa9\xac 4 \xe6\xac\xbe"); /* 适马 4 款 */
    else if (active_pack_id == 2u)
        dst = append_str(dst, "\xe5\xaf\x8c\xe5\xa3\xab 12 \xe6\xac\xbe"); /* 富士 12 款 */
    else {
        dst = append_str(dst, "\xe8\x87\xaa\xe5\xae\x9a\xe4\xb9\x89 "); /* 自定义  */
        dst = append_uint(dst, count);
        dst = append_str(dst, " \xe6\xac\xbe"); /* 款 */
    }
    append_str(dst, ZV1_CHEVRON);
}

static const char *row_title(u32 row_idx)
{
    switch (row_idx) {
    case 0u: return "\xe8\x87\xaa\xe5\xae\x9a\xe4\xb9\x89 LUT";          /* 自定义 LUT */
    case 1u: return "\xe6\xbb\xa4\xe9\x95\x9c\xe5\xbc\xba\xe5\xba\xa6";  /* 滤镜强度 */
    case 2u: return "\xe5\xaf\xb9\xe6\xaf\x94\xe5\xba\xa6";              /* 对比度 */
    case 3u: return "\xe9\xa5\xb1\xe5\x92\x8c\xe5\xba\xa6";              /* 饱和度 */
    case 4u: return "\xe9\xab\x98\xe5\x85\x89/\xe9\x98\xb4\xe5\xbd\xb1"; /* 高光/阴影 */
    case 5u: return "\xe5\xb8\xb8\xe7\x94\xa8\xe6\xbb\xa4\xe9\x95\x9c";  /* 常用滤镜 */
    default: return 0;
    }
}

static int marker_to_row(u32 resid)
{
    switch (resid) {
    case ZV1_MARKER_LOOK:       return 0;
    case ZV1_MARKER_STRENGTH:   return 1;
    case ZV1_MARKER_CONTRAST:   return 2;
    case ZV1_MARKER_SATURATION: return 3;
    case ZV1_MARKER_TONE:       return 4;
    case ZV1_MARKER_PACK:       return 5;
    default:                    return -1;
    }
}

static void render_row_labels(const LvState *live, u32 button, u32 row_idx,
                              u32 set_dir_addr, int write_title)
{
    if (!live || !button || !set_dir_addr || row_idx >= ZV1_DASHBOARD_ROWS)
        return;
    void (*set_dir)(u32, const char *) = (void (*)(u32, const char *))set_dir_addr;
    if (write_title) {
        const char *title = row_title(row_idx);
        if (title)
            set_dir(button + 0x7C8u, title);
    }

    char val_buf[40];
    const char *val = 0;
    u32 sel = live->saved_sel;
    int active = (sel != 0u && sel < live->num_slots);

    if (row_idx == 0u) {
        if (active)
            val = live->look_names[sel];
        else if (!write_title)
            val = "\xe5\x85\xb3\xe9\x97\xad"; /* 关闭 */
    } else if (row_idx == 1u) {
        if (active) {
            format_strength(val_buf, live->adjust[sel].strength10);
            val = val_buf;
        } else {
            val = "\xe5\x85\x88\xe9\x80\x89\xe6\xbb\xa4\xe9\x95\x9c"; /* 先选滤镜 */
        }
    } else if (row_idx == 2u) {
        if (active) {
            append_signed(val_buf, live->adjust[sel].contrast);
            val = val_buf;
        } else {
            val = "--";
        }
    } else if (row_idx == 3u) {
        if (active) {
            append_signed(val_buf, live->adjust[sel].saturation);
            val = val_buf;
        } else {
            val = "--";
        }
    } else if (row_idx == 4u) {
        if (active) {
            format_tone_pair(val_buf, live->adjust[sel].highlights,
                             live->adjust[sel].shadows);
            val = val_buf;
        } else {
            val = "--";
        }
    } else if (row_idx == 5u) {
        ensure_active_pack_known();
        format_pack_label(val_buf, live);
        val = val_buf;
    }

    if (val)
        set_dir(button + 0xB60u, val);
}

static void clear_cached_buttons(void)
{
    for (u32 i = 0; i < ZV1_DASHBOARD_ROWS; i++)
        row_buttons[i] = 0u;
    row_buttons_menu = 0u;
    row_buttons_gen = 0u;
}

__attribute__((noinline))
static void menu_row_impl(const LvState *live, u32 ctx, u32 button, u32 resid, u32 set_dir)
{
    if (set_dir && !library_set_dir)
        library_set_dir = set_dir;
    if (button && set_dir && system_render(button, resid, set_dir)) {
        if (ctx) {
            u32 menu = *(const u32 *)(ctx + ZV1_DA_LAST_MENU);
            system_refresh_heading(ctx, menu, set_dir, resid);
        }
        return;
    }
    if (button == 0u && resid == 0u) {
        clear_cached_buttons();
        return;
    }
    int row_idx = marker_to_row(resid);
    if (row_idx < 0 || !live || live->magic != LUT_MAGIC || !set_dir)
        return;
    u32 menu = 0u;
    if (ctx) {
        menu = *(const u32 *)(ctx + ZV1_DA_LAST_MENU);
        u32 gen = *(const u32 *)(ctx + ZV1_DA_MENU_GEN);
        if (menu != row_buttons_menu || gen != row_buttons_gen) {
            clear_cached_buttons();
            row_buttons_menu = menu;
            row_buttons_gen = gen;
        }
    }
    row_buttons[(u32)row_idx] = button;
    render_row_labels(live, button, (u32)row_idx, set_dir, 1);
    if (row_idx == 0 && ctx && menu)
        system_refresh_heading(ctx, menu, set_dir, ZV1_MARKER_LOOK);
}

__attribute__((visibility("hidden"), target("arm")))
void zvc_menu_row(const LvState *live, u32 ctx, u32 button, u32 resid, u32 set_dir)
{
    menu_row_impl(live, ctx, button, resid, set_dir);
}

static int cached_menu_live(u32 ctx, u32 menu, u32 set_dir)
{
    if (!set_dir || !ctx || !menu)
        return 0;
    return menu == row_buttons_menu &&
           *(const u32 *)(ctx + ZV1_DA_MENU_GEN) == row_buttons_gen;
}
