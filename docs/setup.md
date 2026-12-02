# 从零准备：只适用于 ZV-1 2.01

## 1. 主机

安装 Git、uv、Python 3.11+；Windows 使用 PowerShell 7。源码构建使用 GNU Arm Embedded 工具链；Windows 没有原生 `arm-none-eabi-gcc` 时自动调用 WSL。准备至少 12 GiB 空闲空间，做完整双备份时另留余量。两份用户区共约 3.91 GB，另有 B0/B1/WBI/工作/设置分区备份。

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

`setup_sources.py` 只取固定提交的 MIT 开源 PMCA 与 fwtool。已有 checkout 不干净时会停止，不覆盖用户修改。软件依赖版本在 uv.lock。

WSL Ubuntu 中安装构建依赖：

```sh
sudo apt-get update
sudo apt-get install gcc-arm-none-eabi binutils-arm-none-eabi python3 python3-pyelftools git make gcc g++ pkg-config libglib2.0-dev libpixman-1-dev zlib1g-dev libfdt-dev python3-venv
```

## 2. 自备官方输入

自行取得合法持有的 **ZV-1 2.01** 官方更新文件。本仓库不代存/分发官方更新器或解包结果。对官方更新文件执行：

```powershell
uv run python tools/fwtool/fwtool.py unpack -f 'D:/你的文件/FirmwareData_ZV1V201.DAT' -o firmware/zv1-2.01
```

若外层是 EXE/DMG，先从自己的官方更新包提取实际 firmware DAT；不要仅重命名文件。fwtool 不识别输入就停止检查，不能跳过哈希门禁。

最终必须存在：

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

版本字符串必须为 `29114_04.2021031701`。av-cam SHA 为 `48db9510ba1ae2e21b68b2db932755de1e6b83c47f6be084e18eddacd85912aa`；viewUnified2 SHA 为 `6df626f5ea17970ddd48aeca52eeb924d119b22b8ed491ee643c907b033a840e`。脚本还检查内核 ABI 和补丁原字节。无需自备 ZV-E10 固件。

## 3. Windows USB 服务通道与恢复

先关闭其他相机应用，机身用海量存储模式连接，保证稳定供电。普通 MSC 是 `054c:0c1a`；进入 Sony 服务通道可能重新枚举为 `054c:0336`。原厂 USBSTOR 可读信息，但服务操作需要匹配的 libusb 驱动。

自动驱动脚本依赖开源 libwdi 的 `wdi-simple.exe`（带 libusb0 驱动资源）。从 libwdi 项目自行构建/取得后放在 `tools/wdi/x64/wdi-simple.exe`；这是通用开源主机工具，不是 Sony 固件，不在本仓库分发。可在 Linux 上使用 libusb 避免 Windows 驱动切换。不要以别的 PID 替代。

管理员 PowerShell 7 中：

```powershell
New-Item -ItemType Directory -Force logs | Out-Null
pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
# 若工具退出码 2 且服务设备 0336 已出现，再安装其驱动；使用新的输出目录重连
pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi
```

首次切换前脚本要求 MSC 原服务为 USBSTOR，保存原 INF、服务和设备信息。已经有活动恢复记录时不要覆盖。只有必要时切换服务 PID，不要盲目两条一起执行。

每个硬件操作阶段必须在 finally 中执行：

```powershell
pwsh -File scripts/restore_camera_drivers.ps1
```

要求返回 0，并在相机返回 MSC 后确认 `USBSTOR / usbstor.inf`。MTP 或相机传图模式下无法核对 MSC，不应伪报成功；让机主切回海量存储后继续核对。记录保留在 logs，不公开。

## 4. 原厂加载器 QEMU

只安装 Wi-Fi 不需要 QEMU。安装 LUT 必须通过原厂加载器验证，不能用 Unicorn 逻辑测试替代。

源码提供固定 QEMU 上游提交、平台补丁与修改板级源，许可证为 GPL。在 Linux/WSL 从仓库根目录执行：

```sh
sh tools/build/build_qemu.sh
```

生成 `work/qemu/build/arm-softmmu/qemu-system-arm`。该首次全量 QEMU 构建流程需按主机环境解决旧版 QEMU 编译依赖；本次整理验证使用已有匹配 Windows QEMU，未声称在新主机完成此全量编译。可将已自行构建的匹配可执行文件路径传给加载器测试。不能使用普通上游缺少 cxd90045 的 QEMU。

在 Linux/WSL 环境执行整个 Python 构建/测试链时，路径均使用 Linux 路径。在 Windows 执行时 `--qemu` 必须是 Windows 可执行文件；`--qemu-bin-dir` 可指定其 DLL 目录。不要把 WSL ELF 路径交给 Windows Python 直接运行。
