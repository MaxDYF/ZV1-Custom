/* SPDX-License-Identifier: MIT
 * Edit the active 18-slot catalog in memory across 4 brand groups (26 unique
 * built-in looks, zero duplicates) and auto-commit in one atomic hot-update
 * transaction when stepping back to Page 1 via hardware MENU.
 */
static uint8_t library_base[BUNDLE_MAX], library_bytes[BUNDLE_MAX];
static uint8_t library_config[sizeof(ZvcConfigState)];
static int library_size, library_config_size, library_ready, library_error, library_swapped;
static u32 library_count, library_slot_page, library_group, library_look_page, library_target;
static LvState *library_live;
static u32 library_ctx, library_save, library_menu;
static void system_slots_open(u32 ctx, u32 menu);

static void library_word(uint8_t *p, u32 v)
{
    for (u32 i = 0; i < 4; i++)
        p[i] = (uint8_t)(v >> (i * 8));
}

static void library_seal(void)
{
    library_size = (int)(BUNDLE_HEADER + library_count * BUNDLE_ENTRY + 4u);
    library_word(library_bytes + 12, library_count);
    library_word(library_bytes + library_size - 4, zvc_crc32(library_bytes, (u32)library_size - 4u));
}

static u32 library_changes(void)
{
    if (!library_ready)
        return 0;
    u32 count = zvc_le32(library_base + 12), changed = 0;
    for (u32 i = 0; i < library_count || i < count; i++)
        if (i >= library_count || i >= count ||
            !zvc_bytes_equal(library_base + BUNDLE_HEADER + i * BUNDLE_ENTRY,
                             library_bytes + BUNDLE_HEADER + i * BUNDLE_ENTRY, BUNDLE_ENTRY))
            changed++;
    return changed;
}

static void library_name(const uint8_t *entry, char name[32])
{
    if (zvc_entry_text(entry + 32, 64, name))
        append_str(name, "\xe6\x97\xa0\xe6\x95\x88\xe9\x85\x8d\xe6\x96\xb9"); /* 无效配方 */
}

static const uint8_t *brand_source_entry(u32 group, u32 entry)
{
    if (group >= 4u || entry >= brand_counts[group])
        return 0;
    u32 p = brand_pack[group][entry];
    u32 idx = brand_entry[group][entry];
    if (p >= 3u || idx >= zvc_le32(builtin_bytes[p] + 12))
        return 0;
    return builtin_bytes[p] + BUNDLE_HEADER + idx * BUNDLE_ENTRY;
}

__attribute__((visibility("hidden"), target("arm")))
int zvc_library_choose(u32 slot, u32 group, u32 entry)
{
    const uint8_t *source = brand_source_entry(group, entry);
    if (!library_ready || !source || slot > library_count || slot >= 18u)
        return library_error = -22;
    uint8_t *target = library_bytes + BUNDLE_HEADER + slot * BUNDLE_ENTRY;
    library_swapped = 0;
    for (u32 i = 0; i < library_count; i++) {
        uint8_t *other = library_bytes + BUNDLE_HEADER + i * BUNDLE_ENTRY;
        if (i != slot && zvc_bytes_equal(other, source, 32)) {
            if (slot == library_count)
                return library_error = -17;
            zvc_copy(other, target, BUNDLE_ENTRY);
            library_swapped = 1;
            break;
        }
    }
    zvc_copy(target, source, BUNDLE_ENTRY);
    if (slot == library_count)
        library_count++;
    library_seal();
    return library_error = 0;
}

__attribute__((visibility("hidden"), target("arm")))
int zvc_library_remove(u32 slot)
{
    if (!library_ready || slot >= library_count)
        return library_error = -22;
    if (library_count <= 1u)
        return library_error = -16;
    for (u32 i = slot; i + 1u < library_count; i++) {
        uint8_t *dst = library_bytes + BUNDLE_HEADER + i * BUNDLE_ENTRY;
        const uint8_t *src = dst + BUNDLE_ENTRY;
        zvc_copy(dst, src, BUNDLE_ENTRY);
    }
    library_count--;
    library_swapped = 0;
    library_seal();
    return library_error = 0;
}

__attribute__((visibility("hidden"), target("arm")))
void zvc_library_defaults(void)
{
    if (!library_ready)
        return;
    library_size = (int)builtin_sizes[0];
    library_count = 18u;
    zvc_copy(library_bytes, builtin_bytes[0], (u32)library_size);
    library_error = library_swapped = 0;
}

__attribute__((visibility("hidden")))
void zvc_library_discard(void)
{
    library_ready = 0;
    library_error = 0;
    library_swapped = 0;
}

