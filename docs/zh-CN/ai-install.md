[English](../ai-install.md) | **简体中文**

[← 文档中心](README.md) · [AI 代理规范](../../AGENTS.md) · [工作流清单](../ai-workflow.json) · [更新日志](../../CHANGELOG.zh-CN.md)

# ZV1-Custom AI 一键引导安装剧本与提示词库

本页同时服务于**机主**（直接复制提示词给 AI）与 **AI 编程代理**（按端到端门禁剧本执行一键引导安装）。  
权威约束以 [AGENTS.md](../../AGENTS.md) 与 [ai-workflow.json](../ai-workflow.json) 为准。

---

## 1. 给人类：6 套即复制即用的提示词模板

在本仓库打开一个新的 **Claude Code / Codex / Antigravity / Cursor** 会话，把方括号 `[...]` 替换为你的真实信息后发送。

### 模板 A：一键全装（自定义 LUT + 5GHz Wi-Fi，推荐）

```text
请读取 AGENTS.md、README.md、docs/ai-workflow.json、docs/setup.md、docs/install-lut.md、docs/install-wifi.md 和 docs/recovery.md，协助我的第一代 Sony ZV-1 2.01 同时安装自定义滤镜（LUT）与原生 5GHz Wi-Fi。
1. 官方固件输入路径：[例如 D:/firmware/FirmwareData_ZV1V201.DAT]
2. 相机实际使用国家/地区：[例如 CN（中国大陆）]
3. LUT 选款：[默认 original18（原项目18款） / sigma4 / fuji12 / 指定配方ID]
4. 主机与 Windows 驱动工具：[Windows（已放至 tools/wdi/x64/wdi-simple.exe，管理员 PowerShell 7）/ 尚未安装 wdi-simple.exe / Linux]
5. 硬件操作授权范围：[我已连接或将按你提示连接 ZV-1 2.01，授权执行共用只读双备份（preflight-second）、LUT探针与RAM预检、LUT持久安装、Wi-Fi单字节与三属性写入（不含未授权WBI写/或授权在有效WBI时用原厂工具失效前512字节）]
6. Wi-Fi 写入确认原文：[我确认我的第一代 ZV-1 2.01 实际在中国大陆使用，仅授权修改 CautionConfig.so 0xCAFB00 15->0B 及 Backup 属性 01071C54=01、A5000B=02、A5000C=16，保持机型属性54不变]

请先完成全部离线构建、QEMU 原厂加载器验证与 Wi-Fi 助手测试；然后按“共用双备份 -> 先装 LUT 并冷启动验收 -> 再装 Wi-Fi 并冷启动验收”的顺序引导我操作。每次硬件操作后务必恢复 USB 驱动，并在我完成真机冷启动与实测后交付 private/installation-summary.json。
```

### 模板 B：仅安装自定义滤镜（LUT）

```text
请读取 AGENTS.md、README.md、docs/ai-workflow.json、docs/setup.md、docs/install-lut.md 和 docs/recovery.md，协助我的第一代 ZV-1 2.01 安装自定义滤镜（LUT）。
官方固件输入在：[本地路径]。
LUT 使用：[默认 original18（原项目18款） / sigma4 / fuji12 / 指定配方ID，不超过18款]。
主机与 Windows 驱动工具：[Windows（已放至 tools/wdi/x64/wdi-simple.exe）/ Linux]。
我授权的硬件操作范围是：[授权只读双备份、探针、RAM入口测试、/setting/zvc 六文件及 /etc/ld.so.preload 持久写入，如存在有效 WBI 且已授权则另行确认]。
不要绕过任何版本、哈希、原厂加载器 QEMU 或回读检查；安装后恢复 USB 驱动，等我完成冷启动和拍摄验收后再报告成功并生成 private/installation-summary.json。
```

### 模板 C：仅安装原生 5GHz Wi-Fi

