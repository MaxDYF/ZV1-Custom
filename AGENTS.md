# ZV1-Custom 安装代理执行规范

本文件是面向第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）** 的 AI 代理权威执行规范。  
在执行任何动作前，必须先读取：[README.md](README.md)、[docs/ai-workflow.json](docs/ai-workflow.json)、[docs/ai-install.md](docs/ai-install.md)、[docs/setup.md](docs/setup.md)、目标安装文档（[docs/install-lut.md](docs/install-lut.md) / [docs/install-wifi.md](docs/install-wifi.md)）和 [docs/recovery.md](docs/recovery.md)。菜单 UI/UX 设计与未完成增强状态见 [docs/menu-development.md](docs/menu-development.md)；额外研究路线见 [docs/adaptation-method.md](docs/adaptation-method.md)，**不要把历史研究候选当作当前安装包**。

---

## 一键引导执行状态机（Phase 0 → Phase 5）

### Phase 0：一次性信息采集（One-Shot Intake）

1. 先从用户提示词提取已有信息，**只把缺失的必要信息一次性问清**，不反复确认已授权的范围。
2. 必须明确以下条目（未收齐前不连接相机）：
   - **安装目标**：仅 LUT / 仅 5GHz Wi-Fi / 两者都装 / 仅离线准备 / 更换 LUT / 停用或回退。
   - **官方固件输入路径**：本地 `FirmwareData_ZV1V201.DAT`（或对应合法官方更新文件）路径。
   - **实际使用地（仅需要 Wi-Fi 时）**：必须由机主明确给出国家/地区（当前仅支持中国大陆 `CN`），**绝不能用主机时区代替**。
   - **LUT 选款（仅需要 LUT 时）**：默认 [looks/builtin/catalog.json](looks/builtin/catalog.json) 中的 `original18`（原项目 18 款，同时内置 `sigma4` 与 `fuji12` 供机内热切换），或机主明确 `--pack` / `--ids` 清单（严格 1–18 款）；`limited_not_default` 配方只有在机主知悉其局限（含局部空间操作/固定 LUT 无法完整复现）并明确要求时才使用 `--include-limited` 选入。
   - **主机平台与工具就绪情况**：Windows（PowerShell 7 + 原生 `arm-none-eabi-gcc`/MinGW `gcc` 免 WSL，或 WSL Ubuntu；实机需备自编译的 `tools/wdi/x64/wdi-simple.exe` 或采用官方 `zadig-2.8.exe` 手动切 `libusb-win32`）或 Linux；匹配 QEMU（带 `cxd90045`）路径（如 `work/qemu-bin/qemu-system-arm.exe`）或是否通过 `build_qemu_windows_msys2.ps1` / `build_qemu.sh` / Release 获取。**Windows 实机安装必须提前确认**：`pbatard/libwdi` 官方 Releases 仅发 GUI `zadig-2.8.exe`（可作为免编译手动替代方案，用完须在设备管理器卸载恢复 `USBSTOR`），如需走 `set_camera_usb_driver.ps1` 自动切换则须从开源 `pbatard/libwdi` + `libusb-win32` 源码编译含 `libusb0` 资源的 `wdi-simple.exe` 并放入 `tools/wdi/x64/wdi-simple.exe`，且具备**管理员 PowerShell 7**。
   - **硬件操作授权范围**：明确区分“只做离线准备”与“授权备份 / RAM 预检 / 持久写入 / 有效 WBI 写入（如需要）”。**仓库整理或文档请求绝不等于相机操作授权**；Wi-Fi 写入还需机主确认具体写入范围原文供 `confirm_scope.py` 记录。

---

### Phase 1：100% 离线构建与门禁验证（无相机操作）

在未授权硬件操作时，**只执行本阶段并停止**。即使已授权硬件操作，也必须先全部通过本阶段所有离线门禁：

