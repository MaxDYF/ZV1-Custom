[English](../install-wifi.md) | **简体中文**

[← 文档中心](README.md) · [环境准备](setup.md) · [LUT 安装](install-lut.md) · [故障恢复](recovery.md)

# 安装 ZV-1 原生 5GHz Wi-Fi 菜单

> [!IMPORTANT]
> **严格支持范围与唯一写入清单**
> - **机型与固件**：第一代 ZV-1，固件 `2.01`（`29114_04.2021031701`）
> - **使用地区**：仅限 **中国大陆（`CN`）**（必须由机主明确提供实际使用地，**不能用电脑时区代替**）
> - **原始属性**：`0x01070316=54` / `0x01071C54=00` / `0x00A5000B=09` / `0x00A5000C=09`（机型 / 菜单 / 热点 / 路由器）；其他地区或属性组合立即停止，不借用相近机型映射
> - **唯一菜单写入**：`CautionConfig.so` 偏移 `0xCAFB00` 的 `15 → 0B`（原 SHA-256 `5b0152c3c936a26b2638023916bc739e2ec54804240296fe8f16af36d22cd11a` → 补丁后 `34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f`，16453532 字节）
> - **三项属性写入**：`01071C54=01` / `A5000B=02` / `A5000C=16`；**机型属性 `0x01070316` 保持 `54` 不变**；全程无 raw flash 刷写

---

## 1. 离线构建与门禁

```powershell
uv run python tools/build/build_wifi.py
```

**门禁要求**：259 个菜单选择/错误分支、4 个频带门禁场景、16 项 ARM 助手测试、6 项事务测试全部通过。只读预检可在安装 LUT 前共用（详见 [LUT 安装指南](install-lut.md)）。

---

## 2. 双备份会话

<a id="storage"></a>

### eMMC 布局和分区核验

| 用户区 / B0 / B1（MiB） | `inspect` 的 `storage_profile` | 复核后的处理 |
| --- | --- | --- |
| 1864 / 4 / 4 | `ORIGINAL` | 已实机验证规格；所有门禁通过后可按授权执行完整 LUT / Wi-Fi / WBI 安装流程。 |
| 1888 / 2 / 2 | `ALT_1888` | 通过全部 16 个官方 2.01 分区起点/长度、机身标识与双备份核验后，可执行完整 LUT / Wi-Fi / WBI 安装流程。**警告（`storage_warning`）**：已完成离线与索尼 ZV-1 2.01 原厂内核 + `emmc.ko` QEMU 虚拟机验证，尚未经维护者真机实测——请确保供电稳定、完整留存双备份，遇任何门禁不符立即停止。 |

两种规格都要求 WBI 为 60 MiB。脚本按本地官方 2.01 的 `partinf.conf` 核对 16 个非空分区。先校验配置文件 SHA-256 和 `/proc/partitions` 的设备号、容量，再用终端读取 `/sys/class/block/nflashaN/{dev,start,size}`。后两项以 512 字节扇区计，例如 5 号分区为 `180224 / 122880`。用户区和两个启动区单独核对 `dev` 和 `size`。任何缺项、混搭、偏移或容量不符都停止。严禁用 FileControl 直接读伪文件或访问 `ext_csd`。

只核验起点时，按下文准备单一授权会话，依次发 `inspect`、`close`，最后恢复驱动。`geometry` 按设备输出名称、设备号、起点（仅编号分区）、长度。不要公开终端记录或完整状态。需要继续双备份时请在同一会话按下文的四步顺序操作。

备份复核会从两份用户区内的设置分区解析 `Backup.bin`，比对 PMCA 机身标识摘要，并核对 WBI 与用户区对应区间。安装时重新读取当前机身标识并复核文件。缺少新证据的历史备份请完整保留，不能直接用于新版安装或手补字段。标识摘要也属于私有数据。

开发回归可运行 `uv run python tools/wifi/test_storage.py --full`。该命令需解包固件和固定依赖，在临时目录依次模拟两种规格，每次约需 4 GiB 磁盘空间，不连接相机。省略 `--full` 只运行快速测试。

实机反馈请参考[验证记录与脱敏清单](../records/2026-12-18-emmc.md)。

### 开始会话

