/* SPDX-License-Identifier: GPL-3.0-only
 * Native 4-page Tab 7 (自定义 LUT / 屏幕色彩 / 屏幕精调 / 插件设置) with hardware MENU
 * step-back across all sub-pages, 4-brand auto-commit slot editor (zero drafts),
 * dual-step (±1 / ±5) LCD numeric tuner, and live Tab 7 top-bar icon switcher.
 */
#define SYS_MARKER 0xf0010000u

#define SYS_TOP   0u
#define SYS_SLOTS 1u
#define SYS_GROUP 2u
#define SYS_LOOKS 3u
#define SYS_EDIT  4u

static MenuNode sys_pages[4];
static MenuNode *sys_page_ptrs[4];
static MenuNode lcd_rows[12], lcd_opts[12], *lcd_children[12][2], *lcd_page1[6], *lcd_page2[6];
static MenuNode set_rows[1], set_opts[1], *set_children[1][2], *set_page3[1];
static MenuNode sub_rows[6], sub_opts[6], *sub_children[6][2], *sub_ptrs[6];
static MenuNode *lut_rows[6];
static uintptr_t system_vtable[72];
static u32 sub_codes[6];
static u32 system_ctx, system_page, system_view_base;
static u32 edit_param, edit_parent_page, edit_step;
static int edit_value;
static uint8_t library_commit_failed;
static uint8_t lut_mode_blocked;

static int creative_style_inhibited(u32 view_base)
{
    if (!view_base)
        return 0;
    typedef int (*factor_fn)(u32, int, int, int);
    typedef int (*inh_fn)(u32, u32, u32);
    /* Mirrors ViewCreativeStyle::UserIsBootEnable (view + 0x865ee0):
     *   1) CmnViewInhUtil::isFactorOn(0, 0x16, 3, 1) at view + 0x5bdd49 (SCN / iAuto / non-PSAM)
     *   2) WrapperSettingUtil::isInhOn(0, 0, 0xf9)   at view + 0x5d1a73 (Picture Effect On, etc.)
     * Disassembly of ZV-1 2.01 viewUnified2.so confirms neither reads r0 (nor r1 for isInhOn). */
    if (((factor_fn)(view_base + 0x5bdd49u))(0u, 0x16, 3, 1) != 0)
        return 1;
    if (((inh_fn)(view_base + 0x5d1a73u))(0u, 0u, 0xf9u) != 0)
        return 1;
    return 0;
}

static u32 div5_ceil(u32 n)
{
    u32 pages = 0;
    while (n > 0u) {
        pages++;
        n = n >= 5u ? n - 5u : 0u;
    }
    return pages ? pages : 1u;
}

static int sys_int(MenuNode *n, int prop, int *out)
{
    if (prop == 11 || prop == 12) {
        *out = (prop == 11 && n->depth == 4) ? 2 : 0;
        return 1;
    }
    return 0;
}

static int sys_resid(MenuNode *n, int prop, u32 *out)
{
    if (prop != 0 && prop != 2)
        return 0;
    *out = ZV1_STOCK_VISIBLE_RESID;
    if (n->depth == 5) {
        static const u32 lcd_codes[12] = {
            200, 201, 203, 210, 211, 202,
            212, 213, 214, 215, 216, 217
        };
        for (u32 i = 0; i < 12u; i++) {
            if (n == &lcd_opts[i]) {
                *out = SYS_MARKER + lcd_codes[i];
                return 1;
            }
        }
        if (n == &set_opts[0]) {
            *out = SYS_MARKER + 230u;
            return 1;
        }
        for (u32 i = 0; i < 6u; i++) {
            if (n == &sub_opts[i]) {
                *out = SYS_MARKER + sub_codes[i];
                return 1;
            }
        }
    }
    return 1;
}

static u32 sys_slots_total(void)
{
    return library_count < 18u ? library_count + 1u : 18u;
}

static u32 sys_looks_total(void)
{
    return library_group < 4u ? brand_counts[library_group] : 0u;
}

static void sys_attach_top(u32 ctx, u32 active_page)
{
    MenuNode *tab = (MenuNode *)(ctx + ZV1_DA_TAB_OFFSET);
    MenuNode *page0 = (MenuNode *)(ctx + 0x30u);
    for (u32 i = 0; i < 6u; i++) {
        lut_rows[i]->parent = page0;
        lut_rows[i]->index = lut_rows[i]->resource = (i32)(i + 1u);
    }
    page0->children = lut_rows;
    page0->child_count = 6;
    page0->selected = 1;
    page0->parent = tab;

    sys_page_ptrs[0] = page0;
    sys_page_ptrs[1] = &sys_pages[1];
    sys_page_ptrs[2] = &sys_pages[2];
    sys_page_ptrs[3] = &sys_pages[3];
    tab->children = sys_page_ptrs;
    tab->child_count = (i32)ZV1_TOP_PAGE_COUNT;
    tab->selected = (i32)(active_page >= 1u && active_page <= ZV1_TOP_PAGE_COUNT ? active_page : 1u);
    system_page = SYS_TOP;
}

