/* MIT; shared UI marker & dashboard ABI contract for ZV-1 7th-tab LUT/LCD menu. */
#pragma once

/* Unique value-renderer marker resids in Sony's unused UXC block
 * (0x0204E955..0x0204E95B), intercepted before native UXC string lookup. */
#define ZV1_MARKER_LOOK       0x0204E95Bu /* Row 0: matches ZVC_DYNAMIC_VALUE_RESID */
#define ZV1_MARKER_STRENGTH   0x0204E959u /* Row 1: matches ZVC_SD_VALUE_RESID */
#define ZV1_MARKER_CONTRAST   0x0204E956u /* Row 2: contrast shortcut */
#define ZV1_MARKER_SATURATION 0x0204E957u /* Row 3: saturation shortcut */
#define ZV1_MARKER_TONE       0x0204E955u /* Row 4: highlights/shadows shortcut */
#define ZV1_MARKER_PACK       0x0204E958u /* Row 5: slot/brand library manager */

#define ZV1_STOCK_BLANK_RESID   0x0204E003u /* Sony stock InvisibleTextResid (freezes TextSprite!) */
#define ZV1_STOCK_VISIBLE_RESID 0x0204E0DEu /* Sony stock non-invisible resid ("自定义") */
#define ZV1_DASHBOARD_ROWS      6u
#define ZV1_TOP_PAGE_COUNT      4u
#define ZV1_MENU_HEADING_OFFSET 0x5470u     /* Centered GEN_Label page title */

/* Custom RGBA4444 image resource IDs intercepted in libObj.so. */
#define ZV1_ICON_RANGE_PREFIX   0x0205FF00u /* Mask: (resid & 0xFFFFFF00u) == ZV1_ICON_RANGE_PREFIX */
#define ZV1_ICON_TAB_NORM       0x0205FF00u
#define ZV1_ICON_TAB_SEL        0x0205FF01u
#define ZV1_ICON_TAB_FOC        0x0205FF02u
#define ZV1_ICON_TAB_ALT_NORM   0x0205FF04u /* Alternate bank for live top-bar icon repaint */
#define ZV1_ICON_TAB_ALT_SEL    0x0205FF05u
#define ZV1_ICON_TAB_ALT_FOC    0x0205FF06u
#define ZV1_ICON_BADGE_BASE     0x0205FF10u /* 19 slots * 2 states (even=lo, odd=hi) */
#define ZV1_ICON_BADGE_LO(slot) (ZV1_ICON_BADGE_BASE + ((u32)(slot) * 2u))
#define ZV1_ICON_BADGE_HI(slot) (ZV1_ICON_BADGE_BASE + ((u32)(slot) * 2u) + 1u)

/* Offsets inside style_menu.c Ctx for validating cached ViewSettingMenu pointers. */
#define ZV1_DA_TAB_OFFSET       0x08u       /* offsetof(Ctx, tab) */
#define ZV1_DA_ICON_BANK        0x32Cu      /* offsetof(Ctx, tab_icon_bank) */
#define ZV1_DA_LAST_MENU        0x330u      /* offsetof(Ctx, last_menu) */
#define ZV1_DA_MENU_GEN         0x348u      /* offsetof(Ctx, diag) + 5 * 4 */
