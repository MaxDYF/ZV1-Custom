---
name: zv1-oneclick-install
description: Guided one-click installation, offline gate verification, shared backup, safe install ordering, USB driver recovery, and summary reporting for first-gen Sony ZV-1 (firmware 2.01 / 29114_04.2021031701) Custom LUT and 5GHz Wi-Fi. Use whenever the user asks to install, prepare, verify, update, or roll back LUT or 5GHz Wi-Fi on a Sony ZV-1.
---

# ZV1-Custom One-Click Guided Install Skill (Custom LUT & 5GHz Wi-Fi)

This skill guides an AI agent safely, completely, and traceably through offline builds and on-camera guided installation for the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**.  
Authoritative rules and full details reside in [AGENTS.md](../../../AGENTS.md), [docs/ai-workflow.json](../../../docs/ai-workflow.json), and [docs/ai-install.md](../../../docs/ai-install.md).

---

## Step 1: Phase 0 One-Shot Intake

If the user's first message omits any critical detail, **collect all missing items in a single reply** (never re-confirm already-provided scope):

1. **Target Goal**: LUT only / 5GHz Wi-Fi only / both / offline prep only / controlled LUT update / disable or rollback.
2. **Official Firmware Path**: Local path to `FirmwareData_ZV1V201.DAT` (required if not yet unpacked).
3. **Actual Operating Country/Region (required for Wi-Fi)**: Explicit country code (`CN` only; never infer from host timezone).
4. **LUT Selection (required for LUT)**: Defaults to `original18` (Original 18, with `sigma4` / `fuji12` also built in for in-camera swap), or 1–18 specified recipe IDs (see [looks/README.md](../../../looks/README.md) and [docs/menu-development.md](../../../docs/menu-development.md); warn explicitly on `limited_not_default` limitations and require owner confirmation for `--include-limited`).
5. **Host Platform & External Tools**: Windows (PowerShell 7 + native Arm toolchain / MinGW `gcc` without WSL, or WSL Ubuntu; live hardware requires `tools/wdi/x64/wdi-simple.exe`) or Linux; plus path to `cxd90045`-enabled QEMU (`work/qemu-bin/qemu-system-arm.exe` or WSL/Linux build).
6. **Hardware Authorization Scope**: Whether authorized to connect camera for read-only double backup, RAM preflight, persistent install, and (if WBI is valid) WBI invalidation write; if Wi-Fi, obtain the owner's verbatim scope statement for `confirm_scope.py`.

---

## Step 2: Phase 1 100% Offline Build & Gates

When hardware operations are unauthorized, stop after this step and deliver the offline report.

1. **Host & Dependencies**:
   ```powershell
   uv sync --locked
   uv run python tools/setup_sources.py
   uv run python tools/doctor.py
   ```
   Verify disk space ≥ 12 GiB (plus headroom for double backups), Python 3.11+, and working ARM toolchain.
2. **Unpack Official Firmware (if not yet unpacked)**:
   ```powershell
   uv run python tools/fwtool/fwtool.py unpack -f "<firmware_dat_path>" -o firmware/zv1-2.01
   ```
   Verify `/version.txt`, `av-cam.bin`, and `viewUnified2.so` SHA-256 against [docs/setup.md](../../../docs/setup.md).
3. **LUT Offline Chain** (if LUT selected):
   ```powershell
   uv run python tools/build/pack_builtin.py
   uv run python tools/build/pack_catalog.py --pack original18
   uv run python tools/build/build_all_lut.py
   ```
   Then run mixed-catalog hot-load and native-loader QEMU verification (entrypoints invoke `test_zv1_lut_loader_qemu.py` rather than replacing it) plus review:
   - **Linux / WSL**:
     ```sh
     uv run python tools/qemu/test_lcd_service_qemu.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
     uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
     uv run python tools/qemu/test_lcd_network_suspend.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
     uv run python tools/build/review_lut.py
     ```
   - **Windows**: `--qemu` must point to a Windows `qemu-system-arm.exe` (e.g., `work/qemu-bin/qemu-system-arm.exe` built via `tools/build/build_qemu_windows_msys2.ps1` needs no `--qemu-bin-dir`; bare `.exe` requires `--qemu-bin-dir`). **Never pass a WSL ELF to Windows Python.**
   Confirm `qemu_arm_mixed_catalog_passed`, `native_loader_qemu_passed`, all 9 markers `true`, `lcd_process_lifecycle_passed`, `lcd_native_network_suspend_passed` (20 cycles each OFF/ON), matching source/boot/preload hashes, and matching `install-review.json` hashes. Process fault injection, network unmount regression, and native UI emulation do not equal full hardware power/ISP stability acceptance.
