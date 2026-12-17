# GitHub Copilot Instructions — ZV1-Custom

本仓库仅针对第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）**。

## 必读入口

- 代理执行规范：[AGENTS.md](../AGENTS.md)
- 一键引导剧本与提示词：[docs/ai-install.md](../docs/ai-install.md)
- 机器可读门禁清单：[docs/ai-workflow.json](../docs/ai-workflow.json)
- 环境准备与故障恢复：[docs/setup.md](../docs/setup.md)、[docs/recovery.md](../docs/recovery.md)

## 核心约束

`READ_ONLY`（1888 / 2 / 2 MiB）仅限已授权的只读核验和双备份。关闭会话、恢复驱动并复核备份后停止，禁止进入 LUT 探针、WBI 写入或 Wi-Fi 安装。只有 `ORIGINAL`（1864 / 4 / 4 MiB）通过全部检查后可按授权继续。

1. **严禁绕过门禁**：绝不修改或跳过固件 SHA-256、原字节校验、QEMU 原厂加载器检查（`test_zv1_lut_loader_qemu.py`）或双备份差异解析（`review_backups.py`）。
2. **硬件授权边界**：任何仓库/文档修改或离线构建请求都不代表授权操作相机。未明确授权前只执行离线命令。
3. **单一 USB 会话与 Windows 驱动前置/恢复**：禁止并发 USB 代理；Windows 硬件操作前必须先核对存在 `tools/wdi/x64/wdi-simple.exe`（开源 `libwdi`，含 `libusb0` 资源）及管理员 PowerShell 7，缺少则停止并引导用户先安装；操作结束必须执行 `pwsh -File scripts/restore_camera_drivers.ps1` 并确认 `USBSTOR`。
4. **Windows / WSL QEMU 边界**：Windows Python 的 `--qemu` 只能传入 Windows 可执行文件；若使用 WSL 构建的 Linux ELF 版 QEMU，必须在 WSL 内运行完整 Python 测试链。
5. **发布与隐私边界**：绝不把官方固件、解包产物、相机备份、`private/`、`logs/`、照片或序列号写入可提交目录；代码/文档改动后运行 `uv run python tools/audit_release.py` 验证通过。
6. **诚实完成定义**：`installed_waiting_for_activation` / `verified_waiting_for_restart` 均不是最终成功，必须经机主冷启动与实机确认后才交付 `private/installation-summary.json`。