1. **主机与源码检查**：
   - 执行 `uv sync --locked`、`uv run python tools/setup_sources.py`、`uv run python tools/doctor.py`。
   - 检查可用磁盘空间（≥ 12 GiB；双备份另留余量）、Python 3.11+、ARM 工具链（Windows 已配置原生 `arm-none-eabi-*` 时免 WSL，否则自动经 WSL 调用；`doctor.py` 会输出 `build_mode`）及固件目录与 SHA-256 指纹。
2. **LUT 离线门禁**（如需 LUT）：
   - 依次执行 `pack_builtin.py` → `pack_catalog.py` → `build_all_lut.py` → **原厂加载器 QEMU 测试**（`tools/qemu/test_zv1_lut_loader_qemu.py`）→ `review_lut.py`。
   - 禁止用 Unicorn 逻辑测试替代原厂加载器 QEMU。
   - 当前校色服务包还须通过 `tools/qemu/test_lcd_network_suspend.py`：原厂网络卸载路径在校色开/关各 20 轮成功，boot/preload/源码哈希匹配；`review_lut.py` 会核对该门禁。此测试不代表完整硬件电源循环。
   - **平台注意**：在 Windows 下运行 `test_zv1_lut_loader_qemu.py` 时，`--qemu` 必须是 Windows 可执行文件（必要时配 `--qemu-bin-dir`）；若用 WSL 编译了 Linux ELF 版 `work/qemu/build/arm-softmmu/qemu-system-arm`，必须在 WSL 内用 Linux 路径运行 Python 测试链。
   - 禁止伪造通过记录、复用旧包测试哈希、手改 JSON 或删除失败门禁。
3. **Wi-Fi 离线门禁**（如需 Wi-Fi，或需为 LUT 共用双备份预检）：
   - 执行 `uv run python tools/build/build_wifi.py`，核对 259 项菜单/错误分支、4 项频带门禁、16 项 ARM 助手测试、6 项事务测试全通过。
   - 仅支持文档中的实际地区/版本组合（`CN` + ZV-1 2.01 + 原属性 `54 / 00 / 09 / 09`）。

---

### Phase 2：硬件前登记与共用只读双备份（`preflight-second`）

