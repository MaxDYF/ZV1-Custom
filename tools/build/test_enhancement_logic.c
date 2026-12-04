/* SPDX-License-Identifier: GPL-3.0-only */
#include "zvp_color_cal.h"
#include "zvp_menu_touch.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    zvp_cal_params_t p = {{0}};
    zvp_cal_hw_payload_t base, result;
    zvp_cal_build_payload(NULL, &p, &base);
    for (int i=0;i<9;i++) assert(base.mtx_a[i] == (i%4==0 ? 512 : 0));
    for (int ch=0;ch<3;ch++) {
        assert(base.lut_ch[ch][0]==0 && base.lut_ch[ch][32]==2047);
        for (int i=1;i<33;i++) assert(base.lut_ch[ch][i]>=base.lut_ch[ch][i-1]);
    }
    for(int param=0;param<8;param++) for(int v=-30;v<=30;v++) {
        memset(&p,0,sizeof(p));p.vals[param]=v;
        zvp_cal_build_payload(&base,&p,&result);
        for(int i=0;i<9;i++) assert(result.mtx_a[i]<=2047);
        for(int ch=0;ch<3;ch++) for(int i=0;i<33;i++) {
            assert(result.lut_ch[ch][i]<=2047);
            if(i) assert(result.lut_ch[ch][i]>=result.lut_ch[ch][i-1]);
        }
    }
    for(int from=0;from<12;from++) for(int to=0;to<12;to++) {
        int dir, steps=zvp_menu_touch_fn_ring_steps(from,to,&dir);
        assert(steps<=6 && (from+(dir?steps:-steps)+12)%12==to);
    }
    assert(zvp_menu_touch_classify_main_swipe(-48,0,true)==ZVP_MTF_GESTURE_SWIPE_LEFT);
    assert(zvp_menu_touch_classify_main_swipe(-47,0,true)==ZVP_MTF_GESTURE_TAP);
    assert(zvp_menu_touch_classify_main_swipe(-100,0,false)==ZVP_MTF_GESTURE_TAP);
    assert(zvp_menu_touch_is_double_tap(380,40,40,0,0,true,20));
    assert(!zvp_menu_touch_is_double_tap(381,40,40,0,0,true,20));
    int x=60,y=0;
    assert(zvp_menu_touch_zoom_pan_step(&x,&y,28)==2 && x==32);
    puts("PASS: LCD identity + 488 parameter sweeps; 144 Fn routes; gesture boundaries (no hardware)");
    return 0;
}