```text
请读取 AGENTS.md、README.md、docs/ai-workflow.json、docs/setup.md、docs/install-wifi.md 和 docs/recovery.md，协助我的第一代 ZV-1 2.01 解锁原生 5GHz Wi-Fi 菜单。
官方固件输入在：[本地路径]。
我的相机实际使用地为：[CN（中国大陆）]。
主机与 Windows 驱动工具：[Windows（已放至 tools/wdi/x64/wdi-simple.exe）/ Linux]。
先完成离线构建并列出具体写入范围、备份与恢复方案。我授权的硬件操作范围是：[授权只读双备份 preflight-second 与本次 CN 配置写入：CautionConfig.so 0xCAFB00 15->0B 及属性 01071C54=01 / A5000B=02 / A5000C=16；WBI 状态先只读检查]。
严格在每次硬件步骤后恢复 USB 驱动，等我完成冷启动和手机 5GHz 传图确认后再报告成功并交付 private/installation-summary.json。
```

### 模板 D：仅做离线构建与门禁验证（不连接相机）

```text
请读取 AGENTS.md、README.md、docs/ai-workflow.json 和 docs/setup.md。
此次只授权离线准备，不连接相机，不切换 USB 驱动，不执行任何真机命令。
官方固件输入在：[本地路径]。目标范围：[LUT / Wi-Fi / 两者]。LUT 使用：[默认 original18（原项目18款） / sigma4 / fuji12 / 指定ID]。
请完成依赖初始化、固件解包与指纹核对、离线构建以及原厂加载器 QEMU / ARM 助手测试，汇报所有产出路径、SHA-256 哈希、实际 QEMU 运行环境及未在真机验证的部分。
```

### 模板 E：已安装机身受控更换 LUT 配方

```text
请读取 AGENTS.md、docs/install-lut.md、tools/flash/update_zv1_lut_bundle.py 和 looks/README.md。
相机已有 LUT 安装，请先只读核对当前包、配置及五个执行文件的哈希，不要重装或覆盖现有配置。
新的期望配方清单：[最多18个配方ID]。
请严格按照 update_zv1_lut_bundle.py 的 validate_selection_review 与 validate_colour_acceptance 真实 schema 准备受控数据更新事务，绝不伪造颜色审核记录，并在确认前完整展示差异与回退方案。
```

### 模板 F：停用 LUT 或回退 5GHz Wi-Fi

```text
请读取 AGENTS.md、docs/recovery.md 和 docs/install-wifi.md 第 6 节。
我需要对第一代 ZV-1 2.01 执行 [停用 LUT 下次启动加载（disable_lut.py） / 回退 5GHz Wi-Fi 修改（rollback）]。
主机与 Windows 驱动工具：[Windows（已放至 tools/wdi/x64/wdi-simple.exe）/ Linux]。
请先只读检查当前相机文件、属性、原始备份与会话记录，不要直接覆盖或重复写入；确认状态匹配并在我授权后执行最小可回读恢复，结束后恢复 USB 驱动并引导我完成冷启动确认。
```

---

## 2. 给 AI：Phase 0 一次问清采集表

收到安装请求后，AI 先扫描用户首条消息，**仅对缺失项发起单次汇总提问**：

| 采集字段 | 何时必填 | 校验规则 / 默认约定 |
| --- | --- | --- |
| **安装目标** | 始终必填 | `LUT` / `5GHz Wi-Fi` / `两者` / `仅离线` / `更换LUT` / `停用或回退` |
| **官方固件 DAT 路径** | `firmware/zv1-2.01` 不存在时 | 必须为 ZV-1 2.01 官方固件（非 EXE/DMG 外壳直接改名） |
| **实际使用国家/地区** | 需要安装 Wi-Fi 时 | 当前**仅支持 `CN`**；禁止用主机系统时区推断 |
| **LUT 配方清单** | 需要安装/更换 LUT 时 | 默认 `looks/builtin/catalog.json` 的 `original18`（18 款，另有 `sigma4` / `fuji12` 供内置切换）；自定义须 1–18 款；选 `limited_not_default` 须先提示局限并确认 `--include-limited` |
| **主机环境与外部工具** | 始终确认 | Windows（PowerShell 7 + 原生 Arm 工具链/MinGW `gcc` 免 WSL，或 WSL Ubuntu；实机需 `tools/wdi/x64/wdi-simple.exe`）或 Linux；确认匹配 `cxd90045` 的 QEMU 路径（`work/qemu-bin/qemu-system-arm.exe` 或 WSL/Linux 构建产物） |
| **硬件操作授权与声明** | 涉及真机步骤时 | 明确授权只读备份 / RAM 预检 / 持久写入 / 有效 WBI 处理；Wi-Fi 需机主授权原文用于 `confirm_scope.py` |

---