**存储规格门禁**　按 [eMMC 核验说明](docs/install-wifi.md#storage) 检查 `inspect` 返回的 `storage_profile`。`READ_ONLY`（1888 / 2 / 2 MiB）仅限已授权的只读核验和双备份。关闭会话、恢复驱动并复核备份后停止，禁止进入 LUT 探针、WBI 写入或 Wi-Fi 安装。只有 `ORIGINAL`（1864 / 4 / 4 MiB）通过全部检查后可按授权继续。 未知布局、分区起点缺失、机身不符或备份缺少新证据时停止。

1. **硬件前记录与 Windows 驱动工具门禁**：
   - 在执行 USB 操作前记录本次范围、目标机型（ZV-1）、固件版本（`29114_04.2021031701`）、USB PID（`0C1A` / `0336`）及原驱动状态。
   - **Windows 强制前置检查**：在调用 `scripts/set_camera_usb_driver.ps1` 前，必须检查 `Test-Path tools/wdi/x64/wdi-simple.exe` 以及当前是否处于**管理员 PowerShell 7**。若缺少 `tools/wdi/x64/wdi-simple.exe` 或非管理员权限，**立即停止连接相机**，明确引导机主：从开源 `pbatard/libwdi` + `libusb-win32` 源码编译含 `libusb0` 资源的 `wdi-simple.exe` 放至该路径（注意官方 Releases 不含 `wdi-simple.exe`），或改用官方 `zadig-2.8.exe` 手动切换 `libusb-win32`（结束后设备管理器卸载恢复 `USBSTOR`）/ 改用 Linux 原生 `libusb`，核验通过后再继续。
2. **Windows USB 驱动切换与 `finally` 恢复**：
   - 管理员 PowerShell 7 中仅在必要时切换：先对 `0C1A` 安装 `wdi` 驱动；若会话脚本因进入服务模式退出码为 `2` 且出现 `054c:0336`，再对 `0336` 安装 `wdi` 驱动并使用**全新目录**重试（最终完成完整备份的目录必须命名为 `preflight-second`）。
   - **无论成功、失败或异常中断，每个硬件阶段结束时必须在 `finally` 执行 `pwsh -File scripts/restore_camera_drivers.ps1`**，并在相机回到海量存储（MSC）后核对恢复为 `USBSTOR / usbstor.inf`。
3. **单一会话与备份协议**：
   - 严禁同时运行两个 USB 代理/会话进程。
   - 在后台/终端 A 启动 `uv run python tools/wifi/preflight.py preflight-second`，轮询 `build_out/wifi/preflight-second/state.json` 直到 `"state": "ready"`。
   - 在终端 B 按严格顺序发送：`inspect` → `snapshots` → `backup --timeout 7200` → `close`。
   - 长备份期间通过 `progress.json` 观察进度，**绝不重发请求**。
   - `close` 后核对 `state == "closed"`、`terminal_disabled == true`、`service_returned == true`，再运行 `uv run python tools/wifi/review_backups.py` 解析双快照差异（仅允许 `/setting/.etools` 及其 FAT 元数据差异；B0/B1/WBI 必须字节完全一致）。

---

### Phase 3：真机安装（含 LUT + Wi-Fi 共存顺序）

> [!IMPORTANT]
> **同时安装 LUT 与 5GHz Wi-Fi 的强制顺序**：  
> 1. 共用只读双备份 `preflight-second`（此时 Wi-Fi 属性仍为原厂 `54 / 00 / 09 / 09`）；  
> 2. **先安装 LUT**（探针 → RAM 预检 → 持久安装）并完成 **冷启动 #1 验收**；  
> 3. **再安装 5GHz Wi-Fi**（复用 `preflight-second` 备份证据）并完成 **冷启动 #2 验收**。  
> （原因：`preflight.py` 强制校验原厂 Wi-Fi 属性；若先改 Wi-Fi 再跑通用预检会触发属性不匹配保护。）

1. **LUT 真机路径**：
   - 先运行只读探针 `probe_zv1_lut.py`（核对原指令、LIRO 与内核），再运行 `--preflight-only` 完成 RAM 入口测试与设置/工作/WBI 备份复核；全部通过后才执行正式安装 `install_zv1_lut_upstream.py`（每次使用全新 `--output` 目录）。
   - 已有安装的机身严禁直接覆盖数据文件，换配方必须走 `tools/flash/update_zv1_lut_bundle.py` 的受控审核链。
2. **Wi-Fi 真机路径**：
   - 先运行只读 `tools/flash/wbi.py` 检查 WBI 状态；若返回 `valid_wbi_requires_explicit_write`，**必须在机主明确授权范围内**才可带 `--write` 执行，并完整保存前后 60 MiB WBI 对比证据；未知头立即停止。
   - 记录真实授权原文：`tools/wifi/confirm_scope.py --country CN --owner-statement "..."`。
   - 启动 `apply_session.py <dir> --owner-authorized-write`，在新会话中执行 `review` → `apply --timeout 600` → `review` → `close`；若 `review` 发现原字节或属性变化立即停止。

---

### Phase 4：激活、驱动恢复与机主冷启动验收

1. **等待激活 ≠ 成功**：`installed_waiting_for_activation` 或 `verified_waiting_for_restart` 只表示持久写入与写入前验证完成，**不等于安装成功**。
2. 必须确认：USB 会话已关闭（`terminal_disabled` / `safe_to_close`）、USB 驱动已恢复并核对 `USBSTOR`、机主已拔线关机并**取下电池约 30 秒后装回开机**。
3. **机主实机验收项（AI 不可自行推断）**：
   - **LUT**：原厂第 7 个青色底条自定义标签及三页（`1/3 自定义 LUT` / `2/3 屏幕色彩` / `3/3 屏幕精调`，每页 6 行无 `< 返回` 行）可见；View 32 左侧腰带自定义 `[OFF]`/`[FL]`/`[FL2]` 线框徽标与原生 `[Std.+]`/`[Port.+]`/`[Ntrl]` 显示正常；选风格、7 项调参、保存/退出/再进入回显、行 1–5 快捷跳转与关闭态引导正常；`2/3`/`3/3` 双步进校色与实体 `MENU` 键逐级返回、`常用滤镜` 四大品牌（26 款）直选并按 `MENU` 单事务热提交均正常（真机实屏 LCD 观感需同步确认）；固定曝光与白平衡拍 JPEG 可正常解码。把确认原文写入 `private/activation.json`。
   - **Wi-Fi**：原生“网络 → Wi-Fi 设置 → 频带”出现 `2.4GHz / 5GHz`；新建只读 `verify_session.py` 会话查 `menu`（`Type01 / count=5`）、`properties`、`radio --query country`、`radio --query chanspec` 并 `close`；机主实测选 5GHz、手机连接并传图成功。

---

### Phase 5：结果归档与隐私交付

在本地保存 `private/installation-summary.json`（见 [docs/ai-install.md](docs/ai-install.md) 与 [docs/ai-workflow.json](docs/ai-workflow.json) 中的 14 个必填字段），记录包哈希、版本、执行命令、测试范围、备份路径、回读、WBI 状态、驱动恢复、机主确认和未验收项。**绝对禁止**把序列号、无线凭证、相机备份、照片或私有日志放进 Git。

---

## 硬性不变量（红线表）

| 类别 | 硬性不变量 / 停止条件 |
| --- | --- |
| **固件版本锁** | `/version.txt` 必须为 `29114_04.2021031701`。任何不同固件立即停止，转入 [docs/adaptation-method.md](docs/adaptation-method.md) 适配研究。 |
| **LUT 架构锁** | 必须使用 freestanding 原上游入口、插件自有 12 KiB 菜单空间、View 32；最多 18 槽位。**严禁**重新引入历史上导致 `PC=0` 崩溃的 `dlopen` 预加载方案。 |
| **Wi-Fi 写入锁** | 唯一菜单写入为 `CautionConfig.so` `0xCAFB00` 的 `15→0B`；三项属性为 `01071C54=01` / `A5000B=02` / `A5000C=16`；机型属性 `0x01070316` 必须保持 `54`；仅支持中国大陆配置。 |
| **内存与闪存禁区** | `/tmp` 在 ZV-1 上不是 RAM，临时助手程序只进核对过 `tmpfs` 的 `/tmp_network`。**严禁**跨机型 raw flash 刷写。 |
| **Windows 驱动前置与恢复** | Windows 实机操作必须先确认存在 `tools/wdi/x64/wdi-simple.exe`（含 `libusb0` 资源）及管理员 PowerShell 7；每个硬件阶段 `finally` 必须运行 `restore_camera_drivers.ps1` 并核对恢复为 `USBSTOR`。 |
| **故障与超时处理** | 发生 USB 掉线、超时或异常退出码时，**立即停止写入并读回状态**；禁止无限自动重试，禁止把命令失联当成“未提交/未写入”。 |
| **发布审计边界** | 所有源码发布必须通过 `uv run python tools/audit_release.py` 检查，并仅使用 `git archive` 打包。不得上传固件、照片、备份、商业参考素材、日志或编译产物。 |

---

## AI 完成条件（严禁虚报）

- **离线准备完成条件**：所有离线命令均退出码 `0`、报告与构建产物 SHA-256 严格匹配；清晰说明 QEMU 构建/运行的实际环境与未验证部分。
- **真机安装完成条件**：持久文件与属性回读一致 + 服务会话关闭 + USB 驱动恢复为 `USBSTOR` + 机主物理断电冷启动 + 机主真实功能确认全部完成。
- **缺项汇报原则**：缺少上述任一项（例如仅写完等待冷启动），必须明确报告当前实际状态（如 `installed_waiting_for_activation`）及下一步操作，**严禁写“全部成功”或“安装已完成”**。
