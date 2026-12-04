/* SPDX-License-Identifier: GPL-3.0-only
 * Derived from nolan2628/ZVE10-Plugin, commit 44d74f5b82184b7c4cb60d2d9e1e9399e49f7114.
 * Portable logic only; no ZV-E10 addresses or hardware entry points.
 */
#include "zvp_color_cal.h"
#include "zvp_i18n.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>

#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L
_Static_assert(sizeof(zvp_cal_params_t) == 8, "zvp_cal_params_t must be 8 bytes");

#endif

#define ZVP_CAL_CFG_SAVE_DEBOUNCE_MS   600u
#define ZVP_CAL_BOOT_RETRY_MS          500u

static const zvp_cal_preset_info_t s_cal_presets[ZVP_CAL_PRESET_COUNT] = {
    { ZVP_TR("自定义调节", "Custom Adjust"),     ZVP_TR("自定义", "Custom"),   { {   0,   0,   0,   0,   0,   0,   0,   0 } } },
    { ZVP_TR("D65 标准中性", "D65 Standard"),    ZVP_TR("D65标准", "D65 Std"), { {   6,   2,   0,   2,   0,   0,   0,   0 } } },
    { ZVP_TR("苹果 P3 倾向", "Apple P3 Tone"),   ZVP_TR("苹果风", "Apple P3"), { {  10,   3,   5,   4,   4,   0,   0,   0 } } },
    { ZVP_TR("清晰冷白监看", "Crisp Cool White"),ZVP_TR("冷白", "Cool"),       { {  -8,   0,   4,   6,   2,   0,   0,   0 } } },
    { ZVP_TR("户外高反差", "Outdoor Hi-Con"),    ZVP_TR("高对比", "Hi-Con"),   { {   2,   0,   6,  12,   5,   0,   0,   0 } } },
    { ZVP_TR("低饱和灰度向", "Low-Sat Neutral"), ZVP_TR("低饱和", "Low-Sat"),  { {   0,   0, -14,   2,   0,   0,   0,   0 } } },
};

uint32_t zvp_cal_crc32(const void *data, size_t len)
{
    const uint8_t *p = (const uint8_t *)data;
    uint32_t c = ~0u;
    for (size_t i = 0u; i < len; i++) {
        c ^= p[i];
        for (uint32_t j = 0u; j < 8u; j++) {
            c = (c >> 1) ^ ((0u - (c & 1u)) & 0xedb88320u);
        }
    }
    return ~c;
}

int8_t zvp_cal_clamp_param(int val)
{
    if (val < ZVP_CAL_PARAM_MIN) return (int8_t)ZVP_CAL_PARAM_MIN;
    if (val > ZVP_CAL_PARAM_MAX) return (int8_t)ZVP_CAL_PARAM_MAX;
    return (int8_t)val;
}

const zvp_cal_preset_info_t *zvp_cal_get_presets(size_t *out_count)
{
    if (out_count) {
        *out_count = ZVP_CAL_PRESET_COUNT;
    }
    return s_cal_presets;
}

const zvp_cal_preset_info_t *zvp_cal_get_preset(uint8_t idx)
{
    if (idx >= ZVP_CAL_PRESET_COUNT) {
        return &s_cal_presets[0];
    }
    return &s_cal_presets[idx];
}

void zvp_cal_params_zero(zvp_cal_params_t *out_p)
{
    if (out_p) {
        memset(out_p, 0, sizeof(*out_p));
    }
}

static void init_default_linear_payload(zvp_cal_hw_payload_t *out_p)
{
    memset(out_p, 0, sizeof(*out_p));
    for (uint32_t ch = 0u; ch < 3u; ch++) {
        out_p->mtx_a[ch * 3u + ch] = (uint16_t)ZVP_CAL_MTX_UNIT_Q9;
        for (uint32_t i = 0u; i < ZVP_CAL_LUT_POINTS; i++) {
            uint32_t v = (i == ZVP_CAL_LUT_POINTS - 1u) ? ZVP_CAL_LUT_MAX_VAL : (i * 64u);
            out_p->lut_ch[ch][i] = (uint16_t)v;
        }
    }
}

static int16_t sign_ext_11bit(uint16_t raw)
{
    uint16_t v = raw & 0x7FFu;
    if (v & 0x400u) {
        return (int16_t)((int32_t)v - 2048);
    }
    return (int16_t)v;
}

static double clamp01(double v)
{
    if (v < 0.0) return 0.0;
    if (v > 1.0) return 1.0;
    return v;
}

