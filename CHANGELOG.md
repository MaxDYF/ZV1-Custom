**English** | [简体中文](CHANGELOG.zh-CN.md)

[← Project Home](README.md) · [Documentation Hub](docs/README.md) · [Records Archive](docs/records/README.md)

# Changelog

This page records major feature evolutions, troubleshooting investigations, and hardware verification milestones for **ZV1-Custom (first-gen Sony ZV-1 · firmware `2.01` / `29114_04.2021031701`)** in reverse chronological order. All raw data, hashes, and verification boundaries are governed by the corresponding archive records and [verification.json](docs/verification.json).

---

## 2026-12-25 — Windows QEMU UCRT64 Migration, LUT Mode-Conflict Guard, Dual-Style Tab 7 Icon Switcher & Full `1888/2/2` eMMC Support

- **Windows QEMU Build (`UCRT64`) ([Issue #6](https://github.com/MaxDYF/ZV1-Custom/issues/6))**: Migrated `tools/build/build_qemu_windows_msys2.ps1` and `.github/workflows/build-qemu.yml` from retired `MINGW64` packages (`dtc`/`libmad` 404) to `UCRT64` (`workflow_dispatch`-only, zero third-party DLL Releases) and synchronized bilingual setup/AI docs.
- **LUT Mode-Conflict Guard ([Issue #7](https://github.com/MaxDYF/ZV1-Custom/issues/7))**: Added pre-entry Creative Style inhibit checks (`view + 0x5BDD48` `isFactorOn(0, 0x16, 3, 1)` & `view + 0x5D1A72` `isInhOn(0, 0, 0xF9)`) displaying in-menu `当前模式不可用` without opening View 32 in incompatible modes (`SCN` / `iAuto` / Picture Effect), plus a defense-in-depth abort state-leak guard on `ViewCreativeStyle::UserIsBootEnable` (`view + 0x865EE0`).
- **Tab 7 Dual-Style Top-Bar Icon & Page 4 (`4/4 插件设置`)**: Rebuilt `src/menu/custom_icons.c` to align pixel-for-pixel with Sony stock Tabs 1–6 (`y=0..5` and `local x=0..1, 89..95` transparent; 85 px cell at `x=3..87` centered at screen `x=578`; silver folder-tab border at `y=6, x=2, x=88`; 2×2 Bayer-dithered gradients) and added **Page 4 (`4/4 插件设置` → `顶栏图标`)** in `src/menu/system_menu.c` for instant live switching between **`Mutsumi`** (default: `45×46` full-color RGBA4444 character emblem in `.data` over deep forest-slate backdrop) and **`Normal`** (4×4 supersampled monochrome tri-circle emblem over muted teal backdrop). Persists atomically with CRC32 to `/setting/zvc/icon.cfg` and alternates dual resid banks (`0x0205FF00..02` / `0x0205FF04..06`) with double-buffered records for immediate top-bar repaint without closing the menu.
- **Full `1888 / 2 / 2 MiB` eMMC Workflow (`ALT_1888`) ([Issue #5](https://github.com/MaxDYF/ZV1-Custom/issues/5))**: Enabled the complete gated LUT/Wi-Fi/WBI installation workflow for `1888 / 2 / 2 MiB` (`ALT_1888`) bodies once all 16 official 2.01 partition starts/sizes, camera identity, double-backup, and original-byte checks pass (verified offline via `test_storage.py --full` and in a test `cxd90045` QEMU VM running Sony ZV-1 2.01 kernel + `emmc.ko` across `1888/2/2`, `1864/4/4`, mismatched boot size, and shifted `nflasha5` start). Emits an explicit non-blocking `storage_warning` because this eMMC variant has not yet been hardware-verified by maintainers; unknown or mismatched layouts remain hard-rejected.
- **Controlled Upgrade Path & On-Camera Hardware Verification (`ORIGINAL` `1864 / 4 / 4 MiB`)**: Added the 2026-12-05 network-suspend-fix executable generation (`MENU_NETWORK_FIX_EXECUTABLES`) to `tools/flash/zv1_upgrade.py` (`19/19` tests in `tools/build/test_upgrade.py`). Completed the full two-cold-start controlled upgrade on the owner's ZV-1 2.01 (`ORIGINAL` `1864/4/4`): fresh `storage`-verified `preflight-second` double backup (`only_changed_file: /setting/.etools`) → read-only `probe_zv1_lut.py` → RAM preflight → atomic 5-executable upgrade (`libzvc_preload.so` `41f5e9cb...`, `style_menu.bin` `84a955e1...`, `zvc_boot.elf` `425ec53d...`, preserving user LUT bundle, `zvc.cfg`, `lcd.cfg`, `/etc/ld.so.preload`, 5GHz Wi-Fi, and already-invalid WBI) → `USBSTOR` restore → Cold Start #2; the owner confirmed `"完全正常！"` (everything normal). Also documented the USB 2.0 HS cable signal-integrity troubleshooting finding (`0x025B9C00` `c0 ef` NRZI DC-bias packet).
- **Honest Boundaries**: `ALT_1888` (`1888 / 2 / 2 MiB`) remains offline/QEMU-verified only pending physical hardware feedback; individual sub-items, multi-cycle stability, video recording, instrumented LCD colorimetry, and MTF2 touch remain unverified.
- **Detailed Records**: [2026-12-25 Hardware Upgrade & USB Troubleshooting Record (in Chinese)](docs/records/2026-12-25-hardware-upgrade.md) · [verification.json](docs/verification.json)

---

## 2026-12-18 — Read-Only Adaptation for 1888 MiB User Area & Dual 2 MiB Boot Areas

- Added the `READ_ONLY` storage profile in response to [Issue #5](https://github.com/MaxDYF/ZV1-Custom/issues/5). Supports partition-start inspection, snapshots, and double backups, stopping after review. This new layout has not been verified on hardware and installation remains disabled.
- Both profiles verify all 16 non-empty partitions against the official 2.01 partition table. Review checks independent copies, WBI-mapped regions, and camera identity, rejecting short reads, mixed layouts, and backups from other bodies.
- **Upgrade Note**: Older backups lack the new geometry/identity evidence—preserve them intact. Before running the updated installer, start a new session per the [double-backup guide](docs/install-wifi.md#storage) without altering historical records.
- [Offline Verification Record & Hardware Feedback Scope (in Chinese)](docs/records/2026-12-18-emmc.md)

---

## 2026-12-05 — Official Network Suspend Conflict Fix

- **Production Fix**: Migrated single-instance and transaction mutexes between the LCD calibration service and menu client from a `/tmp_network` file lock to an abstract `AF_UNIX/SOCK_DGRAM` socket, eliminating handles blocking Sony's `/tmp_network` tmpfs unmount; after remount, the surviving service reconstructs state and recovery records from its own stock baseline.
- **Offline Verification**: `tools/qemu/test_lcd_network_suspend.py` loaded the original ARM/Thumb instructions of Sony's `libInfraNetInitializer.so` unmount path and passed 20 real Linux `umount` cycles each with calibration OFF and ON, together with 199-key native UI replay and 20 RAM checkpoints under `review_lut.py`.
- **On-Camera Write & Feedback**: Controlled write of boot (`b47dca39...`) and preload (`cc8e1532...`), followed by an independent session verifying SHA-256/content readback, preservation of user LUTs/settings, and `USBSTOR` driver restoration; the owner subsequently confirmed "问题修复了。" (issue resolved; recorded as `owner_confirmed_issue_resolved`).
- **Honest Boundaries**: Owner confirmation on this unit does not constitute full hardware power emulation, exact power-cycle counts, instrumented LCD color accuracy, or long-term stability guarantees; MTF2 touch remains unintegrated.
- **Detailed Records**: [2026-12-05 Network Suspend Fix Record (in Chinese)](docs/records/2026-12-05-network-suspend-fix.md) · [verification.json](docs/verification.json)

---

## 2026-12-04 — Network Suspend Investigation, First-Round Lifecycle Fix & Menu Performance (Historical Archive)

> [!NOTE]
> The entries below archive pre-2026-12-05 investigations, experiments, and historical failed packages; original failure boundaries are preserved verbatim.

- **Network Suspend Conflict Investigation**: Reproduced 50 consecutive `EBUSY` failures on Sony's network unmount path in QEMU caused by `/tmp_network/zvc-lcd.service.lock`, and prototyped the abstract Unix socket fix. See [Network Suspend Conflict Investigation (in Chinese)](docs/records/2026-12-04-network-suspend-investigation.md).
- **First-Round Lifecycle Fix (Failed On-Camera Stability)**: Narrowed MENU interception to `viewUnified2.so + 0x2DBBD4`, added `SIGHUP`/`SIGINT`/`SIGTERM` cleanup, pre-write recovery records, `boot_id` binding, and `runtime.guard`; however, sluggishness still recurred after repeated power cycles on camera (around the 5th cycle with calibration off), so it was retired and superseded by the 2026-12-05 fix. See [Lifecycle Fix Record (in Chinese)](docs/records/2026-12-04-lifecycle-fix.md).
- **Original Performance Build Incident**: Reproduced missing `SIGTERM` cleanup, cross-reboot baseline rebuild `-117`, and `kill(pid, 0)` blind spot on stopped processes in QEMU process tests, while documenting QEMU watchdog configuration boundaries. See [2026-12-04 Incident Report (in Chinese)](docs/records/2026-12-04-incident.md).
- **Menu Performance Candidate Benchmarks**: Eliminated repeated file reads and `mprotect` calls across menu root, calibration pages, and badge lookups (measures offline ARM workload instruction and syscall counts only, not whole-camera boot time). See [Menu Performance Benchmark Record (in Chinese)](docs/records/2026-12-04-menu-performance.md).

---

## 2026-11-29 — Native 5GHz Wi-Fi (`CN`) & 18-Look Mixed Bundle Hardware Verification

- **5GHz Wi-Fi Unlock**: Verified `CautionConfig.so` offset `0xCAFB00` (`15→0B`) and three properties (`01071C54=01` / `A5000B=02` / `A5000C=16`, keeping model property `0x01070316=54`) under Mainland China (`CN`) configuration, enabling `Type01 / count=5` menu, smartphone 5GHz association, and photo transfer (`XR/76`, `161/80`; throughput and external router association untested).
- **Mixed 18-Look Batch**: Recorded `installed-five-look-update-20261129` on-camera bundle (preserved in the [Adapted LUT Catalog](looks/README.md)).
- **Detailed Records**: [ZV-1 Experience & Verified Boundaries](docs/experience.md)

---

## 2026-11-28 — ZV-1 2.01 Custom LUT 7th Tab First Cold-Start Verification

- Established the freestanding `libzvc_preload.so` (no `libc`/`libdl`) → static `zvc_boot.elf` → plugin-owned 12 KiB menu arena → View 32 hook and 4 imaging hook offsets architecture; rejected the earlier `dlopen` approach that caused `PC=0`.
- Completed on-camera RAM test and first cold-start verification: native 7th tab appeared, and View 32, look switching, and fixed-exposure/WB JPEG imaging paths passed.
- **Detailed Records**: [ZV-1 Experience & Verified Boundaries](docs/experience.md) · [Original Adaptation Method](docs/adaptation-method.md)
