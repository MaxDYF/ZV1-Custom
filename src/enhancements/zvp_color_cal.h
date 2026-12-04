/* SPDX-License-Identifier: GPL-3.0-only
 * Derived from nolan2628/ZVE10-Plugin, commit 44d74f5b82184b7c4cb60d2d9e1e9399e49f7114.
 * Portable logic only; no ZV-E10 addresses or hardware entry points.
 */
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#define ZVP_CAL_LUT_POINTS           33u
#define ZVP_CAL_LUT_CH_STRIDE        0x50u       /* 80 字节 (实际前 66 字节为 33 x uint16_t) */
#define ZVP_CAL_LUT_CH_BYTES         (ZVP_CAL_LUT_POINTS * 2u) /* 66 字节 */
#define ZVP_CAL_LUT_BUF_BYTES        256u
#define ZVP_CAL_MTX_ELEMS            9u
#define ZVP_CAL_MTXA_BYTES           18u
#define ZVP_CAL_MTX_UNIT_Q9          512         /* 0x200 = 1.0 (Q2.9) */
#define ZVP_CAL_LUT_MAX_VAL          2047u       /* 11-bit 上限 0x7ff */

/* 由真机实测验证：Slot0 MatrixA 与 1D LUT 硬件通道序为标准 [R, G, B]
 * （旧版曾误按 MatrixB 的 Y/Cb/Cr 列序设为 [G, B, R]，实测确认 R/G/B 错位一位） */
#define ZVP_CAL_HW_CH_R              0u
#define ZVP_CAL_HW_CH_G              1u
#define ZVP_CAL_HW_CH_B              2u

#define ZVP_CAL_PARAM_MIN            (-30)
#define ZVP_CAL_PARAM_MAX            30

#define ZVP_CAL_CFG_DIR              "/setting/zvc"
#define ZVP_CAL_CFG_PATH             "/setting/zvc/cal.cfg"
#define ZVP_CAL_CFG_MAGIC            0x4C41435Au /* "ZCAL" */
#define ZVP_CAL_CFG_VERSION          1u

typedef enum {
    ZVP_CAL_PARAM_TEMP = 0,     /* 色温: 负冷蓝 / 正暖黄 */
    ZVP_CAL_PARAM_TINT = 1,     /* 色调: 负偏绿 / 正品红 */
    ZVP_CAL_PARAM_SAT = 2,      /* 饱和度 */
    ZVP_CAL_PARAM_CONTRAST = 3, /* 对比度 */
    ZVP_CAL_PARAM_GAMMA = 4,    /* 伽马 (中间调明暗) */
    ZVP_CAL_PARAM_GAIN_R = 5,   /* R 增益 */
    ZVP_CAL_PARAM_GAIN_G = 6,   /* G 增益 */
    ZVP_CAL_PARAM_GAIN_B = 7,   /* B 增益 */
    ZVP_CAL_PARAM_COUNT = 8
} zvp_cal_param_t;

typedef enum {
    ZVP_CAL_PRESET_CUSTOM = 0,
    ZVP_CAL_PRESET_D65_STD = 1,
    ZVP_CAL_PRESET_APPLE_P3 = 2,
    ZVP_CAL_PRESET_COOL_CLEAR = 3,
    ZVP_CAL_PRESET_HIGH_CONTRAST = 4,
    ZVP_CAL_PRESET_LOW_SAT = 5,
    ZVP_CAL_PRESET_COUNT = 6
} zvp_cal_preset_t;

typedef struct zvp_cal_params {
    int8_t vals[ZVP_CAL_PARAM_COUNT];
} zvp_cal_params_t;

typedef struct zvp_cal_preset_info {
    const char      *name;
    const char      *short_name;
    zvp_cal_params_t params;
} zvp_cal_preset_info_t;

typedef struct zvp_cal_hw_payload {
    uint16_t mtx_a[ZVP_CAL_MTX_ELEMS];      /* 硬件通道序 3x3 11-bit 有符号 Q2.9 (0x7ff mask) */
    uint16_t lut_ch[3][ZVP_CAL_LUT_POINTS]; /* 硬件通道序 3x33 点 11-bit (0..2047) */
} zvp_cal_hw_payload_t;


uint32_t zvp_cal_crc32(const void *, size_t);
int8_t zvp_cal_clamp_param(int);
const zvp_cal_preset_info_t *zvp_cal_get_presets(size_t *);
const zvp_cal_preset_info_t *zvp_cal_get_preset(uint8_t);
void zvp_cal_params_zero(zvp_cal_params_t *);
double zvp_cal_pow(double, double);
void zvp_cal_build_payload(const zvp_cal_hw_payload_t *, const zvp_cal_params_t *, zvp_cal_hw_payload_t *);
