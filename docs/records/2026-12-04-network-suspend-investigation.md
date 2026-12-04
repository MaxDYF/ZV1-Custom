[← 记录归档](README.md) · [文档中心](../README.md) · [更新日志](../../CHANGELOG.md)

# 原厂网络休眠与插件驻留锁冲突：2026-12-04 调查

> [!NOTE]
> **调查归档说明**  
> 后续正式接入、刷入及机主“问题修复了”的确认见 [2026-12-05 修复记录](2026-12-05-network-suspend-fix.md)。下文保留调查当时的实验状态，不将历史实验改写成正式包或真机验收。

已复现一个确定的插件缺陷：校色后台长期打开 `/tmp_network/zvc-lcd.service.lock`，阻止原厂网络休眠流程卸载 `/tmp_network`。关闭菜单中的“屏幕校色”不会退出后台，也不会关闭这个句柄，因此不能消除冲突。

这不是完整的实机故障归因：尚未捕获机主所述约第 5 次开关机的现场，不能证明每一次迟滞或此前所有自行重启都来自此分支。本轮未重新启用或刷写插件。

## 证据链

1. 此前正常状态真机采样确认，实际运行的 `zvc_boot.elf` 持有该服务锁句柄；运行包 SHA-256 为 `105761d5c21b3d936b0a31f7c1c6f911fd88779dbe6b0039a92cd860bb4b1ff2`。
2. 原厂 `libInfraNetInitializer.so` 的 `InfraNetInitializer::suspend()` 调用 `finalizePartition()`，后者调用 `executePartitionUmount()`。此函数对 `/tmp_network` 执行普通 `umount()`，失败后重试 50 次，再进入错误消息处理。
3. QEMU 中运行 Sony 原厂 Linux、生产版本校色服务源码，以及该原厂卸载函数的原始 ARM/Thumb 指令。保留真实 `umount` 系统调用；日志、延时及错误消息 IPC 使用明确的测试适配器，不运行完整 Sony 电源/网络管理器。
4. 无服务时卸载成功；服务运行且校色关闭时，50 次均返回 `EBUSY`，随后发出错误消息。服务正常退出后，同一函数第一次卸载就成功。
5. 仅打开并持有服务锁文件、不运行校色服务，也产生相同的 50 次 `EBUSY`；关闭句柄、保留文件本身后卸载立即成功。由此把冲突定位到打开的文件描述符，而非校色计算量或锁文件是否存在。

原厂库 SHA-256：`a65f6fd37a380f85177ec2cf9d370dfdf3f6c586a2be0a60ec3280bc3d8f5cfe`。卸载函数入口 RVA 为 `0x3bd5`（Thumb），函数及文字池共 228 字节。原始函数体未修改，测试适配仅位于调用接口。

## 错误分支的准确边界

原厂函数在 50 次失败后请求错误消息 `0x8f0139`。在测试适配器返回指定的零应答字节时，原厂函数执行原有的空地址写入，客体 Linux 报 `SIGSEGV`。这是**特定 IPC 应答下的原厂错误分支复现**，不是观察到真机实际返回了该应答，也不是完整整机重启仿真。

重试间隔消息包含参数 `200000`，实验适配为 200 ms，因此实验失败路径约等待 10 秒。没有运行真实延时消息接收方，不能把 10 秒写成机主实际迟滞的测量结果。

另一个审查对象是内核 `warm_boot_pm_prepare()` 的 `chk_opened` 挂载占用检查。它受挂载点配置列表控制，默认空；不能仅凭找到内核分支就认定真机启用了它。上面的用户态网络卸载冲突不依赖这个内核配置。

12 月 5 日追加只读真机核对：停用标记存在、驻留服务不存在；机身原厂网络库哈希与上述实验一致；`chk_opened` 的 30 项均为空。因此当前采样不支持内核挂载列表检查触发故障的假说。启动计时中可见原厂网络初始化模块已初始化，但没有同次迟滞/错误现场。`reboot_reason/reboot_timer/state_timer` 均为零；匹配内核源码会在 resume 时清零这些软件属性，不能据此排除过去发生过异常复位。会话已关闭，USB 驱动已核对恢复为 `USBSTOR / usbstor.inf`。

## 对照与修复实验

| 场景 | 结果 |
| --- | --- |
| 原厂 Linux 冻结/解冻：无服务、服务校色关、服务校色开 | 每组 20 次，共 60 次成功；未复现 freezer 超时 |
| 原厂网络卸载函数，服务校色关 | 50 次 `EBUSY`，进入错误消息处理 |
| 原厂网络卸载函数，服务校色开 | 50 次 `EBUSY`；指定错误应答下到达原厂空地址写入 |
| 服务退出后再次调用同一函数 | 第一次卸载成功 |
| 仅持有服务锁 FD → 关闭 FD | 失败 → 成功，文件可继续存在 |
| 实验版：抽象 Unix socket 互斥，补齐重新挂载后的状态/恢复记录 | 校色关/开各 20 轮原厂卸载、重新挂载、状态恢复及载荷核对通过 |
| 实验版只替换锁、不补临时 `-11` 状态恢复 | 目录重挂后关闭校色的服务无法恢复 ready；测试失败，记录保留 |

抽象 Unix socket 不引用挂载点，因此可以保留单实例互斥而不阻止目录卸载。实验还验证了重复服务不会接管状态、同一服务在目录重挂后保留原厂基准、补写恢复记录，以及退出时恢复原色。

**实验版仅位于 `work/latency-investigation/candidate/`；未修改生产源码，未生成可安装升级包，未通过完整菜单客户端协议和全量发布门禁。** 菜单端当前仍通过文件锁判断服务是否存活，正式修复必须同步改变该协议，不能直接替换实验服务或仅删除锁文件。旧启动日志/FAT 锁句柄也应继续审查；本轮没有证明它们导致相同故障。

## 本地复现与证据

以下文件保留在忽略目录中，不提交固件、二进制或私有日志：

- `work/latency-investigation/network-review.json`：自动验证结果与源码、原厂库、内核、客体、串口证据的 SHA-256。
- `work/latency-investigation/net-run/serial.log`：生产服务与原厂卸载函数的冲突及单句柄对照。
- `work/latency-investigation/net-candidate-run/serial.log`：实验修复共 40 轮卸载/恢复。
- `work/latency-investigation/net-no-recovery-run/serial.log`：只改互斥机制仍失败的记录。
- `work/latency-investigation/freezer-run-v2/serial.log`：原厂 Linux 60 次冻结/解冻。
- `private/recurrent-latency-20261204/`：真机采样、停用回读及驱动恢复记录。

实验构建入口为 `work/latency-investigation/build-net.py` 和 `build-net-candidate.py`，客体执行入口为 `run-net.py`。传入 Windows `cxd90045` QEMU、原厂 `vmlinux.bin`、单独输出目录以及 `--lcd-real-processes --lcd-probe <实验 ELF>`；最终执行 `uv run python work/latency-investigation/review-network.py` 校验实际记录。测试模块、客体程序和实验固件库副本只供 QEMU，不能上传真机。

下一步实机证据应确认原厂网络休眠调用是否出现在同次迟滞现场；未完成这一点前，不宣称解释了“第 5 次”阈值或排除了其他原因。
