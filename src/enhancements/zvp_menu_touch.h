/* SPDX-License-Identifier: GPL-3.0-only
 * Derived from nolan2628/ZVE10-Plugin, commit 44d74f5b82184b7c4cb60d2d9e1e9399e49f7114.
 * Portable logic only; no ZV-E10 addresses or hardware entry points.
 */
#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef enum {
    ZVP_MTF_GESTURE_TAP = 0,
    ZVP_MTF_GESTURE_SWIPE_LEFT = 1,
    ZVP_MTF_GESTURE_SWIPE_RIGHT = 2,
    ZVP_MTF_GESTURE_SWIPE_UP = 3,
    ZVP_MTF_GESTURE_SWIPE_DOWN = 4
} zvp_mtf_gesture_t;

int zvp_menu_touch_fn_tile_index(int16_t x, int16_t y);
zvp_mtf_gesture_t zvp_menu_touch_classify_main_swipe(int dx, int dy, bool has_press);
zvp_mtf_gesture_t zvp_menu_touch_classify_popup_swipe(int dx, int dy, bool has_press);
int zvp_menu_touch_fn_ring_steps(uint32_t cur_idx, uint32_t target_idx, int *out_dir_action);
zvp_mtf_gesture_t zvp_menu_touch_classify_pb_swipe(int dx, int dy, int max_travel, bool has_press);
bool zvp_menu_touch_is_double_tap(uint32_t dt_ms,
                                  int16_t cur_x, int16_t cur_y,
                                  int16_t prev_x, int16_t prev_y,
                                  bool prev_valid, int max_travel);
int zvp_menu_touch_zoom_pan_step(int *accum_dx, int *accum_dy, int step_px);
int zvp_menu_touch_visible_rows(int total_rows);
int zvp_menu_touch_pb_swipe_action(zvp_mtf_gesture_t swipe);
bool zvp_menu_touch_is_fn_grid_state(uint32_t fn_state);

