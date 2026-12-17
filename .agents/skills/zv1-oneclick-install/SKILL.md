---
name: zv1-oneclick-install
description: Guided one-click installation, offline gate verification, shared backup, safe install ordering, USB driver recovery, and summary reporting for first-gen Sony ZV-1 (firmware 2.01 / 29114_04.2021031701) Custom LUT and 5GHz Wi-Fi. Use whenever the user asks to install, prepare, verify, update, or roll back LUT or 5GHz Wi-Fi on a Sony ZV-1.
---

# ZV1-Custom 一键引导安装技能（Custom LUT & 5GHz Wi-Fi）

本技能指导 AI 代理安全、完整、可回溯地协助机主完成第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）** 的离线构建与真机引导安装。  
权威规则与完整细节见 [AGENTS.md](../../../AGENTS.md)、[docs/ai-workflow.json](../../../docs/ai-workflow.json) 与 [docs/ai-install.md](../../../docs/ai-install.md)。

---

## 第一步：Phase 0 一次问清（One-Shot Intake）

若用户首条消息缺少关键信息，**用一条回复一次性收集全部缺失项**（已提供的不再重复确认）：

1. **安装目标**：仅 LUT / 仅 5GHz Wi-Fi / 两者都装 / 仅离线准备 / 受控更新 LUT / 停用或回退。
2. **自备官方固件路径**：本地 `FirmwareData_ZV1V201.DAT` 路径（未解包时必填）。
3. **实际使用地（装 Wi-Fi 必填）**：明确国家/地区代码（仅支持 `CN`，禁止用主机时区推定）。
4. **LUT 清单（装 LUT 必填）**：默认 `original18`（原项目 18 款，同时内置 `sigma4` / `fuji12` 供机内切换），或指定 1–18 个配方 ID（参考 [looks/README.md](../../../looks/README.md) 与 [docs/menu-development.md](../../../docs/menu-development.md)；选择 `limited_not_default` 前须告知其已知限制并由机主确认 `--include-limited`）。
5. **主机平台与外部工具**：Windows（PowerShell 7 + 原生 Arm 工具链/MinGW `gcc` 免 WSL，或 WSL Ubuntu；实机须备 `tools/wdi/x64/wdi-simple.exe`）或 Linux；以及匹配 `cxd90045` 的 QEMU 路径（`work/qemu-bin/qemu-system-arm.exe` 或 WSL/Linux 构建产物）。
6. **硬件授权范围**：是否授权连接相机执行只读双备份、RAM 预检、持久安装及（若 WBI 有效）WBI 失效写入；若装 Wi-Fi，需获取机主确认写入范围的原文用于 `confirm_scope.py`。

---

## 第二步：Phase 1 100% 离线构建与门禁

未授权硬件操作时，本步结束后即停止并交付离线报告。

1. **主机与依赖**：
   ```powershell
   uv sync --locked
   uv run python tools/setup_sources.py
   uv run python tools/doctor.py
   ```
   确认磁盘空间 ≥ 12 GiB（含真机双备份需另留余量）、Python 3.11+、ARM 工具链可用。
2. **解包官方固件（若尚未解包）**：
   ```powershell
   uv run python tools/fwtool/fwtool.py unpack -f "<固件DAT路径>" -o firmware/zv1-2.01
   ```
   核对 [docs/setup.md](../../../docs/setup.md) 中的 `/version.txt`、`av-cam.bin`、`viewUnified2.so` SHA-256。
3. **LUT 离线链**（如需 LUT）：
   ```powershell
   uv run python tools/build/pack_builtin.py
   uv run python tools/build/pack_catalog.py --pack original18
   uv run python tools/build/build_all_lut.py
   ```
   然后运行混搭热加载与原厂加载器 QEMU 验证（入口会调用原 `test_zv1_lut_loader_qemu.py`，不会替代它）及审核：
   - **Linux / WSL**：
     ```sh
     uv run python tools/qemu/test_lcd_service_qemu.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
     uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
     uv run python tools/qemu/test_lcd_network_suspend.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
     uv run python tools/build/review_lut.py
     ```
   - **Windows**：`--qemu` 必须指向 Windows 版 `qemu-system-arm.exe`（如通过 `tools/build/build_qemu_windows_msys2.ps1` 构建的 `work/qemu-bin/qemu-system-arm.exe` 无需 `--qemu-bin-dir`；裸 `.exe` 需配 `--qemu-bin-dir`），**禁止把 WSL ELF 传给 Windows Python**。
   确认 `qemu_arm_mixed_catalog_passed`、`native_loader_qemu_passed`、9 项标记全 `true`、`lcd_process_lifecycle_passed`、`lcd_native_network_suspend_passed`（校色开/关各 20 轮）和源码/boot/preload 哈希一致、`install-review.json` 哈希一致。进程级故障注入、网络卸载回归与原厂 UI 仿真不等于整机电源/ISP 稳定性验收。
