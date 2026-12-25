**English** | [简体中文](zh-CN/ai-install.md)

[← Documentation Hub](README.md) · [AI Agent Spec](../AGENTS.md) · [Workflow Manifest](ai-workflow.json) · [Changelog](../CHANGELOG.md)

# ZV1-Custom AI One-Click Guided Install Playbook & Prompt Library

This page serves both **camera owners** (copy-and-paste prompts for an AI assistant) and **AI coding agents** (end-to-end gated playbook for one-click guided installation).  
Authoritative constraints are defined in [AGENTS.md](../AGENTS.md) and [ai-workflow.json](ai-workflow.json).

---

## 1. For Owners: 6 Ready-to-Copy Prompt Templates

Open a new **Claude Code / Codex / Antigravity / Cursor** session in the repository root, replace the bracketed placeholders `[...]` with your real details, and send.

### Template A: Full One-Click Install (Custom LUT + 5GHz Wi-Fi, Recommended)

```text
Please read AGENTS.md, README.md, docs/ai-workflow.json, docs/setup.md, docs/install-lut.md, docs/install-wifi.md, and docs/recovery.md to assist with installing Custom LUTs and native 5GHz Wi-Fi on my first-gen Sony ZV-1 2.01.
1. Official firmware DAT path: [e.g., D:/firmware/FirmwareData_ZV1V201.DAT]
2. Actual country/region of camera use: [e.g., CN (Mainland China)]
3. LUT selection: [default original18 / sigma4 / fuji12 / specific recipe IDs]
4. Host OS & Windows driver tool: [Windows (wdi-simple.exe placed at tools/wdi/x64/wdi-simple.exe, Admin PowerShell 7) / wdi-simple.exe not yet prepared / Linux]
5. Hardware authorization scope: [Camera connected or ready per your prompts; authorized for shared read-only double backup (preflight-second), LUT probe & RAM preflight, LUT persistent install, and Wi-Fi 1-byte + 3-property writes (no unauthorized WBI write / or authorized to invalidate valid WBI via official tool)]
6. Verbatim Wi-Fi scope confirmation: [I confirm my first-gen ZV-1 2.01 is used in Mainland China (CN) and authorize modifying CautionConfig.so 0xCAFB00 15->0B and Backup properties 01071C54=01, A5000B=02, A5000C=16, keeping model property 54 unchanged]

Complete all offline builds, native-loader QEMU checks, and Wi-Fi helper tests first; then guide me in order: shared double backup -> LUT install & cold-start verification -> Wi-Fi install & cold-start verification. Restore USB drivers after every hardware step and deliver private/installation-summary.json after my cold-start and functional checks.
```

### Template B: Custom LUT Only

```text
Please read AGENTS.md, README.md, docs/ai-workflow.json, docs/setup.md, docs/install-lut.md, and docs/recovery.md to install Custom LUTs on my first-gen Sony ZV-1 2.01.
Official firmware input path: [local path].
LUT selection: [default original18 / sigma4 / fuji12 / specific recipe IDs, max 18].
Host OS & Windows driver tool: [Windows (placed at tools/wdi/x64/wdi-simple.exe) / Linux].
Authorized hardware scope: [read-only double backup, probe, RAM entry test, persistent write of 6 /setting/zvc files and /etc/ld.so.preload; confirm separately if valid WBI exists].
Never bypass version, hash, native-loader QEMU, or readback checks; restore USB drivers after install and wait for my cold-start and JPEG verification before reporting success and writing private/installation-summary.json.
```

### Template C: Native 5GHz Wi-Fi Only

```text
Please read AGENTS.md, README.md, docs/ai-workflow.json, docs/setup.md, docs/install-wifi.md, and docs/recovery.md to unlock the native 5GHz Wi-Fi menu on my first-gen Sony ZV-1 2.01.
Official firmware input path: [local path].
Actual country/region of camera use: [CN (Mainland China)].
Host OS & Windows driver tool: [Windows (placed at tools/wdi/x64/wdi-simple.exe) / Linux].
Run offline builds first and list the exact write scope, backup, and rollback plan. Authorized hardware scope: [shared read-only double backup preflight-second and CN writes: CautionConfig.so 0xCAFB00 15->0B and properties 01071C54=01 / A5000B=02 / A5000C=16; check WBI read-only first].
Restore USB drivers after every hardware step and wait for my cold-start and 5GHz smartphone transfer confirmation before reporting success and writing private/installation-summary.json.
```

