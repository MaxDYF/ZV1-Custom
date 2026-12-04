/* ZV-1 2.01 only. Derived from the pinned av-cam.bin, not E10 addresses.
 * Physical addresses = native VPH VA - 0x60000000. See lcd-profile.json.
 */
#pragma once
#define LCD_ACTIVE 0x04468004u
#define LCD_ENABLE 0x0455fd67u
#define LCD_SUB_ENABLE 0x0455f663u
#define LCD_OVERRIDE 0x0455f9a9u
#define LCD_MATRIX 0x04500458u
#define LCD_LUT 0x04502be8u
#define LCD_DIRTY 0x04462d78u
#define LCD_DIRTY_SLOT 0x04462d7cu
