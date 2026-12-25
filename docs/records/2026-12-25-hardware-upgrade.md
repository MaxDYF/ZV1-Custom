# 2026-12-25 受控升级实机验收与 USB 2.0 高速线材排查记录

> 适用机身：第一代 Sony ZV-1，固件 `2.01`（`29114_04.2021031701`），存储规格 `ORIGINAL`（`1864 / 4 / 4 MiB`）。  
> 本文为去隐私后的公开事实档案，不包含相机序列号、Wi-Fi 凭证、原始备份镜像或个人照片。

---

## 1. 升级目标与构件指纹

本次由 2026-12-05 网络休眠正式修复版受控升级至 2026-12-25 版本（含 Issue #7 模式冲突保护、索尼原厂对齐第 7 标签双风格图标与 `4/4 插件设置 → 顶栏图标` 实时切换 `Mutsumi`/`Normal`）。升级仅原子替换 `/setting/zvc/` 下的 5 个可执行文件，完整保留已有用户 LUT 包、调色配置、LCD 校色配置、`/etc/ld.so.preload`、5GHz Wi-Fi（只读核对 `54 / 01 / 02 / 16` 与 `CautionConfig.so`）及已失效 WBI。

| 文件 | 2026-12-05 原机 SHA-256 | 2026-12-25 目标/回读 SHA-256 | 变更说明 |
| --- | --- | --- | --- |
| `libzvc_preload.so` | `cc8e1532dbc4421dc3d25ce31cda291772a9e1c08c01ac100d754915901830cc` | `41f5e9cb8cbf32d63fd16bbc8f8a89b2ba308e1bfeb2e1d0116a403f8e4f5bac` | 替换（对齐双风格顶栏图标、第 4 页、模式冲突保护） |
| `style_menu.bin` | `fb7a347ef93ada5833ec5f1bf78cad7d1137be8fd2fba845a41c08b32855f471` | `84a955e159f47176c93d2916daa489af8ceb34f23b590adf56adbf72c6973ac0` | 替换（4 页标签表与双 resid 银行） |
| `lut_view.bin` | `deafbe7e34eab2b823ac1fd06d06c987377ffa59ee1cc4b1336c61d72aae0dd0` | `deafbe7e34eab2b823ac1fd06d06c987377ffa59ee1cc4b1336c61d72aae0dd0` | 保持一致 |
| `zvc_boot.elf` | `b47dca39c743feb6359bb22704312deac81bd69878acf3c6ef170595a5f94216` | `425ec53da6b448df4da10f973d44b2dd1d1392c65748a576f6cb742bf493935d` | 替换（加载更新后的图标/模式门禁） |
| `zvc_fl4.ko` | `6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a` | `6b111b11f998fb1dd1158bd78c9cdd985ab34ebf07d4f5b31136de12e8c0f44a` | 保持一致 |
| `zve10_looks.bin` | 机主既有包（38,832 B） | 原样保留（未改写） | 升级不覆盖用户 LUT 配方 |

---

## 2. 离线门禁核验

在连接真机前，全部离线门禁退出码 `0` 且哈希一致：

- `tools/build/build_all_lut.py`：50 项 ARM 启动/回滚/版本门禁与 24 项菜单逻辑用例全部通过（覆盖 4 页第 7 标签、`Mutsumi`/`Normal` 实时切换与 `icon.cfg` CRC 回退、View 32 模式冲突前置拦截、`UserIsBootEnable` 中止态清理）。
- `tools/qemu/test_zv1_lut_loader_qemu.py`：`native_loader_qemu_passed`，9 项原厂加载器与守护标记全 `true`。
- `tools/qemu/test_lcd_service_qemu.py`、`test_lcd_process_lifecycle.py`、`test_lcd_network_suspend.py`：校色开/关各 20 轮原厂 `/tmp_network` 卸载回归通过（`lcd_native_network_suspend_passed`）。
- `tools/build/review_lut.py`：`upstream_chain_reviewed`（产物哈希完全匹配）。
- `tools/build/test_upgrade.py`：新增 2026-12-05 网络修复代际（`MENU_NETWORK_FIX_EXECUTABLES`）白名单校验后，19/19 用例通过。
- `tools/wifi/preflight.py --self-test`、`tools/build/test_storage.py --full`、`tools/audit_release.py`：全部通过。

---

## 3. 受控两段冷启动升级执行记录

