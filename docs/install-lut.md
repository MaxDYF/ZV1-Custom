**English** | [简体中文](zh-CN/install-lut.md)

[← Documentation Hub](README.md) · [Environment Setup](setup.md) · [4-Page Menu & Screen Color](screen-color.md) · [5GHz Wi-Fi](install-wifi.md) · [Recovery](recovery.md)

# Installing ZV-1 Custom LUTs

> [!NOTE]
> **Coexistence Order with 5GHz Wi-Fi**  
> If you plan to install both **LUT** and **5GHz Wi-Fi**, complete both offline builds first, capture the shared double backup (`build_out/wifi/preflight-second`) while Wi-Fi is still stock, **complete this LUT installation and cold-start verification first, and then proceed to [5GHz Wi-Fi Installation](install-wifi.md)**.

## Pipeline Overview

| Stage | Core Commands | Camera Connected? | Mandatory Gates |
| --- | --- | :---: | --- |
| **1. Select & Build** | `pack_builtin.py` + `pack_catalog.py` + `build_all_lut.py` | No | Built-in 3-pack check, 1–18 recipes, 50 loader cases, 4-page menu / dual custom icons / mode-conflict guard / hot-swap / calibration & read-only sampler tests exit `0` |
| **2. Native QEMU** | `test_lcd_service_qemu.py` + `test_lcd_process_lifecycle.py` + `test_lcd_network_suspend.py` (all retain native loader gate) + `review_lut.py` | No | `native_loader_qemu_passed`, all 9 markers `true`, `lcd_service_arm_qemu_passed`, `lcd_process_lifecycle_passed`, `lcd_native_network_suspend_passed`, matching `install-review.json` hashes |
| **3. Shared Double Backup** | `build_wifi.py` + `preflight.py preflight-second` | **Yes** | `review_backups.py` reports no unexplained differences (see [Wi-Fi Section 2](install-wifi.md#2-double-backup-session)) |
| **4. Probe & RAM Preflight** | `probe_zv1_lut.py` + `install_zv1_lut_upstream.py --preflight-only` | **Yes** | `preflight_passed`, `native_preload_check_passed=true`, `terminal_disabled=true` |
| **5. Persistent Install** | `install_zv1_lut_upstream.py --backup-evidence ...` | **Yes** | `installed_waiting_for_activation`, `persistent_install_completed=true` |
| **6. Restore & Cold Start** | `restore_camera_drivers.ps1` + remove battery ~30s & boot | **Yes / Owner** | 7th "Custom" 4-page menu & live `Mutsumi`/`Normal` icon toggle, View 32 wireframe badges & 7 sliders, 4-brand 18-slot picker with `MENU` commit, and JPEG decode OK |

---

## 1. Build & Offline Gates

Complete [Environment & Firmware Setup](setup.md) first. The default initial pack is **`original18` (Original 18)**, while the boot library embeds **26 deduplicated looks** across 4 brands (`索尼风格 8 款` / `富士胶片 12 款` / `理光 GR 2 款` / `适马色彩 4 款`) for on-camera mixing via `常用滤镜` (Favorite Looks); you may also pick 1–18 recipes pre-install via `--pack` or `--ids` (see [Adapted LUT Catalog](../looks/README.md) and [Menu UI Design](menu-development.md)):

```powershell
uv run python tools/build/pack_builtin.py
uv run python tools/build/pack_catalog.py --pack original18
uv run python tools/build/build_all_lut.py
```

The pipeline verifies the 3 built-in packs and firmware fingerprints, builds the imaging module and read-only entry probe, runs ARM imaging tests, calibration and read-only LCD sampler tests, compiles the ZV-1 7th-tab 4-page menu / dual custom icons and View 32, builds the freestanding 6-file payload, and executes **50 loader scenarios** plus 24 menu UI, live dual-icon toggle, mode-conflict protection, and hot-swap transaction tests. Proceed only when every command exits `0` (does not imply MTF2 or real LCD physical appearance is verified).

Outputs reside in `build_out/zv1-lut-upstream/prebuilt/`:
- `zvc_fl4.ko`, `style_menu.bin`, `lut_view.bin`, `zve10_looks.bin`, `zvc_boot.elf`, `libzvc_preload.so`  
  (`zve10_looks.bin` is a preserved upstream protocol filename; its contents and install addresses are adapted for ZV-1 and must not be renamed.)
- **Build Reproducibility Note**: The reference toolchain is Ubuntu 24.04 `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Pre-assembled `zv1_menu_arena.o` is pinned so `libzvc_preload.so` and `zvc_boot.elf` have deterministic SHA-256 under that toolchain; another `arm-none-eabi-gcc` version (e.g., another distro or Windows official build) may legitimately yield different binary hashes as long as it passes the native-loader QEMU and `review_lut.py` gates below locally.

Run the native-loader QEMU tests using your matching QEMU (Linux/WSL example; on Windows pass a Windows `.exe` and `--qemu-bin-dir` if needed):

```sh
uv run python tools/qemu/test_lcd_service_qemu.py \
  --qemu work/qemu/build/arm-softmmu/qemu-system-arm \
  --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/qemu/test_lcd_process_lifecycle.py \
  --qemu work/qemu/build/arm-softmmu/qemu-system-arm \
  --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/qemu/test_lcd_network_suspend.py \
  --qemu work/qemu/build/arm-softmmu/qemu-system-arm \
  --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/build/review_lut.py
```

**Gate Requirements**: `qemu_arm_mixed_catalog_passed`, `native_loader_qemu_passed`, all nine markers (`ENV_OK`, `CHILD_OK`, `GLOBAL_OK`, `GLOBAL_CHILD_OK`, `DISABLE_OK`, `IM_FORK_OK`, `GUARD_OK`, `ROLLBACK_OK`, `CHECK_COMPLETE`) equal `true`, exit code `0`, and `install-review.json` matches the built payload hashes.

The calibration service bundle must also pass `lcd_process_lifecycle_passed` and `lcd_native_network_suspend_passed` (20 cycles each with calibration OFF and ON), with matching boot/preload and test-source hashes; factory network unmount tests do not equal a full physical hardware power cycle.

> [!CAUTION]
> These records are offline technical checks only—not owner authorization. Rebuild and retest after any package or recipe change; **never manually edit JSON to passed**.

---

## 2. Backup & On-Camera Preflight

Check [storage layout](install-wifi.md#storage) first. Both `1864 / 4 / 4 MiB` (`ORIGINAL`) and `1888 / 2 / 2 MiB` (`ALT_1888`) may run the full probe, RAM preflight (`--live-snapshots`), and persistent install (`--backup-evidence`) once all 16 official 2.01 partition starts/sizes, identity, and shared double-backup checks pass. On `ALT_1888`, tools emit a non-blocking `storage_warning` noting this eMMC variant has been verified offline and in a Sony ZV-1 2.01 kernel + `emmc.ko` QEMU VM but not yet on physical hardware by maintainers—ensure stable power, keep full double backups, and stop immediately on any mismatch.

1. Run `uv run python tools/build/build_wifi.py` to generate candidate metadata required by the shared backup preflight (this does not install Wi-Fi).
2. After obtaining owner authorization for USB service access, backup, and RAM entry testing, capture a full double backup (`build_out/wifi/preflight-second`) and close the session per [Wi-Fi Guide Section 2](install-wifi.md#2-double-backup-session); this step does not install Wi-Fi. It expects stock Wi-Fi properties—inspect state on already-modified cameras rather than resetting properties. Keep all backups local only.
3. Run the read-only probe (explicitly loads the read-only kernel entry check module and unloads it when done):

```powershell
uv run python tools/flash/probe_zv1_lut.py --pmca-root tools/Sony-PMCA-RE --research-root . --gate-module build_out/zv1-lut/zv1_lut_probe.ko --output private/lut-probe-01
```

Stop if original instructions, LIRO (`adr=1666998272`, i.e., `0x635c6000`), or kernel checks mismatch. `/tmp_network` must be `tmpfs`—**never substitute `/tmp`**.

4. Verify stock BusyBox loading against the exact entry library and save setting/work/WBI double backups (`--preflight-only` uploads and runs the RAM entry check without installing startup entries):

```powershell
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --live-snapshots build_out/wifi/preflight-second --output private/lut-preflight-01 --preflight-only
```

**Gate Requirements**: `preflight_passed`, `native_preload_check_passed=true`, `terminal_disabled=true`. Passing the full double-snapshot review re-verifies file sizes and hashes; remaining partition backups are captured during this step.

---

## 3. Persistent Installation

Owner-authorized write scope: the six `/setting/zvc` files, `/etc/ld.so.preload` preserving existing entries, and—only if valid WBI is present and explicitly authorized—invalidating the first 512 bytes of WBI with the official tool and performing full readback. Reuse the successful preflight backup rather than re-capturing large snapshots:

```powershell
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --backup-evidence private/lut-preflight-01 --output private/lut-install-01
```

**Gate Requirements**: `installed_waiting_for_activation`, `persistent_install_completed=true`, global BusyBox launch check passed, WBI confirmed already invalid or first-512-byte change verified, and terminal closed cleanly. Always use a fresh output directory per run. On any timeout or disconnect, preserve evidence and reports and **read back state first—never auto-retry installation**.

---

## 4. Cold Start & Owner On-Camera Verification

> [!IMPORTANT]
> `installed_waiting_for_activation` **does not mean installation is complete**. Close the service session, restore USB drivers (`pwsh -File scripts/restore_camera_drivers.ps1` and verify `USBSTOR`), and have the owner perform a physical cold start and functional confirmation.

### 4.1 Physical Cold Start

1. Unplug the USB cable, switch the camera OFF, and wait until the access lamp turns off completely.
2. **Remove the battery for ~30 seconds**, reinsert it, and power the camera on.

### 4.2 On-Camera Verification Checklist

- **7th Tab 4-Page Native Menu**:
  - Confirm a 7th **Sony-aligned custom icon** (default `Mutsumi` character) appears in the stock `MENU` top bar with left/right 4-page navigation and zero `< Back` rows: `1/4 自定义 LUT` (`自定义 LUT` / `滤镜强度` / `对比度` / `饱和度` / `高光/阴影` / `常用滤镜`), `2/4 屏幕色彩` (`屏幕校色` / `校色预设` / `对比原色` / `色温` / `色调` / `恢复原屏色彩`), `3/4 屏幕精调` (`饱和度` / `对比度` / `伽马` / `红/绿/蓝增益`), `4/4 插件设置` (`顶栏图标`: `Mutsumi` / `Normal`).
  - Confirm that clicking `顶栏图标` on `4/4 插件设置` switches the top-bar Tab 7 icon live between `Mutsumi` and `Normal` without closing the menu and persists across reboot.
  - Confirm that entering Page 1 rows 1–5 in modes where Sony disables Creative Style (such as `SCN`, `iAuto`, or Picture Effect On) shows `当前模式不可用` without freezing, and switching back to `P/A/S/M` with Picture Effect Off re-enables View 32 cleanly.
  - Confirm live-view and capture colors remain normal while disabled, and check centered titles, bottom dots (`■ □ □ □`), and off-state guidance (`先选滤镜` / `--`).
- **View 32 & LCD Calibration**:
  - Enter View 32 and verify sharp rendering of left-belt `[OFF]`, stock `[Std.+]/[Port.+]/[Ntrl]`, and custom `[FL]/[FL2]` wireframe+star badges; pick a style, adjust all 7 bottom parameters, save, exit, and re-enter to confirm readback, Page 1 row 1–5 shortcuts, and switching back to OFF.
  - Page right to `2/4 屏幕色彩` / `3/4 屏幕精调` and verify the 5-row dual-step editor (`±1 fine / ±5 fast`) saving and hardware `MENU` cancel + cursor restoration (see [4-Page Menu & Screen Color](screen-color.md) for calibration scope).
- **4-Brand 18-Slot Manager & Hot-Swap**:
  - Enter `1/4 自定义 LUT → 常用滤镜` to open the paginated 18-slot list; pick any slot and swap/replace from `索尼风格 / 富士胶片 / 理光 GR / 适马色彩` (or test removing / restoring the default 18).
  - Press hardware **`MENU`** step-by-step (`Look list → Brand picker → Favorite Looks → Page 1`) to auto-commit atomically; verify preserved grading on untouched slots and loading of the new pack (capped at 8 hot-updates per cold boot; exiting unchanged uses 0 quota).
- **Still Capture & Record Keeping**:
  - Shoot a JPEG with fixed exposure and white balance and confirm it decodes cleanly (do not treat QEMU screenshots as hardware confirmation).
  - Record the owner's exact confirmation statement, tested scope, and package SHA-256 in `private/activation.json`; keep status as waiting for activation until received.

> Video recording and long-term stability require separate testing; SD import popups and MTF2 touch are not ported and must not be claimed supported.

---

## 5. Swapping Looks, Upgrading & Disabling

### 5.1 In-Camera Mixing & Pre-Install Custom Selection

- **In-camera favorite slots**: `1/4 自定义 LUT → 常用滤镜` swaps across 4 brands (26 deduplicated looks) or removes/restores defaults; pressing hardware **`MENU`** commits atomically while preserving tuning on unchanged slots; exiting unchanged consumes 0 quota. After commit, the active look resets to OFF; up to 8 3D grid-bank allocations are allowed per cold boot (see [8-update cap explanation](screen-color.md#2-26-look-4-brand-deduplicated-library--direct-18-slot-management)), reset on power-off reboot.
- **Pre-install custom pack**: Select any 1–18 looks from the catalog via `pack_catalog.py --ids ...` before initial build/install.

### 5.2 Full Upgrade from Legacy LUT + Project 5GHz Wi-Fi

This path accepts only the pinned prior executable generations in `tools/flash/zv1_upgrade.py` (original 2.01, menu/LCD, and 2026-12-05 network-suspend-fix builds) paired with the known 5GHz library and `54 / 01 / 02 / 16` properties; unknown or mixed states are rejected. Wi-Fi is verified read-only; upgrades never touch Wi-Fi or valid WBI.

1. Run read-only inspection to capture the live 6 files, configs, and `preload`; bind the old build to the native-loader-QEMU-verified new bundle using `prepare_zv1_upgrade.py --inspection <result.json> --output <new-review.json>`. Run `tools/build/test_upgrade.py` first—the upgrade path verifies its report and script hashes.
2. Start the shared backup session explicitly with `--installed-wifi-read-only` (e.g. `preflight.py preflight-second --installed-wifi-read-only`). It still allows only `inspect / snapshots / backup / close`; default fresh-install gates continue to require stock Wi-Fi. Preserve any failed output directory and use a fresh one.
3. Complete and close the double-backup session and run `review_backups.py`. It checks sizes and hashes across user areas and B0/B1/WBI (B0/B1/WBI must match byte-for-byte; user areas may differ only in `.etools`). Re-verify the old executables, user configs, and already-invalid WBI before running `disable_lut.py --write` and saving the readback receipt.
4. Restore USB drivers, unplug, power off, remove the battery for ~30s, and reboot. Verify the old imaging module is no longer loaded; never overwrite a live runtime in place by bypassing the loaded-module check.
5. Run the read-only LUT probe, then `install_zv1_lut_upstream.py --preflight-only` with `--upgrade-from <new-review.json> --disable-receipt <disable-output/result.json>` plus the usual firmware, review, and backup flags. Preflight rejects a still-active imaging module, altered old executables, an unowned disable marker, or valid WBI.
6. Run persistent install with the same upgrade manifest, disable receipt, and verified `--backup-evidence`. The transaction preserves existing `zve10_looks.bin`, `zvc.cfg`, `lcd.cfg`, and `preload`, backs up old executables per-file on camera, keeps LUT disabled on rollback, and retains disabled state, maintenance lock, and evidence on unknown outcome without auto-retry. The disable marker is removed only after full readback, user-file preservation, and stock BusyBox preload checks succeed.
7. Restore USB drivers, cold-start with battery removal again, and complete Section 4 owner verification. The owner's existing recipes stay intact initially; the new built-in Original 18 can be selected in-camera via "Restore Default 18" without losing grading unexpectedly during the upgrade transaction itself.

### 5.3 Controlled Data-Only Bundle Update & Disabling

- **Controlled data-only recipe swap on installed bodies**: Use `tools/flash/update_zv1_lut_bundle.py` with `bundle-update-review.json`, color acceptance, ARM array verification, and pinned 5-executable hashes per `validate_selection_review` / `validate_colour_acceptance`. **Never overwrite camera data files directly**, and **do not misuse this data updater as a menu executable upgrader**.
- **Disabling**: For everyday shooting, select **"关闭" (OFF)** in the camera menu; to prevent loading on next cold boot, see [Recovery Guide](recovery.md#2-lut-disable).
