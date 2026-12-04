[← 文档中心](README.md) · [LUT 安装](install-lut.md) · [5GHz Wi-Fi](install-wifi.md) · [故障恢复](recovery.md)

# 从零准备：只适用于 ZV-1 2.01

本指南用于准备主机编译环境、解包自备的 **ZV-1 2.01** 官方固件、配置 Windows/Linux USB 服务通道及构建原厂加载器 QEMU。

---

## 0. 环境检查清单

| 检查项 | 要求 | 说明 |
| --- | --- | --- |
| **目标机型与固件** | 第一代 Sony ZV-1，固件 `2.01`（`29114_04.2021031701`） | 不适用 ZV-1 II / ZV-1F / ZV-E10 |
| **磁盘空间** | 至少 **12 GiB** 可用空间 | 两份完整用户区备份约 3.91 GB，另有 B0/B1/WBI/工作/设置分区备份，需另留余量 |
| **基础软件** | Git、`uv`、Python 3.11+ | 依赖版本锁定在 `uv.lock` |
| **Windows 专用** | PowerShell 7（`pwsh`）+ WSL Ubuntu | Windows 没有原生 `arm-none-eabi-gcc` 时，构建脚本自动经 WSL 调用 |
| **Windows USB 工具** | `tools/wdi/x64/wdi-simple.exe` | 需从开源 libwdi 项目自行构建/取得；不在本仓库分发 |
| **自备官方输入** | 合法持有的 ZV-1 2.01 官方固件 DAT | 本仓库不代存或分发官方更新器及解包结果 |

---

## 1. 主机环境初始化

在仓库根目录执行以下命令拉取固定提交的开源依赖并检查环境：

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

- `setup_sources.py` 只拉取固定提交的 MIT 开源 **PMCA**（`tools/Sony-PMCA-RE`）与 **fwtool**（`tools/fwtool`）。若已有 checkout 不干净会停止，不覆盖用户修改。
- **WSL Ubuntu 构建依赖**（Windows 编译 ARM 代码或 Linux/WSL 编译 QEMU 时安装）：

```sh
sudo apt-get update
sudo apt-get install gcc-arm-none-eabi binutils-arm-none-eabi python3 python3-pyelftools git make gcc g++ pkg-config libglib2.0-dev libpixman-1-dev zlib1g-dev libfdt-dev python3-venv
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

### Windows 自动驱动切换与强制恢复

> [!IMPORTANT]
> **Windows 实机安装必装前置工具：`wdi-simple.exe`**  
> `scripts/set_camera_usb_driver.ps1` 会调用 `tools/wdi/x64/wdi-simple.exe --type 1` 为相机安装 `libusb0` 服务驱动。该工具属于通用开源主机工具（不在本仓库分发），Windows 用户可从开源 [pbatard/libwdi](https://github.com/pbatard/libwdi) 官方发布的 `x64.zip` 解压或源码构建含 `libusb0` 资源的 `wdi-simple.exe`，放置到 `tools/wdi/x64/wdi-simple.exe`。

在连接相机前，先在**管理员 PowerShell 7** 中核对工具与权限均返回 `True`：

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

仓库在 `vendor/qemu/` 提供固定 QEMU 上游提交、平台补丁与修改板级源（GPL-2.0）。在 **Linux 或 WSL** 从仓库根目录执行：

```sh
sh tools/build/build_qemu.sh
```

生成 `work/qemu/build/arm-softmmu/qemu-system-arm`。该首次全量 QEMU 构建流程需按主机环境解决旧版 QEMU 编译依赖（本次整理验证使用已有匹配 Windows QEMU，未声称在新主机完成此全量编译）；也可将自行构建的匹配可执行文件路径直接传给加载器测试。

> [!WARNING]
> **Windows 与 WSL 路径边界**  
> - 在 Linux/WSL 环境执行整个 Python 构建/测试链时，路径均使用 **Linux 路径**。  
> - 在 Windows 执行 Python 测试时，`--qemu` **必须是 Windows 可执行文件（`.exe`）**，可用 `--qemu-bin-dir` 指定其 DLL 目录。**不要把 WSL ELF 路径交给 Windows Python 直接运行。**
