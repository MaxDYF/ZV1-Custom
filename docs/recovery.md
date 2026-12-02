# 恢复与故障处理

## 通用规则

先记录最后一个已核对的状态和最后一个可能已执行的写动作。USB 掉线、命令超时、退出码异常均不证明未写入。停止自动重试，保留所有备份、日志和请求文件。不要先关机赌恢复，不要把 `/usr` 留在可写挂载。必须核对后再决定重启。

- 无法导入模块/库：核对固定提交、uv.lock、`tools/doctor.py`，不跳过固件指纹。
- USB 未连接/退出码 2：检查 MSC/服务 PID 和驱动；只对正确设备切换，重连使用全新输出目录。
- 双备份不一致：按 FAT 内容解释；除 `/.etools` 范围外一律停止。两份运行快照不是完整原子备份保证。
- Wi-Fi 写入失败：检查完整库哈希、属性和 `/usr` 只读；状态未知时不重复 apply。恢复指令见 Wi-Fi 指南。
- WBI 已失效：不要重复处理。必须保存本机原备份并确认只有前 512 字节变化。

## LUT 停用

能进入菜单时先选择“关闭”。若需要禁止下一次启动加载：

```powershell
uv run python tools/flash/disable_lut.py --output private/lut-disable-01 --write
```

此脚本核对版本和已有插件 preload 行，只创建 `zvc.disable` 并回读，不清空用户配置、不删除滤镜包。结果是 `disabled_waiting_for_cold_start`，当前已加载内核模块不会立即卸载。关闭服务、恢复驱动、冷启动后确认原厂行为；有效旧 WBI 必要时依 WBI 指南单独处理。

原有上游维护锁停用/移除 preload 的实现保存在 `vendor/custom-lut/tools/uninstall.py`，其默认传输是上游机型；不要直接用它连接 ZV-1。当前 ZV-1 简化停用入口为上面的脚本。

## 启动项异常但 Sony 文件通道仍可访问

历史故障曾通过直接 Sony 文件协议恢复，不启动 shell 或新程序。仅当对应安装报告明确证明原 preload 不存在、且保存的 preload-before.bin 为空时：

```powershell
uv run python tools/flash/recover_zv1_lut_startup.py --pmca-root tools/Sony-PMCA-RE --previous private/lut-install-01 --output private/lut-recovery-01
```

必须得到 `startup_preload_cleared` 和空文件读回。原来有其他 preload 条目的机身不能套用此清空脚本，应依据本机原文件逐项恢复并保持其他插件条目。脚本故意拒绝不符合历史条件的输入。

## USB 完全不可访问

ZV-1 已知最小修复目标是工作 FAT 分区 `/dev/nflasha10` 中的启动项，但本项目没有验证 ZV-1 硬件救砖实现。不要使用 ZV-E10 fastboot payload、WBI 偏移 0x2C000、300MB /usr 镜像或他机备份。保留本机双备份，由具备 ZV-1 硬件恢复条件的人处理。这里的恢复能力明确依赖服务通道仍可用，不能宣称任何情况下都能救砖。
