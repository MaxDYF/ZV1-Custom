# ZV1-Custom AI Agent Execution Specification

This file is the authoritative execution specification for AI agents targeting the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**.  
Before taking any action, read: [README.md](README.md), [docs/ai-workflow.json](docs/ai-workflow.json), [docs/ai-install.md](docs/ai-install.md), [docs/setup.md](docs/setup.md), the target install guide ([docs/install-lut.md](docs/install-lut.md) / [docs/install-wifi.md](docs/install-wifi.md)), and [docs/recovery.md](docs/recovery.md). See [docs/menu-development.md](docs/menu-development.md) for menu UI/UX design and unintegrated enhancement status; see [docs/adaptation-method.md](docs/adaptation-method.md) for background research notes—**never treat historical research candidates as current install packages**.

---

## Documentation Language & Sync Policy

- **English is the default documentation language** across the repository (`README.md`, `CHANGELOG.md`, `docs/*.md`, `docs/records/README.md`, `looks/README.md`, `looks/builtin/README.md`), while AI instruction and workflow files (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, `.agents/skills/zv1-oneclick-install/SKILL.md`, `docs/ai-workflow.json`) are maintained in English only.
- **Simplified Chinese (`zh-CN`) mirrors must stay in sync**: `README.zh-CN.md`, `CHANGELOG.zh-CN.md`, `docs/zh-CN/*.md`, `docs/records/README.zh-CN.md`, `looks/README.zh-CN.md`, and `looks/builtin/README.zh-CN.md` (historical dated records under `docs/records/2026-12-*.md` remain in their original Chinese).
- Whenever you make a substantive update to any bilingual English document, **update its corresponding `zh-CN` mirror in the same change set**, keeping relative paths and language-switcher links intact.

---

## One-Click Guided Execution State Machine (Phase 0 → Phase 5)

### Phase 0: One-Shot Intake

1. Extract already-provided details from the user's prompt and **ask for all missing required fields in a single message**, without repeatedly re-confirming already authorized scope.
2. Confirm all items below before touching any camera:
   - **Installation Target**: LUT only / 5GHz Wi-Fi only / both / offline prep only / LUT swap / disable or rollback.
   - **Official Firmware Input Path**: Local path to `FirmwareData_ZV1V201.DAT` (or equivalent legally obtained official updater).
   - **Actual Country/Region (if Wi-Fi selected)**: Must be explicitly stated by the owner (currently **Mainland China `CN` only**); **never infer from host timezone**.
   - **LUT Selection (if LUT selected)**: Defaults to `original18` in [looks/builtin/catalog.json](looks/builtin/catalog.json) (Original 18, with `sigma4` and `fuji12` also built in for in-camera hot-swap), or an explicit `--pack` / `--ids` list (strictly 1–18 looks); `limited_not_default` recipes may be included with `--include-limited` only when the owner acknowledges their limitations (local spatial operators that a fixed point-color LUT cannot fully replicate).
   - **Host OS & Tool Readiness**: Windows (PowerShell 7 + native `arm-none-eabi-gcc`/MinGW `gcc` without WSL, or WSL Ubuntu; live hardware requires self-built `tools/wdi/x64/wdi-simple.exe` or manual `zadig-2.8.exe` for `libusb-win32`) or Linux; matching QEMU (with `cxd90045`) path (e.g., `work/qemu-bin/qemu-system-arm.exe`) or whether to build via `build_qemu_windows_msys2.ps1` (MSYS2 UCRT64) / `build_qemu.sh` / personal `workflow_dispatch` Actions build. **Mandatory Windows hardware check**: official `pbatard/libwdi` Releases ship only GUI `zadig-2.8.exe` (a no-build manual alternative; uninstall via Device Manager afterward back to `USBSTOR`), whereas scripted `set_camera_usb_driver.ps1` requires compiling `wdi-simple.exe` with `libusb0` resources from `pbatard/libwdi` + `libusb-win32` sources into `tools/wdi/x64/wdi-simple.exe` and running in an **Administrator PowerShell 7**.
   - **Hardware Authorization Scope**: Clearly distinguish "offline prep only" from "authorized backup / RAM preflight / persistent write / valid WBI invalidation (if needed)." **Repository cleanup or documentation requests never authorize camera hardware operations**; Wi-Fi writes also require the owner's verbatim scope statement for `confirm_scope.py`.