static void sys_layout_sub(u32 ctx, u32 section)
{
    MenuNode *tab = (MenuNode *)(ctx + ZV1_DA_TAB_OFFSET);
    MenuNode *page = (MenuNode *)(ctx + 0x30u);
    u32 count = 0;

    if (section == SYS_SLOTS || section == SYS_LOOKS) {
        u32 *pg = (section == SYS_SLOTS) ? &library_slot_page : &library_look_page;
        u32 total = (section == SYS_SLOTS) ? sys_slots_total() : sys_looks_total();
        if (*pg * 5u >= total)
            *pg = 0u;
        u32 first = (*pg) * 5u;
        u32 visible = total > first ? total - first : 0u;
        if (visible > 5u)
            visible = 5u;
        for (u32 i = 0; i < visible; i++)
            sub_codes[i] = (section == SYS_SLOTS ? 400u : 500u) + first + i;
        count = visible;
        if (total > 5u) {
            sub_codes[count] = (section == SYS_SLOTS ? 311u : 314u);
            count++;
        }
    } else if (section == SYS_GROUP) {
        static const u32 grp[6] = {330u, 331u, 332u, 333u, 320u, 321u};
        for (u32 i = 0; i < 6u; i++)
            sub_codes[i] = grp[i];
        count = 6u;
    } else if (section == SYS_EDIT) {
        static const u32 ed[5] = {220u, 221u, 222u, 223u, 224u};
        for (u32 i = 0; i < 5u; i++)
            sub_codes[i] = ed[i];
        count = 5u;
    }

    for (u32 i = 0; i < count; i++) {
        sub_rows[i] = (MenuNode){system_vtable, sub_children[i], 2, (void *)ctx, page, 4, 1, (i32)(i + 1u), (i32)(i + 1u), 1};
        sub_opts[i] = (MenuNode){system_vtable, 0, 0, (void *)ctx, &sub_rows[i], 5, 1, 1, 1, 2};
        sub_children[i][0] = sub_children[i][1] = &sub_opts[i];
        sub_ptrs[i] = &sub_rows[i];
    }
    page->children = sub_ptrs;
    page->child_count = (i32)count;
    page->selected = 1;
    page->parent = tab;

    sys_page_ptrs[0] = page;
    tab->children = sys_page_ptrs;
    tab->child_count = 1;
    tab->selected = 1;
    system_page = section;
}

__attribute__((noinline))
static void system_init_impl(u32 ctx)
{
    MenuNode *tab = (MenuNode *)(ctx + ZV1_DA_TAB_OFFSET);
    MenuNode *page = (MenuNode *)(ctx + 0x30u);
    if (system_ctx != ctx) {
        for (u32 i = 0; i < 6u; i++)
            lut_rows[i] = page->children[i];
        zvc_copy(system_vtable, lut_rows[0]->vtable, sizeof(system_vtable));
        system_vtable[23] = (uintptr_t)sys_int;
        system_vtable[32] = (uintptr_t)sys_resid;

        sys_pages[1] = (MenuNode){system_vtable, lcd_page1, 6, (void *)ctx, tab, 3, 1, 2, 2, 1};
        sys_pages[2] = (MenuNode){system_vtable, lcd_page2, 6, (void *)ctx, tab, 3, 1, 3, 3, 1};
        sys_pages[3] = (MenuNode){system_vtable, set_page3, 1, (void *)ctx, tab, 3, 1, 4, 4, 1};
        for (u32 i = 0; i < 12u; i++) {
            MenuNode *owner = (i < 6u) ? &sys_pages[1] : &sys_pages[2];
            u32 row = (i < 6u) ? i : (i - 6u);
            lcd_rows[i] = (MenuNode){system_vtable, lcd_children[i], 2, (void *)ctx, owner, 4, 1, (i32)(row + 1u), (i32)(row + 1u), 1};
            lcd_opts[i] = (MenuNode){system_vtable, 0, 0, (void *)ctx, &lcd_rows[i], 5, 1, 1, 1, 2};
            lcd_children[i][0] = lcd_children[i][1] = &lcd_opts[i];
            if (i < 6u) lcd_page1[row] = &lcd_rows[i];
            else lcd_page2[row] = &lcd_rows[i];
        }
        set_rows[0] = (MenuNode){system_vtable, set_children[0], 2, (void *)ctx, &sys_pages[3], 4, 1, 1, 1, 1};
        set_opts[0] = (MenuNode){system_vtable, 0, 0, (void *)ctx, &set_rows[0], 5, 1, 1, 1, 2};
        set_children[0][0] = set_children[0][1] = &set_opts[0];
        set_page3[0] = &set_rows[0];
        system_ctx = ctx;
    }
    library_ready = 0;
    library_commit_failed = 0;
    lut_mode_blocked = 0;
    tab7_icon_error = 0;
    clear_cached_buttons();
    sys_attach_top(ctx, 1u);
    lcd_view_valid = 0; /* Root construction never performs file I/O. */
}

