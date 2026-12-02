# 可交给 AI 的安装任务

在本仓库打开一个新的 Codex/Claude Code 会话，使用下面的提示词。把方括号替换为真实信息：

> 请读取 AGENTS.md、README、docs/setup.md、docs/recovery.md 和对应安装文档，协助我的第一代 ZV-1 2.01 安装 [LUT / 5GHz Wi-Fi / 两者]。官方固件输入在 [本地路径]。我的相机实际使用地为 [国家/地区]。LUT 使用 [默认最终18款 / 指定配方ID]。先完成离线构建和验证，列出具体写入范围、备份及恢复方案；我授权的硬件操作范围是 [实际授权]。不要绕过任何版本、哈希、原指令或回读检查。保存所有备份与日志在本地，安装后恢复 USB 驱动，等我完成冷启动和实际功能验收后再报告成功。

AI 应交付一份 private/installation-summary.json，至少包含：model、version、requested_features、package_sha256、offline_tests、backup_paths、backup_comparison、persistent_write_result、wbi_result、terminal_closed、driver_restored、owner_cold_start_confirmation、owner_function_confirmation、unverified_items。

若只想构建与整理，加上：“此次只授权离线准备，不连接相机。”

若只想更换 LUT，加上：“相机已有安装，请先读取当前包、配置及五个执行文件的哈希，不重装或覆盖配置。使用受控数据更新事务；最终最大 18 款。”当前受控更新工具仍要求显式选择与颜色审核文件，AI 必须按其真实 schema 生成并核验，不能把颜色失败改成通过。