static int32_t cal_round_i32(double v)
{
    return (v >= 0.0) ? (int32_t)(v + 0.5) : (int32_t)(v - 0.5);
}

/* 零 libm 外部符号依赖的高精度 exp(x), 避免引入 pow@GLIBC_2.29 等高版本符号 */
static double cal_exp(double x)
{
    static const double k_ln2 = 0.69314718055994530942;
    if (x < -20.0) return 0.0;
    if (x > 20.0) x = 20.0;

    int32_t k = cal_round_i32(x / k_ln2);
    double r = x - (double)k * k_ln2;
    double term = 1.0;
    double sum = 1.0;
    for (int32_t n = 1; n <= 12; n++) {
        term *= r / (double)n;
        sum += term;
    }
    while (k > 0) {
        sum *= 2.0;
        k--;
    }
    while (k < 0) {
        sum *= 0.5;
        k++;
    }
    return sum;
}

static double cal_ln(double x)
{
    static const double k_ln2 = 0.69314718055994530942;
    if (x <= 0.0) return -20.0;
    int32_t e = 0;
    while (x >= 1.4142135623730951) {
        x *= 0.5;
        e++;
    }
    while (x < 0.7071067811865475) {
        x *= 2.0;
        e--;
    }
    double u = (x - 1.0) / (x + 1.0);
    double u2 = u * u;
    double p = u;
    double sum = 0.0;
    for (int32_t n = 1; n <= 15; n += 2) {
        sum += p / (double)n;
        p *= u2;
    }
    return 2.0 * sum + (double)e * k_ln2;
}

double zvp_cal_pow(double base, double exp_v)
{
    if (base <= 0.0) return 0.0;
    if (base == 1.0 || exp_v == 0.0) return 1.0;
    return cal_exp(exp_v * cal_ln(base));
}

static uint16_t pack_11bit_signed(double val_f)
{
    int32_t q = cal_round_i32(val_f * (double)ZVP_CAL_MTX_UNIT_Q9);
    if (q < -1024) q = -1024;
    if (q > 1023)  q = 1023;
    return (uint16_t)((uint32_t)q & 0x7FFu);
}

/*
 * 结合出厂原厂基准 (Matrix A + 3x33 1D LUT) 叠加用户实时校色参数：
 * 1) 1D LUT 负责 Gamma 幂次 + 平滑 S 曲线对比度（保留出厂非线性基准）；
 * 2) 3x3 CCM (Matrix A) 负责 BT.601 饱和度矩阵与亮度归一化 RGB 增益/色温/色调。
 */
