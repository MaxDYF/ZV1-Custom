/* SPDX-License-Identifier: MIT
 * Procedural Sony-style RGBA4444 custom image synthesizer for:
 *  - Tab 7 top-bar icon (0x0205FF00..0x0205FF02): Teal/Cyan accent bar + RGB Film/Palette motif
 *  - View 32 left-belt wireframe badges (0x0205FF10..0x0205FF35): white lo / orange hi
 */
#include "zv1_menu_ui.h"

/* Dimensions aligned to libObj.so GPE 16x8 texture tiling bounds:
 * Tab 7 uses a 96x64 texture with visible artwork inside x=0..89 (matching native 90x64 tabs);
 * View 32 badges use a 64x40 texture centered on the left belt. */
#define ICON_TAB_W   96u
#define ICON_TAB_VIS 90u
#define ICON_TAB_H   64u
#define ICON_BADGE_W 64u
#define ICON_BADGE_H 40u
#define ICON_HDR_SZ  16u /* 4 u32 words (ZV-1 inline type=4 record); pixels start at rec + 16 */

#define RGBA4(r, g, b, a) \
    ((uint16_t)((((u32)(r) & 0xFu) << 12) | (((u32)(g) & 0xFu) << 8) | (((u32)(b) & 0xFu) << 4) | ((u32)(a) & 0xFu)))

typedef void (*libobj_bind_fn)(u32 out, u32 record, u32 arena);
typedef void (*libobj_ctor_fn)(u32 out);

static u32 icon_tab_recs[3][(ICON_HDR_SZ + ICON_TAB_W * ICON_TAB_H * 2u) / 4u];
static uint8_t icon_tab_ready[3];
static u32 icon_badge_recs[19][2][(ICON_HDR_SZ + ICON_BADGE_W * ICON_BADGE_H * 2u) / 4u];
static uint8_t icon_badge_ready[19][2];
static char icon_badge_ids[19][ZVC_LOOK_ID_BYTES];
static uint8_t icon_badge_seen[19];

static void icon_fill_rect(uint16_t *px, u32 stride, u32 x0, u32 y0, u32 x1, u32 y1, uint16_t c)
{
    for (u32 y = y0; y <= y1; y++)
        for (u32 x = x0; x <= x1; x++)
            px[y * stride + x] = c;
}

static void icon_set_px(uint16_t *px, u32 w, u32 h, i32 x, i32 y, uint16_t c)
{
    if (x >= 0 && y >= 0 && (u32)x < w && (u32)y < h)
        px[(u32)y * w + (u32)x] = c;
}

