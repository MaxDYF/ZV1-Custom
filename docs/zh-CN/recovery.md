[English](../recovery.md) | **简体中文**

[← 文档中心](README.md) · [环境准备](setup.md) · [记录归档](../records/README.zh-CN.md) · [更新日志](../../CHANGELOG.zh-CN.md)

# 恢复与故障处理

## 快速故障速查表

| 故障现象 | 立即停止动作 | 首选排查与处理入口 |
| --- | --- | --- |
| **USB 掉线 / 请求超时 / 退出码异常** | **禁止自动重试**、禁止盲目关机 | 保留日志与请求文件，先读回当前状态，必要时恢复驱动 |
| **`/dev/nflasha` 备份反复报 `Pipe error` / `ERROR_GEN_FAILURE`（常精确停在 `0x025B8000` / `39,550,976` B）** | 停止重试；恢复驱动；若伴随 `Terminal control not acknowledged` 需先冷复位相机 | 线材信号裕量不足触发 `/system/av-cam.bin` 中 `0x025B9C00`（`c0 ef` × 620）USB 2.0 高速眼图杀手包（平时 MSC 拷图可能看似正常）。更换更短、带屏蔽的直连 USB-A → Micro-USB 数据线直插主板口（勿经 Hub/转接头），并在全新目录重试 |
| **命令退出码 2 / 未连接** | 不要重复覆盖现有备份目录 | 检查 MSC (`0C1A`) / 服务 (`0336`) PID 与驱动，重连使用全新目录 |
| **`Unexpected block geometry` 或分区起点不符** | 停止，不要扩大允许容量 | 对照[规格表](install-wifi.md#storage)。旧版遇到 1888 / 2 / 2 MiB 时可保留记录，改用新版工具（`ALT_1888`）。新版仍拒绝时保留现场，不推算缺失起点。 |
| **`ALT_1888` / `storage_warning`** | 继续写入前先确认风险提示 | `1888 / 2 / 2 MiB` 已通过离线与 ZV-1 2.01 原厂内核 `emmc.ko` QEMU 校验，在通过全部 16 分区与双备份核验后可按完整流程刷入，但尚未经维护者真机实测——请确保供电稳定、完整留存双备份，遇任何门禁不符立即停止。 |
| **`Missing geometry and identity evidence`** | 保留旧目录及其中全部文件 | 新版无法从旧记录还原实测起点。先私下归档旧目录，再按[双备份步骤](install-wifi.md#storage)重新采集。机身标识不符时先核查相机及备份来源。 |
| **双备份不一致** | 停止任何写入 | 用 `review_backups.py` 按 FAT 内容解释；`/.etools` 以外差异一律停止 |
| **无法导入模块 / 依赖错误** | 不要跳过固件指纹 | 核对固定提交、`uv.lock`、`tools/setup_sources.py`、`tools/doctor.py` |
| **Wi-Fi 写入失败或半状态** | 不要重复发送 `apply` | 核查库哈希、属性与 `/usr` 只读挂载；用 `restore-ro` / `rollback` |
| **冷启动后旧 Wi-Fi 菜单仍在** | 不要盲目重写补丁 | 检查 WBI 状态与启动日志（参见 [Wi-Fi 指南第 3 节](install-wifi.md#3-wbi-门禁)） |
| **需要停用 LUT 下次启动加载** | 不要直接删库或强清 preload | 运行 `tools/flash/disable_lut.py` 创建 `zvc.disable` |

---

## 1. 通用规则

> [!CAUTION]
> **任何异常后的第一原则**  
> 先记录最后一个已核对的状态和最后一个可能已执行的写动作。**USB 掉线、命令超时、退出码异常均不证明“未写入”**。停止自动重试，保留所有备份、日志和请求文件。不要先关机赌恢复，不要把 `/usr` 留在可写挂载。必须核对后再决定重启。

- **无法导入模块/库**：核对固定提交、`uv.lock`、`tools/doctor.py`，不跳过固件指纹。
- **USB 未连接/退出码 2**：检查 MSC/服务 PID 和驱动；只对正确设备切换，重连使用全新输出目录。
- **全盘备份中途反复 `Pipe error` / `ERROR_GEN_FAILURE`（尤其精确停在 `0x025B8000`）**：切勿仅凭平时 MSC 传图正常就排除线材问题；应更换短而带屏蔽的直连 USB-A → Micro-USB 数据线直插主板后置口（避免外置 Hub 与转接头）。若上次失败出现 `Terminal control not acknowledged`，先拔线并关机重开（必要时扣电池）复位相机 `usbg_sen` 状态机，再在新目录重试。
- **双备份不一致**：按 FAT 内容解释；除 `/.etools` 范围外一律停止。两份运行快照不是完整原子备份保证。
- **Wi-Fi 写入失败**：检查完整库哈希、属性和 `/usr` 只读；状态未知时不重复 `apply`。回退指令见 [Wi-Fi 安装指南第 6 节](install-wifi.md#6-回退)。
- **WBI 已失效**：不要重复处理。必须保存本机原备份并确认只有前 512 字节变化。
- **Sony FileControl 与 eMMC 禁区**：严禁通过 Sony FileControl 直接读取 `/proc` 或 `/sys` 伪文件（`st_size` 与实际内容不一致可能触发相机端 `Serialize/abort`）；也不要 `cat` eMMC 驱动的 `ext_csd` 节点（其 live-read 助手在异常分支可能改写配置）。
- **Windows 驱动收尾**：任何实机交互中止后，务必运行 `pwsh -File scripts/restore_camera_drivers.ps1` 并确认恢复为 `USBSTOR`。

---

## 2. LUT 停用

能进入相机菜单时先选择 **“关闭”**。如果需要禁止下一次冷启动继续加载插件：

```powershell
uv run python tools/flash/disable_lut.py --output private/lut-disable-01 --write
```

- 此脚本核对固件版本和已有插件 preload 行，只创建 `/setting/zvc/zvc.disable` 并回读，不清空用户配置、不删除滤镜包。
- 返回状态为 `disabled_waiting_for_cold_start`（当前已加载内核模块不会立即卸载）。关闭服务、恢复驱动、冷启动后确认原厂行为；有效旧 WBI 必要时依 [WBI 门禁](install-wifi.md#3-wbi-门禁) 单独处理。
- 原有上游维护锁停用/移除 preload 的实现保存在 `vendor/custom-lut/tools/uninstall.py`，其默认传输是上游机型，**不要直接用它连接 ZV-1**。当前 ZV-1 简化停用入口为上面的 `disable_lut.py`。

---

## 3. 启动项异常但 Sony 文件通道仍可访问

历史故障曾通过直接 Sony 文件协议恢复，不启动 shell 或新程序。**仅当对应安装报告明确证明原 preload 不存在、且保存的 `preload-before.bin` 为空时**，方可执行：

```powershell
uv run python tools/flash/recover_zv1_lut_startup.py --pmca-root tools/Sony-PMCA-RE --previous private/lut-install-01 --output private/lut-recovery-01
```

必须得到 `startup_preload_cleared` 和空文件读回。原来有其他 preload 条目的机身**不能**套用此清空脚本，应依据本机原文件逐项恢复并保持其他插件条目。脚本故意拒绝不符合历史条件的输入。

---

## 4. USB 完全不可访问

ZV-1 已知最小修复目标是工作 FAT 分区 `/dev/nflasha10` 中的启动项，但**本项目没有验证 ZV-1 硬件救砖实现**。  
不要使用 ZV-E10 fastboot payload、WBI 偏移 `0x2C000`、`300MB /usr` 镜像或他机备份。请保留本机完整双备份，由具备 ZV-1 硬件恢复条件的人处理。这里的恢复能力明确依赖服务通道仍可用，不能宣称任何情况下都能救砖。

---

## 相关归档

- 历史故障调查、生命周期修复记录与网络休眠冲突定位档案，请参阅 [记录归档索引](../records/README.zh-CN.md) 与 [更新日志](../../CHANGELOG.zh-CN.md)。