__attribute__((visibility("hidden"), target("arm")))
void zvc_system_init(u32 ctx)
{
    system_init_impl(ctx);
}

static const char *sys_param_name(u32 p)
{
    static const char *names[8] = {
        "\xe8\x89\xb2\xe6\xb8\xa9",             /* 色温 */
        "\xe8\x89\xb2\xe8\xb0\x83",             /* 色调 */
        "\xe9\xa5\xb1\xe5\x92\x8c\xe5\xba\xa6", /* 饱和度 */
        "\xe5\xaf\xb9\xe6\xaf\x94\xe5\xba\xa6", /* 对比度 */
        "\xe4\xbc\xbd\xe9\xa9\xac",             /* 伽马 */
        "\xe7\xba\xa2\xe8\x89\xb2\xe5\xa2\x9e\xe7\x9b\x8a", /* 红色增益 */
        "\xe7\xbb\xbf\xe8\x89\xb2\xe5\xa2\x9e\xe7\x9b\x8a", /* 绿色增益 */
        "\xe8\x93\x9d\xe8\x89\xb2\xe5\xa2\x9e\xe7\x9b\x8a", /* 蓝色增益 */
    };
    return p < 8u ? names[p] : "";
}

static const char *brand_name(u32 g)
{
    static const char *names[4] = {
        "\xe7\xb4\xa2\xe5\xb0\xbc\xe9\xa3\x8e\xe6\xa0\xbc", /* 索尼风格 */
        "\xe5\xaf\x8c\xe5\xa3\xab\xe8\x83\xb6\xe7\x89\x87", /* 富士胶片 */
        "\xe7\x90\x86\xe5\x85\x89 GR",                      /* 理光 GR */
        "\xe9\x80\x82\xe9\xa9\xac\xe8\x89\xb2\xe5\xbd\xa9", /* 适马色彩 */
    };
    return g < 4u ? names[g] : "";
}

static const char *current_heading(u32 ctx, u32 code, char buf[48])
{
    if (system_page == SYS_TOP) {
        if (lut_mode_blocked && (!code || code == ZV1_MARKER_LOOK))
            return "\xe5\xbd\x93\xe5\x89\x8d\xe6\xa8\xa1\xe5\xbc\x8f\xe4\xb8\x8d\xe5\x8f\xaf\xe7\x94\xa8"; /* 当前模式不可用 */
        if (code == ZV1_MARKER_LOOK || code == ZV1_MARKER_STRENGTH ||
            code == ZV1_MARKER_CONTRAST || code == ZV1_MARKER_SATURATION ||
            code == ZV1_MARKER_TONE || code == ZV1_MARKER_PACK)
            return "\xe8\x87\xaa\xe5\xae\x9a\xe4\xb9\x89 LUT"; /* 自定义 LUT */
        if ((code & 0xffff0000u) == SYS_MARKER) {
            u32 sc = code - SYS_MARKER;
            if (sc >= 200u && sc <= 211u)
                return "\xe5\xb1\x8f\xe5\xb9\x95\xe8\x89\xb2\xe5\xbd\xa9"; /* 屏幕色彩 */
            if (sc >= 212u && sc <= 217u)
                return "\xe5\xb1\x8f\xe5\xb9\x95\xe7\xb2\xbe\xe8\xb0\x83"; /* 屏幕精调 */
            if (sc == 230u)
                return "\xe6\x8f\x92\xe4\xbb\xb6\xe8\xae\xbe\xe7\xbd\xae"; /* 插件设置 */
        }
        MenuNode *tab = ctx ? (MenuNode *)(ctx + ZV1_DA_TAB_OFFSET) : 0;
        if (tab && tab->selected == 2)
            return "\xe5\xb1\x8f\xe5\xb9\x95\xe8\x89\xb2\xe5\xbd\xa9";
        if (tab && tab->selected == 3)
            return "\xe5\xb1\x8f\xe5\xb9\x95\xe7\xb2\xbe\xe8\xb0\x83";
        if (tab && tab->selected == 4)
            return "\xe6\x8f\x92\xe4\xbb\xb6\xe8\xae\xbe\xe7\xbd\xae";
        return "\xe8\x87\xaa\xe5\xae\x9a\xe4\xb9\x89 LUT";
    }
    if (system_page == SYS_SLOTS) {
        if (library_commit_failed && library_error == -28)
            return "\xe9\x9c\x80\xe5\x86\xb7\xe5\x90\xaf\xe5\x8a\xa8 (\xe5\x86\x8d\xe6\x8c\x89MENU\xe6\x94\xbe\xe5\xbc\x83)";
        if (library_commit_failed && library_error == -116)
            return "\xe9\x85\x8d\xe7\xbd\xae\xe5\xb7\xb2\xe5\x8f\x98 (\xe5\x86\x8d\xe6\x8c\x89MENU\xe6\x94\xbe\xe5\xbc\x83)";
        if (library_commit_failed && library_error)
            return "\xe6\x8f\x90\xe4\xba\xa4\xe5\xa4\xb1\xe8\xb4\xa5 (\xe5\x86\x8d\xe6\x8c\x89MENU\xe6\x94\xbe\xe5\xbc\x83)";
        return "\xe5\xb8\xb8\xe7\x94\xa8\xe6\xbb\xa4\xe9\x95\x9c"; /* 常用滤镜 */
    }
    if (system_page == SYS_GROUP)
        return "\xe9\x80\x89\xe6\x8b\xa9\xe6\xbb\xa4\xe9\x95\x9c\xe5\x93\x81\xe7\x89\x8c"; /* 选择滤镜品牌 */
    if (system_page == SYS_LOOKS)
        return brand_name(library_group);
    if (system_page == SYS_EDIT) {
        char *p = append_str(buf, "\xe8\xb0\x83\xe8\x8a\x82 \xc2\xb7 "); /* 调节 ·  */
        append_str(p, sys_param_name(edit_param));
        return buf;
    }
    return 0;
}