__attribute__((noinline))
static int library_apply_impl(void)
{
    if (!library_ready || !library_live || library_live->active || library_live->names_saved)
        return library_error = -16;
    int base_size = (int)(BUNDLE_HEADER + zvc_le32(library_base + 12) * BUNDLE_ENTRY + 4u);
    int size = read_all(CALL(5, ZVC_LOOK_PATH, O_NOFOLLOW, 0), preview.previous, BUNDLE_MAX);
    uint8_t cfg[sizeof(ZvcConfigState)];
    int cfg_size = read_all(CALL(5, CONFIG_PATH, O_NOFOLLOW, 0), cfg, sizeof(cfg));
    if (size != base_size || !zvc_bytes_equal(preview.previous, library_base, (u32)base_size) ||
        cfg_size != library_config_size || (cfg_size > 0 && !zvc_bytes_equal(cfg, library_config, (u32)cfg_size)))
        return library_error = -116;
    if (!library_changes()) {
        library_ready = 0;
        return library_error = 0;
    }
    uint8_t *state = (uint8_t *)&preview.next;
    for (u32 i = 0; i < sizeof(preview.next); i++)
        state[i] = 0;
    preview.size = library_size;
    zvc_copy(preview.bytes, library_bytes, (u32)library_size);
    int rc = zvc_parse_bundle(preview.bytes, preview.size, &preview.next, &preview.digest);
    if (rc)
        return library_error = rc;
    /* Preserve saved adjustments only for byte-identical surviving recipes.
     * Replaced recipes use their own defaults; commit selects Off cleanly. */
    for (u32 i = 1; i < preview.next.num_slots; i++) {
        preview.next.sharpness[i] = ZVC_SHARPNESS_NATIVE;
        for (u32 j = 1; j < library_live->num_slots; j++)
            if (zvc_bytes_equal(library_bytes + BUNDLE_HEADER + (i - 1u) * BUNDLE_ENTRY,
                                library_base + BUNDLE_HEADER + (j - 1u) * BUNDLE_ENTRY, BUNDLE_ENTRY)) {
                preview.next.adjust[i] = library_live->adjust[j];
                preview.next.sharpness[i] = library_live->sharpness[j];
                break;
            }
    }
    zvc_sd_binding.state = (u32)library_live;
    zvc_sd_binding.da_ctx = library_ctx;
    zvc_sd_binding.save_config = library_save;
    zvc_keep_install_adjust = 1;
    rc = install();
    zvc_keep_install_adjust = 0;
    if (rc) {
        switch_error = rc;
        return library_error = rc;
    }
    zvc_copy(library_live, &preview.next, sizeof(*library_live));
    *(u32 *)(library_ctx + ZVC_DA_SELECTED) = 0;
    *(u32 *)(library_ctx + ZVC_DA_ROW_SELECTED) = 1;
    for (u32 i = 0; i < 3; i++)
        *(u32 *)(library_ctx + ZVC_DA_OPTION_STATE + i * ZVC_DA_OPTION_STRIDE) = i ? 1u : 2u;
    active_pack_id = (uint8_t)identify_bundle_bytes(library_bytes, library_size);
    active_pack_known = 1;
    switch_error = library_error = 0;
    library_ready = 0;
    return 0;
}

__attribute__((noinline))
static int builtin_switch_impl(LvState *live, u32 ctx, u32 save_config, u32 menu, u32 set_dir)
{
    if (!live || live->magic != LUT_MAGIC || live->active || live->names_saved || !ctx || !save_config)
        return -16;
    library_ready = 0;
    int size = read_all(CALL(5, ZVC_LOOK_PATH, O_NOFOLLOW, 0), library_base, BUNDLE_MAX);
    u32 digest;
    if (zvc_parse_bundle(library_base, size, &preview.next, &digest) || live->num_slots != preview.next.num_slots)
        return library_error = -22;
    for (u32 i = 1; i < live->num_slots; i++)
        if (!zvc_id_equal(live->look_ids[i], preview.next.look_ids[i]))
            return library_error = -116;
    library_config_size = read_all(CALL(5, CONFIG_PATH, O_NOFOLLOW, 0), library_config, sizeof(library_config));
    if (library_config_size != -2) {
        u32 version = zvc_le32(library_config + 4);
        if (!((library_config_size == (int)sizeof(library_config) && version == ZVC_CFG_VERSION) ||
              (library_config_size == ZVC_CFG_V4_CRC_OFFSET + 4 && version == 4)) ||
            zvc_le32(library_config) != ZVC_CFG_MAGIC ||
            zvc_crc32(library_config, (u32)library_config_size - 4u) != zvc_le32(library_config + library_config_size - 4))
            return library_error = -22;
    }
    zvc_copy(library_bytes, library_base, (u32)size);
    library_size = size;
    library_count = live->num_slots - 1u;
    library_live = live;
    library_ctx = ctx;
    library_save = save_config;
    library_menu = menu;
    library_set_dir = set_dir;
    library_target = library_slot_page = library_group = library_look_page = 0;
    library_error = library_swapped = 0;
    library_ready = 1;
    system_slots_open(ctx, menu);
    return 0;
}

__attribute__((visibility("hidden"), target("arm")))
int zvc_library_apply(void)
{
    return library_apply_impl();
}

__attribute__((visibility("hidden"), target("arm")))
int zvc_builtin_switch(LvState *live, u32 ctx, u32 save_config, u32 menu, u32 set_dir)
{
    return builtin_switch_impl(live, ctx, save_config, menu, set_dir);
}
