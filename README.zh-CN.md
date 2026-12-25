[English](README.md) | **简体中文**

# ZV1-Custom

面向第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）** 的自定义 LUT 滤镜、屏幕色彩校色与原生 5GHz Wi-Fi 解锁独立源码仓库。

[快速开始](#快速开始) · [文档中心](docs/zh-CN/README.md) · [环境准备](docs/zh-CN/setup.md) · [LUT 安装](docs/zh-CN/install-lut.md) · [5GHz Wi-Fi](docs/zh-CN/install-wifi.md) · [AI 一键引导](docs/zh-CN/ai-install.md) · [故障恢复](docs/zh-CN/recovery.md) · [更新日志](CHANGELOG.zh-CN.md) · [记录归档](docs/records/README.zh-CN.md) · [致谢](#致谢) · [开源协议](#开源协议)

> [!IMPORTANT]
> **适用范围与非适用机型**  
> 仅适用于第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）**，不适用于 ZV-1 II、ZV-1F 或 ZV-E10，不包含 ASTRA 菜单移植，也无需刷入 ZV-E10 固件。5GHz Wi-Fi 解锁当前仅支持**中国大陆（`CN`）**使用配置且原厂属性为 `54 / 00 / 09 / 09` 的机身。

> [!CAUTION]
> **风险提示与验证边界**  
> - **存储规格**：`1864 / 4 / 4 MiB`（`ORIGINAL`）与 `1888 / 2 / 2 MiB`（`ALT_1888`）在通过全部 16 个官方 2.01 分区起点/长度与双备份校验后均可执行完整安装流程（详见 [eMMC 规格说明](docs/zh-CN/install-wifi.md#storage)）。**警告**：`1888 / 2 / 2 MiB` 已完成离线全量模拟与索尼 ZV-1 2.01 原厂内核 + `emmc.ko` QEMU 虚拟机验证，但尚未经过维护者真机实测——刷写前请确保稳定供电、完整留存双备份，遇任何门禁不符立即停止。
> - **硬件与变砖风险**：向相机闪存写入文件或修改配置存在变砖风险；若操作中断导致 USB 完全不可访问，**本项目没有已验证的 ZV-1 硬件救砖实现**（详见 [恢复与故障处理](docs/zh-CN/recovery.md)）。
> - **门禁前提**：确保供电稳定，先通过全部离线门禁并保存完整只读双备份；**任一版本、哈希、原字节或备份门禁不匹配时立即停止**。
> - **演进与边界**：最新 2026-12-25 版本（四页第 7 标签、实时 `Mutsumi`/`Normal` 顶栏图标切换、Issue #7 模式冲突保护）已在本机 `ORIGINAL`（`1864 / 4 / 4 MiB`）ZV-1 2.01 上完成受控升级并获机主确认“完全正常！”，连同 2026-12-05 修复与历史失败档案均公开保留于 [更新日志](CHANGELOG.zh-CN.md)、[ZV-1 成功经验与边界](docs/zh-CN/experience.md) 及 [verification.json](docs/verification.json)。

---

## 核心功能一览

| 模块 | 功能与现状摘要 | 详细文档 |
| --- | --- | --- |
| **原生第 7 标签四页菜单与 View 32** | 顶栏追加与原厂对齐的自定义图标（`96×64`，默认 `Mutsumi` 角色 / 可实时切换 `Normal` 简约图标），支持左右翻页（`1/4 自定义 LUT` / `2/4 屏幕色彩` / `3/4 屏幕精调` / `4/4 插件设置`）、模式冲突保护（`SCN`/`iAuto`/照片效果）、实体 `MENU` 键逐级返回、View 32 左侧线框徽标与 7 项参数实时微调 | [UI 设计与开发状态](docs/zh-CN/menu-development.md) |
| **四大品牌 26 款内置滤镜库** | 默认装载 **原项目 18 款（`original18`）**，内置去重四大品牌共 26 款（索尼 8 / 富士 12 / 理光 GR 2 / 适马 4）；从 `常用滤镜` 直入 18 槽位混搭并在退出时按 `MENU` 单事务自动热提交 | [四页菜单与屏幕色彩](docs/zh-CN/screen-color.md) · [已适配 LUT 目录](looks/README.zh-CN.md) |
| **屏幕校色（后台服务）** | 支持开关、6 组预设、对比原色与 8 项双步进精调（`±1 / ±5`），默认关闭；已完成离线 ARM/QEMU 门禁与本机修复确认，仪器级色准、外接输出隔离及 MTF2 触控尚未完成 | [四页菜单与屏幕色彩](docs/zh-CN/screen-color.md) · [更新日志](CHANGELOG.zh-CN.md) |
| **原生 5GHz Wi-Fi 解锁（`CN`）** | 精确解锁 `CautionConfig.so`（`0xCAFB00`：`15→0B`）与三项属性（`54 / 01 / 02 / 16`），在原厂菜单启用 `2.4GHz / 5GHz` 频带切换 | [5GHz Wi-Fi 安装](docs/zh-CN/install-wifi.md) |
| **多重离线门禁与 AI 一键引导** | 固件 SHA-256 锁、原厂加载器 QEMU 门禁、双快照校验（`preflight-second`）、Windows `USBSTOR` 自动恢复，内置 `AGENTS.md` 与 `ai-workflow.json` | [AI 一键安装剧本](docs/zh-CN/ai-install.md) · [AGENTS.md](AGENTS.md) |

---

## 兼容性与前置条件

| 项目 | 要求与说明 |
| --- | --- |
| **相机型号与固件** | 第一代 Sony ZV-1，`/version.txt` 必须为 `29114_04.2021031701`（`2.01`） |
| **eMMC 用户区 / B0 / B1** | `1864 / 4 / 4 MiB`（`ORIGINAL`）与 `1888 / 2 / 2 MiB`（`ALT_1888`）在通过全部 16 个官方 2.01 分区起点/长度与双备份门禁后均可按完整流程安装（见 [eMMC 规格说明](docs/zh-CN/install-wifi.md#storage)）。**提示**：`ALT_1888` 尚未经维护者真机实测，脚本会输出非阻塞风险警告。其他或混合组合一律拒绝。 |
| **Wi-Fi 支持地区** | 仅限中国大陆（`CN`），且原始属性为 `54 / 00 / 09 / 09` |
| **主机环境** | **纯 Windows（免 WSL）**：PowerShell 7 + 原生 Arm GNU Toolchain（`arm-none-eabi-*`）+ MinGW `gcc`（仅 LUT 宿主机单测）+ Git + `uv` + Python 3.11+<br>**Windows + WSL**：PowerShell 7 + WSL Ubuntu（未装原生工具链时自动经 WSL 调用）<br>**Linux**：原生 GNU Arm 工具链 + `gcc` + Git + `uv` + Python 3.11+（直接使用 `libusb`） |
| **磁盘空间** | 至少 **12 GiB** 可用空间（含源码构建与完整双备份约 4+ GiB 余量） |
| **自备官方固件** | 合法持有的 ZV-1 2.01 官方固件 DAT（例如 `FirmwareData_ZV1V201.DAT`） |
| **Windows USB 驱动工具** | **Windows 实机操作前必配**：免编译可到 [pbatard/libwdi Releases](https://github.com/pbatard/libwdi/releases) 下载官方签名版 `zadig-2.8.exe` 手动切换 `libusb-win32`（用完在设备管理器卸载恢复 `USBSTOR`）；如需自动化脚本，需从 `pbatard/libwdi` + 开源 `libusb-win32` 源码编译含 `libusb0` 资源的 `wdi-simple.exe` 放至 `tools/wdi/x64/wdi-simple.exe` 并在**管理员 PowerShell 7** 运行（Linux 无需） |
| **原厂加载器 QEMU** | 安装 LUT 必须使用带 `cxd90045` 的匹配 QEMU：在纯 Windows 用 `tools/build/build_qemu_windows_msys2.ps1`（MSYS2 UCRT64）或在 Linux·WSL 用 `tools/build/build_qemu.sh` 本地构建，也可在个人 Fork 中手动触发 `.github/workflows/build-qemu.yml` 自建（不在 GitHub Releases 分发预编译二进制，见 [QEMU 准备](docs/zh-CN/setup.md#4-原厂加载器-qemu仅安装-wi-fi-不需要)） |

---

## 快速开始

### 方式 A：交给 AI 一键引导安装（推荐）

本仓库内置 [AGENTS.md](AGENTS.md)、[CLAUDE.md](CLAUDE.md)、[ai-workflow.json](docs/ai-workflow.json) 与 [一键安装技能](.agents/skills/zv1-oneclick-install/SKILL.md)，支持 **Claude Code、Codex、Antigravity、Cursor、GitHub Copilot**。

1. 准备好本地 ZV-1 2.01 官方固件 DAT；Windows 实机安装请提前将开源 `wdi-simple.exe` 放至 `tools/wdi/x64/wdi-simple.exe`。
2. 在仓库根目录打开 AI 助手会话，填入你的真实参数后发送：

```text
请读取 AGENTS.md、docs/ai-workflow.json、docs/setup.md、docs/recovery.md 和对应安装文档，按一键引导安装流程协助我的第一代 ZV-1 2.01 安装 [LUT / 5GHz Wi-Fi / 两者]。
官方固件输入路径：[本地固件 DAT 路径]
实际使用国家/地区：[例如 CN（中国大陆）]
LUT 选择：[默认 original18（原项目18款） / sigma4 / fuji12 / 指定配方ID]
Windows USB 驱动工具：[已放至 tools/wdi/x64/wdi-simple.exe / 尚未准备 / 使用 Linux]
硬件操作授权范围：[先只做离线构建和验证 / 授权进行备份、RAM预检与持久安装]
严格遵守版本、哈希、原字节、QEMU 门禁与驱动恢复规则，完成后交付 private/installation-summary.json，等我完成冷启动和真机验收后再报告成功。
```

> [!TIP]
> 仅离线准备、单独装 LUT/Wi-Fi、更换配方或停用回退等 6 套现成提示词，请见 [AI 一键安装剧本与提示词库](docs/zh-CN/ai-install.md)。

### 方式 B：人类手动逐步执行

1. **初始化工具链与依赖**：

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

2. **解包固件并配置 USB / QEMU**：按 [环境与固件准备](docs/zh-CN/setup.md) 解包 DAT、校验 SHA-256 指纹并配置 QEMU 与驱动。
3. **执行目标安装**：
   - 仅装 LUT：[已适配 LUT 目录](looks/README.zh-CN.md) → [自定义滤镜安装](docs/zh-CN/install-lut.md)
   - 仅装 Wi-Fi：[5GHz Wi-Fi 安装](docs/zh-CN/install-wifi.md)
   - **两者同装推荐顺序**：完成双离线门禁 → 原厂 Wi-Fi 状态下做一次共用双备份（`preflight-second`）→ 先装 LUT 并冷启动验收 → 再装 Wi-Fi 并冷启动验收。
4. **异常先查再动**：任何超时或报错先查看 [恢复与故障处理](docs/zh-CN/recovery.md)，禁止自动重试。

---

## 一键安装安全流水线总览

```mermaid
flowchart TD
    S0["阶段 0：收集目标与授权（LUT / Wi-Fi / 两者、固件路径、使用地）"]
    S1["阶段 1：100% 离线构建与门禁（固件指纹、LUT ARM+QEMU、Wi-Fi 助手测试）"]
    S2["阶段 2：共用只读双备份 preflight-second（Windows 切换 0C1A/0336 驱动并核对差异）"]
    S3A["阶段 3A：LUT 真机探针 + RAM 预检 -> 持久安装 -> 恢复驱动 -> 冷启动验收 #1"]
    S3B["阶段 3B：Wi-Fi WBI 门禁 + 确认授权范围 -> 单字节/三属性写入 -> 恢复驱动 -> 冷启动验收 #2"]
    S4["阶段 4：机主实测确认 + 输出 private/installation-summary.json"]

    S0 --> S1
    S1 -->|"未授权硬件操作则在此停止"| S2
    S2 -->|"ORIGINAL / ALT_1888（附警告）· LUT 或两者"| S3A
    S3A -->|"若同时安装 Wi-Fi"| S3B
    S2 -->|"ORIGINAL / ALT_1888（附警告）· 仅 Wi-Fi"| S3B
    S3A -->|"若仅安装 LUT"| S4
    S3B --> S4
```

---

## 仓库目录结构

| 目录 / 文件 | 用途说明 | 是否入 Git |
| --- | --- | :---: |
| `README.md` / `README.zh-CN.md` | 项目首页（英文默认与简体中文镜像） | 是 |
| `CHANGELOG.md` / `CHANGELOG.zh-CN.md` | 按时间倒序的演进/修复日志（中英双语） | 是 |
| `AGENTS.md` / `CLAUDE.md` | AI 代理权威执行规范与入口指引 | 是 |
| `.agents/skills/zv1-oneclick-install/` | 通用 AI Agent 一键安装技能包（`SKILL.md`） | 是 |
| `.github/copilot-instructions.md` | GitHub Copilot / VS Code 自动上下文规则 | 是 |
| `docs/` & `docs/zh-CN/` | 安装、准备、恢复、UI 设计、AI 剧本（英文默认与简体中文镜像）及 `ai-workflow.json` | 是 |
| `docs/records/` | 全部故障调查、历史失败包、性能基准与正式修复归档（索引双语，日期档案保留中文） | 是 |
| `looks/` | 42 款去重 `.zvelook` 配方、`catalog.json` 与 `builtin/` 三组内置包 | 是 |
| `src/menu/` & `src/enhancements/` | 第 7 标签四页菜单、双风格自定义图标、校色后端与未接入的 MTF2 辅助逻辑 | 是 |
| `tools/` & `scripts/` | 构建、QEMU 验证、真机安装、发布审计与 Windows USB 驱动脚本 | 是 |
| `manifests/` & `vendor/` & `zvcolor/` | 固定元数据、上游 MIT/GPL 源码与 ZV-1 传输层 | 是 |
| `licenses/` & `THIRD_PARTY_NOTICES.md` | 许可证与开源来源边界说明 | 是 |
| `firmware/` `build_out/` `work/` `private/` `logs/` `.venv/` | 自备固件、编译产物、QEMU 构建、相机备份与私有日志 | **否（忽略）** |

> [!CAUTION]
> **发布与备份边界**  
> 仓库仅跟踪源码、补丁元数据、最终 `.zvelook` 配方、许可证和文档。官方固件、解包库、相机备份、序列号、无线凭证、照片、运行日志和编译产物**绝不入 Git**。发布源码包必须先通过 `uv run python tools/audit_release.py` 检查，并仅使用 `git archive` 打包。

---

## 完整文档索引

### 安装与故障处理
- [文档中心总导航](docs/zh-CN/README.md) — 全仓库文档分类索引
- [环境与固件准备](docs/zh-CN/setup.md) — 主机依赖、固件解包与指纹、Windows USB 驱动（`0C1A`/`0336`）与 QEMU
- [自定义滤镜（LUT）安装](docs/zh-CN/install-lut.md) — 离线门禁、探针、RAM 预检、持久安装、冷启动验收与整包升级
- [5GHz Wi-Fi 安装](docs/zh-CN/install-wifi.md) — 双备份会话、WBI 门禁、授权写入、冷启动及真机频带验收与回退
- [已适配 LUT 目录与内置包](looks/README.zh-CN.md) — 内置三组包（`original18` / `sigma4` / `fuji12`）、历史 18 款与局限配方表
- [恢复与故障处理](docs/zh-CN/recovery.md) — 常见异常速查表、LUT 停用、启动项恢复与硬件不可达边界

### 功能设计与技术原理
- [四页原生菜单与屏幕色彩](docs/zh-CN/screen-color.md) — 4 页功能架构（LUT、校色、顶栏图标切换）、四大品牌 18 槽位管理与 8 次热更新上限、只读采样
- [LUT 菜单 UI 设计与开发状态](docs/zh-CN/menu-development.md) — 权威界面布局图、自定义图标与 View 32 徽标、二进制挂钩与模块状态
- [原有适配方法与研究流程](docs/zh-CN/adaptation-method.md) — 成像钩子、菜单注入、高光审计与 Wi-Fi 反汇编推导记录
- [来源、许可与发布边界](THIRD_PARTY_NOTICES.md) — 上游固定提交、MIT/GPL 许可与 Git 排除内容说明

### AI 自动化与记录归档
- [AI 执行规范 (AGENTS.md)](AGENTS.md) · [CLAUDE.md](CLAUDE.md) · [Copilot 规则](.github/copilot-instructions.md) · [Agent Skill](.agents/skills/zv1-oneclick-install/SKILL.md)
- [AI 一键安装剧本与提示词库](docs/zh-CN/ai-install.md) · [机器可读清单 (ai-workflow.json)](docs/ai-workflow.json)
- [更新日志 (CHANGELOG.zh-CN.md)](CHANGELOG.zh-CN.md) · [记录归档索引](docs/records/README.zh-CN.md) · [ZV-1 成功经验与边界](docs/zh-CN/experience.md) · [离线验证报告 (verification.json)](docs/verification.json)

---

## 致谢

本项目的实现离不开以下开源项目与研究者打下的坚实基础：

| 参考 / 依赖仓库 | 在本项目中的作用 | 原项目许可 |
| --- | --- | :---: |
| [`dino2048/ZV-E10-Custom-LUT`](https://github.com/dino2048/ZV-E10-Custom-LUT) | 核心自定义 LUT 配方协议（`ZVLOOK01`）、成像内核模块、原厂菜单/View 挂钩、`libzvc_preload.so` freestanding 启动链及内置基础配方来源 | MIT |
| [`dino2048/ZV-E10-5GHz-WiFi-Unlock`](https://github.com/dino2048/ZV-E10-5GHz-WiFi-Unlock) | 原生 5GHz Wi-Fi 菜单解锁方案、ARM 单字节补丁与回退助手 | MIT |
| [`dino2048/zv-e10-toolkit`](https://github.com/dino2048/zv-e10-toolkit) | Backup 属性读写接口与公共服务通道基础实现 | MIT |
| [`nolan2628/ZVE10-Plugin`](https://github.com/nolan2628/ZVE10-Plugin) | 屏幕色彩校色算法核心、预设参数与生命周期设计参考，以及待移植的 MTF2 手势辅助逻辑 | GPL-3.0 |
| [`ma1co/Sony-PMCA-RE`](https://github.com/ma1co/Sony-PMCA-RE) | Sony 相机 USB 服务通道与底层通信研究工具 | MIT |
| [`ma1co/fwtool.py`](https://github.com/ma1co/fwtool.py) | Sony 官方固件更新包解包工具 | MIT |
| [`ma1co/qemu`](https://github.com/ma1co/qemu) | Sony CXD90045 平台 QEMU 仿真支持，支撑原厂加载器与内核/用户态离线验证 | GPL-2.0 |
| [`pbatard/libwdi`](https://github.com/pbatard/libwdi) | `wdi-simple.exe` 开源方案（用户自备外部主机工具），支撑 Windows 端 `libusb0` 服务驱动受控切换 | LGPL-3.0 |

完整的上游固定提交哈希、许可证文本与源码边界请参阅 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 与 [LICENSE](LICENSE)。

---

## 开源协议

本仓库整体采用 **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)** 开源（与链接入最终插件二进制 `libzvc_preload.so` 和 `zvc_boot.elf` 的 GPL-3.0 组件保持一致）。

所引用的 MIT（含原 `ZVE10-ASTRA-Port` 及 `dino2048`/`ma1co` 上游）与 GPL-2.0（`vendor/qemu`）代码各自保留原始版权与许可文件，完整归属说明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