## 3. 给 AI：端到端一键执行剧本

> [!IMPORTANT]
> **Windows 与 WSL 路径边界**  
> 在 Windows 上执行 `tools/qemu/test_zv1_lut_loader_qemu.py` 时，`--qemu` **必须是 Windows `.exe`**（可配 `--qemu-bin-dir`）。如果通过 `sh tools/build/build_qemu.sh` 在 WSL 里编译出 Linux ELF 版 `work/qemu/build/arm-softmmu/qemu-system-arm`，必须在 WSL 内用 Linux 路径运行 Python 测试链，**不要把 WSL ELF 传给 Windows Python**。

### Stage 1：100% 离线构建与门禁

```powershell
# 1. 主机检查与上游 MIT 工具拉取
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py

# 2. 解包官方固件 DAT 并校验指纹（详见 docs/setup.md）
uv run python tools/fwtool/fwtool.py unpack -f "<固件DAT路径>" -o firmware/zv1-2.01
```

- **LUT 离线门禁**（安装 LUT 或两者时）：
  ```powershell
  uv run python tools/build/pack_builtin.py
  uv run python tools/build/pack_catalog.py --pack original18
  uv run python tools/build/build_all_lut.py
  ```
  随后运行原厂加载器 QEMU 与审核（Linux/WSL 示例）：
  ```sh
  uv run python tools/qemu/test_lcd_service_qemu.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
  uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
  uv run python tools/qemu/test_lcd_network_suspend.py --qemu work/qemu/build/arm-softmmu/qemu-system-arm --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
  uv run python tools/build/review_lut.py
  ```
  **断言**：`result.json` 中 `status == "native_loader_qemu_passed"`、9 个标记全为 `true`、`qemu_exit_code == 0`、`install-review.json` 哈希匹配 `prebuilt/`。

- **Wi-Fi 离线门禁**（安装 Wi-Fi、两者或准备共用备份时）：
  ```powershell
  uv run python tools/build/build_wifi.py
  ```
  **断言**：退出码 `0`（259 项菜单分支、4 项频带门禁、16 项 ARM 助手、6 项事务测试全通过），`build_out/wifi/candidate.json` 中 `helper_emulation_passed == true`。

> 若用户未授权硬件操作，**至此停止并汇报离线结果**。

---

### Stage 2：共用只读双备份（`preflight-second`）

> [!NOTE]
> **同时安装 LUT + Wi-Fi 的关键前置**：必须在 Wi-Fi 仍是原厂状态（`54 / 00 / 09 / 09`）时先完成本阶段；完成后按 **Stage 3A（LUT + 冷启动 #1）→ Stage 3B（Wi-Fi + 冷启动 #2）** 推进。

