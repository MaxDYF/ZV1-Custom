**English** | [简体中文](zh-CN/experience.md)

[← Documentation Hub](README.md) · [Records Archive](records/README.md) · [Changelog](../CHANGELOG.md)

# ZV-1 Experience & Verified Boundaries

> [!WARNING]
> **Verified Boundaries & Honest Statement**  
> - **Owner Body Historical Checks**: On 2026-11-28, the Custom LUT 7th tab appeared after cold start and live-view/JPEG imaging passed; on 2026-11-29, native 2.4/5GHz menu, smartphone connection, and photo transfer passed; on 2026-12-05, the network-suspend fix completed readback and driver restoration and the owner confirmed "问题修复了。" (issue resolved); on 2026-12-25, the controlled upgrade to the 4-page Tab 7 / `Mutsumi`–`Normal` live icon switcher / Issue #7 mode-conflict guard build completed readback, user-file preservation, and `USBSTOR` restoration on `ORIGINAL` (`1864 / 4 / 4 MiB`), and the owner confirmed "完全正常！" (everything normal).
> - **Unverified Items**: `ALT_1888` (`1888 / 2 / 2 MiB`) eMMC layout (offline & ZV-1 2.01 kernel `emmc.ko` QEMU-verified only), video recording stability, Wi-Fi throughput, router association, long-term stability, and instrumented LCD color accuracy remain incompletely verified; SD import popup and MTF2 touch are not ported to ZV-1; the newly wrapped standalone WBI write, combined rollback, and LUT disable scripts have not yet been executed on live hardware (see [verification.json](verification.json)).
> - **Gating Rule**: Success on one camera body never authorizes gate-free one-click distribution for arbitrary units; **stop immediately on any mismatch in version, hash, original bytes, or backup verification**.

## Custom LUT

The passing architecture is upstream freestanding preload → static `zvc_boot` → stock menu & imaging hooks. The entrypoint has zero `libc`/`libdl` dependencies, uses `DT_INIT`, and preserves thread pause, write journal, failure rollback, thread resume, and `boot.guard`. The 12 KiB menu arena belongs to the plugin itself rather than borrowing zero-filled regions in Sony libraries.

