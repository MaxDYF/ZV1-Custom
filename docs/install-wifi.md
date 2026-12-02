# 安装 ZV-1 原生 5GHz Wi-Fi 菜单

## 1. 支持范围与构建

仅支持 ZV-1 2.01、中国大陆使用配置、原始属性 `54 / 00 / 09 / 09`（机型 / 菜单 / 热点 / 路由器）。其他使用地区或属性组合停止，不借用相近机型映射。机主必须提供实际使用地，不能用电脑时区代替。

```powershell
uv run python tools/build/build_wifi.py
```

要求 259 个菜单选择/错误分支、4 个频带门禁场景、16 项 ARM 助手测试、6 项事务测试通过。只读预检可在安装 LUT 前共用。全程没有 raw flash 刷写动作。

## 2. 双备份会话

按 [环境指南](setup.md) 准备 USB 通道。终端 A 中启动只读会话，保持运行：

```powershell
uv run python tools/wifi/preflight.py preflight-second
```

若首次只进入服务模式并退出 2，处理 `0336` 驱动，改用一个全新目录再运行；成功备份的目录须命名为 `preflight-second`，这是当前安装器固定消费的门禁目录。不要删除或覆盖已包含备份的目录；如它已占用，先将完整 `build_out/wifi` 保留到另一私有存档，再重新构建 Wi-Fi 工具。

终端 B 中，确认 `build_out/wifi/preflight-second/state.json` 为 ready 后逐条发送：

```powershell
uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect
uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots
uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200
uv run python tools/wifi/request.py build_out/wifi/preflight-second close
```

每条等回复后再发下一条。快照保存完整 CautionConfig、Backup.bin/bak 和原属性；backup 读取用户区、B0、B1、WBI 各两份。进度在 progress.json，等待期间不重发请求。关闭后 state 必须为 closed、terminal_disabled 和 service_returned 均 true。

```powershell
uv run python tools/wifi/review_backups.py
```

要求无未解释差异。允许的用户区差异仅设置分区 `/.etools` 及其 FAT 元数据，必须重新解析证明；不能手写一份“通过”的 JSON。B0/B1/WBI 必须双份完全相同。所有备份含私人/专有内容，不公开。

## 3. WBI 门禁

inspect 返回 `already-invalid` 可继续。有效 WBI 需要单独核对后，在授权范围内执行以下操作；未知头停止。只读状态命令：

```powershell
uv run python tools/flash/wbi.py --output private/wbi-status-01
# 只有 valid_wbi_requires_explicit_write 且已授权时才执行
uv run python tools/flash/wbi.py --output private/wbi-invalidate-01 --write
```

工具核对版本、分区几何、官方工具哈希、partinf、RAM 挂载，先双备份，再执行官方工具，完整回读确认只有前 512 字节变零。失败不得重复。历史 Wi-Fi 成功安装时 WBI 已失效，并没有运行写入工具；此独立封装是本次整理新增，尚未在真机执行。

## 4. 明确范围后安装

写入范围：CautionConfig.so `0xCAFB00` 的 `15→0B`，三个 Backup 属性 `01071C54=01 / A5000B=02 / A5000C=16`。保持机型属性 54。以下 owner-statement 应填机主本次真实授权原文，不复制别人的历史记录：

```powershell
uv run python tools/wifi/confirm_scope.py --country CN --owner-statement '机主本次明确同意上述写入范围的原文'
uv run python tools/wifi/apply_session.py install-01 --owner-authorized-write
```

终端 A 等待 ready；终端 B：

```powershell
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 apply --timeout 600
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 close
```

要求事务 `verified_waiting_for_restart`、完整补丁哈希正确、仅预期一字节变化、inode 保持、属性保存后回读匹配、`/usr` 只读、RAM 助手清理、会话关闭成功。已有正确补丁不是重复安装的理由；安装器拒绝未知/混合状态。超时或响应丢失必须先核查事务和实际设备状态。

## 5. 冷启动与无线功能验收

恢复驱动、关闭服务，断线、关机、等待存取灯熄灭、取电池约 30 秒再启动。机主确认原生“网络 → Wi-Fi 设置 → 频带”有 2.4GHz / 5GHz。重新建立一个只读验收会话：

```powershell
uv run python tools/wifi/verify_session.py verify-01
```

另一终端逐条发：

```powershell
uv run python tools/wifi/request.py build_out/wifi/verify-01 menu
uv run python tools/wifi/request.py build_out/wifi/verify-01 properties
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query country
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query chanspec
```

要求菜单为 `Type01 / count=5`，补丁文件和属性经过新会话核对。机主选 5GHz、手机连接并传一张照片，记录实际信道和双向传输结果。历史观测是 XR/76 与 161/80，不要求每台设备总是同一信道；菜单存在不等于无线链路通过。再发 close，等 closed 并恢复驱动。若旧菜单仍在，检查 WBI 和启动日志，勿盲目重写补丁。

## 6. 回退

先保留本次 state、transaction 和完整备份，读回当前文件/属性。仍能进入服务通道时，在新的写入会话发送 `rollback`，该动作只接受本方案已知原值/目标值，反向一字节助手完整回读，再逐属性恢复原值；完成后 review、close、恢复驱动并冷启动验收。

```powershell
uv run python tools/wifi/apply_session.py rollback-01 --owner-authorized-write
# 另一终端，ready 后
uv run python tools/wifi/request.py build_out/wifi/rollback-01 rollback --timeout 600
uv run python tools/wifi/request.py build_out/wifi/rollback-01 review
uv run python tools/wifi/request.py build_out/wifi/rollback-01 close
```

回退需机主授权，沿用本机原始备份和范围记录；不得拿别人的 Backup 数据库覆盖本机。反向助手通过 ARM 仿真；新增组合回退封装未做真机回退试验。