1. **停用与冷启动 #1**：只读核验原机 10 项文件并保存完整收据，写入 0 字节 `/setting/zvc/zvc.disable`，关闭终端并恢复 `USBSTOR / usbstor.inf`；机主取电池约 30 秒冷启动 #1 后，只读巡检确认 `zvc_fl4` 与 `zvc_boot.elf` 已退出，随后由 `prepare_zv1_upgrade.py` 绑定升级审核清单。
2. **共享双备份与完整性审查（`preflight-second`）**：以 `--installed-wifi-read-only` 完成全新带 `storage` 几何与机身标识证据的双份全盘备份；`review_backups.py` 确认 `storage_profile = ORIGINAL`，双份 `/dev/nflasha` 仅 `/setting/.etools` 存在 88 字节差异，`all_other_partitions_byte_identical = true`、`no_unexplained_differences = true`，`nflashaB0` / `nflashaB1` / `nflasha5` 逐字节一致。
3. **只读探测与 RAM 预检**：`probe_zv1_lut.py` 验证 4 处原厂成像指令门控全部匹配（`gates=4, no_hooks=1`）并卸载清理；`install_zv1_lut_upstream.py --preflight-only` 完成 `nflasha10`/`nflasha2` 双备份与真实 `libzvc_preload.so` RAM 预加载检查（`native_preload_check_passed = true`）。
4. **持久原子升级与驱动恢复**：`install_zv1_lut_upstream.py` 原子替换 5 个可执行文件、校验全局 BusyBox 预加载返回 `ZV1_GLOBAL_PRELOAD_SAFE`、确认 4 个用户文件原样保留且 WBI 保持已失效未写入，随后移除 `zvc.disable`、关闭终端并恢复驱动至 `USBSTOR / usbstor.inf`（`driver_restore_exit = 0`，`logs/` 无残留状态文件）。
5. **冷启动 #2 与机主实机确认**：机主拔线关机取电池约 30 秒冷启动并开机实测后回复确认：“完全正常！”。

---

## 4. 硬件排查经验：USB 2.0 高速线材与 `0x025B9C00` 极端直流偏置包

本次备份阶段曾连续 6 次在 `/dev/nflasha` 或 `Backup.bin` 读取中出现 `GenericUsbException` / `USBError(32, 'Pipe error')` / `ERROR_GEN_FAILURE`，其中 4 次跨 3 个不同主板端口（Port 4 / Port 5 / Port 7）、跨 `libusb1` 与 `libusb0`、跨终端开关、跨 `/dev/nflasha` 与 `/dev/nflasha3`，**全部精确中止在 `nflasha` 偏移 `0x025B8000`（`39,550,976` B，`/dev/nflasha3 + 0x009B8000`）**：

- **排除相机闪存故障**：机内直接执行 `busybox dd if=/dev/nflasha bs=32768 skip=1207 count=1 | sha256sum` 正常完成，哈希与 2026-12-04 备份完全一致，`dmesg` 零 eMMC 错误。
- **物理层根因**：扫描 `/dev/nflasha` 前 38 MiB 的全部 77,824 个 512 字节 USB 包发现，索尼原厂 `/system/av-cam.bin` 在 `0x025B9ADE..0x025B9FB5` 存在连续 1,240 字节重复的 `c0 ef` 模式，完整填满 `0x025B9C00` 与 `0x025B9E00` 两个 512 字节数据包。在 USB 2.0 高速物理层（LSB-first + 位填充 + NRZI）上，`c0 ef` 编码为周期 17 bit、翻转次数为偶数（8 次）的 `JKJKJKKKKKKKJKKKK` 序列，导致连续 4,352 bit 的 **52.9% 单极性直流偏置**（76.5% `K` / 23.5% `J`），是前 38 MiB 中仅有的两帧直流偏置 ≥ 35% 的极端数据包（典型 USB 2.0 眼图/基线漂移 "Killer Packet"）。
- **单变量验证**：信号裕量不足的 Micro-USB 线材在普通照片拷贝甚至 120 MiB `/dev/nflasha5` 读取时可能看似正常，但一撞上 `0x025B9C00` 即连续 3 次硬件重试失败并打死通道；在**同一主板端口、同一相机状态、同一脚本下仅更换一根短屏蔽数据线**后，连续两次穿过 `0x025B9C00` + 300 MiB `/dev/nflasha15`（合计 396 MiB）零错误通过，随后 4 GiB 完整双备份与整包升级一次通过。
- **附带恢复要点**：若传输中途因 `Terminal control not acknowledged` 中断，相机端 `usbg_sen` 状态机可能残留挂死，下次连接前需拔线并关机冷复位一次相机。

---

## 5. 诚实边界（未由此验收建立的结论）

- 本次实机验收仅在 `ORIGINAL`（`1864 / 4 / 4 MiB`）机身上完成；`ALT_1888`（`1888 / 2 / 2 MiB`）仍仅有离线全容量模拟与索尼 ZV-1 2.01 内核 + `emmc.ko` QEMU 虚拟机验证，尚未由维护者在实体 `1888/2/2` 机身上验证。
- 机主确认整体“完全正常！”，未单独逐项拆分记录每个子检查项数据或长期开关机循环次数。
- 长时间视频录制稳定性、长期运行稳定性、仪器级 LCD 色准、外接 HDMI 隔离与 MTF2 全屏触控仍不据此宣称已验证。
