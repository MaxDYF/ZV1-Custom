# CLAUDE.md — ZV1-Custom (Sony ZV-1 2.01) AI Install Guide

This repository targets custom LUTs and native 5GHz Wi-Fi menu unlock on the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**.

## Required Reading & Workflow Files

Read in order before running commands or editing files:
1. [AGENTS.md](AGENTS.md) — Authoritative 6-phase execution state machine, hard invariants, and completion criteria
2. [docs/ai-workflow.json](docs/ai-workflow.json) — Machine-readable stages, commands, SHA-256 gates, assertions, and output contract
3. [docs/ai-install.md](docs/ai-install.md) — Cross-OS (pure Windows without WSL / Windows+WSL / Linux) one-click playbook & summary template
4. [docs/setup.md](docs/setup.md), [docs/install-lut.md](docs/install-lut.md), [docs/install-wifi.md](docs/install-wifi.md), [docs/recovery.md](docs/recovery.md), [looks/README.md](looks/README.md)
5. [.agents/skills/zv1-oneclick-install/SKILL.md](.agents/skills/zv1-oneclick-install/SKILL.md) — Portable one-click guided install skill

## Bilingual Documentation Maintenance

- English (`README.md`, `CHANGELOG.md`, `docs/*.md`, `docs/records/README.md`, `looks/README.md`, `looks/builtin/README.md`) is the canonical default.
- Whenever you make a substantive change to any bilingual English document, **update its Simplified Chinese (`zh-CN`) mirror in the same change set** (`README.zh-CN.md`, `CHANGELOG.zh-CN.md`, `docs/zh-CN/*.md`, `docs/records/README.zh-CN.md`, `looks/README.zh-CN.md`, `looks/builtin/README.zh-CN.md`). Historical dated records (`docs/records/2026-12-*.md`) remain in Chinese; AI instruction files remain English-only.

## Immediate Response Rules for "One-Click Install" Requests

1. **Run Phase 0 One-Shot Intake First**: If any required info below is missing from the user's message, ask for all missing items in a **single consolidated reply** (do not re-ask what is already confirmed):
   - Target goal: `LUT` / `5GHz Wi-Fi` / `both` / `offline prep only`
   - Local official firmware DAT path (e.g., `FirmwareData_ZV1V201.DAT`)
   - If Wi-Fi: actual country/region of use (`CN` only; never infer from host timezone) and verbatim scope authorization statement
   - If LUT: default 18 (`original18`) or custom recipe IDs (1–18; warn explicitly on `limited_not_default`)
   - Host OS & tools: Windows supports pure native toolchain (no WSL, needs `arm-none-eabi-gcc`, MinGW `gcc`, and Windows QEMU) or WSL Ubuntu; live hardware requires `tools/wdi/x64/wdi-simple.exe` (built from open-source `libwdi` with `libusb0` resources) and Administrator PowerShell 7 (Linux uses `libusb` directly)
   - Hardware authorization scope (repo cleanup ≠ camera authorization; distinguish offline prep, backup/preflight, persistent write, and valid WBI write)
2. **Pass 100% Offline Gates Before Touching Camera**: Stop after Phase 1 if hardware is unauthorized; even if authorized, pass all offline builds and QEMU / ARM helper checks first.

## 8 Unbreakable Red Lines

1. **Firmware Lock**: `/version.txt` must equal `29114_04.2021031701`; stop immediately on mismatch.
2. **LUT Native QEMU Gate**: Must pass `tools/qemu/test_zv1_lut_loader_qemu.py` and `review_lut.py`; never substitute Unicorn or hand-edit JSON. Windows Python must invoke a Windows `.exe` QEMU; WSL ELF QEMU must run inside WSL.
3. **No `dlopen` Preload**: LUT uses only freestanding `libzvc_preload.so`, plugin-owned 12 KiB arena, and View 32.
4. **Wi-Fi Sole Write Lock**: `CN` + `54 / 00 / 09 / 09` only; `CautionConfig.so` `0xCAFB00` `15→0B`; three properties `01071C54=01 / A5000B=02 / A5000C=16`; model property `54` unchanged.
5. **Combined LUT + Wi-Fi Order**: Shared double backup `preflight-second` → LUT install & cold-start #1 verify → Wi-Fi install & cold-start #2 verify.
6. **Single Session & Windows Driver Pre-Check / Restore**: Never run two USB agents concurrently; poll `progress.json` without resending long backups; on Windows, verify `tools/wdi/x64/wdi-simple.exe` and Administrator PowerShell 7 before switching drivers (stop and guide user if missing), and always run `pwsh -File scripts/restore_camera_drivers.ps1` in `finally` and verify `USBSTOR`.
7. **Stop & Read Back on Timeout**: Disconnects/timeouts never prove "not written"; stop auto-retries and inspect device/transaction state first.
8. **Honest Reporting**: `installed_waiting_for_activation` / `verified_waiting_for_restart` ≠ success; wait for owner battery-removal cold start (~30s) and physical verification, then deliver `private/installation-summary.json`.