ZV-1 registers `ViewCreativeStyleToInstance` at **32** (33 is White Balance, unlike ZV-E10). Menu RW RVA differs from file offset by `0x8000` and must be translated per ELF section. Capture struct fields are `S+0x3ca0` / `S+0x3e20` (not ZV-E10's `+0x3cc8` / `+0x3e48`). The four imaging file offsets are `0x82e7a8`, `0x831ee4`, `0x8608f2`, and `0x86c744`, with confirmed LIRO base `0x635c6000`. Builds verify firmware SHA, original instructions, and kernel ABI simultaneously.

An early custom `dlopen` preload caused BusyBox `PC=0` crashes. File readback alone does not prove boot-chain safety, and a dropped command does not prove startup entries were not written. Passing builds go through full-system QEMU with Sony's loader + BusyBox, on-camera RAM validation of the exact entry library, and finally global `preload`. Retired failing loaders are excluded from build entrypoints.

2026-11-28: In RAM testing, OFF, enabling Classic Chrome, saving a JPEG, and returning to OFF all succeeded; subsequent cold start showed the 7th "Custom" tab. Exposure and auto-WB vary between shots, so this does not claim exact brand color reproduction. This repository collects final adapted recipes requested by the owner without distributing commercial source LUTs, DCPs, reference photos, or training TIFFs; see [Adapted LUT Catalog](../looks/README.md) for quality tiers and provenance.

## 2026-12-25 4-Page Menu, Dual-Style Tab 7 Icon & Mode-Conflict Guard Upgrade

Upgraded the owner's `ORIGINAL` (`1864 / 4 / 4 MiB`) ZV-1 2.01 from the 2026-12-05 network-suspend-fix generation (`MENU_NETWORK_FIX_EXECUTABLES`) via the two-cold-start controlled workflow (`zvc.disable` → Cold Start #1 → fresh `storage`-verified `preflight-second` double backup → `probe_zv1_lut.py` → RAM preflight → atomic replacement of the 5 executables preserving `zve10_looks.bin`, `zvc.cfg`, `lcd.cfg`, `/etc/ld.so.preload`, 5GHz Wi-Fi, and already-invalid WBI → `USBSTOR` restore → Cold Start #2). The owner confirmed "完全正常！". See [2026-12-25 Hardware Upgrade & USB Troubleshooting Record (in Chinese)](records/2026-12-25-hardware-upgrade.md).

## 2026-12-05 Network Suspend Fix

The resident plugin service previously held a file lock on `/tmp_network`, causing Sony's factory network-suspend unmount to fail repeatedly. The production fix moved service and client mutexes to an abstract Unix socket and added post-remount state recovery. After passing Sony unmount tests, real Linux process tests, and native UI regression, a controlled write, independent readback, and driver restore succeeded on hardware, and the owner confirmed "问题修复了。". User LUTs and settings were preserved, and Wi-Fi and WBI were untouched. See [2026-12-05 Fix & Verification Record (in Chinese)](records/2026-12-05-network-suspend-fix.md).

`/tmp_network` is a RAM filesystem managed by Sony's network module, not a private plugin mountpoint that can be pinned indefinitely. Background services must never hold open file handles that block unmounting it.

## 5GHz Wi-Fi

ZV-1 model selector `0x01070316=54` remains unchanged. `CautionConfig.so` **`0xCAFB00`: `15→0B`** switches the 4-item `TypeYF` menu to 5-item `Type01` (distinct from ZV-E10's `0xD778E4`, `20→1B`, `TypeNB`).

| Item | Verified ZV-1 Value |
| --- | --- |
| Original Size | 16,453,532 bytes |
| Original SHA-256 | `5b0152c3c936a26b2638023916bc739e2ec54804240296fe8f16af36d22cd11a` |
| Patched SHA-256 | `34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f` |
| Band Entry `0x01071C54` | `00→01` |
| AP `0x00A5000B` | `09→02` |
| Router Config `0x00A5000C` | `09→16` (hex; 22 decimal) |

This combination reflects success under Mainland China (`CN`) conditions only and is not transferable to other regions. Observed runtime values were `XR/76` and `161/80` (`0xe39b`); the owner confirmed smartphone association and photo transfer succeeded. Throughput and external router association were not tested.

## Shared Hardware Lessons

- `/tmp` and `/etc` share a persistent FAT working partition rather than RAM; temporary helpers belong strictly in verified `/tmp_network` tmpfs.
- Two user-area snapshots may differ only in `/.etools` and its FAT metadata; explain diffs by partition and FAT contents rather than calling live snapshots atomic mirrors. B0/B1/WBI must match identically.
- WBI is `/dev/nflasha5` (60 MiB). When needed, invalidate the first 512 bytes using the owner-supplied official tool and read back the full remainder; during the successful Wi-Fi install, WBI was already all-zero so no write ran.
- MSC PID `054c:0c1a`, service PID `054c:0336`, MTP `054c:0c1b`. Always preserve and restore original drivers—USB re-enumeration alone is not completion.
- LUT and Wi-Fi coexist on the same body, but each install must be verified separately. Close USB services, unplug, power off, remove the battery, reboot, and verify actual menus and functions.
- **USB 2.0 High-Speed Cable Signal Integrity (`0x025B9C00`)**: Sony's `/system/av-cam.bin` contains a 1,240-byte run of repeating `0xC0 0xEF` filling 512-byte USB packets `0x025B9C00` and `0x025B9E00` (inside 32 KiB block `0x025B8000`). On the USB 2.0 HS wire this produces a 52.9% unipolar NRZI DC bias for 4,352 consecutive bits—a classic eye-diagram "killer packet." Marginal Micro-USB cables may copy photos or read `/dev/nflasha5` cleanly yet fail reproducibly with `Pipe error` / `ERROR_GEN_FAILURE` at `0x025B8000` during full `/dev/nflasha` backup; replacing with a short, well-shielded direct cable fixes it immediately. After any mid-transfer `Terminal control not acknowledged` abort, power-cycle the camera to reset `usbg_sen` before reconnecting.

> Derived from the final addendum of legacy workspace `docs/zv1-custom-lut.md`, LUT activation logs, and Wi-Fi permanent install/verification logs. Raw private logs, serial numbers, backups, and photos are excluded from Git; this is the sanitized factual summary.