static void system_refresh_heading(u32 ctx, u32 menu, u32 set_dir, u32 code)
{
    if (!menu || !set_dir)
        return;
    /* One heading update per page, not one native text layout per row.
     * code==0 explicitly refreshes after subpage navigation/errors. */
    if (code && code != ZV1_MARKER_LOOK) {
        u32 first = system_page == SYS_TOP ? (code < SYS_MARKER + 212u ? 200u : code < SYS_MARKER + 230u ? 212u : 230u) :
            system_page == SYS_EDIT ? 220u : system_page == SYS_GROUP ? 330u :
            system_page == SYS_SLOTS ? 400u + library_slot_page * 5u : 500u + library_look_page * 5u;
        if (code != SYS_MARKER + first) return;
    }
    char buf[48];
    const char *title = current_heading(ctx, code, buf);
    if (title)
        ((void (*)(u32, const char *))set_dir)(menu + ZV1_MENU_HEADING_OFFSET, title);
}

static void system_slots_open(u32 ctx, u32 menu)
{
    clear_cached_buttons();
    library_commit_failed = 0;
    sys_layout_sub(ctx, SYS_SLOTS);
    *(u32 *)(menu + 0x1fcu) = 0;
    ((void (*)(u32, u32))(system_view_base + 0x7f57f9u))(menu, 0);
    if (library_set_dir)
        system_refresh_heading(ctx, menu, library_set_dir, 0u);
}

static u32 sys_preset(void)
{
    return lcd_config.preset;
}

