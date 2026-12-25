**English** | [简体中文](README.zh-CN.md)

# ZV1-Custom

Standalone source repository for custom LUT profiles, LCD screen color calibration, and native 5GHz Wi-Fi menu unlock on the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**.

[Quick Start](#quick-start) · [Documentation Hub](docs/README.md) · [Environment Setup](docs/setup.md) · [LUT Install](docs/install-lut.md) · [5GHz Wi-Fi](docs/install-wifi.md) · [AI One-Click Guide](docs/ai-install.md) · [Recovery](docs/recovery.md) · [Changelog](CHANGELOG.md) · [Records Archive](docs/records/README.md) · [Credits](#credits) · [License](#license)

> [!IMPORTANT]
> **Supported Scope & Non-Applicable Models**  
> Applies only to the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**. Does not apply to ZV-1 II, ZV-1F, or ZV-E10, does not include an ASTRA menu port, and does not require flashing ZV-E10 firmware. The 5GHz Wi-Fi unlock currently supports only **Mainland China (`CN`)** configurations whose factory properties are `54 / 00 / 09 / 09`.

> [!CAUTION]
> **Risks & Verification Boundaries**  
> - **Storage Layout**: Both `1864 / 4 / 4 MiB` (`ORIGINAL`) and `1888 / 2 / 2 MiB` (`ALT_1888`) are supported through the full gated workflow once all 16 official 2.01 partition starts/sizes pass verification ([eMMC Layout Notes](docs/install-wifi.md#storage)). **Warning**: `1888 / 2 / 2 MiB` has been verified offline and in a Sony ZV-1 2.01 kernel + `emmc.ko` QEMU VM, not yet on physical hardware by maintainers—ensure stable power, preserve full double backups, and stop immediately on any mismatch.
> - **Hardware & Brick Risk**: Writing files or modifying settings in camera flash carries brick risk. If an interrupted operation renders USB completely inaccessible, **this project has no verified hardware unbrick implementation for the ZV-1** (see [Recovery & Troubleshooting](docs/recovery.md)).
> - **Gating Prerequisites**: Ensure stable power, pass all offline gates first, and keep a verified read-only double backup; **stop immediately on any mismatch in version, hash, original bytes, or backup verification**.
> - **Evolution & Boundaries**: The latest 2026-12-25 build (4-page Tab 7, live `Mutsumi`/`Normal` icon switcher, Issue #7 mode-conflict guard) completed a controlled upgrade on the owner's `ORIGINAL` (`1864 / 4 / 4 MiB`) ZV-1 2.01 body and was confirmed normal ("完全正常！"), alongside the 2026-12-05 fix and historical failure records publicly archived in the [Changelog](CHANGELOG.md), [ZV-1 Experience & Boundaries](docs/experience.md), and [verification.json](docs/verification.json).

---

## Feature Overview

| Module | Summary & Current Status | Details |
| --- | --- | --- |
| **Native 7th Tab 4-Page Menu & View 32** | Appends a Sony-aligned custom tab icon (`96×64`, default `Mutsumi` character / live-switchable `Normal` tri-circle) to the top bar, supporting left/right paging (`1/4 自定义 LUT` / `2/4 屏幕色彩` / `3/4 屏幕精调` / `4/4 插件设置`), mode-conflict protection (`SCN`/`iAuto`/Picture Effect), hardware `MENU` step-back, custom View 32 left-belt wireframe badges, and 7 live parameters | [UI Design & Dev Status](docs/menu-development.md) |
| **26 Built-in Deduplicated Looks (4 Brands)** | Ships **`original18` (Original 18)** by default, with 26 deduplicated looks across 4 brands built in (Sony 8 / Fujifilm 12 / Ricoh GR 2 / Sigma 4); pick into 18 slots from `常用滤镜` (Favorite Looks) and auto-commit atomically on `MENU` | [4-Page Menu & Screen Color](docs/screen-color.md) · [Adapted LUT Catalog](looks/README.md) |
| **LCD Screen Calibration (Background Service)** | Supports on/off toggle, 6 presets, compare-original, and 8 dual-step fine-tuning controls (`±1 / ±5`), disabled by default; offline ARM/QEMU gates and on-camera fix confirmed, while instrumented color accuracy, external-output isolation, and MTF2 touch remain incomplete | [4-Page Menu & Screen Color](docs/screen-color.md) · [Changelog](CHANGELOG.md) |
| **Native 5GHz Wi-Fi Unlock (`CN`)** | Unlocks `CautionConfig.so` (`0xCAFB00`: `15→0B`) and three properties (`54 / 01 / 02 / 16`) to enable `2.4GHz / 5GHz` band selection in the native menu | [5GHz Wi-Fi Install](docs/install-wifi.md) |
| **Offline Gates & AI One-Click Guide** | Firmware SHA-256 lock, native Sony loader QEMU gate, double-snapshot check (`preflight-second`), Windows `USBSTOR` auto-restore, plus `AGENTS.md` and `ai-workflow.json` | [AI One-Click Playbook](docs/ai-install.md) · [AGENTS.md](AGENTS.md) |

---

## Compatibility & Prerequisites

| Item | Requirement & Notes |
| --- | --- |
| **Camera & Firmware** | First-generation Sony ZV-1; `/version.txt` must equal `29114_04.2021031701` (`2.01`) |
| **eMMC User / B0 / B1** | `1864 / 4 / 4 MiB` (`ORIGINAL`) and `1888 / 2 / 2 MiB` (`ALT_1888`) may both run the full workflow once all 16 official 2.01 partition starts/sizes and double-backup checks pass ([eMMC Layout](docs/install-wifi.md#storage)). **Note**: `ALT_1888` emits a non-blocking warning because it has not yet been hardware-verified by maintainers. Other/mixed layouts are rejected. |
| **Wi-Fi Supported Region** | Mainland China (`CN`) only, with factory properties `54 / 00 / 09 / 09` |
| **Host Environment** | **Pure Windows (no WSL)**: PowerShell 7 + native Arm GNU Toolchain (`arm-none-eabi-*`) + MinGW `gcc` (LUT host unit tests only) + Git + `uv` + Python 3.11+<br>**Windows + WSL**: PowerShell 7 + WSL Ubuntu (automatically invoked via WSL when native toolchain is absent)<br>**Linux**: Native GNU Arm toolchain + `gcc` + Git + `uv` + Python 3.11+ (uses `libusb` directly) |
| **Disk Space** | At least **12 GiB** free space (including source builds and double backups with 4+ GiB headroom) |
| **Owner-Supplied Official Firmware** | Legally obtained ZV-1 2.01 official firmware DAT (e.g., `FirmwareData_ZV1V201.DAT`) |
| **Windows USB Driver Tool** | **Required before Windows hardware operations**: for a build-free manual option, download the signed `zadig-2.8.exe` from [pbatard/libwdi Releases](https://github.com/pbatard/libwdi/releases) to switch `libusb-win32` (uninstall via Device Manager afterward to restore `USBSTOR`); for scripted switching, build `wdi-simple.exe` with `libusb0` resources from `pbatard/libwdi` + `libusb-win32` sources, place it at `tools/wdi/x64/wdi-simple.exe`, and run in an **elevated (Administrator) PowerShell 7** (not needed on Linux) |
| **Native Loader QEMU** | Required for LUT installation (must include `cxd90045` support): build locally via `tools/build/build_qemu_windows_msys2.ps1` (MSYS2 UCRT64 on pure Windows) or `tools/build/build_qemu.sh` (Linux/WSL), or trigger `.github/workflows/build-qemu.yml` manually on a personal fork (no prebuilt binaries are distributed in GitHub Releases; see [QEMU Setup](docs/setup.md#4-native-loader-qemu-not-needed-for-wi-fi-only)) |

---

## Quick Start

### Option A: AI-Guided One-Click Installation (Recommended)

This repository includes [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), [ai-workflow.json](docs/ai-workflow.json), and the [one-click install skill](.agents/skills/zv1-oneclick-install/SKILL.md), compatible with **Claude Code, Codex, Antigravity, Cursor, and GitHub Copilot**.

1. Prepare your local ZV-1 2.01 official firmware DAT; for Windows hardware operations, place `wdi-simple.exe` at `tools/wdi/x64/wdi-simple.exe` (or prepare Zadig) in advance.
2. Open an AI assistant session in the repository root, fill in your actual details, and send:

```text
Please read AGENTS.md, docs/ai-workflow.json, docs/setup.md, docs/recovery.md, and the target installation docs, and follow the one-click guided installation workflow to install [LUT / 5GHz Wi-Fi / both] on my first-gen Sony ZV-1 2.01.
Official firmware DAT path: [local firmware DAT path]
Actual country/region of use: [e.g., CN (Mainland China)]
LUT selection: [default original18 / sigma4 / fuji12 / specific recipe IDs]
Windows USB driver tool: [placed at tools/wdi/x64/wdi-simple.exe / not yet prepared / using Linux]
Hardware authorization scope: [offline build and verification only for now / authorized for backup, RAM preflight, and persistent install]
Strictly enforce all version, hash, original-byte, QEMU gate, and USB driver restoration rules. Deliver private/installation-summary.json when done, and wait for my physical cold-start and on-camera verification before reporting success.
```

> [!TIP]
> For 6 ready-to-copy prompt templates (offline-only, LUT-only, Wi-Fi-only, recipe swap, disable/rollback), see the [AI One-Click Playbook & Prompt Library](docs/ai-install.md).

### Option B: Manual Step-by-Step Execution

1. **Initialize toolchain & dependencies**:

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

2. **Unpack firmware and configure USB / QEMU**: follow [Environment & Firmware Setup](docs/setup.md) to unpack the DAT, verify SHA-256 fingerprints, and set up QEMU and drivers.
3. **Run target installation**:
   - LUT only: [Adapted LUT Catalog](looks/README.md) → [Custom LUT Install](docs/install-lut.md)
   - Wi-Fi only: [5GHz Wi-Fi Install](docs/install-wifi.md)
   - **Recommended combined order (LUT + Wi-Fi)**: complete both offline gates → take one shared double backup (`preflight-second`) with stock Wi-Fi → install LUT and verify cold start #1 → install Wi-Fi and verify cold start #2.
4. **Stop & inspect on any error**: on any timeout or error, consult [Recovery & Troubleshooting](docs/recovery.md) first; never auto-retry.

---

## One-Click Safe Pipeline Overview

```mermaid
flowchart TD
    S0["Phase 0: Intake goals & authorization (LUT / Wi-Fi / both, firmware path, country)"]
    S1["Phase 1: 100% offline build & gates (firmware hashes, LUT ARM+QEMU, Wi-Fi helper tests)"]
    S2["Phase 2: Shared read-only double backup preflight-second (Windows 0C1A/0336 driver switch & diff review)"]
    S3A["Phase 3A: LUT probe + RAM preflight -> persistent install -> restore driver -> cold start verify #1"]
    S3B["Phase 3B: Wi-Fi WBI gate + confirm scope -> 1-byte/3-prop write -> restore driver -> cold start verify #2"]
    S4["Phase 4: Owner physical confirmation + deliver private/installation-summary.json"]

    S0 --> S1
    S1 -->|"Stop here if hardware not authorized"| S2
    S2 -->|"ORIGINAL or ALT_1888 (with warning) · LUT / both"| S3A
    S3A -->|"If also installing Wi-Fi"| S3B
    S2 -->|"ORIGINAL or ALT_1888 (with warning) · Wi-Fi only"| S3B
    S3A -->|"If LUT only"| S4
    S3B --> S4
```

---

## Repository Structure

| Path | Purpose | Tracked in Git |
| --- | --- | :---: |
| `README.md` / `README.zh-CN.md` | Project home (English default & Simplified Chinese mirror) | Yes |
| `CHANGELOG.md` / `CHANGELOG.zh-CN.md` | Reverse-chronological evolution & fix log (EN & ZH) | Yes |
| `AGENTS.md` / `CLAUDE.md` | Authoritative AI agent execution specs & quick entrypoints | Yes |
| `.agents/skills/zv1-oneclick-install/` | Portable AI Agent one-click install skill (`SKILL.md`) | Yes |
| `.github/copilot-instructions.md` | GitHub Copilot / VS Code automatic context rules | Yes |
| `docs/` & `docs/zh-CN/` | Setup, install, recovery, UI design, AI playbook (`EN` default & `zh-CN` mirror), plus `ai-workflow.json` | Yes |
| `docs/records/` | Historical incident investigations, failed packages, benchmarks, and fix records (`README` bilingual; dated records in Chinese) | Yes |
| `looks/` | 42 deduplicated `.zvelook` recipes, `catalog.json`, and 3 `builtin/` packs (`README` bilingual) | Yes |
| `src/menu/` & `src/enhancements/` | 7th-tab 4-page menu, dual-style custom icons, LCD calibration backend, and unintegrated MTF2 helper | Yes |
| `tools/` & `scripts/` | Build, QEMU verification, camera install, release audit, and Windows USB driver scripts | Yes |
| `manifests/` & `vendor/` & `zvcolor/` | Pinned metadata, upstream MIT/GPL sources, and ZV-1 transport layer | Yes |
| `licenses/` & `THIRD_PARTY_NOTICES.md` | License texts and open-source provenance boundaries | Yes |
| `firmware/` `build_out/` `work/` `private/` `logs/` `.venv/` | User-supplied firmware, build outputs, QEMU builds, camera backups, and private logs | **No (ignored)** |

> [!CAUTION]
> **Release & Backup Boundaries**  
> Only source code, patch metadata, final `.zvelook` recipes, licenses, and documentation are tracked in Git. Official firmware, unpacked libraries, camera backups, serial numbers, Wi-Fi credentials, photos, runtime logs, and compiled artifacts **must never be committed**. Source releases must pass `uv run python tools/audit_release.py` and be packaged strictly via `git archive`.

---

## Complete Documentation Index

### Installation & Troubleshooting
- [Documentation Hub](docs/README.md) — Categorized index of all repository docs
- [Environment & Firmware Setup](docs/setup.md) — Host dependencies, firmware unpack & hashes, Windows USB drivers (`0C1A`/`0336`), and QEMU
- [Custom LUT Installation](docs/install-lut.md) — Offline gates, probe, RAM preflight, persistent install, cold-start check, and full upgrade
- [5GHz Wi-Fi Installation](docs/install-wifi.md) — Double-backup session, WBI gate, authorized write, cold start, radio check, and rollback
- [Adapted LUT Catalog & Built-in Packs](looks/README.md) — 3 built-in packs (`original18` / `sigma4` / `fuji12`), historical 18, and limited recipes
- [Recovery & Troubleshooting](docs/recovery.md) — Quick triage table, LUT disable (`zvc.disable`), startup recovery, and hardware unbrick limits

### Design & Technical Reference
- [4-Page Native Menu & Screen Color](docs/screen-color.md) — 4-page architecture (LUT, LCD calibration, live icon toggle), 26-look 4-brand library, 8-update cap, and read-only probing
- [LUT Menu UI Design & Dev Status](docs/menu-development.md) — Authoritative UI layout diagrams, custom icons & View 32 badges, binary hooks, and module status
- [Original Adaptation Method & Research Workflow](docs/adaptation-method.md) — Imaging hooks, menu mapping, highlight audit, and Wi-Fi disassembly derivation
- [Provenance, Licenses & Release Boundaries](THIRD_PARTY_NOTICES.md) — Pinned upstream commits, MIT/GPL licenses, and Git exclusions

### AI Automation & Records Archive
- [AI Execution Spec (AGENTS.md)](AGENTS.md) · [CLAUDE.md](CLAUDE.md) · [Copilot Instructions](.github/copilot-instructions.md) · [Agent Skill](.agents/skills/zv1-oneclick-install/SKILL.md)
- [AI One-Click Playbook & Prompts](docs/ai-install.md) · [Machine-Readable Workflow (ai-workflow.json)](docs/ai-workflow.json)
- [Changelog (CHANGELOG.md)](CHANGELOG.md) · [Records Archive Index](docs/records/README.md) · [ZV-1 Experience & Boundaries](docs/experience.md) · [Offline Verification Report (verification.json)](docs/verification.json)

---

## Credits

This project builds on the foundational work of the following open-source projects and researchers:

| Reference / Dependency | Role in This Project | Upstream License |
| --- | --- | :---: |
| [`dino2048/ZV-E10-Custom-LUT`](https://github.com/dino2048/ZV-E10-Custom-LUT) | Core custom LUT protocol (`ZVLOOK01`), imaging kernel module, stock menu/View hooks, freestanding `libzvc_preload.so` boot chain, and base built-in recipes | MIT |
| [`dino2048/ZV-E10-5GHz-WiFi-Unlock`](https://github.com/dino2048/ZV-E10-5GHz-WiFi-Unlock) | Native 5GHz Wi-Fi menu unlock design, ARM 1-byte patch, and restore helper | MIT |
| [`dino2048/zv-e10-toolkit`](https://github.com/dino2048/zv-e10-toolkit) | Backup property read/write interface and common service-channel primitives | MIT |
| [`nolan2628/ZVE10-Plugin`](https://github.com/nolan2628/ZVE10-Plugin) | LCD screen color calibration core, preset parameters, lifecycle design, and unintegrated MTF2 touch helper | GPL-3.0 |
| [`ma1co/Sony-PMCA-RE`](https://github.com/ma1co/Sony-PMCA-RE) | Sony camera USB service channel and low-level communication research tools | MIT |
| [`ma1co/fwtool.py`](https://github.com/ma1co/fwtool.py) | Sony official firmware update package unpacker | MIT |
| [`ma1co/qemu`](https://github.com/ma1co/qemu) | Sony CXD90045 QEMU emulation supporting native loader and kernel/userspace offline verification | GPL-2.0 |
| [`pbatard/libwdi`](https://github.com/pbatard/libwdi) | Open-source `wdi-simple.exe` / `zadig` tooling (user-supplied external host tool) for controlled `libusb0` driver switching on Windows | LGPL-3.0 |

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [LICENSE](LICENSE) for complete pinned upstream commit hashes, license texts, and source boundaries.

---

## License

This repository as a whole is licensed under the **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)** (aligned with the GPL-3.0 components linked into the final plugin binaries `libzvc_preload.so` and `zvc_boot.elf`).

Referenced MIT code (including `ZVE10-ASTRA-Port` and `dino2048`/`ma1co` upstream sources) and GPL-2.0 code (`vendor/qemu`) retain their respective original copyrights and license files; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for full attribution.
