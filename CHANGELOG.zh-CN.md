[English](CHANGELOG.md) | **简体中文**

[← 项目首页](README.zh-CN.md) · [文档中心](docs/zh-CN/README.md) · [记录归档](docs/records/README.zh-CN.md)

# 更新日志（Changelog）

本页按时间倒序记录 **ZV1-Custom（第一代 Sony ZV-1 · 固件 `2.01` / `29114_04.2021031701`）** 的主要功能演进、故障排查与实机验收里程碑。所有原始数据、哈希与验证边界以对应档案及 [verification.json](docs/verification.json) 为准。

---

## 2026-12-25 — Windows QEMU UCRT64 迁移、LUT 模式冲突保护、第 7 标签双风格图标实时切换与 `1888/2/2` 完整刷写支持

- **Windows QEMU 构建迁移至 `UCRT64`（[Issue #6](https://github.com/MaxDYF/ZV1-Custom/issues/6)）**：将 `tools/build/build_qemu_windows_msys2.ps1` 与 `.github/workflows/build-qemu.yml` 从已下线导致 404 的 `MINGW64` 包（`dtc`/`libmad`）迁移至 `UCRT64`（仅保留个人 `workflow_dispatch`，不发布第三方 DLL Release），并同步更新中英文环境搭建与 AI 文档。
- **LUT 模式冲突保护（[Issue #7](https://github.com/MaxDYF/ZV1-Custom/issues/7)）**：进入 View 32 前先校验原厂创意风格禁用判定（`view + 0x5BDD48` `isFactorOn(0, 0x16, 3, 1)` 与 `view + 0x5D1A72` `isInhOn(0, 0, 0xF9)`），在 `SCN`、`iAuto` 或“照片效果 开”下原地提示 `当前模式不可用` 且零副作用；同时在 `ViewCreativeStyle::UserIsBootEnable`（`view + 0x865EE0`）加装中止态清理兜底。
- **第 7 标签双风格顶栏图标与第 4 页（`4/4 插件设置`）**：重写 `src/menu/custom_icons.c` 逐像素对齐索尼原厂 1–6 标签（`y=0..5` 与 `local x=0..1, 89..95` 透明防覆盖第 6 标签边缘；85 px 主体 `x=3..87` 居中于屏幕 `x=578`；`y=6, x=2, x=88` 银灰文件夹边框；2×2 Bayer 抖动渐变），并在 `src/menu/system_menu.c` 新增 **第 4 页（`4/4 插件设置` → `顶栏图标`）**，支持无需退出菜单即可在 **`Mutsumi`**（默认：`.data` 存放的 `45×46` 全彩 RGBA4444 角色徽标 + 深青灰底色）与 **`Normal`**（4×4 超采样单色简约几何徽标 + 柔和青灰底色）间即时切换；偏好经 CRC32 校验原子持久化至 `/setting/zvc/icon.cfg`，并通过双 resid 银行（`0x0205FF00..02` / `0x0205FF04..06`）与双缓冲记录触发顶栏即时重绘。
- **`1888 / 2 / 2 MiB` 完整刷写支持（`ALT_1888`）（[Issue #5](https://github.com/MaxDYF/ZV1-Custom/issues/5)）**：在严格保留全部 16 个官方 2.01 分区起点/长度、机身标识、双备份与原字节门禁的前提下，对 `1888 / 2 / 2 MiB`（`ALT_1888`）机身开放完整 LUT / Wi-Fi / WBI 安装流程（已通过 `test_storage.py --full` 及测试版 `cxd90045` QEMU 运行索尼 ZV-1 2.01 原厂内核与 `emmc.ko` 的 4 组实测）。因该规格尚未经维护者真机实测，各入口会输出明确的 `storage_warning` 非阻塞提示；未知或失配布局继续硬拒绝。
- **受控升级路径与真机实测验收（`ORIGINAL` `1864 / 4 / 4 MiB`）**：在 `tools/flash/zv1_upgrade.py` 新增 2026-12-05 网络休眠修复代际（`MENU_NETWORK_FIX_EXECUTABLES`）精确白名单校验（`tools/build/test_upgrade.py` 19/19 通过）。在本机 ZV-1 2.01（`ORIGINAL`）上完整跑通两段冷启动受控升级：全新带 `storage` 证据的 `preflight-second` 双备份（仅 `/setting/.etools` 差异）→ `probe_zv1_lut.py` 只读探针 → RAM 预检 → 原子替换 5 个可执行文件（`libzvc_preload.so` `41f5e9cb...`、`style_menu.bin` `84a955e1...`、`zvc_boot.elf` `425ec53d...`，完整保留既有 LUT 包、`zvc.cfg`、`lcd.cfg`、`/etc/ld.so.preload`、5GHz Wi-Fi 与已失效 WBI）→ 恢复 `USBSTOR` → 冷启动 #2，机主实机验收确认“完全正常！”。同步归档本次排查定位的 USB 2.0 高速线材信号完整性经验（`/system/av-cam.bin` 内 `0x025B9C00` `c0 ef` 高直流偏置数据包）。
- **诚实边界**：`ALT_1888`（`1888 / 2 / 2 MiB`）仍仅经离线与 QEMU 验证，尚待实机反馈；机主未逐项拆分测试子项或长期循环次数，视频稳定性、仪器级 LCD 色准与 MTF2 触控仍未验收。
- **详细档案**：[2026-12-25 受控升级实机验收与 USB 排查记录](docs/records/2026-12-25-hardware-upgrade.md) · [verification.json](docs/verification.json)

---

## 2026-12-18 — 1888 MiB 用户区、双 2 MiB 启动区的只读适配

- 针对 [Issue #5](https://github.com/MaxDYF/ZV1-Custom/issues/5)，新增 `READ_ONLY` 规格。支持检查分区起点、采集快照和双备份，完成复核后停止。新规格尚未真机验证，未开放安装。
- 两种规格均按官方 2.01 分区表检查 16 个非空分区。复核时检查独立副本、WBI 对应区间和机身标识，拒绝短读、混合布局和其他机身的备份。
- **升级提示**　旧版备份缺少新证据，请完整保留。使用新版安装器前，按[双备份指南](docs/zh-CN/install-wifi.md#storage)新建会话采集，勿修改历史记录。
- [离线验证记录与实机反馈范围](docs/records/2026-12-18-emmc.md)

---

## 2026-12-05 — 网络休眠冲突正式修复

- **生产修复**：将校色后台服务与菜单客户端的单实例/事务互斥从 `/tmp_network` 文件锁迁移至抽象 `AF_UNIX/SOCK_DGRAM` 地址，不再占用原厂网络模块需要卸载的 `/tmp_network` tmpfs；目录重新挂载后由存活服务用自有原厂基准补建状态与恢复记录。
- **离线验证**：`tools/qemu/test_lcd_network_suspend.py` 加载原厂 `libInfraNetInitializer.so` 卸载路径原始 ARM/Thumb 指令，通过校色开/关各 20 轮真实 Linux `umount` 回归，并与 199 键原厂 UI 回放、20 个 RAM 检查点共同通过 `review_lut.py` 审核。
- **本机写入与反馈**：受控写入 boot（`b47dca39...`）与 preload（`cc8e1532...`），独立会话完成 SHA-256/内容回读、用户 LUT 与参数保留及 `USBSTOR` 驱动恢复；机主随后确认“问题修复了”（状态记录为 `owner_confirmed_issue_resolved`）。
- **诚实边界**：本机确认不等于完整硬件电源仿真、精确开关机循环次数测量、仪器级 LCD 色准或长期稳定性保证；MTF2 触控仍未接入。
- **详细档案**：[2026-12-05 网络休眠正式修复记录](docs/records/2026-12-05-network-suspend-fix.md) · [verification.json](docs/verification.json)

---

## 2026-12-04 — 网络休眠冲突定位、第一轮生命周期修复与菜单性能优化（历史归档）

> [!NOTE]
> 以下为 2026-12-05 正式修复前的定位、试验与历史失败包档案，原始失败边界完整保留。

- **网络休眠冲突调查**：在 QEMU 中复现原厂网络卸载因 `/tmp_network/zvc-lcd.service.lock` 句柄连续返回 50 次 `EBUSY` 的缺陷，并通过抽象 Unix socket 实验原型验证可行性。见 [网络休眠冲突调查](docs/records/2026-12-04-network-suspend-investigation.md)。
- **第一轮生命周期修复（实机未通过）**：将 MENU 拦截收窄至 `viewUnified2.so + 0x2DBBD4`，引入 SIGHUP/SIGINT/SIGTERM 退出、写入前恢复记录、`boot_id` 绑定与 `runtime.guard`；但该版刷入真机后多次开关机仍复现迟滞（关闭校色后约第 5 次仍复现），已停用并由 2026-12-05 正式修复替代。见 [生命周期修复记录](docs/records/2026-12-04-lifecycle-fix.md)。
- **原性能版故障调查**：针对原性能版在 QEMU 进程测试中复现缺失 SIGTERM 清理、跨异常重启基准重建 `-117` 及 `kill(pid, 0)` 对暂停进程盲区，同时明确 QEMU 看门狗观测配置边界。见 [2026-12-04 故障调查报告](docs/records/2026-12-04-incident.md)。
- **菜单性能候选版优化基准**：消除菜单根节点、校色双页及徽标查找中的重复文件读取与 `mprotect` 调用（仅统计离线 ARM 工作负载指令数与系统调用次数，不代表整机开机耗时）。见 [菜单性能基准记录](docs/records/2026-12-04-menu-performance.md)。

---

## 2026-11-29 — 原生 5GHz Wi-Fi（CN）与 18 款混合 LUT 实机验收

- **5GHz Wi-Fi 解锁**：验证中国大陆（`CN`）配置下 `CautionConfig.so` 偏移 `0xCAFB00` (`15→0B`) 与三项属性（`01071C54=01` / `A5000B=02` / `A5000C=16`，保持机型属性 `0x01070316=54`），真机启用 `Type01 / count=5` 菜单，完成手机 5GHz 连接与照片传输（读数 `XR/76`、`161/80`；吞吐量与路由器关联未测）。
- **混合 18 款 LUT 批次**：完成 `installed-five-look-update-20261129` 实机安装包记录（保留于 [已适配 LUT 目录](looks/README.zh-CN.md)）。
- **详细档案**：[ZV-1 成功经验与已验证边界](docs/zh-CN/experience.md)

---

## 2026-11-28 — ZV-1 2.01 自定义 LUT 第 7 标签首次冷启动验收

- 确立 freestanding `libzvc_preload.so`（无 `libc`/`libdl` 依赖）→ 静态 `zvc_boot.elf` → 插件自有 12 KiB 菜单空间 → View 32 挂钩与 4 处成像偏移路线；否定早期引发 `PC=0` 的 `dlopen` 方案。
- 完成真机 RAM 测试与首次冷启动验收：原生第 7 标签出现，View 32、切换滤镜与固定曝光/白平衡 JPEG 成像路径通过。
- **详细档案**：[ZV-1 成功经验与已验证边界](docs/zh-CN/experience.md) · [原有适配方法](docs/zh-CN/adaptation-method.md)