void zvp_cal_build_payload(const zvp_cal_hw_payload_t *factory_base,
                           const zvp_cal_params_t *params,
                           zvp_cal_hw_payload_t *out_payload)
{
    if (!out_payload) {
        return;
    }

    zvp_cal_hw_payload_t base;
    if (factory_base) {
        base = *factory_base;
    } else {
        init_default_linear_payload(&base);
    }

    zvp_cal_params_t p;
    if (params) {
        p = *params;
    } else {
        zvp_cal_params_zero(&p);
    }

    bool all_zero = true;
    for (uint32_t i = 0u; i < ZVP_CAL_PARAM_COUNT; i++) {
        if (p.vals[i] != 0) {
            all_zero = false;
            break;
        }
    }
    if (all_zero) {
        *out_payload = base;
        return;
    }

    /* --- 1. 构造 1D LUT 曲线映射 (Gamma + Contrast)，叠加以出厂原厂曲线为输入 --- */
    double gamma_val = (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_GAMMA]);
    double contrast_val = (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_CONTRAST]);
    double gamma_exp = zvp_cal_pow(2.0, -gamma_val * 0.015);
    double contrast_k = contrast_val * 0.035; /* 正值 S 曲线拉大反差，负值压低反差 */

    for (uint32_t hw_ch = 0u; hw_ch < 3u; hw_ch++) {
        for (uint32_t i = 0u; i < ZVP_CAL_LUT_POINTS; i++) {
            double x = (double)(base.lut_ch[hw_ch][i] & ZVP_CAL_LUT_MAX_VAL) / (double)ZVP_CAL_LUT_MAX_VAL;
            x = clamp01(x);

            /* 保持绝对黑位与最大白位连续的同时施加 Gamma */
            double y = zvp_cal_pow(x, gamma_exp);

            /* 围绕 0.5 中灰的连续平滑反差曲线：y + k * (y - 0.5) * 4 * y * (1 - y) */
            if (contrast_k >= 0.0) {
                double s_term = 4.0 * y * (1.0 - y) * (y - 0.5);
                y = y + contrast_k * s_term;
            } else {
                /* 负对比度平滑向 0.5 收敛 */
                double blend = -contrast_val / 45.0; /* 最大约 0.67 柔和收敛 */
                y = y * (1.0 - blend) + 0.5 * blend;
            }

            y = clamp01(y);
            int32_t q = cal_round_i32(y * (double)ZVP_CAL_LUT_MAX_VAL);
            if (q < 0) q = 0;
            if (q > (int32_t)ZVP_CAL_LUT_MAX_VAL) q = (int32_t)ZVP_CAL_LUT_MAX_VAL;
            out_payload->lut_ch[hw_ch][i] = (uint16_t)q;
        }
    }

    /* --- 2. 构造逻辑 RGB 线性校色矩阵：Gain(Temp/Tint/RGB) * Saturation * OrigMtxA --- */
    double temp = (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_TEMP]);
    double tint = (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_TINT]);
    double sat  = 1.0 + (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_SAT]) * 0.025;
    double gr   = 1.0 + (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_GAIN_R]) * 0.012;
    double gg   = 1.0 + (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_GAIN_G]) * 0.012;
    double gb   = 1.0 + (double)zvp_cal_clamp_param(p.vals[ZVP_CAL_PARAM_GAIN_B]) * 0.012;

    double w_r = gr * (1.0 + temp * 0.011 + tint * 0.004);
    double w_g = gg * (1.0 - tint * 0.010);
    double w_b = gb * (1.0 - temp * 0.011 + tint * 0.004);

    if (w_r < 0.25) w_r = 0.25;
    if (w_g < 0.25) w_g = 0.25;
    if (w_b < 0.25) w_b = 0.25;

    /* 当用户未独立大幅调高某色时，按人眼亮度权重保持色温/色调偏置后画面整体亮度恒定；
     * 若显式调整 R/G/B 增益，保留增益与色温叠加后的相对比值并防止 Q2.9 溢出 [0.2, 1.85] */
    double luma_norm = 0.299 * w_r + 0.587 * w_g + 0.114 * w_b;
    double avg_gain = 0.299 * gr + 0.587 * gg + 0.114 * gb;
    if (luma_norm > 0.01) {
        double corr = avg_gain / luma_norm;
        w_r *= corr;
        w_g *= corr;
        w_b *= corr;
    }

    static const double k_luma_w[3] = { 0.299, 0.587, 0.114 };
    const double gains[3] = { w_r, w_g, w_b };
    double user_rgb[3][3];
    for (uint32_t r = 0u; r < 3u; r++) {
        for (uint32_t c = 0u; c < 3u; c++) {
            double sat_term = (1.0 - sat) * k_luma_w[c] + ((r == c) ? sat : 0.0);
            user_rgb[r][c] = gains[r] * sat_term;
        }
    }

    /* 经真机实测确认：VPH Matrix A 硬件 3x3 系数采用转置布局（行代表输入通道 c、列代表输出通道 r，
     * 即 out[r] = sum_c mtx_a[c * 3 + r] * in[c]）。因此此处按 [k_hw_map[c] * 3 + k_hw_map[r]] 读写。 */
    static const uint32_t k_hw_map[3] = { ZVP_CAL_HW_CH_R, ZVP_CAL_HW_CH_G, ZVP_CAL_HW_CH_B };
    double orig_rgb[3][3];
    for (uint32_t r = 0u; r < 3u; r++) {
        for (uint32_t c = 0u; c < 3u; c++) {
            uint16_t raw = base.mtx_a[k_hw_map[c] * 3u + k_hw_map[r]];
            orig_rgb[r][c] = (double)sign_ext_11bit(raw) / (double)ZVP_CAL_MTX_UNIT_Q9;
        }
    }

    /* out_rgb = user_rgb * orig_rgb，按硬件转置布局写入 [R, G, B] */
    for (uint32_t r = 0u; r < 3u; r++) {
        for (uint32_t c = 0u; c < 3u; c++) {
            double acc = 0.0;
            for (uint32_t k = 0u; k < 3u; k++) {
                acc += user_rgb[r][k] * orig_rgb[k][c];
            }
            out_payload->mtx_a[k_hw_map[c] * 3u + k_hw_map[r]] = pack_11bit_signed(acc);
        }
    }
}

