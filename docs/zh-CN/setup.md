[English](../setup.md) | **简体中文**

[← 文档中心](README.md) · [LUT 安装](install-lut.md) · [5GHz Wi-Fi](install-wifi.md) · [故障恢复](recovery.md)

# 从零准备：只适用于 ZV-1 2.01

本指南用于准备主机编译环境、解包自备的 **ZV-1 2.01** 官方固件、配置 Windows/Linux USB 服务通道及构建原厂加载器 QEMU。

---

## 0. 环境检查清单

| 检查项 | 要求 | 说明 |
| --- | --- | --- |
| **目标机型与固件** | 第一代 Sony ZV-1，固件 `2.01`（`29114_04.2021031701`） | 不适用 ZV-1 II / ZV-1F / ZV-E10 |
| **存储规格** | [核对用户区和两个启动区](install-wifi.md#storage) | `1864 / 4 / 4 MiB`（`ORIGINAL`）与 `1888 / 2 / 2 MiB`（`ALT_1888`，输出未经维护者真机实测警告）在通过全部 16 个官方分区校验后均可继续完整安装流程。其他或混合组合停止。 |
| **磁盘空间** | 至少 **12 GiB** 可用空间 | 共用双备份的 8 个原始文件合计 3864 MiB 或 3904 MiB，另为快照、工作区和历史备份预留空间 |
| **基础软件** | Git、`uv`、Python 3.11+ | 依赖版本锁定在 `uv.lock` |
| **Windows 专用** | PowerShell 7（`pwsh`）+ 原生 Arm GNU Toolchain（免 WSL），或改用 WSL Ubuntu | 安装原生 `arm-none-eabi-gcc`（加入 `PATH` 或设 `ZVC_ARM_TOOLCHAIN`）即可**纯 Windows 免 WSL 运行**；安装 LUT 还需 MinGW `gcc` 跑两项 C11 宿主机单测 |
| **Windows USB 工具** | `zadig-2.8.exe` 或 `tools/wdi/x64/wdi-simple.exe` | 官方 [pbatard/libwdi Releases](https://github.com/pbatard/libwdi/releases) 仅发布 GUI 工具 `zadig-2.8.exe`（可手动安装 `libusb-win32`）；如需自动化脚本，需从 `pbatard/libwdi` + 开源 `libusb-win32` 源码编译 `wdi-simple.exe` |
| **自备官方输入** | 合法持有的 ZV-1 2.01 官方固件 DAT | 本仓库不代存或分发官方更新器及解包结果 |

---

## 1. 主机环境初始化

在仓库根目录执行以下命令拉取固定提交的开源依赖并检查环境（`doctor.py` 会输出 `build_mode: "native"` 或 `"wsl"`）：

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

- `setup_sources.py` 只拉取固定提交的 MIT 开源 **PMCA**（`tools/Sony-PMCA-RE`）与 **fwtool**（`tools/fwtool`）。若已有 checkout 不干净会停止，不覆盖用户修改。

### 路线 A：纯 Windows 原生（免 WSL，推荐给不想装 WSL 的用户）

- **仅安装 5GHz Wi-Fi**：只需安装官方 Windows 版 **Arm GNU Toolchain**（`arm-none-eabi`），将 `bin` 目录加入 `PATH`（或设置环境变量 `ZVC_ARM_TOOLCHAIN`），使 `arm-none-eabi-gcc` 在 PowerShell 中可直接调用即可。
- **安装自定义 LUT + 屏幕校色**：除上述 **Arm GNU Toolchain** 外，还需一个原生 Windows `gcc`（例如 MSYS2 UCRT64 或 WinLibs，加入 `PATH` 或设 `ZVC_HOST_GCC`）用于编译两项纯 C11 宿主机单元测试，以及 Windows 版匹配 QEMU（见第 4 节）。

### 路线 B：Linux 或 Windows + WSL Ubuntu

```sh
sudo apt-get update
sudo apt-get install gcc-arm-none-eabi binutils-arm-none-eabi python3 python3-pyelftools git make gcc g++ pkg-config libglib2.0-dev libpixman-1-dev zlib1g-dev libfdt-dev libmad0-dev libjpeg-dev libbz2-dev python3-venv
```

---

## 2. 自备官方固件解包与指纹核对

对合法持有的 **ZV-1 2.01** 官方更新文件执行解包：

```powershell
uv run python tools/fwtool/fwtool.py unpack -f 'D:/你的文件/FirmwareData_ZV1V201.DAT' -o firmware/zv1-2.01
```

> [!WARNING]
> 若外层是 EXE/DMG 安装包，请先从你自己的官方更新包提取实际 firmware DAT，**不要仅重命名文件**。`fwtool` 不识别输入就停止检查，禁止跳过哈希门禁。全程无需自备 ZV-E10 固件。

解包后最终必须存在以下关键目录与文件：

```text
firmware/zv1-2.01/
  firmware.tar_unpacked/0300_partconf/partinf.conf
  firmware.tar_unpacked/0700_part_image/dev/
    nflasha3_unpacked/av-cam.bin
    nflasha3_unpacked/vmlinux.bin
    nflasha7_unpacked/version.txt
    nflasha7_unpacked/bin/busybox
    nflasha7_unpacked/lib/ (原厂加载器、libc 等)
    nflasha15_unpacked/kmod/utimer.ko
    nflasha15_unpacked/lib/viewUnified2.so
    nflasha15_unpacked/lib/CautionConfig.so
  updater.img_unpacked/bin/ud_wbi_drop.elf
```

### 强制指纹门禁（构建脚本同时检查内核 ABI 与补丁原字节）

| 文件 | 必须匹配的期望值 |
| --- | --- |
| `0300_partconf/partinf.conf` SHA-256 | `ef8e3fc0a1fe2ca8d2c5cb2a167e7864066810bc6f120932ff1d60b9995b9810` |
| `version.txt` | `29114_04.2021031701` |
| `av-cam.bin` SHA-256 | `48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa` |
| `viewUnified2.so` SHA-256 | `6df626f5ea17970ddd48aeca52eeb924d119b22b8ed491ee643c907b033a840e` |

---

## 3. USB 服务通道与驱动恢复（Windows / Linux）

### ZV-1 USB 模式与 PID 对照

| USB 模式 | VID:PID | 说明 |
| --- | --- | --- |
| **海量存储（MSC）** | `054c:0c1a` | 连接电脑前相机应设为此模式；原厂 `USBSTOR` 可读信息，服务操作需匹配的 `libusb` 驱动 |
| **Sony 服务通道** | `054c:0336` | 进入服务通道后相机可能重新枚举为此 PID |
| **MTP / 传图模式** | `054c:0c1b` | 此模式下无法核对 MSC 恢复状态 |

> [!TIP]
> **Windows vs Linux**：可在 Linux 上直接使用 `libusb` 避免 Windows 驱动切换。在 Windows 下，连接前请关闭其他 Sony/相机应用，确保稳定供电，且**不要用其他 PID 替代 `0C1A` / `0336`**。

### Windows USB 驱动切换与强制恢复（Zadig 免编译 / `wdi-simple.exe` 自动脚本）

> [!IMPORTANT]
> **前置说明（官方 `pbatard/libwdi` Releases 不含 `wdi-simple.exe`）**  
> 开源 [pbatard/libwdi Releases](https://github.com/pbatard/libwdi/releases) 仅提供签名 GUI 工具（如 `zadig-2.8.exe`），不分发预编译命令行版 `wdi-simple.exe`。Windows 实机可二选一：
> - **方案 A（免编译，手动使用官方 Zadig）**：从 `pbatard/libwdi` 官方 `v1.5.0` Releases 下载 `zadig-2.8.exe` → `Options → List All Devices` → 为 `054C:0C1A` 安装 **`libusb-win32`**（若进服务模式后重枚举为 `054C:0336`，**不要拔线**，再对 `054C:0336` 安装 `libusb-win32`）。结束后在“设备管理器”右键卸载该设备并勾选**“删除此设备的驱动程序软件”**，拔插确认 MSC 恢复为 `USBSTOR / usbstor.inf`。
> - **方案 B（脚本全自动 `set_camera_usb_driver.ps1` / `restore_camera_drivers.ps1`）**：从开源 `pbatard/libwdi` 与开源 `libusb-win32` 源码自行编译含 `libusb0` 资源的 `examples/wdi-simple.exe`，放至 `tools/wdi/x64/wdi-simple.exe`（需在**管理员 PowerShell 7** 运行）。

使用**方案 B（`wdi-simple.exe`）**时，连接相机前先在**管理员 PowerShell 7** 中核对工具与权限均返回 `True`：

```powershell
Test-Path tools/wdi/x64/wdi-simple.exe
([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
```

确认就绪后，在**管理员 PowerShell 7** 中执行：

```powershell
New-Item -ItemType Directory -Force logs | Out-Null
pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
# 仅当工具退出码 2 且服务设备 0336 已出现时，再安装 0336 驱动并使用新目录重连：
pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi
```

- 首次切换前脚本要求 MSC 原服务为 `USBSTOR`，保存原 INF、服务和设备信息到 `logs/`。已有活动恢复记录时不要覆盖；**只有必要时切换服务 PID，不要盲目两条一起执行**。
- **每个硬件操作阶段结束后必须在 `finally` 中执行恢复**：

```powershell
pwsh -File scripts/restore_camera_drivers.ps1
```

要求返回退出码 `0`，并在相机返回 MSC 后确认驱动已恢复为 `USBSTOR / usbstor.inf`。MTP 或相机传图模式下无法核对 MSC，不应伪报成功；请让机主切回海量存储模式后继续核对。记录保留在 `logs/`，不公开。

---

## 4. 原厂加载器 QEMU（仅安装 Wi-Fi 不需要）

> [!IMPORTANT]
> 安装 **LUT 必须通过原厂加载器 QEMU 验证**，不能用 Unicorn 逻辑测试替代；也不能使用普通上游缺少 `cxd90045` 的 QEMU。

通过以下任一方式自行构建匹配 QEMU（带 `cxd90045`；本仓库**不在 GitHub Releases 分发预编译 QEMU 可执行文件**，避免再分发第三方 GPL/LGPL 运行时 DLL）：

1. **方式 1：纯 Windows 下通过 MSYS2 UCRT64 一键构建（免 WSL）**  
   安装 [MSYS2](https://www.msys2.org/)（默认 `C:\msys64`）后，在 PowerShell 7 运行：
   ```powershell
   pwsh -File tools/build/build_qemu_windows_msys2.ps1
   ```
   脚本会自动安装 MSYS2 `UCRT64` 依赖（`mingw-w64-ucrt-x86_64-*`）、打补丁编译并把 `qemu-system-arm.exe` 及本地运行时 DLL 收集到 `work/qemu-bin/`（无需再传 `--qemu-bin-dir`）。
2. **方式 2：Linux 或 WSL 从源码构建**  
   仓库在 `vendor/qemu/` 提供固定 QEMU 上游提交、平台补丁与修改板级源（GPL-2.0）。在 **Linux 或 WSL** 从仓库根目录执行：

```sh
sh tools/build/build_qemu.sh
```

生成 `work/qemu/build/arm-softmmu/qemu-system-arm`。

3. **方式 3：在个人 Fork 中通过 GitHub Actions 手动自建（可选）**  
   如不愿在本地安装 MSYS2，可先 Fork 本仓库，再在 GitHub 页面手动触发 `.github/workflows/build-qemu.yml`（`Actions → Build CXD90045 QEMU → Run workflow`）生成自用的 Windows x64（`UCRT64`）或 Linux x86_64 构建产物，下载解压至 `work/qemu-bin/`。

> [!WARNING]
> **Windows 与 WSL 路径边界**  
> - 在 Linux/WSL 环境执行整个 Python 构建/测试链时，路径均使用 **Linux 路径**。  
> - 在 Windows 执行 Python 测试时，`--qemu` **必须是 Windows 可执行文件（`.exe`）**，若使用未打包 DLL 的裸 `.exe` 可用 `--qemu-bin-dir` 指定其 DLL 目录。**不要把 WSL ELF 路径交给 Windows Python 直接运行。**