static int system_render(u32 button, u32 marker, u32 set_dir)
{
    if ((marker & 0xffff0000u) != SYS_MARKER)
        return 0;
    lut_mode_blocked = 0u;
    u32 code = marker - SYS_MARKER;
    const char *title = "", *value = "";
    char text[44], title_text[44];
    if (code >= 200u && code < 218u)
        lcd_view_load();

    switch (code) {
    case 200:
        title = "\xe5\xb1\x8f\xe5\xb9\x95\xe6\xa0\xa1\xe8\x89\xb2"; /* 屏幕校色 */
        value = lcd_error == -11 ? "\xe7\xad\x89\xe5\xbe\x85\xe6\x98\xbe\xe7\xa4\xba\xe5\xb0\xb1\xe7\xbb\xaa" :
                lcd_error == -117 ? "\xe9\x9c\x80\xe5\x86\xb7\xe5\x90\xaf\xe5\x8a\xa8\xe6\x81\xa2\xe5\xa4\x8d" :
                lcd_error ? "\xe6\x9c\x8d\xe5\x8a\xa1\xe6\x9c\xaa\xe5\xb0\xb1\xe7\xbb\xaa" :
                lcd_config.enabled ? "\xe5\xbc\x80\xe5\x90\xaf" : "\xe5\x85\xb3\xe9\x97\xad";
        break;
    case 201: {
        title = "\xe6\xa0\xa1\xe8\x89\xb2\xe9\xa2\x84\xe8\xae\xbe"; /* 校色预设 */
        const char *sn = zvp_cal_get_preset((uint8_t)sys_preset())->short_name;
        char *p = append_str(text, sn && *sn ? sn : "\xe8\x87\xaa\xe5\xae\x9a\xe4\xb9\x89");
        append_str(p, ZV1_CHEVRON);
        value = text;
        break;
    }
    case 202:
        title = "\xe6\x81\xa2\xe5\xa4\x8d\xe5\x8e\x9f\xe5\xb1\x8f\xe8\x89\xb2\xe5\xbd\xa9"; /* 恢复原屏色彩 */
        value = "\xe5\x85\xb3\xe9\x97\xad\xe5\xb9\xb6\xe5\xbd\x92\xe9\x9b\xb6"; /* 关闭并归零 */
        break;
    case 203:
        title = "\xe5\xaf\xb9\xe6\xaf\x94\xe5\x8e\x9f\xe8\x89\xb2"; /* 对比原色 */
        value = lcd_compare ? "\xe5\x8e\x9f\xe8\x89\xb2\xe9\xa2\x84\xe8\xa7\x88\xe4\xb8\xad" : "\xe7\x82\xb9\xe5\x87\xbb\xe5\xaf\xb9\xe6\xaf\x94";
        break;
    case 220:
        title = "\xe4\xbf\x9d\xe5\xad\x98\xe5\xb9\xb6\xe8\xbf\x94\xe5\x9b\x9e"; /* 保存并返回 */
        if (lcd_error) {
            value = "\xe6\x9c\xaa\xe4\xbf\x9d\xe5\xad\x98\xef\xbc\x8c\xe8\xaf\xb7\xe6\xa3\x80\xe6\x9f\xa5";
        } else {
            char *p = append_signed(text, edit_value);
            append_str(p, " (\xe7\xa1\xae\xe8\xae\xa4)"); /* (确认) */
            value = text;
        }
        break;
    case 221:
        title = edit_step == 5u ? "\xe5\xa2\x9e\xe5\x8a\xa0 +5" : "\xe5\xa2\x9e\xe5\x8a\xa0 +1";
        append_signed(text, edit_value);
        value = text;
        break;
    case 222:
        title = edit_step == 5u ? "\xe5\x87\x8f\xe5\xb0\x91 -5" : "\xe5\x87\x8f\xe5\xb0\x91 -1";
        append_signed(text, edit_value);
        value = text;
        break;
    case 223:
        title = "\xe8\xb0\x83\xe8\x8a\x82\xe6\xad\xa5\xe8\xbf\x9b"; /* 调节步进 */
        value = edit_step == 5u ? "\xc2\xb1" "5 \xe5\xbf\xab\xe9\x80\x9f / \xe5\x88\x87\xe6\x8d\xa2\xc2\xb1" "1" :
                                  "\xc2\xb1" "1 \xe7\xb2\xbe\xe7\xbb\x86 / \xe5\x88\x87\xe6\x8d\xa2\xc2\xb1" "5";
        break;
    case 224:
        title = "\xe6\x81\xa2\xe5\xa4\x8d\xe5\xbd\x92\xe9\x9b\xb6"; /* 恢复归零 */
        value = "\xe5\xbd\x92\xe9\x9b\xb6 (\xc2\xb1" "0)";
        break;
    case 230:
        tab7_icon_ensure_loaded();
        title = "\xe9\xa1\xb6\xe6\xa0\x8f\xe5\x9b\xbe\xe6\xa0\x87"; /* 顶栏图标 */
        value = tab7_icon_error ? "\xe4\xbf\x9d\xe5\xad\x98\xe5\xa4\xb1\xe8\xb4\xa5" :
                (tab7_icon_style == TAB7_STYLE_NORMAL ? "Normal" : "Mutsumi");
        break;
    case 311:
    case 314: {
        title = "\xe4\xb8\x8b\xe4\xb8\x80\xe9\xa1\xb5"; /* 下一页 */
        u32 pg = (code == 311u ? library_slot_page : library_look_page) + 1u;
        u32 n = code == 311u ? sys_slots_total() : sys_looks_total();
        char *p = append_uint(text, pg);
        p = append_str(p, "/");
        p = append_uint(p, div5_ceil(n));
        append_str(p, ZV1_CHEVRON);
        value = text;
        break;
    }
    case 320:
        title = "\xe7\xa7\xbb\xe9\x99\xa4\xe6\xad\xa4\xe6\xa7\xbd\xe4\xbd\x8d"; /* 移除此槽位 */
        value = library_target >= library_count ? "\xe7\xa9\xba\xe6\xa7\xbd\xe4\xbd\x8d\xe4\xb8\x8d\xe5\x8f\xaf\xe7\xa7\xbb\xe9\x99\xa4" :
                library_count <= 1u ? "\xe8\x87\xb3\xe5\xb0\x91\xe4\xbf\x9d\xe7\x95\x99 1 \xe6\xac\xbe" :
                "\xe7\xa7\xbb\xe9\x99\xa4\xe5\xb9\xb6\xe5\x89\x8d\xe7\xa7\xbb";
        break;
    case 321:
        title = "\xe6\x81\xa2\xe5\xa4\x8d\xe9\xbb\x98\xe8\xae\xa4 18 \xe6\xac\xbe"; /* 恢复默认 18 款 */
        value = "\xe5\x8e\x9f\xe9\xa1\xb9\xe7\x9b\xae\xe5\x87\xba\xe5\x8e\x82\xe6\x8e\x92\xe5\x88\x97";
        break;
    case 330:
        title = brand_name(0);
        value = "8 \xe6\xac\xbe" ZV1_CHEVRON;
        break;
    case 331:
        title = brand_name(1);
        value = "12 \xe6\xac\xbe" ZV1_CHEVRON;
        break;
    case 332:
        title = brand_name(2);
        value = "2 \xe6\xac\xbe" ZV1_CHEVRON;
        break;
    case 333:
        title = brand_name(3);
        value = "4 \xe6\xac\xbe" ZV1_CHEVRON;
        break;
    default:
        if (code >= 210u && code < 218u) {
            title = sys_param_name(code - 210u);
            char *p = append_signed(text, lcd_config.params.vals[code - 210u]);
            append_str(p, ZV1_CHEVRON);
            value = text;
        } else if (code >= 400u && code < 418u) {
            u32 slot = code - 400u;
            char *tp = append_str(title_text, "\xe6\xa7\xbd\xe4\xbd\x8d "); /* 槽位  */
            if (slot + 1u < 10u)
                *tp++ = '0';
            append_uint(tp, slot + 1u);
            title = title_text;
            if (slot < library_count) {
                char nm[32];
                library_name(library_bytes + BUNDLE_HEADER + slot * BUNDLE_ENTRY, nm);
                char *vp = append_str(text, nm);
                append_str(vp, ZV1_CHEVRON);
                value = text;
            } else {
                value = "\xe6\xb7\xbb\xe5\x8a\xa0\xe6\xbb\xa4\xe9\x95\x9c" ZV1_CHEVRON; /* 添加滤镜 › */
            }
        } else if (code >= 500u && code < 518u) {
            const uint8_t *e = brand_source_entry(library_group, code - 500u);
            if (e) {
                library_name(e, title_text);
                title = title_text;
                value = "\xe9\x80\x89\xe5\x85\xa5" ZV1_CHEVRON; /* 选入 › */
                for (u32 i = 0; i < library_count; i++) {
                    if (zvc_bytes_equal(e, library_bytes + BUNDLE_HEADER + i * BUNDLE_ENTRY, 32)) {
                        if (i == library_target) {
                            value = "\xe5\xbd\x93\xe5\x89\x8d\xe6\xa7\xbd\xe4\xbd\x8d"; /* 当前槽位 */
                        } else {
                            char *p = append_str(text, "\xe5\xb7\xb2\xe5\x9c\xa8 ");
                            p = append_uint(p, i + 1u);
                            append_str(p, " \xe5\x8f\xb7\xe6\xa7\xbd"); /* 号槽 */
                            value = text;
                        }
                        break;
                    }
                }
            }
        }
        break;
    }

    void (*label)(u32, const char *) = (void (*)(u32, const char *))set_dir;
    label(button + 0x7c8u, title);
    label(button + 0xb60u, value);
    return 1;
}

