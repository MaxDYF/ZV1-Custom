**English** | [简体中文](zh-CN/menu-development.md)

[← Documentation Hub](README.md) · [Menu & Screen Color](screen-color.md) · [Records Archive](records/README.md) · [Changelog](../CHANGELOG.md)

# ZV-1 LUT Menu UI/UX Design & Development Status

> [!NOTE]
> **Scope & Verification Boundaries**  
> This page documents the Sony ZV-1 (`2.01`) 7th-tab **4-page native menu**, **dual-style custom Sony-aligned icons (top bar `Mutsumi`/`Normal` + View 32 left-belt badges)**, **hardware `MENU` hierarchical step-back**, **26-look 4-brand deduplicated slot library**, **dual-step LCD calibrator**, and `src/enhancements/` integration status.  
> All UI interactions, ELF constraints, and 12-screen full-size (`640×480`) QEMU GPE raster/texture simulations passed; the 2026-12-25 build (4-page Tab 7, default `Mutsumi` / live-switchable `Normal` top-bar icon, Issue #7 View 32 mode-conflict guard) completed a controlled upgrade on the owner's `ORIGINAL` (`1864 / 4 / 4 MiB`) ZV-1 2.01 body and was confirmed normal ("完全正常！"; see [2026-12-25 Upgrade Record (in Chinese)](records/2026-12-25-hardware-upgrade.md), [2026-12-05 Production Fix Record (in Chinese)](records/2026-12-05-network-suspend-fix.md), and [Records Archive](records/README.md)). Instrumented LCD color accuracy, external output isolation, and long-term stability are not established by these checks.

---

## 1. UI Overview (4-Page Native Top Tab · Zero `< Back` Rows · Dual-Style Custom Icons)

The plugin safely appends a 7th multi-page tab after the 6 stock tabs via `ViewSettingMenu` (`1/4 自定义 LUT`, `2/4 屏幕色彩`, `3/4 屏幕精调`, `4/4 插件设置`), supporting **direct left/right paging**, dynamic centered titles (`menu + 0x5470`), and bottom 4-dot page indicators with zero `< Back` rows, **preserving stock Tabs 1–6 and Wi-Fi paths intact**.

### 1.1 Page 1: `1/4 自定义 LUT` (Direct View 32 & Slot Management)

```text
┌──────────────────────────────────────────────────────────┐
│ [📷1] [📷2] [🌐] [▶] [🧰] [★] [ Mutsumi / Normal Tab 7  ]│
├──────────────────────────────────────────────────────────┤
│                      自定义 LUT                     1/4 ▶│
├──────────────────────────────────────────────────────────┤
│  自定义 LUT                              ClassicChrome   │ ◀ Row 1: View 32 selector (active style, or "关闭" when OFF)
│  滤镜强度                                         80%    │ ◀ Row 2: View 32 Intensity (OFF shows "先选滤镜")
│  对比度                                            +2    │ ◀ Row 3: View 32 Contrast (OFF shows "--")
│  饱和度                                            -1    │ ◀ Row 4: View 32 Saturation (OFF shows "--")
│  高光/阴影                                     -3/+1     │ ◀ Row 5: View 32 Highlights/Shadows (OFF shows "--")
│  常用滤镜                                原项目 18 款 >  │ ◀ Row 6: Direct 18-slot manager (capped -> "需冷启动再切")
├──────────────────────────────────────────────────────────┤
│  🗑 ?                   ■ □ □ □              [MENU] 返回 │
└──────────────────────────────────────────────────────────┘
```

- **Mode-Conflict Guard (`system_menu.c` & `view + 0x865EE0`)**: Before opening View 32 from Page 1 rows 1–5, the plugin checks Sony's Creative Style inhibit predicates (`CmnViewInhUtil::isFactorOn(0, 0x16, 3, 1)` at `view + 0x5BDD48` and `WrapperSettingUtil::isInhOn(0, 0, 0xF9)` at `view + 0x5D1A72`). When inhibited (e.g., `SCN`, `iAuto`, or Picture Effect On), Page 1 shows an in-menu `当前模式不可用` hint without opening View 32 or mutating `g_lv` / `0xCF8418` / `zvc.cfg`, leaving Row 6 (`常用滤镜`) and Pages 2–4 unaffected. A defense-in-depth hook on `ViewCreativeStyle::UserIsBootEnable` (`view + 0x865EE0`) also clears `g_lv.active` and restores `0xCF8418` + `0x8636B0` if native `onLoad` ever aborts.

### 1.2 Pages 2–4: `2/4 屏幕色彩`, `3/4 屏幕精调`, `4/4 插件设置` + Dual-Step Editor

| Page | Centered Title | Menu Rows (All Functional Rows) | Interaction |
| --- | --- | --- | --- |
| **Page 2 (`□ ■ □ □`)** | `屏幕色彩` | `屏幕校色` / `校色预设` / `对比原色` / `色温` / `色调` / `恢复原屏色彩` | Rows 1–3 toggle/cycle/compare in place; `色温`/`色调` open `SYS_EDIT` |
| **Page 3 (`□ □ ■ □`)** | `屏幕精调` | `饱和度` / `对比度` / `伽马` / `红色增益` / `绿色增益` / `蓝色增益` | All 6 open the 5-row `SYS_EDIT` editor (`-30..+30`) |
| **Page 4 (`□ □ □ ■`)** | `插件设置` | `顶栏图标` (`Mutsumi` default / `Normal`) | Live-switches Tab 7 top-bar icon immediately without closing the menu; persists atomically with CRC32 to `/setting/zvc/icon.cfg` (displays `保存失败` on write error while keeping prior style) |
| **Numeric Editor (`SYS_EDIT`)** | `调节 · <Param>` | `保存并返回` / `增加 +1/+5` / `减少 -1/-5` / `调节步进 (±1 精细 / ±5 快速)` / `恢复归零` | Pressing **`MENU`** discards unsaved draft and restores prior cursor row |

### 1.3 Direct 18-Slot Management (`常用滤镜 → Brand → Look`)

Entered directly from `1/4 自定义 LUT` Row 6 (`SYS_SLOTS`, no "draft / Apply / Discard" wall):

1. **`常用滤镜` (`SYS_SLOTS`, 5 slots/page + `下一页`, max 4 pages)**: Displays `槽位 01..18` short labels (empty slot shows `添加滤镜 >`).
2. **`选择滤镜品牌` (`SYS_GROUP`, fixed 6 rows)**:
   - `索尼风格` (`8 款 >`: `ST`, `PT`, `NT`, `FL`, `FL2`, `FL3`, `IN`, `SH`)
   - `富士胶片` (`12 款 >`: 8 classic Fuji + `RealaAce`, `Eterna`, `BleachBypass`, `Acros`)
   - `理光 GR` (`2 款 >`: `GR Positive`, `GR Negative`)
   - `适马色彩` (`4 款 >`: `PowderBlue`, `WarmGold`, `ForestGreen`, `Teal&Orange`)
   - `移除此槽位` (`移除并前移`, minimum 1 slot retained)
   - `恢复默认 18 款` (`原项目出厂排列`)
3. **Hardware `MENU` Hierarchical Return & Single-Transaction Commit**: `Look List` → `Select Brand` → `Favorite Looks` → `1/4 自定义 LUT`. Pressing `MENU` from `Favorite Looks` commits all edits in one hot-update transaction and syncs the kernel (`0` grid-bank quota consumed if unchanged; errors stay on the slot page so a second `MENU` safely discards and exits).

### 1.4 View 32 Live-View Editor (Custom Wireframe Badges + 7 Sliders)

```text
┌─────────┬──────────────────────────────────────────────────┐
│   ▲     │  自定义                                          │
│ [ Ntrl+]│  FL2                                             │
│ [ FL+ ] │                                                  │
│ [▓FL2▓] │              (Live View Preview)                 │
│ [ FL3+] │                                                  │
│ [ IN+ ] │                                                  │
│   ▼     │   [对比度] [高光] [阴影] [轻淡] [饱和度] [锐度] [强度] │
│         │     ±0      ±0     ±0     ±0     ±0     +5   100% │
├─────────┴──────────────────────────────────────────────────┤
│                             ◀▶Select ●Confirm [MENU]Cancel │
└─────────┴──────────────────────────────────────────────────┘
```

- **View 32 Custom Sony-Style Badges**: `OFF` renders `[OFF]` without a corner star; `ST` / `PT` / `NT` keep stock Sony icons; all other looks render `60×25` (inside a `64×40` RGBA4444 canvas) high-contrast wireframe+star labels (white unfocused, orange focused) aligned seamlessly with stock icons.
- **7 Bottom Live Parameters**: Contrast (`-9..+9`), Highlights (`-9..+9`), Shadows (`-9..+9`), Fade (`0..+9`), Saturation (`-9..+9`), Sharpness (`-5..+5`), Intensity (`10%..100%`).

---

## 2. Key Architecture & Binary Implementation Details

| Module / Offset | Implementation | Hard Constraint / Gate |
| --- | --- | --- |
| **Custom Icon Generator** (`custom_icons.c`) | Hooks `libObj.so + 0x806548` to synthesize `type=4` RGBA4444 records (`0x0205FF00..02` & alt bank `0x0205FF04..06` `96×64` Sony-aligned folder tab with `y=6..63`, `x=2..88`, double-buffered for live switching between default `Mutsumi` `45×46` full-color RGBA4444 emblem and `Normal` 4×4 supersampled monochrome tri-circle; `0x0205FF10..35` `64×40` belt badges) aligned to `libObj.so` `w%16==0, h%8==0` | `orig_img_lookup` gate + zero external shared libs + `R_ARM_RELATIVE` only |
| **Mode-Conflict & Abort Guard** (`0x5BDD48`/`0x5D1A72`/`0x865EE0`) | Pre-checks Sony's `isFactorOn(0, 0x16, 3, 1)` and `isInhOn(0, 0, 0xF9)` before View 32 entry; hooks `ViewCreativeStyle::UserIsBootEnable` (`0x865EE0`) via `zvc_boot_enable_guard` to restore `0xCF8418` and `0x8636B0` if `onLoad` ever returns `0` | Read-only 8-byte `gates[]` at `0x5BDD48`/`0x5D1A72`, 10-byte `gates[]` + rollback at `0x865EE0` |
| **View 32 Belt Resolution** (`0x843DBC`/`0x8447AC`) | `PAS_MenuDataSelectBeltBase` originally indexes `.rodata` via `row[6]`; injects `.hidden %function` PLT-free trampolines `zvc_belt_icon_lo/hi` inside `libzvc_preload.so` (shared 19-row pointer scan `belt_override`, zero `__aeabi_uidivmod` dependency), replacing non-stock entries with `0x0205FF10..35` only when `g_lv.active==1` | `zvc_belt_binding` uses `journal_write`, 10-byte `gates[]` at both sites, full rollback on failure |
| **Hardware `MENU` Return** (`0x2DBBD4`) | Intercepts `ViewSettingMenu` back key: submenus pop one level / restore cursor; top-level tabs pass through to stock close | 8-byte `orig_menu_back` gate |
| **Stock Label Freeze Fix** (`zv1_menu_ui.h`) | Avoids `0x0204E003` (`AppWidgetBase::InvisibleTextResid` invokes `TextSprite::freezeDrawText()`), switching to `ZV1_STOCK_VISIBLE_RESID (0x0204E0DE)` and passing `r8` (`menu`) in assembly to cache `ctx->last_menu` | 100% reliable centered titles and right-hand values across Pages 2–4 and submenus |
| **12 KiB Arena & 6-File Footprint** | `libzvc_preload.so PT_LOAD[0] = 32576 B (≤32768)`, `style_menu.bin = 3760 B (≤4096)`, `lut_view.bin = 7061 B (≤7168)` | Full scan of 12,288-byte arena |

---

## 3. Offline Gates & QEMU UI Simulation Entrypoints

```powershell
# 1. Verify 3 built-in packs and build full LUT + ARM/UI unit tests
uv run python tools/build/pack_builtin.py
uv run python tools/build/pack_catalog.py --pack original18
uv run python tools/build/build_all_lut.py

# 2. Native loader QEMU & resident LCD service QEMU (pass .exe & --qemu-bin-dir on Windows)
uv run python tools/qemu/test_zv1_lut_loader_qemu.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/qemu/test_lcd_service_qemu.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/qemu/test_lcd_network_suspend.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/build/test_enhancements.py
uv run python tools/build/review_lut.py
```

| Gate | Coverage & Status |
| --- | --- |
| **`build_all_lut.py`** | 50 ARM boot/rollback/version gates + 24 menu logic cases (including 4-page Tab 7, live `Mutsumi`/`Normal` dual-icon switching & `icon.cfg` CRC fallback, mode-conflict pre-check, and boot-enable abort recovery); `libzvc_preload.so` has no `DT_NEEDED`/`DT_JMPREL` and empty `nm -u` |
| **`test_zv1_lut_loader_qemu.py`** | `native_loader_qemu_passed` (all 9 loader & guard markers `true`) |
| **`test_lcd_service_qemu.py`** | `lcd_service_arm_qemu_passed` (boot service, template copy, compare-original, bank isolation & rollback) |
| **`test_lcd_network_suspend.py`** | Production service & menu client pass 20 unmount/recovery cycles each (calibration OFF & ON) under Sony's real unmount path, including client mutex contention & mountpoint release checks |
| **`test_enhancements.py` & `review_lut.py`** | 488 LCD parameter cases + 144 Fn routing cases passed; `Matching offline evidence verified.` |
| **UI Replay & GPE Screenshots** | 2026-12-05 native UI replay passed 199 keys and 20 RAM checkpoints ([verification.json](verification.json) & [2026-12-05 Fix Record (in Chinese)](records/2026-12-05-network-suspend-fix.md)); historical 12-screen `640×480` QEMU GPE screenshots visually verified |

---

## 4. `src/enhancements/` Module Integration Status (GPL-3.0)

| Module | Status | Verified Offline | Pending Hardware Confirmation |
| --- | --- | --- | --- |
| **LCD Screen Calibration**<br>(`zv1_lcd_service.c` / `zv1_lcd_runtime.c` / `zvp_color_cal.c`) | **Integrated in 6-file install** (boot service + RAM Slot0 write + Pages 2/3 UI) | `lcd_service_arm_qemu_passed`, 5 panel branches / 65 template pairs, UI save/compare/rollback simulation | Real LCD channel appearance, white point, external HDMI isolation, and video recording behavior (see [screen-color.md](screen-color.md)) |
| **Stock Menu/Fn/Playback Touch (MTF2)**<br>(`zvp_menu_touch.c`) | **Not yet integrated** (host gesture & Fn state machine tests only) | 144 Fn-routing host tests passed | ZV-1 touch coordinate ABI, widget layout, and 7-tab dispatch not yet verified on camera |

> [!NOTE]
> Offline ARM instruction-count comparisons for the 2026-12-04 menu performance candidate are archived in [2026-12-04 Menu Performance Benchmark Record (in Chinese)](records/2026-12-04-menu-performance.md).

> [!CAUTION]
> **Never Mix Models or Overwrite Live Data Files**  
> Never flash ZV-E10 `libzve10plugin.so`, kernel modules, or LCD physical addresses onto a ZV-1. Already-installed bodies swapping recipes must use the controlled `tools/flash/update_zv1_lut_bundle.py` chain—**never overwrite `/setting/zvc/zve10_looks.bin` directly from a PC**.
