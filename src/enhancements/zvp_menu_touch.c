/* SPDX-License-Identifier: GPL-3.0-only
 * Derived from nolan2628/ZVE10-Plugin, commit 44d74f5b82184b7c4cb60d2d9e1e9399e49f7114.
 * Portable logic only; no ZV-E10 addresses or hardware entry points.
 */
#include "zvp_menu_touch.h"
static int iabs_val(int v)
{
    return (v < 0) ? -v : v;
}

int zvp_menu_touch_fn_tile_index(int16_t x, int16_t y)
{
    /* y < 260 属于上方实时取景区域，点击触发取消退出 Fn 菜单 */
    if (y < 260) {
        return -1;
    }
    int col;
    if (x < 110) {
        col = 0;
    } else if (x < 215) {
        col = 1;
    } else if (x < 320) {
        col = 2;
    } else if (x < 425) {
        col = 3;
    } else if (x < 530) {
        col = 4;
    } else {
        col = 5;
    }
    int row = (y >= 370) ? 1 : 0;
    int idx = row * 6 + col;
    if (idx < 0) idx = 0;
    if (idx > 11) idx = 11;
    return idx;
}

zvp_mtf_gesture_t zvp_menu_touch_classify_main_swipe(int dx, int dy, bool has_press)
{
    if (!has_press) {
        return ZVP_MTF_GESTURE_TAP;
    }
    if (iabs_val(dx) >= 48 && iabs_val(dx) > 2 * iabs_val(dy)) {
        return (dx < 0) ? ZVP_MTF_GESTURE_SWIPE_LEFT : ZVP_MTF_GESTURE_SWIPE_RIGHT;
    }
    return ZVP_MTF_GESTURE_TAP;
}

zvp_mtf_gesture_t zvp_menu_touch_classify_popup_swipe(int dx, int dy, bool has_press)
{
    if (!has_press) {
        return ZVP_MTF_GESTURE_TAP;
    }
    if (iabs_val(dy) >= 36 && iabs_val(dy) > iabs_val(dx)) {
        return (dy < 0) ? ZVP_MTF_GESTURE_SWIPE_UP : ZVP_MTF_GESTURE_SWIPE_DOWN;
    }
    return ZVP_MTF_GESTURE_TAP;
}

int zvp_menu_touch_fn_ring_steps(uint32_t cur_idx, uint32_t target_idx, int *out_dir_action)
{
    uint32_t c = (cur_idx <= 11u) ? cur_idx : 0u;
    uint32_t t = (target_idx <= 11u) ? target_idx : 0u;
    int diff = ((int)t - (int)c + 12) % 12;
    if (diff <= 6) {
        if (out_dir_action) *out_dir_action = 1; /* RIGHT (+1) */
        return diff;
    }
    if (out_dir_action) *out_dir_action = 0;     /* LEFT (-1) */
    return 12 - diff;
}

zvp_mtf_gesture_t zvp_menu_touch_classify_pb_swipe(int dx, int dy, int max_travel, bool has_press)
{
    (void)max_travel;
    return zvp_menu_touch_classify_main_swipe(dx, dy, has_press);
}

bool zvp_menu_touch_is_double_tap(uint32_t dt_ms,
                                  int16_t cur_x, int16_t cur_y,
                                  int16_t prev_x, int16_t prev_y,
                                  bool prev_valid, int max_travel)
{
    if (!prev_valid || max_travel > 20 || dt_ms == 0u || dt_ms > 380u) {
        return false;
    }
    return iabs_val((int)cur_x - (int)prev_x) <= 40 &&
           iabs_val((int)cur_y - (int)prev_y) <= 40;
}

int zvp_menu_touch_zoom_pan_step(int *accum_dx, int *accum_dy, int step_px)
{
    if (!accum_dx || !accum_dy || step_px <= 0) {
        return -1;
    }
    int ax = iabs_val(*accum_dx);
    int ay = iabs_val(*accum_dy);
    if (ax >= ay && ax >= step_px) {
        if (*accum_dx > 0) {
            *accum_dx -= step_px;
            return 2; /* LEFT: 手指右拖，视口左移 */
        }
        *accum_dx += step_px;
        return 3; /* RIGHT: 手指左拖，视口右移 */
    }
    if (ay >= step_px) {
        if (*accum_dy > 0) {
            *accum_dy -= step_px;
            return 0; /* UP: 手指下拖，视口上移 */
        }
        *accum_dy += step_px;
        return 1; /* DOWN: 手指上拖，视口下移 */
    }
    return -1;
}

int zvp_menu_touch_visible_rows(int total_rows)
{
    if (total_rows < 0 || total_rows > 16) {
        return -1;
    }
    return (total_rows > 6) ? 6 : total_rows;
}

int zvp_menu_touch_pb_swipe_action(zvp_mtf_gesture_t swipe)
{
    if (swipe == ZVP_MTF_GESTURE_SWIPE_LEFT) {
        return 14; /* ViewSinglePb::slot73 act 14 -> 0xd04 (+jump_count 下一张) */
    }
    if (swipe == ZVP_MTF_GESTURE_SWIPE_RIGHT) {
        return 12; /* ViewSinglePb::slot73 act 12 -> 0xd05 (-jump_count 上一张) */
    }
    return -1;
}

bool zvp_menu_touch_is_fn_grid_state(uint32_t fn_state)
{
    /* viewUnified4.so @ 0x22c56a / 0x231bf8 及 2.03 实机日志实证：
     * [view_fn+0x398] == 1 表示处于 2x6 快捷瓷砖主菜单；2/3 表示已进入某项二级子选择条或滑块。 */
    return fn_state == 1u;
}