static void refresh_menu(u32 ctx, u32 menu, u32 page_idx_1, u32 cursor, u32 view_base)
{
    MenuNode *tab = (MenuNode *)(ctx + ZV1_DA_TAB_OFFSET);
    tab->selected = (i32)page_idx_1;
    ((MenuNode *)tab->children[page_idx_1 - 1u])->selected = (i32)(cursor + 1u);
    *(u32 *)(menu + 0x1fcu) = cursor;
    ((void (*)(u32, u32))(view_base + 0x7f57f9u))(menu, 0);
}

static int find_code_in_node(const MenuNode *node, u32 *out_code, int *out_page)
{
    for (u32 i = 0; i < 6u; i++) {
        if (node == &lcd_rows[i]) {
            static const u32 p2[6] = {200, 201, 203, 210, 211, 202};
            *out_code = p2[i]; *out_page = 2; return (int)i;
        }
        if (node == &lcd_rows[6u + i]) {
            *out_code = 212u + i; *out_page = 3; return (int)i;
        }
    }
    if (node == &set_rows[0]) {
        *out_code = 230u; *out_page = 4; return 0;
    }
    if (system_page != SYS_TOP) {
        for (u32 i = 0; i < 6u; i++) {
            if (node == &sub_rows[i]) {
                *out_code = sub_codes[i]; *out_page = 1; return (int)i;
            }
        }
    }
    return -1;
}