---

### Phase 1: 100% Offline Build & Gate Verification (No Camera Operations)

When hardware operations are not authorized, **execute this phase only and stop**. Even when authorized, every offline gate below must pass before connecting hardware:

1. **Host & Source Checks**:
   - Run `uv sync --locked`, `uv run python tools/setup_sources.py`, and `uv run python tools/doctor.py`.
   - Verify free disk space (≥ 12 GiB, plus headroom for double backups), Python 3.11+, ARM toolchain (native `arm-none-eabi-*` on Windows runs without WSL; otherwise invoked via WSL; `doctor.py` prints `build_mode`), and firmware directory/SHA-256 fingerprints.
2. **LUT Offline Gates** (if LUT selected):
   - Run in order: `pack_builtin.py` → `pack_catalog.py` → `build_all_lut.py` → **Native-Loader QEMU tests** (`tools/qemu/test_zv1_lut_loader_qemu.py`) → `review_lut.py`.
   - Never substitute Unicorn logic tests for native-loader QEMU.
   - Current calibration service builds must also pass `tools/qemu/test_lcd_network_suspend.py`: Sony's network unmount path must pass 20 cycles each with calibration OFF and ON with matching boot/preload/source hashes (verified by `review_lut.py`). This test does not represent a full hardware power cycle.
   - **Platform Boundary**: On Windows, `test_zv1_lut_loader_qemu.py` `--qemu` must be a Windows `.exe` (with `--qemu-bin-dir` if needed); a Linux ELF `work/qemu/build/arm-softmmu/qemu-system-arm` compiled in WSL must run through the Python test chain inside WSL using Linux paths.
   - Never fabricate passed records, reuse stale package test hashes, hand-edit JSON, or delete failing gates.
3. **Wi-Fi Offline Gates** (if Wi-Fi selected, or needed for shared LUT double-backup preflight):
   - Run `uv run python tools/build/build_wifi.py` and confirm all 259 menu/error cases, 4 band gate cases, 16 ARM helper tests, and 6 transaction tests pass.
   - Supports only the documented region/version/property set (`CN` + ZV-1 2.01 + factory properties `54 / 00 / 09 / 09`).

---

### Phase 2: Pre-Hardware Logging & Shared Read-Only Double Backup (`preflight-second`)