1. **连接准备与 Windows USB 驱动前置检查/切换**：
   - **Windows 强制前置检查**（未通过前**严禁连接相机或执行切换**）：
     ```powershell
     Test-Path tools/wdi/x64/wdi-simple.exe
     ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
     ```
     若任一为 `False`，立即停止并明确引导机主选择其一：
     - **脚本全自动**：`pbatard/libwdi` 官方 Releases 不分发预编译 `wdi-simple.exe`，需从开源 [pbatard/libwdi](https://github.com/pbatard/libwdi) + 开源 `libusb-win32` 源码编译含 `libusb0` 资源的 `examples/wdi-simple.exe` 放至 `tools/wdi/x64/wdi-simple.exe`，并用**管理员权限重新打开 PowerShell 7**；
     - **免编译手动切驱动**：从 `pbatard/libwdi/releases` 下载官方签名版 `zadig-2.8.exe` 手动为 `054C:0C1A`（必要时再为 `054C:0336`）安装 `libusb-win32`，结束后在设备管理器卸载并勾选删除驱动恢复为 `USBSTOR / usbstor.inf`（或改用 Linux 原生 `libusb`）。
   - 确认就绪后，相机开启稳定供电，USB 模式设为 **海量存储（MSC）**，连接电脑。
   - Windows 管理员 PowerShell 7：
     ```powershell
     New-Item -ItemType Directory -Force logs | Out-Null
     pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0C1A -InstallMethod wdi
     ```
2. **启动单一会话（终端 A / 后台进程）并等待 ready**：
   ```powershell
   uv run python tools/wifi/preflight.py preflight-second
   ```
   - **退出码 `2` 处理**：若首次运行使相机从 MSC（`0C1A`）切换为服务模式（`0336`）并退出码 `2`，先安装 `0336` 驱动，再清理或用新目录策略重试（注意：最终成功完成全量备份的目录**必须**是 `build_out/wifi/preflight-second`，若旧目录已存在请先妥善处理再以 `preflight-second` 完成完整备份）：
     ```powershell
     pwsh -File scripts/set_camera_usb_driver.ps1 -Action install -CameraPid 0336 -InstallMethod wdi
     ```
   - 轮询 `build_out/wifi/preflight-second/state.json`，直到 `"state": "ready"`。
3. **终端 B 逐条发送原子请求（严禁并发）**：
   ```powershell
   uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect
   uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots
   uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200
   uv run python tools/wifi/request.py build_out/wifi/preflight-second close
   ```
   - `backup` 耗时长，期间只轮询 `build_out/wifi/preflight-second/progress.json`，**禁止重发请求**。
   - `close` 后核对 `state == "closed"`、`terminal_disabled == true`、`service_returned == true`。
4. **解析双快照差异并恢复驱动**：
   ```powershell
   uv run python tools/wifi/review_backups.py
   pwsh -File scripts/restore_camera_drivers.ps1
   ```
   **断言**：`no_unexplained_differences == true`、`all_other_partitions_byte_identical == true`、`only_changed_file` 仅可为 `null` 或 `"/setting/.etools"`；Windows 驱动已恢复并核对 `USBSTOR / usbstor.inf`。

---

> [!IMPORTANT]
> 检查 `inspect` 返回的 `storage_profile`。`READ_ONLY`（1888 / 2 / 2 MiB）阶段 1 仅允许已授权的只读双备份、离线复核、零持久写入的 LUT 探针（`probe_zv1_lut.py`）和 RAM 预检（`install_zv1_lut_upstream.py --preflight-only`）。关闭会话、恢复驱动并复核输出后停止，禁止进入 LUT 持久安装/升级、WBI 写入或 Wi-Fi 安装。只有 `ORIGINAL`（1864 / 4 / 4 MiB）通过全部检查后可按授权继续持久写入。缺少布局与机身证据的历史备份须保留并重新采集，见[存储规格说明](install-wifi.md#storage)。

### Stage 3A：LUT 真机探针 → RAM 预检 → 持久安装 → 冷启动 #1

> [!WARNING]
> 若上一步 `restore_camera_drivers.ps1` 后需要再次进入服务通道，仅在需要时按 `0C1A`/`0336` 切换并在 `finally` 再次执行 `restore_camera_drivers.ps1`。

```powershell
# 1. 只读探针（核对原指令、LIRO=0x635c6000 与 /tmp_network tmpfs）
uv run python tools/flash/probe_zv1_lut.py --pmca-root tools/Sony-PMCA-RE --research-root . --gate-module build_out/zv1-lut/zv1_lut_probe.ko --output private/lut-probe-01

# 2. RAM 入口测试与其余分区备份复核（--preflight-only，不写启动项）
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --live-snapshots build_out/wifi/preflight-second --output private/lut-preflight-01 --preflight-only

# 3. 持久写入（使用全新输出目录）
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --backup-evidence private/lut-preflight-01 --output private/lut-install-01

# 4. 强制恢复 USB 驱动
pwsh -File scripts/restore_camera_drivers.ps1
```

**断言与冷启动 #1 验收**：
- `private/lut-install-01/result.json` 必须为 `status == "installed_waiting_for_activation"`、`persistent_install_completed == true`、`terminal_disabled == true`。
- 引导机主：拔掉 USB → 关机待存取灯灭 → **取电池约 30 秒** → 装回开机。
- 机主实测确认：原厂第 7 个对齐原厂风格的自定义标签图标（默认 `Mutsumi`，支持实时切换 `Normal`）与 4 页（`1/4 自定义 LUT` / `2/4 屏幕色彩` / `3/4 屏幕精调` / `4/4 插件设置`）及默认关闭引导正常；View 32 定制线框徽标、选风味与 7 项调参、保存/退出/回显与快捷跳转正常；`2/4`/`3/4` 双步进校色、`4/4 插件设置 → 顶栏图标` 实时切换与重启保持、实体 `MENU` 逐级返回及 `常用滤镜` 四大品牌槽位更换提交正常；固定曝光与白平衡拍 JPEG 解码正常。把机主确认原文记录至 `private/activation.json`。

---

### Stage 3B：5GHz Wi-Fi WBI 门禁 → 写入 → 冷启动 #2 与实测

```powershell
# 1. WBI 只读检查
uv run python tools/flash/wbi.py --output private/wbi-status-01
# 仅当返回 valid_wbi_requires_explicit_write 且机主明确授权时才执行：
# uv run python tools/flash/wbi.py --output private/wbi-invalidate-01 --write

# 2. 写入机主真实授权原文（不抄写历史示例）
uv run python tools/wifi/confirm_scope.py --country CN --owner-statement "<机主本次明确授权原文>"
```

终端 A 启动写入会话（ready 后继续终端 B）：

```powershell
uv run python tools/wifi/apply_session.py install-01 --owner-authorized-write
```

终端 B 依次发送（`review` → `apply` → `review` → `close`）：

```powershell
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 apply --timeout 600
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 close
```

恢复驱动并请机主执行 **冷启动 #2**（拔线、关机、灯灭取电池约 30 秒再开机）：

```powershell
pwsh -File scripts/restore_camera_drivers.ps1
```

冷启动后新建只读验收会话（终端 A `verify_session.py verify-01`，ready 后终端 B 依次查询并关闭）：

```powershell
uv run python tools/wifi/verify_session.py verify-01
# 另一终端（ready 后）
uv run python tools/wifi/request.py build_out/wifi/verify-01 menu
uv run python tools/wifi/request.py build_out/wifi/verify-01 properties
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query country
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query chanspec
uv run python tools/wifi/request.py build_out/wifi/verify-01 close
# 结束后恢复驱动
pwsh -File scripts/restore_camera_drivers.ps1
```

**断言与机主验收**：`menu` 返回 `Type01 / count=5`，`properties` 为 `54 / 01 / 02 / 16`；机主确认相机菜单选择 5GHz 后手机连接与传图成功。

---

## 4. 给 AI：必须立即停止的红线场景

| 触发条件 | 立即动作 | 参考文档 |
| --- | --- | --- |
| `/version.txt` 不是 `29114_04.2021031701` | 立即停止写入，转入适配研究 | [adaptation-method.md](adaptation-method.md) |
| Windows 缺少 `tools/wdi/x64/wdi-simple.exe` 或非管理员 PowerShell 7 | 停止连接相机，先引导机主准备工具并切换管理员 PowerShell 7 | [setup.md](setup.md) |
| 尝试用 Sony FileControl 读取 `/proc` 或 `/sys`，或 `cat` eMMC `ext_csd` | 立即禁止，防止触发相机端 `Serialize/abort` 或异常修复分支 | [recovery.md](recovery.md) |
| 固件、库、补丁或 `install-review.json` SHA-256 不匹配 | 停止构建/安装，禁止手改通过标记 | [setup.md](setup.md) |
| QEMU 加载器测试任一标记失败或用 Unicorn 替代 | 禁止进入任何真机写入阶段 | [install-lut.md](install-lut.md) |
| 双备份出现 `/.etools` 以外差异或 B0/B1/WBI 不一致 | 停止安装，保留快照给人工分析 | [recovery.md](recovery.md) |
| USB 掉线、请求超时、命令退出码异常 | **禁止自动重试**，先读回设备与事务状态并恢复驱动 | [recovery.md](recovery.md) |
| WBI 出现未知头或未授权但需写 WBI | 停止写入，等待机主确认授权边界 | [install-wifi.md](install-wifi.md) |

---

## 5. 标准交付模板：`private/installation-summary.json`

安装结束（无论仅离线准备还是真机验收完成）后，AI 必须在本地生成 `private/installation-summary.json`（不提交 Git），**必须包含以下全部 14 个字段**：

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
  "owner_cold_start_confirmation": "<机主冷启动确认原文或 pending>",
  "owner_function_confirmation": {
    "lut_menu_and_jpeg": "<机主确认结果或 pending>",
    "wifi_5ghz_phone_transfer": "<机主确认结果或 pending>"
  },
  "unverified_items": [
    "video_recording_with_lut",
    "wifi_throughput_and_router_association",
    "long_term_stability",
    "sd_card_import_popup_not_ported"
  ]
}
```
