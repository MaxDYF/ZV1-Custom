# CLAUDE.md — ZV1-Custom（Sony ZV-1 2.01）AI 安装指引

本仓库用于第一代 **Sony ZV-1（固件 `2.01` / `29114_04.2021031701`）** 的自定义滤镜（LUT）与原生 5GHz Wi-Fi 菜单安装。

## 必读规范与工作流文件

执行任何命令或修改前，请按顺序读取：
1. [AGENTS.md](AGENTS.md) — 权威 6 阶段执行状态机、硬性不变量与完成条件
2. [docs/ai-workflow.json](docs/ai-workflow.json) — 机器可读阶段、命令、SHA-256 门禁与输出契约
3. [docs/ai-install.md](docs/ai-install.md) — 双系统（纯 Windows 免 WSL / Windows+WSL / Linux）一键执行剧本与摘要模板
4. [docs/setup.md](docs/setup.md)、[docs/install-lut.md](docs/install-lut.md)、[docs/install-wifi.md](docs/install-wifi.md)、[docs/recovery.md](docs/recovery.md)、[looks/README.md](looks/README.md)
5. [.agents/skills/zv1-oneclick-install/SKILL.md](.agents/skills/zv1-oneclick-install/SKILL.md) — 一键引导安装便携技能

## 用户要求“一键安装”时的立即响应规则

1. **先走 Phase 0 一次性信息采集**：若用户尚未给出以下任一必要信息，用**单条消息**一次性问清（不要反复追问已确认内容）：
   - 安装目标：`LUT` / `5GHz Wi-Fi` / `两者都装` / `仅离线准备`
   - 本地官方固件 DAT 路径（如 `FirmwareData_ZV1V201.DAT`）
   - 若装 Wi-Fi：实际使用国家/地区（仅支持 `CN`，禁止用电脑时区代替）与写入范围授权原文
   - 若装 LUT：默认 18 款或指定配方 ID（1–18 款；选 `limited_not_default` 须明确告知局限）
   - 主机环境与工具：Windows 可选纯原生工具链（免 WSL，需 `arm-none-eabi-gcc`、MinGW `gcc` 与 Windows QEMU）或 WSL Ubuntu；实机安装须确认已准备 `tools/wdi/x64/wdi-simple.exe`（来自开源 `libwdi`，含 `libusb0` 驱动资源）及管理员 PowerShell 7（Linux 直接用 `libusb` 无需此工具）
   - 硬件操作授权范围（仓库整理 ≠ 相机授权；区分离线准备、备份/预检、持久写入、有效 WBI 写入）
2. **先做 100% 离线门禁，再碰相机**：未授权硬件操作时在 Phase 1 结束后立即停止；已授权时也必须先完成全部离线构建与 QEMU / ARM 助手验证。

## 8 条红线（不可违背）

1. **固件版本锁**：`/version.txt` 必须是 `29114_04.2021031701`，不匹配立即停止。
2. **LUT 原厂 QEMU 门禁**：必须跑通 `tools/qemu/test_zv1_lut_loader_qemu.py` 与 `review_lut.py`，禁止用 Unicorn 替代或手改 JSON。Windows Python 仅能调用 Windows 版 QEMU；WSL 编译的 ELF 必须在 WSL 内测试。
3. **禁止 `dlopen` 方案**：LUT 只用 freestanding `libzvc_preload.so`、插件自有 12 KiB 空间与 View 32。
4. **Wi-Fi 唯一写入锁**：只支持 `CN` + `54 / 00 / 09 / 09`；`CautionConfig.so` `0xCAFB00` `15→0B`，三属性 `01071C54=01 / A5000B=02 / A5000C=16`，机型属性 `54` 不变。
5. **存储规格与安装顺序**　`READ_ONLY`（1888 / 2 / 2 MiB）仅限已授权的只读核验和双备份。关闭会话、恢复驱动并复核备份后停止，禁止进入 LUT 探针、WBI 写入或 Wi-Fi 安装。只有 `ORIGINAL`（1864 / 4 / 4 MiB）通过全部检查后可按授权继续。
   **同时安装 LUT + Wi-Fi 顺序**：先做共用双备份 `preflight-second` → 先装 LUT 并冷启动验收 → 再装 Wi-Fi 并冷启动验收。
6. **单会话与 Windows 驱动前置/恢复**：严禁双 USB 代理并发；长备份观察 `progress.json` 不重发；Windows 执行驱动切换前必须确认存在 `tools/wdi/x64/wdi-simple.exe` 且处于管理员 PowerShell 7（缺少则停止并引导机主准备），每次硬件操作结束必须在 `finally` 执行 `pwsh -File scripts/restore_camera_drivers.ps1` 并核对 `USBSTOR`。
7. **超时即停并读回**：掉线/超时不代表未写入，禁止自动重试，先读回设备与事务状态。
8. **诚实汇报**：`installed_waiting_for_activation` / `verified_waiting_for_restart` ≠ 成功；必须等机主断电取电池冷启动（约 30 秒）并验收真机功能，最后交付 `private/installation-summary.json`。