按 [环境指南](setup.md#3-usb-服务通道与驱动恢复windows--linux) 准备 USB 通道（Windows 首次可先对 `0C1A` 安装 `wdi` 驱动）。

**终端 A（会话宿主机）** 启动只读会话并保持运行：

```powershell
uv run python tools/wifi/preflight.py preflight-second
```

> [!TIP]
> **关于退出码 `2` 与目录命名**  
> 若首次只进入服务模式并退出码 `2`，请安装 `0336` 驱动，并更换全新输出目录重连；**最终完成全量备份的目录必须命名为 `preflight-second`**（当前安装器固定消费该目录）。不要删除或覆盖已包含备份的目录；如它已占用，先将完整 `build_out/wifi` 保留到另一私有存档，再重新构建 Wi-Fi 工具。

**终端 B（原子请求端）** 确认 `build_out/wifi/preflight-second/state.json` 为 `"state": "ready"` 后逐条发送（每条等回复后再发下一条）：

```powershell
uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect
uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots
uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200
uv run python tools/wifi/request.py build_out/wifi/preflight-second close
```

- `snapshots` 保存完整 `CautionConfig.so`、`Backup.bin/.bak` 和原属性；`backup` 读取用户区、B0、B1、WBI 各两份。
- 等待 `backup` 期间通过 `progress.json` 观察进度，**绝不重发请求**。
- `close` 后核对 `state == "closed"`、`terminal_disabled == true` 和 `service_returned == true`。

解析双备份差异并恢复 Windows USB 驱动：

```powershell
uv run python tools/wifi/review_backups.py
pwsh -File scripts/restore_camera_drivers.ps1
```

**门禁要求**：无未解释差异。允许的用户区差异仅设置分区 `/.etools` 及其 FAT 元数据，必须由脚本重新解析证明；不能手写一份“通过”的 JSON。B0/B1/WBI 必须双份完全相同。所有备份含私人/专有内容，不公开。

---

## 3. WBI 门禁

以下步骤适用于通过第 2 节全部 16 分区与双备份复核的 `ORIGINAL`（`1864 / 4 / 4 MiB`）与 `ALT_1888`（`1888 / 2 / 2 MiB`）机身。遇到 `ALT_1888` 时请留意脚本输出的 `storage_warning`（该规格尚未经维护者真机实测），确保供电稳定并妥善留存完整双备份，遇任何异常立即停止。

`inspect` 返回 `already-invalid` 可继续。有效 WBI 需要单独核对后，在机主授权范围内执行以下操作；遇到未知头立即停止。

```powershell
# 只读检查 WBI 状态
uv run python tools/flash/wbi.py --output private/wbi-status-01

# 仅当返回 valid_wbi_requires_explicit_write 且机主明确授权时才执行：
uv run python tools/flash/wbi.py --output private/wbi-invalidate-01 --write
```

工具核对版本、分区几何、官方工具哈希、partinf、RAM 挂载，先双备份再执行官方工具 `ud_wbi_drop.elf`，完整回读确认只有前 512 字节变零。失败不得重复。  
（历史 Wi-Fi 成功安装时 WBI 已失效，并没有运行写入工具；此独立封装是本次整理新增，尚未在真机执行。）

---

## 4. 明确范围后安装

以下 `--owner-statement` 必须填写**机主本次真实授权原文**，不要复制别人的历史记录：

```powershell
uv run python tools/wifi/confirm_scope.py --country CN --owner-statement '机主本次明确同意上述写入范围的原文'
```

**终端 A** 启动写入会话（需要时按 `0C1A`/`0336` 准备驱动）：

```powershell
uv run python tools/wifi/apply_session.py install-01 --owner-authorized-write
```

**终端 B** 确认 `state.json` 为 `ready` 后依次发送：

```powershell
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 apply --timeout 600
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 close
```

完成后务必执行 `pwsh -File scripts/restore_camera_drivers.ps1`。

**门禁要求**：事务报告 `verified_waiting_for_restart`、完整补丁哈希正确、仅预期一字节变化（`0xCAFB00`）、inode 保持、属性保存后回读匹配、`/usr` 恢复只读、RAM 助手清理、会话关闭成功。已有正确补丁不是重复安装的理由；安装器拒绝未知/混合状态。**超时或响应丢失必须先核查事务和实际设备状态，禁止自动重试。**

---

## 5. 冷启动与无线功能验收

1. 确认 USB 驱动已恢复（`USBSTOR / usbstor.inf`）且服务已关闭。
2. 机主断开 USB、关机、等待存取灯熄灭、**取电池约 30 秒**再装回开机。
3. 机主确认相机原生 **“网络 → Wi-Fi 设置 → 频带”** 出现 `2.4GHz / 5GHz`。
4. 重新建立一个只读验收会话：

**终端 A**：

```powershell
uv run python tools/wifi/verify_session.py verify-01
```

**终端 B**（`ready` 后逐条发送，最后关闭并恢复驱动）：

```powershell
uv run python tools/wifi/request.py build_out/wifi/verify-01 menu
uv run python tools/wifi/request.py build_out/wifi/verify-01 properties
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query country
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query chanspec
uv run python tools/wifi/request.py build_out/wifi/verify-01 close
```

结束后执行 `pwsh -File scripts/restore_camera_drivers.ps1`。

**门禁要求**：`menu` 返回 `Type01 / count=5`，补丁文件和属性经过新会话核对。机主选 `5GHz`、手机连接并传一张照片，记录实际信道和双向传输结果（历史观测是 `XR/76` 与 `161/80`，不要求每台设备总是同一信道；菜单存在不等于无线链路通过）。若旧菜单仍在，检查 WBI 和启动日志，勿盲目重写补丁。

---

## 6. 回退

先保留本次 `state`、`transaction` 和完整备份，读回当前文件/属性。仍能进入服务通道时，在新的写入会话发送 `rollback`（该动作只接受本方案已知原值/目标值，反向一字节助手完整回读，再逐属性恢复原值）：

**终端 A**：

```powershell
uv run python tools/wifi/apply_session.py rollback-01 --owner-authorized-write
```

**终端 B**（`ready` 后逐条发送，结束后恢复驱动并冷启动验收）：

```powershell
uv run python tools/wifi/request.py build_out/wifi/rollback-01 rollback --timeout 600
uv run python tools/wifi/request.py build_out/wifi/rollback-01 review
uv run python tools/wifi/request.py build_out/wifi/rollback-01 close
```

回退需机主授权，沿用本机原始备份和范围记录；不得拿别人的 Backup 数据库覆盖本机。反向助手通过 ARM 仿真；新增组合回退封装未做真机回退试验。