/* 5x7 row-major bitmap font (bits 4..0 = left..right): 0-9, A-Z, +, -, &, space */
static const uint8_t *glyph_5x7(char ch)
{
    static const uint8_t g_spc[7] = {0,0,0,0,0,0,0};
    static const uint8_t g_pls[7] = {0x00,0x04,0x04,0x1F,0x04,0x04,0x00};
    static const uint8_t g_min[7] = {0x00,0x00,0x00,0x1F,0x00,0x00,0x00};
    static const uint8_t g_amp[7] = {0x0C,0x12,0x14,0x08,0x15,0x12,0x0D};
    static const uint8_t g_num[10][7] = {
        {0x0E,0x11,0x13,0x15,0x19,0x11,0x0E}, /* 0 */
        {0x04,0x0C,0x04,0x04,0x04,0x04,0x0E}, /* 1 */
        {0x0E,0x11,0x01,0x06,0x08,0x10,0x1F}, /* 2 */
        {0x1E,0x01,0x01,0x0E,0x01,0x01,0x1E}, /* 3 */
        {0x02,0x06,0x0A,0x12,0x1F,0x02,0x02}, /* 4 */
        {0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E}, /* 5 */
        {0x06,0x08,0x10,0x1E,0x11,0x11,0x0E}, /* 6 */
        {0x1F,0x01,0x02,0x04,0x08,0x08,0x08}, /* 7 */
        {0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E}, /* 8 */
        {0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C}, /* 9 */
    };
    static const uint8_t g_alpha[26][7] = {
        {0x0E,0x11,0x11,0x1F,0x11,0x11,0x11}, /* A */
        {0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E}, /* B */
        {0x0E,0x11,0x10,0x10,0x10,0x11,0x0E}, /* C */
        {0x1E,0x11,0x11,0x11,0x11,0x11,0x1E}, /* D */
        {0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F}, /* E */
        {0x1F,0x10,0x10,0x1E,0x10,0x10,0x10}, /* F */
        {0x0E,0x11,0x10,0x17,0x11,0x11,0x0F}, /* G */
        {0x11,0x11,0x11,0x1F,0x11,0x11,0x11}, /* H */
        {0x0E,0x04,0x04,0x04,0x04,0x04,0x0E}, /* I */
        {0x07,0x02,0x02,0x02,0x12,0x12,0x0C}, /* J */
        {0x11,0x12,0x14,0x18,0x14,0x12,0x11}, /* K */
        {0x10,0x10,0x10,0x10,0x10,0x10,0x1F}, /* L */
        {0x11,0x1B,0x15,0x15,0x11,0x11,0x11}, /* M */
        {0x11,0x19,0x15,0x13,0x11,0x11,0x11}, /* N */
        {0x0E,0x11,0x11,0x11,0x11,0x11,0x0E}, /* O */
        {0x1E,0x11,0x11,0x1E,0x10,0x10,0x10}, /* P */
        {0x0E,0x11,0x11,0x11,0x15,0x12,0x0D}, /* Q */
        {0x1E,0x11,0x11,0x1E,0x14,0x12,0x11}, /* R */
        {0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E}, /* S */
        {0x1F,0x04,0x04,0x04,0x04,0x04,0x04}, /* T */
        {0x11,0x11,0x11,0x11,0x11,0x11,0x0E}, /* U */
        {0x11,0x11,0x11,0x11,0x11,0x0A,0x04}, /* V */
        {0x11,0x11,0x11,0x15,0x15,0x1B,0x11}, /* W */
        {0x11,0x11,0x0A,0x04,0x0A,0x11,0x11}, /* X */
        {0x11,0x11,0x0A,0x04,0x04,0x04,0x04}, /* Y */
        {0x1F,0x01,0x02,0x04,0x08,0x10,0x1F}, /* Z */
    };
    if (ch >= '0' && ch <= '9') return g_num[(u32)(ch - '0')];
    if (ch >= 'A' && ch <= 'Z') return g_alpha[(u32)(ch - 'A')];
    if (ch >= 'a' && ch <= 'z') return g_alpha[(u32)(ch - 'a')];
    if (ch == '+') return g_pls;
    if (ch == '-') return g_min;
    if (ch == '&') return g_amp;
    return g_spc;
}

static void draw_glyph_scaled(uint16_t *px, u32 w, u32 h, u32 x0, u32 y0, char ch, u32 sx, u32 sy, uint16_t fg)
{
    const uint8_t *g = glyph_5x7(ch);
    for (u32 r = 0; r < 7u; r++) {
        uint8_t bits = g[r];
        for (u32 c = 0; c < 5u; c++) {
            if (!(bits & (1u << (4u - c))))
                continue;
            for (u32 dy = 0; dy < sy; dy++)
                for (u32 dx = 0; dx < sx; dx++)
                    icon_set_px(px, w, h, (i32)(x0 + c * sx + dx), (i32)(y0 + r * sy + dy), fg);
        }
    }
}