4. **Wi-Fi Offline Chain** (if Wi-Fi selected, or for shared LUT double-backup preflight):
   ```powershell
   uv run python tools/build/build_wifi.py
   ```
   Confirm all 259 menu cases, 4 band gate cases, 16 ARM helper tests, and 6 transaction tests pass.

---

## Step 3: Phase 2 Shared Double Backup & USB Session Protocol

1. **Windows Driver Pre-Check & Switching (Only When Needed)**:
   - First confirm `tools/wdi/x64/wdi-simple.exe` (open-source `libwdi` with `libusb0` resources) and Administrator PowerShell 7:
     ```powershell
     Test-Path tools/wdi/x64/wdi-simple.exe
     ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
     ```
     If either is `False`, **stop before connecting the camera** and guide the owner to prepare `wdi-simple.exe` and an elevated PowerShell 7 (or switch to Linux `libusb`).
   - Set camera to **Mass Storage (MSC)** and connect with stable power.
   - Administrator PowerShell 7:
     ```powershell
     New-Item -ItemType Directory -Force logs | Out-Null
     pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
     ```
   - If the session tool returns **exit code `2`** after switching the camera to service mode (`054c:0336`): run `pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi`, then retry with a **fresh directory** (the final completed backup directory **must** be named `preflight-second` for downstream installers).
2. **Two-Terminal / Background Session Execution (Never Run Two USB Agents Concurrently)**:
   - Session host: `uv run python tools/wifi/preflight.py preflight-second`
   - Poll `build_out/wifi/preflight-second/state.json` until `"state": "ready"`
   - Request client sequentially (wait for each return before sending the next):
     1. `uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect`
     2. `uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots`
     3. `uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200` (monitor `progress.json` only—**never resend**)
     4. `uv run python tools/wifi/request.py build_out/wifi/preflight-second close`
   - Verify `state == "closed"`, `terminal_disabled == true`, and `service_returned == true`.
   - Review double-snapshot diffs: `uv run python tools/wifi/review_backups.py` (only `/setting/.etools` may differ; B0/B1/WBI must be byte-identical).
3. **Mandatory `finally` Driver Restore**: `pwsh -File scripts/restore_camera_drivers.ps1`, and confirm `USBSTOR / usbstor.inf` after returning to MSC.

---

**Verify storage profile before proceeding.** Both `ORIGINAL` (`1864 / 4 / 4 MiB`) and `ALT_1888` (`1888 / 2 / 2 MiB`) may continue through the full authorized workflow once all 16 partition starts/sizes, double-backup, and identity gates pass. For `ALT_1888`, explicitly warn the owner (`storage_warning`) that this eMMC variant has been verified offline and in a Sony ZV-1 2.01 kernel + `emmc.ko` QEMU VM but not yet on physical hardware by maintainers (ensure stable power and keep full double backups). Stop immediately on unknown or mismatched layouts. See the [shared backup guide](../../../docs/install-wifi.md#storage).

## Step 4: Phase 3–5 Install, Cold-Start Verification & Delivery

1. **Combined LUT + Wi-Fi Order**: Complete **LUT install + Cold-Start #1 verification** first, then **Wi-Fi install + Cold-Start #2 verification**. See [docs/ai-install.md](../../../docs/ai-install.md), [docs/install-lut.md](../../../docs/install-lut.md), and [docs/install-wifi.md](../../../docs/install-wifi.md) for all commands.
2. **Faults / Timeouts**: Stop automatic retries immediately, read back camera/transaction state first, and follow [docs/recovery.md](../../../docs/recovery.md).
3. **Honest Reporting & Delivery**: Neither `installed_waiting_for_activation` nor `verified_waiting_for_restart` is final success; close services, restore drivers, have the owner cold-start by removing the battery for ~30s and confirm live functionality, then write the complete `private/installation-summary.json`.