### Template D: Offline Build & Gate Verification Only (No Camera Connection)

```text
Please read AGENTS.md, README.md, docs/ai-workflow.json, and docs/setup.md.
This request authorizes offline preparation only—do NOT connect a camera, switch USB drivers, or run any hardware commands.
Official firmware input path: [local path]. Target scope: [LUT / Wi-Fi / both]. LUT selection: [default original18 / sigma4 / fuji12 / specific IDs].
Initialize dependencies, unpack and verify firmware fingerprints, run offline builds and native-loader QEMU / ARM helper tests, and report all output paths, SHA-256 hashes, actual QEMU runtime environment, and unverified hardware items.
```

### Template E: Controlled LUT Recipe Swap on Already-Installed Body

```text
Please read AGENTS.md, docs/install-lut.md, tools/flash/update_zv1_lut_bundle.py, and looks/README.md.
My camera already has LUT installed. Perform a read-only check of the current bundle, config, and 5 executable hashes first—do not reinstall or overwrite existing configs directly.
Desired new recipe IDs: [up to 18 recipe IDs].
Follow the exact validate_selection_review and validate_colour_acceptance schemas in update_zv1_lut_bundle.py to prepare a controlled data-update transaction, never fabricate color acceptance records, and show full diffs and rollback plan before confirmation.
```

### Template F: Disable LUT or Roll Back 5GHz Wi-Fi

```text
Please read AGENTS.md, docs/recovery.md, and docs/install-wifi.md Section 6.
I need to [disable LUT on next boot (disable_lut.py) / roll back 5GHz Wi-Fi changes (rollback)] on my first-gen ZV-1 2.01.
Host OS & Windows driver tool: [Windows (placed at tools/wdi/x64/wdi-simple.exe) / Linux].
Perform read-only inspection of current camera files, properties, original backups, and session logs first without overwriting or repeating writes; once state is confirmed and I authorize, run minimal readback-verified recovery, restore USB drivers, and guide me through cold-start verification.
```

---

## 2. For AI Agents: Phase 0 One-Shot Intake Table

Upon receiving an installation request, scan the owner's initial message and **ask for all missing items in a single consolidated message**:

| Field | Required When | Validation / Default |
| --- | --- | --- |
| **Target Goal** | Always | `LUT` / `5GHz Wi-Fi` / `both` / `offline only` / `swap LUT` / `disable or rollback` |
| **Official Firmware DAT Path** | `firmware/zv1-2.01` missing | Must be ZV-1 2.01 official firmware (not a renamed EXE/DMG) |
| **Actual Country/Region** | Wi-Fi selected | Currently **`CN` only**; never infer from host timezone |
| **LUT Recipe List** | LUT install or swap | Defaults to `original18` in `looks/builtin/catalog.json` (18 looks, with `sigma4` / `fuji12` for in-camera switching); custom 1–18 IDs; `limited_not_default` requires informing owner of limitations and `--include-limited` |
| **Host OS & External Tools** | Always confirm | Windows (PowerShell 7 + native Arm toolchain / MinGW `gcc` without WSL, or WSL Ubuntu; `tools/wdi/x64/wdi-simple.exe` for hardware) or Linux; matching `cxd90045` QEMU path (`work/qemu-bin/qemu-system-arm.exe` or WSL/Linux build) |
| **Hardware Authorization & Statement** | Hardware steps included | Explicit authorization for read-only backup / RAM preflight / persistent write / valid WBI write; verbatim owner authorization statement for Wi-Fi `confirm_scope.py` |

---

## 3. For AI Agents: End-to-End One-Click Playbook

> [!IMPORTANT]
> **Windows vs WSL Path Boundaries**  
> When running `tools/qemu/test_zv1_lut_loader_qemu.py` on Windows, `--qemu` **must be a Windows `.exe`** (with `--qemu-bin-dir` if needed). If you compiled a Linux ELF `work/qemu/build/arm-softmmu/qemu-system-arm` via `sh tools/build/build_qemu.sh` in WSL, run the Python test chain inside WSL using Linux paths—**never pass a WSL ELF to Windows Python**.