__attribute__((noinline))
static int system_enter_impl(u32 ctx, u32 leaf, u32 menu, u32 view_base)
{
    system_view_base = view_base;
    MenuNode *node = (MenuNode *)leaf;
    if (system_page == SYS_TOP) {
        for (u32 i = 0; i < 6u; i++) {
            if (node == lut_rows[i]) {
                if (i < 5u && creative_style_inhibited(view_base)) {
                    lut_mode_blocked = 1u;
                    if (library_set_dir) {
                        system_refresh_heading(ctx, menu, library_set_dir, 0u);
                        if (cached_menu_live(ctx, menu, library_set_dir) && row_buttons[i])
                            ((void (*)(u32, const char *))library_set_dir)(
                                row_buttons[i] + 0xB60u,
                                "\xe5\xbd\x93\xe5\x89\x8d\xe6\xa8\xa1\xe5\xbc\x8f\xe4\xb8\x8d\xe5\x8f\xaf\xe7\x94\xa8");
                    }
                    return 0;
                }
                lut_mode_blocked = 0u;
                return -(int)i - 2;
            }
        }
    }
    u32 code = 0;
    int top_page = 1;
    int index = find_code_in_node(node, &code, &top_page);
    if (index < 0)
        return -1;

    if (code >= 200u && code < 218u) lcd_load();
    u32 next_section = system_page;
    u32 next_top_page = (u32)top_page;
    u32 next_cursor = (u32)index;

    if (code == 200u) {
        lcd_commit(lcd_config.params, !lcd_config.enabled);
    } else if (code == 201u) {
        u32 n = sys_preset() + 1u;
        if (n >= ZVP_CAL_PRESET_COUNT) n = 0u;
        lcd_select_preset(n);
    } else if (code == 202u) {
        lcd_reset();
    } else if (code == 203u) {
        lcd_toggle_compare();
    } else if (code >= 210u && code < 218u) {
        edit_parent_page = (u32)top_page;
        edit_param = code - 210u;
        edit_value = lcd_config.params.vals[edit_param];
        edit_step = 1u;
        next_section = SYS_EDIT;
        next_cursor = 0u;
    } else if (code == 220u) {
        zvp_cal_params_t params = lcd_config.params;
        params.vals[edit_param] = (int8_t)edit_value;
        if (!lcd_commit(params, 1)) {
            next_section = SYS_TOP;
            next_top_page = edit_parent_page;
            next_cursor = edit_param < 2u ? edit_param + 3u : edit_param - 2u;
        }
    } else if (code == 221u) {
        edit_value += (int)edit_step;
        if (edit_value > ZVP_CAL_PARAM_MAX) edit_value = ZVP_CAL_PARAM_MAX;
    } else if (code == 222u) {
        edit_value -= (int)edit_step;
        if (edit_value < ZVP_CAL_PARAM_MIN) edit_value = ZVP_CAL_PARAM_MIN;
    } else if (code == 223u) {
        edit_step = (edit_step == 1u) ? 5u : 1u;
    } else if (code == 224u) {
        edit_value = 0;
    } else if (code == 230u) {
        if (!tab7_icon_toggle())
            *(u32 *)(ctx + ZV1_DA_ICON_BANK) ^= 1u;
    } else if (code == 311u) {
        library_slot_page++;
        if (library_slot_page * 5u >= sys_slots_total())
            library_slot_page = 0u;
        next_cursor = 0u;
    } else if (code == 314u) {
        library_look_page++;
        if (library_look_page * 5u >= sys_looks_total())
            library_look_page = 0u;
        next_cursor = 0u;
    } else if (system_page == SYS_SLOTS && code >= 400u && code < 418u) {
        library_target = code - 400u;
        library_error = 0;
        library_commit_failed = 0;
        next_section = SYS_GROUP;
        next_cursor = 0u;
    } else if (system_page == SYS_GROUP && code >= 330u && code <= 333u) {
        library_group = code - 330u;
        library_look_page = 0u;
        next_section = SYS_LOOKS;
        next_cursor = 0u;
    } else if (system_page == SYS_GROUP && code == 320u) {
        if (!zvc_library_remove(library_target)) {
            if (library_target >= library_count && library_count > 0u)
                library_target = library_count - 1u;
            while (library_slot_page * 5u >= sys_slots_total() && library_slot_page > 0u)
                library_slot_page--;
            next_section = SYS_SLOTS;
            next_cursor = library_target - library_slot_page * 5u;
        }
    } else if (system_page == SYS_GROUP && code == 321u) {
        zvc_library_defaults();
        library_slot_page = library_target = 0u;
        next_section = SYS_SLOTS;
        next_cursor = 0u;
    } else if (system_page == SYS_LOOKS && code >= 500u && code < 518u) {
        if (!zvc_library_choose(library_target, library_group, code - 500u)) {
            next_section = SYS_SLOTS;
            next_cursor = library_target - library_slot_page * 5u;
        }
    }

    clear_cached_buttons();
    if (next_section == SYS_TOP) {
        sys_attach_top(ctx, next_top_page);
        refresh_menu(ctx, menu, next_top_page, next_cursor, view_base);
    } else {
        sys_layout_sub(ctx, next_section);
        refresh_menu(ctx, menu, 1u, next_cursor, view_base);
    }
    return 0;
}

