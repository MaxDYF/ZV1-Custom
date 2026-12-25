[English](../README.md) | **简体中文**

[← 项目首页](../../README.zh-CN.md) · [更新日志](../../CHANGELOG.zh-CN.md) · [记录归档](../records/README.zh-CN.md)

# ZV1-Custom 文档中心

面向第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）** 的完整文档导航。

---

## 1. 安装与日常使用

| 文档 | 内容说明 |
| --- | --- |
| [环境与固件准备](setup.md) | 主机依赖、自备固件解包与 SHA-256 指纹、Windows USB 驱动（`0C1A`/`0336`）及 QEMU 准备 |
| [eMMC 规格与分区核验](install-wifi.md#storage) | LUT 与 Wi-Fi 共用。支持 `1864 / 4 / 4 MiB`（`ORIGINAL`）与 `1888 / 2 / 2 MiB`（`ALT_1888`，输出未经维护者真机实测警告）在通过全部 16 分区校验后完整刷入，参见[离线验证记录](../records/2026-12-18-emmc.md) |
| [自定义滤镜（LUT）安装](install-lut.md) | 离线构建、原厂 QEMU 门禁、只读探针、RAM 预检、持久安装、冷启动验收及整包升级 |
| [5GHz Wi-Fi 安装](install-wifi.md) | 双备份会话（`preflight-second`）、WBI 门禁、范围授权写入、冷启动及真机频带验收与回退 |
| [已适配 LUT 目录](../../looks/README.zh-CN.md) | 内置三组滤镜包（`original18` / `sigma4` / `fuji12`）、历史 18 款、局限配方与别名总表 |
| [恢复与故障处理](recovery.md) | 常见异常速查表、LUT 停用（`zvc.disable`）、启动项恢复与硬件不可达边界 |

---

## 2. 功能设计与技术参考

| 文档 | 内容说明 |
| --- | --- |
| [四页原生菜单与屏幕色彩](screen-color.md) | 第 7 标签 4 页功能架构（LUT、校色、顶栏图标切换）、四大品牌 26 款去重滤镜库、8 次热更新上限与只读采样流程 |
| [LUT 菜单 UI 设计与开发状态](menu-development.md) | 四页菜单与 View 32 布局规范、双风格自定义图标（`Mutsumi`/`Normal`）与二进制挂钩细节、模块接入状态 |
| [原有适配方法与研究流程](adaptation-method.md) | 分层复用原则、成像挂钩地址、菜单映射、LUT 拟合与高光审计、Wi-Fi 反汇编推导记录 |
| [来源、许可与发布边界](../../THIRD_PARTY_NOTICES.md) | 上游固定提交、MIT/GPL-2.0/GPL-3.0 许可、配方版权声明与 Git 排除范围 |

---

## 3. AI 一键安装与自动化入口

| 文档 | 内容说明 |
| --- | --- |
| [AI 代理执行规范 (AGENTS.md)](../../AGENTS.md) | 面向所有 AI 代理的 Phase 0–5 状态机、硬性不变量红线表与诚实完成条件 |
| [AI 一键安装剧本与提示词库](ai-install.md) | 6 套即复制提示词模板、Phase 0 采集表、双系统执行剧本与摘要交付模板 |
| [机器可读工作流清单 (ai-workflow.json)](../ai-workflow.json) | 供 AI 工具链读取的阶段、命令、SHA-256 门禁、断言与输出契约 |
| [Claude Code 指引 (CLAUDE.md)](../../CLAUDE.md) | Claude Code 快捷规范与 8 条核心红线 |
| [GitHub Copilot 指引](../../.github/copilot-instructions.md) | Copilot / VS Code 自动上下文规则 |
| [通用 Agent 技能包 (SKILL.md)](../../.agents/skills/zv1-oneclick-install/SKILL.md) | 便携一键引导安装技能 |

---

## 4. 更新日志、实机经验与故障记录

| 文档 | 内容说明 |
| --- | --- |
| [更新日志 (CHANGELOG.md)](../../CHANGELOG.zh-CN.md) | 按时间倒序的功能演进、故障修复与实机验收里程碑 |
| [记录归档索引](../records/README.zh-CN.md) | 2026-12-04/05 全部故障调查、历史失败包、性能基准与正式修复归档总表 |
| [ZV-1 成功经验与已验证边界](experience.md) | 2026-11-28/29 首次 LUT 与 Wi-Fi 实机验收、关键偏移/属性参数及共同硬件经验 |
| [离线验证与实机反馈 (verification.json)](../verification.json) | 机器可读的离线门禁覆盖清单、SHA-256 与已验证范围边界 |

---

## 5. 双语文档同步维护规范

- 本仓库默认文档语言为**英文**（`README.md`、`CHANGELOG.md`、`docs/*.md`、`docs/records/README.md`、`looks/README.md`、`looks/builtin/README.md`），AI 代理规范与工作流文件（`AGENTS.md`、`CLAUDE.md`、`.github/copilot-instructions.md`、`.agents/skills/zv1-oneclick-install/SKILL.md`、`docs/ai-workflow.json`）仅维护英文权威版本。
- 面向使用者的核心文档均同步维护简体中文镜像（`README.zh-CN.md`、`CHANGELOG.zh-CN.md`、`docs/zh-CN/*.md`、`docs/records/README.zh-CN.md`、`looks/README.zh-CN.md`、`looks/builtin/README.zh-CN.md`）；历史故障调查档案（`docs/records/2026-12-*.md`）保留原始中文记录。
- **任何对英文核心文档的实质性修改，必须在同一次变更中同步更新对应的简体中文文档。**