### Stage 1: 100% Offline Build & Gates

```powershell
# 1. Host check & pinned upstream MIT tools
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py

# 2. Unpack official firmware DAT & check fingerprints (see docs/setup.md)
uv run python tools/fwtool/fwtool.py unpack -f "<firmware_dat_path>" -o firmware/zv1-2.01
```

- **LUT Offline Gates** (when installing LUT or both):
  ```powershell
  uv run python tools/build/pack_builtin.py
  uv run python tools/build/pack_catalog.py --pack original18
  uv run python tools/build/build_all_lut.py
  ```
  Then run native-loader QEMU checks and review (Linux/WSL example):
  ```sh
  uv run python tools/qemu/test_lcd_service_qemu.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
  uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
  uv run python tools/qemu/test_lcd_network_suspend.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
  uv run python tools/build/review_lut.py
  ```
  **Assertions**: `status == "native_loader_qemu_passed"` in `result.json`, all 9 markers `true`, `qemu_exit_code == 0`, and `install-review.json` hashes match `prebuilt/`.

- **Wi-Fi Offline Gates** (when installing Wi-Fi, both, or preparing shared backup):
  ```powershell
  uv run python tools/build/build_wifi.py
  ```
  **Assertions**: exit code `0` (259 menu cases, 4 band gates, 16 ARM helper tests, 6 transaction tests passed), and `helper_emulation_passed == true` in `build_out/wifi/candidate.json`.

> If the user has not authorized hardware operations, **stop here and report offline results**.

---

### Stage 2: Shared Read-Only Double Backup (`preflight-second`)