/* Intercepts only ViewSettingMenu native action 15 (0x2dbbd4).
 * Returns 1 when stepping back inside our sub-pages (consumes closeView);
 * returns 0 on top-level Tab 7 (pages 1..4) or Tabs 1..6 so Sony closes menu normally. */
__attribute__((noinline))
static int system_menu_back_impl(u32 view_obj, u32 ctx, u32 view_base)
{
    /* Reject inactive/foreign controllers before dereferencing cached nodes. */
    if (!view_obj || *(const u32 *)view_obj != view_base + 0xb0c200u ||
        *(const u32 *)(view_obj + 4u) != 1u)
        return 0;
    if (!ctx || system_page == SYS_TOP)
        return 0;
    MenuNode *tab = (MenuNode *)(ctx + ZV1_DA_TAB_OFFSET);
    MenuNode *root = tab->parent;
    typedef int (*cur_child_fn)(void *, void **);
    void *cur_tab = 0;
    if (!root || !root->vtable || !((cur_child_fn)root->vtable[10])(root, &cur_tab) || cur_tab != (void *)tab)
        return 0;
    u32 menu = *(const u32 *)(ctx + ZV1_DA_LAST_MENU);
    if (!menu)
        return 0;
    system_view_base = view_base;

    u32 next_section = SYS_TOP;
    u32 next_page = 1u;
    u32 next_cursor = 0u;

    if (system_page == SYS_EDIT) {
        next_section = SYS_TOP;
        next_page = edit_parent_page;
        next_cursor = edit_param < 2u ? edit_param + 3u : edit_param - 2u;
    } else if (system_page == SYS_LOOKS) {
        next_section = SYS_GROUP;
        next_cursor = library_group < 4u ? library_group : 0u;
    } else if (system_page == SYS_GROUP) {
        next_section = SYS_SLOTS;
        next_cursor = library_target >= library_slot_page * 5u ? library_target - library_slot_page * 5u : 0u;
    } else if (system_page == SYS_SLOTS) {
        if (library_changes() && !library_commit_failed) {
            if (zvc_library_apply() != 0) {
                library_commit_failed = 1u;
                clear_cached_buttons();
                sys_layout_sub(ctx, SYS_SLOTS);
                refresh_menu(ctx, menu, 1u, 0u, view_base);
                if (library_set_dir)
                    system_refresh_heading(ctx, menu, library_set_dir, 0u);
                return 1;
            }
        } else {
            zvc_library_discard();
        }
        library_commit_failed = 0u;
        next_section = SYS_TOP;
        next_page = 1u;
        next_cursor = 5u;
    }

    clear_cached_buttons();
    if (next_section == SYS_TOP) {
        sys_attach_top(ctx, next_page);
        refresh_menu(ctx, menu, next_page, next_cursor, view_base);
    } else {
        sys_layout_sub(ctx, next_section);
        refresh_menu(ctx, menu, 1u, next_cursor, view_base);
    }
    if (library_set_dir)
        system_refresh_heading(ctx, menu, library_set_dir, 0u);
    return 1;
}

__attribute__((visibility("hidden"), target("arm")))
int zvc_system_enter(u32 ctx, u32 leaf, u32 menu, u32 view_base)
{
    return system_enter_impl(ctx, leaf, menu, view_base);
}

__attribute__((visibility("hidden"), target("arm")))
int zvc_system_menu_back(u32 view_obj, u32 ctx, u32 view_base)
{
    return system_menu_back_impl(view_obj, ctx, view_base);
}
