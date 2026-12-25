**English** | [简体中文](zh-CN/setup.md)

[← Documentation Hub](README.md) · [LUT Install](install-lut.md) · [5GHz Wi-Fi](install-wifi.md) · [Recovery](recovery.md)

# Setup from Scratch: ZV-1 2.01 Only

This guide covers preparing the host build environment, unpacking your own **ZV-1 2.01** official firmware, configuring the Windows/Linux USB service channel, and building the native-loader QEMU.

---

## 0. Environment Checklist

| Check | Requirement | Notes |
| --- | --- | --- |
| **Target Model & Firmware** | First-generation Sony ZV-1, firmware `2.01` (`29114_04.2021031701`) | Does not apply to ZV-1 II / ZV-1F / ZV-E10 |
| **Storage Layout** | [Verify user area and both boot areas](install-wifi.md#storage) | Both `1864 / 4 / 4 MiB` (`ORIGINAL`) and `1888 / 2 / 2 MiB` (`ALT_1888`, emits warning as unverified on physical hardware by maintainers) may proceed once all 16 official partition starts/sizes pass. Other/mixed layouts stop. |
| **Disk Space** | At least **12 GiB** free space | The 8 raw files of a shared double backup total 3864 MiB or 3904 MiB, plus room for snapshots, workspace, and historical backups |
| **Base Tools** | Git, `uv`, Python 3.11+ | Dependencies are pinned in `uv.lock` |
| **Windows Specific** | PowerShell 7 (`pwsh`) + native Arm GNU Toolchain (no WSL), or WSL Ubuntu | Installing native `arm-none-eabi-gcc` (in `PATH` or `ZVC_ARM_TOOLCHAIN`) enables **pure-Windows execution without WSL**; LUT builds also need MinGW `gcc` for two C11 host unit tests |
| **Windows USB Tool** | `zadig-2.8.exe` or `tools/wdi/x64/wdi-simple.exe` | Official [pbatard/libwdi Releases](https://github.com/pbatard/libwdi/releases) ship only GUI `zadig-2.8.exe` (manual `libusb-win32` install); for automated scripts, compile `wdi-simple.exe` from `pbatard/libwdi` + `libusb-win32` sources |
| **Owner-Supplied Official Input** | Legally obtained ZV-1 2.01 official firmware DAT | This repository does not store or distribute official updaters or unpacked outputs |

---

## 1. Host Environment Initialization

Run the following from the repository root to fetch pinned open-source dependencies and inspect your environment (`doctor.py` reports `build_mode: "native"` or `"wsl"`):

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

- `setup_sources.py` fetches only the pinned MIT commits of **PMCA** (`tools/Sony-PMCA-RE`) and **fwtool** (`tools/fwtool`). It aborts if an existing checkout is dirty rather than overwriting local changes.

### Path A: Pure Windows Native (No WSL, Recommended for Non-WSL Users)

- **5GHz Wi-Fi only**: Install the official Windows **Arm GNU Toolchain** (`arm-none-eabi`) and add its `bin` directory to `PATH` (or set `ZVC_ARM_TOOLCHAIN`) so `arm-none-eabi-gcc` is directly callable in PowerShell.
- **Custom LUT + LCD Calibration**: In addition to **Arm GNU Toolchain**, you need a native Windows `gcc` (e.g., MSYS2 UCRT64 or WinLibs, in `PATH` or `ZVC_HOST_GCC`) to compile two pure C11 host unit tests, plus a Windows build of the matching QEMU (see Section 4).

### Path B: Linux or Windows + WSL Ubuntu

```sh
sudo apt-get update
sudo apt-get install gcc-arm-none-eabi binutils-arm-none-eabi python3 python3-pyelftools git make gcc g++ pkg-config libglib2.0-dev libpixman-1-dev zlib1g-dev libfdt-dev libmad0-dev libjpeg-dev libbz2-dev python3-venv
```

---

## 2. Unpack Official Firmware & Verify Fingerprints

Unpack your legally obtained **ZV-1 2.01** official update file:

```powershell
uv run python tools/fwtool/fwtool.py unpack -f 'D:/your-files/FirmwareData_ZV1V201.DAT' -o firmware/zv1-2.01
```

> [!WARNING]
> If the outer file is an EXE/DMG installer, extract the actual firmware DAT from your official updater first—**do not simply rename the file**. `fwtool` stops if it cannot recognize the input; never skip hash gates. No ZV-E10 firmware is needed at any step.

After unpacking, the following directories and files must exist:

```text
firmware/zv1-2.01/
  firmware.tar_unpacked/0300_partconf/partinf.conf
  firmware.tar_unpacked/0700_part_image/dev/
    nflasha3_unpacked/av-cam.bin
    nflasha3_unpacked/vmlinux.bin
    nflasha7_unpacked/version.txt
    nflasha7_unpacked/bin/busybox
    nflasha7_unpacked/lib/ (stock dynamic linker, libc, etc.)
    nflasha15_unpacked/kmod/utimer.ko
    nflasha15_unpacked/lib/viewUnified2.so
    nflasha15_unpacked/lib/CautionConfig.so
  updater.img_unpacked/bin/ud_wbi_drop.elf
```

### Mandatory Fingerprint Gate (Build Scripts Also Verify Kernel ABI & Original Bytes)

| File | Expected Value |
| --- | --- |
| `0300_partconf/partinf.conf` SHA-256 | `ef8e3fc0a1fe2ca8d2c5cb2a167e7864066810bc6f120932ff1d60b9995b9810` |
| `version.txt` | `29114_04.2021031701` |
| `av-cam.bin` SHA-256 | `48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa` |
| `viewUnified2.so` SHA-256 | `6df626f5ea17970ddd48aeca52eeb924d119b22b8ed491ee643c907b033a840e` |

---

## 3. USB Service Channel & Driver Recovery (Windows / Linux)

### ZV-1 USB Modes & PID Reference

| USB Mode | VID:PID | Description |
| --- | --- | --- |
| **Mass Storage (MSC)** | `054c:0c1a` | Set camera to this mode before connecting; stock `USBSTOR` for normal access, `libusb` driver required for service operations |
| **Sony Service Channel** | `054c:0336` | Camera may re-enumerate to this PID upon entering service mode |
| **MTP / Image Transfer** | `054c:0c1b` | MSC driver restoration cannot be verified in this mode |

> [!TIP]
> **Windows vs Linux**: Using `libusb` directly on Linux avoids Windows driver switching altogether. On Windows, close all other Sony/camera apps before connecting, ensure stable power, and **never substitute other PIDs for `0C1A` / `0336`**.

### Windows USB Driver Switching & Mandatory Recovery (Zadig Manual / `wdi-simple.exe` Scripted)

> [!IMPORTANT]
> **Prerequisite Note (Official `pbatard/libwdi` Releases Do Not Include `wdi-simple.exe`)**  
> [pbatard/libwdi Releases](https://github.com/pbatard/libwdi/releases) distribute only signed GUI tools (such as `zadig-2.8.exe`), not prebuilt CLI `wdi-simple.exe`. On Windows hardware, choose one of:
> - **Option A (No-build manual Zadig)**: Download `zadig-2.8.exe` from `pbatard/libwdi` `v1.5.0` Releases → `Options → List All Devices` → install **`libusb-win32`** for `054C:0C1A` (if the camera re-enumerates to `054C:0336` in service mode, **do not unplug**; install `libusb-win32` for `054C:0336` as well). Afterward, right-click the device in Device Manager → Uninstall device with **"Delete the driver software for this device"** checked, then replug to confirm MSC returns to `USBSTOR / usbstor.inf`.
> - **Option B (Scripted `set_camera_usb_driver.ps1` / `restore_camera_drivers.ps1`)**: Compile `examples/wdi-simple.exe` with embedded `libusb0` driver resources from `pbatard/libwdi` and `libusb-win32` sources, place it at `tools/wdi/x64/wdi-simple.exe`, and run in an **Administrator PowerShell 7**.

When using **Option B (`wdi-simple.exe`)**, verify both the binary and elevation return `True` in an **Administrator PowerShell 7** before connecting the camera:

```powershell
Test-Path tools/wdi/x64/wdi-simple.exe
([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
```

Once verified, run in **Administrator PowerShell 7**:

```powershell
New-Item -ItemType Directory -Force logs | Out-Null
pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
# Only if the tool exits with code 2 and service device 0336 appears, install 0336 and reconnect using a fresh output directory:
pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi
```

- Before the first switch, the script requires the stock MSC service to be `USBSTOR` and saves the original INF, service, and device metadata under `logs/`. Do not overwrite active recovery records; **switch the service PID only when required—never run both blindly together**.
- **After every hardware stage, run recovery inside `finally`**:

```powershell
pwsh -File scripts/restore_camera_drivers.ps1
```

Require exit code `0`, and confirm the driver returns to `USBSTOR / usbstor.inf` once the camera re-enters MSC. MSC restoration cannot be verified in MTP/transfer mode—do not report false success; ask the owner to switch back to Mass Storage to verify. Keep logs in `logs/` private.

---

## 4. Native Loader QEMU (Not Needed for Wi-Fi Only)

> [!IMPORTANT]
> **LUT installation strictly requires passing the native-loader QEMU gate**; Unicorn logic tests cannot replace it, and standard upstream QEMU lacking `cxd90045` support will not work.

Build the matching QEMU (`cxd90045`-enabled) via any of three methods (this repository does **not** publish prebuilt QEMU executables in GitHub Releases to avoid redistributing third-party GPL/LGPL runtime DLLs):

1. **Method 1: Pure Windows Build via MSYS2 UCRT64 (No WSL)**  
   Install [MSYS2](https://www.msys2.org/) (default `C:\msys64`) and run in PowerShell 7:
   ```powershell
   pwsh -File tools/build/build_qemu_windows_msys2.ps1
   ```
   This installs MSYS2 `UCRT64` dependencies (`mingw-w64-ucrt-x86_64-*`), patches and compiles QEMU, and bundles `qemu-system-arm.exe` plus its local runtime DLLs into `work/qemu-bin/` (no `--qemu-bin-dir` needed).
2. **Method 2: Build from Source on Linux or WSL**  
   `vendor/qemu/` provides the pinned upstream commit, platform patches, and board sources (GPL-2.0). Run from the repo root in **Linux or WSL**:

```sh
sh tools/build/build_qemu.sh
```

This produces `work/qemu/build/arm-softmmu/qemu-system-arm`.

3. **Method 3: Personal Cloud Build via GitHub Actions (`workflow_dispatch`, Optional)**  
   If you prefer not to install MSYS2 locally, fork this repository and manually run `.github/workflows/build-qemu.yml` (`Actions → Build CXD90045 QEMU → Run workflow`) to produce Windows x64 (`UCRT64`) and Linux x86_64 workflow artifacts for your own use, then extract to `work/qemu-bin/`.

> [!WARNING]
> **Windows vs WSL Path Boundaries**  
> - When running the Python build/test chain inside Linux/WSL, pass **Linux paths** throughout.  
> - When running Python tests on Windows, `--qemu` **must point to a Windows `.exe`** (pass `--qemu-bin-dir` if using a bare `.exe` without bundled DLLs). **Never pass a WSL ELF path to Windows Python.**
