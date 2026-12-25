**English** | [简体中文](zh-CN/screen-color.md)

[← Documentation Hub](README.md) · [UI Design & Dev Status](menu-development.md) · [Records Archive](records/README.md) · [Changelog](../CHANGELOG.md)

# 4-Page Native Menu & ZV-1 Screen Color Calibration

> [!NOTE]
> **Implementation & Verification Boundaries**  
> LCD screen calibration is integrated into the 6-file plugin following the `ZVE10-Plugin` lifecycle (background load at boot, factory baseline capture, source template sync, mode-switch tracking, compare-original, and restore on disable; disabled by default). All UI interactions and icons passed offline ARM/QEMU and 50 loader scenarios; the 2026-12-25 build (4-page Tab 7, live `Mutsumi`/`Normal` icon toggle, Issue #7 mode-conflict guard) completed a controlled upgrade on the owner's `ORIGINAL` ZV-1 2.01 body and was confirmed normal ("完全正常！"; details in [2026-12-25 Upgrade Record (in Chinese)](records/2026-12-25-hardware-upgrade.md) and [Records Archive](records/README.md)). Offline builds and emulation do not replace instrumented LCD colorimetry.

---

## 1. Menu Structure (Native 7th Tab 4-Page Navigation · Hardware MENU Step-Back)

The plugin safely appends a 7th Custom tab via Sony's native `ViewSettingMenu` with a Sony-aligned folder-tab icon (`0x0205FF00..02` / alt bank `0x0205FF04..06`, `96×64` RGBA4444, live-switchable between default `Mutsumi` character and `Normal` tri-circle), **left/right D-pad paging across 4 pages**, dynamic centered page titles (`menu + 0x5470`), bottom 4-dot page indicators (`■ □ □ □`), and **zero `< Back` filler rows** (ASCII layouts and binary hooks in [Menu UI Design & Dev Status](menu-development.md)).

### 1.1 7th Tab 4-Page Overview

| Page | Centered Title | Menu Rows (On-Camera Labels) | Behavior |
| --- | --- | --- | --- |
| **Page 1 (`■ □ □ □`)** | `自定义 LUT` *(Custom LUT)* | `自定义 LUT` / `滤镜强度` / `对比度` / `饱和度` / `高光/阴影` / `常用滤镜` | Rows 1–5 jump straight into the corresponding View 32 controls (highlights/shadows, fade, sharpness also on-screen; off state shows `先选滤镜` / `--`); Row 6 opens 18-slot management |
| **Page 2 (`□ ■ □ □`)** | `屏幕色彩` *(Screen Color)* | `屏幕校色` / `校色预设` / `对比原色` / `色温` / `色调` / `恢复原屏色彩` | Rows 1–3 toggle/cycle/compare in place; `色温` / `色调` open `SYS_EDIT`; Row 6 disables and resets values |
| **Page 3 (`□ □ ■ □`)** | `屏幕精调` *(Fine Tune)* | `饱和度` / `对比度` / `伽马` / `红色增益` / `绿色增益` / `蓝色增益` | All 6 rows open the 5-row `SYS_EDIT` dual-step editor (`-30..+30`) |
| **Page 4 (`□ □ □ ■`)** | `插件设置` *(Plugin Settings)* | `顶栏图标` (`Mutsumi` default / `Normal`) | Switches Tab 7 top-bar icon live without closing the menu; persisted with CRC32 in `/setting/zvc/icon.cfg` |

- **Dual-Step Numeric Editor (`SYS_EDIT`)**: Clicking any numeric calibration parameter opens a dedicated 5-row page: `保存并返回` (Save & Back), `增加 +1/+5`, `减少 -1/-5`, `调节步进` (toggles `±1 精细` / `±5 快速`), and `恢复归零` (Reset to 0).
- **Hardware `MENU` Step-Back (Hooked at `view + 0x2DBBD4`)**:
  - `Look List` → `Select Brand` → `Favorite Looks` (`常用滤镜`, where `MENU` commits all changes atomically and returns to `1/4 自定义 LUT`);
  - `MENU` inside `SYS_EDIT` → discards unsaved edits and restores the exact prior cursor row on the source page;
  - `MENU` on top-level pages (Tabs 1–6 or Tab 7 Pages 1–4) → preserves stock exit behavior.
- **Dynamic Icon Generation**: Generated on the fly by `libObj.so + 0x806548` (top bar & static icons) and `PAS_MenuDataSelectBeltBase` (`view + 0x843DBC` / `0x8447AC`, View 32 left-belt badges `0x0205FF10..35`), consuming zero stock Sony UXC cache; `ST`/`PT`/`NT` keep stock icons while custom looks render Sony-style `60×25` wireframe+star badges. Stock Tabs 1–6, Wi-Fi menus, and LUT color math remain untouched.

---

## 2. 26-Look 4-Brand Deduplicated Library & Direct 18-Slot Management

The built-in library resides in plugin data space, spanning three pinned underlying packs regrouped in the UI into **4 brands (26 unique looks, zero duplicates)**:

| Brand Group | Count | Included Styles |
| --- | :---: | --- |
| **索尼风格 (Sony Style)** | 8 | `ST`, `PT`, `NT`, `FL`, `FL2`, `FL3`, `IN`, `SH` |
| **富士胶片 (Fujifilm)** | 12 | `ClassicChrome`, `ClassicNeg`, `NostalgicNeg`, `Astia`, `Velvia`, `ProNegHi`, `ProNegStd`, `Provia`, `RealaAce`, `Eterna`, `BleachBypass`, `Acros` |
| **理光 GR (Ricoh GR)** | 2 | `GR Positive`, `GR Negative` |
| **适马色彩 (Sigma Color)** | 4 | `Sigma PowderBlue`, `Sigma WarmGold`, `Sigma ForestGreen`, `Sigma Teal&Orange` |

### Direct Slot Editing & Atomic Transaction Commit

Navigation path: **`1/4 自定义 LUT → 常用滤镜` (5 slots/page + `下一页`, up to 4 pages) → select slot → `选择滤镜品牌` (4 brands + `移除此槽位` + `恢复默认 18 款`) → click look to replace immediately**:

- No extra "draft mode / manual Apply / manual Discard" confirmation wall: selecting a look, removing a slot (at least 1 must remain), or restoring the default 18 updates the in-memory working slots directly; picking a look already present in another slot swaps them cleanly so duplicates never occur.
- Pressing hardware **`MENU` to leave `常用滤镜`** merges all changes into a **single atomic hot-update transaction**, writing `/setting/zvc/zve10_looks.bin` and `/setting/zvc/zvc.cfg` and syncing the kernel LUT catalog.
- Unchanged existing slots keep their per-look grading parameters (contrast/highlights/shadows/fade/saturation/sharpness/intensity); newly added/replaced slots start at default tuning; after commit, the active look resets to `关闭` (OFF) until re-enabled.
- Before committing, original bundle and config bytes are verified byte-for-byte. On external concurrent modification (`-116`) or cache exhaustion (`-28`), the UI remains on `常用滤镜` showing the error title, and **pressing `MENU` again safely discards the working draft and returns to Page 1** without locking the user in the menu.
- Exiting `常用滤镜` via `MENU` with no net changes skips flash writes and consumes **0 hardware grid-bank quota**.

> [!IMPORTANT]
> **Why Is There an 8-Update Grid-Bank Cap per Cold Boot?**  
> In the ZV-1 imaging kernel, each hot-update commit of the 18-look catalog allocates a fresh slot from the kernel's pre-reserved 3D grid cache pool. To prevent freeing or overwriting an old cache bank while background preview/capture ISP threads may still be reading it, the driver **allocates forward without freeing active slots** during a single boot, capped at **8 updates** (`hot_grid_banks`, error `-28`).  
> - **What counts**: Only committing actual slot changes from `常用滤镜` via `MENU` consumes 1 slot (toggling/switching among the 18 loaded looks, tuning parameters in View 32, exiting unchanged, or adjusting LCD calibration consume **0** quota).  
> - **Once exhausted**: Further hot-updates display `需冷启动再切` (Cold boot required) while keeping current looks safely usable; a **full cold boot** that reloads the plugin resets the counter (soft standby does not count—power off until the lamp goes out and remove the battery for ~30s if needed).

**18 is the limit of stock View 32 (OFF + 18 looks), plugin layout, and protocol—not proof of a hardware cap of 18 total looks.**

---

## 3. Calibration Lifecycle & Display Backend

The freestanding preload entrypoint is unchanged; `zvc_boot.elf` injects hooks, restores stock UI, and starts the calibration service automatically at boot (no menu visit required). The 6-file install layout is unchanged with no extra dynamic loader or binary. The boot service exclusively owns stock baseline capture and RAM writes; the menu communicates via CRC-checked requests/responses.

- **Presets & Config**: Presets reuse reference parameters (Custom, D65 Standard, Apple Style, Cool White, High Contrast, Low Saturation; names describe parameter tuning, not instrumented calibration to those color spaces/white points). Preferences persist independently in CRC-protected `/setting/zvc/lcd.cfg` without touching `zvc.cfg` or the look bundle. Selecting a preset or saving sliders enables calibration; "Compare Original" alters temporary display state only while preserving user settings. Legacy 24-byte configs remain readable; preset IDs use a formerly zero-only upper byte while CRC covers the whole record.
- **Boot Load**: Reads `lcd.cfg` and captures the stock baseline first; if enabled, applies calibration once VPH is ready. Even when disabled by default, the baseline is captured read-only so calibrated RAM is never mistaken for stock later.
- **Source Template Sync**: Executing Sony's ARM copy dispatcher verified 5 panel branches and 65 candidate template pairs. At runtime the active branch is selected from the panel/variant selector, capturing only valid identity matrices and curves (16 pairs on the standard branch). Template payloads do not overlap the 5 output slots; existing stock copies are preserved separately.
- **Mode Switching**: When Sony copies a processed template into LCD Slot0, the service recognizes the template identity and preserves that mode's stock curves without double-applying calibration. Steady state performs read-only verification without redundant writes.
- **Compare Original**: Temporarily restores the template and current LCD stock values while retaining user parameters and enabled state; toggling again re-applies calibration without thrashing config writes.
- **Disable & Exit**: Restores held stock templates and current stock curves. Upon detecting camera main-process exit or plugin disable marker, the service restores RAM before exiting while preserving `lcd.cfg` for next boot.
- **Error Handling**: Rejects unknown firmware, invalid configs, and unrecognized external RAM changes; failed RAM readback restores pre-transaction values, and failed config save restores prior calibration. If rollback cannot be verified, writes halt and a cold start is required. Request timeouts leave state unconfirmed and never auto-retry.
- **Memory & IPC Isolation**: All addresses are derived from pinned ZV-1 2.01 `av-cam.bin` (zero ZV-E10 physical addresses). Only MatrixA and 3-channel 33-point LUTs in LCD Slot0 are written; MMIO and Backup DBs are untouched. Request/state/recovery files live solely in verified `/tmp_network` tmpfs, and service/client mutexes use abstract Unix sockets so the mountpoint is never held open.
- **ABI Constraint**: Boot binary and menu library compile with `VFPv3-D16 / softfp` (ARM guest tests previously caught illegal instructions using D16–D31, fixed by targeting D16).

---

## 4. Verification Entrypoints

```powershell
uv run python tools/build/build_all_lut.py
uv run python tools/qemu/test_lcd_service_qemu.py --qemu <platform-qemu-system-arm> --kernel <zv1-stock-vmlinux.bin>
uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu <platform-qemu-system-arm> --kernel <zv1-stock-vmlinux.bin>
uv run python tools/qemu/test_lcd_network_suspend.py --qemu <platform-qemu-system-arm> --kernel <zv1-stock-vmlinux.bin>
uv run python tools/build/review_lut.py
```

Add `--qemu-bin-dir` on Windows if using an unbundled `.exe`. These entrypoints cover:
- 50 boot/rollback cases and 24 menu logic cases (`test_zv1_lut_upstream.py`);
- ARM hot-swap core and 8-bank cap under Sony Linux QEMU (`test_lut_library_qemu.py`);
- Boot auto-apply, template-copy deduplication, compare-original, preset save, config/RAM rollback, output isolation, timeout handling, and failure lockouts;
- Native UI emulation testing live service startup, file IPC, menu actions, and simulated VPH RAM calibration/restore.

> [!WARNING]
> Physical LCD channel order, white point, subjective appearance, and external output isolation still require on-camera verification; MTF2 is a separate feature not yet integrated with LCD calibration.

---

## 5. Read-Only Cross-Mode Evidence Capture

`map_lcd_modes.py` executes 10 Sony ZV-1 getters, locates all 5 matrix/LUT slots, exercises 154 template copy paths to Sony's `memcpy` entrypoint checking dst/src/length, and reads the RAM source of the panel/template selector. Mappings are saved in ignored `build_out/enhancements/lcd-modes.json` solely for LCD Slot0 source templates—calibration is never extended to other output slots.

`lcd-probe.elf` is a standalone freestanding ARM read-only binary (not part of the auto-installed 6-file pack). It opens `/dev/mem` strictly with `O_RDONLY | O_NOFOLLOW` to read fixed ranges, verifies stock entry bytes before and after, and writes stdout only when two full snapshots match byte-for-byte; it loads no kernel module, installs no hooks, and writes no display RAM, MMIO, or persistent config.

After offline build and tests, these commands **check local readiness only and do not touch the camera**:

```powershell
uv run python tools/build/test_lcd_probe.py
uv run python tools/flash/probe_lcd.py
```

Tests execute the real ARM binary across 9 execution cases, 4 corrupt-output rejections, and 8 simulated transport fault cases (code mismatch, permission error, short read, mid-read mutation, output failure, wrong version, non-tmpfs, and transfer timeout).

Run live capture only when the owner explicitly authorizes read-only RAM sampling, Windows driver tools and Administrator PowerShell 7 are ready, and no other USB session is running:

```powershell
uv run python tools/flash/probe_lcd.py --capture --owner-statement "<exact owner authorization>" --output private/lcd-photo-01
```

Turn off plugin calibration on-camera before capturing; use a fresh output directory per mode (photo, video, playback, and any external-output check) and record the owner-selected mode. The script validates firmware, LIRO, and executable tmpfs, uploads and byte-verifies the helper, and parses exact lengths and range tables. Stop without retrying on any error, preserve the tmpfs path for inspection, always attempt terminal close, and restore drivers in outer `finally` on Windows (still verify `USBSTOR / usbstor.inf` in MSC afterward).

All captured data and terminal logs stay in `private/`. Sampling data informs future adaptation only and **is not write authorization, calibration acceptance, or MTF2 acceptance**.