4. **Wi-Fi 离线链**（如需 Wi-Fi，或需为 LUT 共用双备份预检）：
   ```powershell
   uv run python tools/build/build_wifi.py
   ```
   确认 259 项菜单、4 项频带门禁、16 项 ARM 助手与 6 项事务测试全通过。

---

## 第三步：Phase 2 共用双备份与 USB 会话协议

1. **Windows 驱动前置检查与切换（仅必要时）**：
   - 先确认 `tools/wdi/x64/wdi-simple.exe`（来自开源 `libwdi`，含 `libusb0` 驱动资源）及管理员 PowerShell 7：
     ```powershell
     Test-Path tools/wdi/x64/wdi-simple.exe
     ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
     ```
     若任一为 `False`，**停止连接相机**，引导机主先将 `wdi-simple.exe` 放入该路径并使用管理员 PowerShell 7（或改用 Linux `libusb`）。
   - 相机设为 **海量存储（MSC）** 并供电稳定连接。
   - 管理员 PowerShell 7：
     ```powershell
     New-Item -ItemType Directory -Force logs | Out-Null
     pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
     ```
   - 若会话工具因相机切换进服务模式（`054c:0336`）而返回 **退出码 `2`**：运行 `pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi`，然后用**全新目录**重试（最终成功备份的目录名**必须**是 `preflight-second`，供后续安装脚本消费）。
2. **双终端 / 后台会话执行顺序（严禁并发两个 USB 代理）**：
   - 会话端运行：`uv run python tools/wifi/preflight.py preflight-second`
   - 轮询 `build_out/wifi/preflight-second/state.json` 直到 `"state": "ready"`
   - 请求端依次单步发送（前一步返回后再发下一步）：
     1. `uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect`
     2. `uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots`
     3. `uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200`（期间观察 `progress.json`，**绝不重发**）
     4. `uv run python tools/wifi/request.py build_out/wifi/preflight-second close`
   - 核对 `state == "closed"`、`terminal_disabled == true`、`service_returned == true`。
   - 解析双快照差异：`uv run python tools/wifi/review_backups.py`（仅允许 `/setting/.etools` 差异；B0/B1/WBI 必须字节完全一致）。
3. **强制 `finally` 恢复驱动**：`pwsh -File scripts/restore_camera_drivers.ps1`，并在恢复 MSC 后核对 `USBSTOR / usbstor.inf`。

---

**进入下一步前核对存储规格。** `READ_ONLY`（1888 / 2 / 2 MiB）仅限已授权的只读核验和双备份。关闭会话、恢复驱动并复核备份后停止，禁止进入 LUT 探针、WBI 写入或 Wi-Fi 安装。只有 `ORIGINAL`（1864 / 4 / 4 MiB）通过全部检查后可按授权继续。 详见[共用备份指南](../../../docs/install-wifi.md#storage)。

## 第四步：Phase 3–5 安装、冷启动验收与交付

1. **同时装 LUT + Wi-Fi 的顺序**：先完成 **LUT 安装 + 冷启动 #1 验收**，再执行 **Wi-Fi 安装 + 冷启动 #2 验收**。详情与全部命令见 [docs/ai-install.md](../../../docs/ai-install.md)、[docs/install-lut.md](../../../docs/install-lut.md) 与 [docs/install-wifi.md](../../../docs/install-wifi.md)。
2. **故障 / 超时**：立即停止自动重试，先读回相机/事务状态，按 [docs/recovery.md](../../../docs/recovery.md) 处理。
3. **诚实汇报与交付**：`installed_waiting_for_activation` 和 `verified_waiting_for_restart` 都不是最终成功；必须关闭服务、恢复驱动、由机主取电池断电 ~30 秒冷启动并实测确认后，写入完整的 `private/installation-summary.json`。
