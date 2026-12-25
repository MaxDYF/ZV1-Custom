**English** | [简体中文](README.zh-CN.md)

[← Documentation Hub](../README.md) · [Changelog](../../CHANGELOG.md) · [Project Home](../../README.md)

# Records Archive & Historical Investigation Index

This directory archives dated incident investigations, historical failed packages, performance benchmarks, and production fix records, cross-referenced with summary experience notes and machine-readable verification data.

> [!NOTE]
> **Archival Policy & Language**  
> All historical failure reproductions, retired builds, and known boundaries are **preserved verbatim**; later fixes never rewrite historical failure records into passes. Individual dated archive records (`2026-12-*.md`) below are preserved in their original **Chinese** (`zh-CN`).

---

## Dated Archive Records

| Date | Document | Current Status | Summary |
| --- | --- | --- | --- |
| 2026-12-25 | [Controlled Hardware Upgrade & USB Troubleshooting](2026-12-25-hardware-upgrade.md) *(zh-CN)* | **Current release / Owner-confirmed normal (`ORIGINAL`)** | Upgraded 2026-12-05 → 2026-12-25 (4-page Tab 7, live `Mutsumi`/`Normal` icon toggle, Issue #7 mode-conflict guard) with full fresh double backup, readback, and `USBSTOR` restore; owner confirmed "完全正常！"; documents the USB 2.0 HS `0x025B9C00` cable finding |
| 2026-12-18 | [eMMC Read-Only Adaptation Verification](2026-12-18-emmc.md) *(zh-CN)* | **Offline verification only** | Full-capacity emulation of both layouts; updated 2026-12-25 (`ALT_1888`) to permit full gated installation on `1888 / 2 / 2 MiB` with a non-blocking unverified-hardware warning once all 16 partition starts/sizes pass |
| 2026-12-05 | [Network Suspend Conflict Production Fix](2026-12-05-network-suspend-fix.md) *(zh-CN)* | Prior production fix (superseded by 12-25) | Moved service & menu mutexes to abstract `AF_UNIX/SOCK_DGRAM`; passed 40 QEMU factory unmount cycles, controlled readback, and driver restore; owner confirmed "问题修复了。" |
| 2026-12-04 | [Factory Network Suspend & Lock Conflict Investigation](2026-12-04-network-suspend-investigation.md) *(zh-CN)* | Historical investigation (fixed in 12-05) | Executed Sony `libInfraNetInitializer.so` unmount path in QEMU, reproducing 50 `EBUSY` failures from `/tmp_network/zvc-lcd.service.lock` and validating the abstract socket prototype |
| 2026-12-04 | [Menu & Calibration Lifecycle Fix](2026-12-04-lifecycle-fix.md) *(zh-CN)* | Historical fix build (**failed hardware stability**) | Narrowed MENU hook, added signal exit, pre-write recovery records, `boot_id` binding, and runtime guard; sluggishness recurred across power cycles on camera, retired and replaced by 12-05 |
| 2026-12-04 | [Full Re-init & Reboot Incident Investigation](2026-12-04-incident.md) *(zh-CN)* | Historical incident (retired perf build) | Reproduced missing `SIGTERM` cleanup, cross-reboot baseline rebuild `-117`, and pause-detection blind spot in the old perf build, documenting QEMU watchdog/power boundaries |
| 2026-12-04 | [Menu Performance Candidate Benchmarks](2026-12-04-menu-performance.md) *(zh-CN)* | Historical benchmark (workload counts only) | Eliminated repeated menu file reads and `mprotect` calls across 3 ARM workloads (not whole-camera boot seconds) |

---

## Related Summaries & Verification Data

| Document | Purpose |
| --- | --- |
| [ZV-1 Experience & Verified Boundaries](../experience.md) | 2026-11-28/29 first LUT & 5GHz Wi-Fi hardware checks, 2026-12-05 fix summary, and shared hardware lessons |
| [Offline Verification & Hardware Feedback (verification.json)](../verification.json) | Machine-readable offline gate coverage, SHA-256 hashes, test counts, scope limits, and latest hardware feedback |
