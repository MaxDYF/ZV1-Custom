# Sony ZV-1 自定义滤镜与 5GHz Wi-Fi

第一代 **ZV-1，固件 2.01 / `29114_04.2021031701`** 的独立源码工具仓库。
从 ZV-E10 项目的开源实现和本地 ZV-1 成功适配中整理；这里的安装流程、地址、版本门禁和备份容量均针对 ZV-1。不是 ZV-1 II、ZV-1F 或 ZV-E10 的安装包，也不包含 ASTRA 菜单移植。

本机历史验收：2026-11-28 自定义滤镜的原厂第七页冷启动出现，取景与 JPEG 成像路径通过；2026-11-29 原生 2.4/5GHz 菜单、手机连接和照片传输通过。详细证据边界见 [成功经验](docs/experience.md)。视频、无线吞吐、路由器关联和长期稳定性未验收。

本仓库提供完整的源码构建、离线验证、备份、安装、验收与回退流程。**已有机身成功记录不等于面向任意版本的一键成熟发行版**；门禁不匹配必须停止。全程无需将 ZV-E10 固件刷进 ZV-1。

- [从零准备环境与自备固件](docs/setup.md)
- [自定义滤镜安装](docs/install-lut.md)
- [5GHz Wi-Fi 安装](docs/install-wifi.md)
- [已适配 LUT 与版本选择](looks/README.md)
- [原有适配方法与研究流程](docs/adaptation-method.md)
- [恢复与故障处理](docs/recovery.md)
- [交给 AI 的完整工作流](AGENTS.md) / [可直接使用的任务提示词](docs/ai-install.md)
- [来源、许可与发布边界](THIRD_PARTY_NOTICES.md)

仓库只跟踪源码、补丁元数据、许可证和文档。官方固件、解包库、相机备份、照片、运行日志、编译产物以及训练中间数据全部留在忽略目录；最终适配配方见 looks/，按机主要求收录。发布请使用 `git archive`，不要压缩整个工作目录。

```powershell
uv sync --locked
uv run python tools/setup_sources.py
uv run python tools/doctor.py
```

从 [准备指南](docs/setup.md) 继续。首次使用先读完整流程，准备至少 12 GiB 可用空间并保持供电。Windows 需要 PowerShell 7、WSL 和可恢复的 USB 驱动设置；Linux 可直接运行构建工具。