> [!NOTE]
> **Critical Prerequisite for Combined LUT + Wi-Fi**: This stage must run while Wi-Fi is still stock (`54 / 00 / 09 / 09`); afterward proceed **Stage 3A (LUT + Cold Start #1) → Stage 3B (Wi-Fi + Cold Start #2)**.

1. **Connection Prep & Windows USB Driver Pre-Check / Switch**:
   - **Mandatory Windows Pre-Check** (**do not connect camera or switch drivers until both pass**):
     ```powershell
     Test-Path tools/wdi/x64/wdi-simple.exe
     ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
     ```
     If either is `False`, stop immediately and guide the owner to choose one:
     - **Scripted switching**: Official `pbatard/libwdi` Releases do not ship prebuilt `wdi-simple.exe`; compile `examples/wdi-simple.exe` with `libusb0` resources from [pbatard/libwdi](https://github.com/pbatard/libwdi) + `libusb-win32`, place at `tools/wdi/x64/wdi-simple.exe`, and reopen PowerShell 7 as **Administrator**;
     - **No-build manual switch**: Download signed `zadig-2.8.exe` from `pbatard/libwdi/releases` to manually install `libusb-win32` for `054C:0C1A` (and `054C:0336` if needed), uninstalling via Device Manager afterward back to `USBSTOR / usbstor.inf` (or use Linux native `libusb`).
   - Once ready, ensure stable power, set camera USB mode to **Mass Storage (MSC)**, and connect.
   - Windows Administrator PowerShell 7:
     ```powershell
     New-Item -ItemType Directory -Force logs | Out-Null
     pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
     ```
2. **Start Single Session (Terminal A / Background) & Wait for Ready**:
   ```powershell
   uv run python tools/wifi/preflight.py preflight-second
   ```
   - **Handling Exit Code `2`**: If the first run switches the camera from MSC (`0C1A`) to service mode (`0336`) and exits with code `2`, install the `0336` driver and retry cleanly (note: the directory holding the final complete backup **must** be `build_out/wifi/preflight-second`; preserve or relocate any partial dir first):
     ```powershell
     pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi
     ```
   - Poll `build_out/wifi/preflight-second/state.json` until `"state": "ready"`.
3. **Terminal B Sequential Atomic Requests (Never Concurrent)**:
   ```powershell
   uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect
   uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots
   uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200
   uv run python tools/wifi/request.py build_out/wifi/preflight-second close
   ```
   - `backup` takes a long time; poll `build_out/wifi/preflight-second/progress.json` only—**never resend the request**.
   - After `close`, confirm `state == "closed"`, `terminal_disabled == true`, and `service_returned == true`.
4. **Review Double-Snapshot Diff & Restore Drivers**:
   ```powershell
   uv run python tools/wifi/review_backups.py
   pwsh -File scripts/restore_camera_drivers.ps1
   ```
   **Assertions**: `no_unexplained_differences == true`, `all_other_partitions_byte_identical == true`, `only_changed_file` is `null` or `"/setting/.etools"`; Windows driver restored and verified as `USBSTOR / usbstor.inf`.

---

> [!IMPORTANT]
> Check `storage_profile` returned by `inspect`. Both `ORIGINAL` (`1864 / 4 / 4 MiB`) and `ALT_1888` (`1888 / 2 / 2 MiB`) may proceed through the full authorized workflow once all 16 official 2.01 partition starts/sizes, double-backup, and identity gates pass. When `ALT_1888` is detected, clearly relay the `storage_warning` to the owner (verified offline and in a Sony ZV-1 2.01 kernel + `emmc.ko` QEMU VM, not yet hardware-verified by maintainers; keep stable power and full double backups). Stop immediately on any unknown layout or mismatch, preserve legacy backups lacking geometry/identity evidence, and re-capture via a fresh session; see [Storage Layout](install-wifi.md#storage).

### Stage 3A: LUT Probe → RAM Preflight → Persistent Install → Cold Start #1

> [!WARNING]
> If re-entering service mode after `restore_camera_drivers.ps1`, switch `0C1A`/`0336` only as needed and run `restore_camera_drivers.ps1` again in `finally`.

```powershell
# 1. Read-only probe (checks original bytes, LIRO=0x635c6000, and /tmp_network tmpfs)
uv run python tools/flash/probe_zv1_lut.py --pmca-root tools/Sony-PMCA-RE --research-root . --gate-module build_out/zv1-lut/zv1_lut_probe.ko --output private/lut-probe-01

# 2. RAM entry test & remaining partition backups (--preflight-only; writes no startup entry)
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --live-snapshots build_out/wifi/preflight-second --output private/lut-preflight-01 --preflight-only

# 3. Persistent write (use a fresh output directory)
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --backup-evidence private/lut-preflight-01 --output private/lut-install-01

# 4. Mandatory USB driver restore
pwsh -File scripts/restore_camera_drivers.ps1
```

**Assertions & Cold-Start #1 Verification**:
- `private/lut-install-01/result.json` must report `status == "installed_waiting_for_activation"`, `persistent_install_completed == true`, and `terminal_disabled == true`.
- Guide owner: unplug USB → power off until access lamp is out → **remove battery ~30 seconds** → reinsert and power on.
- Owner confirms: 7th Sony-aligned Custom tab icon (default `Mutsumi`, live-switchable with `Normal`) & 4 pages (`1/4 自定义 LUT` / `2/4 屏幕色彩` / `3/4 屏幕精调` / `4/4 插件设置`) and OFF guidance; View 32 custom wireframe badges, style picker & 7 parameters, save/exit/readback & row shortcuts; `2/4`/`3/4` dual-step calibration, `4/4 插件设置 → 顶栏图标` live toggle & persistence, hardware `MENU` step-back, and `常用滤镜` 4-brand slot swap commit; fixed-exposure/WB JPEG decode OK. Record verbatim owner confirmation in `private/activation.json`.

---

### Stage 3B: 5GHz Wi-Fi WBI Gate → Write → Cold Start #2 & Live Verification

```powershell
# 1. Read-only WBI check
uv run python tools/flash/wbi.py --output private/wbi-status-01
# Run ONLY if valid_wbi_requires_explicit_write is returned AND owner explicitly authorizes:
# uv run python tools/flash/wbi.py --output private/wbi-invalidate-01 --write

# 2. Record verbatim owner authorization (never copy historical examples)
uv run python tools/wifi/confirm_scope.py --country CN --owner-statement "<exact owner authorization>"
```

Terminal A starts the write session (wait for `ready` before Terminal B):

```powershell
uv run python tools/wifi/apply_session.py install-01 --owner-authorized-write
```

Terminal B sends sequentially (`review` → `apply` → `review` → `close`):

```powershell
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 apply --timeout 600
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 close
```

Restore USB drivers and ask the owner to perform **Cold Start #2** (unplug, power off, wait for lamp out, remove battery ~30s, boot):

```powershell
pwsh -File scripts/restore_camera_drivers.ps1
```

After cold start, open a fresh read-only verification session (Terminal A `verify_session.py verify-01`; once `ready`, Terminal B queries & closes):

```powershell
uv run python tools/wifi/verify_session.py verify-01
# In Terminal B (once ready):
uv run python tools/wifi/request.py build_out/wifi/verify-01 menu
uv run python tools/wifi/request.py build_out/wifi/verify-01 properties
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query country
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query chanspec
uv run python tools/wifi/request.py build_out/wifi/verify-01 close
# Restore drivers afterward:
pwsh -File scripts/restore_camera_drivers.ps1
```

**Assertions & Owner Verification**: `menu` returns `Type01 / count=5`, `properties` match `54 / 01 / 02 / 16`; owner confirms selecting 5GHz on camera, smartphone connection, and photo transfer succeed.

---

## 4. For AI Agents: Mandatory Immediate-Stop Red Lines

| Trigger Condition | Immediate Action | Reference |
| --- | --- | --- |
| `/version.txt` != `29114_04.2021031701` | Stop all writes immediately; redirect to adaptation research | [adaptation-method.md](adaptation-method.md) |
| Missing `tools/wdi/x64/wdi-simple.exe` or non-Admin PowerShell 7 on Windows | Do not connect camera; guide owner to prepare tool & elevated PowerShell 7 | [setup.md](setup.md) |
| Attempting to read `/proc` or `/sys` via Sony FileControl, or `cat` eMMC `ext_csd` | Strictly forbidden (prevents camera-side `Serialize/abort` or mutating helper) | [recovery.md](recovery.md) |
| Firmware, library, patch, or `install-review.json` SHA-256 mismatch | Stop build/install; never hand-edit passed flags | [setup.md](setup.md) |
| Any QEMU loader marker fails or Unicorn substituted | Block all hardware write stages | [install-lut.md](install-lut.md) |
| Double backup differs outside `/.etools` or B0/B1/WBI mismatch | Stop install; preserve snapshots for manual inspection | [recovery.md](recovery.md) |
| USB disconnect, request timeout, or abnormal exit code | **Never auto-retry**; read back device & transaction state and restore drivers | [recovery.md](recovery.md) |
| Unknown WBI header or valid WBI without explicit write authorization | Stop writes; ask owner for explicit authorization scope | [install-wifi.md](install-wifi.md) |

---

## 5. Standard Deliverable Template: `private/installation-summary.json`

Upon finishing (whether offline-only or full hardware verification), write `private/installation-summary.json` locally (never commit to Git), **containing all 14 required fields**:

```json
{
  "model": "ZV-1",
  "version": "29114_04.2021031701",
  "requested_features": ["lut", "wifi_5ghz"],
  "package_sha256": {
    "looks_bundle": "<private/looks.bin SHA-256>",
    "caution_config_patched": "34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f"
  },
  "offline_tests": {
    "lut_arm_and_ui": "passed",
    "lut_native_loader_qemu": "native_loader_qemu_passed (9/9 markers, environment: ...)",
    "wifi_offline_suite": "passed (259 menu, 4 gate, 16 arm helper, 6 transaction)"
  },
  "backup_paths": {
    "shared_preflight": "build_out/wifi/preflight-second",
    "lut_preflight": "private/lut-preflight-01"
  },
  "backup_comparison": {
    "no_unexplained_differences": true,
    "only_changed_file": "/setting/.etools",
    "all_other_partitions_byte_identical": true
  },
  "persistent_write_result": {
    "lut": "installed_waiting_for_activation -> activated",
    "wifi": "verified_waiting_for_restart -> verified"
  },
  "wbi_result": "already_invalid",
  "terminal_closed": true,
  "driver_restored": {
    "restored": true,
    "verified_msc_driver": "USBSTOR / usbstor.inf"
  },
  "owner_cold_start_confirmation": "<verbatim owner cold-start confirmation or pending>",
  "owner_function_confirmation": {
    "lut_menu_and_jpeg": "<owner result or pending>",
    "wifi_5ghz_phone_transfer": "<owner result or pending>"
  },
  "unverified_items": [
    "video_recording_with_lut",
    "wifi_throughput_and_router_association",
    "long_term_stability",
    "sd_card_import_popup_not_ported"
  ]
}
```