static void resolve_badge_code(const LvState *live, u32 slot, char out[4])
{
    static const struct { const char *id; const char *code; } map[] = {
        {"zv1m2-fl", "FL"},
        {"sony-fl2", "FL2"},
        {"sony-fl3", "FL3"},
        {"zv1m2-in", "IN"},
        {"zv1m2-sh", "SH"},
        {"fuji-cc", "CC"},
        {"fuji-nc", "NC"},
        {"fuji-nn", "NN"},
        {"fuji-astia", "AST"},
        {"fuji-velvia", "VEL"},
        {"fuji-pnhi", "PNH"},
        {"fuji-pnstd", "PNS"},
        {"fuji-provia", "PRV"},
        {"fuji-reala", "RA"},
        {"fuji-eterna", "ETR"},
        {"fuji-ebb", "EBB"},
        {"fuji-acros", "ACR"},
        {"ricoh-gr-pos", "GR+"},
        {"ricoh-gr-neg", "GR-"},
        {"sigma-fp2-powder-blue", "PB"},
        {"sigma-fp2-warm-gold", "WG"},
        {"sigma-fp2-forest-green", "FG"},
        {"sigma-fp2-teal-orange", "T&O"},
    };
    if (slot == 0u || !live || slot >= live->num_slots) {
        out[0] = 'O'; out[1] = 'F'; out[2] = 'F'; out[3] = 0;
        return;
    }
    const char *id = live->look_ids[slot];
    for (u32 i = 0; i < sizeof(map) / sizeof(map[0]); i++) {
        if (zvc_id_equal(id, map[i].id)) {
            const char *c = map[i].code;
            u32 k = 0;
            while (c[k] && k < 3u) { out[k] = c[k]; k++; }
            out[k] = 0;
            return;
        }
    }
    const char *tail = id;
    for (u32 i = 0; id[i]; i++)
        if (id[i] == '-' && id[i + 1])
            tail = &id[i + 1];
    u32 k = 0;
    for (u32 i = 0; tail[i] && k < 3u; i++) {
        char ch = tail[i];
        if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 'a' + 'A');
        if ((ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') || ch == '+' || ch == '-' || ch == '&')
            out[k++] = ch;
    }
    if (!k) { out[0] = 'L'; out[1] = 'U'; out[2] = 'T'; k = 3u; }
    out[k] = 0;
}

static void init_record_header(u32 *rec, u32 resid, u32 w, u32 h)
{
    rec[0] = (4u << 26) | (resid & 0x03FFFFFFu); /* ZV-1 inline raw image (type = 4) */
    rec[1] = 0x80000000u;                        /* bit31=1, raw uncompressed (mode=0), fmt=0 (RGBA4444) */
    rec[2] = (h << 16) | w;                      /* width lo16, height hi16 */
    rec[3] = w * h * 2u;                         /* payload bytes; pixels at &rec[4] */
}

static u32 *build_tab_icon(u32 variant)
{
    if (variant >= 3u)
        variant = 0u;
    u32 *rec = icon_tab_recs[variant];
    if (icon_tab_ready[variant])
        return rec;
    init_record_header(rec, ZV1_ICON_TAB_NORM + variant, ICON_TAB_W, ICON_TAB_H);
    uint16_t *px = (uint16_t *)((uint8_t *)rec + ICON_HDR_SZ);
    for (u32 i = 0; i < ICON_TAB_W * ICON_TAB_H; i++)
        px[i] = 0u;

    /* Fill Sony-style dark gradient backdrop matching Tabs 1..6 across visible 90x64 cell */
    for (u32 y = 0; y < ICON_TAB_H; y++) {
        u32 g = 0u, b = 0u, r = 0u, a = (variant == 0u) ? 0u : 13u;
        if (variant == 2u) {
            /* Focused tab: bright grey-teal top gradient fading toward dark teal bottom */
            u32 t = (y < 42u) ? (7u - (y * 6u) / 42u) : 1u;
            r = t; g = t + 2u; b = t + 3u;
            if (y >= 46u) {
                u32 k = (y - 46u) / 3u;
                g += k; b += k + 1u;
            }
            a = 15u;
        } else if (variant == 1u) {
            /* Selected row state: dark charcoal top, teal lower glow */
            if (y >= 40u) {
                u32 k = (y - 40u) / 5u;
                r = 0u; g = 2u + k; b = 3u + k;
            } else {
                r = 1u; g = 1u; b = 2u;
            }
            a = 14u;
        }
        uint16_t row_c = a ? RGBA4(r, g, b, a) : 0u;
        for (u32 x = 0; x < ICON_TAB_VIS; x++)
            px[y * ICON_TAB_W + x] = row_c;
    }

    /* Sony-style film/color-grading frame icon centered in visible 90x64 cell */
    uint16_t stroke = variant == 0u ? RGBA4(12, 12, 12, 15) : RGBA4(15, 15, 15, 15);
    uint16_t inner_bg = variant == 2u ? RGBA4(1, 4, 5, 14) : RGBA4(1, 2, 2, 12);
    uint16_t c_r = variant == 0u ? RGBA4(12, 4, 4, 15) : RGBA4(15, 4, 4, 15);
    uint16_t c_g = variant == 0u ? RGBA4(4, 11, 5, 15) : RGBA4(4, 14, 6, 15);
    uint16_t c_c = variant == 0u ? RGBA4(2, 11, 13, 15) : RGBA4(2, 14, 15, 15);
    uint16_t accent_hi = variant == 0u ? RGBA4(1, 7, 8, 15) : RGBA4(2, 13, 14, 15);
    uint16_t accent_lo = variant == 0u ? RGBA4(0, 5, 6, 15) : RGBA4(1, 9, 11, 15);

    if (variant == 2u) {
        /* Crisp Sony active-tab top highlight border */
        icon_fill_rect(px, ICON_TAB_W, 0, 0, ICON_TAB_VIS - 1u, 1, RGBA4(13, 15, 15, 15));
        icon_fill_rect(px, ICON_TAB_W, 0, 2, 0, ICON_TAB_H - 1u, RGBA4(7, 10, 10, 15));
        icon_fill_rect(px, ICON_TAB_W, ICON_TAB_VIS - 1u, 2, ICON_TAB_VIS - 1u, ICON_TAB_H - 1u, RGBA4(7, 10, 10, 15));
    }

    /* Inner slate backing of rounded LUT badge (x=22..67, y=13..44) */
    icon_fill_rect(px, ICON_TAB_W, 24, 15, 65, 42, inner_bg);

    /* Crisp 2px rounded frame border */
    icon_fill_rect(px, ICON_TAB_W, 24, 13, 65, 14, stroke);
    icon_fill_rect(px, ICON_TAB_W, 24, 43, 65, 44, stroke);
    icon_fill_rect(px, ICON_TAB_W, 22, 15, 23, 42, stroke);
    icon_fill_rect(px, ICON_TAB_W, 66, 15, 67, 42, stroke);
    /* Chamfered corners */
    icon_set_px(px, ICON_TAB_W, ICON_TAB_H, 23, 14, stroke);
    icon_set_px(px, ICON_TAB_W, ICON_TAB_H, 66, 14, stroke);
    icon_set_px(px, ICON_TAB_W, ICON_TAB_H, 23, 43, stroke);
    icon_set_px(px, ICON_TAB_W, ICON_TAB_H, 66, 43, stroke);

    /* Left-side vertical RGB/Cyan LUT palette swatches (6x6 px each, 2px spacing) */
    icon_fill_rect(px, ICON_TAB_W, 28, 18, 33, 23, c_r);
    icon_fill_rect(px, ICON_TAB_W, 28, 26, 33, 31, c_g);
    icon_fill_rect(px, ICON_TAB_W, 28, 34, 33, 39, c_c);

    /* Right-side crisp S-curve / diagonal grading graph */
    for (u32 t = 0; t <= 20u; t++) {
        i32 x = (i32)(40u + t);
        i32 y;
        /* Smooth S-like LUT curve across x=40..60, y=38..19 */
        if (t <= 5u) y = (i32)(38u - (t >> 1));
        else if (t <= 15u) y = (i32)(36u - (((t - 5u) * 3u) >> 1));
        else y = (i32)(21u - ((t - 15u) >> 1));
        icon_set_px(px, ICON_TAB_W, ICON_TAB_H, x, y, stroke);
        icon_set_px(px, ICON_TAB_W, ICON_TAB_H, x, y - 1, stroke);
        if (t == 6u || t == 14u) {
            icon_fill_rect(px, ICON_TAB_W, (u32)(x - 1), (u32)(y - 2), (u32)(x + 1), (u32)y, c_c);
        }
    }

    /* Teal/Cyan bottom tab accent bar flush with Tabs 1..6 */
    icon_fill_rect(px, ICON_TAB_W, 1, 56, ICON_TAB_VIS - 2u, 59, accent_hi);
    icon_fill_rect(px, ICON_TAB_W, 1, 60, ICON_TAB_VIS - 2u, 62, accent_lo);

    icon_tab_ready[variant] = 1u;
    return rec;
}

static u32 *build_badge_icon(const LvState *live, u32 slot, u32 hi)
{
    if (slot >= 19u) slot = 0u;
    static const char no_id[ZVC_LOOK_ID_BYTES] = {0};
    const char *id = slot && live && live->magic == LUT_MAGIC && slot < live->num_slots ? live->look_ids[slot] : no_id;
    if (!icon_badge_seen[slot] || !zvc_bytes_equal((const uint8_t *)id, (const uint8_t *)icon_badge_ids[slot], ZVC_LOOK_ID_BYTES)) {
        for (u32 i=0;i<ZVC_LOOK_ID_BYTES;i++) icon_badge_ids[slot][i]=id[i];
        icon_badge_ready[slot][0]=icon_badge_ready[slot][1]=0u;
        icon_badge_seen[slot]=1u;
    }
    hi = hi ? 1u : 0u;
    u32 *rec = icon_badge_recs[slot][hi];
    if (icon_badge_ready[slot][hi])
        return rec;

    init_record_header(rec, hi ? ZV1_ICON_BADGE_HI(slot) : ZV1_ICON_BADGE_LO(slot),
                       ICON_BADGE_W, ICON_BADGE_H);
    uint16_t *px = (uint16_t *)((uint8_t *)rec + ICON_HDR_SZ);
    for (u32 i = 0; i < ICON_BADGE_W * ICON_BADGE_H; i++)
        px[i] = 0u;

    /* Match Sony Creative Style left-belt wireframe (60x25 outer box inside 64x40 canvas) */
    uint16_t bg = hi ? RGBA4(2, 1, 0, 12) : RGBA4(0, 0, 0, 10);
    uint16_t fg = hi ? RGBA4(15, 9, 1, 15) : RGBA4(14, 14, 14, 15);
    uint16_t sparkle = RGBA4(15, 12, 4, 15);

    /* Dark translucent fill inside box x=4..59, y=10..30 */
    icon_fill_rect(px, ICON_BADGE_W, 4, 10, 59, 30, bg);
    /* Crisp 2px rounded wireframe border: outer x=2..61 (w=60), y=8..32 (h=25) */
    icon_fill_rect(px, ICON_BADGE_W, 4, 8, 59, 9, fg);
    icon_fill_rect(px, ICON_BADGE_W, 4, 31, 59, 32, fg);
    icon_fill_rect(px, ICON_BADGE_W, 2, 10, 3, 30, fg);
    icon_fill_rect(px, ICON_BADGE_W, 60, 10, 61, 30, fg);
    icon_set_px(px, ICON_BADGE_W, ICON_BADGE_H, 3, 9, fg);
    icon_set_px(px, ICON_BADGE_W, ICON_BADGE_H, 60, 9, fg);
    icon_set_px(px, ICON_BADGE_W, ICON_BADGE_H, 3, 31, fg);
    icon_set_px(px, ICON_BADGE_W, ICON_BADGE_H, 60, 31, fg);

    /* Sony corner sparkle on top-right for active custom look badges (never on OFF) */
    if (slot > 0u) {
        icon_fill_rect(px, ICON_BADGE_W, 57, 7, 61, 11, 0u);
        uint16_t sp = hi ? sparkle : fg;
        icon_fill_rect(px, ICON_BADGE_W, 58, 7, 62, 7, sp);
        icon_fill_rect(px, ICON_BADGE_W, 60, 5, 60, 9, sp);
        icon_set_px(px, ICON_BADGE_W, ICON_BADGE_H, 60, 7, RGBA4(15, 15, 15, 15));
    }

    char code[4];
    resolve_badge_code(live, slot, code);
    u32 len = 0;
    while (code[len]) len++;
    /* 2x scale (14px height centered inside y=10..30 = 21px inner height):
     * gap=4 for 1-2 chars (<= 24px), gap=3 for 3 chars (36px <= 56px inner width). */
    u32 sx = 2u, sy = 2u, gap = (len >= 3u) ? 3u : 4u;
    u32 cw = 5u * sx;
    u32 total_w = len * cw + (len > 1u ? (len - 1u) * gap : 0u);
    u32 start_x = 32u - (total_w >> 1);
    u32 start_y = 13u; /* 13 + 14 = 27 -> centered vertically inside y=10..30 */
    for (u32 i = 0; i < len; i++)
        draw_glyph_scaled(px, ICON_BADGE_W, ICON_BADGE_H,
                          start_x + i * (cw + gap), start_y, code[i], sx, sy, fg);

    icon_badge_ready[slot][hi] = 1u;
    return rec;
}

extern u32 zvc_belt_orig_lo(u32 self, i32 index, u32 resume);
extern u32 zvc_belt_orig_hi(u32 self, i32 index, u32 resume);
extern u32 zvc_boot_enable_orig(u32 view_obj, u32 helper, u32 resume);

__attribute__((visibility("hidden"), used)) u32 zvc_belt_binding[2] = {0u, 0u};

static void restore_view32_on_abort(u32 view, LvState *live)
{
    static const uint8_t row_fields[5] = {0, 3, 4, 6, 8};
    if (live->names_saved) {
        u32 count = live->names_saved <= NUM_SLOTS ? live->names_saved : NUM_SLOTS;
        volatile u32 *row = (volatile u32 *)(view + 0xCF8418u);
        for (u32 i = 0; i < count; i++, row += 10u) {
            for (u32 j = 0; j < 5u; j++)
                row[row_fields[j]] = live->orig_rows[i][j];
            *((volatile uint8_t *)row + 4u) = live->saved_child_count[i];
        }
        *(volatile u32 *)(view + 0x8636B0u) = 0x0204E0E7u; /* STOCK_TITLE */
        live->names_saved = 0u;
    }
    live->confirmed = 0u;
    live->active = 0u;
}

/* Defense-in-depth guard on ViewCreativeStyle::UserIsBootEnable (view + 0x865ee0):
 * If native onLoad ever aborts before UserTerminate runs, clear g_lv.active and
 * restore Sony's 19-row table and title literal so no state leaks across modes. */
__attribute__((visibility("hidden"), noinline))
u32 zvc_boot_enable_guard(u32 view_obj)
{
    u32 view = zvc_belt_binding[0];
    LvState *live = (LvState *)zvc_belt_binding[1];
    u32 rc = zvc_boot_enable_orig(view_obj, view + 0x865eabu, view + 0x865eebu);
    if (!rc && live && live->magic == LUT_MAGIC && live->active)
        restore_view32_on_abort(view, live);
    return rc;
}

static u32 belt_override(u32 self, u32 view, const LvState *live, u32 res, int is_hi)
{
    if (!live || live->magic != LUT_MAGIC || !live->active)
        return res;
    u32 item = *(const u32 *)(self + 0x1044u);
    u32 tbl = view + 0xCF8418u;
    for (u32 i = 0; i < 19u; i++, tbl += 40u) {
        if (item == tbl) {
            u32 off = (is_hi && !*(const uint8_t *)(self + 0x108Du)) ? 16u : 32u;
            u32 cand = *(const u32 *)(item + off);
            return ((cand & 0xFFFFFF00u) == 0x0205FF00u) ? cand : res;
        }
    }
    return res;
}

__attribute__((visibility("hidden"), noinline))
u32 zvc_belt_icon_lo(u32 self, i32 index)
{
    u32 view = zvc_belt_binding[0];
    const LvState *live = (const LvState *)zvc_belt_binding[1];
    u32 res = zvc_belt_orig_lo(self, index, view + 0x843dc7u);
    return belt_override(self, view, live, res, 0);
}

__attribute__((visibility("hidden"), noinline))
u32 zvc_belt_icon_hi(u32 self, i32 index)
{
    u32 view = zvc_belt_binding[0];
    const LvState *live = (const LvState *)zvc_belt_binding[1];
    u32 res = zvc_belt_orig_hi(self, index, view + 0x8447b7u);
    return belt_override(self, view, live, res, 1);
}

__attribute__((noinline))
static void custom_icon_impl(u32 out, u32 resid, const LvState *live, const u32 *bind_ctor)
{
    if (!out || !bind_ctor || !bind_ctor[0] || !bind_ctor[1])
        return;
    u32 *rec = 0;
    if (resid >= ZV1_ICON_TAB_NORM && resid <= ZV1_ICON_TAB_FOC) {
        rec = build_tab_icon(resid - ZV1_ICON_TAB_NORM);
    } else if (resid >= ZV1_ICON_BADGE_BASE && resid < ZV1_ICON_BADGE_BASE + 38u) {
        u32 idx = resid - ZV1_ICON_BADGE_BASE;
        rec = build_badge_icon(live, idx >> 1, idx & 1u);
    }
    if (rec)
        ((libobj_bind_fn)bind_ctor[0])(out, (u32)rec, 0u);
    else
        ((libobj_ctor_fn)bind_ctor[1])(out);
}

__attribute__((visibility("hidden"), target("arm")))
void zvc_custom_icon(u32 out, u32 resid, const LvState *live, const u32 *bind_ctor)
{
    custom_icon_impl(out, resid, live, bind_ctor);
}