**Storage Layout Gate**: Check `storage_profile` returned by `inspect` per the [eMMC verification notes](docs/install-wifi.md#storage). Both `ORIGINAL` (`1864 / 4 / 4 MiB`, hardware-verified) and `ALT_1888` (`1888 / 2 / 2 MiB`) may proceed through the full installation workflow once all 16 official 2.01 partition starts/sizes, identity, double-backup, and original-byte checks pass. When `ALT_1888` is detected, surface the `storage_warning` clearly to the owner (verified offline and in a Sony ZV-1 2.01 kernel + `emmc.ko` QEMU VM, not yet hardware-verified by maintainers; ensure stable power and preserve full double backups). Stop immediately on unknown layouts, missing/shifted partition starts, body mismatches, or backups lacking fresh evidence.

1. **Pre-Hardware Record & Windows Driver Tool Gate**:
   - Before USB operations, record scope, target model (ZV-1), firmware version (`29114_04.2021031701`), USB PID (`0C1A` / `0336`), and stock driver state.
   - **Mandatory Windows Pre-Check**: Before calling `scripts/set_camera_usb_driver.ps1`, check `Test-Path tools/wdi/x64/wdi-simple.exe` and whether PowerShell 7 is running as **Administrator**. If either is false, **stop before connecting the camera** and instruct the owner to compile `wdi-simple.exe` with `libusb0` resources from `pbatard/libwdi` + `libusb-win32` into that path (official Releases do not ship `wdi-simple.exe`), or use signed `zadig-2.8.exe` manually (`libusb-win32`, uninstalling back to `USBSTOR` afterward) / Linux native `libusb`.
2. **Windows USB Driver Switching & `finally` Restoration**:
   - In Administrator PowerShell 7, switch only when needed: install `wdi` on `0C1A` first; if the session script exits with code `2` after entering service mode (`054c:0336`), install `wdi` on `0336` and retry using a **fresh directory** (the final completed backup directory must be named `preflight-second`).
   - **Regardless of success, failure, or exception, always run `pwsh -File scripts/restore_camera_drivers.ps1` in `finally` after every hardware phase**, and verify the camera returns to `USBSTOR / usbstor.inf` in MSC mode.
3. **Single Session & Backup Protocol**:
   - Never run two USB agents/sessions concurrently.
   - In Terminal A / background, start `uv run python tools/wifi/preflight.py preflight-second` and poll `build_out/wifi/preflight-second/state.json` until `"state": "ready"`.
   - In Terminal B, send strictly sequentially: `inspect` → `snapshots` → `backup --timeout 7200` → `close`.
   - Monitor long backups via `progress.json` only—**never resend the request**.
   - After `close`, confirm `state == "closed"`, `terminal_disabled == true`, and `service_returned == true`, then run `uv run python tools/wifi/review_backups.py` (only `/setting/.etools` and its FAT metadata may differ; B0/B1/WBI must be byte-identical).

---

### Phase 3: Hardware Installation (Combined LUT + Wi-Fi Ordering)

> [!IMPORTANT]
> **Mandatory Order When Installing Both LUT & 5GHz Wi-Fi**:  
> 1. Shared read-only double backup `preflight-second` (while Wi-Fi properties remain factory `54 / 00 / 09 / 09`);  
> 2. **Install LUT first** (probe → RAM preflight → persistent install) and complete **Cold Start #1 verification**;  
> 3. **Install 5GHz Wi-Fi second** (reusing `preflight-second` backup evidence) and complete **Cold Start #2 verification**.  
> *(Reason: `preflight.py` enforces factory Wi-Fi properties; modifying Wi-Fi first would trigger property-mismatch protection.)*

1. **LUT Hardware Path**:
   - Run read-only `probe_zv1_lut.py` (verifies original instructions, LIRO, and kernel), then `--preflight-only` for RAM entry check and setting/work/WBI backup review; only after all pass, run persistent install `install_zv1_lut_upstream.py` (fresh `--output` directory each run).
   - Never overwrite data files directly on already-installed bodies; recipe swaps must use `tools/flash/update_zv1_lut_bundle.py`'s controlled review chain.
2. **Wi-Fi Hardware Path**:
   - Run read-only `tools/flash/wbi.py` first; if `valid_wbi_requires_explicit_write` is returned, **only execute with `--write` under explicit owner authorization**, preserving full before/after 60 MiB WBI comparison evidence; stop immediately on unknown headers.
   - Record verbatim owner statement: `tools/wifi/confirm_scope.py --country CN --owner-statement "..."`.
   - Start `apply_session.py <dir> --owner-authorized-write` and send `review` → `apply --timeout 600` → `review` → `close` in a fresh session; stop immediately if `review` detects altered original bytes or properties.

---

### Phase 4: Activation, Driver Restoration & Owner Cold-Start Verification

1. **Waiting for Activation ≠ Success**: `installed_waiting_for_activation` and `verified_waiting_for_restart` mean persistent writes and pre-reboot verification finished—**not final success**.
2. Confirm: USB session closed (`terminal_disabled` / `safe_to_close`), USB drivers restored and verified as `USBSTOR`, and owner unplugged USB, powered off, **removed the battery for ~30 seconds**, reinserted it, and powered on.
3. **Owner Physical Verification Items (AI Must Never Infer)**:
   - **LUT**: Stock 7th Sony-aligned Custom tab (default `Mutsumi` full-color character icon, live-switchable with `Normal` tri-circle) and 4 pages (`1/4 自定义 LUT` / `2/4 屏幕色彩` / `3/4 屏幕精调` / `4/4 插件设置`, 6/6/6/1 rows, zero `< Back` rows) visible; View 32 left-belt custom `[OFF]`/`[FL]`/`[FL2]` wireframe badges and stock `[Std.+]`/`[Port.+]`/`[Ntrl]` sharp; style selection, 7 sliders, save/exit/re-enter readback, row 1–5 shortcuts, mode-conflict hint (`当前模式不可用` in `SCN`/`iAuto`/Picture Effect), and OFF guidance OK; `2/4`/`3/4` dual-step calibration, `4/4 插件设置 → 顶栏图标` live `Mutsumi / Normal` toggle & persistence, hardware `MENU` step-back, and `常用滤镜` 4-brand (26 looks) direct pick + atomic `MENU` hot-commit OK (physical LCD appearance checked synchronously); fixed-exposure/WB JPEG decodes cleanly. Record verbatim confirmation in `private/activation.json`.
   - **Wi-Fi**: Stock "Network → Wi-Fi Settings → Frequency Band" shows `2.4GHz / 5GHz`; fresh read-only `verify_session.py` session checks `menu` (`Type01 / count=5`), `properties`, `radio --query country`, `radio --query chanspec`, and `close`; owner selects 5GHz, connects smartphone, and transfers a photo successfully.

---

### Phase 5: Archival Summary & Private Delivery

Save `private/installation-summary.json` locally (all 14 required fields in [docs/ai-install.md](docs/ai-install.md) and [docs/ai-workflow.json](docs/ai-workflow.json)), recording package hashes, versions, executed commands, test scope, backup paths, readback, WBI status, driver restoration, owner confirmations, and unverified items. **Never** commit serial numbers, Wi-Fi credentials, camera backups, photos, or private logs to Git.

---

## Hard Invariants (Red Lines)

| Category | Hard Invariant / Stop Condition |
| --- | --- |
| **Firmware Lock** | `/version.txt` must equal `29114_04.2021031701`. Any mismatch stops immediately and redirects to [docs/adaptation-method.md](docs/adaptation-method.md). |
| **LUT Architecture Lock** | Must use freestanding upstream preload, plugin-owned 12 KiB menu arena, View 32, and at most 18 slots. **Never** reintroduce the historical `dlopen` preload that caused `PC=0` crashes. |
| **Wi-Fi Write Lock** | Sole menu write is `CautionConfig.so` `0xCAFB00` `15→0B`; three properties `01071C54=01` / `A5000B=02` / `A5000C=16`; model property `0x01070316` stays `54`; Mainland China (`CN`) only. |
| **Memory & Flash Restrictions** | `/tmp` is persistent FAT on ZV-1, not RAM; temporary helpers go solely into verified `tmpfs` `/tmp_network`. **Never** flash raw images across models. |
| **Windows Driver Pre-Check & Restore** | Windows hardware operations require `tools/wdi/x64/wdi-simple.exe` (with `libusb0` resources) and Administrator PowerShell 7; run `restore_camera_drivers.ps1` in `finally` after every hardware phase and verify `USBSTOR`. |
| **Fault & Timeout Handling** | On USB disconnect, timeout, or abnormal exit code, **stop writes immediately and read back state**; never auto-retry infinitely and never treat a dropped response as "uncommitted/not written." |
| **Release Audit Boundary** | Every source release must pass `uv run python tools/audit_release.py` and be packaged solely via `git archive`. Never upload firmware, photos, backups, commercial reference assets, logs, or compiled artifacts. |

---

## AI Completion Criteria (Never Misreport)

- **Offline Prep Completion**: All offline commands exit `0` and report/artifact SHA-256 hashes match strictly; explicitly state the actual QEMU build/runtime environment and unverified hardware items.
- **On-Camera Install Completion**: Persistent file & property readback match + service session closed + USB drivers restored to `USBSTOR` + owner physical cold start + owner real-function confirmation all completed.
- **Partial-State Reporting Rule**: If any item above is missing (e.g., writes finished, waiting for cold start), report the exact actual state (e.g., `installed_waiting_for_activation`) and next steps—**never say "all succeeded" or "installation complete."**
